"""Catalogue des parcours `.world` et des traces GPX (Lot I2, SRS §7 et §11).

Recense en lecture seule les parcours de ``routes_root`` et les traces de ``gpx_dir``. Une trace
est un fichier ``.gpx``, ``.fit``, ``.tcx``, ``.fit.gz``, ``.tcx.gz`` ou ``.zip`` (export Garmin,
lot O5 ; extension sans casse). Son identifiant est son nom normalisé sans extension ; deux
traces de même identifiant (``col.gpx`` et ``col.fit``) : la première dans l'ordre de
``TRACK_SUFFIXES`` (puis du nom) gagne, l'autre est écartée et signalée par ``track_conflicts``.
Les traces sont lues dans ``gpx_dir`` et dans ses sous-dossiers directs (packs de parcours,
lot O15).

Chaque parcours porte sa fiche (lot O15, ``route_stats``) : ``stats`` (fiche calculée, lue dans le
manifeste ou recalculée pour un ``.world`` ancien) et ``library`` (fiche saisie ``<trace>.toml``,
lue à côté de la trace, sinon dans le manifeste). ``query`` trie et filtre la liste.
Statuts :
- ``ready`` : ``.world`` valide dont le GPX source est absent ou inchangé (même SHA-256) ;
- ``outdated`` : ``.world`` valide mais le GPX source a été modifié (SHA-256 différent) ;
- ``to_compile`` : fichier ``.gpx`` sans ``.world`` correspondant ;
- ``invalid`` : dossier ``.world`` illisible ou invalide selon ``load_world``.

Le parcours de démonstration ``demo`` figure toujours en première position.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import tomllib
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path

from .config import GPX_DIR, ROUTES_DIR
from .demo_world import DEMO_LENGTH_M, DEMO_NAME
from .route import WorldError, load_world
from .route_pins import pin_of
from .route_stats import LibraryError, compute_stats, load_library, sidecar_path, stats_usable
from .route_stats import query  # noqa: F401  (catalog.query, tri et filtres du lot O15)

log = logging.getLogger("catalog")


# Extensions des traces, dans l'ordre de priorité en cas de conflit (lot O5).
TRACK_SUFFIXES = (".gpx", ".fit", ".fit.gz", ".tcx", ".tcx.gz", ".zip")


def track_stem(name: str) -> tuple[str, int] | None:
    """Nom sans extension de trace et rang de l'extension dans `TRACK_SUFFIXES` ; None si ce n'est pas une trace."""
    low = name.lower()
    for rank, suffix in sorted(enumerate(TRACK_SUFFIXES), key=lambda rs: -len(rs[1])):
        if low.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)], rank
    return None


# Pack local « Mes routes » (lot MR28, demande du 16/12) : sa copie d'une route cède la place à la même route
# livrée dans un pack du jeu (relief IGN ou FABDEM de « Routes du monde », Copernicus pour « Mes routes »).
LOCAL_PACK_NAME = "Mes routes"


def _is_local_pack(folder: Path, seen: dict[Path, bool]) -> bool:
    """Vrai si `folder` est le dossier des traces du pack local « Mes routes » (nom lu dans son pack.toml)."""
    if folder not in seen:
        try:
            seen[folder] = tomllib.loads((folder / "pack.toml").read_text(encoding="utf-8")).get("name") \
                == LOCAL_PACK_NAME
        except (OSError, ValueError):
            seen[folder] = False
    return seen[folder]


def _track_files(gpx_dir: Path) -> list[Path]:
    """Fichiers de `gpx_dir` et de ses sous-dossiers directs non cachés (packs de parcours)."""
    if not gpx_dir.is_dir():
        return []
    files = []
    for p in gpx_dir.iterdir():
        if p.is_file():
            files.append(p)
        elif p.is_dir() and not p.name.startswith("."):
            files.extend(q for q in p.iterdir() if q.is_file())
    return files


def scan_tracks(gpx_dir: Path) -> tuple[list[Path], list[tuple[Path, Path]]]:
    """Traces retenues (une par identifiant, triées par nom) et conflits `(écartée, retenue)`. Entre deux traces
    du même identifiant, celle d'un pack du jeu passe avant la copie de « Mes routes » (lot MR28), puis
    l'extension la mieux classée, puis le nom."""
    candidates: list[tuple[str, bool, int, str, Path]] = []
    local: dict[Path, bool] = {}
    for p in _track_files(Path(gpx_dir)):
        ts = track_stem(p.name)
        if ts is not None:
            candidates.append((_normalize_name(ts[0]), _is_local_pack(p.parent, local), ts[1], p.name, p))
    winners: dict[str, Path] = {}
    conflicts: list[tuple[Path, Path]] = []
    for norm, _is_mes_routes, _rank, _name, p in sorted(candidates):
        if norm in winners:
            conflicts.append((p, winners[norm]))
        else:
            winners[norm] = p
    return sorted(winners.values(), key=lambda p: p.name), conflicts


def track_conflicts(gpx_dir: Path = GPX_DIR) -> list[tuple[Path, Path]]:
    """Traces écartées parce qu'une autre a le même identifiant : `(écartée, retenue)`."""
    return scan_tracks(gpx_dir)[1]


@dataclass(frozen=True)
class RouteEntry:
    id: str                      # nom du parcours (dossier sans « .world »), ou nom du GPX
    name: str
    status: str                  # "ready", "to_compile", "outdated", "invalid"
    length_m: float | None
    route_type: str | None       # open, loop, out_and_back
    has_terrain: bool
    gpx_path: Path | None
    error: str | None = None
    stats: dict | None = None    # fiche calculée (lot O15)
    library: dict | None = None  # fiche saisie (lot O15)
    pin: dict | None = None      # épingle du globe {lat, lon, place} (lot SP1, route_pins.py)


# Plan C « Routes du monde », lot PC3 (décision du 3/12 : regrouper sans déplacer) : tout parcours à topographie
# réelle d'un pack livré porte l'étiquette `monde`, calculée ici depuis le pack.toml de son dossier. Les dossiers
# installés, les fiches et les identifiants (records, ligue) ne changent pas ; aucune migration.
WORLD_TAG = "monde"
WORLD_PACK_NAMES = frozenset({"Cols célèbres", "Tours célèbres", "Routes du monde"})


def _pack_name(folder: Path) -> str | None:
    meta = folder / "pack.toml"
    try:
        data = tomllib.loads(meta.read_text(encoding="utf-8")) if meta.is_file() else {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    name = data.get("name")
    return name.strip() if isinstance(name, str) else None


def _with_world_tag(lib: dict | None, track: Path | None) -> dict | None:
    """Ajoute l'étiquette `monde` à la fiche d'une trace rangée dans un pack « Routes du monde » (lot PC3)."""
    if track is None or _pack_name(track.parent) not in WORLD_PACK_NAMES:
        return lib
    out = dict(lib or {})
    out["tags"] = sorted(set(out.get("tags") or []) | {WORLD_TAG})
    return out


def _library_for(track: Path | None, manifest: dict | None) -> dict | None:
    """Fiche saisie : `<trace>.toml` à côté de la trace, sinon celle copiée dans le manifeste ; étiquette `monde`
    ajoutée aux parcours des packs à topographie réelle (lot PC3)."""
    if track is not None:
        stem = track_stem(track.name)
        side = sidecar_path(track, stem[0] if stem else track.stem)
        if side.is_file():
            try:
                return _with_world_tag(load_library(side), track)
            except LibraryError as exc:
                log.warning("fiche de parcours ignorée : %s", exc)
                return _with_world_tag(None, track)
    lib = (manifest or {}).get("library")
    return _with_world_tag(lib if isinstance(lib, dict) else None, track)


def _normalize_name(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    name = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return name or "parcours"


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _peek_manifest_source(world_dir: Path) -> tuple[str | None, str | None]:
    """Lit source.gpx et source.gpx_sha256 dans manifest.json même si route.json est invalide."""
    try:
        data = json.loads((world_dir / "manifest.json").read_text(encoding="utf-8"))
        if isinstance(data, dict):
            src = data.get("source")
            if isinstance(src, dict):
                gpx_name = src.get("gpx")
                gpx_sha = src.get("gpx_sha256")
                return (
                    str(gpx_name) if isinstance(gpx_name, str) and gpx_name else None,
                    str(gpx_sha) if isinstance(gpx_sha, str) and gpx_sha else None,
                )
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        pass
    return None, None


def list_routes(routes_root: Path = ROUTES_DIR, gpx_dir: Path = GPX_DIR) -> list[RouteEntry]:
    """Liste tous les parcours (.world et traces) avec leur statut, 'demo' toujours en premier."""
    routes_root = Path(routes_root)
    gpx_dir = Path(gpx_dir)

    # Indexe les fichiers GPX disponibles : nom de fichier -> (chemin, sha256, id normalisé)
    gpx_by_name: dict[str, tuple[Path, str, str]] = {}
    gpx_by_sha: dict[str, list[Path]] = {}
    gpx_by_norm_id: dict[str, Path] = {}

    tracks, conflicts = scan_tracks(gpx_dir)
    for lost, kept in conflicts:
        log.warning("traces : %s écartée, même parcours que %s", lost.name, kept.name)
    for gpx_file in tracks:
        try:
            sha = _sha256_of(gpx_file)
        except OSError:
            continue
        norm_id = _normalize_name(track_stem(gpx_file.name)[0])
        gpx_by_name[gpx_file.name] = (gpx_file, sha, norm_id)
        gpx_by_sha.setdefault(sha, []).append(gpx_file)
        gpx_by_norm_id.setdefault(norm_id, gpx_file)

    matched_gpx: set[Path] = set()
    world_entries: list[RouteEntry] = []
    demo_entry: RouteEntry | None = None

    if routes_root.is_dir():
        world_dirs = sorted(
            p for p in routes_root.iterdir()
            if p.is_dir() and p.name.endswith(".world") and not p.name.startswith(".")
        )
        for wdir in world_dirs:
            route_id = wdir.name[: -len(".world")]
            world = None
            err_msg: str | None = None
            try:
                world = load_world(wdir)
            except WorldError as exc:
                err_msg = str(exc)
                src_gpx_name, src_gpx_sha = _peek_manifest_source(wdir)
            else:
                src = world.manifest.get("source")
                if isinstance(src, dict):
                    gn, gs = src.get("gpx"), src.get("gpx_sha256")
                    src_gpx_name = str(gn) if isinstance(gn, str) and gn else None
                    src_gpx_sha = str(gs) if isinstance(gs, str) and gs else None
                else:
                    src_gpx_name, src_gpx_sha = None, None

            # Recherche du GPX correspondant par nom de source, puis par SHA-256, puis par identifiant normalisé
            matched_path: Path | None = None
            matched_sha: str | None = None
            if src_gpx_name and src_gpx_name in gpx_by_name:
                matched_path, matched_sha, _ = gpx_by_name[src_gpx_name]
            elif src_gpx_sha and src_gpx_sha in gpx_by_sha:
                matched_path = gpx_by_sha[src_gpx_sha][0]
                matched_sha = src_gpx_sha
            elif route_id in gpx_by_norm_id:
                cand = gpx_by_norm_id[route_id]
                matched_path = cand
                matched_sha = gpx_by_name[cand.name][1]

            if matched_path is not None:
                matched_gpx.add(matched_path)

            if world is None:
                entry = RouteEntry(
                    id=route_id,
                    name=route_id,
                    status="invalid",
                    length_m=None,
                    route_type=None,
                    has_terrain=False,
                    gpx_path=matched_path,
                    error=err_msg,
                    library=_library_for(matched_path, None),
                )
            else:
                layers = world.manifest.get("layers") or {}
                terrain_layer = layers.get("terrain") if isinstance(layers, dict) else None
                has_terrain = bool(isinstance(terrain_layer, dict) and terrain_layer.get("present"))

                status = "ready"
                if matched_path is not None and src_gpx_sha is not None and matched_sha != src_gpx_sha:
                    status = "outdated"
                elif matched_path is not None and src_gpx_sha is None and route_id != DEMO_NAME:
                    status = "outdated"

                stats = world.manifest.get("stats")
                if not stats_usable(stats):   # .world compilé avant le lot O15
                    r = world.route
                    stats = compute_stats({"n": r.n, "ds_m": r.ds_m, "length_m": r.length_m, "alt_m": r.alt_m})
                library = _library_for(matched_path, world.manifest)
                entry = RouteEntry(
                    id=route_id,
                    name=world.name,
                    status=status,
                    length_m=world.route.length_m,
                    route_type=world.route.type,
                    has_terrain=has_terrain,
                    gpx_path=matched_path,
                    error=None,
                    stats=stats,
                    library=library,
                    pin=pin_of(route_id, world.manifest, library),
                )

            if route_id == DEMO_NAME:
                demo_entry = entry
            else:
                world_entries.append(entry)

    # Le parcours de démonstration est toujours listé en premier (sans écriture disque s'il est absent).
    if demo_entry is None:
        demo_entry = RouteEntry(
            id=DEMO_NAME,
            name=DEMO_NAME,
            status="ready",
            length_m=DEMO_LENGTH_M,
            route_type="open",
            has_terrain=False,
            gpx_path=None,
            error=None,
            pin=pin_of(DEMO_NAME, None),
        )

    # GPX non encore compilés
    uncompiled_entries: list[RouteEntry] = []
    for gpx_path, _sha, norm_id in gpx_by_name.values():
        if gpx_path in matched_gpx:
            continue
        uncompiled_entries.append(
            RouteEntry(
                id=norm_id,
                name=track_stem(gpx_path.name)[0],
                status="to_compile",
                length_m=None,
                route_type=None,
                has_terrain=False,
                gpx_path=gpx_path,
                error=None,
                library=_library_for(gpx_path, None),
            )
        )

    other_entries = sorted((_named(e) for e in world_entries + uncompiled_entries), key=lambda e: (e.id, e.name))
    return [demo_entry, *other_entries]


def _named(entry: RouteEntry) -> RouteEntry:
    """Nom affiché : celui de la fiche saisie (`name` du `<trace>.toml`, « Abra Málaga ») quand elle en porte un,
    sinon celui du `.world` (identifiant normalisé pour une trace compilée, « abra-malaga »). L'identifiant ne change pas."""
    name = (entry.library or {}).get("name")
    return replace(entry, name=name) if isinstance(name, str) and name.strip() else entry
