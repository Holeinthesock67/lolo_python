"""Boucle principale du core (SRS §3, §4, §9) : pilotes réels ou simulés, physique, IPC, journal.

Une seule boucle asyncio :
- physique à 50 Hz avec le pas réellement écoulé ;
- trame `state` à 30 Hz vers l'engine, commandes et heartbeat lus à chaque tour ;
- BLE (trainer, Click) dans des tâches asyncio séparées ;
- journal JSONL à 1 Hz ; FIT en fin de séance ;
- entraînements ERG (`.zwo`, SRS §6) : cible de puissance au lieu de la pente, jamais sous 50 W (pas de roue libre, lot O19) ;
- mesures de performance (durée du pas, retard de boucle, CPU) pour la décision Rust (SRS §14.1).
"""

from __future__ import annotations

import asyncio
import copy
import functools
import json
import logging
import math
import re
import signal
import threading
import time
import zlib
from collections import Counter, deque
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Sequence

from .bots import BRAKE_GAP_M, FULL_FRAME_BOTS, light_frame
from .classic import ClassicRace, GainJob
from .config import BOUNDS as CONFIG_BOUNDS, GPX_DIR, OPENRIDE_HOME, PLANS_DIR, WORKOUTS_DIR, Config
from .equipment import segment_time_gain
from .gearing import Gearing
from .hr_monitor import HeartRateProvider
from .jitter import JitterMeter
from .jitter import line as jitter_line
from .input_providers import ClickPair, KeyboardProvider, NullProvider, SimClickKeyboard, ZwiftClickProvider
from . import mode_routes as mode_routes_mod
from . import (bot_effort, bot_elo, config_edit, league, last_choices, latency_log, local_weather, privacy_zone,
               rivals, seance_file)
from . import route_stats as route_stats_mod
from .ipc_lists import summary_extras
from .ipc_server import IpcServer, IpcState
from .journal import Record
from .progression import journal_source
from .mock_driver import MockDriver
from .garage import GarageError, ProgressionService, estimate_w_prime, workout_duration_finder
from .physics import PhysicsParams, RiderPhysics, draft_saving_w, equilibrium_speed, resistive_force
from . import surface_physics, velodrome
from . import chain as chain_mod
from . import powerups as powerups_mod, profiles
from . import profile_backups
from .powerups import PowerUpError, load_table
from .records import DATE_FORMAT as RECORDS_DATE_FORMAT, RecordBook, RecordsError
from .recorder import FitExporter, SessionRecorder
from . import __version__, race_resume
from .resume import ResumeError, ResumeState, close_interrupted, interrupted_sessions, load_resume_state
from .rogue import mode as rogue_mode
from .rogue.balance import DEFAULT_BALANCE as ROGUE_DEFAULT_BALANCE, BalanceError, RogueBalance, load_balance
from .game_modes import registry as game_modes
from .game_modes.base import ModeContext

ROGUE_SCENE_ID = "rogue"   # `scene_ready.route_id` de la scène du Cyber-Rogue (lot Y20)
from .demo_world import ensure_demo_world
from .route import Route, WorldError, find_world, load_world, routes_dir
from . import bot_tactics
from . import draft as draft_mod
from . import road_cyclists as road_cyclists_mod
from . import road_space as road_space_mod
from . import traffic as traffic_mod
from .wind import (CALM, WindModel, apparent_yaw_deg, cross_component, draft_grade_offset_pct, grade_offset_pct,
                   head_component, wind_frame)
from . import survivor as survivor_mod
from .survivor import ME as SURVIVOR_ME, SurvivorError, SurvivorRace
from .grandprix import ME as GP_ME, GpInput, GrandPrixError, GrandPrixMode, RiderIn as GpRider
from .grandprix import items as gp_items
from .grandprix.mode import LANE_CENTRES_M as GP_LANE_CENTRES_M
from . import track as track_mod
from .track import bot_plan as track_plan_mod
from . import fil_rouge as fil_rouge_mod
from .fil_rouge import FilInput, FilRouge, Rival
from .wtf import rules as wtf_rules
from .wtf.events import WtfInput
from .wtf.mode import WtfMode
from .free_erg import CadenceLock, FreeErg, start_cadence, start_power
from .ftp_test import KINDS as FTP_TEST_KINDS
from .start_gate import StartGate
from . import warmup as warmup_mod
from .ftp_test import FtpResult, RampWatch, cooldown_index, estimate_ftp
from .ftp_test import kind_of as ftp_test_kind
from .ftp_test import workout_for as ftp_test_workout
from .workout import BIAS_DEFAULT_PCT, ErgController, Workout, WorkoutError, load_workout, workout_path
from .zwift_click import InputEvent

log = logging.getLogger("core")

DT_PHYSICS = 0.02        # 50 Hz
SCAN_ATTEMPTS = 3        # recherche du menu Appareils : essais si BlueZ répond « InProgress »
DT_STATE = 1.0 / 30.0    # 30 Hz
STATS_PERIOD_S = 60.0
# Commandes qui annulent un départ au pédalage en attente (lot O36) ; un nouveau `start` le remplace.
START_CANCEL_COMMANDS = ("pause", "end_session", "select_workout", "start_run",
                         "select_profile")
SHUTDOWN_GRACE_S = 5.0   # délai laissé aux pilotes pour relâcher le trainer et se déconnecter
# Attente du FIT en cours à l'arrêt (revue S1-02), sous les 10 s que le lanceur laisse au core (`stop_timeout_s`) ;
# l'export d'une séance de 3 h prenait 7,1 s dans le cloud (revue).
FIT_SHUTDOWN_WAIT_S = 8.0
MAX_STEP_S = 0.1         # un pas plus long (gel du processus) est borné
# Biais ERG par appui de + ou − (§7.1) : petit pas ± 2 %, grand pas ± 10 % (cinq pas de BIAS_STEP_PCT).
# Commandes de l'import d'entraînements (lot N16), retirées en révision 1.15 : refusées par `workout_invalid`.
RETIRED_IMPORT_COMMANDS = ("list_imports", "import_workout")
WARMUP_LOG_EVERY_S = 5.0   # ligne « Échauffement : … » du journal (moyennes de puissance et de cadence sur 5 s)
BIAS_STEPS = {InputEvent.PLUS_SHORT: +1, InputEvent.MINUS_SHORT: -1, InputEvent.PLUS_LONG: +5, InputEvent.MINUS_LONG: -5}
WIND_FRAME_EVERY = 15    # champ `wind` 2 fois par seconde (contrat IPC révision 1.3)
ROAD_PART_MAX = 8          # lot AS11 (révision 1.20) : usagers de la route par partie de `vehicles` ou `riders`, une partie
                           # par trame (10 Hz pour un tour de 3 parties : véhicules, deux parties de cyclistes du décor)
ESCORT_GAP_M = traffic_mod.DRAFT_REF_GAP_M   # voiture d'équipe (lot GP4) : 3 m du pare-chocs à la roue avant (abri de référence d'AS6)
ESCORT_COLOR = 0           # teinte de la voiture d'équipe (indice des couleurs de la circulation)
TRAFFIC_SEED = 0         # graine de la circulation : celle de traffic_model.gd (lot AS6)
DEFAULT_THEME_JSON = Path(__file__).resolve().parents[3] / "engine" / "themes" / "default" / "theme.json"


CONTENT_COMMANDS = ("list_contents", "install_content")   # lot O25
CONTENT_PROGRESS_PERIOD_S = 1.0   # message `contents` pendant une installation, une fois par seconde au plus
COACH_COMMANDS = ("get_coach", "set_next_race", "clear_next_race", "set_watch_advice",
                  "clear_watch_advice")   # séance conseillée (lot CO3), réponse `coach`
# ligue.json : league_status (dans un fil) et league_new, un à la fois. Au niveau du module et non de la séance :
# un verrou ne se copie pas, et la matrice des boutons copie la séance (copy.deepcopy).
_LEAGUE_IO = threading.Lock()
PROFILE_COMMANDS = ("list_profiles", "select_profile", "create_profile", "rename_profile", "delete_profile",
                    "clear_trial_profile", "restore_profile",   # lots MJ7 et O33
                    "reset_profile_stats", "undo_profile_reset",   # lot RZ1 (révision 1.31)
                    "list_profile_backups", "restore_profile_backup")   # lot SV1 (copies du profil)
GARAGE_STATES = ("IDLE", "READY", "FINISHED", "ERROR")   # Garage accepté hors séance (contrat §370, lot GB1)
XP_RESULT_REPEATS = 10      # `xp_result` répété tant que la séance reste FINISHED (contrat 1.4, D7)
SURVIVOR_RETIRED_MPS = 15.0 / 3.6   # bot éliminé : il se range à 15 km/h (lot DS2)
SURVIVOR_RETIRED_DECEL = 1.0       # m/s² : freinage du bot éliminé
# Bout d'un parcours en ligne (banc rgp10d du 16 novembre, Grand Prix à 11 adversaires) : les bots qui y arrivent
# s'arrêtent en file, le k-ième (depuis 0) à k × END_GAP_M avant la fin, au lieu de s'empiler au même mètre.
END_GAP_M = draft_mod.BIKE_LENGTH_M + 0.3
# Nom des courses du Grand Prix au journal (lot CR1 : la Course est le Grand Prix sans objet)
_GP_TITLES = {"grandprix": "Grand Prix des objets", "race": "Course"}
GP_RUNOUT_M = 30.0   # Course (lot CR1) sur un parcours en ligne : la file de 12 coureurs (11 × END_GAP_M) tient après la ligne
SURVIVOR_OUT_LANE_M = 2.9         # m : écart à l'axe d'un bot éliminé, au bord de la chaussée (6 m ; `lane_m` borné à 3 m par le contrat)
TRACK_START_GAP_M = 2.0           # m : coureurs d'une même équipe en file au départ arrêté (lot VD6)
SURVIVOR_RETIRED_S = 10.0          # s : bot éliminé retiré de la séance
START_MODES = ("ride", "wtf", "survivor", "grandprix", "race", "track")   # `start.mode` (et `bots_preview.mode`)
MODE_OPTIONS = ("wtf", "grandprix")   # modes à options (`list_mode_options`, `set_mode_option`, lot GP2)
W_PRIME_ESTIMATE_WAIT_S = 3.0   # attente du W' estimé avant le premier hello_ack (lot R16)
XP_RESULT_PERIOD_S = 1.0
# Filet de la boucle (audit du 22 novembre, R3) : erreur d'un mode de jeu, séance terminée, core vivant.
MODE_FAIL_GAP_S = 1.0       # deux erreurs à moins d'une seconde : même suite (un seul message, une seule pile)
MODE_FAIL_LIMIT_S = 5.0     # suite d'erreurs hors séance plus longue : l'erreur remonte, le lanceur relance le core
MODE_FAILED_SAVED = "Le mode a rencontré une erreur, ta séance est enregistrée."
MODE_FAILED_TEXT = "Le mode a rencontré une erreur, le jeu continue."


class LoopStats:
    """Mesure de la boucle : durée du pas physique, retard de tick, charge CPU."""

    def __init__(self) -> None:
        self.step_ms: list[float] = []
        self.lag_ms: list[float] = []
        self._wall0 = time.monotonic()
        self._cpu0 = time.process_time()

    def add(self, step_s: float, lag_s: float) -> None:
        self.step_ms.append(step_s * 1000.0)
        self.lag_ms.append(lag_s * 1000.0)

    @staticmethod
    def _pct(values: list[float], q: float) -> float:
        if not values:
            return 0.0
        v = sorted(values)
        return v[min(int(q * len(v)), len(v) - 1)]

    def report(self) -> dict[str, float]:
        wall = max(time.monotonic() - self._wall0, 1e-9)
        out = {
            "step_p50_ms": self._pct(self.step_ms, 0.50),
            "step_p99_ms": self._pct(self.step_ms, 0.99),
            "step_max_ms": max(self.step_ms, default=0.0),
            "lag_p99_ms": self._pct(self.lag_ms, 0.99),
            "lag_max_ms": max(self.lag_ms, default=0.0),
            "cpu_pct": 100.0 * (time.process_time() - self._cpu0) / wall,
        }
        self.step_ms.clear()
        self.lag_ms.clear()
        self._wall0, self._cpu0 = time.monotonic(), time.process_time()
        return out


def rogue_balance() -> RogueBalance:
    """Équilibrage du Cyber-Rogue d'une run : table embarquée, ou surcharge facultative `~/OpenRide/rogue_balance.toml`
    posée dessus (lot R7 ; seul rogue_sim la lisait jusqu'au 4/12, recette `rogue_tunnels` du banc des menus). Sans
    fichier, la table embarquée elle-même (run et instantanés à l'identique). Surcharge illisible : table embarquée et
    avertissement, la run part quand même."""
    from .rogue import balance as rogue_balance_mod
    path = rogue_balance_mod.OVERRIDE_PATH
    if not path.is_file():
        return ROGUE_DEFAULT_BALANCE
    try:
        bal = load_balance(path, required=True)
    except (BalanceError, OSError) as exc:
        log.warning("Cyber-Rogue : surcharge de l'équilibrage ignorée : %s", exc)
        return ROGUE_DEFAULT_BALANCE
    log.info("Cyber-Rogue : surcharge de l'équilibrage lue (%s)", path)
    return bal


def build_sim_world(cfg: Config) -> Any:
    """Bluetooth simulé (`ble_sim.py`) si un pilote vaut « sim », sinon None.

    Lève `SimScenarioError` si le scénario (`drivers.sim_scenario`) est inconnu ou invalide.
    """
    d = cfg.drivers
    if "sim" not in (d.trainer, d.input, d.hr):
        return None
    from .sim_scenarios import build_world, load_scenario

    name = d.sim_scenario or "demo"
    world = build_world(load_scenario(name), name, trainer=d.trainer == "sim",
                        click=d.input == "sim", hr=d.hr == "sim")
    log.info("Bluetooth simulé, scénario « %s » (%d événement(s)).", name, len(world.events))
    return world


def build_driver(cfg: Config, sim: Any = None) -> Any:
    if cfg.drivers.trainer in ("ftms", "sim"):
        from .ftms_driver import FtmsDriver
        if cfg.drivers.trainer == "sim":
            # Vrai pilote, radio simulée. Le trainer simulé est cherché sous son propre nom : celui de
            # config.toml est souvent le nom du vrai trainer, écrit par l'appairage (lot N12), qui le cachait.
            trainer = replace(cfg.trainer, device_name=sim.trainer.name) if sim.trainer else cfg.trainer
            return FtmsDriver(trainer, cfg.bike, None, device_finder=sim.find_device,
                              client_factory=sim.client_factory)
        return FtmsDriver(cfg.trainer, cfg.bike, cfg.drivers.trainer_address or None)
    replay = None
    if cfg.drivers.mock_replay:
        from .replay import ReplayError, load_replay
        try:
            replay = load_replay(Path(cfg.drivers.mock_replay).expanduser())
            log.info("Rejeu chargé depuis %s (%d échantillons).", cfg.drivers.mock_replay, len(replay))
        except ReplayError as exc:
            log.error("Rejeu impossible (%s) : démarrage avec le simulateur ordinaire.", exc)
    return MockDriver(replay=replay)


def click_side_of(d: Any) -> Callable[[str], str | None]:
    """Côté d'un boîtier du Click d'après son adresse, pour le journal du lot Q6 : « + » à droite, « − » à
    gauche. None sans adresse configurée (premier boîtier vu inconnu d'avance)."""
    def side_of(address: str) -> str | None:
        addr = address.upper()
        if d.click_address:
            return "droit" if addr == d.click_address.upper() else "gauche"
        if d.click_minus_address:
            return "gauche" if addr == d.click_minus_address.upper() else "droit"
        if d.input == "sim":
            from .sim_scenarios import PLUS_ADDRESS
            return "droit" if addr == PLUS_ADDRESS else "gauche"
        return None
    return side_of


def build_inputs(cfg: Config, sim: Any = None) -> list[Any]:
    kind = cfg.drivers.input
    d = cfg.drivers
    # Réglages du lot Q6 (trace brute, boîtier muet, reprise), communs aux deux boîtiers.
    q6 = {"trace_raw": d.click_trace_raw, "mute_after_s": d.click_mute_after_s,
          "rehandshake_s": d.click_rehandshake_s, "repeat_gap_s": d.click_repeat_gap_s, "reset_locked": d.click_reset_locked, "side_of": click_side_of(d)}
    if kind == "sim":
        # Vrais fournisseurs du Click contre la paire simulée ; le clavier appuie sur le Click simulé.
        pair = ClickPair()
        return [ZwiftClickProvider(None, d.click_short_max_s, d.click_long_min_s, pair=pair,
                                   device_finder=sim.find_device, client_factory=sim.client_factory, **q6),
                ZwiftClickProvider(None, d.click_short_max_s, d.click_long_min_s, pair=pair,
                                   optional=True, device_finder=sim.find_device,
                                   client_factory=sim.client_factory, **q6),
                SimClickKeyboard(sim)]
    if kind == "click":
        # Deux fournisseurs pour la paire du Click récent (boîtiers « + » et « − », même nom) ;
        # le clavier reste actif en parallèle (contrat IPC §6).
        pair = ClickPair()
        return [ZwiftClickProvider(d.click_address or None, d.click_short_max_s, d.click_long_min_s,
                                   pair=pair, **q6),
                ZwiftClickProvider(d.click_minus_address or None, d.click_short_max_s,
                                   d.click_long_min_s, pair=pair, optional=True, **q6),
                KeyboardProvider()]
    if kind == "keyboard":
        return [KeyboardProvider()]
    return [NullProvider()]


def build_hr(cfg: Config, sim: Any = None) -> HeartRateProvider | None:
    d = cfg.drivers
    if d.hr == "ble":
        return HeartRateProvider(d.hr_address or None, d.hr_name)
    if d.hr == "sim":
        return HeartRateProvider(None, "", device_finder=sim.find_device,
                                 client_factory=sim.client_factory)
    return None


ROUTE_ID_RE = re.compile(r"^[^/\\.][^/\\]*$")   # un nom de dossier simple, comme les entraînements


def theme_section(theme: str, key: str, themes_dir: Path | None = None) -> dict | None:
    """Objet `key` du thème choisi (`[render] theme`), sinon du thème par défaut ; None s'il manque."""
    candidates = [(themes_dir or OPENRIDE_HOME / "Themes") / theme / "theme.json", DEFAULT_THEME_JSON]
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get(key), dict):
            return data[key]
    return None


def theme_wind(theme: str, themes_dir: Path | None = None) -> dict | None:
    """Objet `wind` du thème 1.2 choisi (`[render] theme`), sinon du thème par défaut ; None s'il manque."""
    return theme_section(theme, "wind", themes_dir)


class AutostartError(Exception):
    """Parcours ou entraînement demandé au lancement (`--route`, `--workout`) refusé."""


def escort_block(s: float, lane: draft_mod.Lane, kind: str | None,
                 blocks: list[tuple[draft_mod.Lane, float, float]]) -> float:
    """Voiture d'équipe (lot GP4) : le coureur remorqué et sa voiture comptent d'un seul bloc (gabarit de la
    voiture, du pare-chocs avant à la roue arrière), pour le placement (lot AS2) comme pour le freinage roue
    contre roue (lot PL1). Agrandit `lane` au gabarit du bloc (rendu par `escort_unblock`) et rend la position du
    milieu du bloc ; sans voiture (`kind` None), `s` tel quel."""
    if kind is None:
        return s
    car = traffic_mod.KINDS[kind]
    ahead = ESCORT_GAP_M + car["length"]
    blocks.append((lane, lane.length, lane.half_width))
    lane.length, lane.half_width = lane.length + ahead, max(car["half_width"], lane.half_width)
    return s + ahead * 0.5


def _closest_gap(d0: float, dd: float) -> float:
    """Plus petit écart |d0 + x·dd| pour x de 0 à 1 : écart le plus serré entre deux coureurs pendant l'horizon."""
    if d0 * (d0 + dd) <= 0.0:
        return 0.0
    return min(abs(d0), abs(d0 + dd))


def _footprints_meet(a: tuple[float, float, float, float], a_v: float, b: tuple[float, float, float, float],
                     b_v: float, look_s: float) -> bool:
    """Deux emprises (`CoreSession._footprint`) côte à côte en travers qui se touchent, à BLOCK_MIN_GAP_M près,
    maintenant ou d'ici `look_s` secondes à leurs vitesses."""
    if abs(a[2] - b[2]) >= a[3] + b[3]:
        return False
    return _closest_gap(b[0] - a[0], (b_v - a_v) * look_s) < a[1] + b[1] + draft_mod.BLOCK_MIN_GAP_M


def escort_unblock(blocks: list[tuple[draft_mod.Lane, float, float]]) -> None:
    """Rend aux coureurs remorqués le gabarit de leur vélo (après `escort_block`)."""
    for lane, bike_length, bike_half in blocks:
        lane.length, lane.half_width = bike_length, bike_half


TRACK_HEIGHT_OUT_MAX_M = 3.0   # hauteur sur la piste publiée au plus (`lane_m` de `state` : -3 à 3 m, lot VD4)

class CoreSession:
    def __init__(self, cfg: Config, driver: Any = None, inputs: list[Any] | None = None,
                 journal_dir: Path | None = None, routes_root: Path | None = None,
                 workouts_dir: Path = WORKOUTS_DIR, bots: list[Any] | None = None,
                 config_path: Path | None = None, records_path: Path | None = None,
                 powerups_path: Path | None = None, profile_path: Path | None = None,
                 wtf_path: Path | None = None, grandprix_path: Path | None = None) -> None:
        # Fichiers du joueur : ceux du profil en cours (série MJ, lot MJ1), sauf chemins donnés (tests).
        self.profile_ctx = profiles.current()
        self.cfg = cfg
        self.config_path = config_path   # écrit par pair_devices (lot N13) ; défaut ~/OpenRide/config.toml
        self.bots = list(bots) if bots else []
        self._cli_bots = self.bots   # ceux de la ligne de commande, remis quand `start` n'a pas de `bots`
        self._bot_ids_seen: set[str] = {b.id for b in self.bots}   # ids déjà pris (lot N18, `set_bots`)
        # Lot Y10 : tactique des bots à profil (`bot_tactics.MODE_TACTICS`) ; graine tirée à chaque départ
        # (fixée par les essais : `bots_race`), groupes et relais relus par `bot_tactics.update_field`
        self.bot_tactics_mode = "classic"
        self.bot_tactics_seed: int | None = None
        self._tactics_now = self.bot_tactics_mode   # ligne de la course en cours (lot AG1), posée par `_new_race`
        self._race_seed = 0   # graine de la séance en cours, tirée par `_new_race`
        # Lot RC1 : départ de la course (abscisse du cycliste) et prochain instantané `race_snapshot` (temps de séance)
        self._race_origin_m = 0.0
        self._next_snapshot = 0.0
        self._field = bot_tactics.Field()
        self.sim = build_sim_world(cfg)
        self.driver = driver if driver is not None else build_driver(cfg, self.sim)
        if hasattr(self.driver, "event_sink"):   # statuts du trainer et perte de frein au journal
            self.driver.event_sink = lambda line: self._rec.ftms(line) if self._rec else None
        self.inputs = inputs if inputs is not None else build_inputs(cfg, self.sim)
        self.hr = build_hr(cfg, self.sim)
        self.journal_dir = journal_dir if journal_dir is not None else self.profile_ctx.journal_dir
        self._coach_lock: asyncio.Lock | None = None   # séance conseillée : un calcul à la fois (lot CO5)
        self.routes_root = routes_root or routes_dir()
        self.workouts_dir = workouts_dir
        self.gearing = Gearing(cfg.gearing, cfg.trainer)
        self.progress_svc = self._build_progression(profile_path)   # série V (lot V11)
        # Paramètres sans bonus de la série T (lot T7), avec le cadre et les roues choisis (série V)
        self._base_params = self._equipped_params()
        self.physics = RiderPhysics(self._base_params)
        self._track: velodrome.TrackGeometry | None = None   # piste du parcours choisi (couche venue, lot VD3)
        self._build_wind()
        self._head_mps = 0.0          # vent de face au point s (physique à 50 Hz)
        self._cross_mps = 0.0         # vent de travers au point s, positif venant de droite (lot P34)
        self._wind_offset = 0.0       # supplément de pente dû au vent (feel = "grade")
        self._gravel_factor = 1.0     # roulement multiplié des routes non revêtues (lot U21)
        self._gravel_offset = 0.0     # supplément de pente du gravel avant la borne commune
        self._gravel_sent = 0.0       # part du gravel envoyée en SIM, après la borne commune
        self._gravel_stats = [0.0, 0.0, 0.0, 0]   # m non revêtus, m parcourus, somme des suppléments, pas SIM
        self._wind_pending = False    # trame `wind` décalée parce que la trame portait `devices`
        self._draft = 0.0             # abri lissé derrière un bot ou un véhicule (lot P3)
        self._draft_bot: str | None = None
        self._lane = self._rider_lane()   # écart à l'axe du cycliste (lot AS2)
        self.traffic: traffic_mod.Traffic | None = None   # circulation de la route (lot AS6)
        self.road_cyclists: road_cyclists_mod.RoadCyclists | None = None   # cyclistes du décor (lot AS7)
        self.road_space_counts: Counter[str] = Counter()   # lot AS11 : places corrigées par le registre de la chaussée
        self._road_queue: list[tuple[str, int, int, list[str]]] = []   # lot AS11 : parties des listes à envoyer
        self._surface_widths: dict[str, float] | None = None   # largeurs des chemins du thème (option gravel)
        self._world_src: tuple[Route, Path, dict] | None = None   # route, dossier et manifeste du .world choisi
        self._suction = 0.0           # aspiration d'un véhicule qui double (lot AS6)
        self._draft_used = 0.0        # abri de la physique au dernier pas : lissé + aspiration + baleine du WTF
        self._escorts: list[traffic_mod.Vehicle] = []   # voitures d'équipe du Grand Prix en cours (lot GP4)
        self._escort_shown: set[str] = set()            # coureurs dont la voiture est déjà devant eux (lot GP4)
        self._draft_w: int | None = None   # watts économisés à l'abri, à partir de 0,02 d'abri (lot AS5)
        self._bot_cda = {id(b): b.params.cda_m2 for b in self.bots if getattr(b, "params", None)}
        self.route: Route | None = None
        self._segments: tuple = ()               # couche segments du parcours (série T)
        self.race: ClassicRace | None = None      # mode classique de la séance (lot T7)
        self.records_path: Path = records_path or self.profile_ctx.records_path  # lot T5
        self.powerups_path: Path = powerups_path or powerups_mod.POWERUPS_FILE  # lot T6
        self.wtf_path: Path = wtf_path or wtf_rules.WTF_FILE   # règles du mode WTF (lot WTF2)
        self.wtf: WtfMode | None = None
        self.fil_rouge: FilRouge | None = None   # fil rouge de la séance libre (lot FIL1, réglage ride.fil_rouge)
        self.survivor: SurvivorRace | None = None   # mode « Dernier survivant » (lot DS2)
        self._survivor_out: dict[str, float] = {}   # bot éliminé → instant de l'élimination (il se range)
        self._end_queue: list[str] = []   # bots arrêtés au bout d'un parcours en ligne, dans l'ordre d'arrivée
        self._survivor_end_pending = False
        self.grandprix_path: Path = grandprix_path or gp_items.GRANDPRIX_FILE   # objets et valeurs (lot GP2)
        self.grandprix: GrandPrixMode | None = None   # mode « Grand Prix des objets » (lot GP2)
        self.track_event: track_mod.TrackEvent | None = None   # épreuve de piste en cours (lot VD6)
        self._mode_ctx = ModeContext(self)   # vue de la séance lue par les adaptateurs de mode (lot IM1)
        self._track_choice: tuple[str, dict] | None = None     # épreuve et réglages choisis au `start`
        self._bot_effort_now: Any = None   # course des bots de la séance (`bot_effort.Effort`, lot BT1)
        # Courbe du cycliste en % de sa FTP (lot PP6), calculée hors de la boucle au lancement, au changement de
        # profil et après chaque séance ; None : courbe type des bots.
        self._rider_curve: tuple[tuple[float, float], ...] | None = None
        self._elo_race: tuple[str, dict[str, str]] | None = None   # (mode, id du bot -> identité Elo), lot BOT-elo
        self._league_run: dict[str, Any] | None = None   # manche de la ligue d'hiver en cours (lot CH3)
        self._league_seen: date | None = None   # dernier jour vu par la saison (horloge qui recule, CH3)
        self._start_objective: str | None = None   # `start.objective` (course conseillée, lot GP-niv)
        self._effort_bots: list[Any] = []   # bots calibrés au départ, même retirés depuis (bilan, lot GP-niv)
        self._preview_prof: tuple[int, Any] | None = None   # relevé du parcours de `bots_preview` (id du parcours)
        self._track_plan: Any = None                            # consignes des bots de l'épreuve (lot VD7)
        self._race_field: bot_tactics.RaceField | None = None   # comportements de course (lot VD7)
        self._records_writable = True
        self.difficulty_pct: float = float(cfg.trainer.difficulty_pct)
        self.state = IpcState(session_state="IDLE", gears_total=self.gearing.n_gears,
                              gear=self.gearing.k, difficulty_pct=round(self.difficulty_pct))
        self.server = IpcServer(
            port_state=cfg.ipc.port_state, port_commands=cfg.ipc.port_commands,
            on_command=self._on_command, on_engine_lost=self._on_engine_lost,
            on_engine_returned=lambda: log.info("Engine connecté."),
            hello_config={"ftp_w": cfg.rider.ftp_w, "hr_max_bpm": cfg.rider.hr_max_bpm, "gears_total": self.gearing.n_gears,
                          "theme": cfg.render.theme, "chart": cfg.render.chart,
                          "difficulty_pct": round(self.difficulty_pct), "gravel": cfg.gravel.mode,
                          "biome": cfg.render.biome,
                          "track": track_mod.menu_options(),
                          "mode_routes": mode_routes_mod.hello_block(),   # lot GP13, révision 1.19
                          "free_route_tag": mode_routes_mod.FREE_TAG})   # lot GPL1, révision 1.24
        self._publish_progression()
        log.info("Difficulté du trainer : %d %%", round(self.difficulty_pct))
        log.info("Rampe de pente du trainer : +%.1f %%/s (montée), -%.1f %%/s (descente)",
                 cfg.trainer.grade_rate_up_pct_per_s, cfg.trainer.grade_rate_down_pct_per_s)
        self.stats = LoopStats()
        self.stop_event = asyncio.Event()
        # Revue S1-02 : FIT écrit dans un fil à part pendant `run` (la boucle à 50 Hz) ; hors de `run` (tests,
        # appels directs), écrit tout de suite par `_finish` comme avant.
        self.fit_exports = FitExporter()
        self.fit_in_background = False

        self._t_session = 0.0
        self._grade_sent = 0.0
        self._power_window: deque[tuple[float, float]] = deque()   # (temps de séance, W) des 3 dernières s
        self._rec: SessionRecorder | None = None
        self.dropout_marks = 0   # repères « décrochage » posés au Z long (§7.1, lot X47)
        self._device_up: dict[str, bool] = {}   # dernier état écrit au journal (lignes `device`)
        self._next_record = 0.0
        self._trainer_lost_since: float | None = None
        self._autoresume = False
        self._shift_pending = False
        self._workout: Workout | None = None     # entraînement choisi (select_workout)
        self._workout_id: str | None = None
        self._click_seen: dict[str, str] = {}   # boîtiers du Click vus, sans adresse configurée
        # Contrôleur ERG de la séance : entraînement en cours, ou ERG d'une session libre (lot O18).
        self.erg: ErgController | FreeErg | None = None
        self._ramp_watch: RampWatch | None = None   # fin de la rampe d'un test de FTP (lot O10)
        # Départ au pédalage (lot O36) : attente entre `start` et RUNNING, mode de jeu du départ demandé,
        # et parcours dont l'engine a dit le décor du départ prêt (`scene_ready`).
        self._start_gate: StartGate | None = None
        self._start_mode: str | None = None
        self._warmup_sums = [0.0, 0.0, 0.0]   # puissance × s, cadence × s, s depuis la dernière ligne « Échauffement : … »
        self._scene_route: str | None = None
        # Enchaînement de parcours en session libre (série PE, lot PE1b) : parcours roulés de la séance, mode du
        # départ ; pendant l'hyperespace, temps de séance du choix et parcours choisi déjà mis à la place de
        # l'ancien (lu dans un fil) : le cycliste attend alors à 0 m que l'engine dise son décor prêt.
        self._chain: chain_mod.ChainSession | None = None
        self._chain_mode: str | None = None
        self._chain_swapped = False
        self._chain_warp_t = 0.0
        self._ftp_result: FtpResult | None = None   # dernier test de FTP, pour `accept_ftp` (lot O12)
        self._plan_day: str | None = None           # séance du jour du dernier message `plans` (lot O12)
        self.plans_dir: Path | None = None          # dossiers des plans (défauts de plans.py ; tests)
        self.plan_state_path: Path | None = None
        self.activities_dir: Path | None = None
        self._frame_count = 0
        self._mode_fail_since: float | None = None   # filet de la boucle : première erreur de mode d'une suite
        self._mode_fail_last: float | None = None    # dernière erreur de mode
        self._mode_error: dict[str, Any] | None = None   # dernière erreur de mode (journal, bilan)
        self._polling_trainer = False   # vrai pendant `driver.poll` : ses erreurs ne passent pas par le filet
        self._last_devices: dict[str, Any] | None = None
        self._bg_tasks: set[asyncio.Task[Any]] = set()
        # Historique en calcul (lot HL1) : (dossier, FTP) et sa tâche ; une réouverture de l'écran s'y joint.
        self._history_inflight: tuple[tuple[str, float], asyncio.Future[Any]] | None = None
        self._contents = None   # contenus du menu (lot O25), créés à la première commande
        self.themes_dir = OPENRIDE_HOME / "Themes"   # thèmes installés, listés dans « Contenus » (lot O29)
        self.first_run = False  # premier lancement (`run --first-run`) : contenus de départ installés seuls
        # Appairage depuis le menu (lot N13) : dernière recherche et identification du « + » en cours.
        self._scan_items: list[dict[str, Any]] = []
        # Dossier personnel fouillé par list_route_imports (lot O23) ; l'import d'entraînements (N16)
        # est retiré depuis la révision 1.15 (12 novembre).
        self.import_home = Path.home()
        # Traces importées depuis le menu des parcours (lot O23), dans `gpx_dir` : chemins proposés par
        # list_route_imports (seuls acceptés par import_route) et import en cours ({} sans import).
        self._route_import_offer: set[str] = set()
        self._route_import: dict[str, Any] = {}
        self.route_compiler_cmd: list[str] | None = None   # préfixe du compilateur (essais)
        self._scanning = False
        self._identify: dict[str, Any] | None = None
        self.worldmenu: Any = None                 # WorldMenu du lot W11, créé à la première demande ; remplaçable (essais)
        self.gpx_dir: Path | None = None        # traces : balades, import du menu (défaut ~/OpenRide/GPX ; essais)
        # Mode Cyber-Rogue (lot R8) : run en cours ; `rogue_provider()` rend (table des châssis, statistiques,
        # vies) d'après la progression de la série V (lot R9) ; progression coupée : seul le châssis standard.
        self.rogue: rogue_mode.RogueMode | None = None
        self.rogue_provider: Callable[[], tuple] | None = self.progress_svc.rogue_progress
        self._rogue_dist = 0.0
        self.w_prime_estimate_j: float | None = None   # W' estimé des séances passées (lot R16), calculé dans run()
        self.mmp_cache_path: Path | None = None   # None : cache du profil de joueur en cours (série MJ)
        self._publish_rogue()
        # Profils de joueurs (série MJ, lot MJ7) : verrou du profil en cours (posé par `openride-core run`),
        # dossier des profils et fichier lu par le lanceur pour relancer le core sur le bon profil.
        self.profile_lock: profiles.ProfileLock | None = None
        self.profiles_base: Path | None = None   # None : ~/OpenRide/Profils
        self.active_profile_path: Path | None = None   # None : ~/OpenRide/.profil_actif
        self._last_create: tuple[int, Any] | None = None   # dernier create_profile traité (copies ignorées)
        self._last_reset_cmd: tuple[int, str, Any] | None = None   # dernière remise à zéro traitée (lot RZ1)
        self._publish_profile()
        self._resumed_journal: Path | None = None   # journal repris par `--resume`, jamais proposé (lot O34)
        self._publish_last_choices()

    # --- machine à états ---------------------------------------------------------------

    def _set_state(self, new: str, reason: str | None = None) -> None:
        old = self.state.session_state
        if new != old:
            self._clear_start_gate()   # tout changement d'état met fin à un départ en attente (lot O36)
        self.state.session_state, self.state.pause_reason = new, reason
        log.info("Séance : %s -> %s%s", old, new, f" ({reason})" if reason else "")
        now = time.time()
        if self._rec:
            if new == "PAUSED" and old == "RUNNING":
                self._rec.event("pause", now, reason or "user")
                self._journal_race_snapshot()   # lot RC1 : la course telle qu'elle est à la pause
            elif new == "RUNNING" and old == "PAUSED":
                self._rec.event("resume", now)
        if self.erg:
            self.erg.paused = new == "PAUSED"   # l'ERG suit la pause de la séance (Y), seule pause (§7.1)
            self._sync_erg_state()
        if getattr(self, "_ramp_watch", None) is not None and new == "PAUSED":
            self._ramp_watch.pause()   # rampe d'un test de FTP : délai de grâce à la reprise (revue RC13)
        if self.race and new == "PAUSED" and old == "RUNNING":
            self.race.pause(reason or "user")   # pause Y : passages annulés ; coupure subie : suspendus (T4)
        if new in ("READY", "FINISHED", "IDLE", "ERROR"):
            self.state.workout_done = None   # l'invite de fin d'entraînement ne vit que pendant la séance
            self.state.arrival = None        # issue de la séance (lot RT2) : seulement pendant la séance
            self._chain = None               # enchaînement (lot PE1b) : seulement pendant la séance
            self._chain_swapped = False
            self.state.chain = None
        if new in ("PAUSED", "READY", "FINISHED", "IDLE", "ERROR"):
            self._release_trainer()

    def _release_trainer(self) -> None:
        self._grade_sent = 0.0
        if self.rogue is not None:
            self.rogue.grade_sent = 0.0
        self._send_wind(0.0)   # vent FTMS remis à zéro en pause, au bilan et au menu (revue S2-02)
        self.driver.set_sim_grade(0.0)

    def _send_wind(self, wind_mps: float) -> None:
        """Champ vent de la commande 0x11 (`[wind] feel = "ftms"`) ; sans effet pour un pilote sans vent."""
        setter = getattr(self.driver, "set_wind", None)
        if setter:
            setter(wind_mps)

    def _on_command(self, name: str, args: dict, cmd_id: int) -> None:
        log.info("Commande %s %s (id=%d)", name, args, cmd_id)
        st = self.state.session_state
        if self._start_gate is not None and name in START_CANCEL_COMMANDS:
            # Y (pause) ou autre choix pendant l'attente du départ (lot O36) : retour à l'écran Prêt.
            self._cancel_start()
            if name in ("pause", "end_session"):
                return
        if name == "start_run":
            self._start_run(args if isinstance(args, dict) else {}, st)
        elif name == "rogue_resync":
            if self.rogue is not None:
                for msg in self.rogue.resync():
                    self.server.send_raw(msg)
        elif name == "select_route" and st in ("IDLE", "READY", "FINISHED", "ERROR"):
            self._drop_rogue()
            reset = getattr(self.driver, "reset_control", None)
            if reset:
                reset()   # sortie de ERROR : nouvelle prise de contrôle du trainer
            route_id = str(args.get("route_id") or "demo")
            self._select_route(route_id, previous=st)
            if self.state.session_state == "READY" and self.state.route_id == route_id:
                self._remember_route(route_id, cmd_id)
        elif name == "select_workout":
            # Accepté aussi après une séance (FINISHED, ERROR) : le menu choisit l'entraînement avant
            # le parcours, et le core reste en FINISHED jusqu'au select_route suivant.
            if st in ("IDLE", "READY", "FINISHED", "ERROR"):
                self._drop_rogue()
                self._select_workout(args.get("workout_id"))
                if self._workout_id is not None and not ftp_test_kind(self._workout_id):
                    self._remember("workout_id", self._workout_id, cmd_id)
            else:
                log.warning("Entraînement « %s » refusé : séance %s.", args.get("workout_id"), st)
                self.server.send_error("busy", "Choix de l'entraînement impossible pendant une séance.")
        elif name == "list_wtf_rules":
            self._send_wtf_rules()
        elif name == "set_wtf_rule":
            self._set_wtf_rule(args if isinstance(args, dict) else {})
        elif name == "bots_preview":   # révision 1.22 (lot GP-niv) : effort des bots avant le départ, en watts
            self._send_bots_preview(args if isinstance(args, dict) else {}, cmd_id)
        elif name == "list_mode_options":   # lot GP2 : options d'un mode (règles WTF, objets du Grand Prix)
            self._send_mode_options(args if isinstance(args, dict) else {})
        elif name == "set_mode_option":
            self._set_mode_option(args if isinstance(args, dict) else {})
        elif name == "start" and st == "READY":
            game_mode = (args if isinstance(args, dict) else {}).get("mode")
            if game_mode not in (None, *START_MODES):
                self.server.send_error("bad_args", "start : 'mode' vaut ride, wtf, survivor, grandprix, race ou track")
                return
            objective = (args if isinstance(args, dict) else {}).get("objective")
            if objective is not None and objective not in bot_effort.OBJECTIVES:
                self.server.send_error("bad_args", "start : 'objective' vaut " + ", ".join(bot_effort.OBJECTIVES))
                return
            self._start_objective = objective   # révision 1.22 (lot GP-niv) : course conseillée
            if game_mode == "wtf" and self._workout is not None:
                # Mode WTF : SIM seulement, comme la Course tactique (plan de la série WTF §1).
                self.server.send_error("bad_args", "Le mode WTF se joue sans entraînement ERG.")
                return
            self._league_run = None
            if (args if isinstance(args, dict) else {}).get("league"):
                # Manche de la ligue d'hiver (lot CH3, révision 1.30) : plateau des 11 rivaux de la saison.
                field = self._league_field(args, game_mode)
                if field is None:
                    return
                self._set_bots(field)
                if game_mode == "track":   # lot CH3b : élimination du vélodrome contre les 11 rivaux
                    self._track_choice = (league.TRACK_EVENT, league.track_settings())
                    self._track_places(league.TRACK_EVENT)
                else:
                    draft_mod.start_grid(self.bots, self.physics.s)
            elif game_mode == "survivor":
                # Dernier survivant (lot DS2) : SIM seulement, plateau composé par le core.
                field = self._survivor_field(args if isinstance(args, dict) else {})
                if field is None:
                    return
                self._set_bots(field)
                draft_mod.start_grid(self.bots, self.physics.s)   # grille de départ (lot AS2) : pas de bots empilés
            elif game_mode in ("grandprix", "race"):
                # Grand Prix des objets (lot GP2) et Course (lot CR1, la même course sans objet) : SIM seulement,
                # plateau composé par le core comme en DS.
                field = self._grandprix_field(args if isinstance(args, dict) else {}, game_mode)
                if field is None:
                    return
                self._set_bots(field)
                draft_mod.start_grid(self.bots, self.physics.s)
            elif game_mode == "track":
                # Épreuves de piste (lot VD6) : sur un vélodrome, plateau composé par le core.
                if not self._track_field(args if isinstance(args, dict) else {}):
                    return
            elif not self._choose_start_workout(args if isinstance(args, dict) else {}):
                return
            elif not self._choose_start_bots(args if isinstance(args, dict) else {}):
                return
            # une run a ses propres ennemis, le Dernier survivant compose son plateau : les bots de la séance
            # libre restent ceux du dernier choix
            if self.rogue is None and game_mode not in ("survivor", "grandprix", "race", "track"):
                self._remember("bots", (args if isinstance(args, dict) else {}).get("bots") or [], cmd_id)
            self._request_start(game_mode)
        elif name == "scene_ready":   # révision 1.5 (lot O36) : décor du départ prêt dans l'engine
            rid = (args if isinstance(args, dict) else {}).get("route_id")
            self._scene_route = str(rid) if rid not in (None, "") else None
        elif name == "skip_warmup":   # révision 1.33 : passe l'échauffement d'une course
            self._skip_warmup()
        elif name == "skip_block" and self._workout_erg() and st in ("RUNNING", "PAUSED"):
            self._skip_block()
        elif name == "set_ride_mode":
            self._set_ride_mode(args if isinstance(args, dict) else {}, st)
        elif name == "pause" and st == "RUNNING":
            self._set_state("PAUSED", "user")
        elif name == "u_turn":   # révision 1.9 (lot N17) : demi-tour depuis l'écran de pause
            self._u_turn(st)
        else:
            self._on_command_more(name, args, cmd_id, st)

    # --- départ au pédalage (lot O36, start_gate.py) -----------------------------------------

    def _request_start(self, game_mode: str | None) -> None:
        """`start` accepté : départ tout de suite (`[depart] mode = "immediat"`) ou attente en READY."""
        dep = self.cfg.depart
        gate = StartGate(float(dep.cadence_rpm), float(dep.duree_s), float(dep.attente_decor_s),
                         immediate=dep.mode == "immediat", warmup=self._warmup_for(game_mode))
        if gate.open:
            self._begin_session(game_mode)
            return
        self._start_gate, self._start_mode = gate, game_mode
        self._warmup_sums = [0.0, 0.0, 0.0]
        self.state.start_wait = gate.to_dict()
        log.info("Départ au pédalage : attente du décor, du trainer puis de %d s à %d tr/min.",
                 dep.duree_s, dep.cadence_rpm)

    def _warmup_for(self, game_mode: str | None) -> "warmup_mod.Warmup | None":
        """Échauffement d'une course (`warmup.py`, une règle pour tous les modes de course), None sinon."""
        minutes = int(self.cfg.depart.echauffement_min)
        race = True
        if game_mode == "track" and self._track_choice is not None:
            race = track_mod.EVENTS[self._track_choice[0]].race
        if not warmup_mod.needed(game_mode, minutes, race):
            return None
        return warmup_mod.Warmup(minutes, float(self.cfg.rider.ftp_w))

    def _skip_warmup(self) -> bool:
        """Z court ou `skip_warmup` pendant l'échauffement : départ au pédalage tout de suite."""
        gate = self._start_gate
        if gate is None or not gate.warming:
            return False
        gate.warmup.skip()
        log.info("Échauffement passé (%.0f s sur %.0f).", gate.warmup.elapsed_s, gate.warmup.total_s)
        return True

    def _clear_start_gate(self) -> None:
        gate = self._start_gate
        if gate is not None and gate.warmup is not None and gate.warmup.elapsed_s > 0.0:
            self.driver.set_sim_grade(0.0)   # fin de l'ERG de l'échauffement : la séance repart en SIM
            self._retake_trainer_control()
        self._start_gate = self._start_mode = None
        self.state.start_wait = None

    def _retake_trainer_control(self) -> None:
        """Fin de l'ERG de l'échauffement : nouvelle prise de contrôle (Request Control puis Start) avant la
        première pente. Manche du 5/12 : le trainer, passé de l'ERG à la pente sans elle, a accusé
        réception des pentes sans freiner pendant 31 s."""
        reset = getattr(self.driver, "reset_control", None)
        if callable(reset):
            reset()

    def _cancel_start(self) -> None:
        log.info("Départ annulé pendant l'attente (%s).", self._start_gate.phase if self._start_gate else "?")
        self._clear_start_gate()

    def _step_start_gate(self, dt: float, m: Any) -> None:
        """Un pas de l'attente du départ : mesures affichées, rien ne compte ; ouvre la séance au bon moment."""
        gate = self._start_gate
        assert gate is not None
        st = self.state
        st.power, st.cadence, st.hr = m.power_w, m.cadence_rpm, m.hr_bpm
        st.power_3s = round(m.power_w, 1)
        # Run Cyber-Rogue : `route_id` nul ; l'engine dessine la scène du mode pendant l'attente (préchauffage,
        # lot Y20, ~3 s sur le PC) et répond `scene_ready {"route_id": "rogue"}` : le pédalage ne compte qu'après.
        expected = ROGUE_SCENE_ID if self.rogue is not None else (None if st.route_id is None else str(st.route_id))
        scene = self.server.engine_connected and (expected is None or self._scene_route == expected)
        was = gate.phase
        opened = gate.update(dt, scene_ready=scene, trainer_connected=bool(m.connected),
                             cadence_rpm=m.cadence_rpm, power_w=m.power_w,
                             engine_connected=bool(self.server.engine_connected))
        if gate.phase != was:
            log.info("Départ : étape %s -> %s%s (%.1f s)", was, gate.phase,
                     " (décor non signalé par l'engine)" if gate.decor_timeout and was == "decor" else "",
                     gate.waited_s)
        if gate.phase == "echauffement":
            self.driver.set_target_power(gate.warmup.target_w)
            # Toutes les 5 s : cible, puissance et cadence moyennes des 5 dernières secondes, pour juger l'ERG de
            # l'échauffement au journal (5/12 ; moyenne et cadence en 6.0.1, lot B3 de l'audit de l'instrumentation).
            sums = self._warmup_sums
            sums[0] += m.power_w * dt
            sums[1] += (m.cadence_rpm or 0.0) * dt
            sums[2] += dt
            done_s = gate.warmup.elapsed_s
            if int(done_s // WARMUP_LOG_EVERY_S) != int((done_s - dt) // WARMUP_LOG_EVERY_S):
                span = sums[2] or 1.0
                log.info("Échauffement : %.0f s, cible %d W, puissance %.0f W, cadence %.0f tr/min (moyennes sur %.0f s)",
                         done_s, gate.warmup.target_w, sums[0] / span, sums[1] / span, sums[2])
                self._warmup_sums = [0.0, 0.0, 0.0]
        if was == "echauffement" and gate.phase != "echauffement":
            log.info("Échauffement %s (%.0f s).", "passé" if gate.warmup.skipped else "fini", gate.warmup.elapsed_s)
            self.driver.set_sim_grade(0.0)
            self._retake_trainer_control()
        if opened:
            mode = self._start_mode
            self._clear_start_gate()
            self._begin_session(mode)
        else:
            st.start_wait = gate.to_dict()

    def _begin_session(self, game_mode: str | None) -> None:
        """Départ effectif : journal, ERG, mode WTF ou Dernier survivant, segments et bots, puis RUNNING."""
        if self.cfg.wind.mode == "local":
            self._build_wind()   # lecture du lanceur arrivée depuis le choix du parcours (lot P33)
        self._race_origin_m, self._next_snapshot = self.physics.s, race_resume.SNAPSHOT_EVERY_S   # lot RC1
        self._open_journal()
        self._chain_mode = game_mode or "ride"
        self._chain = (chain_mod.ChainSession.begin(str(self.state.route_id), time.time())
                       if self.rogue is None and self.state.route_id else None)
        self._chain_swapped = False
        if self._workout:
            self.erg = ErgController(self._workout, self.cfg.rider.ftp_w)
            log.info("Entraînement « %s » démarré : %d blocs, %.0f s.", self._workout.name,
                     len(self._workout.blocks), self._workout.duration_s)
            self._watch_ramp()
            self._sync_erg_state()
        if game_mode == "wtf":
            self._start_wtf()
        self._start_fil_rouge(game_mode)
        # la Course (lot CR1) garde tout le mode classique (segments, maillots, bonus, tactique des bots)
        self._new_race(classic=self.wtf is None and game_mode not in ("survivor", "grandprix", "track"),
                       tactics=self._mode_tactics(game_mode), game_mode=game_mode)
        if game_mode == "survivor":
            self._start_survivor()
        if game_mode in ("grandprix", "race"):
            self._start_grandprix(game_mode)
        self._journal_bots("start")   # lot N18 : bots du départ, puis chaque changement de la pause
        if game_mode == "track":
            self._start_track()
        self._lane = self._rider_lane()   # réglage « Placement dans la roue » lu à chaque départ (lot AS2)
        if self._rec is not None and self._rec.failed:
            # Journal impossible à ouvrir (disque plein, dossier protégé) : jamais de séance sans journal ;
            # elle attend en pause, `resume` rouvre le journal ou refuse (revue de code du 22 novembre).
            log.error("Départ en pause : journal de la séance impossible à ouvrir.")
            self._set_state("PAUSED", "recording_failed")
            return
        self._set_state("RUNNING")
        if self._rec is not None and self._rec.failed:
            # Journal impossible à ouvrir au départ (revue du 22 novembre, S1-01) : l'erreur est partie en
            # `READY`, donc sans pause ; même règle qu'en cours de séance (contrat IPC §6), `resume` retente.
            self._set_state("PAUSED", "recording_failed")

    def _on_command_more(self, name: str, args: dict, cmd_id: int, st: str) -> None:
        """Suite de `_on_command` : séance en cours, réglages, listes et menus."""
        if name in ("chain_open", "chain_cancel", "chain_route"):   # lot PE1b : enchaîner un parcours
            self._chain_command(name, args if isinstance(args, dict) else {}, st)
        elif name == "resume" and st == "PAUSED":
            if self._rec and self._rec.failed and not self._rec.reopen():
                self.server.send_error("recording_failed",
                                       "Journal toujours impossible à écrire : séance en pause.")
                return
            self._trainer_lost_since = None
            self._set_state("RUNNING")
        elif name == "input_event":   # touches lues par l'engine (fenêtre active) : même effet que le Click
            try:
                self._handle_input(InputEvent(args.get("event", "")))
            except ValueError:
                log.warning("input_event inconnu : %s", args.get("event"))
        elif name == "end_session" and st in ("RUNNING", "PAUSED"):
            self._finish(bool(args.get("save", True)))
        elif name == "set_bots":   # lot N18 : bots changés sur l'écran de pause
            self._set_bots_paused(args if isinstance(args, dict) else {}, cmd_id)
        elif name == "set_difficulty":
            raw_pct = args.get("pct") if isinstance(args, dict) else None
            if raw_pct is None or isinstance(raw_pct, bool) or not isinstance(raw_pct, (int, float)) \
                    or not math.isfinite(raw_pct):
                self.server.send_error("bad_args", "set_difficulty attend un nombre 'pct'")
                return
            new_val = int(round(max(0, min(100, float(raw_pct)))))
            old_val = round(self.difficulty_pct)
            if new_val != old_val:
                log.info("Difficulté : %d %% -> %d %%", old_val, new_val)
            self.difficulty_pct = float(new_val)
            self.state.difficulty_pct = new_val
            if self.server.hello_config:
                self.server.hello_config["difficulty_pct"] = new_val
            self._save_difficulty(new_val)
        elif name == "list_routes":
            self._spawn(self._handle_list_routes(cmd_id))
        elif name == "list_workouts":
            self._spawn(self._handle_list_workouts(cmd_id))
        elif name == "world_search":
            self._spawn(self._handle_world_menu(name, args if isinstance(args, dict) else {}, cmd_id))
        elif name in ("scan_devices", "identify_click_plus", "pair_devices"):
            self._on_pairing_command(name, args, cmd_id)
        elif name == "list_settings":
            self._send_settings(cmd_id)
        elif name == "set_setting":
            self._set_setting(args, cmd_id)
        elif name in ("list_plans", "start_plan", "stop_plan", "create_plan"):
            self._on_plan_command(name, args if isinstance(args, dict) else {}, cmd_id)
        elif name == "accept_ftp":
            self._accept_ftp(args if isinstance(args, dict) else {}, cmd_id)
        elif name in ("create_workout", "create_workout_qwk"):
            self._on_workout_menu_command(name, args, cmd_id)
        elif name in RETIRED_IMPORT_COMMANDS:
            # Import d'entraînements retiré (révision 1.15, décision du propriétaire du 12 novembre) :
            # un engine plus ancien reçoit un refus lisible au lieu d'un silence.
            self.server.send_error("workout_invalid", "Import d'entraînement retiré : déposer le fichier "
                                   "dans ~/OpenRide/Workouts/.")
        elif name in ("list_route_imports", "import_route"):
            self._on_route_import_command(name, args if isinstance(args, dict) else {}, cmd_id)
        elif name in ("list_garage", "equip", "buy", "buy_life", "set_avatar"):
            self._on_garage_command(name, args if isinstance(args, dict) else {}, cmd_id)
        elif name in PROFILE_COMMANDS:
            self._on_profile_command(name, args if isinstance(args, dict) else {}, cmd_id)
        elif name == "recover_session":
            self._recover_session(args if isinstance(args, dict) else {}, cmd_id)
        elif name in ("list_history", "history_session"):
            self._spawn(self._send_history(name, args if isinstance(args, dict) else {}, cmd_id))
        elif name == "list_power_curve":
            self._spawn(self._send_power_curve(cmd_id))
        elif name in COACH_COMMANDS:
            self._spawn(self._send_coach(name, args if isinstance(args, dict) else {}, cmd_id))
        elif name in CONTENT_COMMANDS:
            self._on_content_command(name, args if isinstance(args, dict) else {}, cmd_id)
        elif name == "list_collection":
            self._spawn(self._send_collection(cmd_id))
        elif name == "collection_seen":
            self._handle_collection_seen(args, cmd_id)
        elif name in ("league_status", "league_new"):   # révision 1.30 (lot CH3) : ligue d'hiver
            self._on_league_command(name, cmd_id)
        elif name == "league_classic":   # lot CH5 : date de la classique
            with _LEAGUE_IO:
                self._league_classic(args if isinstance(args, dict) else {}, cmd_id)
        elif name == "league_pause":   # lot CH8 : mettre la saison en pause ou la reprendre
            with _LEAGUE_IO:
                self._league_pause(args if isinstance(args, dict) else {}, cmd_id)
        elif name == "create_diagnostic":
            self._on_create_diagnostic(args if isinstance(args, dict) else {}, cmd_id)
        elif name == "start_external_backup":   # lot J9-R6 : grosse sauvegarde depuis le menu
            self._on_start_external_backup(cmd_id)

    # --- fichier de diagnostic (lot DG1, contrat IPC révision 1.37) ----------------------------

    def _on_create_diagnostic(self, args: dict, cmd_id: int) -> None:
        """`create_diagnostic` : archive masquée écrite dans le dossier choisi, réponse `diagnostic`.
        Accepté à tout moment (lecture seule, écrite hors de la boucle) ; rien n'est envoyé."""
        from . import diagnostic

        dest = str(args.get("dest") or "openride")
        if dest not in diagnostic.DESTS:
            self.server.send_error("bad_args", f"Diagnostic : destination inconnue « {dest} ».")
            return
        try:
            entries = [(c.id or "", c.name) for c in profiles.list_contexts(self.profiles_base)]
        except (profiles.ProfileContextError, OSError):
            entries = []
        if self.profile_ctx.id:
            entries.append((self.profile_ctx.id, self.profile_ctx.name))
        kwargs = dict(home=self.import_home, devices=self._build_devices(), profile_entries=entries,
                      engine_version=str(args.get("engine_version") or "")[:40],
                      gpu=str(args.get("gpu") or "")[:80], session_state=self.state.session_state,
                      extra={"trainer_puissance_w": list(getattr(self.driver, "power_range", ()) or ())})

        def done(res: dict | None, reason: str = "") -> None:
            msg = {"type": "diagnostic", "v": 1, "request_cmd_id": cmd_id, "ok": res is not None, "dest": dest}
            if res is not None:
                msg.update(path=res["path"], size_kb=res["size_kb"], masked=res["masked"])
                log.info("Diagnostic écrit : %s (%d ko, %d valeurs masquées).", res["path"], res["size_kb"],
                         res["masked"])
            else:
                msg["reason"] = reason[:200]
                log.warning("Diagnostic refusé : %s", reason)
            self.server.send_raw(msg)

        def run() -> None:
            try:
                done(diagnostic.write(self.cfg, dest, **kwargs))
            except diagnostic.DiagnosticError as exc:
                done(None, str(exc))

        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (essais) : sur place
            run()
            return

        async def bg() -> None:
            try:
                res = await asyncio.to_thread(diagnostic.write, self.cfg, dest, **kwargs)
            except diagnostic.DiagnosticError as exc:
                done(None, str(exc))
            else:
                done(res)

        self._spawn(bg())

    # --- grosse sauvegarde sur disque externe depuis le menu (lot J9-R6) ------------------------

    def _on_start_external_backup(self, cmd_id: int) -> None:
        """`start_external_backup` : lance « Réinstaller OpenRide --sauvegarder » à part, puis relaie son état
        en mots par le message `external_backup` jusqu'au bilan. Refusée pendant une séance (données en
        cours d'écriture) et quand une sauvegarde tourne déjà ; la réponse dit pourquoi."""
        from . import external_backup

        def send(state: str, text: str) -> None:
            self.server.send_raw({"type": "external_backup", "v": 1, "request_cmd_id": cmd_id, "state": state,
                                  "text": text[:external_backup.TEXT_MAX]})

        if self.state.session_state in ("RUNNING", "PAUSED"):
            send("failed", "Pas pendant une séance : terminez-la, puis lancez la sauvegarde depuis le menu.")
            return
        job = getattr(self, "_external_backup", None)
        if job is not None and not job.finished:
            send("failed", "Une sauvegarde est déjà en cours : attendez son bilan.")
            return
        try:
            job = external_backup.start()
        except external_backup.ExternalBackupError as exc:
            send("failed", f"Sauvegarde impossible : {exc}")
            return
        self._external_backup = job
        log.info("Grosse sauvegarde sur disque externe lancée depuis le menu (pid %d).", job.process.pid)
        send(*job.last)

        async def follow() -> None:
            while not job.finished:
                await asyncio.sleep(1.0)
                now = job.poll()
                if now is not None:
                    send(*now)
            log.info("Grosse sauvegarde depuis le menu : %s (%s).", job.last[0], job.last[1][:120])

        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (essais) : pas de suivi
            return
        self._spawn(follow())

    # --- contenus installables depuis le menu (lot O25, contrat IPC révision 1.5) ---------------

    def _content_service(self):
        from .contents import ContentDirs, ContentService

        if self._contents is None:
            plans_dir = self.plans_dir if self.plans_dir is not None else PLANS_DIR
            self._contents = ContentService(ContentDirs(
                self.workouts_dir, plans_dir, self.routes_root, gpx=GPX_DIR, themes=self.themes_dir,
                home=self.import_home, themes_max_gb=self.cfg.render.theme_library_gb))
        return self._contents

    def _send_contents(self, cmd_id: int) -> None:
        svc = self._content_service()
        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (essais) : calcul sur place
            self.server.send_raw(svc.message(cmd_id))
            return

        async def send() -> None:
            self.server.send_raw(await asyncio.to_thread(svc.message, cmd_id))

        self._spawn(send())

    def _on_content_command(self, name: str, args: dict, cmd_id: int) -> None:
        from .contents import ContentError

        if name == "list_contents":
            self._send_contents(cmd_id)
            return
        if self.state.session_state in ("RUNNING", "PAUSED"):
            self.server.send_error("busy", "Contenus installables seulement hors séance (terminer d'abord).")
            return
        try:
            job = self._content_service().start(str(args.get("id") or ""))
        except ContentError as exc:
            self.server.send_error("content_invalid", f"Contenu refusé : {exc}")
            return
        log.info("Installation du contenu « %s ».", job.id)
        self._spawn(self._install_content(job, cmd_id))

    async def _install_content(self, job, cmd_id: int) -> None:
        """Installation dans un fil ; message `contents` au départ, chaque seconde puis à la fin."""
        svc = self._content_service()
        self.server.send_raw(svc.message(cmd_id))
        work = asyncio.create_task(asyncio.to_thread(svc.run, job))
        last = -1
        while not work.done():
            await asyncio.wait({work}, timeout=CONTENT_PROGRESS_PERIOD_S)
            if not work.done() and job.progress_pct != last:
                last = job.progress_pct
                self.server.send_raw(svc.message(cmd_id))
        await work
        log.info("Contenu « %s » : %s", job.id, job.message)
        if job.failed:
            self.server.send_error("content_failed", job.message)
        self.server.send_raw(await asyncio.to_thread(svc.message, cmd_id))

    # --- profils de joueurs (série MJ, lot MJ7, contrat IPC révision 1.5) ------------------------

    def _profile_block(self) -> dict[str, Any] | None:
        """`hello_ack.config.profile` : profil en cours et nombre de profils joueur ; None sans profil."""
        ctx = self.profile_ctx
        if ctx.id is None:
            return None
        count = sum(not c.is_trial for c in profiles.list_contexts(self.profiles_base))
        return {"id": ctx.id, "name": ctx.name or ctx.id, "type": ctx.type, "count": count}

    def _publish_profile(self) -> None:
        block = self._profile_block()
        if block is None:
            self.server.hello_config.pop("profile", None)
        else:
            self.server.hello_config["profile"] = block

    def _profiles_message(self, cmd_id: int) -> dict[str, Any]:
        """Message `profiles` : profils joueur triés par nom, le profil d'essai seulement s'il est en cours."""
        from .garage import profile_summary

        workouts = workout_duration_finder(self.workouts_dir)
        items = [profile_summary(c, workouts) for c in profiles.list_contexts(self.profiles_base)
                 if not c.is_trial or c.id == self.profile_ctx.id][:profiles.MAX_PROFILES]
        trash = profiles.trash_entries(self.profiles_base)[:profiles.TRASH_SHOWN]   # lot O33
        resets = profiles.reset_entries(self.profile_ctx, self.profiles_base)[:profiles.RESETS_SHOWN]   # lot RZ1
        return {"type": "profiles", "v": 1, "request_cmd_id": cmd_id, "active": self.profile_ctx.id, "items": items,
                "trash": trash, "resets": resets}

    def _send_profiles(self, cmd_id: int) -> None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (essais) : calcul sur place
            self.server.send_raw(self._profiles_message(cmd_id))
            return

        async def send() -> None:
            self.server.send_raw(await asyncio.to_thread(self._profiles_message, cmd_id))

        self._spawn(send())

    def _on_profile_command(self, name: str, args: dict, cmd_id: int) -> None:
        if name == "list_profiles":
            self._send_profiles(cmd_id)
            return
        if name == "list_profile_backups":   # lot SV1 : lecture seule, aussi pendant une séance
            self._send_backups(cmd_id)
            return
        if self.state.session_state not in ("IDLE", "READY", "FINISHED", "ERROR"):
            self.server.send_error("busy", "Profils modifiables seulement hors séance (terminer d'abord).")
            return
        base = self.profiles_base
        try:
            if name == "select_profile":
                self._select_profile(profiles.ProfileContext.for_id(profiles.check_id(str(args.get("id") or "")), base),
                                     cmd_id)
            elif name == "create_profile":
                if self._last_create == (cmd_id, args.get("name")):
                    self._send_profiles(cmd_id)   # copie d'une commande déjà traitée : pas de second profil
                    return
                ctx = profiles.create(args.get("name"), base)
                self._last_create = (cmd_id, args.get("name"))
                log.info("Profil créé : %s (%s).", ctx.name, ctx.id)
                self._select_profile(ctx, cmd_id)
                self._send_profiles(cmd_id)
            elif name == "rename_profile":
                ctx = profiles.rename(args.get("id"), args.get("name"), base)
                log.info("Profil renommé : %s → %s.", ctx.id, ctx.name)
                if ctx.id == self.profile_ctx.id:
                    self.profile_ctx = ctx
                    self._publish_profile()
                self._send_profiles(cmd_id)
            elif name == "delete_profile":
                dest = profiles.delete(args.get("id"), self.profile_ctx.id, base)
                log.info("Profil mis à la corbeille : %s.", dest)
                self._publish_profile()
                self._send_profiles(cmd_id)
            elif name == "restore_profile":
                ctx = profiles.restore(args.get("id"), base)
                log.info("Profil restauré depuis la corbeille : %s (%s).", ctx.name, ctx.id)
                self._publish_profile()
                self._send_profiles(cmd_id)
            elif name in ("reset_profile_stats", "undo_profile_reset"):
                self._reset_stats(name, args, cmd_id)
            elif name == "restore_profile_backup":
                self._restore_backup(args, cmd_id)
            else:
                self._clear_trial(cmd_id)
        except profiles.ProfileNameError as exc:
            log.warning("Profil : %s refusé : %s", name, exc)
            self.server.send_error("name_invalid", str(exc))
        except (profiles.ProfileContextError, OSError) as exc:
            log.warning("Profil : %s refusé : %s", name, exc)
            self.server.send_error("profile_invalid", str(exc))

    def _reset_stats(self, name: str, args: dict, cmd_id: int) -> None:
        """`reset_profile_stats` et `undo_profile_reset` (lot RZ1) : profil en cours seulement (son verrou
        est tenu par cette séance) ; sauvegarde horodatée avant tout déplacement, puis profil rechargé
        (progression, records, Elo, plan) et `hello_ack` complet, comme après `clear_trial_profile`."""
        key = (cmd_id, name, args.get("id"))
        if self._last_reset_cmd == key:   # copie d'une commande déjà traitée : pas de seconde remise
            self._send_profiles(cmd_id)
            return
        ctx = self.profile_ctx
        if args.get("confirmed") is not True:   # confirmation exigée par le core aussi, pas seulement à l'écran
            self.server.send_error("bad_args", f"{name} : confirmation absente (\"confirmed\": true)")
            return
        if name == "reset_profile_stats":
            if ctx.id is not None and not ctx.is_trial and ctx.root.is_dir():
                profile_backups.create(ctx, "remise-a-zero", self.profiles_base)   # lot SV1 : copie complète avant
            dest, moved = profiles.reset_stats(ctx, self.profiles_base)
            log.info("Statistiques du profil %s remises à zéro : %s mis de côté dans %s.", ctx.id,
                     ", ".join(moved), dest)
        else:
            back, saved = profiles.undo_reset(ctx, args.get("id"), self.profiles_base)
            log.info("Remise à zéro annulée pour %s : %s remis%s.", ctx.id, ", ".join(back) or "rien",
                     f" ; statistiques d'aujourd'hui mises de côté dans {saved}" if saved else "")
        self._last_reset_cmd = key
        ctx = profiles.ProfileContext.for_id(ctx.id, self.profiles_base)   # nouvelle date de départ des statistiques
        self._select_profile(ctx, cmd_id, reload=True)
        self._send_profiles(cmd_id)

    def _backups_message(self, cmd_id: int) -> dict:
        rows = profile_backups.entries(self.profile_ctx, self.profiles_base)[:profile_backups.SHOWN]
        return {"type": "profile_backups", "v": 1, "request_cmd_id": cmd_id, "profile": self.profile_ctx.id,
                "items": rows}

    def _send_backups(self, cmd_id: int) -> None:
        """Message `profile_backups` (lot SV1) : copies du profil en cours, lues dans un fil (disque)."""
        async def send() -> None:
            self.server.send_raw(await asyncio.to_thread(self._backups_message, cmd_id))

        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (tests synchrones)
            self.server.send_raw(self._backups_message(cmd_id))
            return
        self._spawn(send())

    def _restore_backup(self, args: dict, cmd_id: int) -> None:
        """`restore_profile_backup {id}` (lot SV1) : profil en cours seulement (son verrou est tenu par cette
        séance), hors séance ; état actuel copié avant, puis profil rechargé comme après une remise à zéro."""
        key = (cmd_id, "restore_profile_backup", args.get("id"))
        if self._last_reset_cmd == key:   # copie d'une commande déjà traitée : pas de seconde restauration
            self._send_backups(cmd_id)
            return
        if args.get("confirmed") is not True:   # confirmation exigée par le core aussi (comme RZ1)
            self.server.send_error("bad_args", "restore_profile_backup : confirmation absente (\"confirmed\": true)")
            return
        ctx = self.profile_ctx
        saved = profile_backups.restore(ctx, args.get("id"), self.profiles_base)
        log.info("Profil %s restauré depuis la copie %s (état d'avant : %s).", ctx.id, args.get("id"), saved)
        self._last_reset_cmd = key
        ctx = profiles.ProfileContext.for_id(ctx.id, self.profiles_base)   # description et dates de la copie
        self._select_profile(ctx, cmd_id, reload=True)
        self._send_profiles(cmd_id)
        self._send_backups(cmd_id)

    def _clear_trial(self, cmd_id: int) -> None:
        """`clear_trial_profile` (lot O33) : vide le profil d'essai comme `openride-core profil essai --vider` ;
        en cours, il est rechargé (progression, records, plan à zéro) et un `hello_ack` complet suit."""
        trial = profiles.ProfileContext.for_id(profiles.TRIAL_ID, self.profiles_base)
        if trial.id == self.profile_ctx.id:
            removed = profiles.clear(trial)   # verrou déjà tenu par cette séance
            self._select_profile(trial, cmd_id, reload=True)
        elif not trial.root.is_dir():
            removed = []
        else:
            with profiles.ProfileLock(trial):   # pas pendant une séance d'essai d'un autre OpenRide
                removed = profiles.clear(trial)
        log.info("Profil d'essai vidé : %s.", ", ".join(removed) or "déjà vide")
        self._send_profiles(cmd_id)

    def _rebind_trainer_cfg(self, old_trainer: Any, cfg: Any) -> None:
        """Redonne au pilote et aux braquets la configuration du nouveau profil (revue S1-05b) :
        sans cela, « Pilotage du trainer » et les réglages `[trainer]` gardaient l'ancien objet
        jusqu'au relancement. Le pilote du Bluetooth simulé garde son nom d'appareil."""
        drv_cfg = getattr(self.driver, "cfg", None)
        if drv_cfg is old_trainer:
            self.driver.cfg = cfg.trainer
        elif isinstance(drv_cfg, type(cfg.trainer)):
            self.driver.cfg = replace(cfg.trainer, device_name=drv_cfg.device_name)
        k = self.gearing.k
        self.gearing = Gearing(cfg.gearing, cfg.trainer)
        self.gearing.k = min(max(k, 1), self.gearing.n_gears)
        self.state.gears_total = self.gearing.n_gears
        self.server.hello_config["gears_total"] = self.gearing.n_gears

    def _select_profile(self, ctx: profiles.ProfileContext, cmd_id: int, reload: bool = False) -> None:
        """Change de profil sans relancer : configuration effective, progression, records, plan et
        dossier des séances rechargés ; liaison du trainer et du Click gardée ; `hello_ack` complet,
        puis `settings` et `progression`. Lève `ProfileContextError` (rien n'a changé)."""
        from . import config as config_mod

        old_ctx, old_lock = self.profile_ctx, self.profile_lock
        same = ctx.id == old_ctx.id
        if same and not reload:
            self._send_profile_reload(cmd_id)
            return
        lock = old_lock if same else profiles.ProfileLock(ctx)
        if not same:
            lock.acquire()   # profil déjà utilisé par une autre séance : ProfileContextError
        profiles.activate(ctx)
        try:
            profiles.ensure_description(ctx)
            cfg = config_mod.load(self.config_path)
        except (config_mod.ConfigError, OSError) as exc:
            profiles.activate(old_ctx)
            if not same:
                lock.release()
            raise profiles.ProfileContextError(f"profil « {ctx.label} » illisible : {exc}") from None
        if old_lock is not None and not same:
            old_lock.release()
        self.profile_lock = lock
        self.profile_ctx = ctx
        old_hr = (self.cfg.drivers.hr, self.cfg.drivers.hr_address)
        self._rebind_trainer_cfg(self.cfg.trainer, cfg)
        self.cfg = cfg
        self.journal_dir = ctx.journal_dir
        self.records_path = ctx.records_path
        self._league_seen = None   # jour vu par la saison du profil précédent (revue F1-15)
        self.progress_svc = self._build_progression(None)
        self.rogue_provider = self.progress_svc.rogue_progress
        self._base_params = self._equipped_params()
        self.physics.p = self._base_params
        self._build_wind()
        self.gearing.k = min(max(cfg.gearing.start_gear, 1), self.gearing.n_gears)
        self.state.gear = self.gearing.k
        self.difficulty_pct = float(cfg.trainer.difficulty_pct)
        self.state.difficulty_pct = round(self.difficulty_pct)
        if (cfg.drivers.hr, cfg.drivers.hr_address) != old_hr:
            self._swap_hr()
        self.server.hello_config.update(ftp_w=cfg.rider.ftp_w, hr_max_bpm=cfg.rider.hr_max_bpm, theme=cfg.render.theme,
                                        chart=cfg.render.chart, difficulty_pct=round(self.difficulty_pct))
        self._publish_progression()
        self.w_prime_estimate_j = None
        self._rider_curve = None
        self._publish_rogue()
        self._note_profile()
        log.info("Profil de joueur : %s (%s)%s.", ctx.id, ctx.root, " — PROFIL D'ESSAI" if ctx.is_trial else "")
        self._send_profile_reload(cmd_id)
        self._preselect_last_route()
        try:
            asyncio.get_running_loop()
            self._spawn(self._publish_w_prime_estimate())   # W' du nouveau profil, au hello_ack suivant
            self._spawn(self._refresh_rider_curve())       # courbe du nouveau profil pour les bots (lot PP6)
        except RuntimeError:
            pass

    def _send_profile_reload(self, cmd_id: int) -> None:
        self._publish_profile()
        self._publish_interrupted()
        self._publish_last_choices()
        self.server.send_hello_ack(self.server.hello_config)
        self._send_settings(cmd_id)
        if self.progress_svc.enabled and self.progress_svc.progression_dict() is not None:
            self.server.send_raw(self.progress_svc.progression_message(cmd_id))

    # --- séance interrompue d'un lancement précédent (lot O34, contrat IPC révision 1.5) -------------

    def _publish_interrupted(self) -> None:
        """`hello_ack.config.interrupted` : séances interrompues du profil sans FIT (absent s'il n'y en a pas)."""
        items = interrupted_sessions(self.journal_dir, skip=self._resumed_journal)
        if items:
            self.server.hello_config["interrupted"] = items
        else:
            self.server.hello_config.pop("interrupted", None)

    def _recover_session(self, args: dict, cmd_id: int) -> None:
        """`recover_session` : enregistre (FIT) ou non une séance interrompue, puis la retire de la liste ;
        réponse `interrupted`. Hors séance seulement, comme les profils."""
        if self.state.session_state not in ("IDLE", "READY", "FINISHED", "ERROR"):
            self.server.send_error("busy", "Séance interrompue : à traiter hors séance.")
            return
        offered = {it["id"]: it for it in self.server.hello_config.get("interrupted", [])}
        sid, save, resume = args.get("id"), args.get("save"), args.get("resume") is True
        if sid not in offered or not (isinstance(save, bool) or resume):
            self.server.send_error("bad_args", "recover_session : 'id' d'une séance proposée et 'save' booléen ou 'resume'")
            return
        if resume:
            self._resume_interrupted(sid, offered[sid], cmd_id)
            return
        try:
            fit = close_interrupted(self.journal_dir / sid, save)
        except ResumeError as exc:
            self.server.send_error("bad_args", str(exc))
            return
        except (OSError, ValueError) as exc:
            log.error("Séance interrompue %s non enregistrée : %s", sid, exc)
            self.server.send_error("recording_failed", f"Séance non enregistrée : {exc}")
            return
        log.info("Séance interrompue %s %s.", sid, f"enregistrée : {fit}" if fit else "terminée sans FIT")
        self._publish_interrupted()
        self.server.send_raw({"type": "interrupted", "v": 1, "request_cmd_id": cmd_id, "id": sid, "saved": fit is not None,
                              "fit_path": str(fit) if fit else None,
                              "items": self.server.hello_config.get("interrupted", [])})

    def _resume_interrupted(self, sid: str, item: dict, cmd_id: int) -> None:
        """`recover_session` avec `resume` (lot RC3) : reprend la séance (la course entière, lot RC1) comme après un
        plantage du core, en `PAUSED` / `core_restarted` ; réponse `interrupted` avec `resumed`."""
        if not item.get("resumable"):
            self.server.send_error("bad_args", "Cette séance ne peut plus être reprise : enregistre-la ou laisse-la.")
            return
        path = self.journal_dir / sid
        try:
            self.resume_session(path)
        except ResumeError as exc:
            log.error("Séance interrompue %s non reprise : %s", sid, exc)
            self._rec = None
            self._set_state("IDLE")
            self.server.send_error("bad_args", f"Séance non reprise : {exc}")
            return
        self._resumed_journal = path
        log.info("Séance interrompue %s reprise depuis le menu.", sid)
        self._publish_interrupted()
        self.server.send_raw({"type": "interrupted", "v": 1, "request_cmd_id": cmd_id, "id": sid, "saved": False,
                              "fit_path": None, "resumed": True,
                              "items": self.server.hello_config.get("interrupted", [])})

    # --- derniers choix du menu, par profil (lot O32) ---------------------------------------------

    def _publish_last_choices(self) -> None:
        """`hello_ack.config.last_choices` : choix gardés du profil en cours ; absent sans profil, comme `profile`."""
        ctx = self.profile_ctx
        if ctx.id is None:
            self.server.hello_config.pop("last_choices", None)
        else:
            self.server.hello_config["last_choices"] = last_choices.load(last_choices.path_for(ctx.root))

    def _remember(self, key: str, value: Any, cmd_id: int) -> None:
        """Note un choix fait au menu (commande de l'engine) et accepté ; pas les commandes de la ligne de
        commande (`cmd_id` 0) ; rien sans profil ni pour les essais simulés sans configuration, comme
        `[profils] dernier`."""
        if cmd_id <= 0 or self.profile_ctx.id is None or (self.sim is not None and self.config_path is None):
            return
        try:
            choices = last_choices.remember(last_choices.path_for(self.profile_ctx.root), key, value)
        except OSError as exc:
            log.warning("Dernier choix non enregistré (%s) : %s", key, exc)
            return
        self.server.hello_config["last_choices"] = choices

    def _remember_route(self, route_id: str, cmd_id: int) -> None:
        """Parcours choisi au menu (lot GP13) : retenu dans chaque liste où il est. Libre (dont un parcours de mode
        étiqueté `libre`, lot GPL1) : dernier parcours libre, rechargé au démarrage ; d'un mode à parcours propres
        (Vélodrome, Grand Prix, `mode_routes.py`) : dernier parcours de ce mode."""
        src = getattr(self, "_world_src", None)
        manifest, kind = (src[2], src[0].type) if src is not None else (None, None)
        mode = mode_routes_mod.mode_of(manifest, kind)
        if mode is None or mode_routes_mod.is_free(manifest, kind):
            self._remember("route_id", route_id, cmd_id)
        if mode is None:
            return
        if cmd_id <= 0 or self.profile_ctx.id is None or (self.sim is not None and self.config_path is None):
            return
        try:
            choices = last_choices.remember_mode_route(last_choices.path_for(self.profile_ctx.root), mode, route_id)
        except OSError as exc:
            log.warning("Dernier parcours du mode %s non enregistré : %s", mode, exc)
            return
        self.server.hello_config["last_choices"] = choices

    def _preselect_last_route(self) -> None:
        """Hors séance, recharge le dernier parcours du profil s'il existe encore ; sinon rien."""
        route_id = self.server.hello_config.get("last_choices", {}).get("route_id")
        st = self.state.session_state
        if not route_id or st not in ("IDLE", "READY") or route_id == self.state.route_id:
            return
        if route_id != "demo" and not find_world(route_id, self.routes_root).is_dir():
            log.info("Dernier parcours « %s » introuvable : aucun parcours choisi.", route_id)
            return
        log.info("Dernier parcours du profil : %s.", route_id)
        self._select_route(route_id, previous=st)

    def _note_profile(self) -> None:
        """`.profil_actif` pour le lanceur ; `[profils] dernier` pour un profil de joueur seulement."""
        from . import config as config_mod
        from . import config_edit

        ctx = self.profile_ctx
        try:
            profiles.write_active(ctx, self.active_profile_path)
        except OSError as exc:
            log.warning("Profil en cours non noté : %s", exc)
        if ctx.id is None or ctx.is_trial or (self.sim is not None and self.config_path is None):
            return
        try:
            config_edit.update_config(self.config_path or config_mod.DEFAULT_CONFIG_PATH, [("profils", "dernier", ctx.id)])
        except config_edit.ConfigEditError as exc:
            log.warning("Dernier profil non enregistré : %s", exc)

    def _swap_hr(self) -> None:
        """Ceinture cardio du nouveau profil : l'ancienne s'arrête, la nouvelle est recherchée."""
        if self.hr is not None and hasattr(self.hr, "stop"):
            self.hr.stop()
        self.hr = build_hr(self.cfg, self.sim)
        if self.hr is not None and hasattr(self.hr, "run"):
            try:
                asyncio.get_running_loop()
                self._spawn(self.hr.run())
            except RuntimeError:
                pass
        log.info("Ceinture cardio : %s.", self.cfg.drivers.hr if self.hr is not None else "aucune")

    # --- progression, Garage et bilan d'expérience (série V, lot V11, contrat IPC révision 1.4) ----

    def _build_progression(self, profile_path: Path | None) -> ProgressionService:
        return ProgressionService(self.cfg, self.journal_dir, workout_duration_finder(self.workouts_dir),
                                  profile_path or self.profile_ctx.profile_path, self.profile_ctx.table_path)

    def _equipped_params(self) -> PhysicsParams:
        """Paramètres physiques de la séance : `config.toml` et équipement choisi (cadre, roues)."""
        return self.progress_svc.physics_params(PhysicsParams.from_config(self.cfg))

    def _publish_progression(self) -> None:
        """`hello_ack.config.progression` d'après l'état courant (retiré si la progression est coupée)."""
        config = self.server.hello_config
        progression = self.progress_svc.progression_dict()
        if progression is None:
            config.pop("progression", None)
        else:
            config["progression"] = progression

    def _on_garage_command(self, name: str, args: dict, cmd_id: int) -> None:
        svc = self.progress_svc
        # Séance finie (FINISHED, ERROR) : hors séance aussi (lot GB1). Le message `progression` envoyé avec le bilan
        # fait redemander le catalogue par l'engine pendant que le core reste FINISHED ; le refus `busy` s'affichait
        # au bilan (« Erreur du core [busy] garage ») et le bouton « Garage » du bilan ne marchait pas.
        if self.state.session_state not in GARAGE_STATES:
            self.server.send_error("busy", "Garage impossible pendant une séance (terminer d'abord).")
            return
        if not svc.enabled:
            self.server.send_error("bad_args", "Progression coupée ([progression] enabled = false).")
            return
        if name == "list_garage":
            for m in svc.garage_messages(cmd_id):
                self.server.send_raw(m)
            return
        try:
            if name == "equip":
                svc.equip(args.get("slot"), args.get("item_id"))
            elif name == "buy":
                svc.buy(args.get("item_id"))
            elif name == "buy_life":
                svc.buy_life()
            else:
                svc.set_avatar(args.get("avatar"))
        except GarageError as exc:
            log.warning("Garage : %s refusé (%s) : %s", name, exc.code, exc)
            self.server.send_error(exc.code, str(exc))
            return
        log.info("Garage : %s %s", name, {k: v for k, v in args.items() if k != "avatar"})
        self._base_params = self._equipped_params()   # le cadre et les roues valent pour la séance suivante
        self.physics.p = self._base_params
        self._publish_progression()
        if name == "buy_life":
            self._publish_rogue()   # vies en réserve du menu de départ à la prochaine connexion de l'engine
        self.server.send_raw(svc.progression_message(cmd_id))

    def _after_session(self, journal: str, records: list[dict] | None) -> None:
        """Bilan d'expérience de la séance qui vient de finir : calcul hors de la boucle, puis envoi."""
        if not self.progress_svc.enabled:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (essais) : bilan envoyé une fois
            msg = self._build_xp_result(journal, records)
            self.server.send_raw(msg)
            self._send_progression_after_session()
            return
        self._spawn(self._send_xp_result(journal, records))

    def _build_xp_result(self, journal: str, records: list[dict] | None) -> dict[str, Any]:
        svc = self.progress_svc
        old = svc.refresh()
        msg = svc.xp_result(journal, old, records, PhysicsParams.from_config(self.cfg))
        self._publish_progression()
        self._publish_rogue()   # châssis débloqués, vies et dernière run pour la prochaine connexion de l'engine
        return msg

    def _send_progression_after_session(self) -> None:
        """Message `progression` (sans demande, `request_cmd_id` 0) après le bilan d'une séance (revue de code
        E10-08) : pièces gagnées et vies du Cyber-Rogue consommées. Sans lui, l'engine gardait jusqu'au
        lancement suivant le solde et la réserve de vies d'avant la run (« Vies : 3 / 3 · Réserve pleine »),
        et la vie perdue ne pouvait pas être rachetée. Même message qu'après un achat au Garage."""
        try:
            if self.progress_svc.progression_dict() is not None:
                self.server.send_raw(self.progress_svc.progression_message(0))
        except Exception:
            log.exception("Progression après la séance non envoyée")

    async def _send_xp_result(self, journal: str, records: list[dict] | None) -> None:
        """`xp_result` à la fin de la séance, répété chaque seconde tant qu'elle reste `FINISHED`."""
        try:
            msg = await asyncio.to_thread(self._build_xp_result, journal, records)
            prog_sent = False
            for i in range(XP_RESULT_REPEATS):
                if self.state.session_state != "FINISHED":
                    break
                self.server.send_raw(msg)
                if not prog_sent:
                    prog_sent = True
                    self._send_progression_after_session()
                if i < XP_RESULT_REPEATS - 1:
                    await asyncio.sleep(XP_RESULT_PERIOD_S)
            if not prog_sent:                  # séance déjà quittée : les vies et pièces à jour partent quand même
                self._send_progression_after_session()
        except Exception:
            log.exception("Bilan d'expérience impossible (%s)", journal)

    # --- plans et test de FTP depuis le menu (lot O12, contrat IPC révision 1.3) ----------------

    # --- mode Cyber-Rogue (lot R8) -------------------------------------------------------------

    def _start_run(self, args: dict, st: str) -> None:
        """`start_run` : compose la run, passe par `LOADING` puis `READY` en mode `ROGUE`."""
        if st not in ("IDLE", "READY", "FINISHED"):
            self.server.send_error("busy", "Une run ne se prépare pas pendant une séance.")
            return
        chassis_table, stats, lives = self.rogue_provider() if self.rogue_provider else (None, None, 0)
        try:
            request = rogue_mode.parse_start_run(args, self.cfg)
            chassis = rogue_mode.choose(chassis_table, stats, request.chassis)
        except rogue_mode.RunInvalid as exc:
            log.warning("start_run refusé : %s", exc)
            self.server.send_error(exc.code, str(exc))
            return
        self._set_state("LOADING")
        # L'équipement de la série V ne s'applique pas dans ce mode : les châssis en tiennent lieu (lot V5).
        plain = PhysicsParams.from_config(self.cfg)
        self.rogue = rogue_mode.RogueMode(self.cfg, request, rogue_balance(), chassis=chassis, lives=lives, params=plain)
        self.route, self._segments, self.race = None, (), None
        self.erg, self._workout, self._workout_id, self._ramp_watch = None, None, None, None
        self.physics = RiderPhysics(plain)
        self._t_session, self._grade_sent, self._rogue_dist = 0.0, 0.0, 0.0
        self._sync_erg_state()
        self.state.route_id, self.state.route_length_m = None, None   # contrat IPC : null en mode ROGUE
        self.state.gear, self.state.gears_total = self.rogue.gear, self.rogue.balance.gear_max
        self.state.lat = self.state.lon = self.state.alt = None
        self.state.summary = None
        log.info("Run Cyber-Rogue préparée : %s, %d min, graine %d, W' %.0f J, châssis %s, table %s.",
                 request.objective, request.duration_min, request.seed, request.w_prime_j, self.rogue.chassis_id,
                 self.rogue.hash)
        self._set_state("READY")

    def _publish_rogue(self) -> None:
        """`hello_ack.config.rogue` d'après la progression : châssis, vies, dernière run (lots R9, R13), W' estimé (R16)."""
        chassis, stats, lives = self.rogue_provider() if self.rogue_provider else (None, None, 0)
        offer = self.progress_svc.life_offer() if chassis is not None and self.progress_svc.enabled else None
        self.server.hello_config["rogue"] = rogue_mode.hello_block(self.cfg, self.w_prime_estimate_j, chassis,
                                                                   stats, lives, offer)

    def _estimate_w_prime(self) -> float | None:
        """W' estimé depuis les séances passées (FIT et journaux), `None` si l'historique ne suffit pas (lot R16)."""
        return estimate_w_prime(self.journal_dir, self.cfg.rider.ftp_w, self.mmp_cache_path)

    def _compute_rider_curve(self) -> tuple[tuple[float, float], ...] | None:
        from .ipc_lists import rider_curve

        ctx = self.profile_ctx
        return rider_curve(self.journal_dir.parent, self._curve_cache(ctx), ctx.counted_sources,
                           float(self.cfg.rider.ftp_w))

    async def _refresh_rider_curve(self) -> None:
        """Courbe du cycliste pour l'effort des bots (série PP, lot PP6), hors de la boucle à 50 Hz ; une courbe
        illisible laisse la courbe type."""
        try:
            curve = await asyncio.to_thread(self._compute_rider_curve)
        except Exception:
            log.exception("Courbe du cycliste illisible : les bots gardent la courbe type")
            curve = None
        self._rider_curve = curve
        if curve:
            log.info("Courbe du cycliste pour les bots : %s.", ", ".join(f"{d:.0f} s {p:.0f} %" for d, p in curve))

    async def _publish_w_prime_estimate(self) -> None:
        """Calcul hors de la boucle à 50 Hz ; publié dans `hello_ack` dès qu'il est prêt."""
        est = await asyncio.to_thread(self._estimate_w_prime)
        if est is not None:
            log.info("W' estimé des séances passées : %.1f kJ.", est / 1000.0)
        self.w_prime_estimate_j = est
        self._publish_rogue()

    def _drop_rogue(self) -> None:
        """Retour au mode classique : la run préparée est abandonnée."""
        if self.rogue is None:
            return
        log.info("Run Cyber-Rogue abandonnée avant le départ.")
        self.rogue = None
        self.physics.p = self._base_params   # l'équipement revient hors du Cyber-Rogue (lot V5)
        self.state.rogue = None
        self.state.gears_total = self.gearing.n_gears
        self.state.gear = self.gearing.k
        self._sync_erg_state()

    def _step_rogue(self, dt: float, m: Any) -> None:
        """Pas du mode ROGUE : moteur de run, pente de l'ennemi décalée par le braquet, journal."""
        rg = self.rogue
        assert rg is not None
        clicks = [p for p in self.inputs if isinstance(p, ZwiftClickProvider)]
        input_lost = bool(clicks) and self.state.input_status != "CONNECTED"
        ts = time.time()
        p3 = self._power_3s(m.power_w)   # champ `power_3s` de la trame (HUD classique)
        # lot R26 : le mode juge ses consignes sur sa propre moyenne (`judged_power_s`, 8 s), envoyée et affichée
        out, lines = rg.step(dt, m.power_w, m.cadence_rpm, self.physics, input_lost, ts)
        for msg in out.messages:
            self.server.send_raw(msg)
        if self._rec:
            for line in lines:
                self._rec.game(line)
        cfg = self.cfg.rogue
        self._grade_sent, shifted = rg.target_grade(cfg.grade_rate_up_pct_per_s, cfg.grade_rate_down_pct_per_s, dt)
        self._feed_road_mass()
        self.driver.set_sim_grade(self._grade_sent, immediate=shifted)
        self._rogue_dist += self.physics.v * dt
        st = self.state
        st.t, st.s, st.v = self._t_session, self._rogue_dist, self.physics.v
        st.grade, st.grade_sent = round(out.grade_enemy, 2), round(self._grade_sent, 2)
        st.power, st.power_3s, st.cadence, st.hr = m.power_w, round(p3, 1), m.cadence_rpm, m.hr_bpm
        st.gear, st.rogue = rg.gear, out.rogue   # événements de la trame : _fill_rogue_frame à l'envoi (lot R23)
        if self._rec and self._t_session >= self._next_record:
            self._next_record += 1.0
            self._rec.record(Record(
                ts=round(time.time(), 3), t=round(self._t_session, 2), distance=round(st.s, 2),
                speed=round(st.v, 3), power=round(m.power_w), cadence=round(m.cadence_rpm), hr=m.hr_bpm,
                grade=round(out.grade_enemy, 2), mode="ROGUE", gear=rg.gear, grade_sent=st.grade_sent))
        if rg.done:   # comme l'arrivée d'un parcours : la séance se termine d'elle-même, avec le bilan
            log.info("Run Cyber-Rogue terminée : %s.", rg.engine.result)
            self._finish(True)

    def _choose_start_workout(self, args: dict) -> bool:
        """`start` avec `ftp_test` ou `plan_day` : choisit l'entraînement avant de démarrer.

        Renvoie faux (rien ne démarre) si l'entraînement demandé est refusé.
        """
        if args.get("ftp_test") is not None:
            kind = args["ftp_test"]
            if kind not in FTP_TEST_KINDS:
                self.server.send_error("bad_args", f"start : ftp_test attendu parmi {', '.join(FTP_TEST_KINDS)}")
                return False
            self._select_workout(f"ftp_test:{kind}")
        elif args.get("plan_day"):
            if not self._plan_day:
                self.server.send_error("plan_invalid", "Aucune séance du plan à faire aujourd'hui.")
                return False
            self._select_workout(self._plan_day)
        else:
            return True
        return self._workout is not None   # entraînement refusé : `workout_invalid` déjà envoyé

    def _choose_start_bots(self, args: dict) -> bool:
        """`start` avec `bots` (lot O7) : remplace les bots de la séance (ceux de --bot et --ghost
        sinon) ; renvoie faux (rien ne démarre, `error` `bot_invalid`) si la liste est refusée."""
        if args.get("bots") is None:
            self._set_bots(self._cli_bots)   # sans `bots` : ceux de la ligne de commande (--bot, --ghost)
            draft_mod.start_grid(self.bots, self.physics.s)
            return True
        from .bots import BotError, bots_from_menu

        try:
            bots = bots_from_menu(args["bots"], PhysicsParams.from_config(self.cfg), self.cfg.rider.ftp_w,
                                  self.state.route_id, self.journal_dir, s=self.physics.s,
                                  bike_mass_kg=self.cfg.bike.mass_kg, names=self._rival_names)
        except BotError as exc:
            self.server.send_error("bot_invalid", f"Bots refusés : {exc}")
            return False
        self._set_bots(bots)
        draft_mod.start_grid(self.bots, self.physics.s)   # grille de départ (lot AS2) : pas de bots empilés
        return True

    def _set_bots_paused(self, args: dict, cmd_id: int) -> None:
        """`set_bots` (lot N18, révision 1.9) : bots changés sur l'écran de pause, même liste que `bots` de
        `start`. Un bot gardé garde sa place, un bot ajouté part à la hauteur du cycliste, un bot retiré
        disparaît, une puissance changée s'applique tout de suite ; ligne `bots` au journal. Hors `PAUSED`, en
        Cyber-Rogue, en Dernier survivant, au Grand Prix et en épreuve de piste (plateaux composés par le
        core) : `busy`."""
        from .bots import BotError, bots_from_menu, merge_menu_bots

        st = self.state.session_state
        if (st != "PAUSED" or self.rogue is not None or self.survivor is not None or self.grandprix is not None
                or self.track_event is not None):   # épreuve de piste : plateau inscrit à l'épreuve (S1-07)
            self.server.send_error("busy", "Bots modifiables seulement sur l'écran de pause d'une séance libre, "
                                           "ERG ou WTF.")
            return
        items = args.get("bots")
        try:
            wanted = bots_from_menu(items, PhysicsParams.from_config(self.cfg), self.cfg.rider.ftp_w,
                                    self.state.route_id, self.journal_dir, s=self.physics.s,
                                    bike_mass_kg=self.cfg.bike.mass_kg, taken_ids=self._bot_ids_seen,
                                    names=self._rival_names,
                                    exclude_journal=self._rec.path if self._rec else None)
        except BotError as exc:
            self.server.send_error("bot_invalid", f"Bots refusés : {exc}")
            return
        bots, fresh = merge_menu_bots(self.bots, wanted)
        self._place_new_bots(fresh)
        self._set_bots(bots)
        self._journal_bots("set_bots")
        self._remember("bots", items, cmd_id)

    def _place_new_bots(self, fresh: list[Any]) -> None:
        """Bots ajoutés pendant la pause (lot N18) : à la hauteur et à la vitesse du cycliste, rangés par deux
        comme au départ ; fantôme au temps de la séance ; bots à profil calibrés comme au départ."""
        if not fresh:
            return
        from .bots import GhostBot, ProfileBot, RefRider, attach_segments, calibrate_bots

        for b in fresh:
            if isinstance(b, GhostBot):
                b.step(self._t_session)
            else:
                b.physics.v = self.physics.v
        draft_mod.start_grid(fresh, self.physics.s)
        profiled = [b for b in fresh if isinstance(b, ProfileBot)]
        if profiled and self.route is not None:
            attach_segments(profiled, self._segments)
            calibrate_bots(profiled, self.route, RefRider(self.cfg.rider.ftp_w, self._base_params),
                           self.cfg.bots.level_pct, self._segments, self.cfg.bike.mass_kg,
                           bot_params=PhysicsParams.from_config(self.cfg),
                           effort=self._bot_effort_now or self._bot_effort(None))
            mode = self._tactics_now if self.race is not None else "none"   # lot AG1 : ligne du mode en cours
            seed = self.bot_tactics_seed if self.bot_tactics_seed is not None else bot_tactics.seed_from(time.time())
            bot_tactics.start_race(profiled, seed, mode)
        if self.race is not None:
            self.race.add_bots(self._t_session, fresh)
        if self.wtf is not None:
            for b in fresh:
                self.wtf.bot_skin(b.id)

    def _log_bot_effort(self) -> None:
        """Ligne du journal du core : objectif, durée estimée et puissance visée des bots (lot BT1)."""
        eff = self._bot_effort_now
        targets = sorted({b.effort_target for b in self.bots if getattr(b, "effort_target", None)})
        if eff is None or not targets:
            return
        ftp = self.cfg.rider.ftp_w
        log.info("Effort des bots (%s, %s) : %s.", eff.objective,
                 "courbe du cycliste" if eff.curve else "courbe type", ", ".join(
            f"{pct:.0f} % de la FTP ({ftp * pct / 100.0:.0f} W) sur ≈ {dur / 60.0:.0f} min" for pct, dur in targets))

    def _journal_bots(self, reason: str) -> None:
        """Ligne `bots` du journal (lot N18) : bots de la séance au départ (s'il y en a) et à chaque `set_bots`."""
        if self._rec is None or (reason == "start" and not self.bots):
            return
        from .bots import bot_line

        line = {"ts": round(time.time(), 3), "t": round(self._t_session, 2), "reason": reason,
                "bots": [bot_line(b) for b in self.bots]}
        eff = self._bot_effort_now
        if reason == "start" and eff is not None and eff.curve:
            line["curve"] = [[d, p] for d, p in eff.curve]   # courbe du cycliste visée (lot PP6), pour rejouer
        self._rec.bots(line)
        log.info("Bots (%s) : %s.", reason, ", ".join(b.name for b in self.bots) or "aucun")

    def _bot_cda_bases(self) -> dict[int, float]:
        """CdA de base des bots en course. Un bot déjà suivi garde sa base connue : son `params.cda_m2` du
        moment peut être réduit par la poussée de l'aspiration (`_update_draft`), et le relire en ferait
        une base de plus en plus basse à chaque retrait d'un adversaire (revue du 22 novembre, S2-03)."""
        known = self._bot_cda
        return {id(b): known.get(id(b), b.params.cda_m2) for b in self.bots if getattr(b, "params", None)}

    def _set_bots(self, bots: list[Any]) -> None:
        if bots is self.bots:
            return
        self.bots = bots
        self._bot_ids_seen.update(b.id for b in bots)
        self._bot_cda = self._bot_cda_bases()
        self._draft = self._draft_used = 0.0
        self._draft_w = None
        log.info("Bots de la séance : %s.", ", ".join(b.name for b in self.bots) or "aucun")

    def _on_plan_command(self, name: str, args: dict, cmd_id: int) -> None:
        from . import plans

        created = None
        if name != "list_plans":
            if self.state.session_state in ("RUNNING", "PAUSED"):
                self.server.send_error("busy", "Plan impossible à changer pendant une séance.")
                return
            try:
                if name == "start_plan":
                    raw = args.get("start_date")
                    start = date.fromisoformat(raw) if isinstance(raw, str) and raw else None
                    plans.start_plan(str(args.get("id") or ""), start, self.plans_dir, self.workouts_dir,
                                     self.plan_state_path)
                elif name == "create_plan":   # plan maison composé dans le menu (lot O30)
                    workouts, days, weeks = args.get("workouts"), args.get("days"), args.get("weeks")
                    if not isinstance(workouts, list) or not isinstance(days, list) or not (
                            weeks is None or (isinstance(weeks, int) and not isinstance(weeks, bool))):
                        raise plans.PlanError("arguments attendus : workouts, days (listes), weeks (entier ou null)")
                    plan = plans.create_from_library(workouts, days, weeks, args.get("name") or None,
                                                     self.plans_dir, self.workouts_dir)
                    created = {"id": plan.id, "name": plan.name}
                else:
                    plans.stop_plan(self.plan_state_path)
            except (plans.PlanError, ValueError, TypeError) as exc:
                self.server.send_error("plan_invalid", f"Plan refusé : {exc}")
                return
            log.info("Plan %s.", {"start_plan": f"« {args.get('id')} » démarré", "stop_plan": "arrêté",
                                  "create_plan": f"« {created and created['id']} » créé"}[name])
        self._spawn(self._send_plans(cmd_id, created))

    async def _send_plans(self, cmd_id: int, created: dict[str, str] | None = None) -> None:
        from .ipc_lists import build_plans_message

        try:
            ctx = self.profile_ctx
            msg = await asyncio.to_thread(build_plans_message, cmd_id, self.cfg.rider.ftp_w, self.plans_dir,
                                          self.workouts_dir, self.plan_state_path, self.activities_dir, None,
                                          self._curve_cache(ctx), ctx.counted_sources)
            if created:
                msg["created"] = created
        except Exception:
            log.exception("Erreur lors de la préparation de plans (cmd_id=%d)", cmd_id)
            return
        self._plan_day = msg["active"]["plan_day"] if msg["active"] else None
        self.server.send_raw(msg)

    def _history_with_cards(self, cmd_id: int, ftp_w: float, activities: Path) -> dict:
        """`history` avec les cartes de la collection posées sur leur séance (lot BC6) ; une collection
        illisible ne prive pas de l'historique."""
        from .ipc_lists import build_history_message, collection_earned

        try:
            earned = collection_earned(self.profile_ctx, self.journal_dir, self.profile_ctx.table_path)
        except Exception:
            log.exception("Cartes de la collection non calculées pour l'historique")
            earned = None
        return build_history_message(cmd_id, ftp_w, activities, earned)

    async def _send_history(self, name: str, args: dict, cmd_id: int) -> None:
        """Historique du menu (lot O28) : `list_history` -> `history`, `history_session` -> bilan d'une séance."""
        from .ipc_lists import HistoryError, build_history_session, history_file

        activities = self.journal_dir.parent   # `Activities/` du profil en cours (journaux dans `.journal/`)
        ftp_w = self.cfg.rider.ftp_w
        if name == "list_history":
            # Lot HL1 : un seul calcul à la fois pour le même profil et la même FTP ; rouvrir l'écran pendant
            # « Chargement… » attend ce calcul au lieu d'en lancer un second en parallèle (GIL partagé).
            key = (str(activities), float(ftp_w))
            inflight = self._history_inflight
            if inflight is not None and inflight[0] == key and not inflight[1].done():
                fut = inflight[1]
                log.info("Historique déjà en calcul : la requête id=%d attend ce calcul", cmd_id)
            else:
                fut = asyncio.ensure_future(asyncio.to_thread(self._history_with_cards, cmd_id, ftp_w, activities))
                self._history_inflight = (key, fut)
            try:
                msg = await asyncio.shield(fut)
            except Exception:
                log.exception("Erreur lors de la préparation de l'historique (cmd_id=%d)", cmd_id)
                return
            self.server.send_raw({**msg, "request_cmd_id": cmd_id})
            return
        sid = args.get("id")
        path = await asyncio.to_thread(history_file, activities, sid) if isinstance(sid, str) and sid else None
        if path is None:
            self.server.send_error("bad_args", f"Séance inconnue : {sid!r}.")
            return
        try:
            msg = await asyncio.to_thread(build_history_session, cmd_id, sid, path, ftp_w)
        except HistoryError as exc:
            self.server.send_error("bad_args", f"Bilan impossible : {exc}")
            return
        self.server.send_raw(msg)

    async def _send_power_curve(self, cmd_id: int) -> None:
        """« Ma puissance » (série PP, lot PP3) : `list_power_curve` -> `power_curve`, calculé hors de la boucle à
        50 Hz (cache des séances du profil). Refusé pendant une séance : rien ne s'affiche pendant qu'on roule."""
        from . import profiles
        from .ipc_lists import build_power_curve_message

        if self.state.session_state in ("RUNNING", "PAUSED"):
            self.server.send_error("busy", "« Ma puissance » s'ouvre au menu, pas pendant une séance.")
            return
        ctx = profiles.current()
        activities = self.journal_dir.parent   # `Activities/` du profil en cours (journaux dans `.journal/`)
        cache = self._curve_cache(ctx)
        routes_root, gpx_dir = self.routes_root, self.gpx_dir or GPX_DIR

        def build() -> dict:
            from .catalog import list_routes

            try:   # lot PP7 : parcours proposé pour le défi ; un catalogue illisible n'empêche pas la courbe
                routes = list_routes(routes_root, gpx_dir)
            except Exception:
                log.exception("Catalogue des parcours illisible pour le défi de « Ma puissance »")
                routes = []
            return build_power_curve_message(cmd_id, self.cfg.rider.ftp_w, activities, cache, ctx.counted_sources,
                                             ctx.id, routes=routes, since=getattr(ctx, "stats_since", None))

        try:
            msg = await asyncio.to_thread(build)
        except Exception:
            log.exception("Erreur lors du calcul de la courbe de puissance (cmd_id=%d)", cmd_id)
            return
        self.server.send_raw(msg)

    async def _send_coach(self, name: str, args: dict, cmd_id: int) -> None:
        """Séance conseillée (lot CO3) : la saisie éventuelle (prochaine course, suggestion de la montre)
        est écrite dans `conseil.json` du profil en cours, puis le conseil du jour part en message `coach`,
        calculé comme `openride-core coach` ; `bad_args` pour une saisie ou un besoin refusé.

        Une commande à la fois : une relance de l'engine (message `coach` perdu) attend la fin du calcul en
        cours et repart du cache des séances qu'il vient d'écrire, au lieu de relire les journaux en parallèle."""
        if self._coach_lock is None:
            self._coach_lock = asyncio.Lock()
        async with self._coach_lock:
            await self._send_coach_now(name, args, cmd_id)

    async def _send_coach_now(self, name: str, args: dict, cmd_id: int) -> None:
        from datetime import date

        from . import coach
        from .ipc_lists import build_coach_message

        today = date.today()
        chosen = args.get("need") if name == "get_coach" else None
        try:
            table = await asyncio.to_thread(coach.load_table)
            if chosen is not None and chosen not in coach.CHOSEN_NEEDS:
                raise coach.CoachError(f"besoin inconnu : {chosen!r}")
            if name == "set_next_race":
                race = coach.parse_race(args.get("date"), args.get("kind"), today)
                await asyncio.to_thread(coach.save_next_race, race)
            elif name == "clear_next_race":
                await asyncio.to_thread(coach.clear_next_race)
            elif name == "set_watch_advice":
                await asyncio.to_thread(coach.save_watch, coach.watch_from_args(args, table), today)
            elif name == "clear_watch_advice":
                await asyncio.to_thread(coach.clear_watch)
        except coach.CoachError as exc:
            self.server.send_error("bad_args", f"Conseil : {exc}")
            return
        c = self.cfg.coach
        try:
            advice = await asyncio.to_thread(coach.advice_today, today, float(self.cfg.rider.ftp_w), c.objectif,
                                             c.temps_disponible_min, self.journal_dir.parent, self.workouts_dir,
                                             None, None, chosen, table, self.routes_root,
                                             c.seances_semaine)
        except Exception:
            log.exception("Erreur lors du calcul du conseil (cmd_id=%d)", cmd_id)
            return
        self.server.send_raw(build_coach_message(cmd_id, advice))

    async def _send_collection(self, cmd_id: int) -> None:
        """Réponse à `list_collection` (lot BC2, révision 1.8) : cartes, cartes gagnées, avancement."""
        from .ipc_lists import build_collection_message

        try:
            msg = await asyncio.to_thread(
                build_collection_message,
                cmd_id,
                self.profile_ctx,
                self.journal_dir,
                self.profile_ctx.table_path,
            )
        except Exception:
            log.exception("Erreur lors de la préparation de la collection (cmd_id=%d)", cmd_id)
            return
        self.server.send_raw(msg)

    def _handle_collection_seen(self, args: Any, cmd_id: int) -> None:
        """Commande `collection_seen` (lot BC2) : valide les clés et met à jour `collection_vue.json`."""
        from .ipc_lists import record_collection_seen

        if not isinstance(args, dict) or "keys" not in args:
            self.server.send_error("bad_args", "collection_seen attend un objet avec la clé 'keys'")
            return
        try:
            record_collection_seen(self.profile_ctx, args["keys"])
        except ValueError as exc:
            log.warning("collection_seen refusé (%d) : %s", cmd_id, exc)
            self.server.send_error("bad_args", str(exc))
            return
        log.info("collection_seen : %d clé(s) marquée(s) vue(s)", len(args["keys"]))

    def _after_session_collection(self) -> None:
        """Annonce facultative summary.collection à la fin de la séance (lot BC2)."""
        from .ipc_lists import compute_summary_collection

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            col_ann = compute_summary_collection(self.profile_ctx, self.journal_dir, self.profile_ctx.table_path)
            if col_ann is not None and self.state.summary is not None:
                self.state.summary["collection"] = col_ann
            return
        self._spawn(self._attach_summary_collection())

    async def _attach_summary_collection(self) -> None:
        from .ipc_lists import compute_summary_collection

        try:
            col_ann = await asyncio.to_thread(
                compute_summary_collection,
                self.profile_ctx,
                self.journal_dir,
                self.profile_ctx.table_path,
            )
            if col_ann is not None and self.state.summary is not None:
                self.state.summary["collection"] = col_ann
        except Exception:
            log.exception("Erreur lors du calcul de summary.collection")

    def _after_session_power(self, journal_path: Path) -> None:
        """Records de puissance et signal « FTP à revoir » au bilan (série PP, lot PP4) : `summary.power_records`
        et `summary.ftp_review`, calculés hors de la boucle à 50 Hz, absents si rien à dire."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:   # hors boucle (essais) : calcul direct
            self._attach_power_report(self._power_report(journal_path))
            return
        self._spawn(self._attach_summary_power(journal_path))

    def _curve_cache(self, ctx: Any) -> Path:
        """Cache de la courbe de puissance (série PP) : celui donné à la séance, sinon celui du profil quand la
        séance écrit dans les journaux du profil, sinon un cache à côté des activités de la séance (dossier
        donné à la séance : jamais le cache du profil pour d'autres séances)."""
        from .ipc_lists import curve_cache

        return curve_cache(ctx, self.journal_dir, self.mmp_cache_path)

    def _power_report(self, journal_path: Path) -> dict | None:
        from .ipc_lists import compute_summary_power

        ctx = self.profile_ctx
        return compute_summary_power(journal_path, float(self.cfg.rider.ftp_w), self.journal_dir.parent,
                                     self._curve_cache(ctx), ctx.counted_sources,
                                     since=getattr(ctx, "stats_since", None))   # remise à zéro (lot RZ1)

    def _attach_power_report(self, report: dict | None) -> None:
        if report is None or self.state.summary is None:
            return
        if report["records"]:
            self.state.summary["power_records"] = report["records"]
        if report["ftp_review"] is not None:
            self.state.summary["ftp_review"] = report["ftp_review"]

    async def _attach_summary_power(self, journal_path: Path) -> None:
        try:
            self._attach_power_report(await asyncio.to_thread(self._power_report, journal_path))
        except Exception:
            log.exception("Erreur lors du calcul des records de puissance du bilan")
        await self._refresh_rider_curve()   # la séance finie compte pour la course suivante (lot PP6)

    def _setting_file(self, key: str) -> Path:
        """Fichier qui reçoit le réglage `key` : `profil.toml` du profil pour un réglage du joueur (FTP…),
        `config.toml` pour un réglage de la machine (lot MJ4)."""
        from . import config_edit, settings

        s = settings.get(key)
        return config_edit.destination(s.section, s.name, self.config_path)

    def _accept_ftp(self, args: dict, cmd_id: int) -> None:
        """Enregistre la FTP du dernier test (`[rider] ftp_w`) ; réponse `settings` comme `set_setting`."""
        if self.state.session_state in ("RUNNING", "PAUSED"):
            self.server.send_error("busy", "FTP impossible à changer pendant une séance (terminer d'abord).")
            return
        result = self._ftp_result
        if result is None or result.ftp_w is None:
            self.server.send_error("ftp_result_missing", "Aucun résultat de test de FTP à enregistrer.")
            return
        if not result.reliable and not args.get("force"):
            self.server.send_error("ftp_result_doubtful", "Résultat douteux : non enregistré sans confirmation.")
            return
        self._set_setting({"key": "rider.ftp_w", "value": result.ftp_w}, cmd_id)

    # --- entraînements créés depuis le menu (lot N16, audit IPC D4 ; import retiré en 1.15) -------

    def _on_workout_menu_command(self, name: str, args: dict, cmd_id: int) -> None:
        if self.state.session_state in ("RUNNING", "PAUSED"):
            self.server.send_error("busy", "Entraînements modifiables seulement hors séance.")
            return
        self._spawn(self._workout_menu(name, args, cmd_id))

    def _best_effort(self, seconds: int) -> tuple[float, float]:
        """(meilleur effort de `seconds` s sur les 6 derniers mois en W, FTP en W) pour un entraînement calé sur la
        courbe (lot PP8b) : toutes les séances comptées du profil, comme le coach (une remise à zéro des
        statistiques ne change pas ce que tu tiens) ; sans effort de cette durée, la courbe type × la FTP."""
        from .ipc_lists import best_effort_w

        ctx = self.profile_ctx
        ftp = float(self.cfg.rider.ftp_w)
        best = best_effort_w(self.journal_dir.parent, self._curve_cache(ctx), ctx.counted_sources, seconds,
                             time.time())
        if best is None:
            best = ftp * bot_effort.curve_pct(seconds) / 100.0
        return float(best), ftp

    async def _workout_menu(self, name: str, args: dict, cmd_id: int) -> None:
        from . import workout_menu

        try:
            if name == "create_workout":
                res = await asyncio.to_thread(workout_menu.create_interval_workout, self.workouts_dir, args,
                                              self._best_effort)
            else:
                res = await asyncio.to_thread(workout_menu.create_qwk_workout, self.workouts_dir, args)
            log.info("Entraînement créé : %s (%s)", res["workout_id"], "nouveau" if res["created"] else "déjà présent")
            self.server.send_raw({"type": "workout_saved", "v": 1, "request_cmd_id": cmd_id, **res})
        except workout_menu.WorkoutMenuError as exc:
            log.warning("Menu ERG : %s refusé : %s", name, exc)
            self.server.send_error(exc.code, str(exc))
        except Exception:
            log.exception("Erreur pendant %s (cmd_id=%d)", name, cmd_id)

    # --- traces importées depuis le menu des parcours (lot O23) -----------------------------------

    def _on_route_import_command(self, name: str, args: dict, cmd_id: int) -> None:
        if self.state.session_state in ("RUNNING", "PAUSED"):
            self.server.send_error("busy", "Traces importables seulement hors séance.")
            return
        if name == "list_route_imports":
            self._spawn(self._list_route_imports(cmd_id))
            return
        path = args.get("path")
        if not isinstance(path, str) or path not in self._route_import_offer:
            self.server.send_error("route_invalid", "Trace non proposée par list_route_imports : redemander la liste.")
            return
        current = self._route_import
        if current.get("state") == "compiling":
            if current.get("source") == path:   # copie renvoyée de la même commande : état en cours
                self._send_route_import_status(cmd_id)
            else:
                self.server.send_error("busy", "Une trace est déjà en cours de compilation.")
            return
        self._route_import = {"source": path, "state": "compiling", "file": Path(path).name,
                              "started": time.monotonic(), "cmd_id": cmd_id}
        self._spawn(self._import_route(Path(path), cmd_id))

    async def _list_route_imports(self, cmd_id: int) -> None:
        from . import route_import
        from .ipc_lists import chunk_list_message, MAX_DATAGRAM_BYTES

        try:
            items = await asyncio.to_thread(route_import.import_candidates, self.import_home,
                                            self.gpx_dir or GPX_DIR)
            self._route_import_offer = {it["path"] for it in items}
            for m in chunk_list_message("route_imports", cmd_id, items, False, MAX_DATAGRAM_BYTES):
                self.server.send_raw(m)
        except Exception:
            log.exception("Erreur pendant list_route_imports (cmd_id=%d)", cmd_id)

    def _send_route_import_status(self, cmd_id: int | None = None) -> None:
        """Message `route_import_status` : `compiling` (toutes les 2 s), puis `done` ou `failed`."""
        cur = self._route_import
        msg: dict[str, Any] = {"type": "route_import_status", "v": 1,
                               "request_cmd_id": cmd_id if cmd_id is not None else cur.get("cmd_id", 0),
                               "state": cur.get("state", "failed"), "file": cur.get("file", ""),
                               "elapsed_s": int(time.monotonic() - cur.get("started", time.monotonic()))}
        for key in ("route_id", "name", "created", "message"):
            if key in cur:
                msg[key] = cur[key]
        self.server.send_raw(msg)

    async def _import_route(self, src: Path, cmd_id: int) -> None:
        """Copie de la trace puis compilation dans un processus à part (invariant A3)."""
        from . import route_import

        cur = self._route_import
        copied: dict[str, Any] = {}
        try:
            copied = await asyncio.to_thread(route_import.copy_track, src, self.gpx_dir or GPX_DIR,
                                           self.routes_root)
            track = Path(copied["path"])
            cur.update(file=copied["file"], created=copied["created"])
            log.info("Trace %s : %s (%s)", "importée" if copied["created"] else "déjà présente", track.name, src)
            plan, entry = await asyncio.to_thread(route_import.compile_plan, track, self.gpx_dir or GPX_DIR,
                                                  self.routes_root)
            if plan != "ready":
                await self._compile_route(track, force=(plan == "rebuild"))
                plan, entry = await asyncio.to_thread(route_import.compile_plan, track, self.gpx_dir or GPX_DIR,
                                                      self.routes_root)
                if plan != "ready":
                    raise route_import.RouteImportError(
                        "route_invalid", (entry.error if entry is not None and entry.error else
                                          f"{track.name} : parcours introuvable après la compilation"))
            cur.update(state="done", route_id=entry.id, name=entry.name)
            log.info("Parcours prêt depuis le menu : %s", entry.id)
        except route_import.RouteImportError as exc:
            log.warning("Import de trace refusé : %s", exc)
            cur.update(state="failed", message=str(exc))
        except Exception as exc:
            log.exception("Erreur pendant l'import de %s", src)
            cur.update(state="failed", message=f"erreur interne : {exc}")
        if cur["state"] == "failed" and copied.get("created"):
            Path(copied["path"]).unlink(missing_ok=True)   # trace refusée : rien n'est ajouté à la liste
        self._send_route_import_status(cmd_id)

    async def _compile_route(self, track: Path, force: bool) -> None:
        """`openride-compiler build` de la trace ; état `compiling` envoyé toutes les 2 s pendant l'attente."""
        from . import route_import

        prefix = self.route_compiler_cmd or route_import.compiler_prefix()
        if not prefix:
            raise route_import.RouteImportError("route_invalid", "compilateur absent (openride-compiler non installé)")
        cmd = route_import.build_cmd(prefix, track, self.routes_root, force)
        log.info("Compilation depuis le menu : %s", " ".join(cmd))
        proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL,
                                                    stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.STDOUT)
        out_task = asyncio.ensure_future(proc.communicate())
        deadline = time.monotonic() + route_import.COMPILE_TIMEOUT_S
        try:
            while not out_task.done():
                self._send_route_import_status()
                if time.monotonic() > deadline:
                    proc.kill()
                    await out_task
                    raise route_import.RouteImportError(
                        "route_invalid", f"délai de compilation dépassé ({route_import.COMPILE_TIMEOUT_S:.0f} s)")
                await asyncio.wait({out_task}, timeout=2.0)
        except asyncio.CancelledError:
            if proc.returncode is None:
                proc.kill()
            raise
        output = (out_task.result()[0] or b"").decode("utf-8", "replace")
        for line in output.splitlines():
            log.info("[compilateur] %s", line)
        if proc.returncode != 0:
            raise route_import.RouteImportError("route_invalid", route_import.last_error_line(output))

    # --- réglages depuis le menu (lots O3 et O4, contrat IPC révision 1.3) -----------------------

    def _send_settings(self, cmd_id: int) -> None:
        from . import settings

        from .ipc_lists import chunk_list_message

        for m in chunk_list_message("settings", cmd_id, settings.current(self.cfg), False):   # en parties (lot O27)
            self.server.send_raw(m)

    def _feed_road_mass(self) -> None:
        """Résistance calculée (lots RC2-RC3) : le pilote calcule la force avec la masse du profil et de
        l'équipement en cours (Cyber-Rogue, WTF et course compris)."""
        if hasattr(self.driver, "road_mass_kg"):
            self.driver.road_mass_kg = self.physics.p.mass_kg

    def _save_difficulty(self, pct: int) -> None:
        """Difficulté choisie à la pause gardée dans `config.toml` pour la séance suivante (tout réglage du menu persiste)."""
        from . import settings

        if self.sim is not None and self.config_path is None:   # Bluetooth simulé : pas de fichier à écrire
            return
        try:
            settings.apply(self.cfg, {"trainer.difficulty_pct": pct}, self.config_path)
        except settings.SettingError as exc:
            log.warning("Difficulté non enregistrée : %s", exc)

    def _build_wind(self) -> None:
        """Vent des séances d'après `[wind]` (et le thème en mode `theme`) : au lancement et après un réglage."""
        cfg = self.cfg
        wind_cfg = cfg.wind
        if self._track is not None and self._track.spec.indoor:   # salle couverte : pas de vent (lot VD3)
            wind_cfg = replace(cfg.wind, mode="off")
        self.wind = WindModel.from_config(
            wind_cfg, theme_wind(cfg.render.theme) if wind_cfg.mode == "theme" else None,
            self._local_wind() if wind_cfg.mode == "local" else None)
        self._wind_sample = self.wind.sample(0.0) if self.wind.active else CALM
        if self.wind.active:
            log.info("Vent : mode %s, %.0f km/h venant de %.0f°, rafales %.0f %%, ressenti %s "
                     "(supplément de pente borné à %.1f points)", self.wind.mode, self.wind.base_mps * 3.6,
                     self.wind.from_deg, self.wind.gust_frac * 100, cfg.wind.feel,
                     cfg.wind.max_grade_offset_pct)

    def _local_wind(self):
        """Vent du jour au départ du parcours choisi (lot P33) : lu dans le cache local écrit par le lanceur,
        jamais sur le réseau (R-NET-1). None sans parcours, ou sans lecture de moins de 3 h : séance sans vent."""
        route = getattr(self, "route", None)
        if route is None or not len(route.lat):
            return None
        found = local_weather.lookup(float(route.lat[0]), float(route.lon[0]))
        if found is None:
            log.warning("Vent météo du jour indisponible pour ce départ (hors ligne ou lecture de plus de 3 h) : "
                        "séance sans vent, comme en mode « off ».")
        else:
            log.info("Vent météo du jour (Open-Meteo, lu à %s) : %.0f km/h venant de %.0f°, rafales %.0f %%",
                     time.strftime("%H:%M", time.localtime(found.fetched_at)), found.speed_kmh,
                     found.from_deg, found.gust_pct)
        return found

    def _set_setting(self, args: dict, cmd_id: int) -> None:
        from . import settings

        key = args.get("key") if isinstance(args, dict) else None
        in_session = self.state.session_state in ("RUNNING", "PAUSED")
        if in_session and str(key) in settings.KEYS and settings.get(str(key)).applies != "now":
            # Réglage de la séance suivante : refusé pendant une séance. Ceux que l'engine applique tout de
            # suite (`applies = now` : vue, qualité, volumes...) restent permis : la séance n'en dépend pas.
            self.server.send_error("busy", "Réglage impossible pendant une séance (terminer d'abord).")
            return
        try:
            changed = settings.apply(self.cfg, {str(key): args.get("value")}, self.config_path)
        except settings.SettingError as exc:
            log.warning("Réglage refusé : %s", exc)
            self.server.send_error("setting_invalid", str(exc))
            return
        log.info("Réglage enregistré (%s) : %s", self._setting_file(str(key)),
                 "; ".join(changed) if changed else "inchangé")
        if in_session:
            self._send_settings(cmd_id)
            return
        # Prise en compte pour la séance suivante, sans relancer.
        self._build_wind()
        self._base_params = self._equipped_params()
        self.physics.p = self._base_params
        self.gearing.k = min(max(self.cfg.gearing.start_gear, 1), self.gearing.n_gears)
        self.difficulty_pct = float(self.cfg.trainer.difficulty_pct)
        self.state.difficulty_pct = round(self.difficulty_pct)
        self.server.hello_config.update(ftp_w=self.cfg.rider.ftp_w, hr_max_bpm=self.cfg.rider.hr_max_bpm, theme=self.cfg.render.theme,
                                        chart=self.cfg.render.chart, difficulty_pct=round(self.difficulty_pct),
                                        gravel=self.cfg.gravel.mode, biome=self.cfg.render.biome)
        self._send_settings(cmd_id)

    # --- appairage depuis le menu (lot N13, contrat IPC révision 1.3) -------------------------

    def _on_pairing_command(self, name: str, args: dict, cmd_id: int) -> None:
        from . import pairing

        if self.state.session_state not in pairing.SCAN_STATES:
            self.server.send_error("busy", "Recherche des appareils impossible pendant une séance.")
            return
        if name == "scan_devices":
            if self._scanning:
                return
            try:
                timeout = min(30.0, max(1.0, float(args.get("timeout_s", pairing.SCAN_TIMEOUT_S))))
            except (TypeError, ValueError):
                timeout = pairing.SCAN_TIMEOUT_S
            self._scanning = True
            self.server.send_raw(pairing.scan_results_message(cmd_id, self._scan_items, False))
            self._spawn(self._scan_devices(cmd_id, timeout))
        elif name == "identify_click_plus":
            self._identify = {"cmd_id": cmd_id, "until": time.monotonic() + pairing.IDENTIFY_TIMEOUT_S}
            log.info("Appairage : appui sur « + » attendu (%.0f s).", pairing.IDENTIFY_TIMEOUT_S)
            if not any(isinstance(p, ZwiftClickProvider) and getattr(p, "_link_up", False) for p in self.inputs):
                # Aucun boîtier relié à la séance : connexion directe aux boîtiers trouvés (comme N12).
                addresses = [it["address"] for it in self._scan_items if it["role"] == "click"]
                if addresses and self.sim is None:
                    self._spawn(self._identify_direct(cmd_id, addresses))
        elif name == "pair_devices":
            self._pair_devices(args)

    async def _scan_devices(self, cmd_id: int, timeout: float) -> None:
        from . import pairing

        error: str | None = None
        try:
            inv = await self._scan_inventory(timeout)
            self._scan_items = pairing.scan_items(inv, pairing.configured_addresses(self.cfg))
            log.info("Appairage : %d appareil(s) trouvé(s).", len(self._scan_items))
        except Exception as exc:   # Bluetooth éteint, BlueZ absent, BlueZ occupé ailleurs
            log.warning("Appairage : recherche impossible : %s", exc)
            error = pairing.scan_error_message(exc)
        finally:
            self._scanning = False
        self.server.send_raw(pairing.scan_results_message(cmd_id, self._scan_items, True))
        if error:   # après la fin de recherche, pour que l'écran garde la raison affichée
            self.server.send_error("scan_failed", error)

    async def _scan_inventory(self, timeout: float) -> dict:
        """Recherche du menu Appareils, à la suite des recherches du Click, du trainer et de la
        ceinture (verrou BLE commun, pris par `pairing.scan_inventory` : BlueZ n'en accepte qu'une,
        « InProgress ») ; refaite deux fois après 1 s si BlueZ est encore occupé par un autre programme."""
        from . import pairing

        for attempt in range(SCAN_ATTEMPTS):
            try:
                return await pairing.scan_inventory(self.sim, timeout)
            except Exception as exc:
                if not pairing.is_in_progress(exc) or attempt == SCAN_ATTEMPTS - 1:
                    raise
                log.info("Appairage : Bluetooth occupé, nouvel essai dans 1 s.")
                await asyncio.sleep(1.0)
        raise AssertionError("inatteignable")

    async def _identify_direct(self, cmd_id: int, addresses: list[str]) -> None:
        from . import pairing

        addr = await pairing.wait_plus_press(addresses, pairing.IDENTIFY_TIMEOUT_S)
        if self._identify and self._identify["cmd_id"] == cmd_id:
            self._identify_done(addr)

    def _identify_done(self, address: str | None) -> None:
        from . import pairing

        cmd_id = self._identify["cmd_id"] if self._identify else 0
        self._identify = None
        log.info("Appairage : %s", f"« + » reçu de {address}" if address else "aucun appui sur « + »")
        self.server.send_raw(pairing.scan_results_message(cmd_id, self._scan_items, True,
                                                          address.upper() if address else None))

    def _pair_devices(self, args: dict) -> None:
        from . import pairing

        if self.sim is not None and self.config_path is None:
            self.server.send_error("pairing_failed", "Bluetooth simulé : préciser --config pour enregistrer.")
            return
        try:
            paired = pairing.paired_from_args(args, self._scan_items)
            changed = pairing.save(paired, self.config_path)
        except pairing.PairingError as exc:
            log.warning("Appairage refusé : %s", exc)
            self.server.send_error("pairing_failed", str(exc))
            return
        log.info("Appairage enregistré (%s) : %s ; prise en compte au prochain lancement.",
                 self.config_path or "config.toml", "; ".join(changed) if changed else "aucun changement")
        for it in self._scan_items:
            it["configured"] = it["address"] in {paired.trainer_address, paired.click_plus_address,
                                                 paired.click_minus_address, paired.hr_address}

    def _spawn(self, coro: Any) -> asyncio.Task[Any]:
        """Lance une tâche de fond en gardant sa référence jusqu'à la fin."""
        task = asyncio.create_task(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)
        return task

    async def _handle_list_routes(self, cmd_id: int) -> None:
        from .ipc_lists import build_routes_messages

        try:
            msgs = await asyncio.to_thread(build_routes_messages, cmd_id, self.routes_root,
                                           self.gpx_dir or GPX_DIR,
                                           ftp_w=self.cfg.rider.ftp_w)
            for m in msgs:
                self.server.send_raw(m)
        except Exception:
            log.exception("Erreur lors de la préparation de routes (cmd_id=%d)", cmd_id)

    async def _handle_list_workouts(self, cmd_id: int) -> None:
        from .ipc_lists import build_workouts_messages

        try:
            msgs = await asyncio.to_thread(build_workouts_messages, cmd_id, self.workouts_dir,
                                           ftp_w=self.cfg.rider.ftp_w)
            for m in msgs:
                self.server.send_raw(m)
        except Exception:
            log.exception("Erreur lors de la préparation de workouts (cmd_id=%d)", cmd_id)

    async def _handle_world_menu(self, name: str, args: dict, cmd_id: int) -> None:
        """Recherche de lieux du globe (lot W11, sélecteur de parcours SP1) ; le travail se fait dans un fil."""
        from .world_menu import WorldMenu

        if self.worldmenu is None:
            self.worldmenu = WorldMenu(self.cfg.open_world.network, self.config_path)
        wm = self.worldmenu
        wm.network = self.cfg.open_world.network   # réglage Avancé (lot O27) pris sans relancer
        try:
            # Numéro pris ici, dans l'ordre des commandes : seule la dernière saisie interroge Nominatim.
            msgs = await asyncio.to_thread(wm.search, cmd_id, args.get("query"), wm.new_search())
            for m in msgs:
                self.server.send_raw(m)
        except Exception:
            log.exception("Erreur de la recherche de lieux (%s, cmd_id=%d)", name, cmd_id)

    def _set_session_clock(self, t: float) -> None:
        """Remet le temps de séance (nouveau parcours, reprise d'un journal) ; la fenêtre de la puissance 3 s
        repart de zéro : gardée, ses relevés datés de l'ancienne séance ne sortaient plus jamais (endurance 7bi)."""
        self._t_session = t
        self._power_window.clear()

    def _power_3s(self, power_w: float) -> float:
        """Ajoute la puissance du pas et renvoie la moyenne des 3 dernières secondes de la séance."""
        w = self._power_window
        w.append((self._t_session, power_w))
        while w[0][0] < self._t_session - 3.0:
            w.popleft()
        return sum(p for _, p in w) / len(w)

    def _select_route(self, route_id: str, previous: str) -> None:
        """LOADING, lecture de la couche route du .world, puis READY (contrat §7, étape 6)."""
        self._set_state("LOADING")
        try:
            if route_id == "demo":
                ensure_demo_world(self.routes_root)   # parcours de démonstration commun
            world = load_world(find_world(route_id, self.routes_root))
        except WorldError as exc:
            log.error("Parcours « %s » refusé : %s", route_id, exc)
            self.server.send_error(exc.code, str(exc))
            self._set_state(previous)
            return
        self.route = world.route
        self._world_src = (world.route, world.path, world.manifest)
        self._track = self._track_of(world)
        self._build_wind()
        self._segments = world.segments
        self.erg = None
        self._sync_erg_state()
        self.state.route_id = route_id
        self.state.route_length_m = world.route.length_m
        self.physics.place(0.0)
        # la trame aussi : sinon, jusqu'au départ, elle gardait la position de la séance d'avant et l'engine
        # préparait le décor là-bas (cycliste et décor figés à la 2e partie, 15 novembre)
        self.state.t, self.state.s, self.state.v = 0.0, 0.0, 0.0
        self.state.dir = None
        self._set_session_clock(0.0)
        log.info("Parcours « %s » chargé : %.0f m, type %s", route_id, world.route.length_m,
                 world.route.type)
        if self.cfg.wind.mode == "local":
            self._build_wind()   # vent du jour au départ de ce parcours (lot P33)
        self._set_state("READY")

    def _select_workout(self, workout_id: Any) -> None:
        """Choisit l'entraînement du prochain `start` ; null revient au SIM (contrat §4)."""
        self._workout_id = None
        if workout_id is None or str(workout_id) == "":
            self._workout = None
            log.info("Aucun entraînement : mode SIM.")
            return
        try:
            self._workout = self._load_workout(str(workout_id))
        except WorkoutError as exc:
            self._workout = None
            log.error("Entraînement « %s » refusé : %s", workout_id, exc)
            self.server.send_error("workout_invalid", f"Entraînement « {workout_id} » invalide : {exc}")
            return
        self._workout_id = str(workout_id)
        w = self._workout
        log.info("Entraînement « %s » choisi : %d blocs, %.0f s.", w.name, len(w.blocks), w.duration_s)

    def _load_workout(self, workout_id: str) -> Workout:
        """Entraînement de la bibliothèque, ou test de FTP (`ftp_test:ramp`, lot O10)."""
        kind = ftp_test_kind(workout_id)
        if kind:
            return ftp_test_workout(kind, self.cfg.rider.ftp_w)
        return load_workout(workout_path(self.workouts_dir, workout_id))

    def _watch_ramp(self) -> None:
        """Surveille la fin de la rampe pendant une séance de test par paliers (lot O10)."""
        ramp = self._workout is not None and ftp_test_kind(self._workout_id) == "ramp"
        self._ramp_watch = RampWatch(self._workout) if ramp else None

    def _end_ramp(self, reason: str) -> None:
        """Fin de la rampe : retour au calme (5 min à 100 W) au lieu d'un arrêt net."""
        assert self.erg is not None
        why = {"cadence": "cadence sous 50 tr/min", "power": "puissance sous 80 % de la cible",
               "abandon": "abandon"}[reason]
        log.info("Test de FTP : fin de la rampe au palier de %d W (%s), retour au calme.",
                 self.erg.block.start_w or 0, why)
        self.erg.goto(cooldown_index(self.erg.workout))
        self._sync_erg_state()

    def _bias_locked(self) -> bool:
        """Vrai pendant les paliers de la rampe d'un test de FTP : + et − n'y changent pas la cible."""
        wk = self._workout_erg()
        return wk is not None and self._ramp_watch is not None and self._ramp_watch.active(wk)

    def _workout_erg(self) -> ErgController | None:
        """Contrôleur de l'entraînement en cours (None en SIM et en ERG d'une session libre)."""
        return self.erg if isinstance(self.erg, ErgController) else None

    def _set_ride_mode(self, args: dict, st: str) -> None:
        """Bascule SIM, ERG libre ou ERG cadence pendant une session libre (lot O18, révision 1.5).

        `mode` : `sim`, `erg` ou `cadence` ; `target_w` (ERG) et `cadence_rpm` (cadence) facultatifs :
        sans eux, la cible en cours, sinon la mesure (puissance des 3 dernières secondes, cadence)."""
        if st not in ("RUNNING", "PAUSED"):
            self.server.send_error("busy", "Changement de mode possible seulement pendant une séance.")
            return
        if self.rogue is not None or self._workout_erg() is not None:
            self.server.send_error("busy", "Changement de mode impossible pendant un entraînement ou une run.")
            return
        if self.wtf is not None and args.get("mode") != "sim":
            self.server.send_error("busy", "Le mode WTF se joue en SIM seulement.")
            return
        if self.survivor is not None and args.get("mode") != "sim":
            self.server.send_error("busy", "Le Dernier survivant se joue en SIM seulement.")
            return
        if self.grandprix is not None and args.get("mode") != "sim":
            self.server.send_error("busy", "Le Grand Prix des objets se joue en SIM seulement.")
            return
        if self.track_event is not None and args.get("mode") != "sim" and not self._track_erg():
            self.server.send_error("busy", "Les épreuves de piste se courent en SIM (la séance libre accepte l'ERG).")
            return
        mode = args.get("mode")
        if mode not in ("sim", "erg", "cadence"):
            self.server.send_error("bad_args", "set_ride_mode attend 'mode' : sim, erg ou cadence")
            return
        nums: dict[str, float | None] = {}
        for key in ("target_w", "cadence_rpm"):
            raw = args.get(key)
            if raw is not None and (isinstance(raw, bool) or not isinstance(raw, (int, float))
                                    or not math.isfinite(raw)):
                self.server.send_error("bad_args", f"set_ride_mode : '{key}' doit être un nombre")
                return
            nums[key] = None if raw is None else float(raw)
        cur = self.erg
        ftp = self.cfg.rider.ftp_w
        self._ramp_watch = None   # rampe d'un test de FTP déjà terminé : plus rien à surveiller
        self.state.workout_done = None   # mode choisi à la pause : le cycliste continue, plus d'invite
        if mode == "sim":
            self.erg = None
            self._grade_sent = 0.0   # la pente reprend depuis 0 % avec la limitation de variation
        elif mode == "erg":
            w = nums["target_w"]
            if w is None:
                w = cur.target_w if cur is not None else start_power(self.state.power_3s, ftp)
            self.erg = FreeErg(w)
        else:
            w = cur.target_w if cur is not None else start_power(self.state.power_3s, ftp)
            rpm = nums["cadence_rpm"]
            if rpm is None:
                rpm = cur.cadence_target if isinstance(cur, CadenceLock) else start_cadence(self.state.cadence)
            self.erg = CadenceLock(rpm, w, ftp)
        if self.erg is not None:
            self.erg.paused = st == "PAUSED"
        log.info("Mode de la séance : %s%s.", mode.upper(),
                 f", cible {self.erg.target_w} W" if self.erg is not None else "")
        self._sync_erg_state()

    def _u_turn_refusal(self, from_state: str = "PAUSED") -> str | None:
        """Raison d'un refus du demi-tour (lot N17), None s'il est possible : séance dans l'état `from_state`
        (PAUSED pour la commande de l'écran de pause, RUNNING pour Y maintenu) sur un parcours, hors run,
        monde ouvert et courses à arches ou à distance fixée."""
        if self.state.session_state != from_state or self._start_gate is not None:
            return ("Demi-tour seulement depuis l'écran de pause." if from_state == "PAUSED"
                    else "Demi-tour seulement en roulant.")
        if self.rogue is not None or self.route is None:
            return "Pas de demi-tour pendant une run Cyber-Rogue."
        if (self.survivor is not None or self.grandprix is not None) and self.state.arrival is None:
            # lot RT2 : une fois l'arrivée passée, la course est finie pour le cycliste, il repart au calme
            return "Pas de demi-tour pendant une course à élimination ou un Grand Prix."
        if self.track_event is not None:   # la distance de l'épreuve ne se compte que dans le sens de la piste
            return "Pas de demi-tour pendant une épreuve de piste."
        if self._chain is not None and self._chain.phase == chain_mod.PHASE_WARP:
            return "Pas de demi-tour pendant le passage au parcours suivant."
        if not self.route.is_loop and self.physics.direction > 0 and self.physics.s <= 0.0:
            return "Déjà au départ du parcours."
        return None

    def _u_turn(self, st: str) -> None:
        """Commande `u_turn` (révision 1.9, lot N17) : même position, sens inversé, vitesse remise à 0 ; la
        séance reste en pause. Refus : `error` `busy`."""
        reason = self._u_turn_refusal()
        if reason is not None:
            log.warning("Demi-tour refusé (%s) : %s", st, reason)
            self.server.send_error("busy", reason)
            return
        self.physics.u_turn()
        self.state.v = 0.0
        if self.race is not None:
            self.race.pause("user")   # passage en cours annulé, comme une pause voulue
        self._note_u_turn()

    def _u_turn_riding(self) -> bool:
        """Y maintenu en roulant (spécification générale §7.1, révision 1.11) : demi-tour sans s'arrêter, même
        position, sens inversé, vitesse gardée (le trainer ne voit qu'une pente qui change de signe). Renvoie faux
        quand le demi-tour n'est pas possible ici : Y maintenu vaut alors Y court (pause)."""
        reason = self._u_turn_refusal("RUNNING")
        if reason is not None:
            log.info("Y maintenu sans demi-tour (%s) : pause.", reason)
            return False
        self.physics.u_turn(keep_speed=True)
        if self.race is not None:
            self.race.pause("user")   # passage de segment ou de sprint en cours annulé, comme à la pause
        self._note_u_turn()
        return True

    def _u_turn_at_end(self, route: Route) -> bool:
        """Bout d'un parcours en ligne : demi-tour automatique sans s'arrêter, comme Y maintenu, au lieu de couper
        la séance. Pendant un entraînement ERG ou un test de FTP (lot N26), l'entraînement continue ; sinon (lot RT2,
        fin commune, choix du propriétaire du 21 novembre) l'arrivée est annoncée (`state.arrival`, une seule fois)
        et le cycliste continue au calme jusqu'à « Terminer et enregistrer ». Vrai si le demi-tour est fait ; faux
        quand il est refusé (Cyber-Rogue, course à élimination ou Grand Prix encore en cours) : l'arrivée termine
        alors la séance."""
        if self._u_turn_refusal("RUNNING") is not None:
            return False
        workout = isinstance(self.erg, ErgController)
        if not workout:
            self._set_arrival("route")
        self.physics.s = min(max(self.physics.s, 0.0), route.length_m)   # pas au-delà du bout de la route
        self.physics.u_turn(keep_speed=True)
        if self.race is not None:
            self.race.pause("user")   # passage de segment ou de sprint en cours annulé, comme Y maintenu
        if workout:
            log.info("Bout du parcours pendant l'entraînement « %s » : demi-tour automatique.",
                     self.erg.workout.name)
        else:
            log.info("Bout du parcours : arrivée, demi-tour automatique pour rouler au calme (lot RT2).")
        self._note_u_turn()
        return True

    def _set_arrival(self, kind: str, place: int | None = None, of: int | None = None) -> None:
        """Issue de la séance connue (lot RT2, révision 1.34) : `state.arrival` {kind, place, of}, posé une seule
        fois par séance, gardé jusqu'à la fin (et copié dans le bilan). `kind` : `route` (bout d'un parcours en
        ligne), `workout` (entraînement fini), `grandprix` ou `race` (arrivée du cycliste). La séance continue."""
        if self.state.arrival is not None:
            return
        self.state.arrival = {"kind": kind, "place": place, "of": of}
        log.info("Arrivée (%s)%s : la séance continue au calme jusqu'à « Terminer et enregistrer ».", kind,
                 f", {place}e sur {of}" if place is not None else "")

    def _note_u_turn(self) -> None:
        """Sens du parcours dans `state`, événement `u_turn` au journal (communs à la pause et à Y maintenu)."""
        d = self.physics.direction
        self.state.dir = -1 if d < 0 else None
        if self._rec:
            self._rec.u_turn(time.time(), self.physics.s, self.physics.distance, d)
        log.info("Demi-tour à %.0f m (%.0f m parcourus) : %s.", self.physics.s, self.physics.distance,
                 "à rebours" if d < 0 else "dans le sens du parcours")

    # --- enchaînement de parcours en session libre (série PE, lot PE1b, chain.py) -------------------

    def _chain_refusal(self) -> str | None:
        """Code du refus d'enchaîner maintenant (`chain.REFUSALS`), None quand « Enchaîner » est proposé : session
        libre sans entraînement ni bot, arrivée d'un parcours en ligne passée (`state.arrival` = `route`)."""
        ch = self._chain
        if ch is None or self.state.session_state != "RUNNING":
            return "not_free"
        why = chain_mod.refusal(chain_mod.ChainContext(
            start_mode=self._chain_mode or "", rogue=self.rogue is not None,
            league=self._league_run is not None, workout_running=isinstance(self.erg, ErgController),
            route_is_loop=bool(self.route is not None and self.route.is_loop), bots=bool(self.bots)))
        if why is None and ch.phase is None and (self.state.arrival or {}).get("kind") != "route":
            return "not_arrived"
        return why

    def _sync_chain_state(self) -> None:
        """Objet `chain` de la trame (lot PE1b) : bouton « Enchaîner », liste « Parcours suivant », hyperespace."""
        ch = self._chain
        self.state.chain = None if ch is None else ch.to_state(self._chain_refusal() is None)

    def _chain_refused(self, why: str) -> None:
        log.info("Enchaînement refusé (%s) : %s", why, chain_mod.REFUSALS[why])
        self.server.send_error("busy", chain_mod.REFUSALS[why])

    def _chain_command(self, name: str, args: dict, st: str) -> None:
        """`chain_open` (liste « Parcours suivant »), `chain_cancel` (retour à l'arrivée), `chain_route`
        (parcours choisi : hyperespace, parcours lu dans un fil). Refus : `error` `busy` avec la raison écrite."""
        ch = self._chain
        if name == "chain_cancel":
            if ch is not None:
                ch.cancel()
                self._sync_chain_state()
            return
        if ch is None or st != "RUNNING":
            self._chain_refused("not_free")
            return
        if name == "chain_open":
            why = None if ch.phase == chain_mod.PHASE_WARP else self._chain_refusal()
            if why is not None:
                self._chain_refused(why)
                return
            self._spawn(self._chain_open(ch))
            return
        rid = args.get("route_id")
        why = ch.choose(rid) if isinstance(rid, str) and rid else "no_route"
        if why is not None:
            self._chain_refused(why)
            return
        self._chain_warp_t = self._t_session
        log.info("Enchaînement : « %s » choisi après %d parcours, hyperespace.", rid, len(ch.legs))
        self._sync_chain_state()
        self._spawn(self._chain_load(ch, rid))

    async def _chain_open(self, ch: chain_mod.ChainSession) -> None:
        from .catalog import list_routes

        try:
            entries = await asyncio.to_thread(list_routes, self.routes_root, self.gpx_dir or GPX_DIR)
        except Exception:
            log.exception("Enchaînement : catalogue des parcours illisible.")
            entries = []
        if self._chain is not ch or self.state.session_state != "RUNNING":
            return   # séance finie ou mise en pause pendant la lecture du catalogue
        why = ch.open_choice(entries)
        if why is not None:
            self._chain_refused(why)
        self._sync_chain_state()

    async def _chain_load(self, ch: chain_mod.ChainSession, route_id: str) -> None:
        """Lit le parcours choisi hors de la boucle à 50 Hz, puis le met à la place de l'ancien."""
        def read() -> Any:
            if route_id == "demo":
                ensure_demo_world(self.routes_root)
            return load_world(find_world(route_id, self.routes_root))

        try:
            world = await asyncio.to_thread(read)
        except (WorldError, OSError) as exc:
            log.error("Enchaînement : parcours « %s » illisible : %s", route_id, exc)
            if self._chain is ch:
                ch.fail()
                self.server.send_error(getattr(exc, "code", "route_invalid"), str(exc))
                self._sync_chain_state()
            return
        if self._chain is not ch or ch.phase != chain_mod.PHASE_WARP or ch.target != route_id or \
                self.state.session_state not in ("RUNNING", "PAUSED"):
            return   # séance finie pendant la lecture : rien à changer
        self._chain_swap(route_id, world)

    def _chain_swap(self, route_id: str, world: Any) -> None:
        """Nouveau parcours à la place de l'ancien, séance et journal gardés : départ à 0 m dans le sens du
        parcours, distance et vitesse gardées ; segments et records repartent à l'arrivée du décor."""
        race = self.race
        if race is not None:   # passages et maillots de l'ancien parcours au journal, records écrits
            if self._rec:
                for line in race.take_journal() + race.jersey_lines():
                    self._rec.game(line)
            if race.book_dirty:
                race.book_dirty = False
                self._save_records(race.book)
        self.race = self.traffic = self.road_cyclists = None
        self.route = world.route
        self._world_src = (world.route, world.path, world.manifest)
        self._track = self._track_of(world)
        self._segments = world.segments
        v = self.physics.v
        self.physics.place(0.0, self.physics.distance, 1)
        self.physics.v = v   # on ne s'arrête pas (demande du 22 novembre)
        st = self.state
        st.route_id, st.route_length_m = route_id, world.route.length_m
        st.s, st.dir, st.arrival = 0.0, None, None
        self._build_wind()
        self._chain_swapped = True
        log.info("Enchaînement : « %s » chargé (%.0f m), attente du décor (%.0f m parcourus).", route_id,
                 world.route.length_m, self.physics.distance)

    def _chain_tick(self) -> None:
        """Fin de l'hyperespace : au moins `WARP_S` secondes, puis décor du nouveau parcours prêt dans l'engine
        (`scene_ready`) ou attente `[depart] attente_decor_s` dépassée. Ligne `chain` au journal (tour du FIT)."""
        ch = self._chain
        if ch is None:
            return
        if self._chain_swapped and ch.phase == chain_mod.PHASE_WARP:
            waited = self._t_session - self._chain_warp_t
            ready = self._scene_route == ch.target or waited >= float(self.cfg.depart.attente_decor_s)
            if waited >= chain_mod.WARP_S and ready:
                self._chain_swapped = False
                line = ch.arrive(time.time(), self.physics.distance)
                if self._rec:
                    self._rec.game(line)
                self._new_race(classic=True, game_mode=self._chain_mode)
                log.info("Enchaînement : parcours n° %d « %s » commencé à %.0f m de séance.", line["leg"],
                         line["route_id"], self.physics.distance)
        self._sync_chain_state()

    def _skip_block(self) -> None:
        assert isinstance(self.erg, ErgController)
        if self._ramp_watch and self._ramp_watch.abandon(self.erg):
            self._end_ramp("abandon")   # pendant la rampe, le saut de bloc vaut abandon du test
            return
        self.erg.skip()
        log.info("Bloc suivant demandé.")
        self._sync_erg_state()

    def _sync_erg_state(self) -> None:
        """Recalcule `mode` et l'objet `erg` ; termine l'entraînement après son dernier bloc.

        La séance continue alors en parcours libre : `workout_done` (contrat IPC §3) demande à l'engine
        d'afficher l'invite « Y puis A maintenu pour terminer et enregistrer » jusqu'à la fin de la
        séance ou un changement de mode par la pause (`set_ride_mode`)."""
        erg = self.erg
        if erg and erg.finished:
            log.info("Entraînement « %s » terminé : retour au mode SIM, parcours libre.", erg.workout.name)
            self.state.workout_done = {"workout_name": erg.workout.name}
            self._set_arrival("workout")
            self.erg = erg = None
            self._grade_sent = 0.0   # la pente reprend depuis 0 % avec la limitation de variation
        elif isinstance(erg, ErgController):
            self.state.workout_done = None   # entraînement en cours (nouvelle séance, reprise)
        self.state.mode = "ROGUE" if self.rogue is not None else ("ERG" if erg else "SIM")
        self.state.erg = erg.to_dict() if erg else None
        if self.state.erg is not None and self._bias_locked():
            self.state.erg["bias_locked"] = True   # test de FTP : + et − sans effet pendant la rampe
        if self.state.erg is not None and self._ramp_watch is not None and self._workout_erg() is not None:
            self.state.erg["ftp_test"] = "ramp"   # séance de test de FTP : rappels et FTP provisoire du HUD
            provisional = self._ramp_watch.provisional_ftp_w
            if provisional is not None:
                self.state.erg["ftp_provisional_w"] = provisional   # 75 % de la meilleure minute jusqu'ici

    def _on_engine_lost(self) -> None:
        self._scene_route = None   # engine relancé : son décor est à recharger (départ au pédalage, lot O36)
        if self.state.session_state == "RUNNING":
            log.warning("Engine perdu : pause automatique.")
            self._set_state("PAUSED", "engine_lost")

    # --- journal et FIT ----------------------------------------------------------------

    def _open_journal(self) -> None:
        from .plans import active_tag

        route_id = rogue_mode.JOURNAL_ROUTE_ID if self.rogue is not None else self.state.route_id
        self._rec = SessionRecorder(self.journal_dir, route_id,
                                    on_failure=self._on_recording_failure,
                                    workout_id=self._workout_id, source=self._journal_source(),
                                    progression=self.progress_svc.journal_header(equipped=self.rogue is None),
                                    profile=self.profile_ctx.journal_header(),
                                    plan=active_tag(self._workout_id, state_path=self.plan_state_path,
                                                    plans_dir=self.plans_dir, workouts_dir=self.workouts_dir))
        self._rec.event("start", time.time())
        self._device_up = self._device_states()   # état de départ : seuls les changements s'écrivent
        self._next_record = 0.0

    def _journal_source(self) -> str:
        """Origine de la séance écrite en tête du journal (progression, lot V2)."""
        d = self.cfg.drivers
        return journal_source(d.trainer, d.mock_replay)

    def _click_device(self, address: str) -> str:
        """Boîtier « + » ou « − » (lot N12) : d'après `click_address` et `click_minus_address`.

        Sans adresse configurée : adresse simulée du « + » en simulation ; sinon le premier
        boîtier vu est le « + », l'autre le « − ».
        """
        d = self.cfg.drivers
        addr = address.upper()
        if d.click_address:
            return "click_plus" if addr == d.click_address.upper() else "click_minus"
        if d.click_minus_address:
            return "click_minus" if addr == d.click_minus_address.upper() else "click_plus"
        if d.input == "sim":
            from .sim_scenarios import PLUS_ADDRESS
            return "click_plus" if addr == PLUS_ADDRESS else "click_minus"
        seen = self._click_seen.setdefault(addr, "click_plus" if not self._click_seen else "click_minus")
        return seen

    def _device_states(self) -> dict[str, bool]:
        """État des appareils d'après ce que la session connaît déjà (aucune entrée-sortie BLE)."""
        out: dict[str, bool] = {}
        status = getattr(self.driver, "status", None)
        if status is not None:
            out["trainer"] = status == "CONNECTED"
        elif hasattr(self.driver, "connected"):   # MockDriver
            out["trainer"] = bool(self.driver.connected)
        for p in self.inputs:
            if isinstance(p, ZwiftClickProvider):
                addr = str(getattr(p, "_conn_address", "?"))
                if addr != "?":   # boîtier jamais connecté : inconnu
                    key = self._click_device(addr)
                    out[key] = out.get(key, False) or p.status == "CONNECTED"
        if self.hr is not None:
            out["hr"] = bool(self.hr.connected)
        return out

    def _journal_devices(self) -> None:
        """Écrit une ligne `device` à chaque coupure ou retour (lot M4)."""
        if not self._rec:
            return
        states = self._device_states()
        if states == self._device_up:
            return
        now = round(time.time(), 3)
        for dev, up in states.items():
            before = self._device_up.get(dev)
            if before is not None and before != up:
                self._rec.device(dev, "up" if up else "down", now)
        self._device_up = states

    def _fit_done(self, summary: dict | None, path: Path | None, error: str | None) -> None:
        """Fin d'un export FIT fait hors de la boucle (revue S1-02), dans le fil de la boucle : en cas d'échec,
        le bilan ne cite plus de fichier et l'engine reçoit la même erreur qu'avant."""
        if error is None:
            return
        if isinstance(summary, dict):
            summary["fit_path"] = None
        self.server.send_error("recording_failed", f"FIT non produit : {error}")

    def _on_recording_failure(self, exc: Exception) -> None:
        """Panne d'écriture du journal : erreur à l'écran et pause (contrat IPC §6)."""
        self.server.send_error("recording_failed", f"Écriture du journal impossible : {exc}")
        if self.state.session_state in ("RUNNING", "PAUSED"):
            self._set_state("PAUSED", "recording_failed")

    def _finish(self, save: bool, final_state: str = "FINISHED", ts: float | None = None) -> None:
        summary = None
        journal: str | None = None
        journal_path: Path | None = None
        records_done: list[dict] | None = []
        fit_job = fit_path = None
        # Modes posés sur la route (lot IM2), en trois temps, chacun dans l'ordre fixe de la table des modes :
        # objet retiré de la séance et `end` (champ de la trame vidé, bots remis, journal du Grand Prix), puis
        # `finish` (journal, record de la piste), puis `summary` (sections du bilan, plus bas).
        ctx = self._mode_ctx
        self.state.dir = None   # séance finie : le bilan et les menus repartent dans le sens du parcours (lot N17)
        ended: list[tuple[Any, Any]] = []
        for mode in game_modes.ROAD_MODES:
            obj = ctx.take_mode_object(mode.attr)
            mode.end(ctx, obj)
            ended.append((mode, obj))
        self._log_gravel()
        results = {mode.id: mode.finish(ctx, obj, save) for mode, obj in ended if obj is not None}
        played = {mode.id: obj for mode, obj in ended}
        survivor, grandprix, track_ev = played["survivor"], played["grandprix"], played["track"]
        elo_line = self._elo_finish(survivor, grandprix, track_ev, save)   # lot BOT-elo
        league_line, league_elo = self._league_finish(survivor, grandprix, track_ev, save)   # lot CH3 : manche de la ligue
        if league_elo is not None:
            elo_line = league_elo
        bots_effort = self._bots_effort_summary()   # lot GP-niv
        self._start_objective = None
        if self._rec:
            rec, self._rec = self._rec, None
            journal = rec.path.name if rec.path is not None else None
            journal_path = rec.path
            ftp_result = self._write_ftp_test(rec)
            if ftp_result is not None:
                self._ftp_result = ftp_result
            rogue_summary = None
            if self.rogue is not None:   # ligne `rogue_run` : l'expérience, les pièces et les statistiques la lisent
                rogue_summary = self.rogue.summary()
                rec.game(self.rogue.run_line(time.time()))
                self.progress_svc.use_lives(self.rogue.engine.lives_used)   # vies rattrapant une défaite (R9)
            fit_job, s, fit_error = rec.close_session(save, ts=ts, private_start_m=privacy_zone.radius_m(self.cfg))
            fit_path = None
            if fit_job is not None and not self.fit_in_background:
                fit_path, fit_error = fit_job.run()
            elif fit_job is not None:   # revue S1-02 : écrit dans un fil à part, le bilan annonce le chemin prévu
                fit_path = fit_job.path
            records, events = rec.records, rec.events
            records_done = records if self.rogue is None else None   # pas d'équipement en Cyber-Rogue (V5)
            if fit_error and save:
                self.server.send_error("recording_failed", f"FIT non produit : {fit_error}")

            summary = {
                "duration_s": round(s.timer_s, 1),
                "distance_m": round(s.distance_m, 1),
                "avg_power_w": round(s.avg_power or 0.0, 1),
                "fit_path": str(fit_path) if fit_path else None,
                **summary_extras(records, events, self.cfg.rider.ftp_w),
            }
            if rogue_summary is not None:   # lot R8 : bilan de la run
                summary["rogue"] = rogue_summary
            sections = {mode.summary_key: section for mode, obj in ended if obj is not None
                        and (section := mode.summary(obj, results[mode.id])) is not None}
            segments = sections.pop("segments", None)   # mode classique : après les compétitions, comme avant IM2
            summary.update(sections)   # wtf, survivor, gp, track
            if elo_line is not None:   # lot BOT-elo : cote avant, après, place
                summary["elo"] = elo_line
            if league_line is not None:   # lot CH3 : encart « Ligue d'hiver » du bilan
                summary["league"] = league_line
            if bots_effort is not None:   # lot GP-niv : effort visé par les bots et leur moyenne réelle
                summary["bots_effort"] = bots_effort
            if self.state.arrival is not None:   # lot RT2 : issue de la séance, titre commun du bilan
                summary["arrival"] = dict(self.state.arrival)
            if segments is not None:   # série T (lot T7, révision 1.4)
                summary["segments"] = segments
            if ftp_result is not None:   # lot O12 : résultat du test au bilan, pour `accept_ftp`
                summary["ftp_test"] = {"test": ftp_result.kind, "ftp_w": ftp_result.ftp_w,
                                       "previous_ftp_w": ftp_result.previous_ftp_w,
                                       "warnings": list(ftp_result.warnings), "reliable": ftp_result.reliable}
        self.state.summary = summary
        if fit_job is not None and fit_path is not None and self.fit_in_background:
            self.fit_exports.submit(fit_job, lambda path, error, bilan=summary: self._fit_done(bilan, path, error))
        self.erg = None
        self._ramp_watch = None
        if self.rogue is not None:
            self.rogue = None
            self.state.rogue = None
            self.state.gears_total, self.state.gear = self.gearing.n_gears, self.gearing.k
            self.physics.p = self._base_params   # l'équipement revient hors du Cyber-Rogue (lot V5)
        self._sync_erg_state()
        self._set_state(final_state)
        if journal is not None and final_state == "FINISHED":
            self._after_session(journal, records_done)
            self._after_session_collection()
            if journal_path is not None:
                self._after_session_power(journal_path)

    # --- fil rouge de la séance libre (lot FIL1) ---------------------------------------------

    def _start_fil_rouge(self, game_mode: str | None) -> None:
        """Fil rouge (`fil_rouge.py`) : séance libre seulement (ni mode de l'accueil, ni entraînement, ni run),
        réglage `ride.fil_rouge` mis."""
        self.fil_rouge = None
        if self.cfg.ride.fil_rouge != "on" or game_mode not in (None, "ride") or self._workout is not None \
                or self.rogue is not None:
            return
        self.fil_rouge = FilRouge(float(self.cfg.rider.ftp_w), seed=int(time.time()) & 0xFFFFFFFF)
        log.info("Fil rouge : une mission toutes les 2 à 3 min.")

    def _step_fil_rouge(self, dt: float, m: Any) -> None:
        """Un pas du fil rouge : mission jugée sur les mesures du pas ; annulée en ERG et pendant l'hyperespace."""
        fil = self.fil_rouge
        assert fil is not None
        warp = self._chain is not None and self._chain.phase == chain_mod.PHASE_WARP
        if self.state.mode == "ERG" or warp or self.route is None:
            fil.suspend()
            return
        route, s, d = self.route, self.physics.s, self.physics.direction

        def terrain() -> tuple[float, float]:
            return fil_rouge_mod.terrain_ahead(lambda x: d * route.grade_at(s + d * (x - s)), s)

        def rivals() -> list[Rival]:
            if d < 0:   # à rebours après un demi-tour : pas de chasse (les bots roulent dans le sens du parcours)
                return []
            return [Rival(str(b.id), float(b.s)) for b in self.bots
                    if getattr(b, "id", None) is not None and isinstance(getattr(b, "s", None), (int, float))]

        fil.step(FilInput(dt, s, m.power_w, m.cadence_rpm,
                          measures_ok=bool(m.connected) and not getattr(self.driver, "busy", False)),
                 terrain, rivals)

    # --- mode « What the fuck » (série WTF, lot WTF2) -----------------------------------

    def _wtf_table(self) -> wtf_rules.WtfTable:
        try:
            return wtf_rules.load_table(self.wtf_path)
        except wtf_rules.WtfError as exc:
            log.warning("Règles du mode WTF refusées, toutes actives : %s", exc)
            return wtf_rules.DEFAULT_TABLE

    def _start_wtf(self) -> None:
        """Séance en mode WTF : règles de `wtf.toml`, costumes des bots, ligne `wtf_start` au journal."""
        table = self._wtf_table()
        self.wtf = WtfMode(table, float(self.cfg.rider.ftp_w), replace(self._base_params),
                           seed=int(time.time()) & 0xFFFFFFFF)
        for bot in self.bots:
            self.wtf.bot_skin(bot.id)
        if self._rec:
            self._rec.game({"kind": "wtf_start", "ts": round(time.time(), 3), "rules": sorted(table.enabled)})
        log.info("Mode WTF : %d règle(s) active(s) sur %d.", len(table.enabled), len(wtf_rules.RULE_IDS))

    def _send_wtf_rules(self) -> None:
        table = self.wtf.table if self.wtf is not None else self._wtf_table()
        self.server.send_raw({"type": "wtf_rules", "v": 1, "rules": table.rules_list()})

    def _set_wtf_rule(self, args: dict) -> None:
        """Alias de `set_mode_option` pour le mode WTF (réponse `wtf_rules`, gardé une révision, lot GP2)."""
        rule, on = args.get("id"), args.get("on")
        if not isinstance(rule, str) or not isinstance(on, bool):
            self.server.send_error("bad_args", "set_wtf_rule attend 'id' (texte) et 'on' (vrai ou faux)")
            return
        if self._apply_wtf_rule(rule, on, "wtf_rule_invalid"):
            self._send_wtf_rules()

    def _apply_wtf_rule(self, rule: str, on: bool, code: str) -> bool:
        """Allume ou coupe une règle (écrit `wtf.toml`) ; prise en compte tout de suite pendant une séance."""
        try:
            table = self._wtf_table().with_rule(rule, on)
            wtf_rules.save_table(table, self.wtf_path)
        except wtf_rules.WtfError as exc:
            self.server.send_error(code, str(exc))
            return False
        except OSError as exc:
            self.server.send_error(code, f"règles non écrites : {exc}")
            return False
        if self.wtf is not None:
            self.wtf.table = table
        log.info("Mode WTF : règle %s %s.", rule, "allumée" if on else "coupée")
        return True

    def _fill_rogue_frame(self) -> None:
        """Partie `rogue` de la trame, par son adaptateur (lot IM1) ; gardée pour les tests et les outils."""
        game_modes.BY_ID["rogue"].fill_frame(self._mode_ctx)

    # --- mode « Dernier survivant » (série DS, lot DS2) ------------------------------------

    def _survivor_course(self) -> tuple[float | None, bool]:
        """Longueur du parcours et boucle, pour placer les arches (None : monde ouvert, sans fin)."""
        if self.route is None:
            return None, False
        return self.route.length_m, self.route.is_loop

    def _survivor_field(self, args: dict) -> list[Any] | None:
        """Plateau du mode d'après les réglages `[survivor]` ; None (rien ne démarre, `bad_args`) si
        un entraînement ERG est choisi, si `bots` est donné ou si le parcours est trop court."""
        from .bots import MAX_CONSTANT_BOTS

        sc = self.cfg.survivor
        if self._workout is not None or args.get("ftp_test") or args.get("plan_day"):
            self.server.send_error("bad_args", "Le Dernier survivant se joue sans entraînement ERG.")
            return None
        if args.get("bots") is not None:
            self.server.send_error("bad_args", "Le Dernier survivant compose lui-même ses adversaires.")
            return None
        try:
            survivor_mod.check_settings(sc.opponents, sc.spacing_km, sc.spread, sc.after_out,
                                        max_opponents=MAX_CONSTANT_BOTS)
            length, loop = self._survivor_course()
            survivor_mod.arch_positions(sc.opponents, sc.spacing_km, self.physics.s, self._segments, length, loop)
        except SurvivorError as exc:
            self.server.send_error("bad_args", f"Dernier survivant : {exc}")
            return None
        return self._profile_field(sc.opponents, sc.spread, "survivor")

    def _profile_field(self, opponents: int, spread: str, mode: str) -> list[Any]:
        """Plateau composé par le core (Dernier survivant, Grand Prix : `mode`) : profils tournants, niveaux étalés
        autour du réglage « Niveau des bots » (`survivor.plan_field`), puis cote Elo (`_elo_levels`)."""
        from .bots import ProfileBot

        plan = survivor_mod.plan_field(opponents, float(self.cfg.bots.level_pct), spread,
                                       CONFIG_BOUNDS[("bots", "level_pct")])
        plan = self._elo_levels(plan, mode)
        names = self._rival_names([p for p, _ in plan])
        params = PhysicsParams.from_config(self.cfg)
        return [ProfileBot(p, bot_id=f"bot{i + 1}", name=n, params=params, bike_mass_kg=self.cfg.bike.mass_kg,
                           s=self.physics.s, level_pct=lv)
                for i, ((p, lv), n) in enumerate(zip(plan, names))]

    def _start_survivor(self, restore: dict | None = None) -> None:
        """Arches et course de la séance qui commence (bots déjà calibrés par `_new_race`) ; `restore` : instantané
        de la course reprise après un plantage (lot RC1), arches et éliminations comprises, sans ligne au journal."""
        sc = self.cfg.survivor
        if restore is not None:
            self.survivor = SurvivorRace([float(a) for a in restore["arches"]],
                                         [(str(i), str(n), float(lv)) for i, n, lv in restore["bots"]],
                                         float(restore["spacing_km"]), seed=int(restore["seed"]))
            self.survivor.start(self._t_session, self._survivor_positions())
            race_resume.apply_survivor_state(self.survivor, restore)
            return
        length, loop = self._survivor_course()
        run = self._league_run   # lot CH3b : manche de la ligue, une arche par rival, écart réglé sur ~27 min
        opponents, spacing = (len(self.bots), run["spacing_km"]) if run is not None else (sc.opponents, sc.spacing_km)
        arches = survivor_mod.arch_positions(opponents, spacing, self.physics.s, self._segments, length, loop)
        self.survivor = SurvivorRace(arches, [(b.id, b.name, float(b.level_pct or 0.0)) for b in self.bots],
                                     float(spacing), seed=int(time.time()))
        self._survivor_out = {}
        self.survivor.start(self._t_session, self._survivor_positions())
        if self._rec:
            self._rec.game({"kind": "survivor_start", "ts": round(time.time(), 3), "opponents": opponents,
                            "spacing_km": spacing, "spread": sc.spread,
                            "arches": [round(a, 1) for a in arches]})
        self._league_start_line()
        log.info("Dernier survivant : %d adversaires, une arche tous les %d km.", opponents, spacing)

    def _survivor_positions(self) -> dict[str, tuple[float, float]]:
        pos = {b.id: (b.s, b.v) for b in self.bots}
        pos[SURVIVOR_ME] = (self.physics.s, self.physics.v)
        return pos

    def _unseen_ids(self) -> frozenset[str]:
        """Coureurs sous la marque `breakaway` : Échappée du cycliste (lot TT4), Furtif du Grand Prix, cycliste ou
        bot (lot GP4). Ils n'abritent personne et les bots ne suivent pas leurs attaques."""
        gp = self.grandprix
        out: set[str] = set()
        if (self.race and self.race.unseen()) or (gp is not None and gp.unseen(GP_ME)):
            out.add(bot_tactics.RIDER_ID)
        if gp is not None:
            out.update(b.id for b in self.bots if gp.unseen(b.id))
        return frozenset(out)

    def _gp_escorts(self, road: Sequence[tuple[tuple[float, float, float, float], float]] = ()) \
            -> list[traffic_mod.Vehicle]:
        """Voitures d'équipe en cours (lot GP4) : véhicule d'AS6 juste devant le coureur remorqué, à sa vitesse et
        sur sa ligne ; identifiant `tc<rang du coureur>`, court et stable (budget de la trame `state`). La voiture
        se glisse devant son coureur dès que la place est libre (aucun autre coureur sous sa carrosserie), puis y
        reste jusqu'à la fin de l'effet ; le coureur et sa voiture se placent d'un bloc (`_update_draft`)."""
        gp = self.grandprix
        if gp is None:
            return []
        where = {GP_ME: (self.physics.s, self.physics.v, self._lane.m)}
        where.update({b.id: (b.s, b.v, b.lane.m) for b in self.bots if getattr(b, "lane", None) is not None})
        look = draft_mod.BLOCK_LOOK_S
        ids = list(gp.racers)
        towed = dict(gp.escorts())
        self._escort_shown &= set(towed)
        out: list[traffic_mod.Vehicle] = []
        for rid, kind in sorted(towed.items()):
            if rid not in where:
                continue
            s, v, lane_m = where[rid]
            ahead = draft_mod.BIKE_LENGTH_M * 0.5 + ESCORT_GAP_M + traffic_mod.KINDS[kind]["length"] * 0.5
            car = traffic_mod.Vehicle(f"tc{ids.index(rid)}", kind, ESCORT_COLOR, s + ahead, 1, v, v, lane_m)
            if rid not in self._escort_shown:
                # Place libre sous tout le bloc coureur et voiture (`escort_block`), de la roue arrière du coureur au
                # pare-chocs avant, face aux vélos des autres et aux blocs déjà en route, maintenant et pendant
                # BLOCK_LOOK_S, à BLOCK_MIN_GAP_M près (lot PL1) : le coureur remorqué roule plus vite que celui
                # qu'il rattrape, la voiture n'apparaît ni sur lui ni pour passer sous lui une fraction de seconde après
                mine = self._footprint(s, lane_m, kind)
                if any(_footprints_meet(mine, v, self._footprint(o_s, o_m, towed.get(o) if o in self._escort_shown
                                                                  else None), o_v, look)
                       for o, (o_s, o_v, o_m) in where.items() if o != rid) \
                        or any(_footprints_meet(mine, v, foot, o_v, look) for foot, o_v in road):
                    continue          # place prise : la voiture attend derrière le coureur devant
                self._escort_shown.add(rid)
            out.append(car)
        return out

    @staticmethod
    def _footprint(s: float, lane_m: float, kind: str | None) -> tuple[float, float, float, float]:
        """Emprise d'un coureur (lot GP4) : (milieu, demi-longueur, écart à l'axe, demi-largeur), celle du bloc
        coureur et voiture quand sa voiture d'équipe roule devant lui (`kind`)."""
        lane = draft_mod.Lane(lane_m, lane_m)
        mid = escort_block(s, lane, kind, [])
        return mid, 0.5 * lane.length, lane_m, lane.half_width

    def _escort_kinds(self) -> dict[str, str]:
        """Coureurs dont la voiture d'équipe roule devant eux (lot GP4) et type de la voiture : eux seuls se placent
        et freinent au gabarit du bloc coureur et voiture (`escort_block`) ; celui dont la voiture attend que la
        place se libère reste un vélo."""
        gp = self.grandprix
        if gp is None:
            return {}
        return {rid: kind for rid, kind in gp.escorts() if rid in self._escort_shown}

    def _racing_bots(self) -> list[Any]:
        """Bots qui comptent pour l'abri : tous, sauf les éliminés du Dernier survivant."""
        if not self._survivor_out:
            return self.bots
        return [b for b in self.bots if b.id not in self._survivor_out]

    def _survivor_before_bots(self) -> None:
        """Consignes de survie des bots (lot DS3) avant leur pas."""
        hints = self.survivor.survival_hints() if self.survivor is not None else {}
        for bot in self.bots:
            if hasattr(bot, "survival"):
                bot.survival = hints.get(bot.id)

    def _step_retired_bot(self, bot: Any, dt: float) -> None:
        """Bot éliminé : il se range et ralentit jusqu'à 15 km/h, sans physique de course."""
        v = max(SURVIVOR_RETIRED_MPS, bot.physics.v - SURVIVOR_RETIRED_DECEL * dt)
        bot.physics.v = v
        bot.physics.s += v * dt
        bot.t += dt

    def _survivor_after_bots(self) -> None:
        """Passages des arches, éliminations, messages `elimination`, bots éliminés retirés après 10 s."""
        sv = self.survivor
        if sv is None:
            return
        for rid in sv.step(self._t_session, self._survivor_positions()):
            racer = sv.racers[rid]
            log.info("Dernier survivant : %s éliminé à l'arche %d.", "cycliste" if rid == SURVIVOR_ME else racer.name,
                     racer.out_arch)
            if rid == SURVIVOR_ME:
                if self.cfg.survivor.after_out == "end":
                    self._survivor_end_pending = True
            else:
                self._survivor_out[rid] = self._t_session
                for bot in self.bots:   # il se range au bas-côté ; les autres coureurs l'évitent (update_lanes)
                    if bot.id == rid and getattr(bot, "lane", None) is not None:
                        bot.lane.auto, bot.lane.home = False, SURVIVOR_OUT_LANE_M
        gone = {rid for rid, t0 in self._survivor_out.items() if self._t_session - t0 >= SURVIVOR_RETIRED_S}
        if gone:   # retirés sans toucher à l'abri en cours (pas de `_set_bots`, qui le remet à 0)
            self.bots = [b for b in self.bots if b.id not in gone]
            self._bot_cda = self._bot_cda_bases()
            for rid in gone:
                self._survivor_out.pop(rid)
        for msg in sv.due_results(self._t_session):
            self.server.send_raw(msg)
        if self._rec:
            for line in sv.take_journal():
                self._rec.game(line)

    # --- effort des bots en watts : écran Prêt et bilan (lot GP-niv) ----------------------------

    def _bots_effort_summary(self) -> dict | None:
        """`summary.bots_effort` : objectif, cible moyenne des bots à profil (% de la FTP, W, durée estimée) et
        leur puissance moyenne réelle ; None sans bot calibré sur un effort."""
        eff = self._bot_effort_now
        bots, self._effort_bots = self._effort_bots, []
        if eff is None or not bots:
            return None
        ftp = self.cfg.rider.ftp_w
        pct = sum(b.effort_target[0] for b in bots) / len(bots)
        dur = sum(b.effort_target[1] for b in bots) / len(bots)
        avgs = [b.avg_power_w for b in bots if b.avg_power_w is not None]
        return {"objective": eff.objective, "ftp_pct": round(pct, 1), "target_w": int(round(ftp * pct / 100.0)),
                "duration_s": int(round(dur)),
                "bots_avg_w": int(round(sum(avgs) / len(avgs))) if avgs else None}

    def _send_bots_preview(self, args: dict, cmd_id: int) -> None:
        """Réponse `bots_preview` (révision 1.22) : effort que viseront les bots de la course `mode` sur le parcours
        choisi, avec les réglages en cours (`objective` et `track` facultatifs), cote Elo comprise : objectif,
        % de la FTP, watts, durée estimée ; `power_w` null sans parcours chargé. Lot PP6b : `hold_s` (durée tenable
        à cette allure d'après la courbe du cycliste) et `my_time_s` (son temps à fond sur la course)."""
        from .bots import RefRider, RouteProfile, effort_target

        mode = args.get("mode", "ride")
        objective = args.get("objective")
        if mode not in START_MODES or (objective is not None and objective not in bot_effort.OBJECTIVES):
            self.server.send_error("bad_args", "bots_preview attend 'mode' (" + ", ".join(START_MODES)
                                   + ") et 'objective' facultatif (" + ", ".join(bot_effort.OBJECTIVES) + ")")
            return
        choice = None
        if mode == "track":
            tr = args.get("track")
            if not isinstance(tr, dict) or not isinstance(tr.get("event"), str):
                self.server.send_error("bad_args", "bots_preview : 'track' attend {event, réglages de l'épreuve}")
                return
            try:
                choice = (tr["event"], track_mod.check(tr["event"], {k: v for k, v in tr.items() if k != "event"}))
            except track_mod.TrackError as exc:
                self.server.send_error("bad_args", f"Épreuve de piste : {exc}")
                return
        effort = self._bot_effort(mode, choice, objective)
        level = float(self.cfg.bots.level_pct)
        counts = choice[0] in bot_elo.TRACK_EVENTS if choice else mode in bot_elo.MODES
        elo = None
        if self.cfg.bots.elo == "on" and counts:
            book = bot_elo.load(self._elo_path())
            lo, hi = CONFIG_BOUNDS[("bots", "level_pct")]
            level = min(max(level * bot_elo.level_factor(book.rating), lo), hi)
            elo = {"rating": int(round(book.rating)), "races": book.races}
        msg: dict[str, Any] = {"type": "bots_preview", "v": 1, "request_cmd_id": cmd_id, "mode": mode,
                               "objective": effort.objective, "ftp_pct": None, "power_w": None,
                               "duration_s": None, "elo": elo, "hold_s": None, "my_time_s": None}
        route = self.route
        if route is not None and getattr(route, "length_m", None):
            if self._preview_prof is None or self._preview_prof[0] != id(route):
                self._preview_prof = (id(route), RouteProfile(route))
            ftp = self.cfg.rider.ftp_w
            pct, dur = effort_target(self._preview_prof[1], RefRider(ftp, self._base_params), level, effort)
            msg.update({"ftp_pct": round(pct, 1), "power_w": int(round(ftp * pct / 100.0)),
                        "duration_s": int(round(dur))})
            # Lot PP6b : durée que tu tiens à l'allure des bots, et ton temps à fond sur cette course, lus sur ta
            # courbe (`Effort.curve`, courbe type sans séance) ; une épreuve à durée fixe n'a pas de temps prévu.
            msg["hold_s"] = int(round(bot_effort.hold_s(pct, effort.curve)))
            if not effort.duration_s:
                mine = replace(effort, objective="max")
                msg["my_time_s"] = int(round(effort_target(self._preview_prof[1], RefRider(ftp, self._base_params),
                                                           100.0, mine)[1]))
        self.server.send_raw(msg)

    # --- ligue d'hiver (série CH, lot CH3, révision 1.30) ---------------------------------------

    def _league_path(self) -> Path:
        """`ligue.json` à côté des records du profil (comme `elo.json`)."""
        return self.records_path.with_name(league.FILE_NAME)

    def _league_today(self) -> date:
        """Jour de la ligue : celui de l'horloge, jamais avant le dernier jour vu par la saison (`Season.seen`)."""
        today = datetime.fromtimestamp(time.time()).date()
        seen = self._league_seen
        return seen if seen is not None and seen > today else today

    def _league_load(self) -> "league.Season | None":
        """Saison du profil, mise à jour au jour (semaines passées simulées pour les rivaux) et réécrite si besoin."""
        season = league.load(self._league_path())
        if season is None:
            return None
        before = season.last_seen
        self._league_seen = season.seen(datetime.fromtimestamp(time.time()).date())
        if season.advance(self._league_today(), ratings=self._league_ratings_now(season)) or season.closed \
                or season.last_seen != before:
            try:
                league.save(self._league_path(), season)
            except OSError as exc:
                log.warning("Ligue d'hiver : mise à jour du jour non enregistrée dans %s (refaite au prochain "
                            "chargement) : %s", self._league_path().name, exc)
        return season

    def _league_ratings_now(self, season: "league.Season") -> dict[str, float]:
        """Cotes des rivaux pour simuler une semaine non courue : écart propre de la cote commune autour de la
        cote du cycliste (le tirage simulé ne compare que les rivaux entre eux)."""
        book = bot_elo.load(self._elo_path())
        return {r.key: book.bot_rating(r.key) for r in season.rivals}

    def _league_status_message(self, cmd_id: int) -> dict[str, Any]:
        """Réponse `league` à `league_status` : saison mise à jour au jour et palmarès (lecture des fichiers
        du profil, simulation des semaines non courues). Un appel à la fois (`_LEAGUE_IO`), hors boucle."""
        with _LEAGUE_IO:
            season = self._league_load()
            return league.status(season, self._league_today(), cmd_id,   # palmarès : lot CH6
                                 past=league.history(self._league_path(), season))

    def _send_league_status(self, cmd_id: int) -> None:
        """`league_status` calculé dans un fil (bandeau « Core non joignable » du 28 novembre : ~0,3 s avec un
        vrai profil, dans la boucle à 50 Hz, à chaque copie de la commande) ; sur place hors boucle (essais)."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self.server.send_raw(self._league_status_message(cmd_id))
            return

        async def send() -> None:
            try:
                msg = await asyncio.to_thread(self._league_status_message, cmd_id)
            except Exception:
                log.exception("Erreur pendant league_status (cmd_id=%d)", cmd_id)
                return
            self.server.send_raw(msg)

        self._spawn(send())

    def _on_league_command(self, name: str, cmd_id: int) -> None:
        """`league_status` : état de la saison ; `league_new` : nouvelle saison (refusée si une saison court)."""
        if name == "league_status":
            self._send_league_status(cmd_id)
            return
        with _LEAGUE_IO:
            self._league_new(cmd_id)

    def _league_new(self, cmd_id: int) -> None:
        """`league_new` : nouvelle saison, refusée si une saison court ; réponse `league`."""
        season = self._league_load()
        if season is not None and not season.closed:
            self.server.send_error("bad_args", "Ligue d'hiver : une saison est déjà en cours.")
            return
        roster = rivals.load(self._rivals_path())   # mêmes rivaux que les autres modes (lot R4)
        previous = season
        season = league.new_season(self._league_today(), previous=previous, roster=roster)
        try:
            if previous is not None:   # saison close gardée à part, classement et trophée compris (revue F1-07)
                league.save(league.archive_path(self._league_path(), previous.number), previous)
            rivals.save(self._rivals_path(), roster)   # rivaux d'abord : jamais une saison sans ses rivaux
            league.save(self._league_path(), season)
        except OSError as exc:
            self.server.send_error("bad_args", f"Ligue d'hiver : saison non enregistrée ({exc}).")
            return
        log.info("Ligue d'hiver : saison %d créée (du %s au %s).", season.number, season.start,
                 season.end_day(self._league_today()))
        if self._rec:
            self._rec.game({"kind": "league_new", "ts": round(time.time(), 3), "number": season.number})
        self.server.send_raw(league.status(season, self._league_today(), cmd_id,   # palmarès : lot CH6
                                           past=league.history(self._league_path(), season)))

    def _league_classic(self, args: dict, cmd_id: int) -> None:
        """`league_classic` (lot CH5) : `day` = « AAAA-MM-JJ » (un samedi ou un dimanche de la saison, pas passé) ou
        null (date retirée) ; réponse `league`. Une date choisie s'inscrit dans « Prochaine course » de la séance
        conseillée (type « championnat », plan §3.4), sauf si une autre course est déjà annoncée avant elle."""
        season = self._league_load()
        today = self._league_today()
        raw = args.get("day")
        try:
            day = date.fromisoformat(raw) if raw is not None else None
        except (TypeError, ValueError):
            self.server.send_error("bad_args", f"Ligue d'hiver : date de la classique invalide : {raw!r}.")
            return
        if season is None:
            self.server.send_error("bad_args", "Ligue d'hiver : pas de saison en cours.")
            return
        old = season.classic_day
        try:
            season.choose_classic(day, today)
            league.save(self._league_path(), season)
        except (league.LeagueError, OSError) as exc:
            self.server.send_error("bad_args", f"Ligue d'hiver : classique non datée ({exc}).")
            return
        log.info("Ligue d'hiver : classique %s.", f"le {day}" if day else "sans date")
        self._league_classic_coach(old, day, today)
        self.server.send_raw(league.status(season, today, cmd_id, past=league.history(self._league_path(), season)))

    def _league_pause(self, args: dict, cmd_id: int) -> None:
        """`league_pause` (lot CH8, plan §3.1) : `paused` = true met la saison en pause (le calendrier gèle par
        semaines entières), false la reprend (au-delà de 4 semaines gelées en tout, la saison est close sans
        trophée) ; réponse `league`."""
        want = args.get("paused")
        if not isinstance(want, bool):
            self.server.send_error("bad_args", "Ligue d'hiver : pause attendue (paused vrai ou faux).")
            return
        if self._league_run is not None:   # le résultat d'une manche en cours serait refusé à l'arrivée
            self.server.send_error("bad_args", "Ligue d'hiver : pause impossible pendant une manche.")
            return
        season = self._league_load()
        if season is None:
            self.server.send_error("bad_args", "Ligue d'hiver : pas de saison en cours.")
            return
        today = self._league_today()
        try:
            season.pause(today) if want else season.resume(today)
            league.save(self._league_path(), season)
        except (league.LeagueError, OSError) as exc:
            self.server.send_error("bad_args", f"Ligue d'hiver : pause non changée ({exc}).")
            return
        log.info("Ligue d'hiver : saison %s.", "mise en pause" if want else
                 ("close après une longue pause" if season.closed == "pause" else "reprise"))
        if self._rec:
            self._rec.game({"kind": "league_pause", "ts": round(time.time(), 3), "paused": want,
                            "closed": season.closed})
        self.server.send_raw(league.status(season, today, cmd_id, past=league.history(self._league_path(), season)))

    def _league_classic_coach(self, old: date | None, day: date | None, today: date) -> None:
        """« Prochaine course » de la séance conseillée suit la date de la classique (lot CH5) : écrite si aucune
        course à venir n'est annoncée avant elle, effacée si c'était l'ancienne date de la classique."""
        from . import coach

        path = self._league_path().with_name(coach.advice_path().name)   # `conseil.json` du même profil
        try:
            saved = coach.saved_race(path)
            ours = saved is not None and old is not None and saved == (old, "championnat")
            if day is not None and (ours or saved is None or saved[0] < today or saved[0] > day):
                coach.save_next_race(coach.parse_race(day.isoformat(), "championnat", today), path)
            elif day is None and ours:
                coach.clear_next_race(path)
        except (coach.CoachError, OSError) as exc:
            log.warning("Ligue d'hiver : prochaine course du conseil non mise à jour : %s", exc)

    def _league_field(self, args: dict, mode: str | None) -> list[Any] | None:
        """Plateau de la manche de la semaine : les 11 rivaux dans l'ordre de la saison, niveau = « Niveau des
        bots » × facteur de leur cote de manche (`league.round_ratings`, 10 % de chances de victoire) ; None (rien
        ne démarre, `bad_args`) sans saison, manche déjà courue, mode qui n'est pas celui de la manche, mode pas
        encore branché, ERG, `bots` donné ou parcours qui ne s'y prête pas."""
        from .bots import ProfileBot

        with _LEAGUE_IO:   # le fil de `league_status` peut réécrire `ligue.json` au même moment
            season = self._league_load()
        today = self._league_today()
        classic = bool(args.get("classic"))   # lot CH5 : la classique de 1 h 30, à la date choisie
        if classic:
            if season is None or not season.classic_open(today):
                self.server.send_error("bad_args", "Ligue d'hiver : la classique n'est pas ouverte aujourd'hui "
                                       "(date pas encore venue, pas choisie ou classique déjà courue).")
                return None
            index = league.CLASSIC_INDEX
            rnd = league.CLASSIC
        else:
            index = season.current_round(today) if season is not None else None
            if season is None or index is None:
                self.server.send_error("bad_args", "Ligue d'hiver : pas de manche à courir cette semaine.")
                return None
            rnd = league.ROUNDS[index]
        if classic and mode != rnd.mode:
            self.server.send_error("bad_args", "Ligue d'hiver : la classique se court en mode race.")
            return None
        if mode != rnd.mode or rnd.mode not in league.PLAYABLE_MODES:
            self.server.send_error("bad_args", f"Ligue d'hiver : la manche {index + 1} ({rnd.title}) "
                                   + ("n'est pas encore jouable." if rnd.mode not in league.PLAYABLE_MODES
                                      else f"se court en mode {rnd.mode}."))
            return None
        if self._workout is not None or args.get("ftp_test") or args.get("plan_day") or args.get("bots") is not None:
            self.server.send_error("bad_args", "Ligue d'hiver : la manche compose elle-même ses adversaires, sans ERG.")
            return None
        route = self.route
        if classic and (route is None or self._track is not None
                        or (not route.is_loop and route.length_m < league.CLASSIC_MIN_LINE_M)):
            self.server.send_error("bad_args", "Ligue d'hiver : la classique se court sur une boucle ou sur un "
                                   f"parcours en ligne d'au moins {league.CLASSIC_MIN_LINE_M / 1000:.0f} km.")
            return None
        if route is None or (rnd.terrain == "boucle" and not route.is_loop):
            self.server.send_error("bad_args", f"Ligue d'hiver : la manche {index + 1} se court sur une boucle.")
            return None
        if rnd.terrain == "piste" and self._track is None:   # lot CH3b : l'élimination, au vélodrome seul
            # (une manche de route reste permise sur une piste : boucle d'essai du Grand Prix du banc des menus)
            self.server.send_error("bad_args", f"Ligue d'hiver : la manche {index + 1} se court sur un vélodrome.")
            return None
        problem = self._league_mode_problem(rnd)
        if problem is not None:
            self.server.send_error("bad_args", f"Ligue d'hiver : {problem}.")
            return None
        if rnd.terrain == "arrivee_cote" and route.is_loop:   # revue F1-05 : terrain de la manche contrôlé
            self.server.send_error("bad_args", f"Ligue d'hiver : la manche {index + 1} se court sur un parcours en ligne.")
            return None
        book = bot_elo.load(self._elo_path())
        ratings = league.round_ratings(season, rnd, book.rating, book.offsets)
        factors = league.level_factors(ratings)
        lo, hi = CONFIG_BOUNDS[("bots", "level_pct")]
        base = float(self.cfg.bots.level_pct)
        objective = self._start_objective or self.cfg.bots.objective
        speed = route_stats_mod.steady_speed(self.cfg.rider.ftp_w * bot_effort.share_pct(objective) / 100.0, 0.0)
        if classic:
            laps = league.laps_for(route.length_m, speed, league.CLASSIC_TARGET_S, league.CLASSIC_LAPS) \
                if route.is_loop else 1
        else:
            laps = league.laps_for(route.length_m, speed) if route.is_loop else 1
        self._league_run = {"index": index, "ratings": ratings, "laps": laps, "mode": rnd.mode, "classic": classic,
                            "spacing_km": league.survivor_spacing_km(speed),
                            "keys": {f"bot{i + 1}": r.key for i, r in enumerate(season.rivals)}, "number": season.number,
                            "easy": objective in league.EASY_OBJECTIVES,
                            "day": today}   # jour du départ : une manche finie après minuit compte pour sa semaine
        self._elo_race = None   # la manche tient la cote elle-même (`league.rider_update`)
        params = PhysicsParams.from_config(self.cfg)
        if classic:
            log.info("Ligue d'hiver : classique (%s), %d tours, cote %.0f.", rnd.title, laps, book.rating)
        else:
            log.info("Ligue d'hiver : manche %d/%d (%s), %d tours, cote %.0f.", index + 1, league.WEEKS, rnd.title,
                     laps, book.rating)
        return [ProfileBot(r.profile, bot_id=f"bot{i + 1}", name=r.short, params=params,   # nom court du HUD (R4)
                           bike_mass_kg=self.cfg.bike.mass_kg, s=self.physics.s,
                           level_pct=round(min(max(base * factors[r.key], lo), hi), 1))
                for i, r in enumerate(season.rivals)]

    def _league_mode_problem(self, rnd: "league.Round") -> str | None:
        """Lot CH3b : ce qui empêche le mode de la manche de partir sur ce parcours (texte écrit), None sinon.
        Les réglages du mode qui fixent le plateau (adversaires, écart de niveau) ne comptent pas : la ligue
        engage ses 11 rivaux ; le Grand Prix garde ses objets (chaos, boîtes) du réglage du cycliste."""
        from .grandprix.boxes import BOX_EVERY_KM
        from .grandprix.effects import CHAOS

        try:
            if rnd.mode == "survivor":
                length, loop = self._survivor_course()
                survivor_mod.arch_positions(league.FIELD_SIZE, league.SURVIVOR_SPACINGS_KM[0], self.physics.s,
                                            self._segments, length, loop)
            elif rnd.mode in ("race", "grandprix") and not self.route.is_loop:
                self._grandprix_course(rnd.mode)   # longueur de course vérifiée avant le départ (revue F1-05)
            if rnd.mode == "grandprix":
                gc = self.cfg.grandprix
                if gc.box_every_m / 1000.0 not in BOX_EVERY_KM or gc.chaos not in CHAOS:
                    return "réglages des objets du Grand Prix refusés (écart des boîtes ou chaos)"
        except (GrandPrixError, SurvivorError) as exc:
            return str(exc)
        return None

    def _league_start_line(self) -> None:
        """Journal : départ d'une manche de la ligue (tous les modes, lot CH3b)."""
        run = self._league_run
        if self._rec and run is not None:
            self._rec.game({"kind": "league_start", "ts": round(time.time(), 3), "number": run["number"],
                            "round": run["index"] + 1, "laps": run["laps"], "mode": run["mode"],
                            "classic": bool(run.get("classic"))})

    def _league_finish(self, survivor: Any, grandprix: Any, track_ev: Any, save: bool) -> tuple[dict | None, dict | None]:
        """Fin d'une manche : résultat dans `ligue.json` (premier résultat seulement), cote du cycliste tenue contre
        les cotes de manche ; rend l'encart du bilan et la ligne `elo`. Rien pour une manche arrêtée avant
        l'arrivée (elle se recourt dans la semaine), une séance non gardée ou un essai simulé sans configuration."""
        run, self._league_run = self._league_run, None
        if run is None or not save or (self.sim is not None and self.config_path is None):
            return None, None
        order = self._elo_order(run["mode"], run["keys"], survivor, grandprix, track_ev)
        if order is None and run["mode"] == "track" and track_ev is not None \
                and track_ev.riders[track_mod.ME].out is not None:
            # lot CH3b : bilan demandé (`end_session`, règle « A maintenu = bilan » de RT1/RT2) après l'élimination
            # du cycliste, l'épreuve pas finie : rivaux encore en piste devant lui, dans l'ordre de la course
            order = [[rid] for rid in track_ev.full_ranking()]
        if order is not None and run["mode"] == "survivor":
            # lot CH3b : les rivaux encore en course quand le cycliste sort sont rangés par distance (pas d'égalité
            # à la 1re place qui donnerait 25 points à chacun)
            at = {b.id: b.s for b in self.bots}
            order = [[rid] for g in order for rid in sorted(g, key=lambda r: (-at.get(r, self.physics.s), r))]
        if order is None:
            log.info("Ligue d'hiver : manche arrêtée avant l'arrivée, non comptée.")
            return None, None
        keys = run["keys"]
        places = league.places_from_order([[keys.get(r, r) for r in g] for g in order])
        # lecture, résultat et écriture sous `_LEAGUE_IO` : sinon le fil de `league_status` (lu avant la manche,
        # écrit après) remettrait la saison sans ce résultat (endurance du 29 novembre, fin de la manche 1)
        with _LEAGUE_IO:
            season = league.load(self._league_path())
            if season is None:
                log.warning("Ligue d'hiver : saison illisible à l'arrivée, manche non enregistrée.")
                return None, None
            before = season.standings()
            try:
                if run.get("classic"):   # lot CH5 : points × 1,5, en plus des 6 meilleures manches
                    season.record_classic(places, run["day"], easy=run["easy"])
                else:
                    season.record(run["index"], places, run["day"], easy=run["easy"])   # jour du départ (F1-01)
                book = bot_elo.load(self._elo_path())
                elo = league.rider_update(book, places, run["ratings"], time.time())
                league.save(self._league_path(), season)
                bot_elo.save(self._elo_path(), book)
            except (league.LeagueError, OSError) as exc:
                log.warning("Ligue d'hiver : manche %d non enregistrée dans %s : %s", run["index"] + 1,
                            self._league_path().name, exc)
                return None, None
        line = league.round_summary(season, run["index"], before, run["easy"])
        log.info("Ligue d'hiver : %s, %s (%s points), %s au général (%s).",
                 "classique" if line.get("classic") else f"manche {line['round']}",
                 league.ordinal(line["place"]), line["points"], league.ordinal(line["general_after"]), line["moved"])
        if self._rec:
            self._rec.game({"kind": "league_round", "ts": round(time.time(), 3), "round": line["round"],
                            "place": line["place"], "points": line["points"], "general": line["general_after"],
                            "easy": run["easy"], "classic": bool(line.get("classic"))})
            self._rec.game({"kind": "elo", **elo})
        return line, {k: elo[k] for k in ("mode", "place", "of", "before", "after", "delta")}

    # --- rivaux reconnaissables (lot R4) -------------------------------------------------------

    def _rivals_path(self) -> Path:
        """`rivaux.json` à côté des records du profil, comme `elo.json`."""
        return self.records_path.with_name(rivals.FILE_NAME)

    def _rival_names(self, profiles: list[str]) -> list[str]:
        """Noms des bots à profil d'un plateau (dans l'ordre du plateau) : les rivaux du profil, sous l'identité
        de leur cote (`bot_elo.plan_keys`). Un rival nouveau est gardé dans `rivaux.json`, sauf pour un essai
        simulé sans configuration (même règle que la cote)."""
        path = self._rivals_path()
        roster = rivals.load(path)
        names = roster.names_for(profiles)
        if roster.changed and not (self.sim is not None and self.config_path is None):
            try:
                rivals.save(path, roster)
            except OSError as exc:
                log.warning("Rivaux non enregistrés : %s", exc)
        return names

    # --- cote Elo des bots (lot BOT-elo) -------------------------------------------------------

    def _elo_path(self) -> Path:
        """`elo.json` à côté des records du profil (`records_path` : celui des essais quand ils le donnent)."""
        return self.records_path.with_name(bot_elo.FILE_NAME)

    def _elo_levels(self, plan: list[tuple[str, float]], mode: str,
                    event: str | None = None) -> list[tuple[str, float]]:
        """Niveaux du plateau composé par le core multipliés par le facteur de la cote de chaque bot
        (`bot_elo.EloBook.factor`), bornés au réglage `bots.level_pct` ; retient les identités des bots pour la mise
        à jour de fin de course. Inchangés si la cote est coupée (`bots.elo`) ou si la course ne compte pas."""
        self._elo_race = None
        counts = event in bot_elo.TRACK_EVENTS if mode == "track" else mode in bot_elo.MODES
        if self.cfg.bots.elo != "on" or not counts or not plan:
            return plan
        book = bot_elo.load(self._elo_path())
        keys = bot_elo.plan_keys([p for p, _ in plan])
        lo, hi = CONFIG_BOUNDS[("bots", "level_pct")]
        out = [(p, round(min(max(lv * book.factor(k), lo), hi), 1)) for (p, lv), k in zip(plan, keys)]
        self._elo_race = (mode, {f"bot{i + 1}": k for i, k in enumerate(keys)})
        log.info("Cote Elo : %.0f (%d course(s)), plateau × %.3f.", book.rating, book.races,
                 bot_elo.level_factor(book.rating))
        return out

    def _elo_order(self, mode: str, keys: dict[str, str], survivor: Any, grandprix: Any,
                   track_ev: Any) -> list[list[str]] | None:
        """Classement de la course en identités Elo, lu par l'adaptateur du mode (`ranking`, lot IM2) ; None si la
        course n'est pas allée à son terme pour le cycliste (arrêtée avant l'arrivée ou avant son élimination)."""
        played = {"survivor": survivor, "grandprix": grandprix, "track": track_ev}
        for mode_id, obj in played.items():
            adapter = game_modes.BY_ID[mode_id]
            if mode in adapter.elo_modes and obj is not None:
                return adapter.ranking(obj)
        return None

    def _elo_finish(self, survivor: Any, grandprix: Any, track_ev: Any, save: bool) -> dict | None:
        """Fin de course : cotes mises à jour (`elo.json` du profil), ligne `elo` au journal ; rend `summary.elo`
        (`mode`, `place`, `of`, `before`, `after`, `delta`), None si la course ne compte pas. Rien n'est écrit
        pour une séance non gardée ni pour un essai simulé sans configuration (comme `_remember`)."""
        race, self._elo_race = self._elo_race, None
        if race is None or not save or (self.sim is not None and self.config_path is None):
            return None
        mode, keys = race
        order = self._elo_order(mode, keys, survivor, grandprix, track_ev)
        if order is None:
            return None
        known = {bot_elo.ME, *keys}
        order = [[keys.get(r, r) for r in g if r in known] for g in order]
        path = self._elo_path()
        book = bot_elo.load(path)
        try:
            line = book.update(order, mode, time.time())
            bot_elo.save(path, book)
        except (ValueError, OSError) as exc:
            log.warning("Cote Elo non mise à jour : %s", exc)
            return None
        log.info("Cote Elo (%s) : %d -> %d (%+d), place %d sur %d.", mode, line["before"], line["after"],
                 line["delta"], line["place"], line["of"])
        if self._rec:
            self._rec.game({"kind": "elo", **line})
        return {k: line[k] for k in ("mode", "place", "of", "before", "after", "delta")}

    def _end_survivor_bots(self) -> None:
        self._survivor_out = {}
        self._survivor_end_pending = False
        for bot in self.bots:
            if hasattr(bot, "survival"):
                bot.survival = None

    # --- épreuves de piste (série VD, lot VD6) ----------------------------------------------

    def _track_field(self, args: dict) -> bool:
        """Épreuve et plateau d'après `start.track` (`event` et réglages, `track.check`) ; faux (rien ne
        démarre, `bad_args`) hors d'un vélodrome, avec des bots imposés, ou avec l'ERG hors de la séance libre."""
        from .bots import ProfileBot

        choice = args.get("track")
        if self._track is None:
            self.server.send_error("bad_args", "Les épreuves de piste se courent sur un vélodrome.")
            return False
        if not isinstance(choice, dict) or not isinstance(choice.get("event"), str):
            self.server.send_error("bad_args", "start : 'track' attend {event, réglages de l'épreuve}")
            return False
        if args.get("bots") is not None:
            self.server.send_error("bad_args", "Les épreuves de piste composent elles-mêmes leur plateau.")
            return False
        event = choice["event"]
        try:
            settings = track_mod.check(event, {k: v for k, v in choice.items() if k != "event"})
        except track_mod.TrackError as exc:
            self.server.send_error("bad_args", f"Épreuve de piste : {exc}")
            return False
        if not track_mod.EVENTS[event].erg and (self._workout is not None or args.get("ftp_test") or args.get("plan_day")):
            self.server.send_error("bad_args", "Les épreuves de piste se courent en SIM (la séance libre accepte l'ERG).")
            return False
        if not self._choose_start_workout(args):
            return False
        n = track_mod.field_size(event, settings)
        plan = survivor_mod.plan_field(n, float(self.cfg.bots.level_pct), "normal",
                                       CONFIG_BOUNDS[("bots", "level_pct")]) if n else []
        plan = self._elo_levels(plan, "track", event)
        size = track_mod.EVENTS[event].team_size
        if size > 1:   # coéquipiers et adversaires de force égale (revue C3-07), pas les plus forts avec le cycliste
            plan = [plan[i] for i in track_mod.team_order([lv for _, lv in plan], size)]
        names = self._rival_names([p for p, _ in plan])
        params = PhysicsParams.from_config(self.cfg)
        self._set_bots([ProfileBot(p, bot_id=f"bot{i + 1}", name=nm, params=params,
                                   bike_mass_kg=self.cfg.bike.mass_kg, s=self.physics.s, level_pct=lv)
                        for i, ((p, lv), nm) in enumerate(zip(plan, names))])
        self._track_choice = (event, settings)
        self._track_places(event)
        return True

    def _track_places(self, event: str) -> None:
        """Places au départ : grille derrière le cycliste (courses en peloton), ou équipe adverse un demi-tour
        plus loin, sur l'autre ligne de poursuite (poursuites, vitesse et poursuite par équipes)."""
        spec = track_mod.EVENTS[event]
        if not issubclass(spec.cls, track_mod.Pursuit):
            draft_mod.start_grid(self.bots, self.physics.s)
            return
        mates = spec.team_size - 1
        half = (self._track.length_m if self._track is not None else track_mod.LAP_M) / 2
        for i, bot in enumerate(self.bots):   # coéquipiers en file derrière le cycliste, adversaires en face
            k = i + 1 if i < mates else (i - mates)
            bot.physics.s = self.physics.s + (0.0 if i < mates else half) - TRACK_START_GAP_M * k

    def _track_erg(self) -> bool:
        """Vrai si l'épreuve en cours accepte l'ERG (la séance libre seule, plan VD §5)."""
        ev = self.track_event
        spec = track_mod.EVENTS.get(ev.event_id) if ev is not None else None
        return spec is not None and spec.erg

    def _start_track(self) -> None:
        """Épreuve de la séance qui commence (bots déjà calibrés par `_new_race`)."""
        assert self._track_choice is not None
        event, settings = self._track_choice
        ents = [track_mod.Entrant(track_mod.ME, "Toi")] + [
            track_mod.Entrant(b.id, b.name, level=float(getattr(b, "level_pct", None) or 0.0)) for b in self.bots]
        lap = self._track.length_m if self._track is not None else track_mod.LAP_M
        seed = self._race_seed   # graine de `_new_race`, qui a déjà donné aux bots la tactique de l'épreuve
        self.track_event = track_mod.make(event, ents, settings, lap_m=lap, seed=seed)
        self.track_event.start(self._t_session, self._track_positions())
        # Lot VD7 : les bots courent l'épreuve (consignes de `track.bot_plan`, comportements de `bot_tactics`)
        self._race_field = bot_tactics.RaceField(seed)
        self._track_plan = track_plan_mod.BotPlan(self.track_event, {b.id: getattr(b, "profile", "rouleur")
                                                                     for b in self.bots}, seed)
        if self._rec:
            self._rec.game({"kind": "track_start", "ts": round(time.time(), 3), "event": event, **settings})
        self._league_start_line()
        log.info("Épreuve de piste : %s, %s.", event, ", ".join(f"{k} = {v}" for k, v in settings.items()) or "réglages par défaut")

    def _race_finish_s(self) -> float | None:
        """Abscisse de l'arrivée de la course en cours (Course et Grand Prix), None sans arrivée (lot AG1)."""
        gp = self.grandprix
        return gp.origin_m + gp.length_m if gp is not None else None

    def _mode_tactics(self, game_mode: str | None) -> str | None:
        """Ligne de `bot_tactics.MODE_TACTICS` imposée par le mode de jeu : épreuve de piste (lot VD7), gestes de
        base du Grand Prix et du Dernier survivant (lot BR5) ; None : celle du mode classique (ou « none »)."""
        if game_mode == "track":
            return self._track_tactics()
        if game_mode in bot_tactics.GAME_MODES and self.wtf is None:
            return game_mode
        if game_mode == "race" and self.wtf is None:   # lot AG1 : Course = mode classique plus la chasse
            return "race"
        return None

    def _track_tactics(self) -> str:
        """Ligne de `bot_tactics.MODE_TACTICS` de l'épreuve choisie (réglage « Tactique des bots », lot VD7)."""
        assert self._track_choice is not None
        event, settings = self._track_choice
        paced = issubclass(track_mod.EVENTS[event].cls, track_mod.Pursuit)
        return bot_tactics.track_mode(settings.get("bot_tactics", "none"), paced)

    def _track_positions(self) -> dict[str, tuple[float, float]]:
        pos = {b.id: (b.s, b.v) for b in self.bots}
        pos[track_mod.ME] = (self.physics.s, self.physics.v)
        return pos

    def _track_before_bots(self, dt: float) -> None:
        """Consignes de l'épreuve et comportements de course des bots, avant leur pas (lot VD7)."""
        plan, field = self._track_plan, self._race_field
        if plan is None or field is None or self.track_event is None:
            return
        plan.set_reserves({b.id: b.wbal_pct for b in self.bots if hasattr(b, "wbal_pct")})
        hints, view, survival = plan.update()
        if view is not None:
            bot_tactics.race_update(field, self.bots, view, dt)
        else:
            field.t += dt
        for bot in self.bots:
            if hasattr(bot, "hint"):
                bot.hint = hints.get(bot.id)
                bot.race_view = view
                bot.race_t = field.t
            if hasattr(bot, "survival"):
                bot.survival = survival.get(bot.id)

    def _track_relay(self, msg: dict) -> None:
        """Américaine : le relayeur est lancé à la vitesse du relayé (lancer simulé, plan VD §5), bot ou cycliste."""
        v = msg.get("v")
        to = msg.get("to")
        if not isinstance(v, (int, float)) or to is None:
            return
        if to == track_mod.ME:
            self.physics.v = max(self.physics.v, float(v))
            return
        for bot in self.bots:
            if bot.id == to and getattr(bot, "physics", None) is not None:
                bot.physics.v = max(bot.physics.v, float(v))

    def _track_after_bots(self) -> None:
        """Un pas de l'épreuve : tours, cloche, points, sorties, arrivée ; lignes `track` au journal."""
        ev = self.track_event
        if ev is None:
            return
        for msg in ev.step(self._t_session, self._track_positions()):
            if msg["event"] == "relay" and "to" in msg:
                self._track_relay(msg)
            if msg["event"] in ("finish", "out", "arrival", "caught"):
                log.info("Épreuve de piste %s : %s.", ev.event_id, ", ".join(f"{k} = {v}" for k, v in msg.items()))
        if self._rec:
            for line in ev.take_journal():
                self._rec.game(line)

    def _track_record(self, ev: track_mod.TrackEvent, save: bool) -> int | None:
        """Fin d'une épreuve (après son journal, adaptateur `game_modes/track.py`, lot IM2) : record de la piste (une
        table par épreuve) quand la séance est gardée. Rend la place du résultat dans sa table (1 : record), None
        sinon."""
        result = ev.record()
        if not save or result is None or self.state.route_id is None or not self._records_writable:
            return None
        try:
            book = RecordBook.load(self.records_path)
        except RecordsError as exc:
            log.warning("Record de piste non noté : %s", exc)
            return None
        powers = [r["power"] for r in (self._rec.records if self._rec else []) if r.get("power") is not None]
        header = self.progress_svc.journal_header()
        added = book.add_track(str(self.state.route_id), result, datetime.now().strftime(RECORDS_DATE_FORMAT),
                               sum(powers) / len(powers) if powers else None,
                               header["loadout"] if header else None)
        self._save_records(book)
        return added.rank

    # --- mode « Grand Prix des objets » (série GP, lot GP2) --------------------------------

    def _grandprix_table(self) -> gp_items.ItemTable:
        """Objets joués et valeurs de `grandprix.toml` ; fichier refusé : table par défaut (signalé au log)."""
        try:
            return gp_items.load_table(self.grandprix_path)
        except GrandPrixError as exc:
            log.warning("Valeurs du Grand Prix refusées, valeurs par défaut : %s", exc)
            return gp_items.DEFAULT_TABLE

    def _grandprix_course(self, mode: str = "grandprix") -> tuple[float, float | None]:
        """Longueur de la course et d'un tour (circuit) d'après `[grandprix]` (`[race]` pour la Course, lot CR1) ;
        `GrandPrixError` si le parcours ne s'y prête pas. Sur une boucle : `laps` tours. Le Grand Prix des objets se
        court sur une boucle seulement (lot GPL1, demande du propriétaire du 20 novembre). La Course va aussi en ligne
        jusqu'à l'arrivée du parcours, ligne posée `GP_RUNOUT_M` avant le bout (la file des bots arrivés y tient),
        `MIN_COURSE_M` au moins."""
        gc = self.cfg.race if mode == "race" else self.cfg.grandprix
        route = self.route
        if route is None:
            raise GrandPrixError("pas de parcours chargé pour la course")
        if route.is_loop:
            laps = self._league_run["laps"] if self._league_run is not None else gc.laps   # manche : tours de la ligue
            return laps * route.length_m, route.length_m
        if mode != "race":
            raise GrandPrixError("il se court sur une boucle (Accueil › Grand Prix › Changer de parcours)")
        from .grandprix.boxes import MIN_COURSE_M

        length = route.length_m - self.physics.s - GP_RUNOUT_M
        if length < MIN_COURSE_M - 1e-6:
            raise GrandPrixError(f"parcours trop court pour une course ({route.length_m / 1000.0:.1f} km, "
                                 f"{MIN_COURSE_M / 1000.0:.0f} km au moins)")
        return length, None

    def _grandprix_field(self, args: dict, mode: str = "grandprix") -> list[Any] | None:
        """Plateau du mode d'après `[grandprix]` (`[race]` pour la Course, lot CR1) ; None (rien ne démarre,
        `bad_args`) avec un entraînement ERG, un argument `bots`, un réglage refusé ou un parcours qui ne s'y
        prête pas."""
        from .bots import MAX_CONSTANT_BOTS
        from .grandprix.boxes import BOX_EVERY_KM
        from .grandprix.effects import CHAOS

        title = _GP_TITLES[mode]
        gc = self.cfg.grandprix
        opponents = self.cfg.race.opponents if mode == "race" else gc.opponents
        if self._workout is not None or args.get("ftp_test") or args.get("plan_day"):
            self.server.send_error("bad_args", f"{title} : se joue sans entraînement ERG.")
            return None
        if args.get("bots") is not None:
            self.server.send_error("bad_args", f"{title} : le mode compose lui-même ses adversaires.")
            return None
        try:
            if not 1 <= opponents <= MAX_CONSTANT_BOTS:
                raise GrandPrixError(f"adversaires : {opponents} refusé (1 à {MAX_CONSTANT_BOTS})")
            if mode == "grandprix" and gc.box_every_m / 1000.0 not in BOX_EVERY_KM:
                raise GrandPrixError(f"écart des boîtes : {gc.box_every_m} m refusé (500 à 3 000 m, pas de 500 m)")
            if mode == "grandprix" and gc.chaos not in CHAOS:
                raise GrandPrixError(f"chaos : {gc.chaos!r} refusé ({', '.join(CHAOS)})")
            self._grandprix_course(mode)
        except GrandPrixError as exc:
            self.server.send_error("bad_args", f"{title} : {exc}")
            return None
        return self._profile_field(opponents, "normal", mode)

    def _start_grandprix(self, mode: str = "grandprix", restore: dict | None = None) -> None:
        """Course de la séance qui commence (bots déjà calibrés par `_new_race`) ; la Course (lot CR1) est la même
        course sans objet ni boîte. `restore` : instantané de la course reprise après un plantage (lot RC1) : même
        longueur, même départ, mêmes objets, sans ligne au journal."""
        gc = self.cfg.grandprix
        table = self._grandprix_table()
        if restore is not None:
            length, lap, origin = float(restore["length_m"]), restore["lap_m"], float(restore["origin_m"])
            objects: dict[str, Any] = {} if mode == "race" else {"chaos": restore["chaos"],
                                                                "enabled": list(restore["enabled"])}
        else:
            length, lap = self._grandprix_course(mode)
            origin = self.physics.s
            objects = {} if mode == "race" else {"chaos": gc.chaos, "box_every_km": gc.box_every_m / 1000.0}
        seed = self._race_seed if restore is not None else int(time.time()) & 0xFFFFFFFF
        self.grandprix = GrandPrixMode([GP_ME, *(b.id for b in self.bots)], length, lap_m=lap, table=table, **objects,
                                       seed=seed, params=replace(self._base_params), origin_m=origin,
                                       levels={b.id: float(b.level_pct or self.cfg.bots.level_pct) for b in self.bots},
                                       mode=mode)
        self.grandprix.start(self._t_session, self._grandprix_riders(0.0))
        if restore is not None:
            race_resume.apply_gp_state(self.grandprix, restore, seed)
            return
        self._league_start_line()   # lot CH3 : manche de la ligue
        if self._rec:
            line = {"kind": "gp_start", "ts": round(time.time(), 3), "opponents": len(self.bots),
                    "length_m": round(length, 1), "laps": int(round(length / lap)) if lap else None}
            if mode == "race":
                line["mode"] = mode
            else:
                line.update({"chaos": gc.chaos, "box_every_m": gc.box_every_m, "items": list(self.grandprix.enabled),
                             "boxes": [round(x, 1) for x in self.grandprix.boxes.rows]})
            self._rec.game(line)
        log.info("%s : %d adversaires, %.1f km, %d objet(s) joué(s).", _GP_TITLES[mode], len(self.bots),
                 length / 1000.0, len(self.grandprix.enabled))

    def _grandprix_riders(self, power_w: float) -> dict[str, GpRider]:
        """Coureurs du pas pour le mode : position, vitesse virtuelle, vitesse d'équilibre, écart à l'axe."""
        route = self.route

        def grade_at(s: float) -> float:
            return route.sample(s).grade_pct if route else 0.0

        g = grade_at(self.physics.s)
        out = {GP_ME: GpRider(self.physics.s, self.physics.v, equilibrium_speed(power_w, g, self.physics.p),
                              self._lane.m, g)}
        for b in self.bots:
            g = grade_at(b.s)
            # Vitesse d'équilibre à la puissance voulue, avant l'enfermement du lot PL1 : un coureur remorqué
            # (voiture d'équipe, GP4) enfermé freine à la vitesse de celui devant (`_brake_grandprix_wheels`),
            # il ne s'arrête pas net
            drive_w = getattr(b, "unblocked_w", getattr(b, "power_w", 0.0))
            out[b.id] = GpRider(b.s, b.v, equilibrium_speed(float(drive_w), g, b.params),
                                b.lane.m, g)
        return out

    def _step_grandprix(self, dt: float, power_w: float) -> None:
        """Objets du pas, après la physique de tous les coureurs : vitesses virtuelles seulement (la pente
        envoyée ne dépend pas des objets, plan GP §7), voie forcée, messages `gp_hit` et journal."""
        gp = self.grandprix
        assert gp is not None
        speeds = gp.step(GpInput(self._t_session, dt, self._grandprix_riders(power_w)))
        self.physics.v = speeds[GP_ME]
        for b in self.bots:
            if b.id in speeds:
                b.physics.v = speeds[b.id]
        self._brake_grandprix_wheels([b for b in self.bots if b.id in speeds])
        self._sync_grandprix_lanes()
        for msg in gp.due_results(self._t_session):
            self.server.send_raw(msg)
        self._flush_grandprix_journal(gp)

    def _brake_grandprix_wheels(self, racing: list) -> None:
        """Lot GP12 : un objet ne pousse personne dans la roue devant. Après les objets (coup de fouet, super-forme,
        glissade du coureur de devant), l'enfermement du lot PL1 (`draft.blocked_by`) est recalculé avec les
        nouvelles vitesses, du premier au dernier, et chacun, cycliste compris (vitesse virtuelle), freine roue
        contre roue comme un bot (`BRAKE_GAP_M`) : le freinage se transmet le long d'une file dans le même pas."""
        route = self.route
        length, loop = (route.length_m, route.is_loop) if route else (None, False)
        towed = self._escort_kinds()
        blocks: list[tuple[draft_mod.Lane, float, float]] = []
        # Voiture d'équipe (lot GP4) : le coureur remorqué freine au gabarit de son bloc, comme il se place
        # (`_update_draft`) : sa voiture ne passe plus sous le coureur plus lent devant lui
        field = [(self.physics, self._lane, GP_ME)] + [(b.physics, b.lane, b.id) for b in racing]
        place = {id(ln): escort_block(p.s, ln, towed.get(rid), blocks) for p, ln, rid in field}
        field.sort(key=lambda r: -place[id(r[1])])
        for phys, lane, _ in field:
            others = [(place[id(ln)], p.v, ln) for p, ln, _ in field if ln is not lane]
            lane.blocked = draft_mod.blocked_by(place[id(lane)], phys.v, lane, lane.target, others, length, loop)
            if lane.blocked is not None and lane.blocked[0] <= BRAKE_GAP_M:
                phys.v = min(phys.v, lane.blocked[1])
        escort_unblock(blocks)

    def _sync_grandprix_lanes(self) -> None:
        """Voie forcée (cycliste : A court, flèches ; bot : esquive du lot GP3) : le placement vise le centre de
        la voie ; placement automatique sinon (lot AS2), selon le réglage « Placement dans la roue » pour le
        cycliste."""
        gp = self.grandprix
        lanes = [(GP_ME, self._lane, self.cfg.ride.auto_draft == "on", draft_mod.RIDER_LANE_M)]
        lanes += [(b.id, b.lane, True, draft_mod.BOT_LANE_M) for b in self.bots
                  if gp is not None and b.id in gp.racers]
        for b in self.bots:   # lot BR5 : voie tenue (esquive du lot GP3) : le mode tient le bot
            if hasattr(b, "mode_hold"):
                b.mode_hold = gp is not None and b.id in gp.racers and gp.lane_target(b.id) is not None
        for rid, lane, auto, home in lanes:
            target = gp.lane_target(rid) if gp is not None else None
            if target is None:
                lane.auto, lane.follow, lane.home = auto, True, home
            else:   # lot GP12 : voie tenue, mais il double et s'écarte comme les autres (plus de frôlement)
                lane.auto, lane.follow, lane.home = True, False, GP_LANE_CENTRES_M[target]

    def _grandprix_press(self, event: str) -> bool:
        """Boutons du mode (spécification §7.1) : Z court utilise l'objet ; A court change de voie quand le choix
        est affiché (`gp.pick`), flèches gauche et droite toujours ; A long revient au placement automatique.
        Faux : l'événement garde son rôle habituel (vue de caméra dans l'engine)."""
        gp = self.grandprix
        assert gp is not None
        me = gp.racers[GP_ME]
        target = gp.lane_target(GP_ME)
        cur = me.lane if target is None else target
        if event == "Z_SHORT":
            if gp.use(GP_ME):
                log.info("Grand Prix : objet utilisé.")
            self._flush_grandprix_journal(gp)
            return True
        if event == "A_SHORT" and gp.lane_choice_shown(GP_ME):
            lane: int | None = (cur + 1) % len(GP_LANE_CENTRES_M)
        elif event in ("LEFT_SHORT", "RIGHT_SHORT"):
            step = -1 if event == "LEFT_SHORT" else 1
            lane = min(max(cur + step, 0), len(GP_LANE_CENTRES_M) - 1)
        elif event == "A_LONG" and not me.auto:
            lane = None
        else:
            return False
        done = gp.set_lane(GP_ME, lane)
        self._sync_grandprix_lanes()   # placement suivi dès l'appui, sans attendre le pas suivant
        return done

    def _flush_grandprix_journal(self, gp: GrandPrixMode) -> None:
        lines = gp.take_journal()
        if self._rec:
            for line in lines:
                self._rec.game({**line, "ts": round(time.time(), 3)})

    # --- options des modes (lot GP2 : commandes génériques, celles du Mode WTF en alias) -------

    def _mode_options(self, mode: str) -> list[dict]:
        if mode == "wtf":
            return (self.wtf.table if self.wtf is not None else self._wtf_table()).rules_list()
        return gp_items.options_list(self._grandprix_table())

    def _send_mode_options(self, args: dict) -> None:
        mode = args.get("mode")
        if mode not in MODE_OPTIONS:
            self.server.send_error("bad_args", f"list_mode_options attend 'mode' : {', '.join(MODE_OPTIONS)}")
            return
        self.server.send_raw({"type": "mode_options", "v": 1, "mode": mode, "options": self._mode_options(mode)})

    def _set_mode_option(self, args: dict) -> None:
        """Allume ou coupe une option d'un mode (règle WTF, objet du Grand Prix) ; réponse `mode_options`."""
        mode, oid, on = args.get("mode"), args.get("id"), args.get("on")
        if mode not in MODE_OPTIONS or not isinstance(oid, str) or not isinstance(on, bool):
            self.server.send_error("bad_args", "set_mode_option attend 'mode' (" + ", ".join(MODE_OPTIONS)
                                   + "), 'id' (texte) et 'on' (vrai ou faux)")
            return
        apply = self._apply_wtf_rule if mode == "wtf" else self._apply_grandprix_item
        if apply(oid, on, "mode_option_invalid"):
            self._send_mode_options({"mode": mode})

    def _apply_grandprix_item(self, item: str, on: bool, code: str) -> bool:
        """Objet joué ou coupé : écrit la section `[items]` de `grandprix.toml` (reste du fichier gardé),
        pris en compte tout de suite pendant une course."""
        if item not in gp_items.ITEM_IDS:
            self.server.send_error(code, f"objet inconnu : {item!r}")
            return False
        try:
            config_edit.update_toml(self.grandprix_path, [("items", item, on)], gp_items.table_from)
        except (GrandPrixError, config_edit.ConfigEditError, OSError) as exc:
            self.server.send_error(code, f"objets non écrits : {exc}")
            return False
        gp = self.grandprix
        if gp is not None:
            table = gp_items.with_item(gp.table, item, on)
            gp.table, gp.enabled = table, tuple(i for i in gp_items.ITEM_IDS if i in table.enabled)
        log.info("Grand Prix : objet %s %s.", item, "joué" if on else "coupé")
        return True

    def _lighten_bots_frame(self) -> None:
        """Peloton (lot PL1) : au-delà de 5 bots, les plus loin du cycliste perdent leurs champs facultatifs
        lourds (`bots.light_frame`) pour que la trame tienne dans 4 096 octets."""
        st = self.state
        if st.bots and len(st.bots) > FULL_FRAME_BOTS:
            route = self.route
            st.bots = light_frame(st.bots, self.physics.s, route.length_m if route else None,
                                  bool(route and route.is_loop), self._frame_count)

    def _survivor_catch_w(self, rid: str) -> int | None:
        """Puissance moyenne pour être à la hauteur du coureur `rid` à la prochaine arche (essai du 4 novembre) :
        vitesse moyenne qu'il faut pour couvrir la distance à l'arche dans le temps que `rid` met à l'atteindre à
        sa vitesse du moment, sur la pente moyenne jusqu'à l'arche, avec l'abri, l'équipement et le vent du
        moment, plus l'énergie pour prendre cette vitesse ; None s'il a déjà passé l'arche."""
        sv, route = self.survivor, self.route
        bot = next((b for b in self.bots if b.id == rid), None)
        if sv is None or route is None or bot is None or sv.arch >= len(sv.arches):
            return None
        arch = sv.arches[sv.arch]
        d_me, d_bot = arch - self.physics.s, arch - bot.s
        if d_me <= 0.0 or d_bot <= 0.0:
            return None
        t = d_bot / max(bot.v, 0.5)
        v_need = d_me / t
        here = route.sample(self.physics.s % route.length_m if route.is_loop else self.physics.s)
        there = route.sample(arch % route.length_m if route.is_loop else min(arch, route.length_m))
        grade = (there.alt_m - here.alt_m) / d_me * 100.0
        p = self.physics.p
        work = resistive_force(v_need, grade, here.alt_m, p, self._draft) * d_me
        work += 0.5 * p.mass_kg * (v_need * v_need - self.physics.v * self.physics.v)
        return int(min(max(round(work / t / p.efficiency), 0), 3000))

    # --- mode classique de la série T (lot T7) ------------------------------------------

    def _bot_effort(self, game_mode: str | None, track_choice: tuple[str, dict] | None = None,
                    objective: str | None = None) -> Any:
        """Course des bots (lot BT1, `bot_effort.Effort`) : objectif commun `bots.objective` (ou `objective`, sinon
        celui de `start.objective`, course conseillée, lot GP-niv) et longueur de la course du mode (Grand Prix :
        tours ou distance ; ailleurs un passage du parcours) ; au vélodrome, objectif et longueur de l'épreuve
        (`bot_effort.track_effort`, `track_choice` ou l'épreuve choisie au départ)."""
        track_choice = track_choice or self._track_choice
        if game_mode == "track" and track_choice is not None:
            event, settings = track_choice
            lap = self._track.length_m if self._track is not None else track_mod.LAP_M
            return replace(bot_effort.track_effort(event, settings, lap), curve=self._rider_curve)
        course_m = None
        if game_mode in ("grandprix", "race"):
            try:
                course_m = self._grandprix_course(game_mode)[0]
            except GrandPrixError:
                course_m = None
        return bot_effort.Effort(objective or self._start_objective or self.cfg.bots.objective, course_m,
                                 curve=self._rider_curve)

    def _new_race(self, classic: bool = True, tactics: str | None = None, game_mode: str | None = None) -> None:
        """Segments, records, bonus, maillots et écarts de la séance qui commence.

        `classic` faux (mode WTF) : pas de segments, de records ni de bonus, seulement les bots calibrés.
        `tactics` : ligne de `bot_tactics.MODE_TACTICS` imposée par le mode (épreuve de piste) ; None : celle
        du mode classique, ou « none » hors du mode classique. `game_mode` : mode de la séance, pour l'effort
        des bots (`_bot_effort`, lot BT1)."""
        route = self.route
        self._bot_effort_now = self._bot_effort(game_mode)
        self.race = None
        # Graine de la séance, tirée une fois : les bots, l'épreuve de piste et ses consignes la partagent.
        self._race_seed = (self.bot_tactics_seed if self.bot_tactics_seed is not None
                           else bot_tactics.seed_from(time.time()))
        self.traffic = None           # circulation retirée à chaque départ (lot AS6)
        self.road_cyclists = None     # cyclistes du décor aussi (lot AS7)
        self._suction = 0.0
        self._escorts = []
        self._escort_shown = set()
        if route is None:
            return
        try:
            book = RecordBook.load(self.records_path)
            self._records_writable = True
        except RecordsError as exc:   # fichier abîmé : gardé tel quel, rien n'est écrit par-dessus
            log.warning("Records non chargés, ils ne seront pas enregistrés : %s", exc)
            book, self._records_writable = RecordBook(), False
        try:
            table = load_table(self.powerups_path)
        except PowerUpError as exc:
            log.warning("Valeurs des bonus refusées, valeurs par défaut : %s", exc)
            table = None
        header = self.progress_svc.journal_header()   # équipement de la série V (None : progression coupée)
        plain = PhysicsParams.from_config(self.cfg)
        gain_mode = "off" if header is None else ("zero" if self._base_params == plain else "compute")
        if classic:
            self.race = ClassicRace(
                route_id=self.state.route_id or "demo",
                segments=self._segments, length_m=route.length_m,
                loop=route.is_loop, rider_mass_kg=self.cfg.rider.mass_kg, book=book, table=table,
                powerups_on=self.cfg.powerups.mode != "off",
                powerup_set=self.cfg.powerups.mode if self.cfg.powerups.mode != "off" else "classiques",
                grade_at=route.grade_at,
                surface_at=(lambda x: self._surface_here(route, x)) if self.cfg.gravel.mode != "off" else None,
                loadout=header["loadout"] if header else None, gain_mode=gain_mode)
        from .bots import RefRider, attach_segments, calibrate_bots

        attach_segments(self.bots, self._segments)   # montées et sprints des bots à profil (lot T12)
        t0 = time.perf_counter()
        # Niveau des bots (lot T13) : cycliste équipé (lot V5), bots sans équipement (leur physique de séance).
        rider = RefRider(self.cfg.rider.ftp_w, self._base_params)
        scales = calibrate_bots(self.bots, route, rider, self.cfg.bots.level_pct, self._segments,
                                self.cfg.bike.mass_kg, bot_params=plain, effort=self._bot_effort_now)
        self._effort_bots = [b for b in self.bots if getattr(b, "effort_target", None)]   # bilan (lot GP-niv)
        # Lot Y10 : tactique après le calibrage (forme du jour sur la CP calibrée), le mode classique seul
        seed = self._race_seed
        mode = tactics if tactics is not None else (self.bot_tactics_mode if classic else "none")
        bot_tactics.start_race(self.bots, seed, mode)
        self._tactics_now = mode
        self._field = bot_tactics.Field()
        if any(getattr(b, "tactics", None) is not None for b in self.bots):
            log.info("Tactique des bots : %s, graine %d.", mode, seed)
        if scales:
            log.info("Bots calibrés en %.0f ms : %s.", 1000.0 * (time.perf_counter() - t0),
                     ", ".join(f"{p} à {lv:g} % : CP × {k:.2f}" for (p, lv), k in scales.items()))
            self._log_bot_effort()
        if self.race is None:
            return
        self.race.start(self._t_session, self.physics.s, self.bots)
        if self._segments:
            log.info("Mode classique : %d segment(s), bonus %s.", len(self._segments), self.cfg.powerups.mode)

    def _flush_race_journal(self) -> None:
        """Lignes `powerup` et `segment` au journal ; records écrits hors de la boucle à 50 Hz."""
        race = self.race
        if race is None:
            return
        for line in race.take_journal():
            if self._rec:
                self._rec.game(line)
        if race.book_dirty:
            race.book_dirty = False
            self._save_records(race.book)

    def _segment_gain(self, job: GainJob) -> None:
        """`equipment_gain_s` d'un passage (lot V5) : simulation hors de la boucle à 50 Hz."""
        records = self._rec.records if self._rec else []
        equipped, plain = self._base_params, PhysicsParams.from_config(self.cfg)

        def compute() -> float | None:
            return segment_time_gain(records, equipped, plain, job.t_start, job.t_end, job.s_start, job.s_end,
                                     cda_ratio=self.progress_svc.crosswind_cda_ratio)

        try:
            asyncio.get_running_loop()
        except RuntimeError:   # tests et outils sans boucle asyncio : calcul direct
            job.resolve(compute())
            return

        async def run() -> None:
            try:
                job.resolve(await asyncio.to_thread(compute))
            except Exception:
                log.exception("Temps gagné par l'équipement non calculé (segment)")
                job.resolve(None)

        self._spawn(run())

    def _save_records(self, book: RecordBook) -> None:
        if not self._records_writable:
            return
        snapshot, path = copy.deepcopy(book), self.records_path

        def save() -> None:
            try:
                snapshot.save(path)
            except OSError as exc:
                log.error("Records non écrits (%s) : %s", path, exc)

        try:
            asyncio.get_running_loop()
        except RuntimeError:   # tests et outils sans boucle asyncio : écriture directe
            save()
            return
        self._spawn(asyncio.to_thread(save))

    def _fill_race_frame(self) -> None:
        """Partie `classic` de la trame, par son adaptateur (lot IM1) ; gardée pour les tests et les outils."""
        game_modes.BY_ID["classic"].fill_frame(self._mode_ctx)

    def _write_ftp_test(self, rec: SessionRecorder) -> FtpResult | None:
        """Séance de test de FTP : résultat au journal (ligne `ftp_test`), rien dans `config.toml`."""
        kind = ftp_test_kind(rec.workout_id)
        if not kind or self._workout is None:
            return None
        result = estimate_ftp(rec.records, kind, rec.events, rec.devices, self.cfg.rider.ftp_w,
                              self._workout, ts=round(time.time(), 3))
        log.info("%s.", result.describe())
        rec.ftp_test(result.to_line())
        return result

    def _build_devices(self) -> dict[str, Any]:
        """Construit l'objet `devices` du contrat v1.1 à partir de l'état connu des pilotes."""
        trainer_st = getattr(self.driver, "status", "MOCK")
        trainer_name = getattr(self.driver, "device_name", None) or getattr(self.cfg.trainer, "device_name", None)
        trainer_addr = getattr(self.driver, "device_address", None) or self.cfg.drivers.trainer_address or None
        trainer_info = {
            "status": trainer_st,
            "name": str(trainer_name) if trainer_name else None,
            "address": str(trainer_addr) if trainer_addr else None,
            # Control Point occupé (autre appareil sur le trainer) : bandeau de l'engine
            "busy": bool(getattr(self.driver, "busy", False)),
        }

        clicks: list[dict[str, Any]] = []
        click_providers = [p for p in self.inputs if isinstance(p, ZwiftClickProvider)]
        if len(click_providers) == 1:
            p = click_providers[0]
            st = "CONNECTED" if getattr(p, "_link_up", False) else ("LOST" if getattr(p, "_ever_connected", False) else "SEARCHING")
            clicks.append({
                "side": "single",
                "status": st,
                "battery_pct": getattr(p, "battery_pct", None),
            })
        elif len(click_providers) >= 2:
            for p in click_providers[:2]:
                addr = getattr(p, "_conn_address", "")
                if addr and addr != "?":
                    side = "plus" if self._click_device(addr) == "click_plus" else "minus"
                else:
                    side = "minus" if getattr(p, "_optional", False) else "plus"
                st = "CONNECTED" if getattr(p, "_link_up", False) else ("LOST" if getattr(p, "_ever_connected", False) else "SEARCHING")
                clicks.append({
                    "side": side,
                    "status": st,
                    "battery_pct": getattr(p, "battery_pct", None),
                })

        if self.hr is not None:
            hr_st = "CONNECTED" if getattr(self.hr, "connected", False) else ("LOST" if getattr(self.hr, "_ever_connected", False) else "SEARCHING")
            hr_source = "strap" if hr_st in ("CONNECTED", "LOST") else None
            hr_info = {
                "status": hr_st,
                "source": hr_source,
                "battery_pct": getattr(self.hr, "battery_pct", None),
            }
        else:
            if getattr(self.state, "hr", None) is not None:
                hr_info = {"status": "CONNECTED", "source": "trainer", "battery_pct": None}
            else:
                hr_info = {"status": "NONE", "source": None, "battery_pct": None}

        return {
            "trainer": trainer_info,
            "click": clicks,
            "hr": hr_info,
        }

    # --- entrées utilisateur -------------------------------------------------------------

    def _mark_dropout(self) -> None:
        """Z long en roulant (§7.1, lot X47) : le cycliste sent le trainer décrocher ; repère au journal, relu par
        l'outil `decrochages` (lot X44) pour le mettre face aux chutes de puissance mesurées."""
        self.dropout_marks += 1
        log.warning("Repère « décrochage » du cycliste (Z long) : %.0f W, %.0f rpm, %.1f km/h.",
                    self.state.power, self.state.cadence, self.state.v * 3.6)
        if self._rec:
            self._rec.event("decrochage", time.time())

    def _handle_input(self, ev: InputEvent) -> None:
        # Rôle des boutons : spécification générale §7.1. Y en séance : pause, sans relais ; ailleurs
        # (menus, écran de pause), l'engine en fait « écran précédent » ou « reprendre ».
        if ev in (InputEvent.Y_SHORT, InputEvent.Y_LONG) and \
                (self.state.session_state == "RUNNING" or self._start_gate is not None):
            if ev == InputEvent.Y_LONG and self._u_turn_riding():
                self.server.send_input_event(ev.value)   # bip, bandeau « Demi-tour » de l'engine
                return
            self._on_command("pause", {}, 0)   # en attente du départ (lot O36) : annule le départ
            return
        if self._start_gate is not None and self._start_gate.warming:
            # Échauffement (demande du 21 novembre) : Z court le passe, + et − règlent la cible comme en ERG.
            self.server.send_input_event(ev.value)
            if ev == InputEvent.Z_SHORT:
                self._skip_warmup()
            elif ev in BIAS_STEPS:
                self._start_gate.warmup.erg.change_bias(BIAS_STEPS[ev])
            return
        # Relayé à l'engine : menus hors séance, retour sonore (bips) et explications pendant la séance.
        self.server.send_input_event(ev.value)
        if self.rogue is not None:
            # Mode Cyber-Rogue (R8, plan de boutons §7.1) : Z et A vers le moteur de run (sélection en couloir
            # ou relais à l'engine pour la vue de caméra), + et B vers le braquet ; Y est la pause, plus haut.
            if self.state.session_state == "RUNNING":
                self.rogue.press(ev.value)
                if self.rogue.shift(ev.value):
                    self.state.gear = self.rogue.gear
            return
        if self.state.session_state != "RUNNING":
            return
        if self.wtf is not None and self.wtf.press(ev.value):   # Z court : « Non merci, chef ! »
            return
        # objet, voie (lot GP2) ; la Course (lot CR1) garde les boutons de la session libre (Z : bonus)
        if self.grandprix is not None and self.grandprix.enabled and self._grandprix_press(ev.value):
            return
        erg = self.erg
        if ev == InputEvent.Z_LONG:
            self._mark_dropout()
            return
        if ev == InputEvent.Z_SHORT:
            # Z court : action du mode (§7.1) ; bloc suivant en ERG d'un entraînement ; sinon bonus en
            # réserve (T6, T7), refusé dans tout ERG, ERG d'une session libre compris (lot TT1).
            if self._workout_erg():
                self._skip_block()
            elif self.race and self.race.activate(self._t_session):
                log.info("Bonus activé : %s.", self.race.powerups.active)
                self._flush_race_journal()
            return
        if ev not in BIAS_STEPS:
            return   # ni + ni − (A, flèches, appui ambigu) : rien dans le core (vues de caméra : engine, V12)
        if self._bias_locked():
            # Test de FTP (choix du propriétaire, 01/11) : + et − bloqués pendant les paliers de la rampe,
            # le biais fausserait la meilleure minute ; ils reviennent au retour au calme.
            log.info("Test de FTP : %s ignoré pendant la rampe.", ev.value)
            return
        if erg:
            # ERG (§7.1, SRS §4.4) : ± court = biais ± 2 %, ± long = biais ± 10 % ; en cadence
            # verrouillée (lot O18), cadence cible ± 2 % et ± 10 %.
            erg.change_bias(BIAS_STEPS[ev])
            self._sync_erg_state()
            latency_log.expect_cp()   # nouvelle cible ERG écrite au Control Point
            return
        n = self.cfg.gearing.long_press_gears
        if ev == InputEvent.PLUS_SHORT:
            self.gearing.shift_up()
        elif ev == InputEvent.MINUS_SHORT:
            self.gearing.shift_down()
        elif ev == InputEvent.PLUS_LONG:
            self.gearing.shift_up(n)     # grand pas : plusieurs braquets d'un coup (§7.1)
        elif ev == InputEvent.MINUS_LONG:
            self.gearing.shift_down(n)
        self.state.gear = self.gearing.k
        self._shift_pending = True   # le changement de braquet doit se sentir tout de suite
        latency_log.expect_cp()

    def _drain_inputs(self) -> None:
        if self._identify and time.monotonic() > self._identify["until"]:
            self._identify_done(None)
        for provider in self.inputs:
            while not provider.events.empty():
                ev = provider.events.get_nowait()
                with latency_log.handling(provider):   # lot X7 : étage « evenement » de l'appui suivi
                    if self._identify and ev in (InputEvent.PLUS_SHORT, InputEvent.PLUS_LONG) \
                            and getattr(provider, "_conn_address", "") not in ("", "?", None):
                        self._identify_done(provider._conn_address)   # appui d'identification : pas de menu
                        continue
                    self._handle_input(ev)
        # Statut d'entrée : celui du premier fournisseur (Click s'il est configuré) ; la paire de
        # Click est « connectée » dès qu'un des deux boîtiers l'est.
        clicks = [p for p in self.inputs if isinstance(p, ZwiftClickProvider)]
        if any(p.status == "CONNECTED" for p in clicks):
            self.state.input_status = "CONNECTED"
        else:
            self.state.input_status = self.inputs[0].status if self.inputs else "KEYBOARD"

    # --- pas de simulation ---------------------------------------------------------------

    def _step(self, dt: float, now_mono: float) -> None:
        self._polling_trainer = True   # une erreur du trainer remonte telle quelle (le lanceur relance le core)
        m = self.driver.poll(self._t_session)
        self._polling_trainer = False
        self.state.trainer_status = getattr(self.driver, "status", "MOCK")
        self._journal_devices()
        if self.hr is not None and self.hr.bpm is not None:
            m.hr_bpm = self.hr.bpm   # la ceinture passe avant la fréquence lue par le trainer

        if getattr(self.driver, "control_refused", False) and \
                self.state.session_state in ("READY", "RUNNING", "PAUSED"):
            log.error("Le trainer refuse le contrôle FTMS après deux reprises.")
            self.server.send_error("trainer_control_refused",
                                   "Le trainer refuse les consignes (contrôle FTMS refusé).")
            if self._rec:
                self._finish(True, final_state="ERROR")   # la séance n'est jamais perdue
            else:
                self._set_state("ERROR")
            return

        if self._autoresume and self.state.session_state == "PAUSED":
            reason = self.state.pause_reason
            if (reason == "trainer_lost" and m.connected) or \
                    (reason == "engine_lost" and self.server.engine_connected) or \
                    (reason == "core_restarted" and m.connected and self.server.engine_connected):
                self._on_command("resume", {}, 0)   # essais sans menu : reprise automatique
        if self._start_gate is not None and self.state.session_state == "READY":
            self._step_start_gate(dt, m)
            return
        if self.grandprix is not None and self.state.session_state == "PAUSED":
            self.grandprix.step(GpInput(self._t_session, 0.0, {}, paused=True))   # objets figés, 3 s de grâce
        if self.state.session_state != "RUNNING":
            return
        if not m.connected:
            self._trainer_lost_since = self._trainer_lost_since or now_mono
            if now_mono - self._trainer_lost_since >= 3.0:
                log.warning("Trainer perdu : pause automatique.")
                self._set_state("PAUSED", "trainer_lost")
                return
        else:
            self._trainer_lost_since = None

        self._t_session += dt
        if self.rogue is not None:
            self._step_rogue(dt, m)
            return
        if self.erg:
            self.erg.step(dt, m.cadence_rpm)   # le temps du bloc ne court que pendant RUNNING
            reason = self._ramp_watch.update(dt, m.power_w, m.cadence_rpm, self.erg) if self._ramp_watch else None
            if reason:
                self._end_ramp(reason)
            self._sync_erg_state()
        erg = self.erg
        workout_erg = self._workout_erg()
        free_erg = erg if isinstance(erg, FreeErg) else None
        s = self.physics.s
        tau = self.cfg.trainer.latency_tau_s
        route = self.route
        d = self.physics.direction   # -1 à rebours après un demi-tour (lot N17) : pente et cap retournés
        here = route.sample(s) if route else None           # sample ramène s sur le parcours (boucle)
        grade = d * here.grade_pct if here else 0.0
        ahead = d * route.grade_at(s + d * self.physics.v * tau) if route else 0.0
        if self._chain is not None and self._chain.phase == chain_mod.PHASE_WARP:
            grade = ahead = 0.0   # hyperespace (lot PE1b) : on roule à plat jusqu'au nouveau parcours
        heading = ((here.heading_deg + (180.0 if d < 0 else 0.0)) % 360.0) if here else 0.0
        alt = here.alt_m if here else 0.0
        track = self._track
        if track is not None:   # vélodrome (lot VD3) : air de la salle, à la densité de sa température
            alt = velodrome.hall_altitude_m(alt, self.cfg.velodrome.temperature_c)
        wcfg = self.cfg.wind
        race = self.race
        # Paramètres du pas : équipement de la séance, puis bonus, mode WTF, gravel et vent de travers.
        self.physics.p = self._base_params
        if race:
            race.set_erg(self.state.mode == "ERG")
            # Bonus de masse ou de CdA : paramètres du pas, utilisés aussi par le supplément de vent et
            # d'aspiration ci-dessous (CdA courant, ancien contenu de T7). Pente du parcours inchangée.
            self.physics.p = race.params(self._base_params)
        route_grade = grade
        wtf = self.wtf
        wtf_eff = None
        if wtf is not None:
            # Mode WTF (lot WTF2) : pente transformée pour la physique et la pente envoyée, masse,
            # roulement et vent de la règle en cours ; la puissance mesurée reste celle du journal.
            wtf.set_erg(self.state.mode == "ERG")
            wtf.step(WtfInput(self._t_session, dt, self.physics.s, self.physics.v, m.power_w, m.cadence_rpm,
                              grade, measures_ok=m.connected and not getattr(self.driver, "busy", False)))
            wtf_eff = wtf.effects()
            grade, ahead = wtf.grade(grade, wtf_eff), wtf.grade(ahead, wtf_eff)
            self.physics.p = wtf.physics_params(self._base_params, wtf_eff)
            for bot in self.bots:
                if hasattr(bot, "power_factor"):
                    bot.power_factor = wtf.bot_power_factor(bot.id)
        if self.fil_rouge is not None:
            self._step_fil_rouge(dt, m)
        gcfg = self.cfg.gravel
        surfaced = gcfg.mode != "off" or track is not None   # le bois d'une piste roule même sans gravel (VD3)
        if surfaced:
            # Gravel (lot U21) : roulement multiplié, lissé sur 20 m ; vitesse virtuelle en SIM comme en ERG.
            params = self.physics.p if (race or wtf is not None) else self._base_params
            self._gravel_factor = self._gravel_factor_at(route, s)
            if race:   # Rouleau compresseur (lot TT5) : roulement du bitume, fondu sur 20 m
                self._gravel_factor = race.surface_factor(self._gravel_factor)
            self.physics.p = replace(params, crr=params.crr * self._gravel_factor)
            self._gravel_offset = surface_physics.grade_offset_pct(params.crr, self._gravel_factor, grade)
        if self.wind.active:   # vent figé en pause : son temps est celui de la séance
            self._wind_sample = self.wind.sample(self._t_session)
            self._head_mps = head_component(self._wind_sample, heading)
            # copie du pas : `self.physics.p` peut être `_base_params` lui-même, qui ne doit jamais garder
            # le vent d'un pas (revue du 22 novembre, S2-01 : vent fantôme de la séance suivante)
            self.physics.p = replace(self.physics.p,
                                     wind_mps=self._head_mps + (wtf_eff.wind_add_mps if wtf_eff else 0.0))
            self._cross_mps = cross_component(self._wind_sample, here.heading_deg if here else 0.0)
            # Roue lenticulaire (lot P34) : gain de CdA réduit puis annulé par fort lacet du vent apparent ;
            # CdA du pas seulement (vitesse virtuelle et ressenti), jamais la puissance mesurée (A7).
            ratio = self.progress_svc.crosswind_cda_ratio(
                apparent_yaw_deg(self.physics.v, self.physics.p.wind_mps, self._cross_mps))
            if ratio != 1.0:
                self.physics.p = replace(self.physics.p, cda_m2=self.physics.p.cda_m2 * ratio)
            if wcfg.feel == "ftms":
                self._send_wind(self._head_mps)
        if not (self.wind.active and wcfg.feel == "ftms"):
            self._send_wind(0.0)   # vent coupé ou ressenti en pente : plus de vent périmé (revue S2-02)
        self._wind_offset = 0.0
        traffic = self._traffic_for(route)
        self._suction = 0.0
        if track is not None:   # corde sous 15 km/h dans un virage, ligne des sprinteurs sinon (plan VD §4.3)
            self._lane.home = velodrome.home_lane(track, s, self.physics.v)
        if self.bots or traffic is not None:
            self._update_draft(dt, route, heading, traffic)
        draft = wtf.draft(self._draft_bot, self._draft) if wtf is not None else self._draft   # baleine volante
        if self._suction > 0.0:      # aspiration au dépassement (lot AS6), sans lissage : 1 à 2 s
            draft = min(draft + self._suction, traffic_mod.VEHICLE_ALPHA_CAP)

        if erg and erg.target_active:
            # ERG : cible de puissance, aucune pente envoyée ; la physique garde la pente du terrain.
            self._grade_sent = 0.0
            self.driver.set_target_power(erg.target_w)
        else:
            # Pente envoyée : anticipée de la latence du trainer, braquet appliqué, variation limitée.
            # Piste : toute la gamme décalée vers le dur (`[velodrome] gear_offset_pct`, 14 et 15 novembre).
            place = self.cfg.velodrome.gear_offset_pct if track is not None else 0.0
            target = self.gearing.effective_grade(ahead, self.difficulty_pct / 100.0, place)
            if (self.wind.active and wcfg.feel == "grade") or draft > 0.0:
                # Vent et abri ressentis : supplément de pente avant la limitation de variation et les
                # bornes. Avec feel = "ftms", le vent part dans la commande 0x11 et seul l'abri passe ici.
                # Vent de la physique (0 vent coupé). Avec feel = "ftms", le trainer applique déjà tout le vent :
                # seule la part de l'abri passe ici, calculée au vent apparent (audit du 12 décembre ; avant, sans
                # vent : abri ressenti 2,4 fois trop faible par 6 m/s de face à 40 km/h).
                head = self._head_mps if self.wind.active else 0.0
                # Bonus de masse (Plume, Enclume) : supplément calculé à la masse de base (lot TT2, T-Q3).
                feel_p = race.feel_params(self.physics.p, self._base_params) if race else self.physics.p
                if wcfg.feel == "grade":
                    self._wind_offset = grade_offset_pct(self.physics.v, head, draft, alt,
                                                         feel_p, wcfg.max_grade_offset_pct)
                else:
                    self._wind_offset = draft_grade_offset_pct(self.physics.v, head, draft, alt,
                                                               feel_p, wcfg.max_grade_offset_pct)
                target += self._wind_offset
            if surfaced:
                # Gravel ajouté au vent et à l'abri, le total sous la même borne (lot U21).
                total = surface_physics.combined_offset_pct(self._wind_offset, self._gravel_offset,
                                                            wcfg.max_grade_offset_pct)
                self._gravel_sent = total - self._wind_offset
                target += self._gravel_sent
                self._gravel_stats[2] += self._gravel_sent
                self._gravel_stats[3] += 1
            if wtf_eff is not None:   # supplément du mode WTF borné, puis bornes du mode
                target = wtf.clamp_feel(target + wtf.feel_offset(wtf_eff))
            rate = (self.cfg.trainer.grade_rate_up_pct_per_s
                    if target >= self._grade_sent
                    else self.cfg.trainer.grade_rate_down_pct_per_s)
            max_delta = rate * dt
            shifted = self._shift_pending
            if shifted:   # braquet : pas de limitation de vitesse (seul le relief est lissé)
                self._shift_pending = False
                self._grade_sent = target
            else:
                self._grade_sent += min(max(target - self._grade_sent, -max_delta), max_delta)
            self._feed_road_mass()
            self.driver.set_sim_grade(self._grade_sent, immediate=shifted)

        power_used = race.power(m.power_w) if race else m.power_w
        if wtf_eff is not None:
            power_used = wtf.power(power_used, wtf_eff)
        gp_wind = self.grandprix.wind_mps(GP_ME) if self.grandprix is not None else 0.0
        if gp_wind:   # vent contraire du Grand Prix : physique seulement, sans ressenti (plan GP §7)
            felt = self.physics.p
            self.physics.p = replace(felt, wind_mps=felt.wind_mps + gp_wind)
        s_before = self.physics.s
        ridden_before = (self.physics.distance, self.physics.v)
        self.physics.step(power_used, grade, alt, dt, alpha_draft=draft)
        # Watts économisés avec la physique du pas (vent du Grand Prix compris, audit du 12 décembre), même abri
        # `draft` que la physique (aspiration d'un véhicule et baleine du WTF comprises)
        self._draft_used = draft
        self._draft_w = (round(draft_saving_w(self.physics.v, alt, self.physics.p, draft, grade))
                         if draft >= draft_mod.SHELTER_MIN else None)
        if race:   # temps gagné par le bonus, contre une ombre sans bonus (lot TT-BONUS)
            race.track_gain(self._t_session, self.physics.p, power_used, grade, alt, dt, draft, ridden_before,
                            (self.physics.distance, self.physics.v))
        if gp_wind:
            self.physics.p = felt
        warp = self._chain is not None and self._chain.phase == chain_mod.PHASE_WARP
        if self._chain_swapped:   # nouveau parcours (lot PE1b) : on attend son décor au départ, la distance court
            self.physics.s = 0.0
        elif warp and route is not None:   # hyperespace sur l'ancien parcours : jamais au-delà de ses bouts
            self.physics.s = min(max(self.physics.s, 0.0), route.length_m)
        if track is not None:   # rouler plus haut dans un virage allonge le tour (plan VD §4.2)
            self.physics.s = s_before + (self.physics.s - s_before) * track.progress_factor(
                s_before, velodrome.height_on_track(self._lane.m))
        if surfaced:
            ridden = self.physics.v * dt
            self._gravel_stats[1] += ridden
            if self._gravel_factor > 1.0:
                self._gravel_stats[0] += ridden
        if self.survivor is not None:
            self._survivor_before_bots()
        if self.track_event is not None:
            self._track_before_bots(dt)
        # Lot Y10 : groupes, relais et départs (cycliste déjà avancé, bots au pas précédent)
        unseen = self._unseen_ids()   # Échappée (lot TT4), Furtif du Grand Prix (lot GP4)
        # à rebours (lot N17), le cycliste n'est dans aucun groupe : les bots courent entre eux
        bot_tactics.update_field(self._field, self._racing_bots(), (self.physics.s, self.physics.v) if d > 0 else None, dt,
                                 (lambda s: route.sample(s).grade_pct) if route else None,
                                 route.length_m if route else None, bool(route and route.is_loop), unseen,
                                 self._race_finish_s())
        for bot in self.bots:
            if bot.id in self._survivor_out:
                self._step_retired_bot(bot, dt)
                continue
            params = getattr(bot, "params", None)   # bots à puissance constante : même vent (lot P2)
            if self.wind.active and params is not None and route:
                params.wind_mps = head_component(self._wind_sample, route.sample(bot.s).heading_deg)
            elif params is not None and params.wind_mps:   # bot gardé d'une séance ventée : vent coupé (S2-01)
                params.wind_mps = 0.0
            bot_wind = self.grandprix.wind_mps(bot.id) if self.grandprix is not None and params is not None else 0.0
            if bot_wind:
                params.wind_mps += bot_wind
            bot_s = bot.s
            bot.step(dt, route)
            if bot_wind:
                params.wind_mps -= bot_wind
            self._queue_at_end(bot, route)
            if track is not None and getattr(bot, "physics", None) is not None:   # même règle de distance (VD3)
                bot.physics.s = bot_s + (bot.physics.s - bot_s) * track.progress_factor(
                    bot_s, velodrome.height_on_track(draft_mod.lane_of(bot)))
        if self.survivor is not None:
            self._survivor_after_bots()
        if self.grandprix is not None:
            self._step_grandprix(dt, power_used)
        if self.track_event is not None:
            self._track_after_bots()
        if self.bots or traffic is not None:
            # Lot AS11 : une seule règle pour tous les usagers de la chaussée, dans les deux voies, à la fin du pas
            # (places finales : bots et Grand Prix compris), après les intentions de chacun
            self._road_space_step(route, traffic, self.road_cyclists if traffic is not None else None)

        if race:
            race.step(self._t_session, dt, self.physics.s, m.power_w, self.bots)
            for job in race.take_gain_jobs():
                self._segment_gain(job)
            self._flush_race_journal()
            for msg in race.due_results(self._t_session):
                self.server.send_raw(msg)
        if wtf is not None and self._rec:
            for line in wtf.take_journal():
                self._rec.game({**line, "ts": round(time.time(), 3)})

        p3 = self._power_3s(m.power_w)

        st = self.state
        st.t, st.s, st.v = self._t_session, self.physics.s, self.physics.v
        st.grade, st.grade_sent = grade, round(self._grade_sent, 2)
        st.power, st.power_3s, st.cadence, st.hr = m.power_w, round(p3, 1), m.cadence_rpm, m.hr_bpm
        st.gear = self.gearing.k
        if here:
            st.lat, st.lon, st.alt = here.lat, here.lon, here.alt_m
        if self.bots or self.traffic is not None:
            st.draft = round(self._draft_used, 3)   # l'abri de la physique (audit du 12 décembre)
            st.draft_bot = self._draft_bot if st.draft > 0.0 else None
            st.lane_m = round(self._lane_out(d * self._lane.m), 2)   # repère de la route : à rebours, à gauche de son axe
            st.draft_w = self._draft_w
        else:
            st.draft = st.draft_bot = st.lane_m = st.draft_w = None

        if self._rec and self._t_session >= self._next_record:
            self._next_record += 1.0
            self._rec.record(Record(
                ts=round(time.time(), 3), t=round(self._t_session, 2), lat=st.lat, lon=st.lon,
                alt=round(alt, 2), distance=round(self.physics.distance, 2), speed=round(st.v, 3),
                power=round(m.power_w), cadence=round(m.cadence_rpm), hr=m.hr_bpm,
                grade=round(route_grade, 2), mode=st.mode, gear=self.gearing.k, grade_sent=st.grade_sent,
                difficulty_pct=round(self.difficulty_pct),
                block=workout_erg.index + 1 if workout_erg else None,
                target_w=erg.target_w if erg and erg.target_active else None,
                erg_bias_pct=erg.bias_pct - BIAS_DEFAULT_PCT if erg and erg.target_active else None,
                head_mps=round(self._head_mps, 2) if self.wind.active else None,
                cross_mps=round(self._cross_mps, 2) if self.wind.active else None,
                wind_grade_pct=round(self._wind_offset, 2)
                if (self.wind.active and wcfg.feel == "grade") or self.bots else None,
                # abri de la physique, le même que `draft_w` (audit du 12 décembre) ; sans bot, seulement quand un
                # véhicule abrite ou aspire (lot AS6) : aucune clé en solo
                draft=round(self._draft_used, 3) if self.bots or self._draft_used > 0.0 else None,
                draft_w=self._draft_w if self.bots or self._draft_used > 0.0 else None,
                surface=self._surface_here(route, st.s) if gcfg.mode != "off" else None,
                gravel_grade_pct=round(self._gravel_offset, 2) if gcfg.mode != "off" else None,
                hr_frozen=True if m.hr_bpm is None and getattr(m, "hr_frozen", False) else None,
                erg_kind=free_erg.kind if free_erg else None,
                cadence_target_rpm=free_erg.cadence_target if isinstance(free_erg, CadenceLock) else None,
                pos=round(st.s, 2) if self.physics.distance != self.physics.s else None))
            if self._t_session >= self._next_snapshot:   # lot RC1 : au même instant qu'un relevé
                self._next_snapshot = max(self._next_snapshot + race_resume.SNAPSHOT_EVERY_S, self._t_session)
                self._journal_race_snapshot()

        self._chain_tick()   # lot PE1b : fin de l'hyperespace, objet `chain` de la trame
        # hyperespace (lot PE1b) : ni arrivée ni demi-tour avant le parcours suivant
        if not warp and route and not route.is_loop and \
                (st.s >= route.length_m if d > 0 else st.s <= 0.0):   # pas une boucle
            if not self._u_turn_at_end(route):
                # à rebours (lot N17), le départ du parcours est l'arrivée
                log.info("Arrivée atteinte%s.", "" if d > 0 else " (retour au départ après un demi-tour)")
                self._finish(True)
        elif self._survivor_end_pending:   # éliminé, réglage « terminer la séance » (lot DS2)
            self._survivor_end_pending = False
            self._finish(True)
        elif self.grandprix is not None and self.grandprix.racers[GP_ME].finished is not None \
                and self.state.arrival is None:
            # lot RT2 : l'arrivée ne ferme plus la séance, le cycliste continue au calme (choix du 21 novembre)
            gp = self.grandprix
            log.info("%s : arrivée, %de sur %d.", _GP_TITLES[gp.mode], gp.racers[GP_ME].finished, len(gp.racers))
            self._set_arrival("race" if gp.mode == "race" else "grandprix", gp.racers[GP_ME].finished, len(gp.racers))

    def _queue_at_end(self, bot, route) -> None:
        """Bout d'un parcours en ligne : le bot s'arrête à sa place dans la file d'arrivée (`END_GAP_M` entre deux
        bots, le premier arrivé au bout), jamais sur un bot déjà arrêté. Le fantôme rejoue une séance : pas de file.
        La file oublie un bot reparti (séance relancée, bots changés)."""
        physics = getattr(bot, "physics", None)
        if route is None or route.is_loop or physics is None or getattr(bot, "kind", "") == "ghost":
            return
        end = route.length_m
        ids = {b.id for b in self.bots}
        self._end_queue = [i for k, i in enumerate(self._end_queue)
                           if i in ids and next(b for b in self.bots if b.id == i).s >= end - k * END_GAP_M - 0.5]
        k = self._end_queue.index(bot.id) if bot.id in self._end_queue else len(self._end_queue)
        stop = end - k * END_GAP_M
        if physics.s >= stop:
            physics.s, physics.v = stop, 0.0
            if bot.id not in self._end_queue:
                self._end_queue.append(bot.id)

    def _track_of(self, world) -> velodrome.TrackGeometry | None:
        """Piste du parcours (couche `venue` d'un vélodrome, lot VD3) ; None pour une route ou une couche illisible."""
        venue = getattr(world, "venue", None)
        if not venue or venue.get("kind") != "velodrome":
            return None
        try:
            track = velodrome.geometry_from_venue(venue)
        except velodrome.VelodromeError as exc:
            log.warning("Piste illisible, roulée comme une route : %s", exc)
            return None
        log.info("Vélodrome : piste de %.0f m, virages à %.0f°, bois (facteur %.2f), salle à %.0f °C, sans vent.",
                 track.length_m, track.spec.bank_bend_deg, self.cfg.velodrome.factor_wood,
                 self.cfg.velodrome.temperature_c)
        return track

    def _gravel_factor_at(self, route: Route | None, s: float) -> float:
        """Facteur de roulement en s (lot U21) : colonne `surface` lissée sur 20 m en `auto`, surface imposée
        sinon ; une route sans colonne (monde ouvert compris) est revêtue en `auto`."""
        gcfg = self.cfg.gravel
        if route is None or not hasattr(route, "surface_at"):
            return surface_physics.crr_factor(surface_physics.effective_surface("paved", gcfg.mode), gcfg)
        wood = self.cfg.velodrome.factor_wood if self._track is not None else None
        return surface_physics.blended_factor(route, s, gcfg.mode, gcfg, wood_factor=wood)

    def _surface_here(self, route: Route | None, s: float) -> str:
        here = route.surface_at(s) if route is not None and hasattr(route, "surface_at") else "paved"
        return surface_physics.effective_surface(here, self.cfg.gravel.mode)

    def _log_gravel(self) -> None:
        """Bilan du gravel de la séance, lu par `tools/log_report.py`."""
        unpaved, ridden, offsets, steps = self._gravel_stats
        if self.cfg.gravel.mode == "off" or ridden <= 0.0:
            return
        log.info("Gravel : %.0f m non revêtus sur %.0f m, supplément de pente moyen %.2f points (mode %s)",
                 unpaved, ridden, offsets / steps if steps else 0.0, self.cfg.gravel.mode)
        self._gravel_stats = [0.0, 0.0, 0.0, 0]

    def _rider_lane(self) -> draft_mod.Lane:
        """Écart à l'axe du cycliste (lot AS2) : 1,2 m, placement automatique selon `ride.auto_draft` ; sur une piste,
        ligne des sprinteurs (lot VD4, `velodrome.rider_home_lane`)."""
        track = getattr(self, "_track", None)
        home = velodrome.rider_home_lane(track.spec) if track is not None else draft_mod.RIDER_LANE_M
        return draft_mod.Lane(home, home, auto=self.cfg.ride.auto_draft == "on")

    def _lane_out(self, lane_m: float) -> float:
        """`lane_m` publié : écart à l'axe sur une route, hauteur sur la piste d'un vélodrome (plan VD §4.2). Sur la
        piste, la hauteur est bornée à `TRACK_HEIGHT_OUT_MAX_M` (borne `lane_m` du schéma de `state`) : un coureur
        qui déborde en dépassement (écart jusqu'à -1,5 m, soit 4,1 m de haut) est dessiné en haut de la bande
        publiable au lieu de rendre la trame invalide (test instable du 24 novembre, 3,11 m publiés)."""
        if self._track is None:
            return lane_m
        return min(velodrome.height_on_track(lane_m), TRACK_HEIGHT_OUT_MAX_M)

    def _traffic_for(self, route: Route | None) -> traffic_mod.Traffic | None:
        """Circulation de la route (lot AS6), créée au premier pas sur une route ; aucune sans décor vivant
        (`[render] living`, l'engine n'affiche alors aucun véhicule). Villages de la couche `poi` du .world
        choisi, limite de neige du thème, graine de l'engine."""
        if route is None or not self.cfg.render.living or self._track is not None:
            return None   # vélodrome : salle couverte, pas de circulation (l'engine n'y pose pas le décor vivant)
        src = self._world_src
        if src and src[0] is route and traffic_mod.underwater_route(src[2]):
            return None   # sous l'eau (lot SM1) : ni voitures ni cyclistes du décor, comme living_decor.gd
        if self.traffic is None or self.traffic.base_route is not route:
            src = self._world_src
            villages = traffic_mod.load_villages(src[1], src[2], route.length_m) if src and src[0] is route else []
            self.traffic = traffic_mod.Traffic(
                route=route, seed=TRAFFIC_SEED, villages=villages,
                snow_line_m=traffic_mod.snow_line({"terrain": theme_section(self.cfg.render.theme, "terrain")}),
                unpaved_at=lambda s: surface_physics.effective_surface(
                    route.surface_at(s) if hasattr(route, "surface_at") else "paved", self.cfg.gravel.mode)
                in surface_physics.UNPAVED,
                bench_every_s=float(self.cfg.ride.traffic_bench_s))
        return self.traffic

    def _road_cyclists_for(self, route: Route | None) -> road_cyclists_mod.RoadCyclists | None:
        """Cyclistes du décor (lot AS7), créés avec la circulation (même condition, mêmes villages) : montées
        de la couche `segments` ou de la détection de l'engine, graine de l'engine, budget fixe du core."""
        traffic = self._traffic_for(route)
        if traffic is None:
            return None
        if self.road_cyclists is None or self.road_cyclists.base_route is not route:
            self.road_cyclists = road_cyclists_mod.RoadCyclists(
                route, road_cyclists_mod.climbs_for(route, self._segments), traffic.villages,
                seed=road_cyclists_mod.SEED, half_width_at=self._half_at(route))
        return self.road_cyclists

    def _half_at(self, route: Route | None) -> Callable[[float], float] | None:
        """Option gravel (correctif du 7/11) : demi-largeur sûre de la chaussée en s, pour les vélos (cycliste, bots,
        cyclistes du décor) ; mode lu à chaque appel (menu), largeurs du thème ; None sans parcours."""
        if route is None:
            return None
        if self._surface_widths is None:
            self._surface_widths = surface_physics.surface_widths(theme_section(self.cfg.render.theme, "surfaces"))
        widths = self._surface_widths

        def half_at(s: float) -> float:
            return surface_physics.rideable_half_m(route, s, self.cfg.gravel.mode, widths, 6.0)

        return half_at

    def _update_draft(self, dt: float, route: Route | None, heading_deg: float,
                      traffic: traffic_mod.Traffic | None = None) -> None:
        """Abri derrière les bots (lot P3) : cible de `draft.best_draft`, lissée à 1 s ; abri, roue suivie et
        poussée des bots (lot AS1, `draft.update_bots`), tous sur les positions du pas précédent. Avant eux,
        placement sur la route du cycliste et des bots (lot AS2, `draft.update_lanes`), en diagonale sous un
        vent de travers (lot AS3). Lot AS6 : la
        circulation avance d'abord ; ses véhicules proches dans le même sens sont des obstacles du
        placement, abritent le cycliste (`[ride] vehicle_draft`) et l'aspirent en le doublant."""
        length = route.length_m if route else None
        is_loop = bool(route and route.is_loop)
        near: list[traffic_mod.Vehicle] = []
        riders: list[road_cyclists_mod.Rider] = []
        near_m: list[traffic_mod.Vehicle] = []        # mêmes listes dans le repère de la circulation (lot N23)
        riders_m: list[road_cyclists_mod.Rider] = []
        road_users: list[Any] = []                    # tous les usagers de la route (voitures d'équipe, lot GP4)
        rider_u = self.physics.s
        cyclists: road_cyclists_mod.RoadCyclists | None = None
        if traffic is not None:
            # Lot N23 : à rebours, circulation et cyclistes du décor roulent sur le parcours retourné (u = L - s),
            # où le cycliste avance encore vers les u croissants, sur la droite de son sens de marche ; les bots,
            # qui gardent le sens du parcours, y viennent en face
            d = self.physics.direction
            traffic.set_direction(d)
            rider_u = traffic.model_s(self.physics.s)
            bot_places = [(traffic.model_s(b.s), d * (draft_mod.BOT_LANE_M if draft_mod.lane_of(b) is None
                                                       else draft_mod.lane_of(b))) for b in self.bots]
            # Lot AS7 : cyclistes du décor d'abord, comme living_decor.gd, qui laissent la place aux bots ;
            # ils voient les véhicules du pas précédent et sont des obstacles pour la circulation
            cyclists = self._road_cyclists_for(route)
            if cyclists is not None:
                cyclists.set_direction(d, self.physics.s)
                cyclists.vehicles = traffic.vehicles
                # Lot AS10 : à la vraie place du cycliste en travers (repère du décor, lot N23 : à droite de son sens)
                # revue C5-06 : sans les bots arrivés, arrêtés sur la ligne et hors du jeu (comme `_road_space_step`)
                running = [p for b, p in zip(self.bots, bot_places)
                           if length is None or is_loop or b.s < length]
                cyclists.update(rider_u, self.physics.v, dt, bots=running, rider_lane=self._lane.m)
                riders_m = cyclists.near(rider_u)
                riders = [cyclists.on_route(r) for r in riders_m]
            others = [traffic_mod.Other(s, lat, d) for s, lat in bot_places]
            others += [traffic_mod.Other(r.s, r.lane_m, r.dir) for r in (cyclists.riders() if cyclists else [])]
            others.append(traffic_mod.Other(rider_u, self._lane.m, 1))
            traffic.update(rider_u, self.physics.v, dt, others=others)
            near_m = traffic.near(rider_u)
            near = [traffic.on_route(v) for v in near_m]
            road_users = [traffic.on_route(v) for v in traffic.vehicles]
            road_users += [cyclists.on_route(r) for r in (cyclists.riders() if cyclists else [])]
        ws = self._wind_sample if self.wind.active else None

        def cross_at(heading: float) -> float:
            return cross_component(ws, heading) if ws else 0.0

        def wind_on(road: Any) -> Callable[[float], tuple[float, float]]:
            def wind_at(s: float) -> tuple[float, float]:
                heading = road.sample(s).heading_deg
                return head_component(ws, heading), cross_at(heading)
            return wind_at

        wind_at = wind_on(route) if route else None

        racing = self._racing_bots()   # un bot éliminé (Dernier survivant) n'abrite plus personne
        unseen = self._unseen_ids()
        for b in self.bots:   # Furtif (lot GP4) : le bot n'abrite plus ceux qui le suivent
            b.shelters = b.id not in unseen
        # Usagers de la route (lots AS6 et AS7) : circulation et cyclistes du décor, dans les deux sens, vitesse
        # comptée dans le sens du parcours ; la voiture d'équipe n'apparaît pas sur eux ni juste avant de les croiser
        road = [((u.s, u.length * 0.5, u.lateral, u.half_width), u.dir * u.speed_mps)
                if isinstance(u, traffic_mod.Vehicle) else
                ((u.s, 0.5 * draft_mod.BIKE_LENGTH_M, u.lane_m, 0.5 * draft_mod.RIDER_WIDTH_M), u.dir * u.v)
                for u in road_users]
        self._escorts = self._gp_escorts(road)
        cars = self._escorts + [v for v in near if v.dir == 1]   # voiture d'équipe (lot GP4) : un véhicule d'AS6
        reverse = self.physics.direction < 0   # à rebours (lot N17) : ni abri ni bots ; placement parmi ceux du même sens (AS10)
        # Voiture d'équipe (lot GP4) : le coureur remorqué et sa voiture se placent d'un seul bloc (gabarit de la
        # voiture, du pare-chocs avant à la roue arrière) : le bloc double les coureurs plus lents et les autres
        # l'évitent, la voiture ne passe plus à travers un coureur devant
        towed = self._escort_kinds()
        blocks: list[tuple[draft_mod.Lane, float, float]] = []

        def runner(rid: str, s: float, v: float, lane: draft_mod.Lane) -> tuple[float, float, draft_mod.Lane]:
            return escort_block(s, lane, towed.get(rid), blocks), v, lane

        runners = [] if reverse else [runner(GP_ME, self.physics.s, self.physics.v, self._lane)]
        runners += [runner(b.id, b.s, b.v, b.lane) for b in self.bots   # éliminé : placement coupé, il glisse au bas-côté
                    if getattr(b, "kind", "constant") == "constant" and getattr(b, "lane", None) is not None
                    and (length is None or is_loop or b.s < length)]   # arrivé : arrêté sur la ligne, hors du jeu (lot PL1)
        # Lot AS11 (règle unique) : les coureurs du sens du parcours se placent parmi tous les usagers de ce sens, pas
        # seulement ceux proches du cycliste (à rebours, les bots, en face, rattrapaient sans les voir les cyclistes du
        # décor de leur sens : rejeu Route du Sud, 295 contacts « bot / décor »)
        runners += [(v.s, v.speed_mps, draft_mod.Lane(v.lateral, v.lateral, auto=False, half_width=v.half_width,
                                                       length=v.length))
                    for v in road_users if isinstance(v, traffic_mod.Vehicle) and v.dir == 1]
        runners += [(r.s, r.v, draft_mod.Lane(r.lane_m, r.lane_m, auto=False))
                    for r in road_users if isinstance(r, road_cyclists_mod.Rider) and r.dir == 1]
        draft_mod.update_lanes(runners, dt, length, is_loop, wind_at if ws and route else None,
                               self._half_at(route))
        if reverse and traffic is not None:
            # Lot N23 : à rebours, le cycliste se place parmi les véhicules et les cyclistes du décor de son sens
            # (il double le tracteur lent devant lui), dans le repère de la circulation (u = L - s) ; les bots, en
            # face, n'en sont pas
            half = self._half_at(route)
            back = [(rider_u, self.physics.v, self._lane)]
            back += [(v.s, v.speed_mps, draft_mod.Lane(v.lateral, v.lateral, auto=False, half_width=v.half_width,
                                                        length=v.length)) for v in near_m if v.dir == 1]
            back += [(r.s, r.v, draft_mod.Lane(r.lane_m, r.lane_m, auto=False)) for r in riders_m if r.dir == 1]
            draft_mod.update_lanes(back, dt, length, is_loop, wind_on(traffic.route) if ws else None,
                                   (lambda u: half(traffic.model_s(u))) if half else None)
        escort_unblock(blocks)

        cross = cross_at(heading_deg)
        rider = None if reverse else \
            draft_mod.Source(self.physics.s, self.physics.v, lane_m=self._lane.m, cda_m2=self.physics.p.cda_m2,
                             shelters=bot_tactics.RIDER_ID not in unseen)   # Échappée (TT4), Furtif (GP4)
        draft_mod.update_bots(racing, rider, dt, length, is_loop,
                              (lambda b: cross_at(route.sample(b.s).heading_deg)) if ws and route else None)
        sources = list(racing) + [road_cyclists_mod.DraftSource(r.s, r.v, road_cyclists_mod.source_id(r.id),
                                                                  r.lane_m) for r in riders if r.dir == 1]
        boost = self.race.draft_boost() if self.race else None   # Aspiration + (lot TT3)
        target, bot_id = (0.0, None) if reverse else \
            draft_mod.best_draft(self.physics.s, sources, length, is_loop,
                                 self.physics.v, self._head_mps, cross, lane_m=self._lane.m,
                                 boost=boost)
        if cars and self.cfg.ride.vehicle_draft == "on" and not reverse:
            v_alpha, v_id = traffic_mod.vehicle_draft(self.physics.s, self._lane.m, cars, self.physics.v,
                                                      self._head_mps, cross)
            if v_alpha > target:
                target, bot_id = v_alpha, v_id
        self._suction = 0.0 if reverse else traffic_mod.pass_suction(self.physics.s, self.physics.v, self._lane.m, cars)
        self._draft = draft_mod.smooth(self._draft, target, dt)
        if bot_id is not None:
            self._draft_bot = bot_id
        elif self._draft == 0.0:
            self._draft_bot = None
        for bot in self.bots:   # poussée vers l'avant : le bot suivi de près résiste un peu moins
            base = self._bot_cda.get(id(bot))
            if base is not None:
                bot.params.cda_m2 = base * (1.0 - getattr(bot, "push", 0.0))

    def _road_space_step(self, route: Route | None, traffic: traffic_mod.Traffic | None,
                         cyclists: road_cyclists_mod.RoadCyclists | None) -> None:
        """Registre de la chaussée (lot AS11) : cycliste, voitures d'équipe, bots, véhicules et groupes de cyclistes du
        décor, dans les deux voies et dans le repère de la circulation (u = L − s à rebours, lot N23), placés par
        `road_space.resolve` ; les places corrigées sont écrites dans les modèles et comptées (`road_space_counts`)."""
        d = self.physics.direction
        model = traffic.model_s if traffic is not None else (lambda x: x)
        length = route.length_m if route else None
        is_loop = bool(route and route.is_loop)
        bodies: list[road_space_mod.Body] = []
        owners: dict[str, Any] = {}
        hw_bike = road_space_mod.BIKE_HALF_WIDTH_M
        lo, hi = draft_mod.PASS_LANE_MIN_M, draft_mod.LANE_MAX_M
        bike_lo, bike_hi = (lo, hi) if d > 0 else (-hi, -lo)
        bodies.append(road_space_mod.Body("me", "rider", model(self.physics.s), self._lane.m, self.physics.v, 1,
                                          move_s=False, group=GP_ME, name="cycliste"))
        gp = self.grandprix
        racers = list(gp.racers) if gp is not None else []
        for e in self._escorts:
            idx = int(e.id[2:]) if e.id[2:].isdigit() else -1
            grp = racers[idx] if 0 <= idx < len(racers) else e.id
            hl, hw = road_space_mod.gabarit(e.kind)
            bodies.append(road_space_mod.Body(e.id, "escort", model(e.s), d * e.lateral, e.speed_mps, d, hl, hw,
                                              move_s=False, group=grp, name=e.kind))
        for b in self.bots:
            lane = getattr(b, "lane", None)
            if lane is None or getattr(b, "kind", "constant") != "constant":
                continue   # fantôme : il passe à travers (comme pour le placement)
            if length is not None and not is_loop and b.s >= length:
                continue   # arrivé : arrêté sur la ligne, hors du jeu (lot PL1)
            # un bot peut être retenu en long (quelques centimètres, à la vitesse de celui qu'il touche) : sa voie
            # seule ne suffit pas, son placement l'y ramène (rejeu Grand Prix à onze, « bot / bot » roue dans la roue)
            body = road_space_mod.Body(f"bot:{b.id}", "bot", model(b.s), d * lane.m, b.v, d, lat_min=bike_lo,
                                       lat_max=bike_hi, group=b.id, name=f"bot {b.id}", push=False)
            bodies.append(body)
            owners[body.id] = b
        if traffic is not None:
            for v in traffic.vehicles:
                hl, hw = road_space_mod.gabarit(v.kind)
                edge = road_space_mod.ROAD_HALF_M - hw
                body = road_space_mod.Body(f"v:{v.id}", "vehicle", v.s, v.lateral, v.speed_mps, v.dir, hl, hw,
                                           -edge, edge, name=v.kind)
                bodies.append(body)
                owners[body.id] = v
        if cyclists is not None:
            for g in cyclists.groups:
                if not g.members:
                    continue
                ss = [g.s - g.dir * m.dl for m in g.members]
                ls = [m.lateral for m in g.members]
                mid_l = 0.5 * (min(ls) + max(ls))
                half_l = 0.5 * (max(ls) - min(ls))
                body = road_space_mod.Body(
                    f"g:{g.id}", "cyclist", 0.5 * (min(ss) + max(ss)), mid_l,
                    road_cyclists_mod._step_mps(g), g.dir, 0.5 * (max(ss) - min(ss)) + road_space_mod.BIKE_HALF_LEN_M,
                    half_l + hw_bike, -road_space_mod.ROAD_HALF_M + half_l + hw_bike,
                    road_space_mod.ROAD_HALF_M - half_l - hw_bike, name=g.case)
                bodies.append(body)
                owners[body.id] = g
        if len(bodies) < 2:
            return
        rep = road_space_mod.resolve(bodies)
        for c in rep.corrections:
            key = f"{c.role}/{c.against_role}" if c.resolved else f"{c.role}/{c.against_role} (coincé)"
            self.road_space_counts[key] += 1
            if not c.resolved:
                continue
            owner = owners.get(c.id)
            if c.role == "bot" and owner is not None:
                owner.lane.m += d * c.dlat
                owner.lane.rate = 0.0
                phys = getattr(owner, "physics", None)
                if phys is not None and c.ds:
                    phys.s += d * c.ds        # repère de la circulation (u = L − s à rebours) vers celui du parcours
                    phys.v = max(0.0, min(phys.v, c.v))   # retenu derrière (jamais avancé, `push` faux)
            elif isinstance(owner, traffic_mod.Vehicle):
                owner.s += c.ds
                owner.lateral += c.dlat
                owner.speed_mps = min(owner.speed_mps, c.v)
                # MR9 : vitesse envoyée à l'engine = celle de la place corrigée (poussé devant le cycliste plus rapide :
                # sa vitesse). Avec l'ancienne, l'engine l'extrapolait plus lent entre deux listes et le cycliste
                # le rattrapait à l'écran (contacts « moto / cycliste » du rejeu de la Corniche d'Or à 70 km/h).
                owner.step_mps = c.v
            elif isinstance(owner, road_cyclists_mod.Group):
                owner.s += c.ds
                for m in owner.members:
                    m.lateral += c.dlat
                    m.lat_v = 0.0
                if c.v != road_cyclists_mod._step_mps(owner):   # retenu derrière, ou poussé devant à la vitesse du plus rapide
                    owner.speed_mps = c.v
                    owner.step_mps = c.v

    def _fill_vehicles_frame(self) -> None:
        """Lot AS11 (révision 1.20) : le core seul fait rouler les usagers de la route ; il les envoie tous, par parties
        d'au plus `ROAD_PART_MAX`, une partie par trame (`_road_part`) : véhicules (voitures d'équipe du Grand Prix
        d'abord) puis cyclistes du décor, un groupe jamais coupé entre deux parties. `road_part` = [rang, parties] de
        la liste de la trame ; à la dernière partie d'une sorte, l'engine retire ceux qu'aucune partie n'a donnés."""
        self.state.vehicles = None
        self.state.riders = None
        self.state.road_part = None
        traffic, cyclists = self.traffic, self.road_cyclists
        if traffic is None and not self._escorts:
            self._road_queue = []
            return
        if not self._road_queue:
            self._road_queue = self._road_parts(traffic, cyclists)
        kind, rank, parts, ids = self._road_queue.pop(0)
        if kind == "vehicles":
            by_id = {v.id: v for v in self._escorts}
            if traffic is not None:
                by_id.update({v.id: traffic.on_route(v) for v in traffic.vehicles})
            self.state.vehicles = traffic_mod.state_list(by_id[i] for i in ids if i in by_id)
        else:
            wanted = set(ids)
            self.state.riders = road_cyclists_mod.state_items(
                cyclists.on_route(r) for r in cyclists.riders() if r.group in wanted) if cyclists is not None else []
        self.state.road_part = [rank, parts]

    def _road_parts(self, traffic: traffic_mod.Traffic | None,
                    cyclists: road_cyclists_mod.RoadCyclists | None) -> list[tuple[str, int, int, list[str]]]:
        """Parties d'un tour des listes `vehicles` et `riders` (lot AS11), du plus proche au plus loin du cycliste :
        identifiants des véhicules, puis des groupes de cyclistes du décor (un groupe tient dans une partie)."""
        me = self.physics.s
        cars = [v.id for v in self._escorts]
        if traffic is not None:
            u = traffic.model_s(me)
            cars += [v.id for v in sorted(traffic.vehicles, key=lambda v: abs(v.s - u))]
        veh = [cars[k:k + ROAD_PART_MAX] for k in range(0, len(cars), ROAD_PART_MAX)] or [[]]
        groups: list[list[str]] = [[]]
        sizes = [0]
        if cyclists is not None:
            u = cyclists.model_s(me)
            for g in sorted(cyclists.groups, key=lambda g: abs(g.s - u)):
                if not g.members:
                    continue
                if sizes[-1] + len(g.members) > ROAD_PART_MAX and groups[-1]:
                    groups.append([])
                    sizes.append(0)
                groups[-1].append(g.id)
                sizes[-1] += len(g.members)
        out = [("vehicles", k, len(veh), ids) for k, ids in enumerate(veh)]
        if cyclists is not None:
            out += [("riders", k, len(groups), ids) for k, ids in enumerate(groups)]
        return out

    def _fill_riders_frame(self) -> None:
        """Lot AS11 : la liste `riders` part avec les parties de `_fill_vehicles_frame` (rien à faire ici)."""

    def _fill_wind_frame(self) -> None:
        """Champ `wind` une trame sur quinze, jamais dans la trame qui porte `devices` (taille de la trame)."""
        st = self.state
        st.wind = None
        if not self.wind.active:
            return
        if self._frame_count % WIND_FRAME_EVERY == 0 or self._wind_pending:
            if st.devices is not None:
                self._wind_pending = True
            else:
                self._wind_pending = False
                st.wind = wind_frame(self._wind_sample, self._head_mps)

    # --- boucle principale ---------------------------------------------------------------

    # --- reprise d'une course après un plantage (lot RC1, race_resume.py) --------------------------------

    def _journal_race_snapshot(self) -> None:
        """Ligne `race_snapshot` : la course en cours (Course, Grand Prix, Dernier survivant), pour la reprendre."""
        gp, sv = self.grandprix, self.survivor
        if self._rec is None or (gp is None and sv is None):
            return
        line: dict[str, Any] = {
            "kind": "race_snapshot", "format": race_resume.FORMAT, "version": __version__,
            "ts": round(time.time(), 3), "t": round(self._t_session, 2),
            "mode": gp.mode if gp is not None else "survivor", "seed": self._race_seed,
            "origin_m": round(self._race_origin_m, 3), "objective": self._start_objective,
            "bots": [race_resume.bot_state(b) for b in self.bots]}
        if gp is not None:
            line["gp"] = race_resume.gp_state(gp)
            frame = gp.frame(GP_ME)   # lot RC3 : place et tour écrits au menu du lancement suivant
            line.update({"place": frame["place"], "of": frame["of"], "lap": frame.get("lap")})
        if sv is not None:
            line["survivor"] = race_resume.survivor_state(sv)
            line.update({"alive": len(sv.alive), "of": len(sv.racers), "place": sv.racers[SURVIVOR_ME].place})
            line["survivor_out"] = {k: round(v, 2) for k, v in self._survivor_out.items()}
        if self.race is not None:
            line["standings"] = race_resume.standings_state(self.race.standings)
        run = self._league_run
        if run is not None:
            line["league"] = {"number": run["number"], "index": run["index"], "classic": bool(run.get("classic"))}
        self._rec.game(line)

    @staticmethod
    def _race_started(lines: list[dict]) -> bool:
        """Vrai si le journal a commencé une course reprise par le lot RC1 (sans instantané : coupée avant 5 s)."""
        return any(ln.get("kind") in ("gp_start", "survivor_start") for ln in lines)

    def _resume_race(self, rs: ResumeState) -> None:
        """Reprend la course du journal ; la séance continue sans la course (bots de la ligne de commande, rien
        compté à la ligue : la manche se recourt) si l'instantané est absent, d'une autre version ou refusé."""
        try:
            self._restore_race(rs)
        except (race_resume.SnapshotError, KeyError, TypeError, ValueError) as exc:
            log.warning("Course non reprise après le plantage : %s ; la séance reprend sans elle "
                        "(une manche de la ligue n'est pas comptée et se recourt).", exc)
            self.grandprix = self.survivor = None
            self.state.gp = self.state.survivor = None
            self._league_run = self._elo_race = None
            self._survivor_out = {}
            self._set_bots(list(self._cli_bots))
            self._new_race()

    def _restore_race(self, rs: ResumeState) -> None:
        snap = race_resume.check(rs.race, __version__)
        mode, route = snap["mode"], self.route
        if route is None:
            raise race_resume.SnapshotError("parcours absent")
        ahead = max(rs.t - float(snap["t"]), 0.0)   # relevés écrits après l'instantané (5 s au plus)
        here = (self.physics.s, self.physics.distance, self.physics.direction)
        self._start_objective = snap.get("objective")
        league_snap = snap.get("league")
        args: dict[str, Any] = {"league": True} if league_snap else {}
        if league_snap and league_snap.get("classic"):   # lot CH5 : la classique reprise comme une manche
            args["classic"] = True
        refused: list[str] = []
        send_error = self.server.send_error
        self.server.send_error = lambda code, message: refused.append(message)   # type: ignore[method-assign]
        self.physics.place(float(snap["origin_m"]))   # plateau recomposé comme au départ, à la place du départ
        try:
            self._league_run = None
            if league_snap:
                field = self._league_field(args, mode)
            elif mode == "survivor":
                field = self._survivor_field(args)
            else:
                field = self._grandprix_field(args, mode)
        finally:
            self.server.send_error = send_error   # type: ignore[method-assign]
            self.physics.place(*here)
        if field is None:
            raise race_resume.SnapshotError("plateau refusé : " + (refused[0] if refused else "raison inconnue"))
        run = self._league_run
        if league_snap and (run is None or run["index"] != league_snap["index"] or run["number"] != league_snap["number"]):
            raise race_resume.SnapshotError("la manche de la ligue n'est plus celle de l'instantané")
        states = {d["id"]: d for d in snap["bots"]}
        field = [b for b in field if b.id in states]   # Dernier survivant : bots éliminés déjà retirés
        race_resume.check_field(field, snap["bots"])
        self._set_bots(field)
        end = None if route.is_loop else route.length_m
        for b in field:   # places de la reprise avant `_new_race`, qui chronomètre les segments depuis là
            race_resume.apply_bot_state(b, states[b.id], ahead, end)
        saved = self.bot_tactics_seed
        self.bot_tactics_seed = int(snap["seed"])   # même graine : même forme du jour des bots
        try:
            self._new_race(classic=mode == "race", game_mode=mode)
        finally:
            self.bot_tactics_seed = saved
        for b in field:   # `_new_race` a recalibré les bots (réserve pleine) : l'état de l'instantané par-dessus
            race_resume.apply_bot_state(b, states[b.id], ahead, end)
        self._race_origin_m = float(snap["origin_m"])
        if mode == "survivor":
            self._survivor_out = {k: float(v) for k, v in snap.get("survivor_out", {}).items() if k in states}
            self._start_survivor(restore=snap["survivor"])
        else:
            self._start_grandprix(mode, restore=snap["gp"])
        if self.race is not None and snap.get("standings"):
            race_resume.apply_standings_state(self.race.standings, snap["standings"])
        self._lane = self._rider_lane()
        self._next_snapshot = self._t_session + race_resume.SNAPSHOT_EVERY_S
        self._journal_race_snapshot()   # la course reprise est à nouveau reprenable
        place = self.grandprix.place(GP_ME) if self.grandprix is not None else None
        log.info("Course reprise après un plantage : %s, %d bots%s%s.", mode, len(field),
                 f", {place}e" if place else "", ", manche de la ligue" if league_snap else "")

    def resume_session(self, path: Path) -> ResumeState:
        """Reprend une séance après un plantage du core (lot N8), en `PAUSED` / `core_restarted`.

        Recharge le parcours et l'entraînement du journal, restaure temps, distance, braquet,
        bloc ERG et biais, puis continue le même journal (événement `resume_after_crash`).
        Lève `ResumeError` si le journal ne peut pas être repris.
        """
        rs = load_resume_state(path)
        if rs.route_id == rogue_mode.JOURNAL_ROUTE_ID:
            return self._resume_rogue(path, rs)
        route_id = rs.current_route_id or "demo"   # lot PE1b : le dernier parcours enchaîné
        self._select_route(route_id, previous="IDLE")
        if self.state.session_state != "READY":
            raise ResumeError(f"parcours « {route_id} » du journal introuvable")
        if rs.workout_id:
            self._select_workout(rs.workout_id)
            if self._workout is None:
                raise ResumeError(f"entraînement « {rs.workout_id} » du journal introuvable")

        self._set_session_clock(rs.t)
        self.physics.place(rs.s, rs.distance, rs.direction)   # sens et distance repris du journal (lot N17)
        self.state.dir = -1 if rs.direction < 0 else None
        if rs.gear is not None and 1 <= int(rs.gear) <= self.gearing.n_gears:
            self.gearing.k = int(rs.gear)
        self.state.gear = self.gearing.k
        if self._workout and rs.block is not None:
            erg = ErgController(self._workout, self.cfg.rider.ftp_w)
            erg.index = min(max(int(rs.block) - 1, 0), len(self._workout.blocks) - 1)
            erg.t_block = min(rs.t_block, erg.block.duration_s)
            if rs.erg_bias_pct is not None:
                erg.bias_pct = BIAS_DEFAULT_PCT + rs.erg_bias_pct
            self.erg = erg
            self._watch_ramp()
        elif rs.erg_kind in ("free", "cadence"):
            # ERG d'une session libre (lot O18) : même mode, même cible et même cadence cible.
            ftp = self.cfg.rider.ftp_w
            w = rs.target_w if rs.target_w is not None else start_power(None, ftp)
            self.erg = FreeErg(w) if rs.erg_kind == "free" else \
                CadenceLock(rs.cadence_target_rpm or start_cadence(None), w, ftp)
        self._sync_erg_state()
        st = self.state
        st.t, st.s, st.v = rs.t, rs.s, 0.0

        self._rec = SessionRecorder(self.journal_dir, rs.route_id or route_id, on_failure=self._on_recording_failure,
                                    workout_id=rs.workout_id, resume_path=path, lines=rs.lines,
                                    source=self._journal_source(), profile=self.profile_ctx.journal_header())
        if len(rs.chain_legs) > 1:
            # séance qui avait déjà enchaîné (lot PE1b) : une session libre, l'enchaînement reste proposé. Sans
            # enchaînement, le journal ne dit pas le mode du départ : pas d'enchaînement après la reprise.
            self._chain = chain_mod.ChainSession(legs=[chain_mod.Leg(r, ts, 0.0) for r, ts in rs.chain_legs])
            self._chain_mode = "ride"
        if rs.running:
            # Le chronomètre s'arrête à la dernière ligne écrite avant le plantage.
            self._rec.event("pause", rs.last_ts, "core_restarted")
        self._rec.event("resume_after_crash", time.time())
        self._device_up = self._device_states()
        self._next_record = float(int(rs.t)) + 1.0
        if rs.race is not None or self._race_started(rs.lines):
            self._resume_race(rs)   # lot RC1 : la course entière, ou la séance sans elle si l'instantané est refusé
        else:
            self._new_race()   # segments repris à la position du journal ; points et maillots repartent à zéro
        self.state.session_state = "PAUSED"   # la pause est déjà au journal
        self._set_state("PAUSED", "core_restarted")
        log.info("Séance reprise après un plantage du core : %s (t %.0f s, %.0f m%s).", path, rs.t, rs.s,
                 f", bloc {rs.block}" if rs.block else "")
        return rs

    def _resume_rogue(self, path: Path, rs: ResumeState) -> ResumeState:
        """Reprise d'une run Cyber-Rogue : au début de la phase du dernier instantané (lot R8)."""
        snap = rs.rogue
        if snap is None:
            raise ResumeError("aucun instantané de la run dans le journal")
        try:
            req = snap["req"]
            request = rogue_mode.RunRequest(req["objective"], int(req["duration_min"]), int(req["seed"]),
                                            float(req["w_prime_j"]), str(snap.get("chassis", "standard")))
            self.rogue = rogue_mode.RogueMode(self.cfg, request, rogue_balance(), params=PhysicsParams.from_config(self.cfg))
            self.rogue.restore(snap)
        except (KeyError, TypeError, ValueError, EOFError, zlib.error) as exc:
            self.rogue = None
            raise ResumeError(f"instantané de la run illisible : {exc}") from exc
        self.route, self._segments, self.race, self.erg, self._workout = None, (), None, None, None
        self.physics = RiderPhysics(PhysicsParams.from_config(self.cfg))   # sans équipement (lot V5)
        self._t_session, self._grade_sent, self._rogue_dist = rs.t, 0.0, rs.s
        self._sync_erg_state()
        st = self.state
        st.route_id, st.route_length_m, st.t, st.s, st.v = None, None, rs.t, rs.s, 0.0
        st.gear, st.gears_total = self.rogue.gear, self.rogue.balance.gear_max
        st.lat = st.lon = st.alt = None
        self._rec = SessionRecorder(self.journal_dir, rogue_mode.JOURNAL_ROUTE_ID, on_failure=self._on_recording_failure,
                                    resume_path=path, lines=rs.lines, source=self._journal_source(),
                                    profile=self.profile_ctx.journal_header())
        if rs.running:
            self._rec.event("pause", rs.last_ts, "core_restarted")
        self._rec.event("resume_after_crash", time.time())
        self._device_up = self._device_states()
        self._next_record = float(int(rs.t)) + 1.0
        self.state.session_state = "PAUSED"
        self._set_state("PAUSED", "core_restarted")
        log.info("Run Cyber-Rogue reprise après un plantage du core : %s (t %.0f s, phase %s).", path, rs.t,
                 self.rogue.phase)
        return rs

    def check_autostart_commands(self, commands: list[tuple[str, dict]]) -> None:
        """Vérifie les parcours et entraînements d'une séance verrouillée avant d'ouvrir les ports (lot EP1)."""
        for name, args in commands:
            if name == "select_route":
                self.check_autostart(str(args.get("route_id") or ""), None)
            elif name == "select_workout" and args.get("workout_id"):
                try:
                    self._load_workout(str(args["workout_id"]))
                except WorkoutError as exc:
                    raise AutostartError(f"entraînement « {args['workout_id']} » refusé : {exc}") from exc

    def _play_autostart(self, commands: list[tuple[str, dict]]) -> None:
        """Joue la séance verrouillée comme les menus l'auraient fait (lot EP1) ; `AutostartError` au premier
        refus du core : aucune séance ne part à moitié réglée ni sur la partie d'avant."""
        refused: list[str] = []
        send_error = self.server.send_error

        def note(code: str, message: str) -> None:
            refused.append(f"{code} : {message}")
            send_error(code, message)

        self.server.send_error = note   # type: ignore[method-assign]
        try:
            for name, args in commands:
                self._on_command(name, dict(args), 0)
                if refused:
                    raise AutostartError(f"séance verrouillée refusée à « {name} » ({refused[0]})")
        finally:
            self.server.send_error = send_error   # type: ignore[method-assign]
        if self.state.session_state == "READY" and self._start_gate is None:
            raise AutostartError(f"séance verrouillée non partie (état {self.state.session_state})")

    def check_autostart(self, route_id: str, workout_id: str | None) -> None:
        """Vérifie parcours et entraînement d'un `--autostart` avant d'ouvrir les ports (lot J1).

        Lève `AutostartError` avec un message clair : aucune séance ne démarre sur un mauvais
        parcours ou sans l'entraînement demandé.
        """
        if not ROUTE_ID_RE.match(route_id):
            raise AutostartError(f"identifiant de parcours invalide : {route_id!r}")
        try:
            if route_id == "demo":
                ensure_demo_world(self.routes_root)
            load_world(find_world(route_id, self.routes_root))
        except WorldError as exc:
            raise AutostartError(f"parcours « {route_id} » refusé : {exc}") from exc
        if workout_id:
            try:
                self._load_workout(workout_id)
            except WorkoutError as exc:
                raise AutostartError(f"entraînement « {workout_id} » refusé : {exc}") from exc

    async def run(self, autostart: bool = False, route_id: str = "demo",
                  workout_id: str | None = None, resume: Path | None = None, game_mode: str | None = None,
                  commands: list[tuple[str, dict]] | None = None) -> None:
        """Boucle de séance. Avec `autostart` : select_route, select_workout éventuel, puis start (avec
        `mode` = `game_mode` s'il est donné : `wtf` ou `survivor`, bancs du PC).

        Lève `AutostartError` avant d'ouvrir les ports IPC si le parcours ou l'entraînement
        demandé est refusé. Avec `resume` (lot N8) : reprise du journal donné à la place du
        lancement ; `autostart` garde la reprise automatique dès que l'engine et le trainer
        sont là (essais sans menu).
        """
        if commands is None:   # `--route`, `--workout`, `--mode` : la liste courte, même chemin qu'un fichier
            commands = seance_file.from_options(route_id, workout_id, game_mode)
        if autostart and resume is None:
            self.check_autostart_commands(commands)
        # W' estimé (lot R16) : attendu au plus 3 s avant d'ouvrir les ports, pour être dans le premier hello_ack ;
        # au-delà, il arrive au hello_ack suivant (engine relancé ou reconnecté).
        await asyncio.wait({self._spawn(self._publish_w_prime_estimate())}, timeout=W_PRIME_ESTIMATE_WAIT_S)
        self._spawn(self._refresh_rider_curve())   # courbe du cycliste pour les bots (lot PP6)
        self._resumed_journal = resume
        self.fit_in_background = True   # revue S1-02 : plus d'export FIT dans la boucle
        self._publish_interrupted()   # lot O34 : dans le premier hello_ack
        profile_backups.start_weekly(self.profile_ctx, self.profiles_base)   # lot SV1 : copie de la semaine
        self.server.start()
        tasks = [asyncio.create_task(p.run(), name=type(p).__name__)
                 for p in self._services() if hasattr(p, "run")]  # trainer prioritaire
        loop = asyncio.get_running_loop()
        # SIGHUP : terminal fermé. Sans gestionnaire, le processus mourrait sans relâcher le
        # trainer et BlueZ garderait la liaison ouverte (trainer réservé pour les autres applis).
        for name in ("SIGINT", "SIGTERM", "SIGHUP"):
            if hasattr(signal, name):
                try:
                    loop.add_signal_handler(getattr(signal, name), self.stop_event.set)
                except NotImplementedError:
                    pass
        if resume is not None:
            self._autoresume = autostart
            try:
                self.resume_session(resume)
            except ResumeError as exc:
                log.error("Reprise impossible : %s ; le core démarre sans séance.", exc)
                self._rec = None
                self._set_state("IDLE")
        elif autostart:
            self._autoresume = True
            try:
                self._play_autostart(commands)
            except AutostartError:
                await self._shutdown(tasks)
                raise
        else:
            self._preselect_last_route()   # lot O32 : le menu s'ouvre sur le dernier parcours du profil
        if self.first_run:
            self._on_command("install_content", {"id": "starter"}, 0)
        log.info("Core démarré (trainer=%s, entrées=%s).", self.cfg.drivers.trainer,
                 self.cfg.drivers.input)   # format lu par tools/log_report.py
        if self.hr is not None:
            log.info("Ceinture cardio : %s.", self.cfg.drivers.hr)
        try:
            await self._loop()
        finally:
            await self._shutdown(tasks)

    # --- filet de la boucle : erreur d'un mode de jeu (audit du 22 novembre, R3 et L10) -------------

    def _safe_step(self, dt: float, now_mono: float) -> None:
        """`_step` sous filet : une erreur d'un mode termine la séance avec son bilan, le core continue."""
        self._polling_trainer = False
        try:
            self._step(dt, now_mono)
        except Exception as exc:
            self._mode_failed(exc, "pas", now_mono)

    def _fill_mode_frames(self, now_mono: float) -> None:
        """Bots et parties de la trame propres aux modes, sous le même filet que le pas (audit du 22 novembre, R3)."""
        try:
            if self.bots:
                self.state.bots = [b.to_dict() for b in self.bots]
                if self._track is not None:   # hauteur sur la piste (plan VD §4.2)
                    self.state.bots = [{**b, "lane_m": round(self._lane_out(b["lane_m"]), 2)}
                                       if b.get("lane_m") is not None else b for b in self.state.bots]
            else:
                self.state.bots = None
            self._fill_frame()
            self._fill_wind_frame()
            self._fill_vehicles_frame()
            self._fill_riders_frame()
            self._lighten_bots_frame()
        except Exception as exc:
            self._mode_failed(exc, "trame", now_mono)

    def _fill_frame(self) -> None:
        """Partie de la trame propre à chaque mode (lot IM1) : tous les modes de la table, dans l'ordre fixe, chacun
        remplit son champ (ou le vide hors séance) et décore la liste `bots`."""
        ctx = self._mode_ctx
        for mode in game_modes.MODES:
            mode.fill_frame(ctx)

    def _active_mode(self) -> str:
        """Nom du mode en cours, pour le journal : le plus particulier d'abord."""
        for name, obj in (("rogue", self.rogue), ("grandprix", self.grandprix), ("survivor", self.survivor),
                          ("wtf", self.wtf), ("track", self.track_event), ("race", self.race)):
            if obj is not None:
                return name
        return "erg" if self.erg is not None else "sim"

    def _mode_failed(self, exc: Exception, where: str, now_mono: float) -> None:
        """Erreur levée par un mode pendant le pas ou la trame.

        Erreur du trainer (`driver.poll`) : remontée telle quelle, le lanceur relance le core (rien ne change).
        Sinon : journal du core avec la pile, ligne `mode_error` au journal de la séance, séance terminée par
        `_finish(True)` (FIT, bilan, expérience : une séance normale ; une manche de ligue sans arrivée n'est pas
        comptée et se recourt), erreur `mode_failed` à l'engine, core vivant. Une erreur qui revient à chaque pas
        hors séance pendant MODE_FAIL_LIMIT_S remonte : mieux vaut un core relancé qu'un core vivant et bloqué.
        """
        if self._polling_trainer:
            raise exc
        last, self._mode_fail_last = self._mode_fail_last, now_mono
        first = last is None or now_mono - last > MODE_FAIL_GAP_S or self._mode_fail_since is None
        if first:   # nouvelle suite d'erreurs : un seul message et une seule pile au journal
            self._mode_fail_since = now_mono
        elif self._rec is None and now_mono - self._mode_fail_since >= MODE_FAIL_LIMIT_S:
            log.error("Erreur de mode répétée depuis %.0f s hors séance : le core s'arrête.", MODE_FAIL_LIMIT_S)
            raise exc
        mode = self._active_mode()
        if first:
            log.exception("Erreur dans le mode %s (%s) : la séance se termine, le core continue.", mode, where)
        else:
            log.debug("Erreur de mode répétée (%s, %s) : %r", mode, where, exc)
        info = {"mode": mode, "where": where, "error": type(exc).__name__, "message": str(exc)[:200]}
        self._mode_error = info
        saved = self._rec is not None
        if saved:
            try:
                self._rec.game({"kind": "mode_error", "ts": round(time.time(), 3), **info})
                self._finish(True)   # la séance n'est jamais perdue
            except Exception:
                log.exception("Fin de séance impossible après l'erreur du mode %s : modes vidés.", mode)
                self._drop_modes()
                saved = False
            else:
                if isinstance(self.state.summary, dict):
                    self.state.summary["mode_error"] = {"mode": mode, "error": info["error"]}
        elif self.state.session_state in ("READY", "RUNNING", "PAUSED"):
            self._drop_modes()
        if first:
            self.server.send_error("mode_failed", MODE_FAILED_SAVED if saved else MODE_FAILED_TEXT)

    def _drop_modes(self) -> None:
        """Dernier recours quand `_finish` échoue : plus aucun mode, plus d'enregistrement, état ERROR."""
        rec, self._rec = self._rec, None
        if rec is not None:
            try:
                rec.finish(True)
            except Exception:
                log.exception("Journal de la séance non fermé après l'erreur de mode.")
        self.race = self.wtf = self.survivor = self.grandprix = self.track_event = self.rogue = None
        self.fil_rouge = self.state.fil_rouge = None
        self.state.wtf = self.state.survivor = self.state.gp = self.state.track = self.state.rogue = None
        self.erg = None
        self._ramp_watch = None
        self._start_gate = None
        self.physics.p = self._base_params
        self._set_state("ERROR")

    def _services(self) -> list[Any]:
        """Tâches de fond : trainer, entrées, ceinture, puis le déroulé du Bluetooth simulé."""
        return [self.driver, *self.inputs, *([self.hr] if self.hr else []),
                *([self.sim] if self.sim else [])]

    async def _loop(self) -> None:
        mono = time.monotonic
        next_tick = last = mono()
        next_state = next_check = last
        next_stats = last + STATS_PERIOD_S
        physics, state, physics_all, state_all = (JitterMeter() for _ in range(4))   # gigue (lot X17)
        while not self.stop_event.is_set():
            now = mono()
            physics.interval(now, DT_PHYSICS)
            lag = max(now - next_tick, 0.0)
            t0 = mono()
            self.server.process_incoming_datagrams()
            self._drain_inputs()
            dt = min(now - last, MAX_STEP_S)
            last = now
            self._safe_step(dt, now)
            self.fit_exports.poll()   # fins des exports FIT faits dans un fil à part (revue S1-02)
            step_s = mono() - t0
            self.stats.add(step_s, lag)

            if now >= next_check:
                next_check = now + 0.5
                self.server.check_liveness()
            if now >= next_state:
                state.add((now - next_state) * 1000.0)
                # Échéances fixes : « now + DT_STATE » ne tomberait qu'un pas de 20 ms sur deux (25 Hz).
                next_state += DT_STATE
                if next_state <= now:   # retard de plus d'une trame : on se recale
                    next_state = now + DT_STATE
                self._frame_count += 1
                curr_dev = self._build_devices()
                if (curr_dev != self._last_devices) or (self._frame_count % 30 == 0):
                    self.state.devices = curr_dev
                    self._last_devices = curr_dev
                else:
                    self.state.devices = None
                self._fill_mode_frames(now)
                self.server.send_state(self.state)
            if now >= next_stats:
                next_stats = now + STATS_PERIOD_S
                r = self.stats.report()
                log.info("Perf : pas p50 %.2f / p99 %.2f / max %.2f ms ; retard p99 %.1f / max %.1f ms ;"
                         " CPU %.1f %%", r["step_p50_ms"], r["step_p99_ms"], r["step_max_ms"],
                         r["lag_p99_ms"], r["lag_max_ms"], r["cpu_pct"])
                log.info(jitter_line(physics, state))
                log.info(self.server.tx_line())   # pertes de trames state (essai du 22 novembre)
                physics_all.merge(physics)
                state_all.merge(state)
                physics.clear()
                state.clear()

            next_tick += DT_PHYSICS
            if next_tick < mono() - 0.5:   # très en retard : on se recale au lieu de rattraper
                next_tick = mono()
            await asyncio.sleep(max(next_tick - mono(), 0.0))
        physics_all.merge(physics)
        state_all.merge(state)
        if physics_all.n:
            log.info(jitter_line(physics_all, state_all, whole=True))

    async def _shutdown(self, tasks: list[asyncio.Task]) -> None:
        log.info("Arrêt du core…")
        try:
            if self._rec:
                self._finish(True)   # la séance n'est jamais perdue
        except Exception:
            # Une panne du journal ou du FIT ne doit pas empêcher de relâcher le trainer.
            log.exception("Fin de séance incomplète")
        finally:
            try:
                await self._stop_drivers(tasks)   # le trainer se relâche pendant que le FIT s'écrit
            finally:
                # Revue S1-02 : l'arrêt attend le FIT en cours (écriture atomique : jamais de fichier tronqué).
                if self.fit_exports.busy:
                    await asyncio.get_running_loop().run_in_executor(
                        None, functools.partial(self.fit_exports.wait, FIT_SHUTDOWN_WAIT_S, process=False))
                    self.fit_exports.poll()   # fins traitées ici, dans le fil de la boucle
                    if self.fit_exports.busy:
                        log.error("Export FIT inachevé après %.0f s : le journal de la séance reste (openride-core "
                                  "recover).", FIT_SHUTDOWN_WAIT_S)
                self.fit_exports.close()
                self.server.stop()

    async def _stop_drivers(self, tasks: list[asyncio.Task]) -> None:
        """Annule la consigne, arrête les pilotes et leur laisse le temps de rendre le trainer."""
        try:
            self._send_wind(0.0)
            self.driver.set_sim_grade(0.0)
        except Exception:
            log.exception("Consigne 0 % impossible")
        for p in [*self.inputs, *([self.hr] if self.hr else []), self.driver,
                  *([self.sim] if self.sim else [])]:
            if hasattr(p, "stop"):
                p.stop()
        # Le pilote écrit pente 0 % puis Reset (chacun borné à 1,5 s) puis se déconnecte.
        done, pending = await asyncio.wait(tasks, timeout=SHUTDOWN_GRACE_S) if tasks else (set(), set())
        for t in pending:
            log.warning("Arrêt forcé de %s", t.get_name())
            t.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
