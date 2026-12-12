"""Client Overpass et cache brut OpenStreetMap (Lot I3, SRS §7 et §10, Format .world v1 §6 et §7).

- Découpe la route en boîtes englobantes par tronçon de 1 km élargies de 400 m,
  regroupées par paquets pour limiter le nombre d'appels HTTP.
- Cache brut : ``~/OpenRide/Cache/compilateur/osm/<sha256_de_la_requete>.json`` (ou ``OPENRIDE_OSM_CACHE``).
- Une requête présente en cache n'appelle jamais le réseau ; ``--offline`` interdit tout appel.
- Revue de code K1-03 et K4-04 (24 novembre) : une réponse servie en 200 mais incomplète côté serveur
  (« runtime error » ou « timed out » dans ``remark``) n'entre pas dans le cache et est redemandée ; une
  copie de ce genre déjà en cache est redemandée hors ``--offline`` ; une réponse coupée en cours de
  lecture est redemandée au lieu d'arrêter la compilation.
- Miroirs (lot NR2, 3 décembre) : la même requête part vers plusieurs serveurs Overpass dans l'ordre
  (``DEFAULT_OVERPASS_URLS``, ou la variable ``OPENRIDE_OVERPASS_URLS``, adresses séparées par des virgules) ;
  un refus (429, 502, 503, 504), un délai ou une réponse coupée fait passer tout de suite au serveur suivant,
  et le délai croissant (2, 4, 8 s) ne vient qu'après un tour de tous les serveurs. Le serveur qui a répondu
  est essayé en premier ensuite. La clé du cache reste l'empreinte de la requête : une réponse d'un miroir
  sert aussi pour les autres. Après le dernier tour, ``NetworkError`` (état RÉSEAU, pas une faute de route).
- Carte locale par défaut (lot MR20, 12/12 : overpass-api.de a banni nos requêtes) : sans serveur nommé
  (``OPENRIDE_OVERPASS_URLS``) ni ``OPENRIDE_OSM_LOCAL=0``, une requête absente du cache part vers une zone de carte
  locale servie sur 127.0.0.1 (``osm_local_auto``), jamais vers un serveur public ; sans Docker, ``NetworkError``.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

import numpy as np

from . import install_paths
from . import osm_local_auto
from . import constants as C
from .cache import RETRIES, RETRY_DELAYS_S, TIMEOUT_S, Log, stderr_log
from .errors import CacheMissError, CompileError, NetworkError
from .frame import LocalFrame

OSM_CACHE_ENV = "OPENRIDE_OSM_CACHE"
# Miroirs publics essayés dans l'ordre (lot NR2), seulement avec OPENRIDE_OSM_LOCAL=0 (choix exprès) : par défaut
# le compilateur ne parle qu'à la carte locale (lot MR20). overpass-api.de est retiré : il a banni nos requêtes le
# 12/12 (environ 1 100 requêtes en trois jours).
DEFAULT_OVERPASS_URL = "https://overpass.kumi.systems/api/interpreter"
DEFAULT_OVERPASS_URLS = (
    DEFAULT_OVERPASS_URL,
    "https://overpass.private.coffee/api/interpreter",
)
OVERPASS_URLS_ENV = "OPENRIDE_OVERPASS_URLS"
# Nom de client générique, sans lien vers le dépôt ni le compte (audit du 22/11, V4).
USER_AGENT = "OpenRideCompiler/0.1"
CHUNKS_PER_PACKET = 10


def overpass_urls() -> tuple[str, ...]:
    """Serveurs Overpass dans l'ordre : `OPENRIDE_OVERPASS_URLS` (virgules) s'il est donné, sinon les miroirs."""
    env = [u.strip() for u in os.environ.get(OVERPASS_URLS_ENV, "").split(",") if u.strip()]
    return tuple(env) or DEFAULT_OVERPASS_URLS


def _host(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc or url


# Fichiers du cache lus ou écrits, notés pour l'archive d'une route (`route-prefetch --archive`, lot NR2).
_USED_RECORDERS: list[list[Path]] = []


class record_used:
    """Contexte qui note chaque fichier du cache Overpass servi ou écrit pendant son bloc."""

    def __init__(self) -> None:
        self.paths: list[Path] = []

    def __enter__(self) -> list[Path]:
        _USED_RECORDERS.append(self.paths)
        return self.paths

    def __exit__(self, *exc: object) -> None:
        _USED_RECORDERS.remove(self.paths)


def _note_used(path: Path) -> None:
    for rec in _USED_RECORDERS:
        if path not in rec:
            rec.append(path)


def osm_cache_dir() -> Path:
    env = os.environ.get(OSM_CACHE_ENV)
    return Path(env) if env else install_paths.cache_dir() / "osm"


def chunk_bboxes(
    route: dict[str, Any],
    frame: LocalFrame,
    band_m: float = C.OSM_BAND_M,
) -> list[tuple[float, float, float, float]]:
    """Renvoie une boîte (south, west, north, east) en degrés par tronçon de 1 km."""
    xs = np.asarray(route["x"], dtype=float)
    zs = np.asarray(route["z"], dtype=float)
    n = int(route["n"])
    ds_m = float(route["ds_m"])
    length_m = float(route["length_m"])
    s_arr = np.array([i * ds_m for i in range(n - 1)] + [length_m], dtype=float)
    chunk_ids = (s_arr // C.CHUNK_LENGTH_M).astype(int)

    bboxes: list[tuple[float, float, float, float]] = []
    for k in range(int(chunk_ids.max()) + 1):
        mask = chunk_ids == k
        if not mask.any():
            continue
        x_min, x_max = float(xs[mask].min() - band_m), float(xs[mask].max() + band_m)
        z_min, z_max = float(zs[mask].min() - band_m), float(zs[mask].max() + band_m)
        corners_x = np.array([x_min, x_max, x_min, x_max], dtype=float)
        corners_z = np.array([z_min, z_min, z_max, z_max], dtype=float)
        lats, lons = frame.to_latlon(corners_x, corners_z)
        south = round(float(np.min(lats)), 5)
        north = round(float(np.max(lats)), 5)
        west = round(float(np.min(lons)), 5)
        east = round(float(np.max(lons)), 5)
        bboxes.append((south, west, north, east))
    return bboxes


def build_overpass_query(bboxes: list[tuple[float, float, float, float]]) -> str:
    """Construit la requête Overpass QL pour un paquet de boîtes englobantes (Lots I3, I4 et P22)."""
    parts: list[str] = []
    for south, west, north, east in bboxes:
        b = f"({south:.5f},{west:.5f},{north:.5f},{east:.5f})"
        parts.extend([
            f'  way["building"]{b};',
            f'  relation["building"]{b};',
            f'  way["landuse"="forest"]{b};',
            f'  relation["landuse"="forest"]{b};',
            f'  way["natural"="wood"]{b};',
            f'  relation["natural"="wood"]{b};',
            f'  way["natural"="scrub"]{b};',
            f'  relation["natural"="scrub"]{b};',
            f'  way["landuse"="orchard"]{b};',
            f'  relation["landuse"="orchard"]{b};',
            f'  node["amenity"="place_of_worship"]{b};',
            f'  way["amenity"="place_of_worship"]{b};',
            f'  relation["amenity"="place_of_worship"]{b};',
            f'  node["place"~"^(village|hamlet|town)$"]{b};',
            f'  way["place"~"^(village|hamlet|town)$"]{b};',
            f'  node["tourism"="viewpoint"]{b};',
            f'  way["tourism"="viewpoint"]{b};',
            f'  way["landuse"="farmyard"]{b};',
            f'  relation["landuse"="farmyard"]{b};',
            f'  way["landuse"~"^(meadow|farmland|grass)$"]{b};',
            f'  relation["landuse"~"^(meadow|farmland|grass)$"]{b};',
            f'  way["natural"~"^(grassland|heath)$"]{b};',
            f'  relation["natural"~"^(grassland|heath)$"]{b};',
            f'  way["highway"~"^({"|".join(C.ROAD_KINDS)})$"]{b};',
            f'  node["power"="generator"]["generator:source"="wind"]{b};',
            f'  node["man_made"="flagpole"]{b};',
            f'  way["waterway"~"^(river|stream|canal)$"]{b};',
            f'  way["natural"="water"]{b};',
            f'  relation["natural"="water"]{b};',
            f'  way["landuse"="reservoir"]{b};',
            f'  relation["landuse"="reservoir"]{b};',
        ])
    union_body = "\n".join(parts)
    return f"[out:json][timeout:60];\n(\n{union_body}\n);\nout body geom;\n"


def build_coast_query(bbox: tuple[float, float, float, float]) -> str:
    """Requête Overpass de la côte (lot U3) sur l'étendue du terrain : lignes de côte, plages, sable
    et falaises. Les chemins reviennent entiers (`out body geom`), au-delà de la boîte comprise."""
    south, west, north, east = bbox
    b = f"({south:.5f},{west:.5f},{north:.5f},{east:.5f})"
    parts = [
        f'  way["natural"="coastline"]{b};',
        f'  way["natural"~"^(beach|sand)$"]{b};',
        f'  relation["natural"~"^(beach|sand)$"]{b};',
        f'  way["natural"="cliff"]{b};',
    ]
    return "[out:json][timeout:90];\n(\n" + "\n".join(parts) + "\n);\nout body geom;\n"


# Couche biome (lot U2) : occupations du sol qui corrigent WorldCover, dans une bande plus large que les
# couches de décor (les tuiles de biome proches débordent la bande de 400 m). Requête à part : le cache des
# autres couches (même requête, même empreinte) reste valable.
BIOME_BAND_M = 1000.0
BIOME_LANDUSE = ("farmland", "orchard", "vineyard")
BIOME_NATURAL = ("sand", "wetland", "glacier", "scrub", "heath")


def build_biome_query(bboxes: list[tuple[float, float, float, float]]) -> str:
    """Requête Overpass QL des polygones qui corrigent la classification des biomes (lot U2)."""
    parts: list[str] = []
    landuse = "|".join(BIOME_LANDUSE)
    natural = "|".join(BIOME_NATURAL)
    for south, west, north, east in bboxes:
        b = f"({south:.5f},{west:.5f},{north:.5f},{east:.5f})"
        parts.extend([
            f'  way["landuse"~"^({landuse})$"]{b};',
            f'  relation["landuse"~"^({landuse})$"]{b};',
            f'  way["natural"~"^({natural})$"]{b};',
            f'  relation["natural"~"^({natural})$"]{b};',
        ])
    union_body = "\n".join(parts)
    return f"[out:json][timeout:90];\n(\n{union_body}\n);\nout body geom;\n"


def query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def html_error(raw: bytes) -> str:
    """Texte de l'erreur d'une page HTML d'Overpass (« runtime error: open64… »), 160 caractères au plus."""
    text = re.sub(r"<[^>]+>", " ", raw.decode("utf-8", "replace"))
    text = re.sub(r"\s+", " ", text).strip()
    at = text.find("Error")
    return (text[at:] if at >= 0 else text)[:160]


class IncompleteOverpassAnswer(ValueError):
    """Réponse Overpass servie en 200 mais tronquée par le serveur (champ ``remark``)."""


def incomplete_remark(parsed: dict[str, Any]) -> str | None:
    """Texte de ``remark`` si Overpass signale une réponse incomplète (erreur d'exécution, délai), sinon None."""
    remark = parsed.get("remark")
    if isinstance(remark, str) and ("runtime error" in remark.lower() or "timed out" in remark.lower()):
        return remark
    return None


class OverpassClient:
    """Client Overpass avec cache sur disque, miroirs et reprises à délai croissant (429 respecté).

    `endpoint` impose un seul serveur (comportement d'avant le lot NR2) ; `endpoints` une liste ; sinon
    `overpass_urls()`.
    """

    def __init__(
        self,
        cache_dir: Path | None = None,
        offline: bool = False,
        endpoint: str | None = None,
        log: Log = stderr_log,
        sleep: Callable[[float], None] = time.sleep,
        timeout_s: float = TIMEOUT_S,
        urlopen: Callable[..., Any] | None = None,
        endpoints: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else osm_cache_dir()
        self.offline = offline
        # Carte locale (lot MR20) : seulement sans serveur donné ici ni dans l'environnement.
        self.local: osm_local_auto.LocalMap | None = None
        if endpoint is None and not endpoints and osm_local_auto.local_mode():
            self.local = osm_local_auto.LocalMap(log)
            endpoints = (osm_local_auto.AUTO_URL,)
        if endpoint is not None:
            self.endpoints: tuple[str, ...] = (endpoint,)
        else:
            self.endpoints = tuple(endpoints) if endpoints else overpass_urls()
        if not self.endpoints:
            raise CompileError("aucun serveur Overpass configuré")
        self._first = 0          # serveur qui a répondu en dernier : essayé en premier
        self.log = log
        self.sleep = sleep
        self.timeout_s = timeout_s
        self._urlopen = urlopen
        self.downloads = 0
        self.mirror_switches = 0

    @property
    def endpoint(self) -> str:
        """Serveur essayé en premier (celui qui a répondu en dernier)."""
        return self.endpoints[self._first]

    def cache_path_for(self, query: str) -> Path:
        return self.cache_dir / f"{query_hash(query)}.json"

    def fetch_bbox(self, bbox: tuple[float, float, float, float]) -> dict[str, Any]:
        return self.fetch_query(build_overpass_query([bbox]))

    def fetch_query(self, query: str) -> dict[str, Any]:
        dest = self.cache_path_for(query)
        if dest.is_file():
            try:
                cached = json.loads(dest.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise CompileError(f"cache OSM illisible ({dest}) : {exc}") from exc
            remark = incomplete_remark(cached) if isinstance(cached, dict) else None
            if remark is None or self.offline:
                _note_used(dest)
                return cached
            self.log(f"réponse Overpass incomplète dans le cache ({remark[:80]}) : redemandée")

        if self.offline:
            raise CacheMissError(
                f"réponse Overpass absente du cache ({dest.name}) et réseau interdit (--offline)"
            )

        if self.local is not None:   # zone de carte locale qui couvre la requête, servie (NetworkError sinon)
            self.local.ensure(query)

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.tmp-{os.getpid()}")
        payload = urllib.parse.urlencode({"data": query}).encode("utf-8")
        last_error: Exception | None = None
        n = len(self.endpoints)

        for attempt in range(RETRIES + 1):
            if attempt:
                delay = RETRY_DELAYS_S[min(attempt - 1, len(RETRY_DELAYS_S) - 1)]
                self.log(f"  Overpass : nouvelle tentative dans {delay:.0f} s ({attempt}/{RETRIES}) : {last_error}")
                self.sleep(delay)
            for k in range(n):
                index = (self._first + k) % n
                url = self.endpoints[index]
                if k:
                    self.mirror_switches += 1
                    self.log(f"  Overpass : serveur suivant {_host(url)} ({last_error})")
                try:
                    parsed, raw = self._ask(url, payload, dest)
                except urllib.error.HTTPError as exc:
                    tmp.unlink(missing_ok=True)
                    last_error = exc
                    if exc.code == 429 and n == 1:
                        retry_after = exc.headers.get("Retry-After") if exc.headers else None
                        if retry_after:
                            try:
                                wait_s = float(retry_after)
                                if wait_s > 0:
                                    self.sleep(wait_s)
                            except ValueError:
                                pass
                    continue
                except (urllib.error.URLError, OSError, TimeoutError, http.client.HTTPException,
                        json.JSONDecodeError, UnicodeDecodeError, IncompleteOverpassAnswer) as exc:
                    tmp.unlink(missing_ok=True)
                    last_error = exc
                    continue
                tmp.write_bytes(raw)
                os.replace(tmp, dest)
                self.downloads += 1
                self._first = index
                _note_used(dest)
                return parsed

        hosts = ", ".join(_host(u) for u in self.endpoints)
        raise NetworkError(
            f"échec de la requête Overpass après {RETRIES} reprises sur {n} serveur(s) ({hosts}) : {last_error}"
        )

    def _ask(self, url: str, payload: bytes, dest: Path) -> tuple[dict[str, Any], bytes]:
        """Une requête vers un serveur ; lève l'erreur reçue (gérée par `fetch_query`)."""
        self.log(f"requête Overpass ({dest.name[:10]}…) sur {_host(url)}…")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"User-Agent": USER_AGENT},
            method="POST",
        )
        urlopen_fn = self._urlopen or urllib.request.urlopen
        with urlopen_fn(req, timeout=self.timeout_s) as resp:
            raw = resp.read()
        if raw.lstrip()[:1] == b"<":   # page d'erreur HTML servie en 200 (base du miroir en panne, 3/12)
            raise IncompleteOverpassAnswer(f"page d'erreur du serveur : {html_error(raw)}")
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict) or "elements" not in parsed:
            raise CompileError("réponse Overpass invalide (champ 'elements' absent)")
        remark = incomplete_remark(parsed)
        if remark is not None:
            raise IncompleteOverpassAnswer(f"réponse incomplète : {remark[:120]}")
        return parsed, raw

    def hint_route(self, route: dict[str, Any], frame: LocalFrame) -> None:
        """Carte locale (lot MR20) : la zone préparée pour cette route la couvre entière, côte comprise."""
        if self.local is None:
            return
        from .coast import coast_bbox
        boxes = chunk_bboxes(route, frame, band_m=BIOME_BAND_M)
        near = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        self.local.hint(near, coast_bbox(route, frame))

    def fetch_coast(self, route: dict[str, Any], frame: LocalFrame) -> list[dict[str, Any]]:
        """Réponse Overpass de la côte sur l'étendue des tuiles lointaines du terrain (lot U3)."""
        from .coast import coast_bbox
        self.hint_route(route, frame)
        return [self.fetch_query(build_coast_query(coast_bbox(route, frame)))]

    def fetch_for_route(
        self,
        route: dict[str, Any],
        frame: LocalFrame,
        chunks_per_packet: int = CHUNKS_PER_PACKET,
    ) -> list[dict[str, Any]]:
        self.hint_route(route, frame)
        bboxes = chunk_bboxes(route, frame)
        responses: list[dict[str, Any]] = []
        for i in range(0, len(bboxes), chunks_per_packet):
            packet = bboxes[i:i + chunks_per_packet]
            q = build_overpass_query(packet)
            responses.append(self.fetch_query(q))
        return responses

    def fetch_biome_for_route(
        self,
        route: dict[str, Any],
        frame: LocalFrame,
        chunks_per_packet: int = CHUNKS_PER_PACKET,
    ) -> list[dict[str, Any]]:
        """Réponses Overpass des polygones de la couche biome (lot U2), par paquets de tronçons."""
        self.hint_route(route, frame)
        bboxes = chunk_bboxes(route, frame, band_m=BIOME_BAND_M)
        return [self.fetch_query(build_biome_query(bboxes[i:i + chunks_per_packet]))
                for i in range(0, len(bboxes), chunks_per_packet)]
