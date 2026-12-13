"""Carte OpenStreetMap locale du compilateur, sans réglage (lot MR20, 12/12).

overpass-api.de a banni nos requêtes le 12/12. « Construire les routes » passait déjà par une carte locale (lot MR18,
`scripts/osm_local/`), mais Contenus → Installer, la fin de « Mettre à jour » et de « Réinstaller » (routes livrées
absentes du paquet), la compilation d'une trace et `build_pack_base.sh` interrogeaient encore les serveurs publics
pour une requête absente du cache. Désormais, par défaut, le client Overpass (`osm.OverpassClient`) ne parle qu'à
un serveur local :

1. une requête absente du cache donne son rectangle (les boîtes `(sud,ouest,nord,est)` de son texte) ;
2. une zone déjà prête qui le couvre sert (celles de « Mes routes » comprises) ; sinon une zone `auto-<empreinte>`
   est préparée (extrait Geofabrik vérifié, découpé, base Overpass officielle dans Docker : `osm_local.preparer`),
   autour de toute la route quand le compilateur la connaît (`hint_route`), sinon autour de la requête ;
3. elle est servie par le conteneur `openride-osm-auto` sur 127.0.0.1:8643 (pas celui de « Mes routes », 8642), un
   seul compilateur à la fois (verrou), arrêté à la fin du programme.

Sans Docker (absent, arrêté, pas de droits) : `NetworkError` avec la raison écrite et l'aide ; jamais de repli vers
un serveur public. Choisir des serveurs à la main reste possible : `OPENRIDE_OVERPASS_URLS` (adresses) ou
`OPENRIDE_OSM_LOCAL=0` (miroirs publics d'avant, à éviter : bannissement). Le cache des réponses ne change pas :
une requête déjà en cache ne demande ni Docker ni réseau.
"""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.error
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from .errors import NetworkError

LOCAL_ENV = "OPENRIDE_OSM_LOCAL"
URLS_ENV = "OPENRIDE_OVERPASS_URLS"
SCRIPT_ENV = "OPENRIDE_OSM_LOCAL_SCRIPT"
AUTO_PORT = 8643
AUTO_CONTAINER = "openride-osm-auto"
AUTO_URL = f"http://127.0.0.1:{AUTO_PORT}/api/interpreter"

_PROCESS_LOCK: dict[str, Any] = {"file": None, "users": 0}   # verrou du conteneur automatique, un par programme
Box = tuple[float, float, float, float]   # (sud, ouest, nord, est) en degrés

_BOX_RE = re.compile(r"\((-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)\)")
_COAST_MARK = '"natural"="coastline"'


def local_mode(environ: dict[str, str] | None = None) -> bool:
    """Carte locale par défaut ; serveurs nommés (`OPENRIDE_OVERPASS_URLS`) ou `OPENRIDE_OSM_LOCAL=0` sinon."""
    env = os.environ if environ is None else environ
    if env.get(LOCAL_ENV) is not None:
        return env[LOCAL_ENV] != "0"
    return not env.get(URLS_ENV, "").strip()


def script_path() -> Path:
    """`scripts/osm_local/osm_local.py` du dossier du jeu (installation `pip -e` : copie du dépôt)."""
    env = os.environ.get(SCRIPT_ENV)
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3] / "scripts" / "osm_local" / "osm_local.py"


def load_tool(path: Path | None = None) -> ModuleType:
    """Module `osm_local.py` (outil de la carte locale), chargé une fois ; NetworkError s'il manque."""
    path = path or script_path()
    name = "openride_osm_local_tool"
    if name in sys.modules:
        return sys.modules[name]
    if not path.is_file():
        raise NetworkError(f"carte locale : outil absent ({path}) ; le dossier du jeu est-il complet ?")
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def query_box(query: str) -> Box | None:
    """Rectangle qui englobe toutes les boîtes de la requête Overpass QL, ou None."""
    boxes = [tuple(float(v) for v in m) for m in _BOX_RE.findall(query)]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def is_coast_query(query: str) -> bool:
    return _COAST_MARK in query


def union(*boxes: Box | None) -> Box | None:
    real = [b for b in boxes if b is not None]
    if not real:
        return None
    return (min(b[0] for b in real), min(b[1] for b in real), max(b[2] for b in real), max(b[3] for b in real))


def contains(outer: Box, inner: Box) -> bool:
    return outer[0] <= inner[0] and outer[1] <= inner[1] and outer[2] >= inner[2] and outer[3] >= inner[3]


def unavailable_reason() -> str | None:
    """Pourquoi la carte locale ne peut pas servir (outil absent, Docker), ou None. Sans effet de bord."""
    try:
        tool = load_tool()
    except NetworkError as exc:
        return str(exc)
    why = tool.docker_reason()
    return f"carte locale indisponible : {why}" if why else None


class LocalMap:
    """Zone de carte locale servie pour un client Overpass (une par programme du compilateur)."""

    def __init__(self, log: Callable[[str], None], tool: ModuleType | None = None) -> None:
        self.log = log
        self._tool = tool
        self.served: dict[str, Any] | None = None     # zone.json de la zone servie
        self.served_dir: Path | None = None
        self.prepared = 0
        self._near: Box | None = None     # route connue : sa bande (couche complète)
        self._far: Box | None = None      # route connue : étendue du terrain lointain (côte)
        self._lock_file = None
        self._zone_lock = None            # verrou partagé de la zone servie (osm_local.zone_lock)
        self._stop_registered = False
        self.allow_prepare = True         # faux : zones déjà prêtes seulement (couche biome d'une trace, MR20)

    # --- route connue -----------------------------------------------------------------------------------------
    def hint(self, near: Box, far: Box | None = None) -> None:
        """Étendue de la route en cours : une zone préparée la couvre entière (une zone par route)."""
        self._near, self._far = near, far

    # --- requête ----------------------------------------------------------------------------------------------
    def tool(self) -> ModuleType:
        if self._tool is None:
            self._tool = load_tool()
        return self._tool

    def covers(self, box: Box, coast: bool) -> bool:
        if self.served is None:
            return False
        area = self.served["rectangle"] if coast else self.served.get("proche", self.served["rectangle"])
        return contains(area, box)

    def sizes(self, box: Box, coast: bool) -> tuple[Box, Box]:
        """(couche complète, rectangle) de la zone à préparer pour `box`."""
        t = self.tool()
        base_near = self._near if self._near is not None and (coast or contains(
            t.bbox_of([(self._near[0], self._near[1]), (self._near[2], self._near[3])], t.PROCHE_KM), box)) else None
        if base_near is None:
            if coast:   # requête de la côte sans route connue : couche complète réduite au centre
                c = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
                base_near = (c[0], c[1], c[0], c[1])
            else:
                base_near = box
        near = t.bbox_of([(base_near[0], base_near[1]), (base_near[2], base_near[3])], t.PROCHE_KM)
        if not coast:
            near = union(near, t.bbox_of([(box[0], box[1]), (box[2], box[3])], t.PROCHE_KM))
        far = union(t.bbox_of([(near[0], near[1]), (near[2], near[3])], t.MARGE_KM - t.PROCHE_KM),
                    self._far, box)
        return near, far

    def ensure(self, query: str) -> str:
        """Sert une zone qui couvre la requête ; renvoie l'adresse du serveur local. NetworkError sinon."""
        box = query_box(query)
        if box is None:
            raise NetworkError("carte locale : requête Overpass sans rectangle")
        coast = is_coast_query(query)
        if self.covers(box, coast):
            return AUTO_URL
        try:
            return self._serve_for(box, coast)
        except NetworkError:
            raise
        except SystemExit as exc:     # raisons écrites de l'outil (Docker, Geofabrik, MD5)
            raise NetworkError(f"carte locale : {exc.code}") from None
        except (OSError, subprocess.SubprocessError, urllib.error.URLError, ValueError, KeyError) as exc:
            raise NetworkError(f"carte locale : {type(exc).__name__}: {exc}") from exc

    def _serve_for(self, box: Box, coast: bool) -> str:
        t = self.tool()
        why = t.docker_reason()
        if why:
            raise NetworkError(f"carte locale indisponible : {why}")
        self._take_lock(t)
        with contextlib.redirect_stdout(sys.stderr):   # la sortie du compilateur reste la sienne
            zone = t.find_zone(box, coast)
            if zone is None and not self.allow_prepare:
                raise NetworkError("carte locale : aucune zone prête pour cette trace (pas de téléchargement "
                                   "pour la couche biome d'une trace)")
            if zone is None:
                near, far = self.sizes(box, coast)
                rid = t.AUTO_PREFIX + hashlib.sha256(json.dumps([near, far]).encode()).hexdigest()[:12]
                self.log(f"carte locale : préparation d'une zone ({far[0]:.2f}, {far[1]:.2f} – {far[2]:.2f}, "
                         f"{far[3]:.2f}), extrait Geofabrik, quelques minutes")
                t.purge_auto_zones()
                zone = t.preparer(rid, bbox=far, proche=near)
                self.prepared += 1
            if self.served_dir != zone:
                self.log(f"carte locale : zone {zone.name} servie sur 127.0.0.1:{AUTO_PORT}")
                if self._zone_lock is not None:
                    self._zone_lock.close()
                # zone jamais refaite pendant qu'elle est servie (osm_local.preparer prend ce verrou exclusif)
                self._zone_lock = t.zone_lock(zone.name, shared=True) if hasattr(t, "zone_lock") else None
                t.servir(zone.name, port=AUTO_PORT, name=AUTO_CONTAINER)
                self._register_stop(t)
        self.served_dir = zone
        self.served = json.loads((zone / "zone.json").read_text(encoding="utf-8"))
        if not self.covers(box, coast):
            raise NetworkError(f"carte locale : la zone {zone.name} ne couvre pas la requête")
        return AUTO_URL

    def _take_lock(self, t: ModuleType) -> None:
        """Un seul compilateur à la fois sur le conteneur automatique (gardé jusqu'à la fin du programme)."""
        if self._lock_file is not None:
            return
        # MR22 (13/12) : verrou commun aux clients d'un même programme. Chaque client ouvrait le fichier : le second
        # attendait le premier, du même programme, sans fin (route-prefetch bloqué 30 min, routes en RÉSEAU).
        if _PROCESS_LOCK["file"] is None:
            import fcntl
            root = t.cache_root()
            root.mkdir(parents=True, exist_ok=True)
            f = open(root / "auto.lock", "a+")   # noqa: SIM115 - gardé ouvert jusqu'à la fin du programme
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                self.log("carte locale : une autre construction s'en sert, attente de sa fin")
                fcntl.flock(f, fcntl.LOCK_EX)
            _PROCESS_LOCK["file"] = f
        _PROCESS_LOCK["users"] += 1
        self._lock_file = _PROCESS_LOCK["file"]

    def _register_stop(self, t: ModuleType) -> None:
        if not self._stop_registered:
            atexit.register(self.stop)
            self._stop_registered = True

    def stop(self) -> None:
        """Arrête le conteneur automatique et rend le verrou."""
        if self.served_dir is not None:
            with contextlib.suppress(Exception):
                self.tool().arreter(AUTO_CONTAINER)
        self.served = self.served_dir = None
        if self._zone_lock is not None:
            with contextlib.suppress(OSError):
                self._zone_lock.close()
            self._zone_lock = None
        if self._lock_file is not None:
            _PROCESS_LOCK["users"] -= 1
            if _PROCESS_LOCK["users"] <= 0:
                with contextlib.suppress(OSError):
                    self._lock_file.close()
                _PROCESS_LOCK.update(file=None, users=0)
            self._lock_file = None
