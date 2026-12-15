#!/usr/bin/env python3
"""Données OpenStreetMap locales pour « Mes routes » (lot MR18, 12/12).

overpass-api.de a banni nos requêtes le 12/12 (« permanently banned ») et ses deux miroirs étaient en panne : la
construction des routes ne dépend plus d'aucun serveur Overpass public. Processus, le même à chaque route :

1. `preparer ID` : rectangle de la recette (points de passage + `MARGE_KM`), régions Geofabrik les plus petites qui le
   couvrent (index officiel, une ou plusieurs voisines), extraits téléchargés et vérifiés (somme MD5 de Geofabrik), découpé par
   osmium (chemins et multipolygones complets) en deux couches : proche (`PROCHE_KM`, tags des requêtes du
   compilateur) et lointaine (`MARGE_KM`, côte seule), puis base Overpass (osm-3s officiel) de ce découpage.
   Les extraits de région sont gardés deux jours (routes suivantes de la même région), puis effacé : reste le
   découpage et sa base, quelques dizaines de Mo, dans ~/OpenRide/Cache/osm_local/zones/ID/ avec zone.json (région, date, MD5, rectangle).
2. `servir ID` : serveur Overpass local de cette base sur 127.0.0.1:8642 (conteneur Docker), adresse à donner au
   compilateur par OPENRIDE_OVERPASS_URLS ; `arreter` l'arrête.
   Le compilateur lui-même (lot MR20 : Contenus → Installer, fin de « Mettre à jour » et de « Réinstaller ») prend
   sa carte ici sans adresse donnée : zone « auto-… » préparée autour de la route, servie par un second conteneur
   (`openride-osm-auto`, port 8643) pour ne jamais gêner « Construire les routes » (openride_compiler.osm_local_auto).
3. `couvre ID MONDE` : le parcours construit (route.json) et sa bande restent dans le rectangle préparé, sinon le
   décor serait vide sans erreur (code 1).

Tout tourne dans l'image Docker `openride-osm-local` (Dockerfile à côté, sources officielles, version figée) :
rien à installer sur le PC. Mettre une carte à jour : `preparer ID --force` (nouvel extrait Geofabrik).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OSM3S_VERSION = "0.7.62.11"


# Empreinte SHA-256 de l'archive osm-3s (lot MR20, audit du 12/12), figée ici pour tous les PC (lot MR26) : celle
# notée sur le PC à la première construction du 13/12 (osm3s_v0.7.62.11-officielle.sha256), retrouvée à l'identique
# au téléchargement du 15/12. Vide, la première construction la noterait dans ~/OpenRide/Cache/osm_local/.
OSM3S_SHA256 = "ff9ab837034c25a1956ff638e9af66a7f36f6cbaffc97d71429d1aa8b0a929ba"
OSM3S_URL = f"https://dev.overpass-api.de/releases/osm-3s_v{OSM3S_VERSION}.tar.gz"
# Repli si dev.overpass-api.de refuse le téléchargement (même organisme qu'overpass-api.de, qui nous a bannis) :
# sources de l'étiquette sur GitHub, à préparer par autoreconf dans l'image (Dockerfile).
OSM3S_GITHUB_URL = f"https://codeload.github.com/drolbr/Overpass-API/tar.gz/refs/tags/v{OSM3S_VERSION}"


def _image_tag() -> str:
    """Étiquette de l'image : version d'osm-3s + empreinte du Dockerfile, de serveur.py et de l'empreinte figée de
    l'archive (lot MR20) : un changement de ces fichiers fait reconstruire l'image au lieu de garder l'ancienne."""
    h = hashlib.sha256()
    for name in ("Dockerfile", "serveur.py"):
        f = HERE / name
        h.update(f.read_bytes() if f.is_file() else b"")
    h.update(OSM3S_SHA256.encode())
    return f"openride-osm-local:{OSM3S_VERSION}-{h.hexdigest()[:10]}"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def osm3s_archive(dest: Path) -> Path:
    """Archive osm-3s téléchargée dans `dest` et vérifiée : empreinte figée (`OSM3S_SHA256`, archive officielle),
    sinon celle notée au premier téléchargement sur ce PC (une par source). SystemExit si elle diffère. Repli sur
    les sources GitHub si dev.overpass-api.de refuse (lot MR20)."""
    import urllib.error
    tgz = dest / "osm3s.tgz"
    try:
        _download(OSM3S_URL, tgz)
        source, pinned = "officielle", OSM3S_SHA256
    except (urllib.error.URLError, OSError) as exc:
        print(f"archive osm-3s : dev.overpass-api.de refuse ({exc}) ; sources GitHub de l'étiquette v{OSM3S_VERSION}")
        _download(OSM3S_GITHUB_URL, tgz)
        source, pinned = "github", ""
    got = _sha256(tgz)
    noted = cache_root() / f"osm3s_v{OSM3S_VERSION}-{source}.sha256"
    want = pinned or (noted.read_text(encoding="utf-8").split()[0] if noted.is_file() else "")
    if want and got != want:
        raise SystemExit(f"archive osm-3s {OSM3S_VERSION} ({source}) différente de celle attendue (SHA-256 {got} au "
                         f"lieu de {want}) : image non construite")
    if not want:
        noted.parent.mkdir(parents=True, exist_ok=True)
        noted.write_text(got + "\n", encoding="utf-8")
        print(f"archive osm-3s {OSM3S_VERSION} ({source}) : SHA-256 {got} notée dans {noted}"
              + (" (à recopier dans OSM3S_SHA256)" if source == "officielle" else ""))
    return tgz


IMAGE = _image_tag()
PORT = 8642
URL = f"http://127.0.0.1:{PORT}/api/interpreter"
CONTAINER = "openride-osm-local"
PROCHE_KM = 5.0                 # couche complète : routes du pré-contrôle (1,5 km), décor (400 m), biome (1 km), écarts
# Clés de tags que le compilateur interroge (test_osm_local vérifie qu'elles couvrent ses requêtes) ; la couche
# lointaine ne garde que la côte (requête de la côte sur l'étendue des tuiles lointaines).
CLES = ("amenity", "building", "highway", "landuse", "man_made", "natural", "place", "power", "tourism", "waterway")
COTE = "natural=coastline,beach,sand,cliff"
MARGE_KM = 15.0                 # autour des points : tuiles lointaines du terrain et côte (bande 5 km sur une grille de 5 km)
INDEX_URL = "https://download.geofabrik.de/index-v1.json"
USER_AGENT = "OpenRide-MesRoutes/1.0 (outil local)"
INDEX_MAX_AGE_S = 7 * 86400
REGION_MAX_AGE_S = 2 * 86400      # extrait de région gardé deux jours (lot de routes d'une même région), puis effacé


def cache_root() -> Path:
    return Path(os.environ.get("OPENRIDE_OSM_LOCAL_DIR", Path.home() / "OpenRide" / "Cache" / "osm_local"))


def mes_routes_root() -> Path:
    return Path(os.environ.get("OPENRIDE_MES_ROUTES", Path.home() / "OpenRide" / "MesRoutes"))


# --- rectangle et région ---------------------------------------------------------------------------------------

def bbox_of(points: list[tuple[float, float]], marge_km: float = MARGE_KM) -> tuple[float, float, float, float]:
    """(sud, ouest, nord, est) des points (lat, lon), élargi de `marge_km`."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    dlat = marge_km / 111.0
    dlon = marge_km / (111.0 * max(0.2, math.cos(math.radians(sum(lats) / len(lats)))))
    return (round(min(lats) - dlat, 4), round(min(lons) - dlon, 4), round(max(lats) + dlat, 4),
            round(max(lons) + dlon, 4))


def recipe_bbox(rid: str, marge_km: float = MARGE_KM, recipe: Path | None = None) -> tuple[float, float, float, float]:
    path = recipe or mes_routes_root() / "recettes" / f"{rid}.toml"
    rec = tomllib.loads(path.read_text(encoding="utf-8"))
    return bbox_of([(float(a), float(b)) for a, b in rec["waypoints"]], marge_km)


def _in_ring(lon: float, lat: float, ring: list) -> bool:
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _in_geometry(lon: float, lat: float, geom: dict) -> bool:
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return any(_in_ring(lon, lat, poly[0]) and not any(_in_ring(lon, lat, h) for h in poly[1:]) for poly in polys)


def _area(geom: dict) -> float:
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    total = 0.0
    for poly in polys:
        ring = poly[0]
        total += abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))) / 2
    return total


def _bounds(geom: dict) -> tuple[float, float, float, float]:
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    xs = [x for poly in polys for x, _ in poly[0]]
    ys = [y for poly in polys for _, y in poly[0]]
    return min(xs), min(ys), max(xs), max(ys)


def pick_regions(index: dict, bbox: tuple[float, float, float, float], grid: int = 15) -> list[dict]:
    """Régions Geofabrik qui couvrent le rectangle : pour chaque point d'une grille `grid` x `grid` (pas de 3 à 4 km),
    la plus petite région qui le contient ; une région dont la région mère est aussi prise est retirée. Marais
    poitevin (12/12) : deux régions voisines (0,2 et 0,3 Go) au lieu de la France entière (4,9 Go)."""
    s, w, n, e = bbox
    feats = []
    for f in index["features"]:
        geom, props = f.get("geometry"), f["properties"]
        if geom and "pbf" in props.get("urls", {}):
            bx0, by0, bx1, by1 = _bounds(geom)
            if bx0 <= e and bx1 >= w and by0 <= n and by1 >= s:
                feats.append((_area(geom), (bx0, by0, bx1, by1), geom, props))
    feats.sort(key=lambda f: f[0])
    chosen: dict[str, dict] = {}
    for i in range(grid):
        for j in range(grid):
            x, y = w + (e - w) * i / (grid - 1), s + (n - s) * j / (grid - 1)
            hit = next((p for _, (bx0, by0, bx1, by1), g, p in feats
                        if bx0 <= x <= bx1 and by0 <= y <= by1 and _in_geometry(x, y, g)), None)
            if hit is None:
                raise SystemExit(f"aucune région Geofabrik ne contient le point {y:.3f}, {x:.3f} du rectangle")
            chosen.setdefault(hit["id"], hit)
    return [p for p in chosen.values() if p.get("parent") not in chosen]


def _download(url: str, dest: Path) -> str:
    """Télécharge `url` dans `dest` ; renvoie la date de publication du fichier (AAAA-MM-JJ, en-tête Last-Modified),
    sinon celle du jour."""
    import email.utils
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
        modified = r.headers.get("Last-Modified") if r.headers else None
    tmp.replace(dest)
    try:
        return email.utils.parsedate_to_datetime(modified).date().isoformat()
    except (TypeError, ValueError):
        return dt.date.today().isoformat()


def load_index() -> dict:
    path = cache_root() / "geofabrik-index-v1.json"
    if not path.is_file() or time.time() - path.stat().st_mtime > INDEX_MAX_AGE_S:
        _download(INDEX_URL, path)
    return json.loads(path.read_text(encoding="utf-8"))


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --- Docker ----------------------------------------------------------------------------------------------------

DOCKER_AIDE = ("installer Docker (sudo apt install docker.io) puis l'utiliser sans sudo "
               "(sudo usermod -aG docker $USER, puis redémarrer la session) ; docs/INSTALLATION.md §7")


def docker_reason() -> str | None:
    """Raison écrite pour laquelle Docker n'est pas utilisable (absent, service arrêté, droits), ou None (lot MR20)."""
    if shutil.which("docker") is None:
        return f"Docker absent : {DOCKER_AIDE}"
    try:
        r = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True,
                           timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Docker ne répond pas ({exc}) : {DOCKER_AIDE}"
    if r.returncode != 0:
        last = ((r.stderr or "") + (r.stdout or "")).strip().splitlines()
        why = last[-1][:160] if last else f"code {r.returncode}"
        return f"Docker inutilisable ({why}) : {DOCKER_AIDE}"
    return None


def require_docker() -> None:
    why = docker_reason()
    if why:
        raise SystemExit(why)

def _docker(*args: str, check: bool = True, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], check=check, **kw)


def ensure_image() -> None:
    """Image de la carte locale, construite si son étiquette manque (fichiers changés : nouvelle étiquette)."""
    if _docker("image", "inspect", IMAGE, check=False, capture_output=True).returncode != 0:
        import tempfile
        with tempfile.TemporaryDirectory(prefix="openride-osm-image-") as tmp:
            ctx = Path(tmp)
            for name in ("Dockerfile", "serveur.py"):
                shutil.copy2(HERE / name, ctx / name)
            osm3s_archive(ctx)
            _docker("build", "-t", IMAGE, "--build-arg", f"OSM3S_VERSION={OSM3S_VERSION}", str(ctx))


def _run_in_image(mounts: dict[Path, str], script: str) -> None:
    vols = [a for host, inner in mounts.items() for a in ("-v", f"{host}:{inner}")]
    _docker("run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", *vols, IMAGE, "bash", "-euo", "pipefail",
            "-c", script)


# --- commandes -------------------------------------------------------------------------------------------------

def contains(outer, inner) -> bool:
    return outer[0] <= inner[0] and outer[1] <= inner[1] and outer[2] >= inner[2] and outer[3] >= inner[3]


def purge_regions(max_age_s: float = None) -> None:
    """Efface les extraits de région plus vieux que `REGION_MAX_AGE_S` (place disque, demande du 12/12)."""
    max_age_s = REGION_MAX_AGE_S if max_age_s is None else max_age_s
    for f in (cache_root() / "regions").glob("*.osm.pbf*"):
        if time.time() - f.stat().st_mtime > max_age_s:
            f.unlink(missing_ok=True)


def zone_dir(rid: str) -> Path:
    return cache_root() / "zones" / rid


def zone_lock(rid: str, shared: bool = False):
    """Verrou de la zone `rid` (fichier ouvert, rendu à sa fermeture) : exclusif pour la refaire (`preparer`),
    partagé pour la servir (carte du compilateur) : une zone n'est jamais refaite pendant qu'elle est servie."""
    import fcntl
    root = cache_root() / "zones"
    root.mkdir(parents=True, exist_ok=True)
    f = open(root / f".{rid}.lock", "a+")   # noqa: SIM115 - rendu par l'appelant
    fcntl.flock(f, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
    return f


def preparer(rid: str, force: bool = False, garder_region: bool = False,
             bbox: tuple[float, float, float, float] | None = None, recipe: Path | None = None,
             proche: tuple[float, float, float, float] | None = None) -> Path:
    """Zone `rid` : rectangle `bbox` (sinon celui de la recette, `MARGE_KM`) ; couche complète sur `proche` (sinon
    la recette à `PROCHE_KM`, ou tout le rectangle quand `bbox` est donné seul)."""
    z = zone_dir(rid)
    if proche is None and not bbox:
        proche = recipe_bbox(rid, PROCHE_KM, recipe=recipe)
    bbox = bbox or recipe_bbox(rid, recipe=recipe)
    info_path = z / "zone.json"
    if info_path.is_file() and not force:
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if (contains(info["rectangle"], bbox) and contains(info.get("proche", info["rectangle"]), proche or bbox)
                and (z / "db" / "nodes.map").exists()):
            print(f"{rid} : zone déjà prête ({info['region']}, extrait du {info['extrait_du']})")
            return z
    require_docker()
    ensure_image()
    purge_regions()
    purge_zones(keep=rid)
    lock = zone_lock(rid)
    try:
        return _prepare_zone(rid, z, bbox, proche, force, garder_region, info_path)
    finally:
        lock.close()


def _prepare_zone(rid: str, z: Path, bbox, proche, force: bool, garder_region: bool, info_path: Path) -> Path:
    regions = pick_regions(load_index(), bbox)
    t0 = time.monotonic()
    pbfs, sums, days = [], [], []
    for region in regions:
        url = region["urls"]["pbf"]
        pbf = cache_root() / "regions" / Path(url).name
        print(f"{rid} : région {region['id']} ({url})")
        # Somme MD5 et date de l'extrait lues au téléchargement et gardées à côté (lot MR20) : Geofabrik republie
        # chaque jour, un extrait gardé (REGION_MAX_AGE_S) se vérifie contre la somme de son jour.
        side = pbf.with_name(pbf.name + ".json")
        if not pbf.is_file() or not side.is_file() or force:
            md5_req = urllib.request.Request(url + ".md5", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(md5_req, timeout=60) as r:
                want = r.read().decode().split()[0]
            day = _download(url, pbf)
            side.write_text(json.dumps({"md5": want, "extrait_du": day}) + "\n", encoding="utf-8")
        meta = json.loads(side.read_text(encoding="utf-8"))
        want = meta["md5"]
        got = _md5(pbf)
        if got != want:
            pbf.unlink(missing_ok=True)
            side.unlink(missing_ok=True)
            raise SystemExit(f"extrait {pbf.name} abîmé (MD5 {got} au lieu de {want}) : relancer")
        days.append(meta.get("extrait_du") or dt.date.today().isoformat())
        pbfs.append(pbf)
        sums.append(want)
    if z.exists():
        shutil.rmtree(z)
    (z / "db").mkdir(parents=True)
    s, w, n, e = bbox
    ps, pw, pn, pe = proche or bbox
    tags = " ".join(f"nwr/{k}" for k in CLES)
    # Deux couches (base de 3,5 Go pour Waterland sans elles, 91 Mo avec) : proche complète, lointaine côte seule,
    # puis identifiants renumérotés (les index d'Overpass sont dimensionnés sur le plus grand identifiant OSM).
    _run_in_image({cache_root() / "regions": "/regions", z: "/zone"}, (
        "cd /zone && " + " && ".join(f"osmium extract -s smart -b {w},{s},{e},{n} /regions/{p.name} -o r{i}.osm.pbf"
                                     for i, p in enumerate(pbfs))
        + f" && osmium merge r*.osm.pbf -o loin0.osm.pbf && rm r*.osm.pbf && "
        f"osmium extract -s smart -b {pw},{ps},{pe},{pn} loin0.osm.pbf -o proche0.osm.pbf && "
        f"osmium tags-filter proche0.osm.pbf {tags} -o proche.osm.pbf && "
        f"osmium tags-filter loin0.osm.pbf nwr/{COTE} -o loin.osm.pbf && "
        "osmium merge proche.osm.pbf loin.osm.pbf -o fusion.osm.pbf && "
        "osmium renumber fusion.osm.pbf -o zone.osm.pbf && rm loin0.osm.pbf proche0.osm.pbf proche.osm.pbf "
        "loin.osm.pbf fusion.osm.pbf && osmium cat zone.osm.pbf -f osm -o - | update_database --db-dir=/zone/db/ "
        "--compression-method=lz4 --map-compression-method=lz4 > /dev/null && rm zone.osm.pbf"))
    when = min(days)   # date de publication de l'extrait le plus ancien (en-tête Last-Modified de Geofabrik)
    info = {"route": rid, "region": " + ".join(r["id"] for r in regions), "urls": [r["urls"]["pbf"] for r in regions],
            "md5": sums, "extrait_du": when,
            "rectangle": list(bbox), "proche": list(proche or bbox), "osm3s": OSM3S_VERSION, "prepare_le": dt.date.today().isoformat(),
            "duree_s": round(time.monotonic() - t0)}
    info_path.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not garder_region:
        purge_regions()
    size = sum(p.stat().st_size for p in z.rglob("*") if p.is_file())
    print(f"{rid} : zone prête en {info['duree_s']} s, {size / 1e6:.0f} Mo ({z})")
    return z


def find_zone(bbox: tuple[float, float, float, float], coast: bool = False) -> Path | None:
    """Zone prête qui couvre `bbox` (lot MR20) : sa couche proche pour une requête du décor ou des routes, son
    rectangle pour une requête de la côte. La plus petite si plusieurs ; None sinon. Les zones de « Mes routes »
    servent aussi."""
    best: tuple[float, Path] | None = None
    for info_path in sorted((cache_root() / "zones").glob("*/zone.json")):
        z = info_path.parent
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
            area = info["rectangle"] if coast else info.get("proche", info["rectangle"])
        except (OSError, ValueError, KeyError):
            continue
        if contains(area, bbox) and (z / "db" / "nodes.map").exists():
            size = (area[2] - area[0]) * (area[3] - area[1])
            if best is None or size < best[0]:
                best = (size, z)
    return best[1] if best else None


AUTO_PREFIX = "auto-"
ZONE_MAX_AGE_S = 60 * 86400     # zone pas servie depuis deux mois : effacée (place disque, audit du 12/12)


def purge_zones(max_age_s: float = ZONE_MAX_AGE_S, keep: str = "") -> None:
    """Efface les zones (de « Mes routes » et du compilateur) pas servies depuis `max_age_s` ; jamais `keep`."""
    for info_path in (cache_root() / "zones").glob("*/zone.json"):
        if info_path.parent.name != keep and time.time() - info_path.stat().st_mtime > max_age_s:
            shutil.rmtree(info_path.parent, ignore_errors=True)


purge_auto_zones = purge_zones   # nom du compilateur (osm_local_auto)


def arreter(name: str = CONTAINER) -> None:
    _docker("rm", "-f", name, check=False, capture_output=True)


def servir(rid: str, wait_s: float = 30.0, port: int = PORT, name: str = CONTAINER) -> str:
    """Sert la zone `rid` sur 127.0.0.1:`port` dans le conteneur `name` (celui de « Mes routes » par défaut)."""
    z = zone_dir(rid)
    if not (z / "zone.json").is_file():
        raise SystemExit(f"{rid} : zone pas préparée (osm_local.py preparer {rid})")
    require_docker()
    # MR22 (13/12) : l'étiquette de l'image suit son contenu (MR20) ; une zone déjà prête sautait `ensure_image` de
    # `preparer`, et « docker run » échouait (code 125) sur les 6 routes reconstruites après la mise à jour.
    ensure_image()
    arreter(name)
    _docker("run", "-d", "--rm", "--name", name, "--user", f"{os.getuid()}:{os.getgid()}",
            "-p", f"127.0.0.1:{port}:{PORT}", "-v", f"{z / 'db'}:/db", IMAGE, capture_output=True)
    os.utime(z / "zone.json")     # date du dernier service (purge_auto_zones)
    url = f"http://127.0.0.1:{port}/api/interpreter"
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2) as r:
                if r.status == 200:
                    print(url)
                    return url
        except OSError:
            time.sleep(0.5)
    raise SystemExit("serveur Overpass local muet")


def world_boxes(rid: str, world: Path, recipe: Path | None = None
                ) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    """(rectangle, couche proche) d'une zone qui couvre le parcours construit `world` (route.json) et les points
    de la recette (lot MR20 : route sortie de la zone, zone élargie puis route reconstruite une fois)."""
    route = json.loads((world / "route.json").read_text(encoding="utf-8"))
    pts = list(zip(route["lat"], route["lon"]))
    try:
        rec = tomllib.loads((recipe or mes_routes_root() / "recettes" / f"{rid}.toml").read_text(encoding="utf-8"))
        pts += [(float(a), float(b)) for a, b in rec["waypoints"]]
    except (OSError, KeyError, ValueError):
        pass
    return bbox_of(pts, MARGE_KM), bbox_of(pts, PROCHE_KM)


def couvre(rid: str, world: Path, band_km: float = 10.0) -> bool:
    """Le parcours construit et sa bande (`band_km`) tiennent dans le rectangle préparé."""
    info = json.loads((zone_dir(rid) / "zone.json").read_text(encoding="utf-8"))
    route = json.loads((world / "route.json").read_text(encoding="utf-8"))
    pts = list(zip(route["lat"], route["lon"]))
    ok = (contains(info.get("proche", info["rectangle"]), bbox_of(pts, 1.5))
          and contains(info["rectangle"], bbox_of(pts, band_km)))
    print(f"{rid} : parcours {'dans' if ok else 'HORS de'} la zone préparée")
    return ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preparer")
    p.add_argument("route")
    p.add_argument("--force", action="store_true", help="nouvel extrait Geofabrik même si la zone est prête")
    p.add_argument("--garder-region", action="store_true", help="ne pas effacer les extraits de plus de deux jours")
    p.add_argument("--recette", type=Path, help="recette hors du pack (commande creer)")
    p.add_argument("--monde", type=Path, help="zone qui couvre aussi ce parcours construit (route sortie de la zone)")
    s = sub.add_parser("servir")
    s.add_argument("route")
    sub.add_parser("arreter")
    sub.add_parser("image")
    sub.add_parser("docker", help="dit si Docker est utilisable (code 1 sinon)")
    c = sub.add_parser("couvre")
    c.add_argument("route")
    c.add_argument("monde", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "preparer":
        if a.monde:
            rect, near = world_boxes(a.route, a.monde, a.recette)
            preparer(a.route, a.force, a.garder_region, bbox=rect, proche=near, recipe=a.recette)
        else:
            preparer(a.route, a.force, a.garder_region, recipe=a.recette)
    elif a.cmd == "servir":
        servir(a.route)
    elif a.cmd == "arreter":
        arreter()
    elif a.cmd == "image":
        require_docker()
        ensure_image()
    elif a.cmd == "docker":
        why = docker_reason()
        print(why or "Docker utilisable")
        return 1 if why else 0
    elif a.cmd == "couvre":
        return 0 if couvre(a.route, a.monde) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
