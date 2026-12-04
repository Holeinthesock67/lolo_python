"""Pré-contrôle d'une recette de route sans le jeu (lot NR1) et tenue au réseau de la chaîne (lot NR2).

Avant de construire un parcours et de le passer au banc du PC (une nuit), `route-precheck` rejoue dans le cloud
ce qui se calcule depuis OpenStreetMap et le MNT, sur la trace telle que `route-pack-build` l'écrirait, et dit
pour chaque recette si elle est acceptée, acceptée avec alertes, refusée (raisons en mots) ou en panne de réseau :

- proximité : chaque point de passage à moins de `rr.SNAP_MAX_M` d'une route permise (refus), alerte au-delà
  de 100 m ; détour d'un tronçon plus de 3 fois la ligne droite (alerte) ; tronçon sans chemin permis (refus) ;
- source d'altitude : le compilateur prend le MNT pour toute la route quand plus de 5 % des points du GPX
  s'en écartent de plus de 50 m (`pipeline._route_altitude`). Prédit ici, c'est un refus (cas d'Irohazaka le
  3/12 : tunnel après Akechidaira, 715 m de dénivelé au lieu de 440 m) ;
- longueur et dénivelé à ± 5 % des références de la recette (refus), ou « à mesurer » sans références ;
- pente maximale sur 100 m du profil que le jeu roulera : refus au-delà de 25 %, alerte au-delà de 18 % ;
  marches (plus de 40 % entre deux points voisins) : refus ;
- tunnels (plus long, part de la route) : alerte au-delà de 1 km ou de 10 % ; ponts : nombre et plus long ;
- voies : part en voie rapide (trunk, primary) au-delà de 20 % : alerte ; part non revêtue ;
- budget : longueur hors de la plage donnée (`--longueur-km MIN,MAX`) : alerte ;
- vie privée : aucun point dans une zone de la liste locale (`zone: lat, lon, rayon_km` dans `PRIVACY_DENYLIST`
  ou `~/OpenRide/privacy_denylist.txt`, jamais dans le dépôt) : refus, sans dire laquelle.

Les rapports ne contiennent aucune coordonnée : un point est désigné par son numéro dans la recette, un lieu
de la route par son kilomètre. Ce qui demande le parcours compilé (eau, tablier des ponts) reste à `pack-check`,
ce qui demande Godot (sol, rendu, captures) au banc du PC.

Réseau (lot NR2) : un serveur injoignable n'est pas une faute de la recette. Après les miroirs et reprises
courtes d'`osm.OverpassClient` et du téléchargement du MNT, la route passe à l'état RÉSEAU, est remise en fin
de file et rejouée après 10, 30 puis 90 min (`--reprises-differees`). Elle ne compte pas dans les deux tours de
correction. `route-prefetch` remplit en journée tout le cache d'une route (routes, MNT, couches du parcours
compilé) pour une construction de nuit en `--offline`, et peut en archiver les réponses OpenStreetMap.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from . import constants as C
from . import route_recipe as rr
from .cache import Log, stderr_log
from .elevation import ElevationProvider
from .errors import EXIT_INPUT, EXIT_NETWORK, EXIT_OK, CacheMissError, CompileError, NetworkError
from .pipeline import _smooth_altitude
from .route_stats import GAIN_THRESHOLD_M, gain_loss
from .writer import normalize_name

# --- seuils (design « Automatiser la création de parcours », 3/12 ; à calibrer sur les routes du plan C) ---
SNAP_ALERT_M = 100.0
DETOUR_ALERT = 3.0
DETOUR_MIN_STRAIGHT_M = 200.0     # tronçon trop court pour juger un détour
GRADE_WINDOW_M = 100.0
GRADE_REFUSE_PCT = 25.0
GRADE_ALERT_PCT = 18.0
STEP_GRADE_PCT = 40.0             # marche : pente entre deux points voisins
TUNNEL_ALERT_M = 1000.0
TUNNEL_ALERT_SHARE = 0.10
FAST_ALERT_SHARE = 0.20
FAST_ROADS = ("trunk", "trunk_link", "primary", "primary_link")
DEFAULT_DEFERRED_MIN = (10.0, 30.0, 90.0)
DENYLIST_FILE = Path.home() / "OpenRide" / "privacy_denylist.txt"
REPORT_JSON = "precheck.json"
REPORT_MD = "precheck.md"

OK, ALERT, REFUSE = "ok", "alerte", "refus"
STATUS_OK, STATUS_ALERT, STATUS_REFUSED, STATUS_NETWORK = "ok", "alerte", "refus", "reseau"
STATUS_WORDS = {STATUS_OK: "ACCEPTÉE", STATUS_ALERT: "ACCEPTÉE AVEC ALERTES", STATUS_REFUSED: "REFUSÉE",
                STATUS_NETWORK: "RÉSEAU"}
AFTER_BUILD = ("eau : route jamais sous un lac, une rivière ou la mer hors des ponts (pack-check)",
               "ponts : tablier à l'altitude de la route (pack-check)",
               "sol sous la chaussée, rendu et captures (banc du PC)")


def _num(value: float, digits: int = 1) -> str:
    """Nombre à la française (virgule décimale)."""
    return f"{value:.{digits}f}".replace(".", ",")


def _km(s_m: float) -> str:
    return f"km {_num(s_m / 1000.0)}"


@dataclass
class Control:
    code: str
    etat: str                     # ok, alerte, refus
    raison: str
    km: float | None = None

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d["km"] is None:
            del d["km"]
        return d


@dataclass
class PrecheckResult:
    id: str
    nom: str
    statut: str = STATUS_OK
    controles: list[Control] = field(default_factory=list)
    mesures: dict[str, Any] = field(default_factory=dict)
    essais: int = 1
    # Trace calculée (jamais écrite dans les rapports) : sert à `route-prefetch`.
    points: list[tuple[float, float]] = field(default_factory=list, repr=False)
    alt_m: list[float] = field(default_factory=list, repr=False)

    def add(self, code: str, etat: str, raison: str, km: float | None = None) -> None:
        self.controles.append(Control(code, etat, raison, None if km is None else round(km, 2)))

    def settle(self) -> None:
        if self.statut == STATUS_NETWORK:
            return
        states = {c.etat for c in self.controles}
        self.statut = STATUS_REFUSED if REFUSE in states else STATUS_ALERT if ALERT in states else STATUS_OK

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "nom": self.nom, "statut": self.statut, "essais": self.essais,
                "controles": [c.as_dict() for c in self.controles], "mesures": self.mesures,
                "apres_construction": list(AFTER_BUILD)}

    def summary(self) -> str:
        """Une ligne : verdict et raisons des refus, sinon des alertes."""
        bad = [c for c in self.controles if c.etat == REFUSE] or [c for c in self.controles if c.etat == ALERT]
        if self.statut == STATUS_NETWORK:
            bad = [c for c in self.controles if c.code == "reseau"]
        why = " ; ".join(c.raison for c in bad)
        return f"{self.id} : {STATUS_WORDS[self.statut]}" + (f" : {why}" if why else "")


# --- zones privées (même format que la liste de pack-check, plan C PC1) -----------------------------------

def private_zones(text: str | None = None) -> list[tuple[float, float, float]]:
    """Zones `zone: lat, lon, rayon_km` de la liste privée (variable `PRIVACY_DENYLIST` puis fichier local)."""
    if text is None:
        parts = [os.environ.get("PRIVACY_DENYLIST", "")]
        if DENYLIST_FILE.is_file():
            parts.append(DENYLIST_FILE.read_text(encoding="utf-8"))
        text = "\n".join(parts)
    zones = []
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].strip()
        if line.startswith("zone:"):
            try:
                lat, lon, radius = (float(x) for x in line[5:].split(","))
            except ValueError:
                continue
            zones.append((lat, lon, radius))
    return zones


def _in_zones(lat: np.ndarray, lon: np.ndarray, zones: list[tuple[float, float, float]]) -> bool:
    for zl, zo, zr in zones:
        p1, p2 = np.radians(lat), math.radians(zl)
        dp, dl = p2 - p1, np.radians(zo - lon)
        a = np.sin(dp / 2) ** 2 + np.cos(p1) * math.cos(p2) * np.sin(dl / 2) ** 2
        d = 2 * rr.EARTH_R * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
        if np.any(d <= zr * 1000.0):
            return True
    return False


# --- trace : mêmes étapes que `route_recipe.build_climb`, en gardant ce qu'il faut pour juger ----------------

def _nearest(g: rr.RoadGraph, lat: float, lon: float) -> tuple[int | None, float]:
    best, best_d = None, math.inf
    for nid, (a, o) in g.coords.items():
        d = rr.haversine_m(lat, lon, a, o)
        if d < best_d:
            best, best_d = nid, d
    return best, best_d


def _edge_tags(response: dict[str, Any], unpaved_ok: bool) -> dict[tuple[int, int], dict[str, str]]:
    out: dict[tuple[int, int], dict[str, str]] = {}
    for el in response.get("elements", []):
        tags = el.get("tags") or {}
        if el.get("type") != "way" or not rr.way_allowed(tags, unpaved_ok):
            continue
        nodes = [int(n) for n in el.get("nodes") or []]
        for a, b in zip(nodes, nodes[1:]):
            out[(a, b)] = out[(b, a)] = tags
    return out


@dataclass
class _Routed:
    graph: rr.RoadGraph
    nodes: list[int]
    legs: list[list[int]]
    tags: dict[tuple[int, int], dict[str, str]]
    snaps_m: list[float]


def _route(recipe: rr.Recipe, fetch: Callable[[str], dict[str, Any]], res: PrecheckResult) -> _Routed | None:
    """Chemin permis par les points de passage, rectangle élargi s'il le faut (comme `rr._routed_graph`).

    Ajoute les contrôles « proximité » et « chemin » ; None si la route ne peut pas être tracée.
    """
    missing_leg: tuple[int, bool] | None = None
    last_response: dict[str, Any] = {}
    for margin in rr.BBOX_MARGINS_M:
        response = fetch(rr.roads_query(rr.bbox_around(recipe.waypoints, margin)))
        last_response = response
        g = rr.build_graph([response], unpaved_ok=recipe.unpaved)
        near = [_nearest(g, *wp) for wp in recipe.waypoints]
        off = [(k + 1, d) for k, (_, d) in enumerate(near) if d > rr.SNAP_MAX_M]
        if off:
            for k, d in off:
                where = "aucune route chargée" if math.isinf(d) else f"route permise la plus proche à {d:.0f} m"
                res.add("proximite", REFUSE, f"point {k} de la recette hors de toute route permise "
                                             f"({where}, au plus {rr.SNAP_MAX_M:.0f} m) : point à déplacer")
            return None
        ids = [n for n, _ in near]
        legs: list[list[int]] = []
        for k, (a, b) in enumerate(zip(ids, ids[1:])):
            try:
                legs.append(rr.shortest_path(g, a, b))
            except rr.NoPathError:
                missing_leg = (k + 1, False)
                break
        else:
            nodes = [ids[0]]
            for leg in legs:
                nodes.extend(leg[1:])
            return _Routed(g, nodes, legs, _edge_tags(response, recipe.unpaved), [d for _, d in near])
    k = missing_leg[0] if missing_leg else 1
    hint = ""
    if not recipe.unpaved:
        g2 = rr.build_graph([last_response], unpaved_ok=True)
        try:
            rr.route_nodes(g2, recipe.waypoints)
            hint = " ; un chemin existe par des routes non revêtues (unpaved = true)"
        except CompileError:
            pass
    res.add("chemin", REFUSE, f"aucun chemin routier permis entre le point {k} et le point {k + 1}, même à "
                              f"{rr.BBOX_MARGINS_M[-1] / 1000:.0f} km autour des points{hint} : point de passage "
                              "à ajouter ou à déplacer")
    return None


def _runs(flags: list[bool] | np.ndarray) -> list[tuple[int, int]]:
    """Suites [i, j) de points marqués."""
    out, i, n = [], 0, len(flags)
    while i < n:
        if not flags[i]:
            i += 1
            continue
        j = i
        while j < n and flags[j]:
            j += 1
        out.append((i, j))
        i = j
    return out


def _run_length(s: np.ndarray, i: int, j: int) -> float:
    a, b = max(i - 1, 0), min(j, len(s) - 1)
    return float(s[b] - s[a])


def _grade_window(s: np.ndarray, alt: np.ndarray, window: float = GRADE_WINDOW_M) -> tuple[float, float]:
    """Plus forte pente en valeur absolue (%) sur `window` m, et son abscisse de départ."""
    n = len(s)
    if n < 2 or s[-1] <= 0:
        return 0.0, 0.0
    j = np.searchsorted(s, s + window)
    ok = j < n
    if not ok.any():
        g = abs(alt[-1] - alt[0]) / s[-1] * 100.0
        return float(g), 0.0
    i = np.flatnonzero(ok)
    jj = j[ok]
    grades = np.abs(alt[jj] - alt[i]) / (s[jj] - s[i]) * 100.0
    k = int(np.argmax(grades))
    return float(grades[k]), float(s[i[k]])


def precheck_recipe(recipe: rr.Recipe, fetch: Callable[[str], dict[str, Any]], provider: ElevationProvider,
                    length_km: tuple[float, float] | None = None,
                    zones: list[tuple[float, float, float]] | None = None) -> PrecheckResult:
    """Pré-contrôle d'une recette. `NetworkError` et `CacheMissError` remontent (état RÉSEAU décidé par l'appelant)."""
    res = PrecheckResult(recipe.id, recipe.name)
    zones = private_zones() if zones is None else zones
    if zones and _in_zones(np.array([p[0] for p in recipe.waypoints]), np.array([p[1] for p in recipe.waypoints]),
                           zones):
        res.add("vie_privee", REFUSE, "un point de passage est dans une zone privée de la liste locale : "
                                      "route à abandonner ou à déplacer")
        res.settle()
        return res

    routed = _route(recipe, fetch, res)
    if routed is None:
        res.settle()
        return res
    g, nodes = routed.graph, routed.nodes
    far = [(k + 1, d) for k, d in enumerate(routed.snaps_m) if d > SNAP_ALERT_M]
    res.add("proximite", ALERT if far else OK,
            " ; ".join(f"point {k} à {d:.0f} m de la route permise la plus proche (alerte au-delà de "
                       f"{SNAP_ALERT_M:.0f} m)" for k, d in far)
            or f"chaque point à moins de {SNAP_ALERT_M:.0f} m d'une route permise")
    for k, leg in enumerate(routed.legs):
        (la, lo), (lb, ob) = recipe.waypoints[k], recipe.waypoints[k + 1]
        straight = rr.haversine_m(la, lo, lb, ob)
        along = rr.path_length_m([g.coords[n] for n in leg])
        if straight >= DETOUR_MIN_STRAIGHT_M and along > DETOUR_ALERT * straight:
            res.add("detour", ALERT, f"tronçon {k + 1} (point {k + 1} au point {k + 2}) : "
                                     f"{_num(along / straight)} fois la ligne droite : point de passage à ajouter ?")

    pairs = list(zip(nodes, nodes[1:]))
    seg_tags = [routed.tags.get(p, {}) for p in pairs]
    seg_off = [p in g.off_ground for p in pairs]
    coords = [g.coords[n] for n in nodes]
    pts, off = rr.resample_flagged(coords, seg_off)

    def flags_of(test: Callable[[dict[str, str]], bool]) -> np.ndarray:
        return np.array(rr.resample_flagged(coords, [test(t) for t in seg_tags])[1], dtype=bool)

    tunnel = flags_of(lambda t: t.get("tunnel", "no") != "no" or t.get("covered", "no") != "no")
    bridge = flags_of(lambda t: t.get("bridge", "no") != "no")
    fast = flags_of(lambda t: t.get("highway", "") in FAST_ROADS)
    unpaved = flags_of(lambda t: t.get("surface", "") in rr.UNPAVED)

    lat = np.array([p[0] for p in pts])
    lon = np.array([p[1] for p in pts])
    if zones and _in_zones(lat, lon, zones):
        res.add("vie_privee", REFUSE, "la route passe dans une zone privée de la liste locale : route à abandonner "
                                      "ou à déplacer")
        res.settle()
        return res

    dem = np.asarray(provider.elevations(lat, lon), dtype=float)
    if not np.all(np.isfinite(dem)):
        res.add("altitude", REFUSE, f"altitude absente du MNT sur {int((~np.isfinite(dem)).sum())} point(s) de la "
                                    "route")
        res.settle()
        return res
    gpx = np.asarray(rr.smooth_profile(rr.bridge_off_ground(pts, [float(a) for a in dem], off)), dtype=float)
    s = np.concatenate(([0.0], np.cumsum([rr.haversine_m(*a, *b) for a, b in zip(pts, pts[1:])])))
    length = float(s[-1])
    gain = gain_loss(list(gpx), GAIN_THRESHOLD_M)[0]
    res.points, res.alt_m = pts, [float(a) for a in gpx]

    # Source d'altitude : ce que fera `pipeline._route_altitude` à la compilation du GPX écrit.
    diff = np.abs(gpx - dem)
    outliers = diff > C.ALT_OUTLIER_M
    fraction = float(np.mean(outliers))
    game = gpx
    res.mesures.update({"length_m": round(length), "gain_m": round(gain),
                        "ecart_mnt_part": round(fraction, 4), "ecart_mnt_max_m": round(float(diff.max()), 1),
                        "source_altitude": "gpx"})
    if fraction > C.ALT_OUTLIER_FRACTION:
        game = _smooth_altitude(dem, s) if len(s) >= C.SAVGOL_WINDOW else dem
        dem_gain = gain_loss(list(game), GAIN_THRESHOLD_M)[0]
        res.mesures.update({"source_altitude": "mnt", "gain_mnt_m": round(dem_gain)})
        idx = np.flatnonzero(outliers)
        in_tunnel = bool(np.any(tunnel[idx]))
        where = f"du {_km(s[idx[0]])} au {_km(s[idx[-1]])}" + (" (tunnel)" if in_tunnel else "")
        res.add("source_altitude", REFUSE,
                f"{_num(fraction * 100)} % des points à plus de {C.ALT_OUTLIER_M:.0f} m du MNT (au plus "
                f"{C.ALT_OUTLIER_FRACTION * 100:.0f} %), {where} : le compilateur prendrait le MNT pour toute la "
                f"route, environ {dem_gain:.0f} m de dénivelé au lieu de {gain:.0f} m ; arrivée ou départ à "
                "déplacer hors du tunnel ou du pont", km=float(s[idx[0]]) / 1000.0)
    else:
        res.add("source_altitude", OK, f"altitude du GPX gardée ({_num(fraction * 100)} % des points à plus de "
                                       f"{C.ALT_OUTLIER_M:.0f} m du MNT, au plus {C.ALT_OUTLIER_FRACTION * 100:.0f} %)")

    # Références de la recette (± 5 %), ou à mesurer.
    ref_len, ref_gain = getattr(recipe, "ref_length_m", None), getattr(recipe, "ref_gain_m", None)
    if ref_len is None or ref_gain is None:
        res.add("reference", ALERT, f"références à mesurer : mesuré {length:.0f} m et {gain:.0f} m de dénivelé "
                                    "(à recopier dans ref_length_m et ref_gain_m après relecture)")
    else:
        bad = [f"{label} {got:.0f} m au lieu de {ref:.0f} m ± {rr.TOLERANCE * 100:.0f} %"
               for label, got, ref in (("longueur", length, ref_len), ("dénivelé", gain, ref_gain))
               if abs(got - ref) > rr.TOLERANCE * ref]
        res.add("reference", REFUSE if bad else OK,
                (" ; ".join(bad) + " : point de passage à corriger") if bad else
                f"longueur {length:.0f} m et dénivelé {gain:.0f} m à ± {rr.TOLERANCE * 100:.0f} % de la recette")

    # Pente du profil que le jeu roulera.
    grade, at_s = _grade_window(s, game)
    step = np.abs(np.diff(game)) / np.maximum(np.diff(s), 1e-6) * 100.0
    steps = np.flatnonzero((step > STEP_GRADE_PCT) & (np.diff(s) >= 1.0))
    clamped = int(np.count_nonzero(step > C.GRADE_LIMIT_PCT))
    res.mesures.update({"pente_max_pct": round(grade, 1), "marches": int(steps.size), "points_bornes": clamped})
    etat = REFUSE if grade > GRADE_REFUSE_PCT else ALERT if grade > GRADE_ALERT_PCT else OK
    res.add("pente", etat, f"pente maximale {_num(grade)} % sur {GRADE_WINDOW_M:.0f} m au {_km(at_s)} "
                           + (f"(au plus {GRADE_REFUSE_PCT:.0f} %)" if etat == REFUSE else
                              f"(alerte au-delà de {GRADE_ALERT_PCT:.0f} %)"), km=at_s / 1000.0)
    if steps.size:
        res.add("marches", REFUSE, f"{steps.size} marche(s) de plus de {STEP_GRADE_PCT:.0f} % entre deux points, "
                                   f"la première au {_km(s[steps[0]])}", km=float(s[steps[0]]) / 1000.0)

    # Tunnels et ponts.
    t_runs = _runs(tunnel)
    t_len = [_run_length(s, i, j) for i, j in t_runs]
    t_total = sum(t_len)
    res.mesures.update({"tunnels": len(t_runs), "tunnel_max_m": round(max(t_len, default=0.0)),
                        "tunnel_part": round(t_total / length, 4) if length else 0.0})
    if t_runs:
        k = int(np.argmax(t_len))
        long_one = t_len[k] > TUNNEL_ALERT_M or t_total > TUNNEL_ALERT_SHARE * length
        res.add("tunnels", ALERT if long_one else OK,
                f"{len(t_runs)} tunnel(s), le plus long {t_len[k]:.0f} m au {_km(s[t_runs[k][0]])}, "
                f"{_num(t_total / length * 100)} % de la route" +
                (f" (alerte au-delà de {TUNNEL_ALERT_M:.0f} m ou {TUNNEL_ALERT_SHARE * 100:.0f} %) : profil "
                 "interpolé entre les entrées, à regarder au banc" if long_one else ""),
                km=float(s[t_runs[k][0]]) / 1000.0)
    else:
        res.add("tunnels", OK, "aucun tunnel")
    b_runs = _runs(bridge)
    b_len = [_run_length(s, i, j) for i, j in b_runs]
    res.mesures.update({"ponts": len(b_runs), "pont_max_m": round(max(b_len, default=0.0))})
    res.add("ponts", OK, f"{len(b_runs)} pont(s)" + (f", le plus long {max(b_len):.0f} m ; tablier contrôlé après "
                                                     "construction (pack-check)" if b_runs else ""))

    # Voies.
    fast_share = float(fast.mean()) if len(fast) else 0.0
    unpaved_share = float(unpaved.mean()) if len(unpaved) else 0.0
    res.mesures.update({"voie_rapide_part": round(fast_share, 4), "non_revetu_part": round(unpaved_share, 4)})
    voies = (f"{_num(fast_share * 100, 0)} % en voie rapide (trunk, primary), "
             f"{_num(unpaved_share * 100, 0)} % non revêtu, sens uniques respectés")
    res.add("voies", ALERT if fast_share > FAST_ALERT_SHARE else OK,
            voies + (f" (alerte au-delà de {FAST_ALERT_SHARE * 100:.0f} % de voie rapide)"
                     if fast_share > FAST_ALERT_SHARE else ""))

    # Budget de longueur.
    if length_km:
        lo, hi = length_km
        out = not (lo * 1000 <= length <= hi * 1000)
        res.add("budget", ALERT if out else OK, f"longueur {_num(length / 1000)} km "
                                                f"{'hors de' if out else 'dans'} la plage {_num(lo, 0)} à {_num(hi, 0)} km")
    res.add("vie_privee", OK, "aucun point dans une zone de la liste locale" if zones else
            "aucune zone privée configurée (liste locale vide)")
    res.settle()
    return res


# --- file des routes et reprises différées (lot NR2) ------------------------------------------------------

def run_queue(ids: list[str], work: Callable[[str, int], PrecheckResult], delays_s: tuple[float, ...],
              sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
              log: Log = stderr_log) -> dict[str, PrecheckResult]:
    """Joue `work(id, essai)` pour chaque route ; une route en RÉSEAU est remise en fin de file et rejouée après
    `delays_s[0]`, puis `delays_s[1]`… Une route n'arrête jamais les autres. Ordre des résultats : celui de `ids`."""
    results: dict[str, PrecheckResult] = {}
    queue: list[tuple[float, str, int]] = [(0.0, rid, 1) for rid in ids]
    while queue:
        now = clock()
        ready = [q for q in queue if q[0] <= now]
        if not ready:   # rien de prêt : attendre la plus proche, puis la jouer
            first = min(queue, key=lambda q: q[0])
            wait = first[0] - now
            log(f"reprise différée : attente de {wait / 60:.0f} min")
            sleep(wait)
            ready = [first]
        item = ready[0]
        queue.remove(item)
        _, rid, attempt = item
        res = work(rid, attempt)
        res.essais = attempt
        results[rid] = res
        if res.statut == STATUS_NETWORK and attempt <= len(delays_s):
            delay = delays_s[attempt - 1]
            log(f"  {rid} : RÉSEAU, rejouée dans {delay / 60:.0f} min (reprise {attempt}/{len(delays_s)})")
            queue.append((clock() + delay, rid, attempt + 1))
    return {rid: results[rid] for rid in ids}


def network_result(recipe: rr.Recipe, exc: CompileError) -> PrecheckResult:
    res = PrecheckResult(recipe.id, recipe.name, statut=STATUS_NETWORK)
    kind = "donnée absente du cache (--offline)" if isinstance(exc, CacheMissError) else "serveur injoignable"
    res.add("reseau", REFUSE, f"{kind} : {exc} ; pas une faute de la recette, à rejouer")
    return res


def precheck_safe(recipe: rr.Recipe, fetch: Callable[[str], dict[str, Any]], provider: ElevationProvider,
                  **kw: Any) -> PrecheckResult:
    try:
        return precheck_recipe(recipe, fetch, provider, **kw)
    except (NetworkError, CacheMissError) as exc:
        return network_result(recipe, exc)
    except CompileError as exc:   # donnée refusée (cache illisible, MNT…) : un refus en mots, jamais un arrêt
        res = PrecheckResult(recipe.id, recipe.name)
        res.add("erreur", REFUSE, str(exc))
        res.settle()
        return res


def select_recipes(source: Path, only: list[str] | None) -> list[rr.Recipe]:
    recipes = rr.load_recipes(source)
    if only:
        wanted = {normalize_name(o) for o in only}
        unknown = wanted - {r.id for r in recipes}
        if unknown:
            raise CompileError(f"route(s) inconnue(s) dans {source.name} : {', '.join(sorted(unknown))}")
        recipes = [r for r in recipes if r.id in wanted]
    if not recipes:
        raise CompileError(f"aucune recette dans {source}")
    return recipes


# --- rapports ----------------------------------------------------------------------------------------------

def route_markdown(res: PrecheckResult) -> str:
    lines = [f"# Pré-contrôle : {res.nom} ({res.id})", "", f"Verdict : **{STATUS_WORDS[res.statut]}**"
             + (f" (essai {res.essais})" if res.essais > 1 else ""), ""]
    lines += ["| Contrôle | État | Raison |", "| --- | --- | --- |"]
    for c in res.controles:
        lines.append(f"| {c.code} | {c.etat.upper()} | {c.raison.replace('|', '/')} |")
    if res.mesures:
        lines += ["", "Mesures : " + ", ".join(f"{k} = {v}" for k, v in res.mesures.items())]
    lines += ["", "Reste après construction : " + " ; ".join(AFTER_BUILD) + "."]
    return "\n".join(lines) + "\n"


def batch_markdown(results: list[PrecheckResult], source: str) -> str:
    counts = {k: sum(r.statut == k for r in results) for k in STATUS_WORDS}
    lines = [f"# Pré-contrôle des routes : {source}", "",
             f"{len(results)} route(s) : {counts[STATUS_OK]} acceptée(s), {counts[STATUS_ALERT]} avec alertes, "
             f"{counts[STATUS_REFUSED]} refusée(s), {counts[STATUS_NETWORK]} en RÉSEAU.", "",
             "| Route | Verdict | Longueur | Dénivelé | Pente max | Raisons |", "| --- | --- | --- | --- | --- | --- |"]
    for r in results:
        m = r.mesures
        length = f"{_num(m['length_m'] / 1000)} km" if "length_m" in m else "—"
        gain = f"{m['gain_m']} m" if "gain_m" in m else "—"
        grade = f"{_num(m['pente_max_pct'])} %" if "pente_max_pct" in m else "—"
        why = r.summary().split(" : ", 2)[2] if r.summary().count(" : ") >= 2 else ""
        lines.append(f"| {r.nom} ({r.id}) | {STATUS_WORDS[r.statut]} | {length} | {gain} | {grade} | "
                     f"{why.replace('|', '/')} |")
    return "\n".join(lines) + "\n"


def write_reports(out_dir: Path, results: list[PrecheckResult], source: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for r in results:
        d = out_dir / r.id
        d.mkdir(parents=True, exist_ok=True)
        (d / REPORT_JSON).write_text(json.dumps(r.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (d / REPORT_MD).write_text(route_markdown(r), encoding="utf-8")
    batch = {"source": source, "routes": [r.as_dict() for r in results]}
    (out_dir / REPORT_JSON).write_text(json.dumps(batch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / REPORT_MD).write_text(batch_markdown(results, source), encoding="utf-8")


def parse_delays(text: str | None) -> tuple[float, ...]:
    """`10,30,90` (minutes) → secondes ; `0` ou vide : aucune reprise différée."""
    if text is None:
        return tuple(m * 60.0 for m in DEFAULT_DEFERRED_MIN)
    try:
        values = [float(x) for x in text.replace(" ", "").split(",") if x]
    except ValueError as exc:
        raise CompileError(f"--reprises-differees : minutes séparées par des virgules attendues ({text})") from exc
    if any(v < 0 for v in values):
        raise CompileError("--reprises-differees : minutes positives attendues")
    return tuple(v * 60.0 for v in values if v > 0)


def parse_length_range(text: str | None) -> tuple[float, float] | None:
    if not text:
        return None
    try:
        lo, hi = (float(x) for x in text.split(","))
    except ValueError as exc:
        raise CompileError(f"--longueur-km : MIN,MAX en km attendu ({text})") from exc
    if not 0 <= lo < hi:
        raise CompileError("--longueur-km : 0 ≤ MIN < MAX attendu")
    return lo, hi


# --- préchargement (lot NR2) --------------------------------------------------------------------------------

def gpx_of(res: PrecheckResult) -> str:
    """GPX de la trace pré-contrôlée (même texte que `route-pack-build`)."""
    recipe = rr.Recipe(id=res.id, name=res.nom, region="", country="", waypoints=[], ref_length_m=0.0,
                       ref_gain_m=0.0)
    climb = rr.BuiltClimb(recipe, res.points, res.alt_m, 0.0, 0.0)
    return rr.gpx_text(climb)


def prefetch_route(res: PrecheckResult, source: Path, build: Callable[[Path, Path], None],
                   archive: Path | None, used: list[Path]) -> None:
    """Compile la route dans un dossier jetable (en ligne) : MNT, couverture du sol et couches OSM du parcours
    entrent dans le cache, pour une construction de nuit en `--offline`. `build(gpx, dossier)` compile."""
    with tempfile.TemporaryDirectory(prefix="openride-prefetch-") as tmp:
        folder = Path(tmp) / normalize_name(source.name)
        folder.mkdir()
        meta = source / rr.PACK_FILE
        if meta.is_file():   # mêmes couches que la construction du pack (`layers` du pack.toml)
            shutil.copyfile(meta, folder / rr.PACK_FILE)
        gpx = folder / f"{res.id}.gpx"
        gpx.write_text(gpx_of(res), encoding="utf-8")
        build(gpx, Path(tmp) / "routes")
    if archive is not None:
        dest = archive / res.id / "osm"
        dest.mkdir(parents=True, exist_ok=True)
        for p in used:
            if p.is_file():
                shutil.copyfile(p, dest / p.name)
        (archive / res.id / REPORT_JSON).write_text(json.dumps(res.as_dict(), indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8")


# --- commandes `route-precheck` et `route-prefetch` (branchées par cli.py) ------------------------------------

def add_parsers(sub: Any) -> None:
    for cmd, helptext in (("route-precheck", "pré-contrôle des recettes sans le jeu : proximité, source d'altitude, "
                                              "longueur, dénivelé, pente, tunnels, voies, vie privée (lot NR1)"),
                          ("route-prefetch", "pré-contrôle puis remplissage du cache (routes, MNT, couches) pour une "
                                              "construction de nuit en --offline (lot NR2)")):
        rpc = sub.add_parser(cmd, help=helptext)
        rpc.add_argument("pack", help="pack livré (cols_celebres) ou dossier de recettes .toml")
        rpc.add_argument("--only", help="seulement ces routes, séparées par des virgules (identifiants des recettes)")
        rpc.add_argument("--reprises-differees", default=None, metavar="MIN,MIN,…",
                         help="route en panne de réseau rejouée après ces minutes (défaut : 10,30,90 ; 0 : jamais)")
        rpc.add_argument("--longueur-km", default=None, metavar="MIN,MAX",
                         help="plage de longueur du pack : alerte en dehors")
        if cmd == "route-precheck":
            rpc.add_argument("--out", type=Path, default=None,
                             help="dossier des rapports : precheck.json et precheck.md du lot et de chaque route")
            rpc.add_argument("--offline", action="store_true",
                             help="interdit le réseau : routes OSM et tuiles d'altitude doivent être en cache")
        else:
            rpc.add_argument("--archive", type=Path, default=None,
                             help="copie les réponses OpenStreetMap et le rapport de chaque route dans "
                                  "DOSSIER/<id>/ (rejouer une route ailleurs, sans réseau)")


def _precheck_run(args: argparse.Namespace, offline: bool, after=None) -> tuple[list, int]:
    """Pré-contrôle des recettes avec reprises différées ; `after(res)` sur chaque route acceptée."""
    from . import cli
    from . import osm as OSM
    from .route_recipe import pack_dir
    source = pack_dir(args.pack)
    only = [o.strip() for o in args.only.split(",") if o.strip()] if args.only else None
    recipes = {r.id: r for r in select_recipes(source, only)}
    delays = parse_delays(args.reprises_differees)
    length_km = parse_length_range(args.longueur_km)
    client = cli.make_osm_client(offline)
    # Relief du pack (clé `relief` du pack.toml, lot RL4, plan C) quand ce compilateur le connaît : la bascule sur
    # le MNT se juge contre le relief que la construction prendra.
    from . import route_pack
    relief = route_pack.pack_relief(source) if hasattr(route_pack, "pack_relief") else None
    if relief not in (None, "copernicus") and hasattr(cli, "make_relief_provider"):
        provider = cli.make_relief_provider(offline, relief)
    else:
        provider = cli.make_provider(offline)
    zones = private_zones()

    def work(rid: str, attempt: int):
        with OSM.record_used() as used:
            res = precheck_safe(recipes[rid], client.fetch_query, provider, length_km=length_km, zones=zones)
            if after is not None and res.statut in (STATUS_OK, STATUS_ALERT):
                try:
                    after(res, source, used)
                except CompileError as exc:
                    if isinstance(exc, (NetworkError, CacheMissError)):
                        return network_result(recipes[rid], exc)
                    res.add("prechargement", REFUSE, f"construction d'essai refusée : {exc}")
                    res.settle()
                except Exception as exc:  # noqa: BLE001 - une route n'arrête jamais les autres
                    res.add("prechargement", REFUSE, f"erreur interne de la construction d'essai : "
                                                        f"{type(exc).__name__}: {exc}")
                    res.settle()
        return res

    results = list(run_queue(list(recipes), work, delays).values())
    for r in results:
        print(r.summary())
    statuses = {r.statut for r in results}
    code = (EXIT_INPUT if STATUS_REFUSED in statuses else EXIT_NETWORK if STATUS_NETWORK in statuses
            else EXIT_OK)
    return results, code


def cmd_route_precheck(args: argparse.Namespace) -> int:
    results, code = _precheck_run(args, args.offline)
    if args.out:
        out = Path(args.out).expanduser()
        write_reports(out, results, str(args.pack))
        print(f"Rapports écrits dans {out}")
    return code


def cmd_route_prefetch(args: argparse.Namespace) -> int:
    from . import cli
    archive = Path(args.archive).expanduser() if args.archive else None

    def compile_gpx(gpx: Path, routes_dir: Path) -> None:
        cli.cmd_build(argparse.Namespace(gpx=gpx, name=None, out=routes_dir, out_and_back=False, force=True,
                                         layers=None, offline=False, no_surface=False, no_horizon=False, biome=None,
                                         variant=None))

    def after(res, source, used) -> None:
        prefetch_route(res, source, compile_gpx, archive, used)
        print(f"{res.id} : cache rempli (construction possible en --offline)")

    _, code = _precheck_run(args, False, after=after)
    return code


COMMANDS = {"route-precheck": cmd_route_precheck, "route-prefetch": cmd_route_prefetch}
