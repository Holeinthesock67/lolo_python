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
6. vie privée : aucun point de la trace ni l'origine dans une zone de la liste privée (`zone:` de
   `PRIVACY_DENYLIST` ou de `~/OpenRide/privacy_denylist.txt`, jamais dans le dépôt) ;
7. paquet : tailles et empreintes du manifeste (`openride_core.pack_bundle`, si le core est installé).

Ce qui demande Godot ou le PC (sol sous la chaussée `controle_sol_route.py`, rendu et gels en trois qualités,
herbe sur la route, captures) est listé « à faire au banc PC » dans le rapport, sans refus ici.

Une route refusée se corrige en déplaçant ses points de passage, ou sort du pack ; jamais par un correctif de code
propre à un lieu. Écrit `rapport.json` et `rapport.md` ; lecture seule sur le pack.
"""

from __future__ import annotations

import json
import os
import re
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
PC_STEPS = ("sol sous la chaussée (scripts/controle_sol_route.py)", "rendu et gels en low, medium et high",
            "herbe, maisons et arbres hors de la chaussée", "captures medium validées par le propriétaire")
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
               zones: list[tuple[float, float, float]] | None = None) -> dict[str, Any]:
    """Contrôle toutes les routes du pack (recettes et parcours compilés) ; renvoie le rapport."""
    recipes = {r.id: r for r in rr.load_recipes(recipes_dir)}
    pack_dir = Path(pack_dir)
    gpx_root = pack_dir / "gpx"
    folders = sorted(p for p in gpx_root.iterdir() if p.is_dir()) if gpx_root.is_dir() else []
    folder = folders[0] if len(folders) == 1 else None
    built = {p.name[:-len(".world")] for p in (pack_dir / "routes").glob("*.world")} if (pack_dir / "routes").is_dir() else set()
    zones = private_zones() if zones is None else zones
    reports = [check_route(recipes.get(rid), rid, pack_dir, folder, zones, max_grade_pct)
               for rid in sorted(set(recipes) | built)]
    bundle = _bundle_errors(pack_dir)
    return {
        "pack": Path(recipes_dir).name,
        "pente_max_pct": max_grade_pct,
        "zones_privees": len(zones),
        "paquet": None if bundle is None else {"ok": bundle[0], "detail": bundle[1]},
        "a_faire_au_banc_pc": list(PC_STEPS),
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
