"""Recettes de parcours et construction d'un pack depuis OpenStreetMap (lot O16).

Une recette (`<id>.toml`) décrit une montée publique et célèbre par quelques points de passage
(coordonnées arrondies à 4 décimales) et des valeurs de référence ; aucune trace n'est recopiée.
`build_pack` :

1. télécharge par Overpass (cache `~/OpenRide/Cache/compilateur/osm/`, comme les couches OSM) les routes
   ouvertes aux vélos autour des points : `highway` hors autoroute, sans `bicycle=no` ni accès
   interdit, routes non revêtues exclues sauf `unpaved = true` dans la recette ; les pistes et
   sentiers (`track`, `path`) non revêtus restent exclus même alors (ils coupaient les lacets de
   Khardung La et d'Abra Málaga, lot HP2) ; les sens uniques sont respectés ;
2. accroche chaque point au nœud routier le plus proche (au plus `SNAP_MAX_M`, sinon refus) et
   relie les points successifs par le plus court chemin (Dijkstra). Les routes sont chargées dans
   un rectangle élargi de `BBOX_MARGINS_M[0]` autour des points ; sans chemin, le rectangle est
   élargi à la marge suivante (route de col en lacets qui sort du premier rectangle, lot HP1). Un
   refus dit quel tronçon manque et s'il passerait par des routes non revêtues (`unpaved = true`) ;
3. ré-échantillonne tous les `STEP_M` mètres, prend l'altitude du MNT (Copernicus par défaut), la
   remplace par une interpolation linéaire entre les deux entrées dans les tunnels et sur les ponts
   (le MNT y donne la montagne ou le fond de vallée, pas la route) et contrôle longueur et dénivelé
   positif à ± 5 % de la référence (sinon refus, point à corriger). Le dénivelé contrôlé est mesuré
   sur le profil moyenné sur `GAIN_SMOOTH_M` : dans des lacets serrés, le MNT à 30 m voit le talus
   au-dessus puis en dessous de la route à chaque virage et ajouterait 10 à 20 % de montée fictive.
   Le GPX écrit reçoit ce même profil moyenné, que le jeu roule ;
4. écrit un GPX par col et sa fiche `.toml` (crédits OpenStreetMap) dans un dossier de pack
   installable par `route-pack-install` (lot O15).

Les recettes livrées sont dans `openride_compiler/route_packs/<pack>/` (installées avec le paquet).
"""

from __future__ import annotations

import heapq
import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .cache import Log, stderr_log
from .elevation import ElevationProvider
from .errors import CompileError
from .route_stats import GAIN_THRESHOLD_M, LibraryError, check_library, gain_loss
from .writer import normalize_name

BUILTIN_PACKS_DIR = Path(__file__).resolve().parent / "route_packs"
PACK_FILE = "pack.toml"
OSM_CREDITS = "© contributeurs OpenStreetMap, ODbL ; altitude Copernicus GLO-30"
BBOX_MARGIN_M = 1500.0
BBOX_MARGINS_M = (BBOX_MARGIN_M, 6000.0)   # marges essayées dans l'ordre (lot HP1)
SNAP_MAX_M = 250.0
STEP_M = 10.0
TOLERANCE = 0.05
GAIN_SMOOTH_M = 300.0   # moyenne glissante du profil avant le calcul du dénivelé contrôlé
EARTH_R = 6371008.8

# Routes retenues ; revêtement non goudronné seulement avec `unpaved = true` ; `track` et `path` seulement revêtus.
HIGHWAYS = ("trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary",
            "tertiary_link", "unclassified", "residential", "living_street", "service", "road", "cycleway",
            "track", "path")
UNPAVED = {"unpaved", "gravel", "fine_gravel", "dirt", "earth", "ground", "grass", "mud", "sand", "compacted",
           "pebblestone", "rock"}
PAVED_TRACK = ("asphalt", "paved", "concrete")   # piste ou sentier retenu seulement avec ce revêtement
RECIPE_KEYS = {"name", "description", "region", "country", "tags", "waypoints", "ref_length_m", "ref_gain_m",
               "side", "unpaved", "credits", "hors_paquet", "aller_retour", "longueur_visee_km"}


@dataclass
class Recipe:
    id: str
    name: str
    region: str
    country: str
    waypoints: list[tuple[float, float]]
    ref_length_m: float | None      # None : référence « à mesurer » (lot PC2a, `route-pack-build --mesurer`)
    ref_gain_m: float | None
    tags: list[str] = field(default_factory=list)
    description: str = ""
    side: str = ""
    unpaved: bool = False
    held: str = ""                  # `hors_paquet = "raison"` : route refusée gardée hors du paquet (3/12)
    out_and_back: bool = False      # `aller_retour = true` : la route refait voulu la même chaussée (10/12)
    target_km: float | None = None  # `longueur_visee_km` : longueur demandée, contrôlée au pré-contrôle (10/12)


def load_recipe(path: Path) -> Recipe:
    """Lit et contrôle une recette ; `CompileError` avec le nom du fichier sinon."""
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise CompileError(f"recette {path.name} illisible : {exc}") from exc

    def bad(msg: str) -> CompileError:
        return CompileError(f"recette {path.name} : {msg}")

    unknown = sorted(set(data) - RECIPE_KEYS)
    if unknown:
        raise bad(f"clé(s) inconnue(s) : {', '.join(unknown)}")
    for key in ("name", "region", "country"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise bad(f"{key} : texte non vide attendu")
    wps = data.get("waypoints")
    if not isinstance(wps, list) or len(wps) < 2:
        raise bad("waypoints : au moins deux points [lat, lon] (départ et sommet)")
    points = []
    for wp in wps:
        if (not isinstance(wp, list) or len(wp) != 2 or not all(isinstance(v, (int, float)) for v in wp)
                or not (-90 <= wp[0] <= 90 and -180 <= wp[1] <= 180)):
            raise bad(f"waypoints : point invalide {wp!r}")
        if any(round(v, 4) != v for v in wp):
            raise bad(f"waypoints : coordonnées arrondies à 4 décimales attendues, pas {wp!r}")
        points.append((float(wp[0]), float(wp[1])))
    # Les deux références sont absentes ensemble (route nouvelle, à mesurer sur le PC) ou présentes ensemble.
    present = [k for k in ("ref_length_m", "ref_gain_m") if k in data]
    if len(present) == 1:
        raise bad("ref_length_m et ref_gain_m : les deux ou aucune (aucune = à mesurer)")
    for key in present:
        if not isinstance(data[key], (int, float)) or isinstance(data[key], bool) or data[key] <= 0:
            raise bad(f"{key} : nombre positif attendu")
    held = data.get("hors_paquet", "")
    if not isinstance(held, str) or ("hors_paquet" in data and not held.strip()):
        raise bad("hors_paquet : raison écrite attendue (route refusée gardée hors du paquet)")
    if "aller_retour" in data and not isinstance(data["aller_retour"], bool):
        raise bad("aller_retour : true ou false attendu")
    target = data.get("longueur_visee_km")
    if target is not None and (not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0):
        raise bad("longueur_visee_km : nombre positif attendu")
    tags = data.get("tags", [])
    try:
        check_library({"tags": tags, "region": f"{data['region']}, {data['country']}"})
    except LibraryError as exc:
        raise bad(str(exc)) from exc
    return Recipe(id=normalize_name(path.stem), name=data["name"].strip(), region=data["region"].strip(),
                  country=data["country"].strip(), waypoints=points,
                  ref_length_m=float(data["ref_length_m"]) if present else None,
                  ref_gain_m=float(data["ref_gain_m"]) if present else None, tags=sorted({t.lower() for t in tags}),
                  description=str(data.get("description", "")).strip(), side=str(data.get("side", "")).strip(),
                  unpaved=bool(data.get("unpaved", False)), held=held.strip(),
                  out_and_back=bool(data.get("aller_retour", False)),
                  target_km=float(target) if target is not None else None)


def pack_dir(name_or_path: str | Path) -> Path:
    """Dossier de recettes : chemin existant, sinon pack livré `route_packs/<nom>/`."""
    p = Path(name_or_path)
    if p.is_dir():
        return p
    builtin = BUILTIN_PACKS_DIR / str(name_or_path)
    if builtin.is_dir():
        return builtin
    known = sorted(d.name for d in BUILTIN_PACKS_DIR.iterdir() if d.is_dir()) if BUILTIN_PACKS_DIR.is_dir() else []
    raise CompileError(f"pack de recettes introuvable : {name_or_path} (livrés : {', '.join(known) or 'aucun'})")


def load_recipes(folder: Path) -> list[Recipe]:
    return [load_recipe(p) for p in sorted(Path(folder).glob("*.toml")) if p.name != PACK_FILE]


# --- Géométrie ---------------------------------------------------------------------------------

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


def bbox_around(points: list[tuple[float, float]], margin_m: float = BBOX_MARGIN_M) -> tuple[float, ...]:
    lats, lons = [p[0] for p in points], [p[1] for p in points]
    dlat = math.degrees(margin_m / EARTH_R)
    dlon = dlat / max(0.05, math.cos(math.radians(sum(lats) / len(lats))))
    return (round(min(lats) - dlat, 4), round(min(lons) - dlon, 4),
            round(max(lats) + dlat, 4), round(max(lons) + dlon, 4))


def roads_query(bbox: tuple[float, ...]) -> str:
    s, w, n, e = bbox
    return (f'[out:json][timeout:120];\nway["highway"~"^({"|".join(HIGHWAYS)})$"]'
            f"({s:.4f},{w:.4f},{n:.4f},{e:.4f});\nout body geom;\n")


# --- Graphe routier ----------------------------------------------------------------------------

def way_allowed(tags: dict[str, str], unpaved_ok: bool) -> bool:
    hw = tags.get("highway", "")
    if hw not in HIGHWAYS:
        return False
    bicycle = tags.get("bicycle", "")
    if bicycle == "no" or bicycle == "use_sidepath":
        return False
    if tags.get("access") in ("no", "private") and bicycle not in ("yes", "designated", "permissive"):
        return False
    if tags.get("motorroad") == "yes" and bicycle not in ("yes", "designated"):
        return False
    surface = tags.get("surface", "")
    # Une piste ou un sentier n'est jamais la route d'un col, même avec `unpaved = true` (lot HP2) :
    # la clé ouvre les routes au revêtement non goudronné, pas les raccourcis entre les lacets.
    if hw in ("track", "path") and surface not in PAVED_TRACK:
        return False
    return unpaved_ok or surface not in UNPAVED


def _oneway(tags: dict[str, str]) -> int:
    """1 : sens de la voie seulement, -1 : sens inverse, 0 : deux sens (vélos)."""
    if tags.get("oneway:bicycle") == "no" or tags.get("cycleway") == "opposite":
        return 0
    ow = tags.get("oneway", "")
    if ow in ("yes", "true", "1") or tags.get("junction") == "roundabout":
        return 1
    return -1 if ow == "-1" else 0


def _off_ground(tags: dict[str, str]) -> bool:
    """Tunnel, galerie couverte ou pont : la route n'y suit pas le sol du MNT."""
    return (tags.get("tunnel", "no") != "no" or tags.get("covered", "no") != "no"
            or tags.get("bridge", "no") != "no")


@dataclass
class RoadGraph:
    coords: dict[int, tuple[float, float]] = field(default_factory=dict)
    adj: dict[int, list[tuple[int, float]]] = field(default_factory=dict)
    off_ground: set[tuple[int, int]] = field(default_factory=set)   # arêtes en tunnel ou sur un pont

    def add_edge(self, a: int, b: int) -> None:
        d = haversine_m(*self.coords[a], *self.coords[b])
        self.adj.setdefault(a, []).append((b, d))
        self.adj.setdefault(b, [])


def build_graph(responses: list[dict[str, Any]], unpaved_ok: bool = False) -> RoadGraph:
    """Graphe orienté des routes permises, depuis des réponses Overpass `out body geom`."""
    g = RoadGraph()
    for resp in responses:
        for el in resp.get("elements", []):
            if el.get("type") != "way" or not way_allowed(el.get("tags") or {}, unpaved_ok):
                continue
            nodes, geom = el.get("nodes") or [], el.get("geometry") or []
            if len(nodes) != len(geom) or len(nodes) < 2:
                continue
            for nid, pt in zip(nodes, geom):
                g.coords[int(nid)] = (float(pt["lat"]), float(pt["lon"]))
            direction = _oneway(el.get("tags") or {})
            off = _off_ground(el.get("tags") or {})
            for a, b in zip(nodes, nodes[1:]):
                if off:
                    g.off_ground.update({(int(a), int(b)), (int(b), int(a))})
                if direction >= 0:
                    g.add_edge(int(a), int(b))
                if direction <= 0:
                    g.add_edge(int(b), int(a))
    return g


def snap(g: RoadGraph, lat: float, lon: float, max_m: float = SNAP_MAX_M) -> int:
    best, best_d = None, math.inf
    for nid, (a, o) in g.coords.items():
        d = haversine_m(lat, lon, a, o)
        if d < best_d:
            best, best_d = nid, d
    if best is None or best_d > max_m:
        # Position de la route permise la plus proche (lot PC2b) : la finition déplace le point là, sans deviner.
        where = (f"{best_d:.0f} m, en ({g.coords[best][0]:.4f}, {g.coords[best][1]:.4f})" if best is not None
                 else "aucune route chargée")
        raise CompileError(f"point de passage ({lat:.4f}, {lon:.4f}) hors de toute route permise "
                           f"(route la plus proche : {where}, au plus {max_m:.0f} m)")
    return best


def shortest_path(g: RoadGraph, start: int, goal: int) -> list[int]:
    dist, prev = {start: 0.0}, {}
    heap = [(0.0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == goal:
            break
        if d > dist.get(u, math.inf):
            continue
        for v, w in g.adj.get(u, []):
            nd = d + w
            if nd < dist.get(v, math.inf):
                dist[v], prev[v] = nd, u
                heapq.heappush(heap, (nd, v))
    if goal not in dist:
        raise NoPathError("aucun chemin routier permis entre deux points de passage successifs")
    path = [goal]
    while path[-1] != start:
        path.append(prev[path[-1]])
    return path[::-1]


class NoPathError(CompileError):
    """Pas de chemin permis entre deux points de passage successifs."""


def route_nodes(g: RoadGraph, waypoints: list[tuple[float, float]]) -> list[int]:
    """Nœuds du graphe passant par les points de passage dans l'ordre."""
    ids, off = [], []
    for wp in waypoints:   # tous les points hors route d'un coup (lot PC2b), pas seulement le premier
        try:
            ids.append(snap(g, *wp))
        except CompileError as exc:
            off.append(str(exc))
    if off:
        raise CompileError(" ; ".join(off))
    nodes: list[int] = [ids[0]]
    for k, (a, b) in enumerate(zip(ids, ids[1:])):
        try:
            nodes.extend(shortest_path(g, a, b)[1:])
        except NoPathError as exc:
            (la, lo), (lb, ob) = waypoints[k], waypoints[k + 1]
            raise NoPathError(f"{exc} (tronçon {k + 1}, de ({la:.4f}, {lo:.4f}) à ({lb:.4f}, {ob:.4f}))") from None
    return nodes


def _routed_graph(recipe: Recipe, fetch: Callable[[str], dict[str, Any]]) -> tuple[RoadGraph, list[int]]:
    """Graphe et nœuds du parcours : rectangle de BBOX_MARGINS_M[0], puis des marges suivantes s'il faut."""
    for margin in BBOX_MARGINS_M:
        response = fetch(roads_query(bbox_around(recipe.waypoints, margin)))
        g = build_graph([response], unpaved_ok=recipe.unpaved)
        try:
            return g, route_nodes(g, recipe.waypoints)
        except NoPathError as exc:
            error = exc
    if not recipe.unpaved:   # diagnostic : chemin par des routes non revêtues ?
        try:
            route_nodes(build_graph([response], unpaved_ok=True), recipe.waypoints)
        except CompileError:
            pass
        else:
            raise CompileError(f"{error} ; un chemin existe par des routes non revêtues (unpaved = true)")
    raise CompileError(f"{error} ; même à {BBOX_MARGINS_M[-1] / 1000:.0f} km des points (point de passage à ajouter)")


def route_through(g: RoadGraph, waypoints: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Suite de (lat, lon) passant par les points de passage dans l'ordre."""
    return [g.coords[n] for n in route_nodes(g, waypoints)]


def resample_flagged(points: list[tuple[float, float]], flags: list[bool],
                     step_m: float = STEP_M) -> tuple[list[tuple[float, float]], list[bool]]:
    """Ré-échantillonne ; `flags[i]` marque le segment i → i+1, repris par chaque point créé dessus.

    Un point d'origine retombant juste sur un sommet hérite du segment qui y arrive.
    """
    out, out_flags = [points[0]], [False]
    carry = 0.0
    for (la0, lo0), (la1, lo1), flag in zip(points, points[1:], flags):
        seg = haversine_m(la0, lo0, la1, lo1)
        if seg <= 0:
            continue
        pos = step_m - carry
        while pos <= seg:
            t = pos / seg
            out.append((la0 + (la1 - la0) * t, lo0 + (lo1 - lo0) * t))
            out_flags.append(flag)
            pos += step_m
        carry = seg - (pos - step_m)
    if out[-1] != points[-1]:
        out.append(points[-1])
        out_flags.append(False)
    return out, out_flags


def resample(points: list[tuple[float, float]], step_m: float = STEP_M) -> list[tuple[float, float]]:
    return resample_flagged(points, [False] * (len(points) - 1), step_m)[0]


PORTAL_M = 150.0        # lot MR12 : portée de la recherche d'un point d'appui hors de l'abord d'un tunnel ou d'un pont
PORTAL_GRADE_PCT = 15.0  # pente d'un pas, à l'abord interpolé, au-delà de laquelle le point d'appui est cherché plus loin


def _max_step_grade(s: list[float], alt: list[float], lo: int, hi: int) -> float:
    return max((abs(alt[k + 1] - alt[k]) / (s[k + 1] - s[k]) * 100.0 for k in range(lo, hi)
                if s[k + 1] - s[k] > 0.5), default=0.0)


def _interpolated(s: list[float], alt: list[float], a: int, b: int) -> list[float]:
    out = list(alt)
    for k in range(a + 1, b):
        t = (s[k] - s[a]) / (s[b] - s[a])
        out[k] = alt[a] + (alt[b] - alt[a]) * t
    return out


def bridge_off_ground(points: list[tuple[float, float]], alt: list[float], flags: list[bool]) -> list[float]:
    """Altitude interpolée (selon la distance) entre les deux points au sol qui encadrent chaque
    suite de points en tunnel ou sur un pont ; une suite touchant une extrémité garde le MNT.

    Lot MR12 (cap de Formentor, 9/12) : à l'abord d'un tunnel, la tranchée sous la falaise est plus étroite que la
    maille du MNT, qui y lit la montagne du dessus (100 m de mieux en 140 m, « pente 33 % » au pré-contrôle). Quand
    l'abord interpolé garde un pas de plus de `PORTAL_GRADE_PCT`, les points d'appui sont cherchés jusqu'à `PORTAL_M`
    de part et d'autre, là où la pente la plus forte des abords devient la plus faible (au plus près à égalité). Un
    tunnel ou un pont ordinaire, sous ce seuil, ne change pas."""
    out = list(alt)
    s = [0.0]
    for a, b in zip(points, points[1:]):
        s.append(s[-1] + haversine_m(*a, *b))
    i, n = 0, len(out)
    while i < n:
        if not flags[i]:
            i += 1
            continue
        j = i
        while j < n and flags[j]:
            j += 1
        a, b = i - 1, j          # points au sol encadrant la suite [i, j)
        if a >= 0 and b < n and s[b] > s[a]:
            cand_a = [a]
            while cand_a[-1] > 0 and not flags[cand_a[-1] - 1] and s[a] - s[cand_a[-1] - 1] <= PORTAL_M:
                cand_a.append(cand_a[-1] - 1)
            cand_b = [b]
            while cand_b[-1] < n - 1 and not flags[cand_b[-1] + 1] and s[cand_b[-1] + 1] - s[b] <= PORTAL_M:
                cand_b.append(cand_b[-1] + 1)
            lo, hi = cand_a[-1], cand_b[-1]
            best = (_max_step_grade(s, _interpolated(s, out, a, b), lo, hi), 0.0, a, b)
            if best[0] > PORTAL_GRADE_PCT:
                for ka in cand_a:
                    for kb in cand_b:
                        g = _max_step_grade(s, _interpolated(s, out, ka, kb), lo, hi)
                        cand = (round(g, 1), (s[a] - s[ka]) + (s[kb] - s[b]), ka, kb)
                        if cand < best:
                            best = cand
            a, b = best[2], best[3]
            out = _interpolated(s, out, a, b)
        i = j
    return out


def path_length_m(points: list[tuple[float, float]]) -> float:
    return sum(haversine_m(*a, *b) for a, b in zip(points, points[1:]))


# --- Construction ------------------------------------------------------------------------------

@dataclass
class BuiltClimb:
    recipe: Recipe
    points: list[tuple[float, float]]
    alt_m: list[float]
    length_m: float
    gain_m: float


def tolerance_m(ref_m: float, tolerance: float = TOLERANCE) -> float:
    """Écart admis autour d'une référence : `tolerance` de la référence, et jamais moins que le pas d'arrondi de
    `measure_value` (10 m sous 1 km, 100 m au-delà). Sur une route plate (20 à 120 m de dénivelé), 5 % ne fait
    que 1 à 6 m, moins que l'arrondi de la référence mesurée : la trace était refusée à tort (Camargue, Loire, 10/12)."""
    return max(tolerance * float(ref_m), 10.0 if ref_m < 1000 else 100.0)


def check_reference(recipe: Recipe, length_m: float, gain_m: float, tolerance: float = TOLERANCE) -> None:
    if recipe.ref_length_m is None or recipe.ref_gain_m is None:
        raise CompileError(f"{recipe.id} : références à mesurer (route-pack-build --mesurer, puis recopier "
                           "ref_length_m et ref_gain_m dans la recette)")
    problems = []
    for label, got, ref in (("longueur", length_m, recipe.ref_length_m), ("dénivelé", gain_m, recipe.ref_gain_m)):
        if abs(got - ref) > tolerance_m(ref, tolerance):
            problems.append(f"{label} {got:.0f} m au lieu de {ref:.0f} m ± {tolerance_m(ref, tolerance):.0f} m")
    if problems:
        raise CompileError(f"{recipe.id} : trace refusée ({' ; '.join(problems)}) : point de passage à corriger")


def smooth_profile(alt: list[float], step_m: float = STEP_M, smooth_m: float = GAIN_SMOOTH_M) -> list[float]:
    """Profil moyenné sur `smooth_m` : retire le bruit du MNT dans les lacets (talus vu à chaque virage).

    Moyenne centrée dont la fenêtre se resserre aux extrémités : départ et arrivée gardent leur
    altitude et une pente régulière y reste exacte (une fenêtre tronquée l'aplatirait).
    """
    a = np.asarray(alt, dtype=float)
    n, half = len(a), int(round(smooth_m / step_m / 2))
    if n == 0 or half < 1:
        return [float(v) for v in a]
    i = np.arange(n)
    h = np.minimum(half, np.minimum(i, n - 1 - i))
    csum = np.concatenate(([0.0], np.cumsum(a)))
    return [float(v) for v in (csum[i + h + 1] - csum[i - h]) / (2 * h + 1)]


def checked_gain(alt: list[float], step_m: float = STEP_M, smooth_m: float = GAIN_SMOOTH_M) -> float:
    """Dénivelé positif du profil moyenné sur `smooth_m`."""
    return gain_loss(smooth_profile(alt, step_m, smooth_m), GAIN_THRESHOLD_M)[0]


def build_climb(recipe: Recipe, fetch: Callable[[str], dict[str, Any]], provider: ElevationProvider,
                measure: bool = False) -> BuiltClimb:
    """Trace d'une recette ; `measure` : sans contrôle des références, pour les mesurer (lot PC2a)."""
    g, nodes = _routed_graph(recipe, fetch)
    flags = [(a, b) in g.off_ground for a, b in zip(nodes, nodes[1:])]
    pts, pt_flags = resample_flagged([g.coords[n] for n in nodes], flags)
    alt = [float(a) for a in provider.elevations(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))]
    if not all(math.isfinite(a) for a in alt):
        raise CompileError(f"{recipe.id} : altitude absente du MNT sur une partie du parcours")
    # Le GPX reçoit le profil contrôlé : sans lui, le bruit des lacets donnait au jeu des pentes à ± 25 %.
    alt = smooth_profile(bridge_off_ground(pts, alt, pt_flags))
    length = path_length_m(pts)
    gain = gain_loss(alt, GAIN_THRESHOLD_M)[0]
    if not measure:
        check_reference(recipe, length, gain)
    return BuiltClimb(recipe, pts, alt, length, gain)


def gpx_text(climb: BuiltClimb) -> str:
    pts = "".join(f'<trkpt lat="{la:.6f}" lon="{lo:.6f}"><ele>{a:.1f}</ele></trkpt>'
                  for (la, lo), a in zip(climb.points, climb.alt_m))
    name = climb.recipe.name.replace("&", "&amp;").replace("<", "&lt;")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<gpx version="1.1" creator="openride-compiler route-pack-build" '
            'xmlns="http://www.topografix.com/GPX/1/1">'
            f"<metadata><copyright author=\"OpenStreetMap contributors\"><license>"
            f"https://opendatacommons.org/licenses/odbl/</license></copyright></metadata>"
            f"<trk><name>{name}</name><trkseg>{pts}</trkseg></trk></gpx>\n")


def _toml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def library_toml(recipe: Recipe, credits: str = OSM_CREDITS) -> str:
    lines = [f"name = {_toml_str(recipe.name)}"]
    desc = recipe.description or (f"Versant {recipe.side}." if recipe.side else "")
    if desc:
        lines.append(f"description = {_toml_str(desc[:500])}")
    lines.append(f"region = {_toml_str(f'{recipe.region}, {recipe.country}'[:80])}")
    lines.append("tags = [" + ", ".join(_toml_str(t) for t in recipe.tags) + "]")
    lines.append(f"credits = {_toml_str(credits[:200])}")
    return "\n".join(lines) + "\n"


def measure_value(metres: float) -> int:
    """Référence mesurée arrondie (10 m près en dessous de 1 km, 100 m au-delà), comme les recettes à la main."""
    step = 10 if metres < 1000 else 100
    return max(step, int(round(metres / step)) * step)


def build_pack(source: Path, out_dir: Path, fetch: Callable[[str], dict[str, Any]],
               provider: ElevationProvider, only: list[str] | None = None,
               log: Log = stderr_log, measure: bool = False) -> tuple[Path, list[str], list[str]]:
    """Construit le pack dans `out_dir/<pack>/` ; renvoie son dossier, les cols faits et les refus.

    `measure` (lot PC2a) : les références ne sont pas contrôlées ; chaque parcours construit donne les
    lignes `ref_length_m` et `ref_gain_m` mesurées, à relire puis recopier dans sa recette.
    """
    recipes = load_recipes(source)
    if only:
        wanted = {normalize_name(o) for o in only}
        unknown = wanted - {r.id for r in recipes}
        if unknown:
            raise CompileError(f"col(s) inconnu(s) dans le pack : {', '.join(sorted(unknown))}")
        recipes = [r for r in recipes if r.id in wanted]
    else:
        # Route refusée au contrôle final et pas encore corrigée : hors du paquet, sauf demandée par `--only`.
        for r in recipes:
            if r.held:
                log(f"  {r.id} : hors du paquet ({r.held})")
        recipes = [r for r in recipes if not r.held]
    if not recipes:
        raise CompileError(f"aucune recette dans {source}")
    target = Path(out_dir) / normalize_name(Path(source).name)
    target.mkdir(parents=True, exist_ok=True)
    meta = Path(source) / PACK_FILE
    credits = OSM_CREDITS
    if meta.is_file():
        (target / PACK_FILE).write_text(meta.read_text(encoding="utf-8"), encoding="utf-8")
        # Crédits du pack sur chaque fiche (lot RL4 : un pack au relief IGN ou FABDEM le dit).
        credits = str(tomllib.loads(meta.read_text(encoding="utf-8")).get("credits") or OSM_CREDITS)
    done, refused = [], []
    for r in recipes:
        try:
            climb = build_climb(r, fetch, provider, measure=measure)
        except CompileError as exc:
            refused.append(str(exc))
            log(f"  refusé : {exc}")
            continue
        (target / f"{r.id}.gpx").write_text(gpx_text(climb), encoding="utf-8")
        (target / f"{r.id}.toml").write_text(library_toml(r, credits), encoding="utf-8")
        done.append(r.id)
        log(f"  {r.id} : {climb.length_m / 1000:.1f} km, {climb.gain_m:.0f} m de dénivelé positif")
        if measure:
            log(f"  {r.id} : mesure à recopier : ref_length_m = {measure_value(climb.length_m)} ; "
                f"ref_gain_m = {measure_value(climb.gain_m)}")
    return target, done, refused
