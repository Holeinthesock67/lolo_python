"""Ligne de commande `openride-compiler` (lot B1 §3.3).

    openride-compiler build <trace .gpx|.fit|.tcx|.fit.gz|.tcx.gz|.zip> [--name NOM] [--out DOSSIER] [--out-and-back] [--force]
                            [--layers route,terrain,biome,buildings,vegetation,poi,water,coast,roads,bridges,tunnels,segments] [--offline]
                            [--biome ID] [--variant GROUND,ROOFS[,LANDSCAPE]]
    openride-compiler add-layer <dossier.world> terrain|biome|buildings|vegetation|poi|water|coast|roads|bridges|tunnels|segments [--offline]
                                [--manual FICHIER.segments.toml] [--biome ID] [--variant GROUND,ROOFS[,LANDSCAPE]]
    openride-compiler list | build-all [--layers ...] [--biome ID] [--variant GROUND,ROOFS[,LANDSCAPE]] [--dry-run] [--offline]
    openride-compiler theme-check <dossier du thème>
    openride-compiler theme-pack <dossier du thème> [--levels 512,1024,2048] [--fix-seams]   (lot P20, Pillow)
    openride-compiler theme-list [--themes-dir D] [--json]
    openride-compiler theme-install SOURCE [--name NOM] [--force] [--themes-dir D]   (SOURCE : dossier, .zip ou https://)
    openride-compiler cache-info [--json] | cache-clean [--generated | --all] [--yes]
    openride-compiler region-add <région Geofabrik> [--keep-pbf] | region-update <région> | region-list [--json]
    openride-compiler verify <dossier.world>
    openride-compiler info <dossier.world>
    openride-compiler compare-garmin <dossier.world> --pente-max P --dplus D [--longueur KM] [--fenetre 100] [--json]
    openride-compiler world-measure --lat LAT --lon LON [--heading DEG] [--km 10] [--region R] [--synthetic]
    openride-compiler route-precheck <pack|dossier de recettes> [--only ID,ID] [--out DOSSIER] [--offline]
                                     [--reprises-differees 10,30,90] [--longueur-km MIN,MAX]   (lots NR1, NR2)
    openride-compiler route-prefetch <pack|dossier de recettes> [--only ID,ID] [--archive DOSSIER]
                                     [--reprises-differees 10,30,90]   (lot NR2)

Codes de retour : 0 succès, 1 erreur d'entrée, 2 erreur interne ; route-precheck et route-prefetch : 1 si une
route est refusée, 3 si aucune n'est refusée mais au moins une reste en panne de réseau (état RÉSEAU).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from dataclasses import dataclass, replace as _dc_replace
from pathlib import Path

from . import __version__
from . import constants as C
from .cache import Log, stderr_log
from .elevation import CopernicusGlo30Provider, ElevationProvider
from .errors import EXIT_INPUT, EXIT_INTERNAL, EXIT_NETWORK, EXIT_OK, CompileError
from .frame import LocalFrame
from . import biomes as BIO
from . import regional as REG
from .landcover import LandcoverSource, WorldCoverSource
from .track_formats import read_track, scan_tracks, track_stem
from .osm import OverpassClient
from .coast import build_coast, coast_manifest, write_coast_dir
from .surface import apply_surface, fetch_ways, surface_summary
from . import bridges as BR
from . import building_simplify as BS
from . import tunnels as TU
from .osm_layers import (
    add_sea_areas,
    build_osm_layers,
    buildings_manifest,
    dem_height,
    load_existing_near_tiles,
    poi_manifest,
    replace_layer_dir,
    roads_manifest,
    sample_terrain_y,
    vegetation_manifest,
    water_manifest,
    write_buildings_dir,
    write_poi_dir,
    write_roads_dir,
    write_vegetation_dir,
    write_water_dir,
)
from .pipeline import biome_tile_keys, build_biome, compile_route
from . import segments_layer as SEG
from . import route_stats as RS
from .route_pack import pack_layers
from .route_stats import (SORT_KEYS, LibraryError, compute_stats, duration_at, load_library, query,
                          sidecar_path, stats_usable)
from .terrain import NEAR, build_terrain, fit_route_ground, load_terrain_tiles, replace_terrain_dir, terrain_manifest, write_terrain
from .water_terrain import chunk_areas, read_world_areas, sink_route_tiles
from .theme import check_theme
from .verify import verify_world, world_info
from .worldgen import measure, region, store, vector_tiles
from .writer import (biome_manifest, build_manifest, normalize_name, replace_biome_dir, replace_manifest,
                     sha256_of, shares_text, write_biome, write_world)

LAYERS = C.WORLD_LAYERS
DEFAULT_LAYERS = C.DEFAULT_WORLD_LAYERS
OSM_LAYERS = ("buildings", "vegetation", "poi", "water", "coast", "roads", "bridges", "tunnels")   # bridges : lot EA4 ; tunnels : EA5
# Couches tirées de la côte OSM (lot U3) : la mer de la couche eau et la couche côte.
COAST_LAYERS = ("water", "coast")


def make_provider(offline: bool, log: Log = stderr_log) -> ElevationProvider:
    """Source d'altitude de la ligne de commande (remplacée par une source synthétique dans les tests)."""
    return CopernicusGlo30Provider(offline=offline, log=log)


def make_osm_client(offline: bool, log: Log = stderr_log) -> OverpassClient:
    """Client Overpass de la ligne de commande (remplacé dans les tests)."""
    return OverpassClient(offline=offline, log=log)


def make_landcover(offline: bool, log: Log = stderr_log) -> LandcoverSource:
    """Occupation du sol de la couche biome (remplacée par une petite grille synthétique dans les tests)."""
    return WorldCoverSource(offline=offline, log=log)


def make_biome_osm_client(offline: bool, log: Log = stderr_log) -> OverpassClient | None:
    """Client Overpass des polygones de la couche biome (remplacé dans les tests)."""
    return OverpassClient(offline=offline, log=log)


def parse_biome(text: str) -> str:
    if text not in BIO.INDEX:
        raise argparse.ArgumentTypeError(f"biomes possibles : {', '.join(BIO.BIOMES)} ; reçu : {text!r}")
    return text


VARIANT_HELP = ("variante régionale (lot U4) imposée à toutes les tuiles de la couche biome, ex. basalte,ardoise "
                "ou gres_rose,,canyon (paysage du lot U25 en troisième membre facultatif ; un membre vide reste null)")


def parse_variant(text: str) -> dict:
    try:
        return REG.parse_forced(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def parse_layers(text: str) -> tuple[str, ...]:
    layers = tuple(dict.fromkeys(s.strip() for s in text.split(",") if s.strip()))
    unknown = [la for la in layers if la not in LAYERS]
    if unknown or "route" not in layers:
        raise argparse.ArgumentTypeError(
            f"couches possibles : {', '.join(LAYERS)} (route obligatoire) ; reçu : {text!r}")
    return layers


class _Parser(argparse.ArgumentParser):
    """Une erreur d'usage est une erreur d'entrée (code 1), pas une erreur interne."""

    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        self.exit(EXIT_INPUT, f"{self.prog} : erreur : {message}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="openride-compiler", description="Compile une trace GPX, FIT ou TCX en parcours .world.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)

    b = sub.add_parser("build", help="compile une trace GPX, FIT ou TCX en dossier .world")
    b.add_argument("gpx", type=Path, help="trace GPX, FIT ou TCX, ou export Garmin .fit.gz, .tcx.gz, .zip "
                   "(format reconnu par l'extension ou le contenu)")
    b.add_argument("--name", help="nom du parcours (défaut : nom du fichier normalisé)")
    b.add_argument("--out", type=Path, default=C.ROUTES_DIR, help=f"dossier de sortie (défaut : {C.ROUTES_DIR})")
    b.add_argument("--out-and-back", action="store_true", help="aller-retour : la trace puis son inverse")
    b.add_argument("--force", action="store_true", help="remplace un .world existant")
    b.add_argument("--layers", type=parse_layers, default=None,
                   help="couches à produire, séparées par des virgules (défaut : `layers` du pack.toml du dossier "
                        "de la trace, sinon route,terrain,biome,segments)")
    b.add_argument("--biome", type=parse_biome, default=None, metavar="ID",
                   help="impose ce biome à tout le parcours (255 partout, sans WorldCover ni OSM) ; "
                        "identifiants du Format .world §8 quater")
    b.add_argument("--variant", type=parse_variant, default=None, metavar="GROUND,ROOFS[,LANDSCAPE]",
                   help=VARIANT_HELP)
    b.add_argument("--no-surface", action="store_true",
                   help="ne cherche pas la surface de la route dans OSM (pas de colonne surface, avant U20)")
    b.add_argument("--no-horizon", action="store_true",
                   help="pas de niveau de terrain horizon (relief à 500 m jusqu'à 40 km, lot JP4)")
    b.add_argument("--offline", action="store_true",
                   help="interdit le réseau : les tuiles d'altitude et OSM doivent être en cache")

    a = sub.add_parser("add-layer", help="régénère une couche d'un .world existant")
    a.add_argument("world", type=Path)
    a.add_argument("layer", choices=["terrain", "biome", "buildings", "vegetation", "poi", "water", "coast", "roads",
                                     "bridges", "tunnels", "segments"])
    a.add_argument("--biome", type=parse_biome, default=None, metavar="ID",
                   help="couche biome : impose ce biome à tout le parcours (255 partout)")
    a.add_argument("--variant", type=parse_variant, default=None, metavar="GROUND,ROOFS[,LANDSCAPE]",
                   help=VARIANT_HELP)
    a.add_argument("--no-horizon", action="store_true",
                   help="terrain : pas de niveau horizon (relief à 500 m jusqu'à 40 km, lot JP4)")
    a.add_argument("--manual", type=Path, default=None,
                   help="segments : fichier <parcours>.segments.toml (défaut : celui de la trace source, "
                        "cherché à côté du .world puis dans ~/OpenRide/GPX)")
    a.add_argument("--offline", action="store_true",
                   help="interdit le réseau : les données doivent être en cache")

    v = sub.add_parser("verify", help="contrôle un dossier .world")
    v.add_argument("world", type=Path)

    i = sub.add_parser("info", help="résume un dossier .world")
    i.add_argument("world", type=Path)

    cg = sub.add_parser("compare-garmin", help="pente maximale, D+ et longueur face aux valeurs de Garmin Connect "
                                               "(lot X31, recette 1.0 ligne 22)")
    cg.add_argument("world", type=Path)
    cg.add_argument("--pente-max", type=float, required=True, help="pente maximale lue dans Garmin Connect (%%)")
    cg.add_argument("--dplus", type=float, required=True, help="dénivelé positif lu dans Garmin Connect (m)")
    cg.add_argument("--longueur", type=float, help="longueur lue dans Garmin Connect (km)")
    cg.add_argument("--fenetre", type=float, default=RS.MAX_GRADE_WINDOW_M,
                    help=f"fenêtre glissante de la pente maximale en m (défaut {RS.MAX_GRADE_WINDOW_M:g})")
    cg.add_argument("--json", action="store_true", help="résultat en JSON")

    tc = sub.add_parser("theme-check", help="contrôle un dossier de thème visuel")
    tc.add_argument("theme_dir", type=Path)
    tp = sub.add_parser("theme-pack", help="fabrique les niveaux de textures d'un pack de thème (lot P20, Pillow)")
    tp.add_argument("theme_dir", type=Path, help="dossier du pack (images d'origine à la racine)")
    tp.add_argument("--levels", default="512,1024,2048",
                    help="côtés des niveaux en pixels, séparés par des virgules (défaut : 512,1024,2048)")
    tp.add_argument("--fix-seams", action="store_true",
                    help="raccorde d'abord les images tileable de provenance.toml (fondu des bords opposés)")

    default_gpx = Path.home() / "OpenRide" / "GPX"
    ls = sub.add_parser("list", help="liste les parcours (.world et traces .gpx, .fit, .tcx, .fit.gz, .tcx.gz, .zip) et leur statut")
    ls.add_argument("--gpx-dir", type=Path, default=default_gpx,
                    help=f"dossier des traces GPX (défaut : {default_gpx})")
    ls.add_argument("--routes-dir", type=Path, default=C.ROUTES_DIR,
                    help=f"dossier des parcours .world (défaut : {C.ROUTES_DIR})")
    ls.add_argument("--sort", choices=SORT_KEYS, help="trie par nom, distance, dénivelé positif, pente "
                    "maximale, durée estimée ou difficulté (croissant)")
    ls.add_argument("--reverse", action="store_true", help="tri décroissant")
    ls.add_argument("--tag", help="seulement les parcours portant cette étiquette (fiche .toml)")
    ls.add_argument("--region", help="seulement les parcours dont la région contient ce texte")
    ls.add_argument("--status", choices=["ready", "to_compile", "outdated", "invalid"])
    ls.add_argument("--min-km", type=float, help="distance minimale en km")
    ls.add_argument("--max-km", type=float, help="distance maximale en km")
    ls.add_argument("--max-difficulty", type=int, choices=range(1, 6), metavar="1-5",
                    help="difficulté maximale (1 à 5)")
    ls.add_argument("--ftp", type=float, help="puissance de la durée estimée (défaut : FTP de config.toml, "
                    "sinon 200 W)")
    ls.add_argument("--json", action="store_true", help="sortie JSON (fiches complètes)")

    rpi = sub.add_parser("route-pack-install",
                         help="installe un pack de parcours (dossier ou .zip de traces et de fiches .toml)")
    rpi.add_argument("source", type=Path, help="dossier du pack ou archive .zip")
    rpi.add_argument("--name", help="nom du pack (défaut : pack.toml, sinon nom de la source)")
    rpi.add_argument("--force", action="store_true", help="remplace un pack installé du même nom")
    rpi.add_argument("--gpx-dir", type=Path, default=default_gpx,
                     help=f"dossier des traces, le pack va dans un sous-dossier (défaut : {default_gpx})")
    rpb = sub.add_parser("route-pack-build",
                         help="construit un pack de parcours depuis ses recettes et OpenStreetMap (lot O16)")
    rpb.add_argument("pack", help="pack livré (cols_celebres) ou dossier de recettes .toml")
    rpb.add_argument("--out", type=Path, default=DEFAULT_PACK_WORK_DIR,
                     help=f"dossier de travail où le pack est écrit (défaut : {DEFAULT_PACK_WORK_DIR})")
    rpb.add_argument("--only", help="seulement ces cols, séparés par des virgules (identifiants des recettes)")
    rpb.add_argument("--offline", action="store_true",
                     help="interdit le réseau : routes OSM et tuiles d'altitude doivent être en cache")
    rpb.add_argument("--install", action="store_true",
                     help="installe ensuite le pack dans le dossier des traces (comme route-pack-install --force)")
    rpb.add_argument("--gpx-dir", type=Path, default=default_gpx,
                     help=f"avec --install : dossier des traces (défaut : {default_gpx})")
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
    rpl = sub.add_parser("route-pack-list", help="liste les packs de parcours installés")
    rpl.add_argument("--gpx-dir", type=Path, default=default_gpx,
                     help=f"dossier des traces (défaut : {default_gpx})")
    rpl.add_argument("--json", action="store_true", help="sortie JSON")

    ba = sub.add_parser("build-all", help="compile toutes les traces nouvelles ou modifiées (GPX, FIT, TCX, archives Garmin)")
    ba.add_argument("--gpx-dir", type=Path, default=default_gpx,
                    help=f"dossier des traces GPX (défaut : {default_gpx})")
    ba.add_argument("--routes-dir", type=Path, default=C.ROUTES_DIR,
                    help=f"dossier de sortie des .world (défaut : {C.ROUTES_DIR})")
    ba.add_argument("--layers", type=parse_layers, default=None,
                    help="couches à produire pour chaque trace (défaut : `layers` du pack.toml de la trace, "
                         "sinon route,terrain,biome,segments)")
    ba.add_argument("--biome", type=parse_biome, default=None, metavar="ID",
                    help="impose ce biome à tous les parcours compilés (255 partout)")
    ba.add_argument("--variant", type=parse_variant, default=None, metavar="GROUND,ROOFS[,LANDSCAPE]",
                    help=VARIANT_HELP)
    ba.add_argument("--offline", action="store_true",
                    help="interdit le réseau : les tuiles d'altitude et OSM doivent être en cache")
    ba.add_argument("--dry-run", action="store_true",
                    help="affiche les compilations prévues sans rien écrire")

    tl = sub.add_parser("theme-list", help="liste les thèmes installés et intégrés")
    tl.add_argument("--themes-dir", type=Path, default=None,
                    help="dossier des thèmes (défaut : ~/OpenRide/Themes)")
    tl.add_argument("--json", action="store_true", help="sortie au format JSON")

    ti = sub.add_parser("theme-install",
                        help="installe un pack de thème depuis un dossier, une archive .zip ou une adresse https://")
    ti.add_argument("source", help="dossier du pack, archive .zip ou adresse https:// d'une archive .zip")
    ti.add_argument("--name", help="nom du thème (défaut : tiré de theme.json ou du dossier)")
    ti.add_argument("--force", action="store_true", help="remplace un thème existant")
    ti.add_argument("--themes-dir", type=Path, default=None,
                    help="dossier d'installation des thèmes (défaut : ~/OpenRide/Themes)")

    ci = sub.add_parser("cache-info", help="monde ouvert : taille du cache local, par sorte et par région (lot W2)")
    store.add_info_arguments(ci)
    cc = sub.add_parser("cache-clean", help="monde ouvert : vide le cache local (carrés générés par défaut)")
    store.add_clean_arguments(cc)
    for name, text in (("region-add", "monde ouvert : télécharge un extrait régional Geofabrik et le convertit (lot W3)"),
                       ("region-update", "monde ouvert : retélécharge la région si Geofabrik en publie une plus récente"),
                       ("region-list", "monde ouvert : régions du cache")):
        region.add_arguments(sub.add_parser(name, help=text), name)
    wm = sub.add_parser("world-measure",
                        help="monde ouvert : mesure volumes, temps de génération et débit (lot W0)")
    measure.add_arguments(wm)
    wp = sub.add_parser("world-prefetch",
                        help="monde ouvert : précharge tuiles et relief autour des départs habituels (lot W13)")
    vector_tiles.add_prefetch_arguments(wp)

    return parser


def _report_alt(compiled) -> None:
    check = compiled.alt_check
    if check:
        print(f"altitude GPX / MNT : médiane {check['median_abs_diff_m']} m, max {check['max_abs_diff_m']} m, "
              f"{check['outlier_fraction']:.1%} des points à plus de {C.ALT_OUTLIER_M:.0f} m", file=sys.stderr)
        if "warning" in check:
            print(f"avertissement : {check['warning']}", file=sys.stderr)
    print(f"altitude de la route : {compiled.alt_source}", file=sys.stderr)


def cmd_build(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    stem = track_stem(args.gpx.name)
    name = normalize_name(args.name if args.name else (stem[0] if stem else args.gpx.stem))
    notes: list[str] = []
    points = read_track(args.gpx, notes)
    for note in notes:
        print(f"openride-compiler : {note}", file=sys.stderr)
    # Couches : celles demandées, sinon celles du pack de la trace (`layers` du pack.toml, ex. lacs et villes du pack
    # « Tours célèbres »), sinon celles par défaut ; `build-all` et la construction d'un pack passent par ici.
    args.layers = tuple(args.layers or pack_layers(args.gpx) or DEFAULT_LAYERS)
    final = Path(args.out) / f"{name}.world"
    if final.exists() and not args.force:   # avant tout téléchargement
        raise CompileError(f"{final} existe déjà (utiliser --force pour le remplacer)")
    provider = make_provider(args.offline)
    compiled = compile_route(points, out_and_back=args.out_and_back, provider=provider)
    _report_alt(compiled)
    # Ponts (lot EA4) et tunnels (lot EA5) : portions lues avant tout le reste, le profil de la route y va en ligne
    # droite (fiche, segments et terrain le suivent) ; la même requête des voies sert ensuite à la surface.
    osm_client = None
    ways = None
    spans: list = []
    t_spans: list = []
    if "bridges" in args.layers or "tunnels" in args.layers:
        osm_client = make_osm_client(args.offline)
        frame0 = LocalFrame.from_manifest(build_manifest(name, compiled, args.gpx.name, ""))
        ways = fetch_ways(osm_client, compiled.route, frame0)
        if "bridges" in args.layers:
            spans = BR.route_bridge_spans(compiled.route, ways, frame0)
        if "tunnels" in args.layers:
            t_spans = TU.route_tunnel_spans(compiled.route, ways, frame0)
        changed = BR.apply_bridge_profile(compiled.route, TU.merge_spans(spans, t_spans))
        print(f"ponts : {len(spans)} portion(s), tunnels : {len(t_spans)} portion(s), {changed} point(s) du profil "
              "en ligne droite", file=sys.stderr)
    manifest = build_manifest(name, compiled, args.gpx.name, sha256_of(args.gpx))
    side = sidecar_path(args.gpx, stem[0] if stem else args.gpx.stem)
    if side.is_file():
        try:
            manifest["library"] = load_library(side)
        except LibraryError as exc:
            print(f"openride-compiler : fiche ignorée : {exc}", file=sys.stderr)
    segments = None
    if "segments" in args.layers:
        segments = _build_segments_layer(compiled.route, args.gpx, stem[0] if stem else args.gpx.stem)
        if segments is not None:
            manifest["layers"]["segments"] = SEG.segments_manifest(segments)
    frame = LocalFrame.from_manifest(manifest)
    tiles = None
    if "terrain" in args.layers:
        tiles = build_terrain(compiled.route, frame, provider, horizon=not getattr(args, "no_horizon", False),
                              spans=spans, tunnels=t_spans)
        manifest["layers"]["terrain"] = terrain_manifest(tiles, provider)

    forced = getattr(args, "biome", None)
    forced_variant = getattr(args, "variant", None)
    biome_layer = None
    if "biome" in args.layers or forced is not None or forced_variant is not None:
        keys = biome_tile_keys(compiled.route, tiles)
        biome_layer = _make_biome(compiled.route, frame, keys, forced, provider, args.offline, forced_variant)
        manifest["layers"]["biome"] = biome_manifest(biome_layer)

    osm_res = None
    houses_report = None
    coast_res = None
    bridge_chunks = None
    tunnel_chunks = None
    if any(la in args.layers for la in OSM_LAYERS):
        osm_client = osm_client or make_osm_client(args.offline)
        responses = osm_client.fetch_for_route(compiled.route, frame)
        near_tiles = tiles.get("near") if tiles is not None else None
        osm_res = build_osm_layers(compiled.route, frame, responses, near_tiles=near_tiles, provider=provider)
        if any(la in args.layers for la in COAST_LAYERS):
            coast_res = _coast(compiled.route, frame, osm_client, near_tiles, provider)
            add_sea_areas(osm_res, coast_res.sea_chunks)
            if "coast" in args.layers:
                manifest["layers"]["coast"] = coast_manifest(coast_res)
        if "buildings" in args.layers:
            houses_report = BS.simplify_for_compile(osm_res, compiled.route, frame, near_tiles, provider)
            print("\n".join(houses_report.lines()), file=sys.stderr)
            manifest["layers"]["buildings"] = buildings_manifest(osm_res)
        if "vegetation" in args.layers:
            manifest["layers"]["vegetation"] = vegetation_manifest(osm_res)
        if "poi" in args.layers:
            manifest["layers"]["poi"] = poi_manifest(osm_res)
        if "water" in args.layers:
            manifest["layers"]["water"] = water_manifest(osm_res)
            if tiles is not None:
                _sink_under_water(tiles, compiled.route, chunk_areas(osm_res.water_chunks), TU.merge_spans(spans, t_spans),
                                  frame, provider, t_spans)
        if "roads" in args.layers:
            manifest["layers"]["roads"] = roads_manifest(osm_res)
        if "bridges" in args.layers:
            bridge_chunks = _route_bridges(compiled.route, spans, frame, near_tiles, provider)
            manifest["layers"]["bridges"] = BR.bridges_manifest(bridge_chunks, spans, osm_res.osm_date)
        if "tunnels" in args.layers:
            tunnel_chunks = TU.route_tunnels(compiled.route, t_spans)
            print(TU.tunnels_summary(tunnel_chunks), file=sys.stderr)
            manifest["layers"]["tunnels"] = TU.tunnels_manifest(tunnel_chunks, t_spans, osm_res.osm_date)
        if not args.no_surface:   # surface de la route (lot U20), avec les couches OSM
            values = apply_surface(compiled.route, manifest, osm_client, frame, ways)
            print(surface_summary(values), file=sys.stderr)
            if values is not None:
                manifest["stats"] = compute_stats(compiled.route)

    def extra(folder: Path) -> None:
        if segments is not None:
            SEG.write_segments(folder, segments)
        if tiles is not None:
            write_terrain(folder / "terrain", tiles)
        if biome_layer is not None:
            write_biome(folder / "biome", biome_layer)
        if osm_res is not None:
            if "buildings" in args.layers:
                write_buildings_dir(folder / "buildings", osm_res.buildings_chunks)
                if houses_report is not None:
                    BS.write_report(folder / "buildings", houses_report)
            if "vegetation" in args.layers:
                write_vegetation_dir(folder / "vegetation", osm_res.vegetation_chunks)
            if "poi" in args.layers:
                write_poi_dir(folder / "poi", osm_res.poi_chunks)
            if "water" in args.layers:
                write_water_dir(folder / "water", osm_res.water_chunks)
            if "roads" in args.layers:
                write_roads_dir(folder / "roads", osm_res.roads_chunks)
        if bridge_chunks is not None:
            BR.write_bridges_dir(folder / "bridges", bridge_chunks)
        if tunnel_chunks is not None:
            TU.write_tunnels_dir(folder / "tunnels", tunnel_chunks)
        if coast_res is not None and coast_res.present and "coast" in args.layers:
            write_coast_dir(folder / "coast", coast_res.coast_chunks)

    world = write_world(args.out, name, manifest, compiled.route, force=args.force, extra=extra)
    r = compiled.route
    print(f"{world} : {r['length_m'] / 1000:.2f} km, {r['n']} points, type {r['type']}, "
          f"{compiled.grade_clamped_points} point(s) limité(s) à ± {C.GRADE_LIMIT_PCT:.0f} %, "
          f"couches {','.join(_layers_written(args.layers, biome_layer))} ({time.monotonic() - t0:.1f} s)")
    return EXIT_OK


def _coast(route: dict, frame: LocalFrame, osm_client: OverpassClient, near_tiles, provider):
    """Côte, mer et plages (lot U3) : requête de la côte sur l'étendue du terrain, puis `build_coast`."""
    responses = osm_client.fetch_coast(route, frame)

    def height_fn(xs, zs):
        return sample_terrain_y(xs, zs, frame, near_tiles, provider)
    res = build_coast(route, frame, responses, height_fn if (near_tiles or provider is not None) else None)
    if res.present:
        print(f"côte : {res.lines_count} ligne(s), {res.beaches_count} plage(s), {res.sea_count} aire(s) de mer"
              + (f", {res.ignored_count} morceau(x) ignoré(s)" if res.ignored_count else ""), file=sys.stderr)
    return res


def _route_bridges(route: dict, spans: list, frame: LocalFrame, near_tiles, provider):
    """Tablier et piles des ponts du parcours (lot EA4), pied des piles sur le terrain proche (ou le MNT)."""
    def ground(xs, zs):
        return sample_terrain_y(xs, zs, frame, near_tiles, provider)
    chunks = BR.route_bridges(route, spans, ground)
    print(BR.bridges_summary(chunks), file=sys.stderr)
    return chunks


def _sink_under_water(tiles, route: dict, areas, spans=None, frame: LocalFrame | None = None, provider=None,
                      tunnels=None) -> int:
    """Sol abaissé sous les lacs, étangs et réservoirs (lot EA1, `water_terrain.py`), hors ponts (EA4), et sous
    les grandes rivières, dont le niveau se lit dans le MNT brut (lot EA3, `river_surface.py`). `tunnels` : portions
    en tunnel, rendues à la règle sol / route pour garder la colline au-dessus du tube (K3-01, comme `build_terrain`)."""
    height = dem_height(frame, None, provider) if frame is not None and provider is not None else None
    n = sink_route_tiles(tiles, route, areas, spans, height)
    if n:
        print(f"terrain : {n} échantillon(s) abaissé(s) sous les plans d'eau", file=sys.stderr)
        if tiles.get("near"):   # la règle sol / route a le dernier mot, eau comprise (road_ground.py)
            fit_route_ground(tiles["near"], route, NEAR, spans, tunnels)
    return n


def _layers_written(layers: tuple[str, ...], biome_layer) -> list[str]:
    out = list(layers)
    if biome_layer is not None and "biome" not in out:
        out.insert(min(2, len(out)), "biome")
    return out


def _make_biome(route: dict, frame: LocalFrame, keys: dict, forced: str | None,
                provider: ElevationProvider | None, offline: bool, forced_variant: dict | None = None):
    """Couche biome d'un parcours et son rapport (parts des biomes et variantes régionales sur stderr)."""
    if forced is not None:
        layer = build_biome(route, frame, keys, forced=forced, forced_variant=forced_variant)
    else:
        layer = build_biome(route, frame, keys, provider=provider, landcover=make_landcover(offline),
                            osm_client=make_biome_osm_client(offline), offline=offline, log=stderr_log,
                            forced_variant=forced_variant)
    count = sum(len(t) for t in layer.tiles.values())
    origin = f"imposé : {forced}" if forced else f"sources : {', '.join(layer.sources)}"
    print(f"biomes ({origin}, {count} tuile(s)) : {shares_text(layer.shares)}", file=sys.stderr)
    v_origin = "imposées" if forced_variant is not None else "table régionale"
    print(f"variantes ({v_origin}, tuiles proches) : {REG.summary(layer.tiles.get(BIO.NEAR.name, {}))}",
          file=sys.stderr)
    return layer


def _build_segments_layer(route: dict, track: Path, stem: str) -> list[dict] | None:
    """Segments d'un parcours en cours de compilation ; None (avec avertissement) sans core."""
    core = SEG.core_segments()
    if core is None:
        print("openride-compiler : avertissement : core OpenRide non installé, couche segments omise "
              "(le parcours reste valide)", file=sys.stderr)
        return None
    side = SEG.manual_path(track, stem)
    manual = SEG.load_manual(side, route["length_m"]) if side.is_file() else None
    segments = SEG.build_segments(route, manual, core)
    print(f"segments : {SEG.summarize(segments)}"
          + (f", fichier {side.name} ({manual.mode})" if manual else ""), file=sys.stderr)
    return segments


def _default_manual(world: Path, manifest: dict) -> Path | None:
    """Fichier manuel de la trace source, à côté du .world puis dans le dossier des traces."""
    gpx = (manifest.get("source") or {}).get("gpx")
    if not gpx:
        return None
    stem = track_stem(gpx)
    name = f"{stem[0] if stem else Path(gpx).stem}{SEG.MANUAL_SUFFIX}"
    for folder in (world.parent, Path.home() / "OpenRide" / "GPX"):
        if (folder / name).is_file():
            return folder / name
    return None


def _add_segments_layer(world: Path, manifest: dict, route: dict, manual_file: Path | None,
                        t0: float) -> int:
    """`add-layer … segments` : depuis la couche route seule, sans réseau ni projection UTM."""
    if SEG.core_segments() is None:
        raise CompileError("couche segments : le core OpenRide (openride_core) n'est pas installé ; "
                           "installer le core dans le même environnement que le compilateur")
    if manual_file is not None and not Path(manual_file).is_file():
        raise CompileError(f"{manual_file} : fichier manuel introuvable")
    side = manual_file if manual_file is not None else _default_manual(world, manifest)
    manual = SEG.load_manual(side, route["length_m"]) if side is not None else None
    segments = SEG.build_segments(route, manual)
    SEG.replace_segments(world, segments)
    manifest.setdefault("layers", {})["segments"] = SEG.segments_manifest(segments)
    manifest["format_version"] = C.FORMAT_VERSION
    replace_manifest(world, manifest)
    print(f"{world} : couche segments régénérée, {SEG.summarize(segments)}"
          + (f", fichier {side.name}" if side is not None else "")
          + f" ({time.monotonic() - t0:.1f} s)")
    return EXIT_OK


def cmd_add_layer(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    world = Path(args.world)
    try:
        manifest = json.loads((world / "manifest.json").read_text(encoding="utf-8"))
        route_file = (manifest.get("route") or {}).get("file", "route.json")
        route = json.loads((world / route_file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, AttributeError) as exc:
        raise CompileError(f"{world} : parcours illisible ({exc})") from exc
    if args.layer == "segments":
        return _add_segments_layer(world, manifest, route, getattr(args, "manual", None), t0)
    if manifest.get("projection") != "utm":
        raise CompileError(f"{world} : projection {manifest.get('projection')!r} ; cette couche demande "
                           "un parcours compilé en UTM (les parcours synthétiques ne sont pas géoréférencés)")
    frame = LocalFrame.from_manifest(manifest)
    if args.layer == "biome":
        forced = getattr(args, "biome", None)
        terrain = (manifest.get("layers") or {}).get("terrain") or {}
        keys = biome_tile_keys(route, terrain.get("tiles") if terrain.get("present") else None)
        provider = None if forced else make_provider(args.offline)
        layer = _make_biome(route, frame, keys, forced, provider, args.offline, getattr(args, "variant", None))
        replace_biome_dir(world, layer)
        manifest.setdefault("layers", {})["biome"] = biome_manifest(layer)
        manifest["format_version"] = C.FORMAT_VERSION
        replace_manifest(world, manifest)
        count = sum(len(t) for t in layer.tiles.values())
        print(f"{world} : couche biome régénérée, {count} tuile(s) ({time.monotonic() - t0:.1f} s)")
        return EXIT_OK
    if args.layer == "terrain":
        provider = make_provider(args.offline)
        spans = BR.manifest_spans(manifest)
        t_spans = TU.manifest_spans(manifest)
        tiles = build_terrain(route, frame, provider, horizon=not getattr(args, "no_horizon", False), spans=spans,
                              tunnels=t_spans)
        _sink_under_water(tiles, route, read_world_areas(world), TU.merge_spans(spans, t_spans), frame, provider,
                          t_spans)
        replace_terrain_dir(world, tiles)
        manifest.setdefault("layers", {})["terrain"] = terrain_manifest(tiles, provider)
        manifest["format_version"] = C.FORMAT_VERSION
        replace_manifest(world, manifest)
        count = sum(len(g) for g in tiles.values())
        print(f"{world} : couche terrain régénérée, {count} tuile(s) ({time.monotonic() - t0:.1f} s)")
        return EXIT_OK

    osm_client = make_osm_client(args.offline)
    if args.layer in ("bridges", "tunnels"):
        return _add_structures_layer(world, manifest, route, route_file, frame, osm_client, args, t0)
    near_tiles = load_existing_near_tiles(world)
    needs_y = args.layer in ("buildings", "poi", "water", "roads")
    # La côte demande le MNT au-delà des tuiles proches (falaises jusqu'au bord de l'étendue) ; l'eau, le MNT
    # brut pour le niveau des lacs (lot EA1 : le relief proche est déjà abaissé sous l'eau).
    needs_dem = args.layer in COAST_LAYERS
    provider = make_provider(args.offline) if ((not near_tiles and needs_y) or needs_dem) else None
    # La couche côte ne lit que la requête de la côte ; les autres lisent les tronçons de la route.
    responses = [] if args.layer == "coast" else osm_client.fetch_for_route(route, frame)
    osm_res = build_osm_layers(route, frame, responses, near_tiles=near_tiles, provider=provider)
    if args.layer in COAST_LAYERS:
        coast_res = _coast(route, frame, osm_client, near_tiles, provider)
        add_sea_areas(osm_res, coast_res.sea_chunks)
    if args.layer == "buildings":
        houses_report = BS.simplify_for_compile(osm_res, route, frame, near_tiles, provider)
        print("\n".join(houses_report.lines()), file=sys.stderr)

        def write_with_report(folder: Path, chunks) -> None:
            write_buildings_dir(folder, chunks)
            BS.write_report(folder, houses_report)

        replace_layer_dir(world, "buildings", write_with_report, osm_res.buildings_chunks)
        manifest.setdefault("layers", {})["buildings"] = buildings_manifest(osm_res)
        count = osm_res.buildings_count
    elif args.layer == "vegetation":
        replace_layer_dir(world, "vegetation", write_vegetation_dir, osm_res.vegetation_chunks)
        manifest.setdefault("layers", {})["vegetation"] = vegetation_manifest(osm_res)
        count = osm_res.vegetation_count
    elif args.layer == "poi":
        replace_layer_dir(world, "poi", write_poi_dir, osm_res.poi_chunks)
        manifest.setdefault("layers", {})["poi"] = poi_manifest(osm_res)
        count = osm_res.poi_count
    elif args.layer == "roads":
        replace_layer_dir(world, "roads", write_roads_dir, osm_res.roads_chunks)
        manifest.setdefault("layers", {})["roads"] = roads_manifest(osm_res)
        count = osm_res.roads_count
    elif args.layer == "coast":
        if coast_res.present:
            replace_layer_dir(world, "coast", write_coast_dir, coast_res.coast_chunks)
        else:
            shutil.rmtree(world / "coast", ignore_errors=True)
        manifest.setdefault("layers", {})["coast"] = coast_manifest(coast_res)
        count = coast_res.lines_count + coast_res.beaches_count
    else:
        replace_layer_dir(world, "water", write_water_dir, osm_res.water_chunks)
        manifest.setdefault("layers", {})["water"] = water_manifest(osm_res)
        tiles = load_terrain_tiles(world)
        t_spans = TU.manifest_spans(manifest)
        if tiles and _sink_under_water(tiles, route, chunk_areas(osm_res.water_chunks),
                                       TU.merge_spans(BR.manifest_spans(manifest), t_spans), frame, provider, t_spans):
            replace_terrain_dir(world, tiles)
        count = osm_res.water_lines_count + osm_res.water_areas_count
    manifest["format_version"] = C.FORMAT_VERSION
    replace_manifest(world, manifest)
    print(f"{world} : couche {args.layer} régénérée, {count} objet(s) ({time.monotonic() - t0:.1f} s)")
    return EXIT_OK


def _add_structures_layer(world: Path, manifest: dict, route: dict, route_file: str, frame: LocalFrame,
                          osm_client, args: argparse.Namespace, t0: float) -> int:
    """`add-layer bridges` (lot EA4) ou `add-layer tunnels` (lot EA5) : même résultat que `build` avec la couche :
    portions de la couche relues sur OSM, celles de l'autre couche gardées du manifeste, profil de la route en ligne
    droite sur les deux (route.json et fiche réécrits), terrain refait s'il est là (pas de fondu sur un pont ni un
    tunnel, colline gardée sur un tunnel, sol sous l'eau abaissé), puis objets de la couche."""
    ways = fetch_ways(osm_client, route, frame)
    if args.layer == "bridges":
        spans, t_spans = BR.route_bridge_spans(route, ways, frame), TU.manifest_spans(manifest)
    else:
        spans, t_spans = BR.manifest_spans(manifest), TU.route_tunnel_spans(route, ways, frame)
    changed = BR.apply_bridge_profile(route, TU.merge_spans(spans, t_spans))
    provider = make_provider(args.offline)
    tiles = None
    if ((manifest.get("layers") or {}).get("terrain") or {}).get("present"):
        horizon = bool((((manifest.get("layers") or {}).get("terrain") or {}).get("tiles") or {}).get("horizon"))
        tiles = build_terrain(route, frame, provider, horizon=horizon, spans=spans, tunnels=t_spans)
        _sink_under_water(tiles, route, read_world_areas(world), TU.merge_spans(spans, t_spans), frame, provider,
                          t_spans)
    tmp = world / f".{Path(route_file).name}.tmp"
    tmp.write_text(json.dumps(route, separators=(",", ":")), encoding="utf-8")
    tmp.replace(world / route_file)
    if tiles is not None:
        replace_terrain_dir(world, tiles)
        manifest["layers"]["terrain"] = terrain_manifest(tiles, provider)
    if args.layer == "bridges":
        chunks = _route_bridges(route, spans, frame, tiles.get("near") if tiles else None, provider)
        replace_layer_dir(world, "bridges", BR.write_bridges_dir, chunks)
        manifest.setdefault("layers", {})["bridges"] = BR.bridges_manifest(chunks, spans)
        what = f"{len(spans)} pont(s)"
    else:
        chunks = TU.route_tunnels(route, t_spans)
        print(TU.tunnels_summary(chunks), file=sys.stderr)
        replace_layer_dir(world, "tunnels", TU.write_tunnels_dir, chunks)
        manifest.setdefault("layers", {})["tunnels"] = TU.tunnels_manifest(chunks, t_spans)
        what = f"{len(t_spans)} tunnel(s)"
    if "stats" in manifest:
        manifest["stats"] = compute_stats(route)
    manifest["format_version"] = C.FORMAT_VERSION
    replace_manifest(world, manifest)
    print(f"{world} : couche {args.layer} régénérée, {what}, {changed} point(s) du profil changé(s) "
          f"({time.monotonic() - t0:.1f} s)")
    return EXIT_OK


def cmd_verify(args: argparse.Namespace) -> int:
    problems = verify_world(args.world)
    if problems:
        print(f"{args.world} : {len(problems)} problème(s)")
        for p in problems:
            print(f"  - {p}")
        return EXIT_INPUT
    print(f"{args.world} : valide")
    return EXIT_OK


def cmd_info(args: argparse.Namespace) -> int:
    problems = verify_world(args.world)
    if problems:
        print(f"{args.world} : invalide ({len(problems)} problème(s)), lancer « verify » pour le détail",
              file=sys.stderr)
        return EXIT_INPUT
    info = world_info(args.world)
    print(f"Nom               : {info['name']}")
    print(f"Longueur          : {info['length_m'] / 1000:.3f} km")
    print(f"Type              : {info['type']}")
    print(f"Pente maximale    : {info['grade_max_pct']:.1f} %")
    print(f"Pente minimale    : {info['grade_min_pct']:.1f} %")
    print(f"Dénivelé positif  : {info['climb_m']:.0f} m")
    print(f"Points limités    : {info['grade_clamped_points']}")
    print(f"Altitude          : {info['alt_source']}")
    terrain = info["terrain"]
    if terrain.get("present"):
        tiles = terrain.get("tiles") or {}
        print(f"Terrain           : {len(tiles.get('near', []))} tuile(s) proche(s), "
              f"{len(tiles.get('far', []))} lointaine(s) ({', '.join(terrain.get('sources', []))})")
    else:
        print("Terrain           : absent")
    biome = info.get("biome") or {}
    if biome.get("present"):
        detail = f"imposé {biome['forced']}" if biome.get("forced") else shares_text(biome.get("shares") or {})
        print(f"Biomes            : {detail}")
    else:
        print("Biomes            : absents")
    segments = info.get("segments")
    print(f"Segments          : {SEG.summarize(segments) if segments is not None else 'absents'}")
    return EXIT_OK


def cmd_compare_garmin(args: argparse.Namespace) -> int:
    """Recette 1.0 ligne 22 : rien n'est écrit, les valeurs de Garmin sont saisies à la main."""
    problems = verify_world(args.world)
    if problems:
        print(f"{args.world} : invalide ({len(problems)} problème(s)), lancer « verify » pour le détail",
              file=sys.stderr)
        return EXIT_INPUT
    manifest = json.loads((Path(args.world) / "manifest.json").read_text(encoding="utf-8"))
    mroute = manifest.get("route") if isinstance(manifest.get("route"), dict) else {}
    route = json.loads((Path(args.world) / str(mroute.get("file", "route.json"))).read_text(encoding="utf-8"))
    rows = RS.compare_garmin(route, args.pente_max, args.dplus, args.longueur, args.fenetre)
    ok = all(r["ok"] for r in rows)
    if args.json:
        print(json.dumps({"parcours": Path(args.world).name, "ok": ok, "mesures": rows}, ensure_ascii=False, indent=2))
    else:
        print(f"{Path(args.world).name} face à Garmin Connect")
        for r in rows:
            print(f"  [{'OK' if r['ok'] else 'ÉCHEC'}] {r['mesure']} : parcours {r['parcours']}, Garmin {r['garmin']}, "
                  f"écart {r['ecart']:+} ({r['tolerance']})")
        print("Verdict : " + ("conforme" if ok else "écart hors tolérance"))
    return EXIT_OK if ok else EXIT_INPUT


def cmd_theme_list(args: argparse.Namespace) -> int:
    from .theme_packs import format_themes_text, list_themes
    themes = list_themes(themes_dir=args.themes_dir)
    if args.json:
        print(json.dumps(themes, indent=2, ensure_ascii=False))
    else:
        print(format_themes_text(themes))
    return EXIT_OK


def cmd_theme_install(args: argparse.Namespace) -> int:
    from .theme_packs import install_theme, is_url
    name, warnings = install_theme(
        source=args.source if is_url(args.source) else Path(args.source),
        name=args.name,
        force=args.force,
        themes_dir=args.themes_dir,
    )
    for w in warnings:
        print(f"avertissement : {w}")
    print(f"Thème « {name} » installé avec succès.")
    print("À ajouter dans config.toml :")
    print("[render]")
    print(f'theme = "{name}"')
    return EXIT_OK


def cmd_theme_check(args: argparse.Namespace) -> int:
    issues = check_theme(args.theme_dir)
    errors = [iss for iss in issues if iss.severity == "error"]
    warnings = [iss for iss in issues if iss.severity == "warning"]
    for w in warnings:
        print(f"avertissement : {w.message}")
    if errors:
        print(f"{args.theme_dir} : {len(errors)} erreur(s)")
        for e in errors:
            print(f"  - {e.message}")
        return EXIT_INPUT
    print(f"{args.theme_dir} : valide")
    return EXIT_OK


def cmd_theme_pack(args: argparse.Namespace) -> int:
    from .texture_levels import build_levels
    try:
        sizes = tuple(int(x) for x in args.levels.split(",") if x.strip())
    except ValueError:
        raise CompileError(f"--levels : côtés en pixels séparés par des virgules ({args.levels})") from None
    levels = build_levels(args.theme_dir, sizes, seams=args.fix_seams)
    print(f"{args.theme_dir} : {len(levels)} niveau(x) " + ", ".join(lv["name"] for lv in levels))
    return cmd_theme_check(argparse.Namespace(theme_dir=args.theme_dir))


DEFAULT_PACK_WORK_DIR = Path.home() / ".cache" / "openride" / "route_packs"


# Parcours de démonstration du core (`openride_core.demo_world`), repris ici pour que le repli
# fonctionne sans le core ; `test_catalog_parity.py` vérifie que les deux valeurs restent égales.
DEMO_NAME = "demo"
DEMO_LENGTH_M = 40000.0   # Col du lacet du jeu (lot DL1), copie de `openride_core.demo_world`


@dataclass(frozen=True)
class CatalogEntry:
    """Mêmes champs que `openride_core.catalog.RouteEntry`."""
    id: str
    name: str
    status: str                  # "ready", "to_compile", "outdated", "invalid"
    length_m: float | None
    route_type: str | None
    has_terrain: bool
    gpx_path: Path | None
    error: str | None = None
    stats: dict | None = None    # fiche calculée (lot O15)
    library: dict | None = None  # fiche saisie (lot O15)
    pin: dict | None = None      # épingle du globe (lot SP1) : calculée par le core seul, None ici


def _library_for(track: Path | None, manifest: dict | None) -> dict | None:
    """Fiche saisie : `<trace>.toml` à côté de la trace, sinon celle copiée dans le manifeste."""
    if track is not None:
        stem = track_stem(track.name)
        side = sidecar_path(track, stem[0] if stem else track.stem)
        if side.is_file():
            try:
                return load_library(side)
            except LibraryError as exc:
                print(f"openride-compiler : fiche ignorée : {exc}", file=sys.stderr)
                return None
    lib = (manifest or {}).get("library")
    return lib if isinstance(lib, dict) else None


def _catalog_entries(routes_dir: Path, gpx_dir: Path) -> list:
    """Utilise openride_core.catalog.list_routes si installé, sinon le repli équivalent ci-dessous."""
    try:
        from openride_core.catalog import list_routes
    except ImportError:
        return fallback_catalog(routes_dir, gpx_dir)
    return list_routes(routes_dir, gpx_dir)


def _manifest_source(manifest: object) -> tuple[str | None, str | None]:
    src = manifest.get("source") if isinstance(manifest, dict) else None
    if not isinstance(src, dict):
        return None, None
    name, sha = src.get("gpx"), src.get("gpx_sha256")
    return (name if isinstance(name, str) and name else None,
            sha if isinstance(sha, str) and sha else None)


def fallback_catalog(routes_dir: Path, gpx_dir: Path) -> list[CatalogEntry]:
    """Catalogue sans le core, même règles que `openride_core.catalog.list_routes` (lot J6).

    Seule différence assumée : un `.world` est jugé par `verify_world` du compilateur au lieu de
    `load_world` du core.
    """
    routes_dir, gpx_dir = Path(routes_dir), Path(gpx_dir)
    gpx_by_name: dict[str, tuple[Path, str, str]] = {}
    gpx_by_sha: dict[str, list[Path]] = {}
    gpx_by_norm: dict[str, Path] = {}
    if gpx_dir.is_dir():
        for gf in scan_tracks(gpx_dir)[0]:
            try:
                sha = sha256_of(gf)
            except OSError:
                continue
            norm = normalize_name(track_stem(gf.name)[0])
            gpx_by_name[gf.name] = (gf, sha, norm)
            gpx_by_sha.setdefault(sha, []).append(gf)
            gpx_by_norm.setdefault(norm, gf)

    matched: set[Path] = set()
    entries: list[CatalogEntry] = []
    demo: CatalogEntry | None = None
    if routes_dir.is_dir():
        for wdir in sorted(p for p in routes_dir.iterdir()
                           if p.is_dir() and p.name.endswith(".world") and not p.name.startswith(".")):
            rid = wdir.name[: -len(".world")]
            try:
                manifest = json.loads((wdir / "manifest.json").read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                manifest = None
            problems = verify_world(wdir)
            src_name, src_sha = _manifest_source(manifest)

            # GPX source : par nom, puis par SHA-256 (GPX renommé), puis par identifiant normalisé.
            gpath: Path | None = None
            gsha: str | None = None
            if src_name and src_name in gpx_by_name:
                gpath, gsha, _ = gpx_by_name[src_name]
            elif src_sha and src_sha in gpx_by_sha:
                gpath, gsha = gpx_by_sha[src_sha][0], src_sha
            elif rid in gpx_by_norm:
                gpath = gpx_by_norm[rid]
                gsha = gpx_by_name[gpath.name][1]
            if gpath is not None:
                matched.add(gpath)

            if problems:
                entry = CatalogEntry(rid, rid, "invalid", None, None, False, gpath, problems[0],
                                     library=_library_for(gpath, None))
            else:
                assert isinstance(manifest, dict)   # verify_world a lu le manifeste
                mroute = manifest.get("route") if isinstance(manifest.get("route"), dict) else {}
                route = json.loads((wdir / str(mroute.get("file", "route.json"))).read_text(encoding="utf-8"))
                status = "ready"
                if gpath is not None and src_sha is not None and gsha != src_sha:
                    status = "outdated"
                elif gpath is not None and src_sha is None and rid != DEMO_NAME:
                    status = "outdated"
                tlayer = (manifest.get("layers") or {}).get("terrain")
                stats = manifest.get("stats")
                entry = CatalogEntry(
                    rid, str(manifest.get("name") or rid), status,
                    float(route["length_m"]), str(route.get("type", "open")),
                    bool(isinstance(tlayer, dict) and tlayer.get("present")), gpath, None,
                    stats=stats if stats_usable(stats) else compute_stats(route),
                    library=_library_for(gpath, manifest))
            if rid == DEMO_NAME:
                demo = entry
            else:
                entries.append(entry)

    if demo is None:
        demo = CatalogEntry(DEMO_NAME, DEMO_NAME, "ready", DEMO_LENGTH_M, "open", False, None, None)
    for gpath, _sha, norm in gpx_by_name.values():
        if gpath not in matched:
            entries.append(CatalogEntry(norm, track_stem(gpath.name)[0], "to_compile", None, None, False, gpath,
                                        None, library=_library_for(gpath, None)))
    return [demo, *sorted((_named(e) for e in entries), key=lambda e: (e.id, e.name))]


def _named(entry: CatalogEntry) -> CatalogEntry:
    """Nom de la fiche saisie quand elle en porte un (comme `openride_core.catalog._named`)."""
    name = (entry.library or {}).get("name")
    return _dc_replace(entry, name=name) if isinstance(name, str) and name.strip() else entry


def _print_conflicts(gpx_dir: Path) -> None:
    for lost, kept in scan_tracks(gpx_dir)[1]:
        print(f"openride-compiler : conflit : {lost.name} ignoré, même parcours que {kept.name}",
              file=sys.stderr)


def _default_ftp() -> float:
    """FTP de config.toml si le core est installé et la configuration lisible, sinon 200 W."""
    try:
        from openride_core import config as core_config
        return float(core_config.load().rider.ftp_w)
    except Exception:   # core absent ou configuration invalide : la durée reste estimée à 200 W
        return 200.0


def _entry_json(e, gpx_dir: Path, power_w: float) -> dict:
    gpx = None
    if e.gpx_path is not None:
        try:
            gpx = e.gpx_path.relative_to(gpx_dir).as_posix()
        except ValueError:
            gpx = e.gpx_path.name
    return {"id": e.id, "name": e.name, "status": e.status, "length_m": e.length_m,
            "route_type": e.route_type, "has_terrain": e.has_terrain, "gpx": gpx, "error": e.error,
            "stats": e.stats, "library": e.library, "power_w": power_w,
            "duration_s": duration_at(e.stats, power_w)}


def _fmt_duration(seconds: int | None) -> str:
    return "-" if seconds is None else f"{seconds // 3600}h{seconds % 3600 // 60:02d}"


def cmd_list(args: argparse.Namespace) -> int:
    gpx_dir = Path(args.gpx_dir).expanduser()
    entries = _catalog_entries(Path(args.routes_dir).expanduser(), gpx_dir)
    _print_conflicts(gpx_dir)
    power = args.ftp if args.ftp else _default_ftp()
    filters = {"tag": args.tag, "region": args.region, "status": args.status, "min_km": args.min_km,
               "max_km": args.max_km, "max_difficulty": args.max_difficulty}
    entries = query(entries, sort=args.sort, filters=filters, reverse=args.reverse, power_w=power)
    if args.json:
        print(json.dumps([_entry_json(e, gpx_dir, power) for e in entries], indent=2, ensure_ascii=False,
                         sort_keys=True))
        return EXIT_OK
    print(f"{'ID':<22} {'Statut':<12} {'Longueur':>10} {'D+':>7} {'Pente':>6} {'Diff':>4} "
          f"{f'à {power:.0f} W':>8} {'Type':<13} {'Terrain':<8} Détail")
    print("-" * 110)
    for e in entries:
        st = e.stats or {}
        length_str = f"{e.length_m / 1000:.2f} km" if e.length_m is not None else "-"
        gain_str = f"{st['gain_m']:.0f} m" if "gain_m" in st else "-"
        grade_str = f"{st['max_grade_pct']:.0f} %" if "max_grade_pct" in st else "-"
        diff_str = str(st.get("difficulty", "-"))
        type_str = e.route_type or "-"
        terr_str = "oui" if e.has_terrain else "non"
        tags = ",".join((e.library or {}).get("tags", []))
        detail = e.error or (e.gpx_path.name if e.gpx_path else "")
        if tags:
            detail = f"{detail} [{tags}]".strip()
        print(f"{e.id:<22} {e.status:<12} {length_str:>10} {gain_str:>7} {grade_str:>6} {diff_str:>4} "
              f"{_fmt_duration(duration_at(e.stats, power)):>8} {type_str:<13} {terr_str:<8} {detail}")
    return EXIT_OK


def cmd_route_pack_install(args: argparse.Namespace) -> int:
    from .route_pack import install_pack
    name, count, target = install_pack(args.source, Path(args.gpx_dir).expanduser(), name=args.name,
                                       force=args.force)
    print(f"Pack « {name} » installé : {count} trace(s) dans {target}.")
    print("Compiler les parcours : openride-compiler build-all")
    return EXIT_OK


def cmd_route_pack_build(args: argparse.Namespace) -> int:
    from .route_recipe import build_pack, pack_dir
    source = pack_dir(args.pack)
    client = make_osm_client(args.offline)
    only = [o.strip() for o in args.only.split(",") if o.strip()] if args.only else None
    target, done, refused = build_pack(source, Path(args.out).expanduser(), client.fetch_query,
                                       make_provider(args.offline), only=only)
    print(f"Pack écrit dans {target} : {len(done)} col(s) construit(s), {len(refused)} refusé(s).")
    for msg in refused:
        print(f"openride-compiler : refusé : {msg}", file=sys.stderr)
    if args.install and done:
        from .route_pack import install_pack
        name, count, folder = install_pack(target, Path(args.gpx_dir).expanduser(), force=True)
        print(f"Pack « {name} » installé : {count} trace(s) dans {folder}. Compiler : openride-compiler build-all")
    return EXIT_INPUT if refused or not done else EXIT_OK


def _precheck_run(args: argparse.Namespace, offline: bool, after=None) -> tuple[list, int]:
    """Pré-contrôle des recettes avec reprises différées ; `after(res)` sur chaque route acceptée."""
    from . import osm as OSM
    from . import route_precheck as PC
    from .route_recipe import pack_dir
    source = pack_dir(args.pack)
    only = [o.strip() for o in args.only.split(",") if o.strip()] if args.only else None
    recipes = {r.id: r for r in PC.select_recipes(source, only)}
    delays = PC.parse_delays(args.reprises_differees)
    length_km = PC.parse_length_range(args.longueur_km)
    client = make_osm_client(offline)
    provider = make_provider(offline)
    zones = PC.private_zones()

    def work(rid: str, attempt: int):
        with OSM.record_used() as used:
            res = PC.precheck_safe(recipes[rid], client.fetch_query, provider, length_km=length_km, zones=zones)
            if after is not None and res.statut in (PC.STATUS_OK, PC.STATUS_ALERT):
                try:
                    after(res, source, used)
                except CompileError as exc:
                    if isinstance(exc, (PC.NetworkError, PC.CacheMissError)):
                        return PC.network_result(recipes[rid], exc)
                    res.add("prechargement", PC.REFUSE, f"construction d'essai refusée : {exc}")
                    res.settle()
                except Exception as exc:  # noqa: BLE001 - une route n'arrête jamais les autres
                    res.add("prechargement", PC.REFUSE, f"erreur interne de la construction d'essai : "
                                                        f"{type(exc).__name__}: {exc}")
                    res.settle()
        return res

    results = list(PC.run_queue(list(recipes), work, delays).values())
    for r in results:
        print(r.summary())
    statuses = {r.statut for r in results}
    code = (EXIT_INPUT if PC.STATUS_REFUSED in statuses else EXIT_NETWORK if PC.STATUS_NETWORK in statuses
            else EXIT_OK)
    return results, code


def cmd_route_precheck(args: argparse.Namespace) -> int:
    from . import route_precheck as PC
    results, code = _precheck_run(args, args.offline)
    if args.out:
        out = Path(args.out).expanduser()
        PC.write_reports(out, results, str(args.pack))
        print(f"Rapports écrits dans {out}")
    return code


def cmd_route_prefetch(args: argparse.Namespace) -> int:
    from . import route_precheck as PC
    archive = Path(args.archive).expanduser() if args.archive else None

    def compile_gpx(gpx: Path, routes_dir: Path) -> None:
        cmd_build(argparse.Namespace(gpx=gpx, name=None, out=routes_dir, out_and_back=False, force=True, layers=None,
                                     offline=False, no_surface=False, no_horizon=False, biome=None, variant=None))

    def after(res, source, used) -> None:
        PC.prefetch_route(res, source, compile_gpx, archive, used)
        print(f"{res.id} : cache rempli (construction possible en --offline)")

    _, code = _precheck_run(args, False, after=after)
    return code


def cmd_route_pack_list(args: argparse.Namespace) -> int:
    from .route_pack import list_packs
    packs = list_packs(Path(args.gpx_dir).expanduser())
    if args.json:
        print(json.dumps(packs, indent=2, ensure_ascii=False, sort_keys=True))
        return EXIT_OK
    if not packs:
        print("Aucun pack de parcours installé.")
    for p in packs:
        extra = f" — {p['description']}" if p.get("description") else ""
        print(f"{p['id']:<22} {p['tracks']:>3} trace(s)  {p.get('name', p['id'])}{extra}")
    return EXIT_OK


def cmd_build_all(args: argparse.Namespace) -> int:
    routes_dir = Path(args.routes_dir).expanduser()
    gpx_dir = Path(args.gpx_dir).expanduser()
    entries = _catalog_entries(routes_dir, gpx_dir)
    _print_conflicts(gpx_dir)

    compiled_count = 0
    skipped_count = 0
    error_count = 0

    for e in entries:
        # « invalid » avec une trace : parcours abîmé (coupure pendant l'écriture, K4-08), recompilé
        # depuis sa trace comme l'import du menu le fait.
        if e.status not in ("to_compile", "outdated", "invalid") or e.gpx_path is None:
            skipped_count += 1
            continue
        if args.dry_run:
            print(f"[dry-run] à compiler : {e.id} ({e.status}, {e.gpx_path.name})")
            compiled_count += 1
            continue
        try:
            sub_args = argparse.Namespace(
                gpx=e.gpx_path,
                name=e.id,
                out=routes_dir,
                out_and_back=False,
                force=True,
                layers=args.layers,
                offline=args.offline,
                no_surface=False,
                no_horizon=False,
                biome=getattr(args, "biome", None),
                variant=getattr(args, "variant", None),
            )
            cmd_build(sub_args)
            compiled_count += 1
        except CompileError as exc:
            error_count += 1
            print(f"openride-compiler : erreur ({e.gpx_path.name}) : {exc}", file=sys.stderr)

    if args.dry_run:
        print(f"Résumé (dry-run) : {compiled_count} à compiler, {skipped_count} ignoré(s)")
        return EXIT_OK

    print(f"Résumé : {compiled_count} compilé(s), {skipped_count} ignoré(s), {error_count} en erreur")
    return EXIT_INPUT if error_count > 0 else EXIT_OK


def cmd_world_measure(args: argparse.Namespace) -> int:
    return measure.run_from_args(args)


COMMANDS = {
    "build": cmd_build,
    "add-layer": cmd_add_layer,
    "verify": cmd_verify,
    "info": cmd_info,
    "compare-garmin": cmd_compare_garmin,
    "theme-check": cmd_theme_check,
    "theme-pack": cmd_theme_pack,
    "theme-list": cmd_theme_list,
    "theme-install": cmd_theme_install,
    "list": cmd_list,
    "build-all": cmd_build_all,
    "cache-info": store.cmd_cache_info,
    "cache-clean": store.cmd_cache_clean,
    "region-add": region.cmd_region_add,
    "region-update": region.cmd_region_update,
    "region-list": region.cmd_region_list,
    "world-measure": cmd_world_measure,
    "world-prefetch": vector_tiles.cmd_world_prefetch,
    "route-pack-install": cmd_route_pack_install,
    "route-pack-build": cmd_route_pack_build,
    "route-pack-list": cmd_route_pack_list,
    "route-precheck": cmd_route_precheck,
    "route-prefetch": cmd_route_prefetch,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except CompileError as exc:
        print(f"openride-compiler : erreur : {exc}", file=sys.stderr)
        return EXIT_INPUT
    except Exception as exc:  # noqa: BLE001 - toute autre erreur est interne
        print(f"openride-compiler : erreur interne : {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main())
