"""Contrôle d'un pack de parcours construit, un rapport par route (plan C « Routes du monde », lot PC1).

Le plan C livre des routes réelles construites et vérifiées à l'avance, hors du jeu. Ce module enchaîne, sur un
pack rangé comme le paquet (`scripts/build_pack_base.sh` : `routes/<id>.world/` et `gpx/<dossier>/<id>.gpx`), les
contrôles qui ne demandent ni Godot ni réseau, et dit pour chaque route si elle est acceptée ou refusée, et
pourquoi :

1. recette : la route a ses références (`ref_length_m`, `ref_gain_m`), sinon elle est « à mesurer » ;
2. construction : son parcours compilé est dans le pack ;
3. référence : longueur et dénivelé du parcours compilé à ± 5 % de la recette ;
4. format : `verify_world` (contrat `.world`, couches comprises) sans problème ;
5. profil : pente maximale sur 100 m sous `pente_max` (25 % par défaut), aucune marche (pente de plus de 40 %
   entre deux points voisins) ; des points bornés par le compilateur sont signalés sans refus ;
6. présence de la route (demande du 3/12, Annecy 07 et 09 « route sous l'herbe ») : chaussée continue (aucun trou
   de plus de 1,5 pas entre deux points), route jamais sous la surface d'un lac, d'une rivière en surface ou de la
   mer hors des ponts, tablier de chaque pont à l'altitude de la route et sur toute sa portion ;
7. vie privée : aucun point de la trace ni l'origine dans une zone de la liste privée (`zone:` de
   `PRIVACY_DENYLIST` ou de `~/OpenRide/privacy_denylist.txt`, jamais dans le dépôt) ;
8. paquet : tailles et empreintes du manifeste (`openride_core.pack_bundle`, si le core est installé).

Ce qui demande Godot ou le PC (sol sous la chaussée `controle_sol_route.py`, rendu et gels en trois qualités,
herbe sur la route, captures) est listé « à faire au banc PC » dans le rapport, sans refus ici.

Une route refusée se corrige en déplaçant ses points de passage, ou sort du pack ; jamais par un correctif de code
propre à un lieu. Écrit `rapport.json` et `rapport.md` ; lecture seule sur le pack.
"""

from __future__ import annotations

import json
import os
import re

import numpy as np
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import route_recipe as rr
from .route_stats import gain_loss, max_grade
from .verify import verify_world

DEFAULT_MAX_GRADE_PCT = 25.0
STEP_GRADE_PCT = 40.0            # pente entre deux points voisins au-delà de laquelle le profil a une « marche »
STEP_MIN_DS_M = 1.0
DENYLIST_FILE = Path.home() / "OpenRide" / "privacy_denylist.txt"
PC_STEPS = ("sol sous la chaussée, talus et route qui flotte, herbe, arbres et objets hors de la chaussée, au "
            "relief réel et au relief de séance (scripts/controle_sol_route.py)",
            "tronçons chargés et route à l'image tous les 2 km, aux ponts, au départ, à l'arrivée, au village, à l'eau "
            "(tour visuel en medium, tuiles en attente = 0)",
            "captures medium validées par le propriétaire")
_GPX_PT = re.compile(r'<trkpt lat="(-?\d+(?:\.\d+)?)" lon="(-?\d+(?:\.\d+)?)"')


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""
    blocking: bool = True        # False : signalé dans le rapport, ne refuse pas la route


@dataclass
class RouteReport:
    id: str
    name: str
    checks: list[Check] = field(default_factory=list)
    measures: dict[str, Any] = field(default_factory=dict)

    @property
    def accepted(self) -> bool:
        return all(c.ok or not c.blocking for c in self.checks)

    def add(self, name: str, ok: bool, detail: str = "", blocking: bool = True) -> bool:
        self.checks.append(Check(name, ok, detail, blocking))
        return ok


# --- zones privées -----------------------------------------------------------------------------------------

def private_zones(text: str | None = None) -> list[tuple[float, float, float]]:
    """Zones `zone: lat, lon, rayon_km` de la liste privée (variable d'environnement puis fichier local)."""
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


def _in_zone(lat: float, lon: float, zones: list[tuple[float, float, float]]) -> bool:
    return any(rr.haversine_m(lat, lon, zl, zo) <= zr * 1000.0 for zl, zo, zr in zones)


# --- présence de la route : continuité, eau, ponts --------------------------------------------------------

WATER_CLEAR_M = 0.3              # chaussée au moins 30 cm au-dessus de la surface d'une eau qu'elle traverse
GAP_FACTOR = 1.5                 # trou de chaussée : deux points voisins à plus de 1,5 pas
DECK_TOL_M = 0.5                 # tablier d'un pont à 50 cm au plus de la route


def _chunks(world: Path, layer: str, key: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in sorted((world / layer).glob("chunk_*.json")) if (world / layer).is_dir() else []:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out += [o for o in data.get(key, []) if isinstance(o, dict)]
    return out


def _inside(px: np.ndarray, pz: np.ndarray, poly: list) -> np.ndarray:
    """Points (px, pz) dans le polygone (règle du rayon), vectorisé."""
    v = np.asarray(poly, dtype=float)[:, :2]
    inside = np.zeros(px.shape, dtype=bool)
    if len(v) < 3:
        return inside
    x0, z0 = v[:, 0], v[:, 1]
    x1, z1 = np.roll(x0, -1), np.roll(z0, -1)
    for a, b, c, d in zip(x0, z0, x1, z1):
        cross = (b > pz) != (d > pz)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi = a + (pz - b) * (c - a) / (d - b)
        inside ^= cross & (px < xi)
    return inside


def _surface_y(area: dict[str, Any], px: np.ndarray, pz: np.ndarray, level: float) -> np.ndarray:
    """Altitude de la surface d'eau aux points (px, pz). Lac, étang, mer : `level_y`. Rivière en surface (format
    1.10, lot EA3) : la surface descend le long du cours et l'engine interpole `outer_y` / `holes_y` entre les
    sommets ; ici, moyenne des 4 sommets les plus proches pondérée par l'inverse de la distance. La médiane
    `level_y` d'un morceau de rivière qui descend de 24 m donnait une route « sous l'eau » 2,7 m au-dessus de la
    surface réelle (Cabo de Gata, rPLANC6 du 4/12)."""
    verts, ys = [], []
    for ring, ring_y in [(area.get("outer"), area.get("outer_y"))] + list(zip(area.get("holes") or [],
                                                                             area.get("holes_y") or [])):
        if isinstance(ring, list) and isinstance(ring_y, list) and len(ring) == len(ring_y) and ring:
            verts.extend((float(p[0]), float(p[1])) for p in ring)
            ys.extend(float(v) for v in ring_y)
    if not verts:
        return np.full(px.shape, level)
    v = np.asarray(verts, dtype=float)
    vy = np.asarray(ys, dtype=float)
    d = np.hypot(px[:, None] - v[None, :, 0], pz[:, None] - v[None, :, 1])
    k = min(4, v.shape[0])
    j = np.argsort(d, axis=1)[:, :k]
    dj = np.maximum(np.take_along_axis(d, j, axis=1), 1e-3)
    w = 1.0 / dj
    return (vy[j] * w).sum(axis=1) / w.sum(axis=1)


def road_presence(world: Path, route: dict[str, Any]) -> list[tuple[str, bool, str]]:
    """Contrôles « la route est là » sur tout le tracé : (nom, ok, détail)."""
    x, z = np.asarray(route["x"], dtype=float), np.asarray(route["z"], dtype=float)
    alt = np.asarray(route["alt_m"], dtype=float)
    n, ds, length = int(route["n"]), float(route["ds_m"]), float(route["length_m"])
    s = np.array([i * ds for i in range(n - 1)] + [length])
    out: list[tuple[str, bool, str]] = []
    step = np.hypot(np.diff(x), np.diff(z))
    holes = np.flatnonzero((step > GAP_FACTOR * ds) | (step < 1e-6))
    out.append(("continuité", holes.size == 0, "" if holes.size == 0 else
                f"{holes.size} trou(s) de chaussée, le premier à s = {s[holes[0]]:.0f} m ({step[holes[0]]:.1f} m)"))
    bridges = _chunks(world, "bridges", "bridges")
    on_bridge = np.zeros(n, dtype=bool)
    for b in bridges:
        if isinstance(b.get("s0_m"), (int, float)) and isinstance(b.get("s1_m"), (int, float)):
            on_bridge |= (s >= float(b["s0_m"]) - 10.0) & (s <= float(b["s1_m"]) + 10.0)
    wet: list[str] = []
    for a in _chunks(world, "water", "areas"):
        outer = a.get("outer") or []
        level = a.get("level_y")
        if len(outer) < 3 or not isinstance(level, (int, float)):
            continue
        ox, oz = np.asarray(outer, dtype=float)[:, 0], np.asarray(outer, dtype=float)[:, 1]
        cand = ~on_bridge & (x >= ox.min()) & (x <= ox.max()) & (z >= oz.min()) & (z <= oz.max())
        if not cand.any():
            continue
        idx = np.flatnonzero(cand)
        inside = _inside(x[idx], z[idx], outer)
        for hole in a.get("holes") or []:
            if len(hole) >= 3:
                inside &= ~_inside(x[idx], z[idx], hole)
        surface = _surface_y(a, x[idx], z[idx], float(level))
        under = idx[inside & (alt[idx] < surface + WATER_CLEAR_M)]
        if under.size:
            wet.append(f"{a.get('kind', 'eau')} {a.get('id', '?')} : {under.size} point(s), dès s = {s[under[0]]:.0f} m")
    out.append(("eau", not wet, " ; ".join(wet[:3]) + (f" (+{len(wet) - 3})" if len(wet) > 3 else "")))
    bad: list[str] = []
    for b in bridges:
        pts = b.get("points") or []
        s0, s1 = b.get("s0_m"), b.get("s1_m")
        if not pts or not isinstance(s0, (int, float)) or not isinstance(s1, (int, float)):
            continue   # pont du monde vivant (sans portion) : hors des parcours compilés
        deck = np.asarray(pts, dtype=float)
        # échantillons de la route sur la portion du pont seulement : celui d'après s1 est à un pas du bout du
        # tablier (5 m sur une route réelle), ce n'est pas un écart (fumée rPLANC0, Corniche basque, 3/12)
        seg = np.flatnonzero((s >= float(s0) - 0.01) & (s <= float(s1) + 0.01))
        d = np.hypot(x[seg, None] - deck[None, :, 0], z[seg, None] - deck[None, :, 1])
        j = d.argmin(axis=1)
        gap_xz = d[np.arange(d.shape[0]), j]
        gap_y = np.abs(alt[seg] - deck[j, 2])
        if gap_xz.size and (gap_xz.max() > 3.0 or gap_y.max() > DECK_TOL_M):
            bad.append(f"pont {b.get('id', '?')} (s = {float(s0):.0f} m) : tablier à {gap_y.max():.2f} m de la route, "
                       f"{gap_xz.max():.1f} m de l'axe")
    out.append(("ponts", not bad, (f"{len(bridges)} pont(s) conformes" if bridges else "aucun pont")
                if not bad else " ; ".join(bad[:3])))
    return out


# --- contrôles d'une route ---------------------------------------------------------------------------------

def _profile(route: dict[str, Any], max_grade_pct: float) -> tuple[bool, str, dict[str, float]]:
    n, ds, length = int(route["n"]), float(route["ds_m"]), float(route["length_m"])
    s = [i * ds for i in range(n - 1)] + [length]
    alt = [float(a) for a in route["alt_m"]]
    up = max_grade(s, alt)
    down = -max_grade(s, [-a for a in alt])
    steps = sum(1 for i in range(n - 1)
                if s[i + 1] - s[i] >= STEP_MIN_DS_M
                and abs(alt[i + 1] - alt[i]) / (s[i + 1] - s[i]) * 100.0 > STEP_GRADE_PCT)
    problems = []
    if max(up, -down) > max_grade_pct:
        problems.append(f"pente de {max(up, -down):.1f} % sur 100 m (au plus {max_grade_pct:g} %)")
    if steps:
        problems.append(f"{steps} marche(s) de plus de {STEP_GRADE_PCT:g} % entre deux points")
    detail = " ; ".join(problems) or f"pente maximale {up:.1f} % en montée, {down:.1f} % en descente"
    return not problems, detail, {"pente_max_montee_pct": round(up, 1), "pente_max_descente_pct": round(down, 1)}


def check_route(recipe: rr.Recipe | None, rid: str, pack_dir: Path, folder: Path | None,
                zones: list[tuple[float, float, float]], max_grade_pct: float = DEFAULT_MAX_GRADE_PCT) -> RouteReport:
    rep = RouteReport(rid, recipe.name if recipe else rid)
    if recipe is None:
        rep.add("recette", False, "parcours du pack sans recette")
    elif recipe.ref_length_m is None or recipe.ref_gain_m is None:
        rep.add("recette", False, "références à mesurer (route-pack-build --mesurer)")
    else:
        rep.add("recette", True)
    world = pack_dir / "routes" / f"{rid}.world"
    if not rep.add("construction", (world / "manifest.json").is_file(),
                   "" if (world / "manifest.json").is_file() else f"parcours compilé absent : routes/{rid}.world"):
        return rep
    problems = verify_world(world)
    rep.add("format", not problems, " ; ".join(problems[:3]) + (f" (+{len(problems) - 3})" if len(problems) > 3 else ""))
    try:
        manifest = json.loads((world / "manifest.json").read_text(encoding="utf-8"))
        route = json.loads((world / manifest.get("route", {}).get("file", "route.json")).read_text(encoding="utf-8"))
    except (OSError, ValueError, AttributeError) as exc:
        rep.add("profil", False, f"route illisible : {exc}")
        return rep
    length = float(route["length_m"])
    gain = gain_loss([float(a) for a in route["alt_m"]], rr.GAIN_THRESHOLD_M)[0]
    rep.measures.update({"longueur_m": round(length), "denivele_m": round(gain)})
    if recipe is not None and recipe.ref_length_m is not None and recipe.ref_gain_m is not None:
        try:
            rr.check_reference(recipe, length, gain)
            rep.add("référence", True)
        except rr.CompileError as exc:
            rep.add("référence", False, str(exc).split(" : ", 1)[-1])
    ok, detail, extra = _profile(route, max_grade_pct)
    rep.measures.update(extra)
    rep.add("profil", ok, detail)
    try:
        for name, ok, detail in road_presence(world, route):
            rep.add(name, ok, detail)
    except (KeyError, TypeError, ValueError) as exc:
        rep.add("continuité", False, f"route illisible pour le contrôle de présence : {exc}")
    clamped = int(manifest.get("route", {}).get("grade_clamped_points", 0) or 0)
    if clamped:
        rep.add("pentes bornées", False, f"{clamped} point(s) bornés par le compilateur", blocking=False)
    points: list[tuple[float, float]] = []
    origin = manifest.get("origin") or {}
    if isinstance(origin.get("lat"), (int, float)) and isinstance(origin.get("lon"), (int, float)):
        points.append((float(origin["lat"]), float(origin["lon"])))
    gpx = folder / f"{rid}.gpx" if folder is not None else None
    if gpx is not None and gpx.is_file():
        points += [(float(a), float(b)) for a, b in _GPX_PT.findall(gpx.read_text(encoding="utf-8"))]
    if recipe is not None:
        points += list(recipe.waypoints)
    hit = any(_in_zone(la, lo, zones) for la, lo in points)
    rep.add("vie privée", not hit, "point dans une zone privée (valeur masquée)" if hit
            else ("" if zones else "aucune zone privée chargée : contrôle à refaire sur le PC"), blocking=True)
    return rep


# --- pack entier -------------------------------------------------------------------------------------------

def _bundle_errors(pack_dir: Path) -> tuple[bool, str] | None:
    """Écarts du manifeste du paquet, ou None si le core n'est pas installé ou s'il n'y a pas de manifeste."""
    try:
        from openride_core import pack_bundle   # type: ignore[import-not-found]
    except ImportError:
        return None
    pack = pack_bundle.load(pack_dir)
    if pack is None:
        return None
    errors = pack_bundle.verify(pack)
    return not errors, " ; ".join(errors[:3])


def check_pack(recipes_dir: Path, pack_dir: Path, max_grade_pct: float = DEFAULT_MAX_GRADE_PCT,
               zones: list[tuple[float, float, float]] | None = None,
               only: list[str] | None = None) -> dict[str, Any]:
    """Contrôle toutes les routes du pack (recettes et parcours compilés) ; renvoie le rapport.
    `only` : ces routes seulement (identifiants des recettes, fumée du passage final)."""
    recipes = {r.id: r for r in rr.load_recipes(recipes_dir)}
    wanted = {rr.normalize_name(o) for o in only} if only else None
    pack_dir = Path(pack_dir)
    gpx_root = pack_dir / "gpx"
    folders = sorted(p for p in gpx_root.iterdir() if p.is_dir()) if gpx_root.is_dir() else []
    folder = folders[0] if len(folders) == 1 else None
    built = {p.name[:-len(".world")] for p in (pack_dir / "routes").glob("*.world")} if (pack_dir / "routes").is_dir() else set()
    zones = private_zones() if zones is None else zones
    held = sorted(i for i, r in recipes.items() if r.held and i not in built)
    ids = sorted((set(recipes) - set(held)) | built)   # route gardée hors du paquet et pas construite : sautée
    if wanted is not None:
        ids = [i for i in ids if i in wanted]
    reports = [check_route(recipes.get(rid), rid, pack_dir, folder, zones, max_grade_pct) for rid in ids]
    bundle = _bundle_errors(pack_dir)
    return {
        "pack": Path(recipes_dir).name,
        "pente_max_pct": max_grade_pct,
        "zones_privees": len(zones),
        "paquet": None if bundle is None else {"ok": bundle[0], "detail": bundle[1]},
        "a_faire_au_banc_pc": list(PC_STEPS),
        "hors_paquet": held,
        "routes": [asdict(r) | {"acceptee": r.accepted} for r in reports],
        "acceptees": sum(r.accepted for r in reports),
        "refusees": sum(not r.accepted for r in reports),
    }


def report_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Contrôle du pack « {report['pack']} »", "",
             f"{report['acceptees']} route(s) acceptée(s), {report['refusees']} refusée(s). "
             f"Pente maximale admise : {report['pente_max_pct']:g} % sur 100 m.", ""]
    paquet = report["paquet"]
    lines.append("Paquet : " + ("non contrôlé (core absent ou pas de manifeste)" if paquet is None
                                else "manifeste conforme" if paquet["ok"] else f"ÉCART : {paquet['detail']}"))
    if not report["zones_privees"]:
        lines.append("Vie privée : aucune zone privée chargée, contrôle à refaire sur le PC.")
    if report.get("hors_paquet"):
        lines.append("Hors du paquet (refusées, à corriger) : " + ", ".join(report["hors_paquet"]))
    lines.append("")
    for r in report["routes"]:
        verdict = "ACCEPTÉE" if r["acceptee"] else "REFUSÉE"
        lines.append(f"## {r['name']} ({r['id']}) : {verdict}")
        if r["measures"]:
            lines.append("Mesures : " + ", ".join(f"{k} {v}" for k, v in r["measures"].items()))
        for c in r["checks"]:
            mark = "ok" if c["ok"] else ("ÉCHEC" if c["blocking"] else "à voir")
            lines.append(f"- {c['name']} : {mark}" + (f" ({c['detail']})" if c["detail"] else ""))
        lines.append("")
    lines.append("À faire au banc PC pour chaque route acceptée : " + " ; ".join(report["a_faire_au_banc_pc"]) + ".")
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], out: Path) -> tuple[Path, Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    js, md = out / "rapport.json", out / "rapport.md"
    js.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    md.write_text(report_markdown(report), encoding="utf-8")
    return js, md
