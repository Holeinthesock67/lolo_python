"""Contenus installables depuis le menu « Réglages › Contenus » (lot O25 ; contrat IPC révision 1.5).

Le joueur n'a besoin d'aucune commande pour remplir sa bibliothèque : chaque contenu est un élément du
message `contents` (`list_contents`), installé par `install_content`, toujours sans rien écraser.

- `starter` (« Contenus de départ ») : les entraînements livrés (`core/workouts/`), les deux plans de
  départ (`core/plans/`), les parcours de démonstration des biomes et le circuit (`openride-core
  demo-biomes`, lots U19 et O38) et la piste du vélodrome (`openride-core velodromes`, lot VD10, écrite par le
  core sans compilateur), et les packs de parcours livrés dans le paquet du jeu (lot PK1 « Cols célèbres »,
  lot AN1 « Tours célèbres », `pack_bundle.py`). Installé seul au premier lancement (`run --first-run`), puis
  proposé dans le menu pour une installation existante. Rien n'est téléchargé.

- `routes:<pack>` des packs de base (`BASE_PACKS` : `routes:cols_celebres`, lot O29 ; `routes:tours_celebres`,
  lot AN1) : installé depuis le paquet du jeu quand il y est (lot PK1, sans réseau) ; sinon construit depuis
  OpenStreetMap par le compilateur (`route-pack-build <pack> --install`), puis compilé (`build-all`, avec les
  couches du pack) ; télécharge. Ses crédits (OpenStreetMap ODbL, Copernicus) sont dans le détail de sa ligne.
- `archive:N` (lot O29) : archives `.zip` trouvées dans Téléchargements, sur le Bureau ou dans
  `~/OpenRide/Import` : pack de thème ou de biomes (`theme.json`, `theme-install`) ou pack de parcours
  (`pack.toml`, `route-pack-install` puis `build-all`). Rien n'est téléchargé.
- `routes:DOSSIER` (lot O29) : packs de parcours déjà installés (information).
- `theme:NOM` (lot O29) : thèmes déjà installés dans `~/OpenRide/Themes`, avec leur taille et leur
  dernière utilisation (information : un thème se choisit dans « Réglages › Graphisme »).

Le message porte aussi la place libre sur le disque et celle des thèmes face à leur plafond
(`[render] theme_library_gb`). Le core ne dépend pas du compilateur : il l'appelle en sous-processus.

État d'un élément : `missing` (rien d'installé), `partial`, `installed` ou `installing` (avec
`progress_pct`). Une seule installation à la fois ; elle tourne dans un fil (`ContentJob.run`), le
core n'en lit que l'avancement.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import threading
import tomllib
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import pack_bundle

STARTER_ID = "starter"
COLS_PACK = "cols_celebres"


@dataclass(frozen=True)
class PackWords:
    """Mots d'un pack de base au menu : compte (« 21 cols célèbres »), détail de sa ligne et compte rendu."""
    one: str            # « col célèbre »
    many: str           # « cols célèbres »
    what_one: str       # « montée célèbre »
    what_many: str      # « montées célèbres »
    examples: str       # « Alpe d'Huez, Ventoux, Teide… »
    shipped: str        # « livrées avec le jeu »


# Packs de parcours de base (recettes de `openride_compiler/route_packs/`, paquet du jeu) : un par ligne du menu.
BASE_PACKS = {
    "cols_celebres": PackWords("col célèbre", "cols célèbres", "montée célèbre", "montées célèbres",
                               "Alpe d'Huez, Ventoux, Teide…", "livrées avec le jeu"),
    "tours_celebres": PackWords("tour célèbre", "tours célèbres", "boucle célèbre", "boucles célèbres",
                                "lac d'Annecy", "livrées avec le jeu"),
    "routes_du_monde": PackWords("route du monde", "routes du monde", "route réelle", "routes réelles",
                                 "Corniche basque, fjords de Tromsø, quais de Lyon…", "livrées avec le jeu"),
}


def pack_content_id(pack: str) -> str:
    return f"routes:{pack}"


def _words(pack: str) -> PackWords:
    return BASE_PACKS.get(pack) or PackWords("parcours", "parcours", "parcours", "parcours", pack, "livrés avec le jeu")


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


COLS_ID = pack_content_id(COLS_PACK)
STATES = ("missing", "partial", "installed", "installing")
MAX_ITEMS = 32
MAX_ARCHIVES = 12
THEME_USE_FILE = ".utilisation.json"
MB = 1024 * 1024
STEP_TIMEOUT_S = 3600.0   # construction du pack des cols : réseau lent compris


@dataclass
class ContentDirs:
    """Dossiers de destination : bibliothèque d'entraînements, plans et parcours compilés ; traces à
    compiler, thèmes et dossier personnel où chercher les archives (lot O29)."""
    workouts: Path
    plans: Path
    routes: Path
    gpx: Path | None = None
    themes: Path | None = None
    home: Path | None = None
    themes_max_gb: float = 5.0


class ContentError(Exception):
    """Contenu inconnu ou installation impossible ; message lisible."""


# --- contenus de départ ---------------------------------------------------------------------------

def _builtin_workouts() -> list[Path]:
    from .plans import BUILTIN_WORKOUTS_DIR
    from .workout import WORKOUT_SUFFIXES

    if not BUILTIN_WORKOUTS_DIR.is_dir():
        return []
    return sorted(p for p in BUILTIN_WORKOUTS_DIR.iterdir() if p.suffix.lower() in WORKOUT_SUFFIXES)


def _builtin_plans() -> list[Path]:
    from .plans import BUILTIN_PLANS_DIR

    return sorted(BUILTIN_PLANS_DIR.glob("*.toml")) if BUILTIN_PLANS_DIR.is_dir() else []


def _demo_names() -> list[str]:
    """Parcours de démonstration des biomes ; [] sans le compilateur (qui porte leur générateur, lot O37)."""
    from .demo_world import biome_demo_names

    try:
        return biome_demo_names()
    except ImportError:
        return []


def starter_parts(dirs: ContentDirs) -> dict[str, tuple[int, int]]:
    """Par partie (`workouts`, `plans`, `routes`, `velodromes`, `pack:<id>` pour chaque pack du paquet) :
    (présents, livrés)."""
    workouts = _builtin_workouts()
    plans = _builtin_plans()
    demos = _demo_names()
    packs = {f"pack:{b.id}": (pack_bundle.installed_count(b, dirs.routes), len(b.routes))
             for b in pack_bundle.load_all()}
    return {**packs, 
        "workouts": (sum((dirs.workouts / p.name).exists() for p in workouts), len(workouts)),
        "plans": (sum((dirs.plans / p.name).exists() for p in plans), len(plans)),
        "routes": (sum(_demo_current(dirs.routes / f"{n}.world") for n in demos), len(demos)),
        "velodromes": (sum((dirs.routes / f"{n}.world" / "manifest.json").is_file() for n in _velodrome_names()),
                       len(_velodrome_names())),
    }


def _demo_current(world: Path) -> bool:
    """Démonstration présente et à jour (lot NT1) : une démonstration d'avant sa fiche d'aujourd'hui compte comme
    manquante, pour que « Contenus de départ » propose de la réécrire (`install_biome_demos` la remplace)."""
    from .demo_world import biome_demo_outdated

    return (world / "manifest.json").is_file() and not biome_demo_outdated(world)


def _velodrome_names() -> list[str]:
    from .velodrome import TRACKS

    return list(TRACKS)


def _state_of(parts: dict[str, tuple[int, int]]) -> str:
    have = sum(h for h, _ in parts.values())
    total = sum(t for _, t in parts.values())
    if total and have >= total:
        return "installed"
    return "partial" if have else "missing"


def starter_detail(parts: dict[str, tuple[int, int]]) -> str:
    w, p, r = parts["workouts"][1], parts["plans"][1], parts["routes"][1]
    v = parts["velodromes"][1]
    text = f"{w} entraînements, {p} plans de départ"
    text += f", {r} parcours de démonstration" if r else ""
    text += f", {v} piste de vélodrome" if v == 1 else f", {v} pistes de vélodrome" if v else ""
    for key, (_have, n) in sorted(parts.items()):
        if key.startswith("pack:") and n:
            words = _words(key.split(":", 1)[1])
            text += ", " + _count(n, words.one, words.many)
    return text


def install_starter(dirs: ContentDirs, progress: Callable[[int], None] = lambda pct: None) -> str:
    """Copie ce qui manque des contenus de départ ; renvoie le compte rendu affiché au menu."""
    from .plans import install_builtin
    from .tools.workouts import install_builtin_workouts

    copied, _kept = install_builtin_workouts(dirs.workouts)
    progress(20)
    plans_copied, _ = install_builtin(dirs.plans, dirs.workouts)
    new_plans = [n for n in plans_copied if n.endswith(".toml")]
    copied += [n for n in plans_copied if not n.endswith(".toml")]
    progress(40)
    routes, note = install_biome_demos(dirs.routes)
    progress(90)
    routes += install_velodromes(dirs.routes)
    parts = [f"{len(copied)} entraînement(s)", f"{len(new_plans)} plan(s)", f"{len(routes)} parcours"]
    notes = [note] if note else []
    bundles = pack_bundle.load_all()
    for i, bundle in enumerate(bundles):
        done, pack_note = install_bundled_pack(
            bundle, dirs, lambda pct, i=i: progress(90 + (10 * i + pct // 10) // max(1, len(bundles))))
        if done:
            words = _words(bundle.id)
            parts.append(f"{len(done)} {words.one.replace(' ', '(s) ')}(s)")   # « 2 col(s) célèbre(s) »
        if pack_note:
            notes.append(pack_note)
    progress(100)
    text = "Ajouté : " + ", ".join(parts) + "."
    return text + (f" {' '.join(notes)}" if notes else "")


def install_bundled_pack(bundle: pack_bundle.BundledPack, dirs: ContentDirs,
                         progress: Callable[[int], None] = lambda pct: None) -> tuple[list[str], str]:
    """Un pack du paquet (lots PK1 et AN1) : copie ce qui manque, sans réseau ni écrasement.
    Renvoie les parcours copiés et une remarque ("" si tout va bien)."""
    if dirs.gpx is None:
        return [], ""
    try:
        _, copied = pack_bundle.install(bundle, dirs.gpx, dirs.routes, progress)
    except (pack_bundle.BundleError, OSError) as exc:
        return [], f"{bundle.name} impossibles : {exc}."
    return copied, ""


def install_biome_demos(routes_dir: Path) -> tuple[list[str], str]:
    """Écrit les parcours de démonstration des biomes qui manquent, et remplace ceux d'avant le lot O37 (nom
    technique au menu) ; jamais d'autre écrasement. Renvoie leurs noms et une remarque ("" si tout va bien)."""
    from .demo_world import biome_demo_outdated, retired_biome_demo_names, write_biome_demo_worlds

    names = _demo_names()
    try:   # démonstration retirée du jeu de base (lot O37), écrite avant lui : enlevée, jamais un parcours du joueur
        retired = retired_biome_demo_names()
    except ImportError:
        retired = []
    for n in retired:
        if biome_demo_outdated(routes_dir / f"{n}.world"):
            shutil.rmtree(routes_dir / f"{n}.world", ignore_errors=True)
    missing = [n for n in names if not (routes_dir / f"{n}.world" / "manifest.json").is_file()
               or biome_demo_outdated(routes_dir / f"{n}.world")]
    if not names:
        return [], "Parcours de démonstration : compilateur absent (scripts/install.sh)."
    if not missing:
        return [], ""
    routes_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=routes_dir.parent, prefix=".demo-biomes-") as tmp:
        try:
            write_biome_demo_worlds(Path(tmp))
        except ImportError:
            return [], "Parcours de démonstration : compilateur absent (scripts/install.sh)."
        except (FileNotFoundError, RuntimeError, ValueError) as exc:
            return [], f"Parcours de démonstration impossibles : {exc}."
        for n in missing:
            src = Path(tmp) / f"{n}.world"
            dst = routes_dir / f"{n}.world"
            if src.is_dir():
                if dst.exists():   # dossier incomplet d'un essai précédent, ou d'avant le lot O37 : remplacé
                    shutil.rmtree(dst)
                shutil.move(str(src), dst)
    return missing, ""


def install_velodromes(routes_dir: Path) -> list[str]:
    """Écrit les pistes du vélodrome qui manquent (lot VD10, jamais d'écrasement) ; renvoie leurs noms."""
    from .velodrome import write_velodrome

    missing = [n for n in _velodrome_names() if not (routes_dir / f"{n}.world" / "manifest.json").is_file()]
    for n in missing:
        write_velodrome(routes_dir, n)
    return missing


# --- packs, archives et thèmes (lot O29) ---------------------------------------------------------

def _dir_bytes(path: Path) -> int:
    total = 0
    for f in path.rglob("*"):
        try:
            if f.is_file() and not f.is_symlink():
                total += f.stat().st_size
        except OSError:
            continue
    return total


def _mb(n: int | float) -> float:
    return round(n / MB, 1)


def _compiler_package() -> Path | None:
    """Dossier du paquet du compilateur, sans l'importer (le core n'en dépend pas)."""
    import importlib.util

    spec = importlib.util.find_spec("openride_compiler")
    if spec is None or not spec.submodule_search_locations:
        return None
    return Path(list(spec.submodule_search_locations)[0])


def _pack_name(pack_toml: Path) -> str:
    try:
        return str(tomllib.loads(pack_toml.read_text(encoding="utf-8")).get("name", ""))
    except (OSError, ValueError):
        return ""


def _installed_pack(gpx: Path, name: str) -> Path | None:
    """Sous-dossier de `gpx` dont le `pack.toml` porte ce nom."""
    if not name or not gpx.is_dir():
        return None
    for d in sorted(p for p in gpx.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if _pack_name(d / "pack.toml") == name:
            return d
    return None


MES_ROUTES_NAME = "Mes routes"     # nom du pack local de `scripts/mes_routes.py` (lot MR1)


def mes_routes_copies(dirs: ContentDirs, ids: list[str]) -> list[str]:
    """Lot MR28 (demande du 16/12) : routes d'un pack livré dont le parcours en place vient du pack local
    « Mes routes » (relief Copernicus), parce que la route y a été construite avant d'être livrée
    (`mes_routes.py livrer`). La version du pack (relief IGN en France, FABDEM ailleurs) doit la remplacer :
    sans ça, « jamais d'écrasement » la gardait pour toujours. Reconnues à leur trace dans le dossier du pack
    « Mes routes » des traces, sous le même identifiant."""
    if dirs.gpx is None:
        return []
    mine = _installed_pack(dirs.gpx, MES_ROUTES_NAME)
    if mine is None:
        return []
    return [rid for rid in ids
            if (dirs.routes / f"{rid}.world" / "manifest.json").is_file() and _mes_routes_traces(mine, rid)]


def _mes_routes_traces(folder: Path, rid: str) -> list[Path]:
    """Trace et fiche d'une route dans le dossier « Mes routes » des traces (identifiant avec - ou _)."""
    stems = {rid, rid.replace("-", "_")}
    return sorted(p for p in folder.iterdir() if p.is_file() and p.stem in stems and p.suffix in (".gpx", ".toml"))


def set_aside_mes_routes(dirs: ContentDirs, ids: list[str], stamp: str | None = None) -> Path | None:
    """Met de côté le parcours et la trace « Mes routes » de ces routes, dans
    `<dossier des parcours>/../routes-remplacees/<date>/` (hors du dossier lu par le jeu) : rien n'est effacé.
    Renvoie ce dossier, ou None s'il n'y avait rien à mettre de côté."""
    if not ids or dirs.gpx is None:
        return None
    mine = _installed_pack(dirs.gpx, MES_ROUTES_NAME)
    import datetime as _dt
    backup = dirs.routes.parent / "routes-remplacees" / (stamp or _dt.datetime.now().strftime("%Y-%m-%d_%H%M%S"))
    (backup / "traces").mkdir(parents=True, exist_ok=True)
    for rid in ids:
        world = dirs.routes / f"{rid}.world"
        if world.is_dir():
            shutil.move(str(world), str(backup / world.name))
        for trace in _mes_routes_traces(mine, rid) if mine is not None else []:
            shutil.move(str(trace), str(backup / "traces" / trace.name))
    return backup


def restore_missing_mes_routes(dirs: ContentDirs, backup: Path | None, ids: list[str]) -> list[str]:
    """Après l'installation : remet la version « Mes routes » des routes que le pack n'a pas pu installer (panne,
    route refusée), pour qu'aucune route jouable ne disparaisse. Renvoie les routes remises."""
    if backup is None or dirs.gpx is None:
        return []
    mine = _installed_pack(dirs.gpx, MES_ROUTES_NAME)
    back = []
    for rid in ids:
        world = dirs.routes / f"{rid}.world"
        if (world / "manifest.json").is_file() or not (backup / world.name).is_dir():
            continue
        shutil.rmtree(world, ignore_errors=True)
        shutil.move(str(backup / world.name), str(world))
        stems = {rid, rid.replace("-", "_")}
        for trace in sorted((backup / "traces").glob("*")):
            if mine is not None and trace.stem in stems:
                shutil.move(str(trace), str(mine / trace.name))
        back.append(rid)
    return back


def _credits_detail(credits: str) -> str:
    return f" Crédits : {credits}."


def _bundle(pack: str) -> pack_bundle.BundledPack | None:
    return pack_bundle.load(pack_bundle.pack_dir(pack=pack))


def _recipe_packs() -> list[str]:
    """Packs de recettes livrés avec le compilateur (`route_packs/<pack>/pack.toml`)."""
    pkg = _compiler_package()
    base = pkg / "route_packs" if pkg else None
    if base is None or not base.is_dir():
        return []
    return sorted(d.name for d in base.iterdir() if (d / "pack.toml").is_file())


def base_packs() -> list[str]:
    """Packs de base proposés au menu : ceux du paquet et ceux du compilateur, par identifiant."""
    return sorted({b.id for b in pack_bundle.load_all()} | set(_recipe_packs()))


def cols_item(dirs: ContentDirs) -> dict[str, Any] | None:
    """Pack « Cols célèbres » (lot O16) ; voir `pack_item`."""
    return pack_item(dirs, COLS_PACK)


def pack_item(dirs: ContentDirs, pack: str) -> dict[str, Any] | None:
    """Pack de base (lot O16 pour les cols, AN1 pour les tours) : livré dans le paquet (lot PK1, sans réseau) ou
    à construire ; None sans dossier des traces, ou sans paquet ni compilateur."""
    words = _words(pack)
    bundle = _bundle(pack)
    if bundle is not None and dirs.gpx is not None:
        extra = recipes_beyond_bundle(pack, bundle, dirs)
        copies = mes_routes_copies(dirs, [r.id for r in bundle.routes])   # lot MR28 : à remplacer
        have = pack_bundle.installed_count(bundle, dirs.routes) - len(copies)
        total = len(bundle.routes) + len(extra)
        state = "installed" if have >= total else ("partial" if have else "missing")
        target = _installed_pack(dirs.gpx, bundle.name)
        size = (_dir_bytes(target) if target else 0) + sum(
            _dir_bytes(dirs.routes / f"{r.id}.world") for r in bundle.routes if (dirs.routes / f"{r.id}.world").is_dir())
        return {"id": pack_content_id(pack), "kind": "route_pack", "label": f"Pack « {bundle.name} »",
                "detail": f"{_count(total, words.what_one, words.what_many)} ({words.examples}), {words.shipped}."
                          + _credits_detail(bundle.credits),
                "state": state, "network": bool(extra), "size_mb": _mb(size) if size else _mb(bundle.total_bytes),
                "progress_pct": None, "pack_name": bundle.name}
    pkg = _compiler_package()
    if pkg is None or dirs.gpx is None:
        return None
    recipes_dir = pkg / "route_packs" / pack
    recipes = [p for p in recipes_dir.glob("*.toml") if p.name != "pack.toml"]
    if not recipes:
        return None
    name = _pack_name(recipes_dir / "pack.toml") or pack
    target = _installed_pack(dirs.gpx, name)
    have = sum(1 for p in target.glob("*.gpx")) if target else 0
    state = "installed" if have >= len(recipes) else ("partial" if have else "missing")
    return {"id": pack_content_id(pack), "kind": "route_pack", "label": f"Pack « {name} »",
            "detail": f"{_count(len(recipes), words.what_one, words.what_many)} ({words.examples}) "
                      f"construite{'s' if len(recipes) > 1 else ''} depuis OpenStreetMap." + _credits_detail(pack_bundle.DEFAULT_CREDITS),
            "state": state, "network": True,
            "size_mb": _mb(_dir_bytes(target)) if target else None, "progress_pct": None,
            "pack_name": name}   # retiré du message : sert à ne pas lister le pack une seconde fois


def recipes_beyond_bundle(pack: str, bundle: pack_bundle.BundledPack, dirs: ContentDirs) -> list[str]:
    """Lot MR20 (audit du 12/12) : recettes du pack arrivées après la construction du paquet (route ajoutée par
    `mes_routes.py livrer`) et pas encore compilées chez le joueur. Sans elles, le pack paraissait « installé » et la
    route n'arrivait jamais. Une recette déjà connue du paquet (refusée à sa construction comprise) n'est jamais
    reprise : le manifeste liste ses recettes (`recettes`) ; un manifeste plus ancien, sans cette liste, compare la
    date du dernier commit de la recette à sa date de construction (`built`). Recettes `hors_paquet` exclues."""
    shipped = {r.id for r in bundle.routes}
    ids = [pack_bundle.route_id(p.name) for p in pack_bundle.recipe_files(pack)]
    copies = set(mes_routes_copies(dirs, ids))      # lot MR28 : version « Mes routes », à remplacer
    known = bundle.manifest.get("recettes") if isinstance(bundle.manifest, dict) else None
    built = str(bundle.manifest.get("built", "")) if isinstance(bundle.manifest, dict) else ""
    extra: list[str] = []
    for path in pack_bundle.recipe_files(pack):
        rid = pack_bundle.route_id(path.name)
        if rid in shipped or ((dirs.routes / f"{rid}.world" / "manifest.json").is_file() and rid not in copies):
            continue
        if isinstance(known, list):
            if rid in known:
                continue
        elif not built or not _committed_after(path, built):
            continue
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not str(data.get("hors_paquet", "")).strip():
            extra.append(rid)
    return extra


_COMMIT_DAYS: dict[tuple[str, float], bool] = {}


def _committed_after(path: Path, day: str) -> bool:
    """Vrai si le dernier commit de `path` est d'un jour postérieur à `day` (AAAA-MM-JJ) ; faux sans git. Gardé en
    mémoire par fichier et date de modification : un seul `git log` par recette, pas un à chaque liste."""
    try:
        key = (f"{path}|{day}", path.stat().st_mtime)
    except OSError:
        return False
    if key not in _COMMIT_DAYS:
        _COMMIT_DAYS[key] = _git_committed_after(path, day)
    return _COMMIT_DAYS[key]


def _git_committed_after(path: Path, day: str) -> bool:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cs", "--", path.name], cwd=path.parent,
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    date = r.stdout.strip()
    return r.returncode == 0 and len(date) == 10 and date > day


def _archive_kind(path: Path) -> tuple[str, str, int] | None:
    """(`theme` ou `route_pack`, nom annoncé, octets décompressés) d'une archive, None si ce n'en est pas une."""
    try:
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
            names = {Path(i.filename).name: i for i in infos if not i.is_dir()}
            size = sum(i.file_size for i in infos)
            if "theme.json" in names:
                try:
                    meta = json.loads(zf.read(names["theme.json"]).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    meta = {}
                return "theme", str(meta.get("name") or path.stem) if isinstance(meta, dict) else path.stem, size
            if "pack.toml" in names:
                try:
                    meta = tomllib.loads(zf.read(names["pack.toml"]).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    meta = {}
                return "route_pack", str(meta.get("name") or path.stem), size
    except (OSError, zipfile.BadZipFile):
        return None
    return None


def find_archives(home: Path) -> list[dict[str, Any]]:
    """Archives de packs trouvées dans les dossiers de l'import ERG (lot N16), les plus récentes d'abord."""
    from .workout_menu import IMPORT_SOURCES

    found: list[tuple[float, dict[str, Any]]] = []
    seen: set[Path] = set()
    for rel, label in IMPORT_SOURCES:
        directory = home / rel if rel else home
        try:
            entries = [f for f in directory.iterdir() if f.suffix.lower() == ".zip" and f.is_file()]
        except OSError:
            continue
        for f in entries:
            if f in seen:
                continue
            seen.add(f)
            kind = _archive_kind(f)
            if kind:
                found.append((f.stat().st_mtime, {"path": f, "kind": kind[0], "name": kind[1],
                                                   "size": kind[2], "source": label}))
    found.sort(key=lambda t: (-t[0], t[1]["path"].name))
    return [a for _, a in found[:MAX_ARCHIVES]]


def _normalize(text: str) -> str:
    import re
    import unicodedata

    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def archive_item(index: int, a: dict[str, Any], dirs: ContentDirs) -> dict[str, Any]:
    """Élément `archive:N` ; « installé » si un thème ou un pack du même nom est déjà en place."""
    if a["kind"] == "theme":
        installed = dirs.themes is not None and (
            (dirs.themes / _normalize(a["name"])).is_dir() or (dirs.themes / _normalize(a["path"].stem)).is_dir())
        label = f"Thème « {a['name']} »"
    else:
        installed = dirs.gpx is not None and _installed_pack(dirs.gpx, a["name"]) is not None
        label = f"Pack de parcours « {a['name']} »"
    return {"id": f"archive:{index}", "kind": a["kind"], "label": label,
            "detail": f"{a['path'].name}, dans {a['source']}", "state": "installed" if installed else "missing",
            "network": False, "size_mb": _mb(a["size"]), "progress_pct": None}


def route_pack_items(dirs: ContentDirs, skip: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Packs de parcours installés dans le dossier des traces (`pack.toml`), sauf ceux nommés dans `skip`."""
    if dirs.gpx is None or not dirs.gpx.is_dir():
        return []
    out = []
    for d in sorted(p for p in dirs.gpx.iterdir() if p.is_dir() and not p.name.startswith(".")):
        name = _pack_name(d / "pack.toml")
        if not name or name in skip:
            continue
        tracks = sum(1 for f in d.iterdir() if f.is_file() and f.suffix.lower() == ".gpx")
        out.append({"id": f"routes:{d.name}", "kind": "route_pack", "label": f"Pack de parcours « {name} »",
                    "detail": f"{tracks} trace(s) ; ses parcours sont dans la liste des parcours",
                    "state": "installed", "network": False, "size_mb": _mb(_dir_bytes(d)), "progress_pct": None})
    return out


def _theme_name(theme_dir: Path) -> str:
    """Nom annoncé dans `theme.json`, sinon celui du dossier."""
    try:
        meta = json.loads((theme_dir / "theme.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return theme_dir.name
    return str(meta.get("name") or theme_dir.name) if isinstance(meta, dict) else theme_dir.name


def theme_items(dirs: ContentDirs) -> list[dict[str, Any]]:
    """Thèmes installés : taille et dernière utilisation (`.utilisation.json`, écrit par le lanceur)."""
    if dirs.themes is None or not dirs.themes.is_dir():
        return []
    try:
        uses = json.loads((dirs.themes / THEME_USE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        uses = {}
    out = []
    for d in sorted(p for p in dirs.themes.iterdir() if p.is_dir() and (p / "theme.json").is_file()):
        used = str(uses.get(d.name, "")) if isinstance(uses, dict) else ""
        name = _theme_name(d)
        detail = f"dernière utilisation le {used[8:10]}/{used[5:7]}/{used[:4]}" if len(used) >= 10 else "jamais utilisé"
        out.append({"id": f"theme:{d.name}", "kind": "theme", "label": f"Thème « {name} »",
                    "detail": detail + " ; se choisit dans Réglages › Graphisme", "state": "installed",
                    "network": False, "size_mb": _mb(_dir_bytes(d)), "progress_pct": None})
    return out


def disk_info(dirs: ContentDirs) -> dict[str, Any]:
    """Place libre sur le disque des contenus, place des thèmes et leur plafond, en Mo."""
    base = dirs.themes if dirs.themes is not None and dirs.themes.exists() else dirs.workouts
    while not base.exists() and base != base.parent:
        base = base.parent
    try:
        free = _mb(shutil.disk_usage(base).free)
    except OSError:
        free = None
    themes = _mb(_dir_bytes(dirs.themes)) if dirs.themes is not None and dirs.themes.is_dir() else 0.0
    return {"disk_free_mb": free, "themes_mb": themes, "themes_max_mb": round(dirs.themes_max_gb * 1024.0, 1)}


def _run_compiler(args: list[str], on_line: Callable[[str], None] = lambda line: None) -> str:
    """Lance le compilateur ; renvoie sa sortie d'erreur, lève ContentError s'il échoue ou manque."""
    from .launch_compile import compiler_base_cmd

    base = compiler_base_cmd()
    if base is None:
        raise ContentError("compilateur absent (scripts/install.sh)")
    proc = subprocess.Popen(base + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    lines: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        lines.append(line.rstrip())
        on_line(line.rstrip())
    code = proc.wait(timeout=STEP_TIMEOUT_S)
    # Code 1 toléré : cols refusés de `route-pack-build`, traces en erreur de `build-all` (revue de code
    # K4-03 : une vieille trace en erreur ne fait plus afficher l'échec d'une installation réussie).
    if code not in (0, 1) or (code == 1 and args[0] not in ("route-pack-build", "build-all")):
        last = next((ln for ln in reversed(lines) if ln.strip()), f"code {code}")
        raise ContentError(last.removeprefix("openride-compiler : ").strip())
    return "\n".join(lines)


def require_local_map() -> None:
    """Avant une construction par le réseau (lot MR20) : la carte OpenStreetMap locale doit pouvoir servir
    (`openride-compiler carte-locale`, Docker). Sinon ContentError avec la raison écrite : jamais de repli vers les
    serveurs Overpass publics (overpass-api.de a banni nos requêtes le 12/12)."""
    _run_compiler(["carte-locale"])


_BUILD_ERRORS_RE = re.compile(r"Résumé : \d+ compilé\(s\), \d+ ignoré\(s\), (\d+) en erreur")


def _compile_routes(dirs: ContentDirs) -> str:
    """Compile les traces nouvelles ; renvoie une phrase sur les traces en erreur, ou une chaîne vide."""
    out = _run_compiler(["build-all", "--gpx-dir", str(dirs.gpx), "--routes-dir", str(dirs.routes)])
    found = _BUILD_ERRORS_RE.search(out)
    errors = int(found.group(1)) if found else 0
    return f" {errors} trace(s) du dossier des traces en erreur, non compilée(s)." if errors else ""


def install_base_pack(dirs: ContentDirs, pack: str, progress: Callable[[int], None]) -> str:
    """Installe un pack de base depuis le paquet (lot PK1, sans réseau) ; sinon le construit (réseau),
    l'installe dans les traces puis le compile. Lot MR28 : une route du pack dont la version en place vient de
    « Mes routes » est remplacée par celle du pack (son relief) ; l'ancienne est mise de côté, et remise si le
    pack n'a pas pu l'installer."""
    bundle = _bundle(pack)
    ids = sorted({pack_bundle.route_id(p.name) for p in pack_bundle.recipe_files(pack)}
                 | ({r.id for r in bundle.routes} if bundle is not None else set()))
    copies = mes_routes_copies(dirs, ids)
    backup = set_aside_mes_routes(dirs, copies)
    try:
        text = _install_base_pack(dirs, pack, progress)
    finally:
        back = restore_missing_mes_routes(dirs, backup, copies)
    replaced = len(copies) - len(back)
    if replaced:
        text += (f" {replaced} route(s) de « Mes routes » remplacée(s) par la version du pack "
                 f"(anciennes gardées dans {backup}).")
    if back:
        text += f" Gardée(s) dans « Mes routes » faute de version du pack : {', '.join(back)}."
    return text


def _install_base_pack(dirs: ContentDirs, pack: str, progress: Callable[[int], None]) -> str:
    unit = _words(pack).one.split(" ")[0]          # « col », « tour »
    bundle = _bundle(pack)
    if bundle is not None and dirs.gpx is not None:
        try:
            pack_bundle.install(bundle, dirs.gpx, dirs.routes, progress)
        except pack_bundle.BundleError as exc:
            raise ContentError(str(exc)) from exc
        extra = recipes_beyond_bundle(pack, bundle, dirs)
        note = _build_beyond_bundle(pack, bundle, dirs, extra) if extra else ""
        have = pack_bundle.installed_count(bundle, dirs.routes) + sum(
            (dirs.routes / f"{rid}.world" / "manifest.json").is_file() for rid in extra)
        return f"Pack installé : {have} {unit}(s) sur {len(bundle.routes) + len(extra)}." + note
    require_local_map()
    pkg = _compiler_package()
    total = max(1, len([p for p in (pkg / "route_packs" / pack).glob("*.toml") if p.name != "pack.toml"])
                if pkg else 1)
    seen = [0]

    def line(text: str) -> None:
        if text.startswith("  ") and " : " in text:   # une ligne par col construit ou refusé
            seen[0] += 1
            progress(int(80 * seen[0] / total))

    out = _run_compiler(["route-pack-build", pack, "--install", "--gpx-dir", str(dirs.gpx)], line)
    refused = sum(1 for ln in out.splitlines() if ln.strip().startswith("refusé"))
    progress(80)
    note = _compile_routes(dirs)
    done = total - refused
    return f"Pack installé : {done} {unit}(s) sur {total}" + (f", {refused} refusé(s)." if refused else ".") + note


def _build_beyond_bundle(pack: str, bundle: pack_bundle.BundledPack, dirs: ContentDirs, extra: list[str]) -> str:
    """Construit sur la carte locale les routes du pack absentes du paquet (lot MR20), range leurs traces dans le
    dossier du pack installé, puis les compile. ContentError sans carte locale (rien n'est construit)."""
    require_local_map()
    folder = _installed_pack(dirs.gpx, bundle.name)
    if folder is None:
        raise ContentError(f"dossier du pack « {bundle.name} » introuvable dans les traces")
    with tempfile.TemporaryDirectory(prefix=".routes-hors-paquet-", dir=dirs.gpx) as tmp:
        out = _run_compiler(["route-pack-build", pack, "--only", ",".join(extra), "--out", tmp])
        for built in sorted(Path(tmp).glob("*/*.gpx")):
            sidecar = built.with_suffix(".toml")
            shutil.copy2(built, folder / built.name)
            if sidecar.is_file():
                shutil.copy2(sidecar, folder / sidecar.name)
    refused = sum(1 for ln in out.splitlines() if ln.strip().startswith("refusé"))
    note = _compile_routes(dirs)
    return (f" {refused} route(s) hors du paquet refusée(s)." if refused else "") + note


def install_missing_packs(dirs: ContentDirs, packs: list[str] | None = None, essai: bool = False,
                          install: Callable[[ContentDirs, str, Callable[[int], None]], str] | None = None
                          ) -> list[tuple[str, str, str]]:
    """Lot MR6 (demande du 8/12) : à la fin de « Mettre à jour », routes livrées avec le jeu qui manquent encore
    (pack pas encore installé, ou route ajoutée à un pack par une mise à jour). Même chemin que Contenus →
    Installer (`install_base_pack`) : copie depuis le paquet, sinon construction depuis les recettes (réseau),
    jamais d'écrasement d'un parcours compilé. Renvoie (pack, état avant, phrase) par pack non complet ; une
    panne (réseau, compilateur) n'arrête pas les autres packs et laisse le pack pour la mise à jour suivante."""
    install = install or install_base_pack
    done: list[tuple[str, str, str]] = []
    for pack in packs if packs is not None else base_packs():
        item = pack_item(dirs, pack)
        if item is None or item["state"] == "installed":
            continue
        label = item["label"]
        if essai:
            done.append((pack, item["state"], f"{label} : à compléter"))
            continue
        try:
            done.append((pack, item["state"], f"{label} : {install(dirs, pack, lambda pct: None)}"))
        except (ContentError, OSError, subprocess.SubprocessError) as exc:
            done.append((pack, item["state"], f"{label} : pas maintenant ({exc}) ; réessayé à la prochaine mise à jour"))
    return done


def install_archive(a: dict[str, Any], dirs: ContentDirs, progress: Callable[[int], None]) -> str:
    if a["kind"] == "theme":
        args = ["theme-install", str(a["path"])]
        if dirs.themes is not None:
            args += ["--themes-dir", str(dirs.themes)]
        out = _run_compiler(args)
        # Packs retirés par le ménage de la bibliothèque : dits à l'écran (revue de code K4-01).
        gone = re.findall(r"pack « ([^»]+) » retiré", out)
        note = f" Place dépassée : thème(s) retiré(s) : {', '.join(gone)}." if gone else ""
        return f"Thème « {a['name']} » installé : il se choisit dans Réglages › Graphisme." + note
    _run_compiler(["route-pack-install", str(a["path"]), "--gpx-dir", str(dirs.gpx)])
    progress(50)
    try:
        require_local_map()
    except ContentError as exc:   # traces installées ; compilées au prochain lancement (lot N11) ou essai
        return f"Pack de parcours « {a['name']} » installé, pas encore compilé : {exc}."
    note = _compile_routes(dirs)
    return f"Pack de parcours « {a['name']} » installé et compilé." + note


# --- catalogue et installation en cours -----------------------------------------------------------

@dataclass
class ContentJob:
    """Installation en cours : élément, avancement, compte rendu."""
    id: str
    progress_pct: int = 0
    done: bool = False
    message: str = ""
    failed: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def set_progress(self, pct: int) -> None:
        with self._lock:
            self.progress_pct = max(self.progress_pct, min(100, int(pct)))


class ContentService:
    """Liste des contenus et installation unique en cours (`start` puis `run` dans un fil)."""

    def __init__(self, dirs: ContentDirs) -> None:
        self.dirs = dirs
        self.job: ContentJob | None = None
        self.last_message = ""
        self._archives: list[dict[str, Any]] = []   # archives proposées par le dernier `items()`

    @property
    def busy(self) -> bool:
        return self.job is not None and not self.job.done

    def items(self) -> list[dict[str, Any]]:
        parts = starter_parts(self.dirs)
        out = [{"id": STARTER_ID, "kind": "starter", "label": "Contenus de départ",
                "detail": starter_detail(parts), "state": _state_of(parts), "network": False,
                "size_mb": None, "progress_pct": None}]
        packs = [it for it in (pack_item(self.dirs, p) for p in base_packs()) if it]
        out += [{k: v for k, v in it.items() if k != "pack_name"} for it in packs]
        if self.dirs.home is not None and not self.busy:   # liste figée pendant une installation
            self._archives = find_archives(self.dirs.home)
        # Archive déjà installée : la ligne du thème ou du pack installé la remplace.
        out += [it for it in (archive_item(i, a, self.dirs) for i, a in enumerate(self._archives))
                if it["state"] != "installed"]
        out += route_pack_items(self.dirs, skip=tuple(it["pack_name"] for it in packs))
        out += theme_items(self.dirs)
        out = out[:MAX_ITEMS]
        if self.busy:
            for it in out:
                if it["id"] == self.job.id:
                    it["state"] = "installing"
                    it["progress_pct"] = self.job.progress_pct
        return out

    def message(self, cmd_id: int) -> dict[str, Any]:
        return {"type": "contents", "v": 1, "request_cmd_id": cmd_id, "items": self.items(),
                "busy": self.job.id if self.busy else None, "message": self.last_message,
                **disk_info(self.dirs)}

    def _base_pack(self, content_id: str) -> str | None:
        """Pack de base nommé par l'identifiant d'une ligne (`routes:<pack>`), s'il est proposé."""
        for pack in base_packs():
            if content_id == pack_content_id(pack) and pack_item(self.dirs, pack) is not None:
                return pack
        return None

    def _archive(self, content_id: str) -> dict[str, Any] | None:
        try:
            return self._archives[int(content_id.split(":", 1)[1])]
        except (IndexError, ValueError):
            return None

    def start(self, content_id: str) -> ContentJob:
        """Réserve l'installation ; ContentError si l'élément est inconnu ou si une autre tourne."""
        known = content_id == STARTER_ID or self._base_pack(content_id) is not None \
            or (content_id.startswith("archive:") and self._archive(content_id) is not None)
        if not known:
            raise ContentError(f"contenu inconnu : {content_id}")
        if self.busy:
            raise ContentError("une installation est déjà en cours")
        self.job = ContentJob(content_id)
        self.last_message = ""
        return self.job

    def run(self, job: ContentJob) -> None:
        """Corps de l'installation (dans un fil) ; ne lève jamais."""
        try:
            if job.id == STARTER_ID:
                job.message = install_starter(self.dirs, job.set_progress)
            elif (pack := self._base_pack(job.id)) is not None:
                job.message = install_base_pack(self.dirs, pack, job.set_progress)
            else:
                job.message = install_archive(self._archive(job.id), self.dirs, job.set_progress)
        except (ContentError, OSError, ValueError, subprocess.SubprocessError) as exc:
            job.failed = True
            job.message = f"Installation impossible : {exc}"
        job.set_progress(100)
        job.done = True
        self.last_message = job.message
