#!/usr/bin/env python3
"""Pack local « Mes routes » et programme de l'icône « Construire les routes » (lot MR1).

Les nouvelles routes vivent hors du dépôt, dans ~/OpenRide/MesRoutes/ (ou MES_ROUTES_DOSSIER) :

    recettes/pack.toml, recettes/<id>.toml   recettes écrites par le skill « nouvelle-route »
    a_construire.txt                          une recette par ligne (identifiant), « # » pour un commentaire
    a_installer.txt                           routes acceptées par le skill « revue-captures »
    statut.json                               état de chaque route (À FAIRE, À RELIRE, ÉCHEC, RÉSEAU, ENVIRONNEMENT…)
    passages/<AAAA-MM-JJ_HHMM>/               un dossier par clic : journaux, contrôles, images, bilan.md
    paquet/packs/mes_routes/                  dernière construction de chaque route (routes/ et gpx/)

Commandes :

    mes_routes.py init                 crée le pack vide (sans rien écraser)
    mes_routes.py liste                liste « à construire », « à installer » et l'état de chaque route
    mes_routes.py garde                dit si un passage peut démarrer maintenant (code 0) ou pourquoi pas (code 1)
    mes_routes.py construire [--essai] le programme de l'icône : installe les routes acceptées, puis construit,
                                       contrôle et capture chaque route de la liste, une à une
    mes_routes.py installer            installe seulement les routes de a_installer.txt dans le jeu
    mes_routes.py creer ID --nom N --lieu L --lieu L … --region R --pays P [--essai] [--correction TEXTE]
                                       recette depuis des lieux publics (Nominatim), pré-contrôle, rangement
    mes_routes.py livrer ID [--pack P] [--essai]
                                       route acceptée (PRÊTE ou INSTALLÉE) → recette du pack P du dépôt
                                       (routes_du_monde par défaut), mesurée au relief du pack, PR en brouillon

Reprend les étapes de scripts/file_bancs/plan_c_final.sh (construction, pack-check, sol sous la chaussée, route
à l'image, captures en roulant), mais une route à la fois : un échec ou un délai n'arrête que cette route.
Garde-fous : ne démarre pas si le jeu, Godot, Xvfb ou la file des bancs tourne, ni le samedi de 9 h à 12 h
(manche du championnat), et s'arrête entre deux routes si l'un d'eux arrive. Pas de minuteur : lancé à la main.
Fin signalée par une notification du bureau, un son et une fenêtre de bilan. Ne lit ni n'écrit
~/OpenRide/Cache/monde. Bibliothèque standard seulement.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

PROJECT_DIR = Path(__file__).resolve().parent.parent
OPENRIDE_HOME = Path.home() / "OpenRide"
PACK_ID = "mes_routes"
PACK_TOML = '''name = "Mes routes"
description = "Routes ajoutées par le propriétaire (pack local, hors du dépôt, lot MR1)"
license = "ODbL 1.0 (OpenStreetMap) ; relief Copernicus GLO-30"
credits = "© contributeurs OpenStreetMap, ODbL ; altitude Copernicus GLO-30"
layers = ["route", "terrain", "biome", "segments", "water", "coast", "buildings", "vegetation", "roads", "bridges", "tunnels"]
'''
# Processus qui interdisent un passage : jeu installé (core, engine exporté), Godot ou Xvfb (banc), file des bancs.
BUSY_PATTERN = r"(openride\.x86_64|Godot_v|Xvfb|openride-core|/openride( |$)|file_bancs\.py)"
SATURDAY_START_H, SATURDAY_END_H = 9, 12      # manche du championnat, samedi 10 h : PC libre de 9 h à 12 h
DEFAULT_ROUTE_MIN = 60                        # estimation d'une route (construction, contrôles, captures)
SPEED_KMH = 60.0
ETATS = ("À FAIRE", "EN COURS", "RÉSEAU", "ENVIRONNEMENT", "REFUSÉE", "ÉCHEC", "À RELIRE", "BLOQUÉE", "DOUTE", "PRÊTE", "INSTALLÉE",
         "RETIRÉE")
# Nettoyage (demande du 4/12 : ne pas saturer le disque).
FINISHED = {"INSTALLÉE", "REFUSÉE", "BLOQUÉE", "RETIRÉE"}     # images d'une route finie : plus utiles
# Échecs de l'environnement (4/12 : bancs coupés par des délais fixes, décor du départ lent, Overpass en panne) : ils
# ne sont pas une faute de la route, la route reste dans la liste et le tour de correction n'est pas compté.
RETRY = {"RÉSEAU", "ENVIRONNEMENT"}
MAX_ENV_RETRIES = 2          # au deuxième échec d'environnement de suite, la route passe ÉCHEC : quelqu'un regarde
TIMING_MARGIN = 2.0          # délai d'une étape = plancher, ou 2 × la plus longue durée mesurée sur ce PC
SOL_FLOOR_MIN = 30.0           # contrôle du sol : plancher de l'étape (min)
SOL_MIN_PER_KM = 1.0           # … et au moins une minute par km de route (MR21)
CAPTURE_START_S = 300        # plafond du départ des captures : préparation des graphismes + décor (61 s mesurés)
IN_REVIEW = {"À RELIRE", "DOUTE", "ÉCHEC"}                  # images encore utiles à la revue
DROPPED = {"REFUSÉE", "BLOQUÉE", "RETIRÉE"}                   # monde construit d'une route abandonnée : effacé
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".ppm", ".exr", ".mp4", ".webm", ".pdf"}
KEEP_PASSAGES = 3
MIN_FREE_GB = float(os.environ.get("MES_ROUTES_ESPACE_MIN_GO", "20"))


# ---------------------------------------------------------------------------------------------------- pack local


@dataclass
class Pack:
    root: Path

    @property
    def recettes(self) -> Path:
        return self.root / "recettes"

    @property
    def a_construire(self) -> Path:
        return self.root / "a_construire.txt"

    @property
    def a_installer(self) -> Path:
        return self.root / "a_installer.txt"

    @property
    def statut(self) -> Path:
        return self.root / "statut.json"

    @property
    def passages(self) -> Path:
        return self.root / "passages"

    @property
    def paquet(self) -> Path:
        return self.root / "paquet" / "packs" / PACK_ID


def default_root() -> Path:
    env = os.environ.get("MES_ROUTES_DOSSIER")
    return Path(env).expanduser() if env else OPENRIDE_HOME / "MesRoutes"


def read_list(path: Path) -> list[str]:
    """Identifiants d'une liste (un par ligne, « # » pour un commentaire, doublons retirés, ordre gardé)."""
    if not path.is_file():
        return []
    ids: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        rid = line.split("#", 1)[0].strip()
        if rid and rid not in ids:
            ids.append(rid)
    return ids


def write_list(path: Path, ids: list[str], header: str) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(header + "".join(f"{i}\n" for i in ids), encoding="utf-8")
    tmp.replace(path)


LIST_HEADER = ("# Routes à construire au prochain clic sur « Construire les routes » : un identifiant de recette par\n"
               "# ligne (nom du fichier recettes/<id>.toml sans .toml). Écrit par les skills ; modifiable à la main.\n")
INSTALL_HEADER = ("# Routes acceptées par la revue des captures, installées dans le jeu au prochain clic.\n")


def load_status(pack: Pack) -> dict[str, dict]:
    if not pack.statut.is_file():
        return {}
    try:
        data = json.loads(pack.statut.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_status(pack: Pack, status: dict[str, dict]) -> None:
    tmp = pack.statut.with_suffix(".tmp")
    tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(pack.statut)


def init_pack(pack: Pack) -> list[str]:
    """Crée ce qui manque du pack, sans rien écraser ; renvoie ce qui a été créé."""
    made = []
    for d in (pack.recettes, pack.passages):
        if not d.is_dir():
            d.mkdir(parents=True)
            made.append(str(d))
    if not (pack.recettes / "pack.toml").is_file():
        (pack.recettes / "pack.toml").write_text(PACK_TOML, encoding="utf-8")
        made.append(str(pack.recettes / "pack.toml"))
    for f, h in ((pack.a_construire, LIST_HEADER), (pack.a_installer, INSTALL_HEADER)):
        if not f.is_file():
            write_list(f, [], h)
            made.append(str(f))
    if not pack.statut.is_file():
        save_status(pack, {})
        made.append(str(pack.statut))
    return made


# ---------------------------------------------------------------------------------------------------- garde-fous


def busy_processes(pgrep: Callable[[], str] | None = None) -> list[str]:
    """Lignes « pid commande » des processus qui interdisent un passage (jeu, Godot, Xvfb, file des bancs)."""
    if pgrep is None:
        def pgrep() -> str:
            r = subprocess.run(["pgrep", "-a", "-f", BUSY_PATTERN], capture_output=True, text=True)
            return r.stdout
    me = {str(os.getpid()), str(os.getppid())}
    out = []
    for line in pgrep().splitlines():
        pid, _, cmd = line.strip().partition(" ")
        if not pid or pid in me or "mes_routes.py" in cmd or "pgrep" in cmd:
            continue
        if re.search(BUSY_PATTERN, cmd):
            out.append(f"{pid} {cmd[:90]}")
    return out


def saturday_reason(now: dt.datetime, minutes_needed: float = 0) -> str | None:
    """Raison de ne pas démarrer à cause de la manche du samedi (9 h à 12 h), ou None.

    `minutes_needed` : un travail qui déborderait sur la fenêtre est aussi refusé.
    """
    if os.environ.get("OPENRIDE_SANS_SAMEDI") == "1":   # MR17 : pas de manche ce samedi (option --sans-samedi)
        return None
    end = now + dt.timedelta(minutes=minutes_needed)
    day = now.date()
    while day <= end.date():
        if day.weekday() == 5:
            w0 = dt.datetime.combine(day, dt.time(SATURDAY_START_H), tzinfo=now.tzinfo)
            w1 = dt.datetime.combine(day, dt.time(SATURDAY_END_H), tzinfo=now.tzinfo)
            if now < w1 and (end > w0 or now >= w0):
                if now >= w0:
                    return "samedi de 9 h à 12 h : le PC est gardé pour la manche du championnat"
                return (f"la route suivante (~{minutes_needed:.0f} min) déborderait sur samedi 9 h, "
                        "réservé à la manche du championnat")
        day += dt.timedelta(days=1)
    return None


def guard(now: dt.datetime, minutes_needed: float = 0, pgrep: Callable[[], str] | None = None) -> str | None:
    """Raison écrite de ne pas lancer de travail maintenant, ou None si le PC est libre."""
    reason = saturday_reason(now, minutes_needed)
    if reason:
        return reason
    busy = busy_processes(pgrep)
    if busy:
        return "le jeu, un banc ou la file des bancs tourne (" + busy[0] + ")"
    return None


# Mêmes miroirs que le compilateur (lot NR2), seulement avec OPENRIDE_OSM_LOCAL=0 ; overpass-api.de retiré (il a
# banni nos requêtes le 12/12, lot MR20).
OVERPASS_URLS = ("https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter")


def overpass_reason(timeout_s: float = 15.0) -> str | None:
    """Raison écrite de ne pas démarrer si aucun serveur Overpass ne répond (nuit du 4 au 5/12 : passage bloqué), ou
    None. Une requête vide par serveur, sans donnée du propriétaire."""
    import urllib.request
    if osm_local_default(dict(os.environ)):
        return None   # carte locale (MR18) : préparée route par route, une panne y est rangée RÉSEAU
    env = os.environ.get("OPENRIDE_OVERPASS_URLS")
    urls = [u.strip() for u in env.split(",") if u.strip()] if env else list(OVERPASS_URLS)
    for url in urls:
        try:
            with urllib.request.urlopen(url + "?data=" + "%5Bout%3Ajson%5D%3Bout%3B", timeout=timeout_s) as r:
                if r.status == 200:
                    return None
        except Exception:   # noqa: BLE001 : toute panne compte comme « ne répond pas »
            continue
    return (f"aucun serveur Overpass ne répond ({len(urls)} essayés) : la carte OpenStreetMap est indisponible, "
            "réessayer plus tard (ou « construire --sans-controle-reseau » si les cartes sont déjà en cache)")


# ---------------------------------------------------------------------------------------------------- étapes


REF_LINE = re.compile(r"^\s*ref_(length|gain)_m\s*=", re.M)
MEASURED = re.compile(r"mesure à recopier : ref_length_m = (\d+) ; ref_gain_m = (\d+)")


def has_refs(text: str) -> bool:
    return bool(REF_LINE.search(text))


def measured_refs(log: Path) -> tuple[int, int] | None:
    """Références imprimées par `route-pack-build --mesurer` dans le journal, ou None."""
    found = MEASURED.findall(log.read_text(encoding="utf-8", errors="replace")) if log.is_file() else []
    return (int(found[-1][0]), int(found[-1][1])) if found else None


def with_refs(text: str, length_m: int, gain_m: int) -> str:
    """Recette avec ses références mesurées, juste après `waypoints` (liste sur une ou plusieurs lignes)."""
    out, depth, done = [], 0, False
    for ln in text.splitlines():
        out.append(ln)
        if not done and (ln.lstrip().startswith("waypoints") or depth):
            depth += ln.count("[") - ln.count("]")
            if depth <= 0:
                out += [f"ref_length_m = {length_m}   # mesuré au premier passage", f"ref_gain_m = {gain_m}"]
                done, depth = True, 0
    return "\n".join(out) + "\n"



@dataclass
class StepResult:
    etape: str
    ok: bool
    detail: str = ""
    duree_s: float = 0.0
    delai: bool = False
    environnement: bool = False   # délai dépassé, outil absent : la route n'est pas en cause


@dataclass
class RouteResult:
    rid: str
    etat: str = "À RELIRE"
    etapes: list[StepResult] = field(default_factory=list)
    world: str = ""
    longueur_m: float = 0.0
    raison: str = ""

    @property
    def duree_s(self) -> float:
        return sum(s.duree_s for s in self.etapes)


Runner = Callable[[list[str], Path, float, dict], "tuple[int, bool]"]


def run_logged(cmd: list[str], log: Path, timeout_s: float, env: dict) -> tuple[int, bool]:
    """Lance `cmd` (sortie dans `log`), avec un délai ; renvoie (code, délai dépassé)."""
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fd:
        fd.write(f"$ {' '.join(cmd)}\n")
        fd.flush()
        try:
            p = subprocess.run(cmd, stdout=fd, stderr=subprocess.STDOUT, cwd=PROJECT_DIR, env=env, timeout=timeout_s)
            return p.returncode, False
        except subprocess.TimeoutExpired:
            fd.write(f"\n[délai de {timeout_s / 60:.0f} min dépassé]\n")
            return 124, True
        except OSError as exc:
            fd.write(f"\n[lancement impossible : {exc}]\n")
            return 127, False


def last_line(log: Path, pattern: str = r".") -> str:
    if not log.is_file():
        return ""
    lines = [ln for ln in log.read_text(encoding="utf-8", errors="replace").splitlines() if re.search(pattern, ln)]
    return lines[-1].strip()[:240] if lines else ""


def contacts_only(log: Path) -> bool:
    """Vrai si les seules vérifications ratées du banc des captures sont des contacts sur la route (lot MR15),
    comme la classe CONTACTS de scripts/file_bancs.py."""
    if not log.is_file():
        return False
    fails = [ln for ln in log.read_text(encoding="utf-8", errors="replace").splitlines() if ln.startswith("[ÉCHEC]")]
    return bool(fails) and all("aucun contact sur la route" in ln for ln in fails)


# Carte OpenStreetMap locale (lot MR18, 12/12) : overpass-api.de a banni nos requêtes (« permanently banned ») et ses
# miroirs étaient en panne. Par défaut, chaque route prend sa carte dans une zone locale (extrait Geofabrik découpé,
# serveur Overpass local en conteneur, scripts/osm_local) : plus aucune requête vers un serveur Overpass public.
# OPENRIDE_OSM_LOCAL=0, ou OPENRIDE_OVERPASS_URLS donné, revient aux serveurs nommés.
OSM_LOCAL = PROJECT_DIR / "scripts" / "osm_local" / "osm_local.py"
OSM_LOCAL_URL = "http://127.0.0.1:8642/api/interpreter"


def osm_local_default(environ: dict) -> bool:
    """Carte locale sauf choix explicite (OPENRIDE_OSM_LOCAL=0 ou serveurs nommés). Sans Docker, la carte locale
    reste choisie et refuse avec la raison écrite (lot MR20) : jamais de repli silencieux vers les serveurs publics."""
    if environ.get("OPENRIDE_OSM_LOCAL") is not None:
        return environ["OPENRIDE_OSM_LOCAL"] != "0"
    return not environ.get("OPENRIDE_OVERPASS_URLS") and OSM_LOCAL.is_file()


def osm_local_root() -> Path:
    """Dossier de la carte locale (même règle que scripts/osm_local/osm_local.py : OPENRIDE_OSM_LOCAL_DIR)."""
    return Path(os.environ.get("OPENRIDE_OSM_LOCAL_DIR", OPENRIDE_HOME / "Cache" / "osm_local"))


def zone_osm_cache(rid: str) -> Path:
    """Cache des réponses Overpass propre à la zone de la route (lot MR20, audit du 12/12) : une réponse de la carte
    locale (partielle hors de la zone) ne va jamais dans le cache commun du compilateur, et s'efface avec la zone
    quand elle est refaite (zone élargie)."""
    return osm_local_root() / "zones" / rid / "osm_cache"


@contextlib.contextmanager
def map_server_lock(wait: Callable[[str], None] = lambda msg: print(msg, flush=True)):
    """Un seul « creer » ou « construire » à la fois sur le serveur de carte locale (conteneur et port communs ;
    audit du 12/12 : deux « creer » en même temps s'arrêtaient le serveur l'un de l'autre)."""
    import fcntl
    root = osm_local_root()
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "serveur.lock", "a+") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            wait("carte locale : une autre création de route s'en sert, attente de sa fin")
            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def tool_env() -> dict:
    env = dict(os.environ)
    src = f"{PROJECT_DIR / 'compiler' / 'src'}{os.pathsep}{PROJECT_DIR / 'core' / 'src'}"
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["OPENRIDE_OSM_LOCAL"] = "1" if osm_local_default(env) else "0"
    return env


def python_bin() -> str:
    venv = PROJECT_DIR / "core" / ".venv" / "bin" / "python"
    return str(venv) if venv.is_file() else sys.executable


def compiler_has(command: str, env: dict) -> bool:
    """Vrai si le compilateur de ce dépôt offre la sous-commande (route-precheck et route-prefetch arrivent avec A1)."""
    try:
        r = subprocess.run([python_bin(), "-m", "openride_compiler", command, "--help"], capture_output=True,
                           cwd=PROJECT_DIR, env=env, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def capture_points(length_m: float) -> list[int]:
    return [int(length_m * f) for f in (0.25, 0.5, 0.75)]


def capture_duration_s(length_m: float, speed_kmh: float = SPEED_KMH) -> int:
    """Même formule que plan_c_final.sh : 90 s + 1,3 × (dernier point + 200 m) / vitesse."""
    last = capture_points(length_m)[-1]
    return round(90 + 1.3 * (last + 200) / (speed_kmh / 3.6))


def capture_ceiling_s(length_m: float, speed_kmh: float = SPEED_KMH) -> int:
    """Plafond des captures (la séance finit avant, à la dernière image) : départ jusqu'à CAPTURE_START_S, puis
    deux fois le temps de rouler jusqu'au dernier point."""
    last = capture_points(length_m)[-1]
    return round(CAPTURE_START_S + 2 * (last + 200) / (speed_kmh / 3.6))


class Timing:
    """Durées mesurées des étapes sur ce PC (`durees.json` du pack), pour fonder les délais sur la mesure plutôt que
    sur un chiffre fixe. Les étapes faites après la compilation sont rapportées au km. Seules les étapes réussies
    comptent ; une étape jamais mesurée garde son plancher."""

    KEEP = 10

    def __init__(self, path: Path):
        self.path = path
        try:
            self.data: dict[str, list[float]] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def timeout_min(self, step: str, floor_min: float, km: float | None = None) -> float:
        vals = [v for v in self.data.get(step, []) if isinstance(v, (int, float))]
        if not vals:
            return floor_min
        longest = max(vals[-self.KEEP:]) * (max(km, 1.0) if km else 1.0)
        return max(floor_min, TIMING_MARGIN * longest / 60)

    def record(self, step: str, seconds: float, km: float | None = None) -> None:
        v = seconds / max(km, 1.0) if km else seconds
        self.data[step] = (self.data.get(step, []) + [round(v, 1)])[-self.KEEP:]

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass


class Builder:
    """Une route de la liste : pré-contrôle (si disponible), construction, contrôles, images."""

    def __init__(self, pack: Pack, out: Path, runner: Runner = run_logged, env: dict | None = None,
                 has_precheck: bool | None = None, has_prefetch: bool | None = None):
        self.pack, self.out, self.run = pack, out, runner
        self.env = env if env is not None else tool_env()
        self.local_map = self.env.get("OPENRIDE_OSM_LOCAL") == "1"   # carte locale de « Mes routes » (MR18)
        self.py = python_bin()
        self.has_precheck = compiler_has("route-precheck", self.env) if has_precheck is None else has_precheck
        self.has_prefetch = compiler_has("route-prefetch", self.env) if has_prefetch is None else has_prefetch
        self.timing = Timing(pack.root / "durees.json")

    def _step(self, res: RouteResult, name: str, cmd: list[str], floor_min: float, log: Path,
              km: float | None = None) -> tuple[int, bool]:
        """Une étape, avec un délai fondé sur les durées mesurées (plancher `floor_min`)."""
        timeout_min = self.timing.timeout_min(name, floor_min, km)
        t = time.monotonic()
        code, late = self.run(cmd, log, timeout_min * 60, self.env)
        took = time.monotonic() - t
        ok = code == 0
        if late:
            detail = f"délai de {timeout_min:.0f} min dépassé (PC lent ou occupé ?)"
        else:
            detail = "" if ok else last_line(log) or f"code {code}"
        env = late or code == 127
        res.etapes.append(StepResult(name, ok, detail, took, late, env))
        if ok:
            self.timing.record(name, took, km)
        return code, late

    def build_route(self, rid: str) -> RouteResult:
        """Une route, puis son dossier de travail effacé quoi qu'il arrive : la route utile est déjà rangée dans
        paquet/ par _store, le reste (build complet, copie du .world) ne sert plus (demande du 4/12 : disque)."""
        local = self.local_map
        try:
            with map_server_lock() if local else contextlib.nullcontext():
                return self._build_route(rid)
        finally:
            if local:
                self.run([self.py, str(OSM_LOCAL), "arreter"], self.out / rid / "carte_locale_arret.log", 120,
                         self.env)
            self.timing.save()
            shutil.rmtree(self.out / rid / "travail", ignore_errors=True)

    def _build_route(self, rid: str, widen_from: Path | None = None) -> RouteResult:
        res = RouteResult(rid)
        d = self.out / rid
        d.mkdir(parents=True, exist_ok=True)
        comp = [self.py, "-m", "openride_compiler"]
        rec = str(self.pack.recettes)
        if not (self.pack.recettes / f"{rid}.toml").is_file():
            res.etat, res.raison = "ÉCHEC", f"recette absente : recettes/{rid}.toml"
            return res

        local = self.local_map
        if local:   # MR18 : zone de carte locale, puis son serveur
            if widen_from is not None:   # zone refaite : son serveur de la première passe d'abord arrêté
                self.run([self.py, str(OSM_LOCAL), "arreter"], d / "carte_locale_arret.log", 120, self.env)
            # MR24 : la recette du pack en cours, pas celle du pack par défaut (pack jetable de l'essai de fumée,
            # `--dossier`, `MES_ROUTES_DOSSIER` : « No such file … MesRoutes/recettes/fumee.toml », 14/12)
            prep = ([self.py, str(OSM_LOCAL), "preparer", rid, "--recette", str(self.pack.recettes / f"{rid}.toml")]
                    + (["--monde", str(widen_from)] if widen_from else []))
            code, _ = self._step(res, "carte locale", prep, 60, d / "carte_locale.log")
            log = d / "carte_locale.log"
            if code == 0:
                code, _ = self._step(res, "serveur carte", [self.py, str(OSM_LOCAL), "servir", rid], 2,
                                     d / "serveur_carte.log")
                log = d / "serveur_carte.log"
            if code != 0:
                # MR20 (audit du 12/12) : téléchargement Geofabrik en panne = RÉSEAU ; Docker, disque, image =
                # ENVIRONNEMENT, compté (deux fois de suite : ÉCHEC à regarder) au lieu d'être réessayé sans fin.
                if network_failure(log):
                    res.etat = "RÉSEAU"
                else:
                    res.etat = "ENVIRONNEMENT"
                    res.etapes[-1].environnement = True
                res.raison = "carte locale : " + res.etapes[-1].detail
                return res
            self.env["OPENRIDE_OVERPASS_URLS"] = OSM_LOCAL_URL
            # MR22 (13/12) : avec OPENRIDE_OSM_LOCAL=1, le compilateur (MR20) ignorait ce serveur et servait sa propre
            # zone sur 8643 sous un verrou qu'un second client du même programme attendait sans fin (30 min, RÉSEAU).
            self.env["OPENRIDE_OSM_LOCAL"] = "0"
            self.env["OPENRIDE_OSM_CACHE"] = str(zone_osm_cache(rid))
        if self.has_prefetch:   # A2 : cache OSM et MNT rempli d'abord, une panne réseau = RÉSEAU tout de suite
            # Sans reprise différée (10/12 : deux attentes de 30 min sous un délai de 51 min) ; mêmes codes que le
            # pré-contrôle : 1 recette refusée (Wachau, point à 718 m de toute route, était classée RÉSEAU), 3 réseau.
            code, late = self._step(res, "réseau", comp + ["route-prefetch", rec, "--only", rid,
                                                           "--reprises-differees", "0"], 30, d / "reseau.log")
            if code == 1 and not late:
                res.etat, res.raison = "REFUSÉE", res.etapes[-1].detail
                return res
            if code != 0:
                res.etat, res.raison = "RÉSEAU", res.etapes[-1].detail
                return res
        if self.has_precheck:   # A1 (#1273) : 0 accepté, 1 refusé, 3 réseau, autre = erreur ; sans attente différée
            # (10, 30, 90 min) : une route RÉSEAU reste dans la liste pour le clic suivant, les autres continuent
            code, _ = self._step(res, "pré-contrôle", comp + ["route-precheck", rec, "--only", rid, "--out",
                                                              str(d / "precheck"), "--reprises-differees", "0"],
                                    20, d / "precheck.log")
            if code == 1:
                res.etat = "REFUSÉE"
                res.raison = precheck_reason(d / "precheck" / rid / "precheck.json") or res.etapes[-1].detail
                return res
            if code == 3:
                res.etat, res.raison = "RÉSEAU", res.etapes[-1].detail
                return res
            if code != 0:
                res.etat = "ENVIRONNEMENT" if res.etapes[-1].environnement else "ÉCHEC"
                res.raison = "pré-contrôle : " + res.etapes[-1].detail
                return res

        # Construction : trace, installation dans un dossier de travail, compilation (comme build_pack_base.sh).
        work = d / "travail"
        shutil.rmtree(work, ignore_errors=True)
        # Route nouvelle (recette sans références, écrite par « creer » ou un agent) : construite en mode mesure, puis
        # ses références mesurées recopiées dans la recette (essai du 8/12 : Corniche refusée, « références à
        # mesurer ») ; les passages suivants la contrôlent contre elles, comme une route des packs.
        recipe = self.pack.recettes / f"{rid}.toml"
        measure = recipe.is_file() and not has_refs(recipe.read_text(encoding="utf-8"))
        code, _ = self._step(res, "construction", comp + ["route-pack-build", rec, "--only", rid, "--out",
                                                         str(work / "build")] + (["--mesurer"] if measure else []),
                             40, d / "construction.log")
        if code == 0 and measure:
            refs = measured_refs(d / "construction.log")
            if refs:
                recipe.write_text(with_refs(recipe.read_text(encoding="utf-8"), *refs), encoding="utf-8")
        built = sorted(p for p in (work / "build").glob("*") if p.is_dir()) if code == 0 else []
        if code != 0 or not built:
            res.etat = ("RÉSEAU" if network_failure(d / "construction.log")
                        else "ENVIRONNEMENT" if res.etapes[-1].environnement else "ÉCHEC")
            res.raison = "construction : " + (res.etapes[-1].detail or "aucun parcours écrit")
            return res
        code, _ = self._step(res, "installation de travail", comp + ["route-pack-install", str(built[0]), "--gpx-dir",
                                                                    str(work / "gpx"), "--force"], 5,
                             d / "construction.log")
        gpx = sorted((work / "gpx").glob("*/*.gpx"))
        if code != 0 or not gpx:
            res.etat, res.raison = "ÉCHEC", "installation de travail : " + res.etapes[-1].detail
            return res
        code, _ = self._step(res, "compilation", comp + ["build", str(gpx[0]), "--out", str(work / "routes"),
                                                        "--force"], 40, d / "construction.log")
        worlds = sorted((work / "routes").glob("*.world"))
        if code != 0 or not worlds:
            res.etat = ("RÉSEAU" if network_failure(d / "construction.log")
                        else "ENVIRONNEMENT" if res.etapes[-1].environnement else "ÉCHEC")
            res.raison = "compilation : " + res.etapes[-1].detail
            return res
        if local:   # MR20 (audit du 12/12) : décor vide sans erreur si la route sort de la zone préparée
            code, _ = self._step(res, "route dans la zone", [self.py, str(OSM_LOCAL), "couvre", rid, str(worlds[0])],
                                 2, d / "carte_locale.log")
            if code != 0 and widen_from is None:   # zone élargie au parcours construit, route reconstruite une fois
                keep = d / "monde_hors_zone"
                shutil.rmtree(keep, ignore_errors=True)
                keep.mkdir(parents=True)
                shutil.copy2(worlds[0] / "route.json", keep / "route.json")
                return self._build_route(rid, widen_from=keep)
            if code != 0:
                res.etat, res.raison = "ÉCHEC", "parcours hors de la zone de carte locale, même élargie"
                return res
        world = self._store(worlds[0], gpx[0])
        return self._checks(res, world)

    def recheck_route(self, rid: str) -> RouteResult:
        """Lot MR12 (10/12) : contrôles et images d'une route déjà construite (rangée dans paquet/), sans la
        reconstruire : une capture ratée pour une raison extérieure (fichier changé pendant le banc, départ lent)
        ne coûte plus la construction entière."""
        res = RouteResult(rid)
        (self.out / rid).mkdir(parents=True, exist_ok=True)
        world = find_world(self.pack, rid)
        if world is None:
            res.etat, res.raison = "ÉCHEC", "pas de monde construit dans paquet/ : relancer « construire »"
            return res
        try:
            return self._checks(res, world)
        finally:
            self.timing.save()

    def _checks(self, res: RouteResult, world: Path) -> RouteResult:
        """Contrôles chiffrés et images d'un monde rangé dans paquet/ ; état final de la route."""
        rid, d = res.rid, self.out / res.rid
        comp = [self.py, "-m", "openride_compiler"]
        rec = str(self.pack.recettes)
        res.world = world.name
        try:
            res.longueur_m = float(json.loads((world / "route.json").read_text(encoding="utf-8"))["length_m"])
        except (OSError, ValueError, KeyError, TypeError):
            res.etat, res.raison = "ÉCHEC", "longueur illisible dans route.json"
            return res
        km = res.longueur_m / 1000

        # Contrôles et images : chaque étape tourne même si la précédente échoue (le bilan dit tout d'un coup).
        self._step(res, "pack-check", comp + ["pack-check", rec, str(self.pack.paquet), "--out", str(d / "controle"),
                                              "--only", rid], 10, d / "controle.log", km)
        # MR21 (Kona 46 km, Islande 55 km, 12/12) : le contrôle du sol suit le nombre d'objets posés (3,5 millions de
        # touffes, 280 000 rochers à Kona) ; un plancher fixe de 30 min le coupait. Plancher d'une minute par km, et le
        # délai interne du script juste sous celui de l'étape (sinon « compte absent » au lieu d'un délai lisible).
        sol_floor = max(SOL_FLOOR_MIN, SOL_MIN_PER_KM * km)
        sol_min = self.timing.timeout_min("sol", sol_floor, km)
        self._step(res, "sol", [self.py, "scripts/controle_sol_route.py", "--out", str(d / "sol"),
                                "--delai-s", str(int(sol_min * 60) - 60), str(world)], sol_floor,
                   d / "controle.log", km)
        pres = d / "presence"
        pres.mkdir(exist_ok=True)
        code, _ = self._step(res, "points du tour", [self.py, "-I", "scripts/file_bancs/plan_c_tour.py", "points",
                                                     str(world), str(pres / "tour.json")], 2, d / "presence.log")
        if code == 0:
            self._step(res, "route à l'image", [self.py, "engine/tests/tour_visuel.py", "--native", "--world",
                                                str(world), "--auto", "--tour", str(pres / "tour.json"), "--quality",
                                                "medium", "--size", "1280x720", "--out", str(pres)],
                       15 + 1.5 * km, d / "presence.log", km)
            self._step(res, "verdict du tour", [self.py, "-I", "scripts/file_bancs/plan_c_tour.py", "verdict",
                                                str(pres / "points.json")], 2, d / "presence.log")
        # Captures : la séance finit dès la dernière image prise (attente sur événement) ; la durée n'est qu'un
        # plafond large, et la saison et le soleil sont fixés : aucune image ne dépend du jour du passage.
        at = capture_points(res.longueur_m)
        ceiling = capture_ceiling_s(res.longueur_m)
        code, late = self._step(res, "captures", [
            self.py, "engine/tests/sim_bench.py", "--native", "--scenario", "nominal", "--world", str(world),
            "--quality", "medium", "--speed-kmh", f"{SPEED_KMH:g}", "--seasons", "off", "--day-night", "off",
            "--duration", str(ceiling), "--fin-apres-captures", "--size", "1920x1080",
            "--at-m", ",".join(str(a) for a in at), "--out", str(d / "captures")],
            ceiling / 60 + 15, d / "captures.log", km)
        # sim_bench range les images dans un dossier par scénario (captures/nominal/000_m01416.png) : essai MR
        # du 8/12, 4 images prises mais « 0 image(s) sur 3 » au bilan.
        got = len(list((d / "captures").rglob("*_m[0-9]*.png")))
        if code == 0 and got < len(at):   # séance finie sans toutes ses images : départ trop lent, pas la route
            s = res.etapes[-1]
            s.ok, s.environnement = False, True
            s.detail = f"{got} image(s) sur {len(at)} avant le plafond de {ceiling // 60} min (départ lent ?)"
        notes = []
        if code == 1 and not late and contacts_only(d / "captures.log"):
            # Lot MR15 (11/12, Baie de Somme) : un contact de la circulation (moto qui frôle le cycliste) est un défaut
            # du jeu suivi par la série AS, non bloquant pour la file des bancs (file_bancs : CONTACTS) ; la route
            # elle-même est bonne, elle passe à la relecture avec une note.
            s = res.etapes[-1]
            s.ok = True
            seen = last_line(d / "captures.log", "aucun contact sur la route").split(" : ", 2)[-1]
            notes.append(f"contact de la circulation aux captures, défaut du jeu, non bloquant ({seen})")
        failed = [s for s in res.etapes if not s.ok]
        if failed and all(s.environnement for s in failed):
            res.etat = "ENVIRONNEMENT"
            res.raison = "; ".join(f"{s.etape} : {s.detail}" for s in failed)
        elif failed:
            res.etat = "ÉCHEC"
            res.raison = "; ".join(f"{s.etape} : {s.detail}" + (" (environnement)" if s.environnement else "")
                                   for s in failed)
        else:
            res.etat, res.raison = "À RELIRE", "; ".join(
                ["contrôles chiffrés passés, images à relire (skill revue-captures)"] + notes)
        return res

    def _store(self, world: Path, gpx: Path) -> Path:
        """Range la route construite dans paquet/packs/mes_routes/ (routes/ et gpx/Mes routes/), en remplaçant
        l'ancienne version de la même route seulement."""
        routes = self.pack.paquet / "routes"
        folder = self.pack.paquet / "gpx" / gpx.parent.name
        routes.mkdir(parents=True, exist_ok=True)
        folder.mkdir(parents=True, exist_ok=True)
        dest = routes / world.name
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(world, dest)
        shutil.copy2(gpx, folder / gpx.name)
        for side in gpx.parent.iterdir():   # pack.toml et fiche .toml de la route, à côté de la trace
            if side.suffix == ".toml" and (side.name == "pack.toml" or side.stem == gpx.stem):
                shutil.copy2(side, folder / side.name)
        return dest


def precheck_reason(path: Path) -> str:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    bad = [c for c in data.get("controles", []) if c.get("etat") == "refus"]
    return "; ".join(f"{c.get('code', '?')} : {c.get('raison', '')}" for c in bad)[:300]


def network_failure(log: Path) -> bool:
    """Échec dû au réseau (Overpass 429/502/503/504, délai, connexion) plutôt qu'à la recette."""
    if not log.is_file():
        return False
    text = log.read_text(encoding="utf-8", errors="replace")
    # Codes HTTP seulement dans leur contexte (audit du 12/12 : « 504 m » dans un journal donnait un faux RÉSEAU).
    return bool(re.search(r"(?:HTTP(?: Error)?|Overpass|code|status|statut)\s*:?\s*(?:429|502|503|504)\b|Too Many Requests|"
                          r"Bad Gateway|Service Unavailable|Gateway Time-?out|Timeout|timed out|Connection|réseau|"
                          r"Temporary failure|Name or service not known|URLError", text))


# ---------------------------------------------------------------------------------------------------- installation


def install_routes(pack: Pack, ids: list[str], gpx_dir: Path | None = None, routes_dir: Path | None = None
                   ) -> tuple[list[str], list[str]]:
    """Copie dans le jeu les routes acceptées : trace et fiche dans ~/OpenRide/GPX/<pack>/, monde compilé dans le
    dossier des parcours. Renvoie (installées, absentes). Ne touche jamais à ~/OpenRide/Cache/monde."""
    gpx_dir = gpx_dir or OPENRIDE_HOME / "GPX"
    routes_dir = routes_dir or Path.home() / ".local" / "share" / "openride" / "routes"
    done, missing = [], []
    for rid in ids:
        world = find_world(pack, rid)
        traces = sorted(pack.paquet.glob(f"gpx/*/{world.stem}.gpx")) if world else []
        if not world or not traces:
            missing.append(rid)
            continue
        kept = pack_version(gpx_dir, traces[0].parent.name, traces[0].name)
        if kept:   # lot MR28 : la version du pack au relief IGN ou FABDEM passe avant cette copie (Copernicus)
            print(f"{rid} : version du pack « {kept} » gardée dans le jeu, copie de « Mes routes » non installée")
            done.append(rid)
            continue
        folder = gpx_dir / traces[0].parent.name
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(traces[0], folder / traces[0].name)
        for side in traces[0].parent.glob("*.toml"):
            if side.name == "pack.toml" or side.stem == world.stem:
                shutil.copy2(side, folder / side.name)
        routes_dir.mkdir(parents=True, exist_ok=True)
        tmp = routes_dir / f".{world.name}.installation"
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(world, tmp)
        shutil.rmtree(routes_dir / world.name, ignore_errors=True)
        tmp.rename(routes_dir / world.name)
        done.append(rid)
    return done, missing


def pack_version(gpx_dir: Path, own_folder: str, trace: str) -> str | None:
    """Nom du pack du jeu (autre que « Mes routes ») qui a déjà la même trace avec un relief IGN ou FABDEM, sinon
    None (lot MR28, demande du 16/12 : dans le jeu, la version au relief IGN passe avant la copie de « Mes routes »)."""
    if not gpx_dir.is_dir():
        return None
    for folder in sorted(p for p in gpx_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if folder.name == own_folder or not (folder / trace).is_file():
            continue
        try:
            meta = tomllib.loads((folder / "pack.toml").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if meta.get("name") != "Mes routes" and meta.get("relief") not in (None, "", "copernicus"):
            return str(meta.get("name") or folder.name)
    return None


def find_world(pack: Pack, rid: str) -> Path | None:
    for name in (rid, rid.replace("_", "-")):
        w = pack.paquet / "routes" / f"{name}.world"
        if (w / "manifest.json").is_file():
            return w
    return None


# ---------------------------------------------------------------------------------------------------- bilan


def fmt_duration(s: float) -> str:
    m = int(round(s / 60))
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


CAUSE = {"À RELIRE": "", "RÉSEAU": "réseau (réessayée au clic suivant)",
         "ENVIRONNEMENT": "PC ou outil (réessayée au clic suivant)", "REFUSÉE": "recette",
         "ÉCHEC": "route ou jeu (la revue dit lequel)"}


def bilan_markdown(results: list[RouteResult], started: dt.datetime, ended: dt.datetime, installed: list[str],
                   stopped: str | None, left: list[str]) -> str:
    ok = [r for r in results if r.etat == "À RELIRE"]
    lines = [f"# Construire les routes : bilan du {started:%d/%m/%Y à %H:%M}", "",
             f"- Routes faites, à relire : **{len(ok)}**",
             f"- Routes en échec, refusées ou en panne réseau : **{len(results) - len(ok)}**",
             f"- Durée : **{fmt_duration((ended - started).total_seconds())}** (fin à {ended:%H:%M})"]
    if installed:
        lines.append(f"- Installées dans le jeu avant le passage : {', '.join(installed)}")
    if stopped:
        lines.append(f"- **Arrêt avant la fin** : {stopped}. Restent dans la liste : {', '.join(left) or 'aucune'}")
    lines += ["", "| Route | État | Cause | Durée | Raison |", "| --- | --- | --- | --- | --- |"]
    for r in results:
        lines.append(f"| {r.rid} | {r.etat} | {CAUSE.get(r.etat, '')} | {fmt_duration(r.duree_s)} | "
                     f"{r.raison.replace('|', '/')} |")
    lines += ["", "Suite : dans un fil Claude, « relis les captures » (skill revue-captures).", ""]
    return "\n".join(lines)


def notify(title: str, body: str, bilan: Path | None = None, sound: bool = True, warning: bool = False) -> None:
    """Notification du bureau, son et fenêtre de bilan ; chaque outil absent est simplement sauté."""
    if os.environ.get("MES_ROUTES_SILENCE") == "1":
        return
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "OpenRide", "-i", "openride", "-u", "normal", title, body], check=False)
    if sound:
        for cmd in (["paplay", "/usr/share/sounds/freedesktop/stereo/complete.oga"],
                    ["canberra-gtk-play", "-i", "complete"]):
            if shutil.which(cmd[0]) and (len(cmd) < 2 or not cmd[1].startswith("/") or Path(cmd[1]).is_file()):
                subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                break
    if shutil.which("zenity"):
        if bilan is not None:
            subprocess.Popen(["zenity", "--text-info", "--title", title, "--filename", str(bilan), "--width", "760",
                              "--height", "520"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif warning:
            subprocess.Popen(["zenity", "--warning", "--title", title, "--text", body, "--width", "420"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif bilan is not None and shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", str(bilan)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def push(out: Path, label: str) -> str:
    """Archive le passage (rapports et images, sans recettes ni traces) et le pousse dans les fichiers du projet par
    la commande MES_ROUTES_POUSSE (« {etiquette} {dossier} ») ou ~/mesures-2026-11-01-auto/pousse_auto.sh."""
    archive = out / f"{label}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for p in sorted(out.rglob("*")):
            rel = p.relative_to(out)
            if p.is_file() and p != archive and "travail" not in rel.parts and p.suffix not in (".gpx", ".toml"):
                tar.add(p, arcname=str(Path(label) / rel))
    cmd = os.environ.get("MES_ROUTES_POUSSE")
    default = Path.home() / "mesures-2026-11-01-auto" / "pousse_auto.sh"
    if not cmd and default.is_file() and os.access(default, os.X_OK):
        cmd = f"{default} {{etiquette}} {{dossier}}"
    if not cmd:
        return f"archive prête, pas de commande de poussage : {archive}"
    argv = [a.replace("{etiquette}", label).replace("{dossier}", str(out)) for a in cmd.split()]
    r = subprocess.run(argv, capture_output=True, text=True, check=False)
    return f"poussé ({label})" if r.returncode == 0 else f"poussage en échec (code {r.returncode}), archive : {archive}"


# ---------------------------------------------------------------------------------------------------- commandes


def estimate_minutes(pack: Pack, rid: str) -> float:
    """Estimation d'une route : base 20 min + 1,5 min par km de la dernière construction, sinon 60 min."""
    w = find_world(pack, rid)
    try:
        km = float(json.loads((w / "route.json").read_text(encoding="utf-8"))["length_m"]) / 1000 if w else 0
    except (OSError, ValueError, KeyError, TypeError):
        km = 0
    return 20 + 1.5 * km if km else DEFAULT_ROUTE_MIN


class Lock:
    def __init__(self, path: Path):
        self.path = path
        self.fd = None

    def __enter__(self) -> bool:
        self.fd = self.path.open("w")
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False

    def __exit__(self, *exc) -> None:
        if self.fd:
            self.fd.close()


def _size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.is_dir() else 0


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def clean(pack: Pack, essai: bool = False, keep: int = KEEP_PASSAGES) -> tuple[int, list[str]]:
    """Libère la place prise par le pack local ; renvoie (octets libérés, lignes du compte rendu).

    - dossiers `travail/` restés dans les passages, archives `.tar.gz` déjà poussées (« Résultats : poussé » au bilan) ;
    - images (captures, tour visuel) d'une route finie : installée, refusée, bloquée ou retirée ;
    - images des passages plus anciens que les `keep` derniers, sauf celles d'une route encore en revue dans ce
      passage (À RELIRE, DOUTE, ÉCHEC) ;
    - monde construit et trace d'une route refusée, bloquée ou retirée, dans paquet/.
    Garde toujours bilan.md, bilan.json, journaux et rapports. Ne sort jamais du pack : ni ~/OpenRide/Cache/monde, ni
    le jeu installé, ni les caches OSM et MNT."""
    status = load_status(pack)
    passages = sorted(p for p in pack.passages.iterdir() if p.is_dir()) if pack.passages.is_dir() else []
    recent = {p.name for p in passages[-keep:]} if keep > 0 else set()
    doomed: list[tuple[Path, str]] = []
    for p in passages:
        bilan = p / "bilan.md"
        if bilan.is_file() and "Résultats : poussé" in bilan.read_text(encoding="utf-8"):
            for arch in p.glob("*.tar.gz"):   # archive gardée tant qu'elle n'est pas poussée
                doomed.append((arch, f"{p.name} : archive déjà poussée"))
        for rdir in sorted(x for x in p.iterdir() if x.is_dir()):
            rid = rdir.name
            st = status.get(rid, {})
            etat = st.get("etat", "")
            if (rdir / "travail").exists():
                doomed.append((rdir / "travail", f"{p.name}/{rid} : dossier de travail"))
            awaiting = st.get("passage") == p.name and etat in IN_REVIEW
            if etat in FINISHED:
                why = f"route {etat.lower()}"
            elif p.name not in recent and not awaiting:
                why = f"passage plus ancien que les {keep} derniers"
            else:
                continue
            imgs = [f for f in rdir.rglob("*") if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES
                    and "travail" not in f.relative_to(rdir).parts]
            if imgs:
                doomed += [(f, "") for f in imgs]
                doomed.append((Path(), f"{p.name}/{rid} : {len(imgs)} image(s), {why}"))
    for rid, st in sorted(status.items()):
        if st.get("etat") in DROPPED:
            for name in dict.fromkeys((rid, rid.replace("_", "-"))):   # monde même incomplet, et sa trace
                world = pack.paquet / "routes" / f"{name}.world"
                if world.exists():
                    doomed.append((world, f"paquet : monde de {rid} ({st['etat'].lower()})"))
                doomed += [(g, "") for g in pack.paquet.glob(f"gpx/*/{name}.gpx")]
    freed, lines = 0, []
    for path, line in doomed:
        if line:
            lines.append(line)
        if path == Path() or not path.exists() or not _inside(path, pack.root):
            continue
        freed += _size(path)
        if not essai:
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
    return freed, lines


def fmt_size(n: int) -> str:
    return f"{n / 1e9:.1f} Go" if n >= 1e8 else f"{n / 1e6:.0f} Mo"


def free_space_reason(path: Path, min_gb: float | None = None,
                      usage: Callable[[Path], "shutil._ntuple_diskusage"] | None = None) -> str | None:
    """Raison écrite de ne pas lancer de construction faute de place, ou None (seuil : MES_ROUTES_ESPACE_MIN_GO,
    20 Go par défaut ; une route prend quelques Go pendant sa construction)."""
    min_gb = MIN_FREE_GB if min_gb is None else min_gb
    p = path
    while not p.exists() and p != p.parent:
        p = p.parent
    free = (usage or shutil.disk_usage)(p).free
    if free < min_gb * 1e9:
        return (f"il reste {free / 1e9:.1f} Go libres sur le disque (il en faut au moins {min_gb:g}) : "
                "faire de la place, par exemple « mes_routes.py nettoyer »")
    return None


def cmd_construire(pack: Pack, essai: bool = False, now: Callable[[], dt.datetime] | None = None,
                   builder_factory: Callable[[Pack, Path], Builder] | None = None,
                   pgrep: Callable[[], str] | None = None, do_push: bool = True,
                   usage: Callable[[Path], "shutil._ntuple_diskusage"] | None = None,
                   check_network: bool = True, checks_only: list[str] | None = None) -> int:
    """Passage « Construire les routes ». `checks_only` (commande « recapturer », lot MR12) : contrôles et images de
    ces routes déjà construites, sans construction ni installation ; la liste « à construire » ne change pas."""
    now = now or (lambda: dt.datetime.now().astimezone())
    title = "Refaire les images" if checks_only is not None else "Construire les routes"
    if not pack.recettes.is_dir():
        init_pack(pack)
    todo = list(checks_only) if checks_only is not None else read_list(pack.a_construire)
    to_install = [] if checks_only is not None else read_list(pack.a_installer)
    if checks_only is not None:
        missing = [r for r in todo if find_world(pack, r) is None]
        if missing:
            print(f"{title} : pas de monde construit pour {', '.join(missing)} (relancer « construire »)")
            return 1
    first = estimate_minutes(pack, todo[0]) if todo else 0
    reason = guard(now(), first, pgrep)
    if reason:
        print(f"{title} : pas de démarrage, {reason}")
        notify(title, f"Pas de démarrage : {reason}.", warning=True)
        return 1
    if not todo and not to_install:
        print(f"{title} : la liste « à construire » est vide ({pack.a_construire})")
        notify(title, "La liste « à construire » est vide : rien à faire.", sound=False, warning=True)
        return 0
    if essai:
        print(f"{title} (essai) : à installer {to_install or 'aucune'} ; à construire {todo or 'aucune'} ; "
              f"~{sum(estimate_minutes(pack, r) for r in todo):.0f} min estimées")
        return 0
    pack.passages.mkdir(parents=True, exist_ok=True)
    with Lock(pack.root / ".verrou") as locked:
        if not locked:
            print(f"{title} : un passage est déjà en cours")
            notify(title, "Un passage est déjà en cours.", warning=True)
            return 1
        if todo and checks_only is None:
            clean(pack)   # d'abord la place des passages finis, puis le contrôle de l'espace libre
            reason = free_space_reason(pack.root, usage=usage) or (overpass_reason() if check_network else None)
            if reason:   # (recapturer : ni réseau ni place de construction nécessaires)
                print(f"{title} : pas de démarrage, {reason}")
                notify(title, f"Pas de démarrage : {reason}.", warning=True)
                return 1
        started = now()
        out = pack.passages / started.strftime("%Y-%m-%d_%H%M")
        out.mkdir(parents=True, exist_ok=True)
        status = load_status(pack)

        installed: list[str] = []
        if to_install:
            installed, missing = install_routes(pack, to_install)
            for rid in installed:
                status.setdefault(rid, {}).update(etat="INSTALLÉE", installee_le=started.isoformat(timespec="minutes"))
            write_list(pack.a_installer, missing, INSTALL_HEADER)
            save_status(pack, status)
        notify(title, f"Démarré : {len(todo)} route(s). Les bancs ouvrent des fenêtres : ne pas toucher l'écran.",
               sound=False)

        builder = (builder_factory or Builder)(pack, out)
        results: list[RouteResult] = []
        stopped: str | None = None
        left = list(todo)
        for i, rid in enumerate(todo):
            if i:
                reason = guard(now(), estimate_minutes(pack, rid), pgrep) or free_space_reason(pack.root, usage=usage)
                if reason:
                    stopped = reason
                    break
            status.setdefault(rid, {}).update(etat="EN COURS", passage=out.name)
            save_status(pack, status)
            res = builder.recheck_route(rid) if checks_only is not None else builder.build_route(rid)
            results.append(res)
            st = status.setdefault(rid, {})
            if res.etat == "ENVIRONNEMENT":
                st["environnement"] = st.get("environnement", 0) + 1
                if st["environnement"] >= MAX_ENV_RETRIES:   # deux fois de suite : on ne réessaie plus sans regarder
                    res.etat = "ÉCHEC"
                    res.raison = f"environnement {st['environnement']} fois de suite, à regarder : {res.raison}"
            else:
                st.pop("environnement", None)
            st.update(etat=res.etat, raison=res.raison, passage=out.name,
                      etapes={s.etape: ("ok" if s.ok else ("délai" if s.delai else "échec")) for s in res.etapes})
            st.setdefault("tours", 0)
            save_status(pack, status)
            # Une route passée (même en échec : la revue corrige) sort de la liste ; RÉSEAU et ENVIRONNEMENT restent.
            left = [r for r in left if r != rid or res.etat in RETRY]
            if checks_only is None:
                write_list(pack.a_construire, left + [r for r in read_list(pack.a_construire) if r not in todo],
                           LIST_HEADER)
        ended = now()
        left = [r for r in todo if r not in {x.rid for x in results}] + [x.rid for x in results if x.etat in RETRY]
        text = bilan_markdown(results, started, ended, installed, stopped, left)
        bilan = out / "bilan.md"
        bilan.write_text(text, encoding="utf-8")
        (out / "bilan.json").write_text(json.dumps({
            "debut": started.isoformat(timespec="seconds"), "fin": ended.isoformat(timespec="seconds"),
            "arret": stopped, "installees": installed, "restent": left,
            "routes": [{"id": r.rid, "etat": r.etat, "raison": r.raison, "world": r.world,
                        "longueur_m": r.longueur_m, "duree_s": round(r.duree_s),
                        "etapes": [s.__dict__ for s in r.etapes]} for r in results]},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pushed = push(out, f"mes-routes-{out.name}") if do_push else "non poussé"
        with bilan.open("a", encoding="utf-8") as fd:
            fd.write(f"Résultats : {pushed}.\n")
        freed, _ = clean(pack)
        with bilan.open("a", encoding="utf-8") as fd:
            if freed:
                fd.write(f"Nettoyage : {fmt_size(freed)} libérés (images des routes finies, dossiers de travail).\n")
        n_ok = sum(1 for r in results if r.etat == "À RELIRE")
        notify(title, f"Fini : {n_ok} route(s) à relire, {len(results) - n_ok} en échec, "
                      f"durée {fmt_duration((ended - started).total_seconds())}.", bilan=bilan)
        print(text)
        return 0 if n_ok == len(results) and not stopped else 1


# ------------------------------------------------------------------------------------------------------ livrer
# Lot MR5 (demande du 8/12) : une route de « Mes routes » acceptée par la revue des captures entre dans un pack du jeu
# par une PR en brouillon, préparée dans un arbre de travail jetable : la copie du jeu (ce dépôt) ne change pas de
# branche. Restent au propriétaire : l'acceptation des captures (avant) et le go de fusion (après).

DELIVERABLE = {"PRÊTE", "INSTALLÉE"}
PACKS_REL = Path("Open_ride_linux") / "compiler" / "src" / "openride_compiler" / "route_packs"
REF_KEYS = re.compile(r"^\s*(ref_length_m|ref_gain_m)\s*=")


def measure_value(metres: float) -> int:
    """Référence arrondie comme `route_recipe.measure_value` (10 m près sous 1 km, 100 m au-delà)."""
    step = 10 if metres < 1000 else 100
    return max(step, int(round(metres / step)) * step)


def delivered_recipe(text: str, length_m: int, gain_m: int, note: str) -> str:
    """Recette du pack : note en tête, références mesurées après `waypoints` (anciennes références retirées)."""
    lines = [ln for ln in text.splitlines() if not REF_KEYS.match(ln)]
    out, done, depth = [f"# {note}"], False, 0
    for ln in lines:
        out.append(ln)
        if done:
            continue
        if ln.lstrip().startswith("waypoints") or depth:
            depth += ln.count("[") - ln.count("]")
            if depth <= 0:
                out += [f"ref_length_m = {length_m}", f"ref_gain_m = {gain_m}"]
                done, depth = True, 0
    if not done:
        raise ValueError("recette sans « waypoints »")
    return "\n".join(out).rstrip("\n") + "\n"


def run_precheck(src: Path, rid: str, out: Path, project: Path,
                 run: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> tuple[int, dict, str]:
    """`route-precheck` du compilateur sur le dossier de recettes `src` : (code, precheck.json lu, dernière ligne).
    Codes du compilateur : 0 acceptée (alertes possibles), 1 refusée, 2 erreur interne, 3 réseau."""
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{project / 'compiler' / 'src'}{os.pathsep}{project / 'core' / 'src'}"
    local = osm_local_default(env)
    with map_server_lock() if local else contextlib.nullcontext():
        return _run_precheck(src, rid, out, project, run, env, local)


def _run_precheck(src: Path, rid: str, out: Path, project: Path, run: Callable[..., subprocess.CompletedProcess],
                  env: dict, local: bool) -> tuple[int, dict, str]:
    if local:   # MR18 : zone de carte locale de la recette en cours, puis son serveur
        prep = run([python_bin(), str(OSM_LOCAL), "preparer", rid, "--recette", str(src / f"{rid}.toml")],
                   capture_output=True, text=True, timeout=3600)
        if prep.returncode == 0:
            prep = run([python_bin(), str(OSM_LOCAL), "servir", rid], capture_output=True, text=True, timeout=120)
        if prep.returncode != 0:
            text = ((prep.stdout or "") + (prep.stderr or "")).strip()
            lines = text.splitlines()
            # MR20 : panne de téléchargement = 3 (RÉSEAU) ; Docker, disque, image = 2 (ENVIRONNEMENT, compté)
            with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8") as f:
                f.write(text)
            netw = network_failure(Path(f.name))
            Path(f.name).unlink(missing_ok=True)
            return (3 if netw else 2), {}, "carte locale : " + (lines[-1] if lines else f"code {prep.returncode}")
        env["OPENRIDE_OVERPASS_URLS"] = OSM_LOCAL_URL
        env["OPENRIDE_OSM_LOCAL"] = "0"   # MR22 : le serveur de la zone, pas la carte automatique du compilateur
        env["OPENRIDE_OSM_CACHE"] = str(zone_osm_cache(rid))
    try:
        r = run([python_bin(), "-m", "openride_compiler", "route-precheck", str(src), "--only", rid, "--out", str(out),
                 "--reprises-differees", "0"], capture_output=True, text=True, cwd=project, env=env, timeout=1800)
    except subprocess.TimeoutExpired:
        return 124, {}, "délai de 30 min dépassé"
    finally:
        if local:
            run([python_bin(), str(OSM_LOCAL), "arreter"], capture_output=True, text=True, timeout=120)
    found = sorted(out.glob("*/precheck.json"))
    data = json.loads(found[0].read_text(encoding="utf-8")) if found else {}
    last = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    return r.returncode, data, last[-1] if last else ""


def precheck_alerts(data: dict) -> str:
    return "; ".join(c.get("raison", "") for c in data.get("controles", [])
                     if c.get("etat") == "alerte" and c.get("code") != "reference")


def precheck_refusals(data: dict) -> str:
    return "; ".join(f"{c.get('code')} : {c.get('raison', '')}" for c in data.get("controles", [])
                     if c.get("etat") == "refus")


def measure_in_pack(recipe: Path, pack_toml: Path, rid: str, work: Path, project: Path) -> tuple[int, int, str]:
    """Pré-contrôle de la recette avec le pack.toml du pack visé (son relief) : (longueur, dénivelé, alertes).
    Lève RuntimeError si la recette est refusée ou si le réseau manque."""
    src = work / "recettes"
    src.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pack_toml, src / "pack.toml")
    (src / f"{rid}.toml").write_text("\n".join(ln for ln in recipe.read_text(encoding="utf-8").splitlines()
                                               if not REF_KEYS.match(ln)) + "\n", encoding="utf-8")
    code, data, last = run_precheck(src, rid, work / "precheck", project)
    if code != 0 or not data:
        what = {1: "refusée", 3: "réseau indisponible (Overpass ou MNT), à refaire"}.get(code, "erreur")
        raise RuntimeError(f"pré-contrôle au relief du pack : {what} (code {code}) {precheck_refusals(data) or last}")
    m = data.get("mesures", {})
    return measure_value(float(m["length_m"])), measure_value(float(m["gain_m"])), precheck_alerts(data)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def cmd_livrer(pack: Pack, rid: str, target: str, essai: bool = False, header: Path | None = None,
               measure: Callable[..., tuple[int, int, str]] = measure_in_pack) -> int:
    status = load_status(pack)
    etat = status.get(rid, {}).get("etat")
    recipe = pack.recettes / f"{rid}.toml"
    if etat not in DELIVERABLE:
        print(f"{rid} : état {etat or 'inconnu'} ; seule une route PRÊTE ou INSTALLÉE (captures acceptées) se livre")
        return 1
    if not recipe.is_file():
        print(f"{rid} : recette absente ({recipe})")
        return 1
    repo = PROJECT_DIR.parent
    packs = repo / PACKS_REL
    if not (packs / target / "pack.toml").is_file():
        print(f"pack inconnu : {target} (packs : {', '.join(sorted(p.name for p in packs.iterdir() if p.is_dir()))})")
        return 1
    clash = sorted(packs.glob(f"*/{rid}.toml"))
    if clash:
        print(f"{rid} : une route du même nom existe déjà ({clash[0].relative_to(repo)})")
        return 1
    stamp = dt.datetime.now().strftime("%m%d-%H%M%S")
    work = Path(tempfile.mkdtemp(prefix=f"livrer-{rid}-"))
    try:
        length_m, gain_m, alerts = measure(recipe, packs / target / "pack.toml", rid, work / "mesure", PROJECT_DIR)
    except (RuntimeError, KeyError, ValueError, OSError, subprocess.TimeoutExpired) as e:
        shutil.rmtree(work, ignore_errors=True)
        print(f"{rid} : pas livrée : {e}")
        return 1
    passage = status[rid].get("passage", "?")
    note = (f"Livrée depuis « Mes routes » le {dt.date.today().isoformat()} (passage {passage}, captures acceptées) ; "
            f"mesurée au relief du pack « {target} ».")
    text = delivered_recipe(recipe.read_text(encoding="utf-8"), length_m, gain_m, note)
    print(f"{rid} : {length_m} m, {gain_m} m de dénivelé au relief du pack" + (f" ; alertes : {alerts}" if alerts else ""))
    if essai:
        shutil.rmtree(work, ignore_errors=True)
        print("--- recette qui serait livrée ---\n" + text, end="")
        return 0
    branch = f"claude/livrer-{rid.replace('_', '-')}-{stamp}"
    wt = work / "depot"
    git(repo, "fetch", "-q", "origin", "main")
    git(repo, "worktree", "add", "-q", "-b", branch, str(wt), "origin/main")
    try:
        dest = wt / PACKS_REL / target / f"{rid}.toml"
        dest.write_text(text, encoding="utf-8")
        name = re.search(r'^name\s*=\s*"(.*)"', text, re.M)
        title = f"Route « {name.group(1) if name else rid} » ajoutée au pack {target}"
        git(wt, "add", str(dest))
        git(wt, "commit", "-q", "-m", f"{title}\n\nLivrée depuis le pack local « Mes routes » (mes_routes.py livrer).")
        git(wt, "push", "-q", "-u", "origin", branch)
        body = (header.read_text(encoding="utf-8") + "\n" if header else "") + (
            f"## {title}\n\nRoute acceptée à la revue des captures (passage {passage}), livrée par "
            f"`scripts/mes_routes.py livrer {rid} --pack {target}`.\n\n"
            f"- Mesure au relief du pack : {length_m} m, {gain_m} m de dénivelé.\n"
            f"- Alertes du pré-contrôle : {alerts or 'aucune'}.\n"
            "- À faire avant la fusion : construction du pack au banc PC (`build_pack_base.sh`, `pack-check`).\n\n"
            "Brouillon, pas de fusion sans go écrit du propriétaire.\n")
        r = subprocess.run(["gh", "pr", "create", "--draft", "--base", "main", "--head", branch, "--title", title,
                            "--body", body], capture_output=True, text=True, cwd=wt)
        url = r.stdout.strip() if r.returncode == 0 else ""
        print(f"PR : {url}" if url else f"branche poussée ({branch}), PR à ouvrir à la main : {r.stderr.strip()}")
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True)
        subprocess.run(["git", "-C", str(repo), "branch", "-D", branch], capture_output=True)
        shutil.rmtree(work, ignore_errors=True)
    status = load_status(pack)
    status[rid].update({"pack": target, "pr": url or branch})
    save_status(pack, status)
    return 0


# ------------------------------------------------------------------------------------------------------- creer
# Lot MR5 (demande du 8/12 : un processus qui ne dépend d'aucun agent) : la recette se crée par une commande, à partir
# de lieux publics nommés ; l'agent (Claude, Gemini…) ou le propriétaire ne garde que le choix des lieux et les
# corrections (voir docs/PROCEDURE_NOUVELLES_ROUTES.md).

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{1,60}$")
TAG_RE = re.compile(r"^[a-z0-9-]{1,30}$")
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "openride-mes-routes/1.0"          # nom d'outil générique, sans donnée du propriétaire
MAX_TOURS = 2                                   # règle du 28/11 : deux tours de correction au plus


NOMINATIM_RETRIES = (30, 120)                   # lot MR12 : réessais après une panne (503 du 9/12), en secondes


def _nominatim_get(params: dict, timeout_s: float, retries: tuple[int, ...] = NOMINATIM_RETRIES) -> list:
    import urllib.error
    import urllib.parse
    import urllib.request
    url = NOMINATIM_URL + "?" + urllib.parse.urlencode({"format": "json", **params})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for wait in (*retries, None):
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                data = json.loads(r.read().decode("utf-8"))
            time.sleep(1.1)                     # règle d'usage de Nominatim : une requête par seconde au plus
            return data
        except (urllib.error.URLError, TimeoutError, OSError):
            if wait is None:
                raise
            time.sleep(wait)
    return []


def country_code(country: str, timeout_s: float = 20.0) -> str | None:
    """Code ISO à deux lettres d'un pays nommé (« Espagne » → « es ») par Nominatim, ou None."""
    data = _nominatim_get({"limit": 1, "q": country, "featureType": "country", "addressdetails": 1}, timeout_s)
    if not data:
        return None
    return str(data[0].get("address", {}).get("country_code", "")).lower() or None


def nominatim(query: str, timeout_s: float = 20.0, country: str | None = None) -> tuple[float, float, str] | None:
    """Premier résultat de Nominatim pour un lieu public nommé : (lat, lon, nom affiché), ou None. `country` (code
    ISO) : recherche limitée à ce pays (lot MR12 : « Port de Sa Calobra » trouvé à Collioure, 9/12)."""
    params = {"limit": 1, "q": query}
    if country:
        params["countrycodes"] = country
    data = _nominatim_get(params, timeout_s)
    if not data:
        return None
    return float(data[0]["lat"]), float(data[0]["lon"]), str(data[0].get("display_name", query))


def wait_for_passage(pack: Pack, max_wait_s: float = 8 * 3600, step_s: float = 60.0,
                     sleep: Callable[[float], None] = time.sleep) -> bool:
    """Lot MR12 : attend la fin d'un passage « Construire les routes » (verrou du pack). Un pré-contrôle pendant
    les captures écrit dans ~/OpenRide (relief téléchargé, statut.json) et fait échouer « HOME réel inchangé »
    (Ardèche, 10/12). Vrai si le pack est libre, faux après `max_wait_s`."""
    waited = 0.0
    told = False
    while True:
        with Lock(pack.root / ".verrou") as free:
            if free:
                return True
        if waited >= max_wait_s:
            return False
        if not told:
            print("un passage « Construire les routes » est en cours : attente de sa fin…", flush=True)
            told = True
        sleep(step_s)
        waited += step_s


def parse_point(text: str) -> tuple[float, float] | None:
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", text)
    return (float(m.group(1)), float(m.group(2))) if m else None


def toml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def recipe_text(name: str, lieux: list[str], points: list[tuple[float, float]], region: str, country: str,
                side: str, description: str, tags: list[str], history: list[str], target_km: float | None = None,
                out_and_back: bool = False) -> str:
    wps = ", ".join(f"[{lat:.4f}, {lon:.4f}]" for lat, lon in points)
    lines = [f"# Recette écrite par « mes_routes.py creer » le {dt.date.today().isoformat()}. Lieux : "
             + " ; ".join(lieux) + "."]
    lines += [f"# {h}" for h in history]
    lines += [f"name = {toml_str(name)}", f"description = {toml_str(description)}", f"region = {toml_str(region)}",
              f"country = {toml_str(country)}", f"side = {toml_str(side)}", f"waypoints = [{wps}]",
              "tags = [" + ", ".join(toml_str(t) for t in tags) + "]"]
    if target_km:
        lines.append(f"longueur_visee_km = {float(target_km):g}")
    if out_and_back:
        lines.append("aller_retour = true")
    return "\n".join(lines) + "\n"


def far_leg(points: list[tuple[float, float]], target_km: float | None) -> tuple[int, float] | None:
    """(indice, km) du premier écart à vol d'oiseau entre deux points qui dépasse la longueur visée (100 km sans
    longueur visée, 20 km au moins), ou None : un lieu homonyme trouvé ailleurs donne un écart énorme."""
    import math
    limit = max(20.0, float(target_km)) if target_km else 100.0
    for i in range(1, len(points)):
        (a, b), (c, d) = points[i - 1], points[i]
        x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
        km = 6371.0 * math.hypot(x, math.radians(c - a))
        if km > limit:
            return i, km
    return None


def cmd_creer(pack: Pack, rid: str, name: str, lieux: list[str], region: str, country: str, side: str = "",
              description: str = "", tags: list[str] | None = None, correction: str = "", essai: bool = False,
              target_km: float | None = None, out_and_back: bool | None = None,
              geocode: Callable[..., tuple[float, float, str] | None] = nominatim,
              precheck: Callable[..., tuple[int, dict, str]] = run_precheck,
              find_country: Callable[[str], str | None] = country_code, wait: Callable[[Pack], bool] = wait_for_passage
              ) -> int:
    """Écrit `recettes/<rid>.toml` depuis des lieux publics, la pré-contrôle et la range. Codes : 0 rangée (À FAIRE,
    RÉSEAU ou ENVIRONNEMENT), 1 refusée (corriger, puis relancer avec --correction), 2 demande invalide."""
    tags = tags or []
    if not ID_RE.match(rid):
        print(f"identifiant invalide : {rid} (minuscules, chiffres et _, sans accent)")
        return 2
    bad = [t for t in tags if not TAG_RE.match(t)]
    if bad or len(lieux) < 2:
        print(f"étiquettes invalides (a-z, 0-9, tiret) : {bad}" if bad else "il faut au moins deux lieux")
        return 2
    path = pack.recettes / f"{rid}.toml"
    status = load_status(pack)
    prev = status.get(rid, {})
    if path.exists() and not correction:
        print(f"{rid} existe déjà : pour un tour de correction, relancer avec --correction \"ce qui change et pourquoi\"")
        return 2
    tours = int(prev.get("tours", 0)) + (1 if correction else 0)
    if correction and tours > MAX_TOURS:
        print(f"{rid} : déjà {MAX_TOURS} tours de correction (règle du 28/11) : réessayer autrement ou abandonner, "
              "au choix du propriétaire")
        return 1
    if not wait(pack):
        print("un passage « Construire les routes » tourne toujours : réessayer plus tard")
        return 1
    points, names = [], []
    cc: str | None = None
    if any(parse_point(lieu) is None for lieu in lieux):
        try:
            cc = find_country(country)
        except Exception as e:   # noqa: BLE001 : toute panne de Nominatim est une panne réseau
            print(f"pays ({country}) : recherche impossible ({e}) ; réessayer plus tard")
            return 1
        if cc is None:
            print(f"pays introuvable : {country} (nom du pays en toutes lettres, « Espagne »)")
            return 2
    for i, lieu in enumerate(lieux, 1):
        p = parse_point(lieu)
        if p is None:
            try:
                found = geocode(lieu, country=cc)
            except Exception as e:   # noqa: BLE001 : toute panne de Nominatim est une panne réseau
                print(f"point {i} ({lieu}) : recherche impossible ({e}) ; réessayer plus tard")
                return 1
            if found is None:
                print(f"point {i} ({lieu}) : lieu introuvable en {country} ; préciser le nom (ville, région)")
                return 1
            p = found[:2]
            print(f"point {i} : {lieu} → {found[2][:90]}")
        points.append((round(p[0], 4), round(p[1], 4)))
        names.append(lieu if parse_point(lieu) is None else f"point {i}")
    far = far_leg(points, target_km)
    if far:   # MR19 : homonyme sur une autre île (« Waikoloa Beach » trouvé à Maui pour Kona, 12/12)
        i, km = far
        print(f"point {i + 1} ({names[i]}) trouvé à {km:.0f} km à vol d'oiseau du point {i} : homonyme ailleurs ? "
              "préciser le nom (ville, île, comté)")
        return 1
    history = []
    if path.exists():
        try:   # un tour de correction garde la longueur visée et l'aller-retour voulu de la recette
            old = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError:
            old = {}
        target_km = target_km if target_km is not None else old.get("longueur_visee_km")
        out_and_back = out_and_back if out_and_back is not None else bool(old.get("aller_retour", False))
        # MR17 (12/12, Moselle) : la description écrite au premier tour n'est plus remplacée par le nom
        description = description or str(old.get("description", "") or "")
        history = [ln[2:] for ln in path.read_text(encoding="utf-8").splitlines()
                   if ln.startswith("# ") and "tour de correction" in ln.lower()]
    if correction:
        history.append(f"Tour de correction {tours} ({dt.date.today().isoformat()}) : {correction}")
    text = recipe_text(name, names, points, region, country, side or f"depuis {names[0].split(',')[0]}",
                       description or name, tags, history, target_km=target_km, out_and_back=bool(out_and_back))
    work = Path(tempfile.mkdtemp(prefix=f"creer-{rid}-"))
    src = work / "recettes"
    src.mkdir()
    shutil.copy2(pack.recettes / "pack.toml", src / "pack.toml")
    (src / f"{rid}.toml").write_text(text, encoding="utf-8")
    try:
        code, data, last = precheck(src, rid, work / "precheck", PROJECT_DIR)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    m = data.get("mesures", {})
    measured = (f"{m['length_m'] / 1000:.1f} km, {m['gain_m']:.0f} m" if "length_m" in m and "gain_m" in m else "")
    if code == 0:
        etat, raison = "À FAIRE", precheck_alerts(data)
    elif code == 1:
        etat, raison = ("BLOQUÉE" if tours >= MAX_TOURS else "REFUSÉE"), precheck_refusals(data) or last
    elif code == 3:
        etat, raison = "RÉSEAU", "pré-contrôle : réseau indisponible, la construction réessaiera"
    else:
        etat, raison = "ENVIRONNEMENT", f"pré-contrôle : code {code} ({last})"
    print(f"{rid} : {etat}" + (f" ({measured})" if measured else "") + (f" ; {raison}" if raison else ""))
    if essai:
        print("--- recette (essai, rien n'est rangé) ---\n" + text, end="")
        return 0 if code != 1 else 1
    path.write_text(text, encoding="utf-8")
    status = load_status(pack)
    status[rid] = {**status.get(rid, {}), "etat": etat, "tours": tours, "raison": raison}
    save_status(pack, status)
    if code == 1:
        print("non rangée : déplacer UN point vers un lieu public sur une route permise (ou en retirer un), puis "
              "relancer avec --correction" if etat == "REFUSÉE" else
              "deux tours atteints : au propriétaire de choisir (réessayer autrement ou abandonner)")
        return 1
    todo = read_list(pack.a_construire)
    if rid not in todo:
        with pack.a_construire.open("a", encoding="utf-8") as f:
            f.write(rid + "\n")
    print("rangée dans a_construire.txt ; prochaine étape : « Construire les routes » (pas pendant le jeu, ni le "
          "samedi de 9 h à 12 h)")
    return 0



LOT_KEYS = {"id", "nom", "lieux", "region", "pays", "depart", "description", "etiquettes", "longueur_km", "aller_retour"}


def cmd_creer_lot(pack: Pack, path: Path, essai: bool = False, creer: Callable[..., int] | None = None) -> int:
    """Lot MR12 (10/12, 20 routes d'un coup) : un fichier TOML de tables [[route]] (id, nom, lieux, region, pays, et
    depart, description, etiquettes, longueur_km, aller_retour au choix), chacune passée à « creer » l'une après l'autre ; une route refusée
    n'arrête pas les autres. Compte rendu final, une ligne par route. Codes : 0 toutes rangées, 1 sinon, 2 fichier
    invalide."""
    import tomllib
    creer = creer or cmd_creer
    try:
        routes = tomllib.loads(path.read_text(encoding="utf-8")).get("route", [])
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"lot illisible : {path} ({e})")
        return 2
    bad = [i for i, r in enumerate(routes, 1) if not isinstance(r, dict) or not {"id", "nom", "lieux", "region", "pays"}
           <= set(r) or set(r) - LOT_KEYS or not isinstance(r.get("lieux"), list)]
    if not routes or bad:
        print(f"lot invalide : routes {bad or 'absentes'} (clés : {', '.join(sorted(LOT_KEYS))} ; lieux en liste)")
        return 2
    report = []
    for r in routes:
        tags = r.get("etiquettes", [])
        tags = [t.strip() for t in (tags.split(",") if isinstance(tags, str) else tags) if t.strip()]
        print(f"=== {r['id']}", flush=True)
        code = creer(pack, r["id"], r["nom"], [str(x) for x in r["lieux"]], r["region"], r["pays"],
                     side=r.get("depart", ""), description=r.get("description", ""), tags=tags, essai=essai,
                     target_km=r.get("longueur_km"), out_and_back=r.get("aller_retour"))
        etat = load_status(pack).get(r["id"], {}).get("etat", "") if not essai else ""
        report.append((r["id"], code, etat))
    print("--- compte rendu du lot ---")
    for rid, code, etat in report:
        what = {0: "rangée" if not essai else "acceptée (essai)", 1: "refusée ou recherche impossible",
                2: "demande invalide"}.get(code, f"code {code}")
        print(f"{rid} : {what}" + (f" ({etat})" if etat else ""))
    ok = sum(1 for _, c, _ in report if c == 0)
    print(f"{ok} route(s) sur {len(report)} rangée(s)" + ("" if ok == len(report) else
          " ; les autres : corriger avec « creer ID --correction » (deux tours au plus)"))
    return 0 if ok == len(report) else 1


def cmd_installer(pack: Pack, pgrep: Callable[[], str] | None = None) -> int:
    ids = read_list(pack.a_installer)
    if not ids:
        print("aucune route à installer")
        return 0
    busy = busy_processes(pgrep)
    if busy:
        print(f"pas d'installation pendant que le jeu ou un banc tourne ({busy[0]})")
        return 1
    done, missing = install_routes(pack, ids)
    status = load_status(pack)
    for rid in done:
        status.setdefault(rid, {}).update(etat="INSTALLÉE",
                                          installee_le=dt.datetime.now().astimezone().isoformat(timespec="minutes"))
    save_status(pack, status)
    write_list(pack.a_installer, missing, INSTALL_HEADER)
    print(f"installées : {', '.join(done) or 'aucune'}" + (f" ; pas encore construites : {', '.join(missing)}"
                                                         if missing else ""))
    return 0 if not missing else 1


SMOKE_RECIPE = PROJECT_DIR / "compiler/src/openride_compiler/route_packs/cols_celebres/planche_des_belles_filles.toml"
SMOKE_ID = "fumee"


def cmd_fumee(keep: bool = False, recipe: Path | None = None, construire: Callable[..., int] | None = None,
              work: Path | None = None) -> int:
    """MR24 : essai de fumée de toute la chaîne (pré-contrôle, carte locale, compilation, pack-check, sol, images)
    sur une route courte du dépôt (La Planche des Belles Filles, 5,9 km), dans un pack jetable : rien n'est écrit
    dans « Mes routes » ni installé. À jouer avant de fusionner une PR qui touche au compilateur, à la carte locale
    ou à ce programme : les pannes des 12 et 13/12 (image de la carte jamais construite, verrou de la carte, venv
    absent) n'ont été vues qu'en relançant six routes, après une demi-heure par route. Code 0 : route À RELIRE."""
    construire = construire or cmd_construire
    if work is None:   # sur le disque du dossier personnel : /tmp est souvent en mémoire, trop petit (essai du 14/12)
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "openride"
        cache.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="fumee_route_", dir=cache))
    pack = Pack(work / "MesRoutes")
    init_pack(pack)
    shutil.copyfile(recipe or SMOKE_RECIPE, pack.recettes / f"{SMOKE_ID}.toml")
    write_list(pack.a_construire, [SMOKE_ID], LIST_HEADER)
    silence = os.environ.get("MES_ROUTES_SILENCE")
    os.environ["MES_ROUTES_SILENCE"] = "1"   # un essai : ni fenêtre ni son sur l'écran du propriétaire (14/12)
    try:
        construire(pack, do_push=False)
    finally:
        if silence is None:
            os.environ.pop("MES_ROUTES_SILENCE", None)
        else:
            os.environ["MES_ROUTES_SILENCE"] = silence
    st = load_status(pack).get(SMOKE_ID, {})
    ok = st.get("etat") == "À RELIRE"
    print(f"fumée : {'chaîne en état' if ok else 'ÉCHEC'} ({st.get('etat', 'aucun état')}"
          + (f", {st.get('raison')}" if st.get("raison") and not ok else "") + ")")
    if ok and not keep:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print(f"fumée : dossier gardé, {work}")
    return 0 if ok else 1


EXTERNAL_CHECK_TIMEOUT_S = 30.0


def _run_group(cmd: str, timeout_s: float) -> subprocess.CompletedProcess:
    """Commande du shell dans son propre groupe ; au délai, tout le groupe est arrêté (pas seulement le shell)."""
    p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, 9)
        p.communicate()
        raise
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def external_busy(run: Callable[[str, float], subprocess.CompletedProcess] = _run_group) -> str | None:
    """Raison donnée par le contrôle du PC propre à la machine (`MES_ROUTES_PC_LIBRE` : commande qui rend 0 quand le
    PC est libre, file des bancs des autres fils comprise), ou None. La commande répond tout de suite : un script
    qui attend lui-même le PC libre et compte `mes_routes.py` parmi les occupants ne rend jamais la main sous
    « relancer » (essai du 14/12, une heure perdue) ; au-delà de 30 s elle est arrêtée avec ses enfants et le PC est
    dit occupé."""
    cmd = os.environ.get("MES_ROUTES_PC_LIBRE")
    if not cmd:
        return None
    try:
        r = run(cmd, EXTERNAL_CHECK_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return (f"le contrôle du PC ne répond pas en {EXTERNAL_CHECK_TIMEOUT_S:.0f} s : il doit répondre tout de "
                "suite, sans attendre lui-même")
    except OSError as exc:
        return f"contrôle du PC en échec ({exc})"
    return None if r.returncode == 0 else "le contrôle du PC dit occupé (" + (r.stdout or r.stderr).strip()[-80:] + ")"


def cmd_relancer(pack: Pack, recapture: list[str] | None = None, do_push: bool = True, max_wait_s: float = 12 * 3600,
                 step_s: float = 60.0, sleep: Callable[[float], None] = time.sleep,
                 now: Callable[[], dt.datetime] | None = None, busy: Callable[[], str | None] | None = None,
                 construire: Callable[..., int] | None = None, smoke: Callable[[], int] | None = None) -> int:
    """MR24 : la commande unique d'un passage lancé hors de l'icône. Attend que le PC soit libre (garde-fous du
    programme, puis `MES_ROUTES_PC_LIBRE`), pose le drapeau `MES_ROUTES_DRAPEAU` qui retient les bancs des autres
    fils, construit la liste « à construire », refait contrôles et images des routes de `recapture`, puis retire le
    drapeau quoi qu'il arrive. Avant : un script écrit à la main à chaque relance (drapeau oublié, PC rendu trop tôt
    après un échec, 13 et 14/12)."""
    now = now or (lambda: dt.datetime.now().astimezone())
    busy = busy or (lambda: guard(now()) or external_busy())
    construire = construire or cmd_construire
    waited, said = 0.0, None
    while (reason := busy()) is not None:
        if waited >= max_wait_s:
            print(f"relancer : PC toujours occupé après {fmt_duration(waited)} ({reason}) ; rien n'est lancé")
            return 1
        if reason != said:
            print(f"relancer : attente, {reason}", flush=True)
            said = reason
        sleep(step_s)
        waited += step_s
    flag = os.environ.get("MES_ROUTES_DRAPEAU")
    flag_path = Path(flag).expanduser() if flag else None
    codes = []
    try:
        if flag_path is not None:
            flag_path.touch()
        print(f"relancer : PC libre à {now():%H:%M}", flush=True)
        if smoke is None and read_list(pack.a_construire):
            codes.append(construire(pack, do_push=do_push))
        if recapture:
            codes.append(construire(pack, do_push=do_push, check_network=False, checks_only=list(recapture)))
        if smoke is not None:
            codes.append(smoke())
        if not codes:
            print("relancer : rien à construire ni à recapturer")
    finally:
        if flag_path is not None:
            flag_path.unlink(missing_ok=True)
        print(f"relancer : PC rendu à {now():%H:%M}", flush=True)
    return max(codes, default=0)


def cmd_liste(pack: Pack) -> int:
    print(f"Pack local : {pack.root}")
    print(f"À construire : {', '.join(read_list(pack.a_construire)) or 'aucune'}")
    print(f"À installer : {', '.join(read_list(pack.a_installer)) or 'aucune'}")
    for rid, st in sorted(load_status(pack).items()):
        print(f"  {rid} : {st.get('etat', '?')} (tours {st.get('tours', 0)}) {st.get('raison', '')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Pack local « Mes routes » et programme « Construire les routes »")
    ap.add_argument("--dossier", type=Path, default=None, help="pack local (défaut : ~/OpenRide/MesRoutes)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="crée le pack local vide, sans rien écraser")
    sub.add_parser("liste", help="routes à construire, à installer et état de chacune")
    sub.add_parser("garde", help="dit si un passage peut démarrer maintenant")
    c = sub.add_parser("construire", help="programme de l'icône : installe, construit, contrôle et capture")
    c.add_argument("--essai", action="store_true", help="garde-fous et liste seulement, rien n'est lancé")
    c.add_argument("--sans-poussage", action="store_true", help="ne pousse pas les résultats")
    c.add_argument("--sans-samedi", action="store_true",
                   help="pas de manche ce samedi : ne garde pas le PC de 9 h à 12 h")
    c.add_argument("--sans-controle-reseau", action="store_true",
                   help="démarre même si aucun serveur Overpass ne répond (cartes déjà en cache)")
    sub.add_parser("installer", help="installe dans le jeu les routes de a_installer.txt")
    cr = sub.add_parser("creer", help="écrit une recette depuis des lieux publics, la pré-contrôle et la range")
    cr.add_argument("route", nargs="?", default=None,
                    help="identifiant (minuscules, chiffres, _), nom du fichier recettes/<id>.toml")
    cr.add_argument("--lot", type=Path, default=None,
                    help="fichier TOML de tables [[route]] (id, nom, lieux, region, pays…) : plusieurs routes d'un coup")
    cr.add_argument("--nom", help="nom affiché dans le jeu")
    cr.add_argument("--lieu", action="append",
                    help="lieu public nommé (« Port de Théoule-sur-Mer ») ou « lat,lon » ; dans l'ordre, 2 à 8")
    cr.add_argument("--region")
    cr.add_argument("--pays")
    cr.add_argument("--depart", default="", help="côté de la montée (« depuis Nice ») ; défaut : premier lieu")
    cr.add_argument("--description", default="", help="une phrase pour le menu du jeu")
    cr.add_argument("--etiquettes", default="", help="séparées par des virgules : cote,ligne,mer")
    cr.add_argument("--longueur-km", type=float, default=None,
                    help="longueur visée (km) : alerte au pré-contrôle au-delà de ± 20 %%")
    cr.add_argument("--aller-retour", action="store_true",
                    help="la route refait voulu la même chaussée (sinon refusée au-delà de 100 m refaits)")
    cr.add_argument("--correction", default="", help="tour de correction : ce qui change et pourquoi")
    cr.add_argument("--essai", action="store_true", help="pré-contrôle et montre la recette, sans rien ranger")
    lv = sub.add_parser("livrer", help="route acceptée → pack du jeu, par une PR en brouillon")
    lv.add_argument("route", help="identifiant de la recette (recettes/<id>.toml)")
    lv.add_argument("--pack", default="routes_du_monde", help="pack du dépôt (défaut : routes_du_monde)")
    lv.add_argument("--essai", action="store_true", help="mesure et montre la recette, sans branche ni PR")
    lv.add_argument("--entete", type=Path, default=None, help="texte mis en tête du corps de la PR")
    rc = sub.add_parser("recapturer", help="refait contrôles et images de routes déjà construites, sans les "
                                           "reconstruire (capture ratée pour une raison extérieure)")
    rc.add_argument("routes", nargs="+", help="identifiants des routes")
    rc.add_argument("--sans-poussage", action="store_true", help="ne pousse pas les résultats")
    rc.add_argument("--sans-samedi", action="store_true",
                    help="pas de manche ce samedi : ne garde pas le PC de 9 h à 12 h")
    rl = sub.add_parser("relancer", help="un passage hors de l'icône, d'un seul geste : attend le PC libre, retient "
                                         "les bancs, construit, recapture, rend le PC")
    rl.add_argument("--recapturer", nargs="*", default=[], metavar="ROUTE",
                    help="routes déjà construites dont refaire contrôles et images")
    rl.add_argument("--sans-poussage", action="store_true", help="ne pousse pas les résultats")
    rl.add_argument("--sans-samedi", action="store_true",
                    help="pas de manche ce samedi : ne garde pas le PC de 9 h à 12 h")
    rl.add_argument("--fumee", action="store_true",
                    help="au lieu de la liste « à construire » : essai de fumée de la chaîne sur une route courte "
                         "du dépôt, dans un pack jetable (avant de fusionner une PR du compilateur ou de la carte)")
    rl.add_argument("--attente-max-h", type=float, default=12.0, help="attente du PC libre au plus (défaut 12 h)")
    n = sub.add_parser("nettoyer", help="libère la place : images des routes finies, vieux passages, mondes refusés")
    n.add_argument("--essai", action="store_true", help="dit ce qui serait effacé, sans rien effacer")
    n.add_argument("--garder", type=int, default=KEEP_PASSAGES, help="passages gardés en entier (défaut 3)")
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if getattr(a, "sans_samedi", False):
        os.environ["OPENRIDE_SANS_SAMEDI"] = "1"   # vaut aussi pour les garde-fous vus entre deux routes
    pack = Pack((a.dossier or default_root()).expanduser())
    if a.cmd == "init":
        made = init_pack(pack)
        print("créé : " + (", ".join(made) if made else "rien (pack déjà en place)"))
        return 0
    if a.cmd == "liste":
        return cmd_liste(pack)
    if a.cmd == "garde":
        todo = read_list(pack.a_construire)
        reason = guard(dt.datetime.now().astimezone(), estimate_minutes(pack, todo[0]) if todo else 0)
        print(f"pas maintenant : {reason}" if reason else "PC libre : un passage peut démarrer")
        return 1 if reason else 0
    if a.cmd == "installer":
        return cmd_installer(pack)
    if a.cmd == "relancer":
        return cmd_relancer(pack, recapture=a.recapturer, do_push=not a.sans_poussage,
                            max_wait_s=a.attente_max_h * 3600, smoke=cmd_fumee if a.fumee else None)
    if a.cmd == "recapturer":
        return cmd_construire(pack, do_push=not a.sans_poussage, check_network=False, checks_only=a.routes)
    if a.cmd == "creer" and a.lot is not None:
        if a.route or a.correction:
            print("--lot : sans identifiant ni --correction (une correction se fait route par route)")
            return 2
        return cmd_creer_lot(pack, a.lot, essai=a.essai)
    if a.cmd == "creer":
        missing = [o for o, v in (("identifiant", a.route), ("--nom", a.nom), ("--lieu", a.lieu),
                                  ("--region", a.region), ("--pays", a.pays)) if not v]
        if missing:
            print(f"creer : il manque {', '.join(missing)} (ou --lot FICHIER)")
            return 2
        return cmd_creer(pack, a.route, a.nom, a.lieu, a.region, a.pays, side=a.depart, description=a.description,
                         tags=[t.strip() for t in a.etiquettes.split(",") if t.strip()], correction=a.correction,
                         essai=a.essai, target_km=a.longueur_km, out_and_back=True if a.aller_retour else None)
    if a.cmd == "livrer":
        return cmd_livrer(pack, a.route, a.pack, essai=a.essai, header=a.entete)
    if a.cmd == "nettoyer":
        with Lock(pack.root / ".verrou") as locked:
            if not locked:
                print("un passage est en cours : nettoyage remis à plus tard")
                return 1
            freed, lines = clean(pack, essai=a.essai, keep=a.garder)
        print("\n".join(lines) if lines else "rien à nettoyer")
        print(f"{'à libérer' if a.essai else 'libéré'} : {fmt_size(freed)}")
        return 0
    return cmd_construire(pack, essai=a.essai, do_push=not a.sans_poussage,
                          check_network=not a.sans_controle_reseau)


if __name__ == "__main__":
    sys.exit(main())
