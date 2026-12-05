"""Lecture de ~/OpenRide/config.toml (SRS §11).

Toute clé absente prend la valeur par défaut ci-dessous : un fichier vide ou absent
donne une configuration complète et utilisable.

Lecture stricte sur les types et les bornes (lot J3) : une valeur invalide lève `ConfigError`,
avec un message qui cite le fichier, la section et la clé. Une clé ou une section inconnue
(faute de frappe) donne un avertissement au journal, sans erreur.

Deux couches (série MJ, lot MJ4) : configuration effective = valeurs par défaut ← `config.toml`
(la machine) ← `Profils/<id>/profil.toml` (le joueur en cours). Seules les clés de `PROFILE_KEYS`
sont lues dans `profil.toml` ; une clé joueur encore présente dans `config.toml` reste lue, le
profil l'emporte. Sans profil (contexte historique), `config.toml` seul, comme avant.
"""

from __future__ import annotations

import logging
import re
import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger("config")

OPENRIDE_HOME = Path.home() / "OpenRide"
DEFAULT_CONFIG_PATH = OPENRIDE_HOME / "config.toml"
GPX_DIR = OPENRIDE_HOME / "GPX"             # traces GPX à compiler (SRS §7, §11)
WORKOUTS_DIR = OPENRIDE_HOME / "Workouts"   # entraînements .zwo (SRS §6, §11)
PLANS_DIR = OPENRIDE_HOME / "Plans"         # plans d'entraînement .toml (lot O11)
ROUTES_DIR = Path.home() / ".local" / "share" / "openride" / "routes"
CACHE_DIR = Path.home() / ".cache" / "openride"


@dataclass
class RiderConfig:
    ftp_w: float = 250.0
    mass_kg: float = 75.0
    hr_max_bpm: int = 185   # fréquence cardiaque maximale : zones de FC du HUD


@dataclass
class BikeConfig:
    mass_kg: float = 9.0
    cda_m2: float = 0.32
    crr: float = 0.004
    drivetrain_efficiency: float = 0.97


@dataclass
class TrainerConfig:
    device_name: str = "HomeTrainer"   # fragment du nom annoncé (ex. « HomeTrainer 0000 »)
    latency_tau_s: float = 0.8
    difficulty_pct: float = 50.0
    grade_min_pct: float = -10.0
    grade_max_pct: float = 16.0
    power_smooth_tau_s: float = 0.7   # lissage temporel de la puissance (indépendant de la cadence BLE)
    grade_rate_pct_per_s: float = 2.0  # ancien réglage symétrique, lu seulement si up et down manquent (lot Q4)
    grade_rate_up_pct_per_s: float = 4.0   # vitesse maximale quand la pente envoyée augmente (lot Q4)
    grade_rate_down_pct_per_s: float = 8.0 # vitesse maximale quand elle diminue (lot Q4)
    trace_ftms: bool = False          # trace horodatée de chaque échange Control Point FTMS (lot Q3)
    hr_relay_freeze_s: float = 15.0   # détection cardio relayée figée (lot Q5)
    resend_s: float = 2.0             # la consigne SIM/ERG est renvoyée au moins toutes les resend_s secondes (30 octobre : essai à 10–15 s contre le pompage)
    control: str = "sim"              # pilotage hors ERG (menu « Pilotage du trainer ») : "sim" (pente 0x11, le trainer simule ; défaut revenu le 2 novembre, 1.0.2 : la résistance calculée tournait dans le vide à basse vitesse) ou "resistance" (force calculée par le core, niveau 0x04, lots RC2-RC3)
    resistance_inertia_pct: float = 0.0  # mode résistance : part de l'inertie m × a ajoutée quand le volant accélère (0 à 100 %), coupée par défaut (7rc3 : 3,5, durcit et retarde)
    resistance_n_per_pct_kmh: float = 0.036  # force du frein par % de résistance et par km/h du volant (N), étalonnage 7rc1, corrigée en roulant


@dataclass
class GearingConfig:
    n_gears: int = 24
    start_gear: int = 12
    neutral_gear: int = 12     # braquet neutre : la pente envoyée est celle du terrain × la difficulté
    step_pct: float = 0.5      # points de pente ajoutés par clic (15 novembre : pas fixe, remplace les rapports R_k)
    long_press_gears: int = 10    # appui long en SIM : braquets sautés (3 était plus lent que des appuis courts)


@dataclass
class RenderConfig:
    quality: str = "low"
    theme: str = "default"
    visual_grade_scale: float = 1.5   # relief affiché ×1,5 (lot RP1, essai du 2/12 ; ×2,5 du lot Y15 avant) ; 1,0 : relief réel ; physique et HUD inchangés
    living: bool = True    # décor vivant de la série P (vent, nuages, sons) ; faux : rendu de la 1.0 (lot P16)
    load_guard: bool = True   # garde-fou de charge (lot Y6) : coupe SSIL, SSAO, glow, MSAA quand le GPU sature ; faux pour les mesures
    chart: str = "reduced"  # courbes de la séance (lot O14) : hidden, reduced (cible et puissance) ou full
    camera: str = "follow_near"   # vue de caméra (lot V12) : subjective, follow_near, follow_far ou side ; reprise au lancement
    fps: str = "off"        # compteur d'images/s en haut à droite du HUD : off, on ou detail (+ temps CPU et GPU, essais)
    auto_photos: str = "on"   # photos automatiques à l'arrivée et aux records, dans ~/OpenRide/Captures/ : on ou off
    display: str = "fullscreen"   # fenêtre de l'engine : windowed, borderless (plein écran sans bordure) ou fullscreen (exclusif)
    biome: str = "auto"   # biome du décor (lot U16) : auto (données du parcours) ou un des biomes de BIOMES, forcé partout
    theme_library_gb: float = 5.0   # plafond de ~/OpenRide/Themes (lot U15) : theme-install retire le pack le moins récemment utilisé
    texture_level: str = "auto"    # niveau des textures du décor (lot P20) : auto (selon la qualité), low, medium ou high
    style: str = "realistic"   # style graphique (lot CS1) : realistic (l'image du jeu telle quelle) ou toon (dessin animé)
    day_night: str = "off"   # jour et nuit (lot P19) : off (soleil fixe d'aujourd'hui), theme, real (heure du PC) ou accelerated
    seasons: str = "off"     # saisons (lot P19) : off (l'été d'aujourd'hui), theme, date, random, spring, summer, autumn ou winter
    month: str = "pc"        # mois des saisons et du jour (lot U13b) : pc (date du PC) ou january à december (le 15 du mois)


@dataclass
class EngineConfig:
    godot: str = ""   # chemin de Godot 4.7 (vide : variable GODOT ou ~/Applications/godot), lot N14


@dataclass
class IpcConfig:
    port_state: int = 5005
    port_commands: int = 5006


@dataclass
class DriversConfig:
    trainer: str = "mock"          # "mock", "ftms" ou "sim" (HomeTrainer simulé, voir ble_sim.py)
    input: str = "keyboard"        # "click", "keyboard", "none" ou "sim" (Click simulé)
    trainer_address: str = ""      # adresse MAC (vide : recherche par nom)
    click_address: str = ""        # boîtier « + » du Click (lot N12 : `openride-core devices --save`)
    click_minus_address: str = ""  # boîtier « − » du Click (vide : l'autre boîtier trouvé)
    click_short_max_s: float = 0.5
    click_long_min_s: float = 0.9
    click_repeat_gap_s: float = 0.0  # > 0 : rafale du bouton maintenu = un seul appui (essai 08/11 : 0,35 fond les appuis rapides)
    click_trace_raw: bool = False
    click_mute_after_s: float = 60.0
    click_rehandshake_s: float = 0.0
    click_reset_locked: str = "reset"  # verrou du boîtier gauche : "reset" (0x18), "keep" (essai D, lot K9) ou "off"
    mock_replay: str = ""          # chemin d'un journal (.jsonl) ou d'un .fit à rejouer en mode mock
    hr: str = "none"               # ceinture cardio : "none", "ble" ou "sim"
    hr_address: str = ""           # adresse MAC de la ceinture (vide : recherche par nom ou service)
    hr_name: str = ""              # fragment du nom BLE (vide : tout appareil annonçant le service 0x180D)
    sim_scenario: str = ""         # Bluetooth simulé : scénario intégré ou fichier JSON (vide : demo)


@dataclass
class OpenWorldConfig:
    """Monde ouvert de la 2.0 (série W, `docs/contracts/worldgen_v1.md` §6) ; lu par le générateur."""

    cache_dir: str = "~/OpenRide/Cache/monde"   # cache des cartes et du monde généré (plan W §4)
    cache_max_gb: float = 5.0                   # plafond du cache (décision W-Q3)
    horizon_m: float = 3000.0                   # route engagée devant le cycliste
    offer_m: float = 300.0                      # distance à laquelle un carrefour est proposé
    lock_m: float = 30.0                        # verrouillage du choix avant le carrefour
    preview_m: float = 500.0                    # amorce calculée pour chaque branche
    recenter_m: float = 10000.0                 # recentrage de l'origine de rendu dans l'engine
    network: bool = True                        # faux : cache seulement, aucun téléchargement
    prefetch_history: bool = True               # préchargement autour des départs habituels (W-Q4)
    prefetch_radius_km: float = 10.0


@dataclass
class WindConfig:
    """Vent du core (lot P2, SRS §5 et §11) ; coupé par défaut dans les versions 1.x."""
    mode: str = "off"              # "off", "fixed", "gusty", "theme" (vent du thème 1.2) ou "local" (météo du jour, P33)
    speed_kmh: float = 0.0
    from_deg: float = 270.0        # d'où vient le vent, degrés depuis le nord
    gust_pct: float = 0.0          # amplitude des rafales (mode "gusty" ; "theme" et "local" ont les leurs)
    seed: int = 0                  # graine des rafales
    feel: str = "grade"            # "grade" (supplément de pente) ou "ftms" (champ vent de 0x11)
    max_grade_offset_pct: float = 4.0   # borne du supplément de pente, réglable dans le menu


@dataclass
class GravelConfig:
    """Option « gravel » (lots U1 et U21, SRS §5 et §11) : roulement des routes non revêtues ; coupée par défaut."""
    mode: str = "off"              # "off", "auto" (colonne surface du parcours), "compacted", "gravel", "dirt"
    factor_compacted: float = 2.0  # multiplicateur du crr du bitume
    factor_gravel: float = 2.5
    factor_dirt: float = 3.0


@dataclass
class VelodromeConfig:
    """Vélodrome (série VD, lot VD3, plan §4.1) : bois de la piste et air de la salle couverte."""
    factor_wood: float = 0.6       # multiplicateur du crr du bitume sur la piste en bois
    temperature_c: float = 24.0    # température de la salle : densité de l'air
    gear_offset_pct: float = 0.5   # toute la gamme décalée vers le dur sur la piste (14 novembre, en points de pente depuis le 15)


@dataclass
class ProgressionConfig:
    """Progression de la série V (lot V11) ; faux : ni équipement ni `progression`, comme avant la 2.0."""
    enabled: bool = True


@dataclass
class AvatarConfig:
    """Position en danseuse de l'avatar (lot V6) : l'engine passe debout au-dessus de l'un des deux seuils."""
    standing_grade_pct: float = 8.0      # pente (%)
    standing_power_pct: float = 150.0    # puissance (% de la FTP)


@dataclass
class RogueConfig:
    """Mode Cyber-Rogue de la 2.0 (série R, SRS §11)."""

    w_prime_j: float = 20000.0   # réserve anaérobie W' (décision Q5)
    cp_w: float = 0.0            # puissance critique ; 0 : la FTP du cavalier
    grade_rate_up_pct_per_s: float = 8.0     # rampe de pente du trainer propre au mode (lot R8, valeur de R0)
    grade_rate_down_pct_per_s: float = 12.0


@dataclass
class PowerupsConfig:
    """Bonus du mode classique (série T, lots T6 et T7) ; valeurs dans `~/OpenRide/powerups.toml`."""
    # "off" (ni arche ni réserve ; segments toujours chronométrés), "classiques" (Plume, Casque, Puissance,
    # comportement de la 2.0) ou "tactiques" (les sept bonus de la série TT) ; contrat IPC 1.13 (lot TT1).
    # L'ancien "on" est lu comme "classiques" (`_merge`).
    mode: str = "classiques"


@dataclass
class BotsConfig:
    """Bots à profil du mode classique (série T, lot T13) : calibrés au départ sur la FTP du cycliste."""
    level_pct: int = 100           # niveau des bots, en % de la FTP (50 à 150 ; 110 : plus forts que toi)
    # objectif de la séance (lot BT1) : part de l'effort tenable sur la durée de la course visée par les bots
    # (recovery 55 %, endurance 65 %, tempo 80 %, threshold 92 %, max 100 % : bot_effort.OBJECTIVES) ; au
    # vélodrome, l'objectif suit l'épreuve
    objective: str = "tempo"
    # cote Elo (lot BOT-elo) : on, le niveau des bots des plateaux composés par le core (Grand Prix, Dernier
    # survivant, piste en groupe) suit la cote du cycliste et celle de chaque bot, mises à jour après chaque course
    elo: str = "on"


@dataclass
class RideConfig:
    """Séance : placement avec les bots (série AS, lot AS2), abri derrière les véhicules (lot AS6)."""
    auto_draft: str = "on"         # placement dans la roue : on (rangé derrière le coureur devant, sorti pour doubler) ou off (1,2 m de l'axe)
    vehicle_draft: str = "on"      # abri derrière un véhicule lent (lot AS6) : on ou off ; l'aspiration d'un véhicule qui double reste
    traffic_bench_s: int = 0       # bancs seulement : passage forcé d'un véhicule proche toutes les N s (0 : jamais)


@dataclass
class SurvivorConfig:
    """Mode « Dernier survivant » (série DS, lot DS2) : plateau et arches, réglés au menu."""
    opponents: int = 4             # adversaires (2 à 11 depuis le lot DS8, peloton du lot PL1) : une arche chacun
    spacing_km: int = 2            # écart entre deux arches (1 à 3 km)
    spread: str = "normal"         # écart de niveau des bots : tight (± 3 %), normal (± 8 %), wide (± 15 %)
    after_out: str = "ride"        # cycliste éliminé : ride (continuer à rouler) ou end (bilan tout de suite)


@dataclass
class GrandPrixConfig:
    """Mode « Grand Prix des objets » (série GP, lot GP2) : plateau, format de la course et objets.
    Les objets joués et leurs valeurs sont dans `~/OpenRide/grandprix.toml` (`grandprix.items`)."""
    opponents: int = 4             # adversaires (2 à 11 depuis le lot GP10, peloton du lot PL1)
    laps: int = 3                  # nombre de tours du circuit (1 à 5) : le Grand Prix se court sur une boucle (lot GPL1)
    chaos: str = "normal"          # force et fréquence des objets : soft (× 0,7), normal, wild (× 1,3)
    box_every_m: int = 500         # écart des rangées de boîtes (500 à 3000 m, pas de 500 m ; 500 par défaut depuis le
                                   # lot GP14, essai du 15 novembre : « pas assez d'objets »)


@dataclass
class RaceConfig:
    """Mode « Course » (course classique contre les bots, lot CR1) : le Grand Prix sans objet, sur tous les
    parcours libres. En ligne, la course va jusqu'à l'arrivée du parcours ; sur une boucle, `laps` tours."""
    opponents: int = 7             # adversaires (2 à 11, peloton du lot PL1)
    laps: int = 3                  # boucle : nombre de tours (1 à 10)


@dataclass
class AudioConfig:
    """Volumes du menu Réglages, en % (0 : coupé), un par catégorie de docs/AUDIO.md ; appliqués tout de
    suite par l'engine sur ses bus audio (audio_mix.gd)."""
    enabled: bool = True           # son coupé d'un seul choix (lot NI4), volumes gardés
    master_pct: int = 100          # volume général (bus Master)
    ride_pct: int = 100            # vélo : vent dans les oreilles, roue libre, « clac » de reprise
    ambience_pct: int = 100        # ambiance : fonds, cloches, points sonores, véhicules, foule, passants
    events_pct: int = 100          # bips et événements : appuis du Click, bloc ERG, consignes, jingles
    rogue_sfx_pct: int = 70        # Cyber-Rogue : bruitages de jeu (lot R18, bus RogueSfx)
    rogue_music_pct: int = 40      # Cyber-Rogue : musique (lot R18, bus RogueMusic)


# Valeur livrée de `[depart] mode` et valeur par défaut en cours ; la suite de tests met la seconde à
# « immediat » (conftest.py) pour que `start` passe tout de suite en RUNNING, comme avant le lot O36,
# sauf dans les tests du départ et ceux qui comparent la documentation aux valeurs livrées.
DEPART_MODE_SHIPPED = "pedalage"
DEPART_MODE_DEFAULT = DEPART_MODE_SHIPPED


@dataclass
class DepartConfig:
    """Départ d'une séance (lot O36, `start_gate.py`) : `pedalage` attend le décor du départ, le trainer
    et quelques secondes de pédalage avant de lancer chrono, distance, ERG et bots ; `immediat` part à
    la commande `start`, comme avant."""
    mode: str = field(default_factory=lambda: DEPART_MODE_DEFAULT)
    cadence_rpm: int = 30          # cadence à tenir pour partir (ou 40 W : la cadence du trainer arrive en retard)
    duree_s: int = 1               # secondes de pédalage cumulées, à-coups de moins de 2 s tolérés (sas du 15/11)
    attente_decor_s: int = 60      # au plus : l'engine n'a pas dit son décor prêt (ancien engine, sans engine)
    # Échauffement sur place en ERG avant une course (Dernier survivant, Grand Prix, épreuves de piste ; demande du
    # 21 novembre, `warmup.py`) : minutes, 0 : aucun ; Z court le passe.
    echauffement_min: int = 10


@dataclass
class CoachConfig:
    """Séance conseillée (série CO, lot CO3) : objectif du joueur (cibles de répartition, plan §2) et
    temps disponible par séance, réglés au menu ; seuils des règles dans `data/coach.toml`."""
    objectif: str = "endurance"    # endurance, courses (et championnat) ou grimpeur
    temps_disponible_min: int = 60  # durée conseillée quand la règle ne fixe pas la sienne (30 à 120 min)
    seances_semaine: int = 2        # objectif de la semaine à l'accueil, en séances (lot OS1, 0 : aucun)


@dataclass
class LogConfig:
    latence: bool = False   # journal de latence des appuis du Click, `[latence]` (lot X7, docs/OUTILS_DE_TEST.md)


@dataclass
class PrivacyConfig:
    """Zone privée au départ (lot PZ1, audit du 22 novembre) : aucune position à moins de 500 m du départ
    dans les FIT et le GPX du monde ouvert (`privacy_zone.py`) ; coupée par défaut."""
    hide_start: str = "off"        # "on" ou "off"


@dataclass
class ProfilsConfig:
    dernier: str = ""   # dernier profil de joueur choisi, profil par défaut au lancement (série MJ, lot MJ7)


@dataclass
class Config:
    rider: RiderConfig = field(default_factory=RiderConfig)
    bike: BikeConfig = field(default_factory=BikeConfig)
    trainer: TrainerConfig = field(default_factory=TrainerConfig)
    gearing: GearingConfig = field(default_factory=GearingConfig)
    render: RenderConfig = field(default_factory=RenderConfig)
    ipc: IpcConfig = field(default_factory=IpcConfig)
    engine: EngineConfig = field(default_factory=EngineConfig)
    drivers: DriversConfig = field(default_factory=DriversConfig)
    open_world: OpenWorldConfig = field(default_factory=OpenWorldConfig)
    wind: WindConfig = field(default_factory=WindConfig)
    gravel: GravelConfig = field(default_factory=GravelConfig)
    velodrome: VelodromeConfig = field(default_factory=VelodromeConfig)
    progression: ProgressionConfig = field(default_factory=ProgressionConfig)
    avatar: AvatarConfig = field(default_factory=AvatarConfig)
    rogue: RogueConfig = field(default_factory=RogueConfig)
    powerups: PowerupsConfig = field(default_factory=PowerupsConfig)
    bots: BotsConfig = field(default_factory=BotsConfig)
    ride: RideConfig = field(default_factory=RideConfig)
    survivor: SurvivorConfig = field(default_factory=SurvivorConfig)
    grandprix: GrandPrixConfig = field(default_factory=GrandPrixConfig)
    race: RaceConfig = field(default_factory=RaceConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    depart: DepartConfig = field(default_factory=DepartConfig)
    coach: CoachConfig = field(default_factory=CoachConfig)
    log: LogConfig = field(default_factory=LogConfig)
    profils: ProfilsConfig = field(default_factory=ProfilsConfig)
    privacy: PrivacyConfig = field(default_factory=PrivacyConfig)

    @property
    def total_mass_kg(self) -> float:
        return self.rider.mass_kg + self.bike.mass_kg


class ConfigError(Exception):
    """Configuration invalide ; le message est lisible par l'utilisateur.

    `section` et `key` désignent la valeur fautive quand elle est connue, `path` le fichier illisible
    (TOML mal formé) : le lanceur propose alors de remettre la valeur par défaut (lot O34, `config_repair`)."""

    def __init__(self, message: str, *, section: str | None = None, key: str | None = None,
                 path: Path | None = None) -> None:
        super().__init__(message)
        self.section, self.key, self.path = section, key, path


# Bornes (inclusives) des valeurs numériques : (section, clé) -> (minimum, maximum).
BOUNDS: dict[tuple[str, str], tuple[float, float]] = {
    ("rider", "ftp_w"): (50, 600),
    ("rider", "mass_kg"): (20, 200),
    ("rider", "hr_max_bpm"): (120, 230),
    ("bike", "mass_kg"): (3, 30),
    ("bike", "cda_m2"): (0.1, 1.0),
    ("bike", "crr"): (0.001, 0.02),
    ("bike", "drivetrain_efficiency"): (0.8, 1.0),
    ("trainer", "latency_tau_s"): (0, 5),
    ("trainer", "difficulty_pct"): (0, 100),
    ("trainer", "grade_min_pct"): (-30, 0),
    ("trainer", "grade_max_pct"): (0, 30),
    ("trainer", "power_smooth_tau_s"): (0, 5),
    ("trainer", "grade_rate_pct_per_s"): (0.1, 100),
    ("trainer", "grade_rate_up_pct_per_s"): (0.1, 100),
    ("trainer", "grade_rate_down_pct_per_s"): (0.1, 100),
    ("trainer", "hr_relay_freeze_s"): (5, 120),
    ("trainer", "resend_s"): (0.5, 60),
    ("trainer", "resistance_n_per_pct_kmh"): (0.001, 1.0),
    ("trainer", "resistance_inertia_pct"): (0, 100),
    ("gearing", "n_gears"): (2, 40),
    ("gearing", "start_gear"): (1, 40),
    ("gearing", "step_pct"): (0.05, 2),
    ("gearing", "long_press_gears"): (1, 10),
    ("ipc", "port_state"): (1024, 65535),
    ("ipc", "port_commands"): (1024, 65535),
    ("render", "visual_grade_scale"): (1.0, 3.0),
    ("render", "theme_library_gb"): (1, 50),
    ("drivers", "click_short_max_s"): (0.05, 5),
    ("drivers", "click_long_min_s"): (0.05, 5),
    ("drivers", "click_repeat_gap_s"): (0, 1),
    ("open_world", "cache_max_gb"): (0.5, 500),
    ("open_world", "horizon_m"): (1000, 10000),
    ("open_world", "offer_m"): (50, 2000),
    ("open_world", "lock_m"): (5, 200),
    ("open_world", "preview_m"): (100, 2000),
    ("open_world", "recenter_m"): (1000, 100000),
    ("open_world", "prefetch_radius_km"): (0, 100),
    ("drivers", "click_mute_after_s"): (1, 600),
    ("drivers", "click_rehandshake_s"): (0, 600),
    ("wind", "speed_kmh"): (0, 60),
    ("wind", "from_deg"): (0, 360),
    ("wind", "gust_pct"): (0, 100),
    ("wind", "max_grade_offset_pct"): (0, 8),
    ("gravel", "factor_compacted"): (1, 3),
    ("gravel", "factor_gravel"): (1, 3),
    ("gravel", "factor_dirt"): (1, 3),
    ("velodrome", "factor_wood"): (0.3, 1),
    ("velodrome", "gear_offset_pct"): (-5, 5),
    ("velodrome", "temperature_c"): (5, 40),
    ("avatar", "standing_grade_pct"): (3, 15),
    ("avatar", "standing_power_pct"): (100, 300),
    ("rogue", "w_prime_j"): (5000, 60000),
    ("rogue", "cp_w"): (0, 1000),
    ("rogue", "grade_rate_up_pct_per_s"): (0.1, 100),
    ("rogue", "grade_rate_down_pct_per_s"): (0.1, 100),
    ("bots", "level_pct"): (50, 150),
    ("ride", "traffic_bench_s"): (0, 600),
    ("survivor", "opponents"): (2, 11),         # lot DS8 : le peloton du lot PL1 (bots.MAX_CONSTANT_BOTS)
    ("survivor", "spacing_km"): (1, 3),
    ("grandprix", "opponents"): (2, 11),        # lot GP10 : le peloton du lot PL1 (bots.MAX_CONSTANT_BOTS)
    ("grandprix", "laps"): (1, 5),
    ("grandprix", "box_every_m"): (500, 3000),
    ("race", "opponents"): (2, 11),             # lot CR1 : le peloton du lot PL1 (bots.MAX_CONSTANT_BOTS)
    ("race", "laps"): (1, 10),
    ("audio", "master_pct"): (0, 100),
    ("audio", "ride_pct"): (0, 100),
    ("audio", "ambience_pct"): (0, 100),
    ("audio", "events_pct"): (0, 100),
    ("audio", "rogue_sfx_pct"): (0, 100),
    ("audio", "rogue_music_pct"): (0, 100),
    ("depart", "cadence_rpm"): (10, 90),
    ("depart", "duree_s"): (0, 10),
    ("depart", "attente_decor_s"): (0, 600),
    ("depart", "echauffement_min"): (0, 20),
    ("coach", "temps_disponible_min"): (30, 120),
    ("coach", "seances_semaine"): (0, 7),
}
# Adresses Bluetooth : vides (recherche) ou de la forme AA:BB:CC:DD:EE:FF (lot N12).
ADDRESS_KEYS = (("drivers", "trainer_address"), ("drivers", "click_address"),
                ("drivers", "click_minus_address"), ("drivers", "hr_address"))
ADDRESS_RE = re.compile(r"^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$")

# Valeurs permises des champs textuels à choix fermé.
# Les biomes : seize de la série U (lot U0), `japan` (lot JP1) `atlantic_heath` (lot AT1) `high_plateau` (lot HP1) `reef` (fond marin, lot SM1) et les trois biomes du rang 4 (lot V6-r4) (Format .world v1 §8 quater), dans l'ordre de engine/scripts/biome_ids.gd.
BIOMES: tuple[str, ...] = (
    "temperate_grassland", "temperate_forest", "farmland", "boreal_forest", "alpine", "tundra",
    "polar", "mediterranean", "steppe", "savanna", "sand_desert", "rock_desert", "jungle",
    "wetland", "coast", "volcanic", "japan", "atlantic_heath", "high_plateau", "reef",
    "cloud_forest", "eucalypt_woodland", "temperate_rainforest",   # lot V6-r4 (6.0)
)

CHOICES: dict[tuple[str, str], tuple[str, ...]] = {
    ("render", "quality"): ("low", "medium", "high"),
    ("render", "texture_level"): ("auto", "low", "medium", "high"),
    ("render", "chart"): ("hidden", "reduced", "full"),
    ("render", "fps"): ("off", "on", "detail"),
    ("render", "auto_photos"): ("on", "off"),
    ("render", "display"): ("windowed", "borderless", "fullscreen"),
    ("render", "camera"): ("subjective", "follow_near", "follow_far", "side"),
    ("render", "style"): ("realistic", "toon"),
    ("render", "day_night"): ("off", "theme", "real", "accelerated"),
    ("render", "seasons"): ("off", "theme", "date", "random", "spring", "summer", "autumn", "winter"),
    ("render", "month"): ("pc", "january", "february", "march", "april", "may", "june", "july", "august",
                          "september", "october", "november", "december"),
    ("drivers", "trainer"): ("mock", "ftms", "sim"),
    ("drivers", "input"): ("click", "keyboard", "none", "sim"),
    ("drivers", "hr"): ("none", "ble", "sim"),
    ("drivers", "click_reset_locked"): ("reset", "keep", "off"),   # zwift_click.LOCK_POLICIES
    ("wind", "mode"): ("off", "fixed", "gusty", "theme", "local"),
    ("wind", "feel"): ("grade", "ftms"),
    ("trainer", "control"): ("sim", "resistance"),
    ("gravel", "mode"): ("off", "auto", "compacted", "gravel", "dirt"),
    ("render", "biome"): ("auto", *BIOMES),
    ("powerups", "mode"): ("off", "classiques", "tactiques"),
    ("ride", "auto_draft"): ("on", "off"),
    ("depart", "mode"): ("pedalage", "immediat"),
    ("ride", "vehicle_draft"): ("on", "off"),
    ("survivor", "spread"): ("tight", "normal", "wide"),
    ("survivor", "after_out"): ("ride", "end"),
    ("coach", "objectif"): ("endurance", "courses", "grimpeur"),
    ("grandprix", "chaos"): ("soft", "normal", "wild"),
    ("bots", "objective"): ("recovery", "endurance", "tempo", "threshold", "max"),   # bot_effort.OBJECTIVES
    ("bots", "elo"): ("on", "off"),   # lot BOT-elo
    ("privacy", "hide_start"): ("on", "off"),   # lot PZ1
}


# Réglages qui suivent le joueur (série MJ, plan §2.2 et §10) : lus dans `profil.toml`, écrits dans
# le profil en cours par `config_edit.update_layers` ; tous les autres restent à la machine.
PROFILE_KEYS: tuple[tuple[str, str], ...] = (
    ("rider", "ftp_w"), ("rider", "mass_kg"), ("rider", "hr_max_bpm"),
    ("bike", "mass_kg"),
    ("trainer", "difficulty_pct"),
    ("gearing", "start_gear"),
    ("powerups", "mode"),
    ("bots", "level_pct"), ("bots", "objective"), ("bots", "elo"),
    ("gravel", "mode"),
    ("ride", "auto_draft"), ("ride", "vehicle_draft"),
    ("depart", "mode"), ("depart", "cadence_rpm"), ("depart", "duree_s"), ("depart", "echauffement_min"),
    ("survivor", "opponents"), ("survivor", "spacing_km"), ("survivor", "spread"), ("survivor", "after_out"),
    ("coach", "objectif"), ("coach", "temps_disponible_min"), ("coach", "seances_semaine"),
    ("grandprix", "opponents"), ("grandprix", "laps"), ("grandprix", "chaos"),
    ("grandprix", "box_every_m"),
    ("race", "opponents"), ("race", "laps"),
    ("wind", "mode"), ("wind", "speed_kmh"), ("wind", "from_deg"), ("wind", "gust_pct"),
    ("wind", "max_grade_offset_pct"),
    ("render", "camera"), ("render", "chart"),
    ("drivers", "hr"), ("drivers", "hr_address"), ("drivers", "hr_name"),
    ("privacy", "hide_start"),
)
PROFILE_SECTION = "profil"   # identité du profil dans `profil.toml` (profiles.py), pas un réglage

# Clés hors du menu Réglages (`settings.SETTINGS`), chacune avec sa raison (lot X53, audit des options
# du 31 octobre) : `core/tests/test_options_menus.py` échoue si une clé de `Config` n'est ni au menu
# ni rangée ici, ou si elle est rangée deux fois. Une clé ajoutée au menu sort de ces listes.
# Réglées par un autre écran que Réglages (vérifié dans le test : écran Appareils, choix du profil).
OTHER_SCREEN_KEYS: dict[tuple[str, str], str] = {
    ("trainer", "device_name"): "écran Appareils",
    ("drivers", "trainer_address"): "écran Appareils",
    ("drivers", "click_address"): "écran Appareils",
    ("drivers", "click_minus_address"): "écran Appareils",
    ("drivers", "hr"): "écran Appareils (lot O24)",
    ("drivers", "hr_address"): "écran Appareils",
    ("drivers", "hr_name"): "écran Appareils",
    ("profils", "dernier"): "écran « Qui roule ? » (lot MJ7)",
}
# Réglages fins, gardés dans le fichier et documentés (SRS §11) : aucun n'est nécessaire pour jouer.
EXPERT_KEYS: dict[tuple[str, str], str] = {
    ("bike", "cda_m2"): "modèle physique",
    ("bike", "crr"): "modèle physique",
    ("bike", "drivetrain_efficiency"): "modèle physique",
    ("trainer", "latency_tau_s"): "anticipation de la pente",
    ("trainer", "grade_min_pct"): "bornes de la pente envoyée",
    ("trainer", "grade_max_pct"): "bornes de la pente envoyée",
    ("trainer", "power_smooth_tau_s"): "lissage de la puissance",
    ("trainer", "grade_rate_pct_per_s"): "ancien réglage, remplacé par up et down",
    ("trainer", "grade_rate_up_pct_per_s"): "rampe de pente du trainer",
    ("trainer", "grade_rate_down_pct_per_s"): "rampe de pente du trainer",
    ("trainer", "hr_relay_freeze_s"): "détection de la FC relayée figée",
    ("trainer", "resend_s"): "renvoi de la consigne SIM et ERG, réglage fin contre le pompage (essai du 30 octobre, défaut 2 s gardé)",
    ("trainer", "resistance_n_per_pct_kmh"): "étalonnage de la résistance calculée (lots RC1 à RC4), corrigé en roulant",
    ("trainer", "resistance_inertia_pct"): "inertie de la résistance calculée, abandonnée le 1er novembre (coupée par défaut)",
    ("gearing", "n_gears"): "boîte de vitesses virtuelle",
    ("gearing", "neutral_gear"): "boîte de vitesses virtuelle",
    ("gearing", "step_pct"): "boîte de vitesses virtuelle",
    ("gearing", "long_press_gears"): "boîte de vitesses virtuelle",
    ("render", "load_guard"): "garde-fou de charge, coupé pour les mesures",
    ("render", "living"): "décor vivant coupé pour les bancs, retiré du menu au lot NI4 (coût réglé par la qualité)",
    ("render", "visual_grade_scale"): "relief affiché imposé pour les bancs et les vitrines, retiré du menu au lot RP4 "
                                      "(150 % pour tous, choix du propriétaire du 3/12)",
    ("render", "texture_level"): "niveau des textures imposé pour les bancs, retiré du menu au lot NI2 (auto suit la qualité)",
    ("bots", "level_pct"): "niveau des bots imposé pour les bancs et la séance conseillée, retiré du menu au lot NI3 "
                           "(la ligne « Intensité » règle seule la force des bots)",
    ("drivers", "click_short_max_s"): "seuils d'appui du Click",
    ("drivers", "click_long_min_s"): "seuils d'appui du Click",
    ("drivers", "click_repeat_gap_s"): "seuils d'appui du Click",
    ("drivers", "click_mute_after_s"): "alerte de boîtier muet",
    ("drivers", "click_rehandshake_s"): "reprise d'un boîtier muet",
    ("drivers", "click_reset_locked"): "boîtier gauche verrouillé par Zwift",
    ("open_world", "cache_dir"): "emplacement du cache du monde ouvert",
    ("open_world", "horizon_m"): "génération du monde ouvert",
    ("open_world", "offer_m"): "génération du monde ouvert",
    ("open_world", "lock_m"): "génération du monde ouvert",
    ("open_world", "preview_m"): "génération du monde ouvert",
    ("open_world", "recenter_m"): "génération du monde ouvert",
    ("open_world", "prefetch_history"): "préchargement du monde ouvert",
    ("open_world", "prefetch_radius_km"): "préchargement du monde ouvert",
    ("gravel", "factor_compacted"): "roulement des routes non revêtues",
    ("gravel", "factor_gravel"): "roulement des routes non revêtues",
    ("gravel", "factor_dirt"): "roulement des routes non revêtues",
    ("velodrome", "factor_wood"): "roulement de la piste en bois du vélodrome",
    ("velodrome", "gear_offset_pct"): "braquets de la piste du vélodrome",
    ("velodrome", "temperature_c"): "air de la salle du vélodrome",
    ("avatar", "standing_grade_pct"): "seuil de la danseuse",
    ("avatar", "standing_power_pct"): "seuil de la danseuse",
    ("rogue", "w_prime_j"): "valeur de départ ; le menu du Cyber-Rogue choisit W' de chaque run",
    ("rogue", "cp_w"): "puissance critique du Cyber-Rogue",
    ("rogue", "grade_rate_up_pct_per_s"): "rampe de pente du Cyber-Rogue",
    ("rogue", "grade_rate_down_pct_per_s"): "rampe de pente du Cyber-Rogue",
    ("depart", "duree_s"): "durée de pédalage du départ (lot O36)",
    ("depart", "attente_decor_s"): "attente maximale du décor du départ (lot O36)",
    ("open_world", "network"): "recherche des lieux en ligne, retirée du menu au lot MN1 (monde ouvert retiré)",
    ("open_world", "cache_max_gb"): "plafond du cache des lieux, retiré du menu au lot MN1 (monde ouvert retiré)",
}
# Outils de développement et d'essai, ou valeurs posées par le lanceur et l'installation.
DEV_KEYS: dict[tuple[str, str], str] = {
    ("trainer", "trace_ftms"): "trace FTMS de diagnostic",
    ("drivers", "trainer"): "posé par le lanceur (session simulée : menu)",
    ("drivers", "input"): "posé par le lanceur (session simulée : menu)",
    ("drivers", "click_trace_raw"): "trace brute du Click",
    ("drivers", "mock_replay"): "rejeu d'un journal",
    ("drivers", "sim_scenario"): "Bluetooth simulé",
    ("ipc", "port_state"): "ports de l'IPC",
    ("ipc", "port_commands"): "ports de l'IPC",
    ("engine", "godot"): "écrit par scripts/install.sh",
    ("wind", "seed"): "graine des rafales",
    ("log", "latence"): "journal de latence du Click",
    ("ride", "traffic_bench_s"): "passages forcés de véhicules proches pour sim_bench (lot AS6)",
}
# Clés retirées du jeu : encore lues sans avertissement de faute de frappe dans un config.toml d'avant, puis ignorées.
RETIRED_KEYS: dict[tuple[str, str], str] = {
    ("render", "draft_gauge"): "jauge d'abri au-dessus des bots, retirée le 21/11/2026 (lot NI1)",
    ("grandprix", "distance_km"): "le Grand Prix se court sur une boucle seulement (lot GPL1)",
}
# Clés à relier au menu, avec le lot qui le fera ; le lot les retire d'ici en les ajoutant au menu.
PENDING_KEYS: dict[tuple[str, str], str] = {}   # vide depuis le lot GP9 (réglages du Grand Prix)
# Réglages retirés (RETIRED_KEYS ci-dessus), encore écrits dans le `config.toml` ou le `profil.toml` d'un joueur :
# ignorés sans alerte de faute de frappe (journal en information seulement), jamais réécrits.


def _retired(source: str, section: str, key: str) -> bool:
    """Vrai (et note au journal) si `[section] key` est un réglage retiré (RETIRED_KEYS)."""
    why = RETIRED_KEYS.get((section, key))
    if why is not None:
        log.info("%s : [%s] %s ignoré, réglage retiré : %s", source, section, key, why)
    return why is not None


def is_profile_key(section: str, key: str) -> bool:
    return (section, key) in PROFILE_KEYS


def profile_overlay(data: dict[str, Any], source: str = "profil.toml") -> dict[str, Any]:
    """Réglages joueur de `profil.toml` ; les autres clés sont signalées et ignorées."""
    out: dict[str, dict[str, Any]] = {}
    for section, values in data.items():
        if section == PROFILE_SECTION:
            continue
        if not isinstance(values, dict):
            raise ConfigError(f"{source}, [{section}] : section attendue, reçu {values!r}")
        for key, value in values.items():
            if is_profile_key(section, key):
                out.setdefault(section, {})[key] = value
            elif not _retired(source, section, key):
                log.warning("%s : [%s] %s ignoré (réglage de la machine, à mettre dans config.toml)",
                            source, section, key)
    return out


def _convert(current: Any, value: Any, where: str) -> Any:
    """Valeur TOML vers le type de la valeur par défaut ; un booléen n'est jamais un nombre."""
    if isinstance(current, bool):
        if not isinstance(value, bool):
            raise ConfigError(f"{where} : booléen attendu, reçu {value!r}")
        return value
    if isinstance(value, bool):
        raise ConfigError(f"{where} : valeur {value!r} invalide")
    if isinstance(current, float):
        if not isinstance(value, (int, float)):
            raise ConfigError(f"{where} : nombre attendu, reçu {value!r}")
        return float(value)
    if isinstance(current, int):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if not isinstance(value, int):
            raise ConfigError(f"{where} : entier attendu, reçu {value!r}")
        return value
    if isinstance(current, str):
        if not isinstance(value, str):
            raise ConfigError(f"{where} : texte attendu, reçu {value!r}")
        return value
    return type(current)(value)


def _merge(dc: Any, data: dict[str, Any], source: str = "config.toml", section: str = "") -> Any:
    """Recopie dans la dataclass `dc` les clés connues de `data` ; signale les clés inconnues."""
    known = {f.name for f in fields(dc)}
    for key in data:
        if key not in known and not _retired(source, section, key):
            name = f"[{section}] {key}" if section else f"[{key}]"
            if (section, key) in RETIRED_KEYS:
                log.info("%s : %s ignoré (%s)", source, name, RETIRED_KEYS[(section, key)])
            else:
                log.warning("%s : clé inconnue %s ignorée (faute de frappe ?)", source, name)
    if section == "drivers" and isinstance(data.get("click_reset_locked"), bool):
        # Booléen d'avant le lot K9 : true = "reset", false = "off" (même effet qu'avant).
        data = {**data, "click_reset_locked": "reset" if data["click_reset_locked"] else "off"}
    for f in fields(dc):
        if f.name not in data:
            continue
        current = getattr(dc, f.name)
        value = data[f.name]
        if is_dataclass(current):
            if not isinstance(value, dict):
                raise ConfigError(f"{source}, [{f.name}] : section attendue, reçu {value!r}")
            _merge(current, value, source, f.name)
        else:
            try:
                setattr(dc, f.name, _convert(current, value, f"{source}, [{section}] {f.name}"))
            except ConfigError as exc:
                raise ConfigError(str(exc), section=section, key=f.name) from None
    if section == "powerups" and getattr(dc, "mode", None) == "on":
        dc.mode = "classiques"   # valeur de la 2.0 (`on` / `off`), lue comme le jeu `classiques` (lot TT1)
    if section == "trainer" and "grade_rate_pct_per_s" in data:
        if "grade_rate_up_pct_per_s" not in data and "grade_rate_down_pct_per_s" not in data:
            log.warning(
                "%s, [trainer] grade_rate_pct_per_s : réglage remplacé par grade_rate_up_pct_per_s "
                "et grade_rate_down_pct_per_s",
                source,
            )
            dc.grade_rate_up_pct_per_s = dc.grade_rate_pct_per_s
            dc.grade_rate_down_pct_per_s = dc.grade_rate_pct_per_s
    return dc


def validate(cfg: Config, source: str = "config.toml") -> Config:
    """Contrôle les bornes et les cohérences ; lève `ConfigError` au premier défaut trouvé."""
    for (sec, key), (lo, hi) in BOUNDS.items():
        value = getattr(getattr(cfg, sec), key)
        if not lo <= value <= hi:
            raise ConfigError(f"{source}, [{sec}] {key} : {value:g} hors de {lo:g} à {hi:g}", section=sec, key=key)
    for (sec, key), allowed in CHOICES.items():
        value = getattr(getattr(cfg, sec), key)
        if value not in allowed:
            raise ConfigError(f"{source}, [{sec}] {key} : {value!r} n'est pas parmi {', '.join(allowed)}",
                              section=sec, key=key)
    for sec, key in ADDRESS_KEYS:
        value = getattr(getattr(cfg, sec), key)
        if value and not ADDRESS_RE.match(value):
            raise ConfigError(f"{source}, [{sec}] {key} : adresse Bluetooth {value!r} mal formée "
                              "(attendu AA:BB:CC:DD:EE:FF)", section=sec, key=key)
    g, t, ipc = cfg.gearing, cfg.trainer, cfg.ipc
    if not 1 <= g.start_gear <= g.n_gears:
        raise ConfigError(f"{source}, [gearing] start_gear : {g.start_gear} hors de 1 à n_gears ({g.n_gears})",
                          section="gearing", key="start_gear")
    if not 1 <= g.neutral_gear <= g.n_gears:
        raise ConfigError(f"{source}, [gearing] neutral_gear : {g.neutral_gear} hors de 1 à n_gears ({g.n_gears})",
                          section="gearing", key="neutral_gear")
    if t.grade_min_pct >= t.grade_max_pct:
        raise ConfigError(f"{source}, [trainer] grade_min_pct : doit être inférieur à grade_max_pct",
                          section="trainer", key="grade_min_pct")
    ow = cfg.open_world
    if not ow.cache_dir.strip():
        raise ConfigError(f"{source}, [open_world] cache_dir : dossier vide", section="open_world", key="cache_dir")
    if ow.lock_m >= ow.offer_m:
        raise ConfigError(f"{source}, [open_world] lock_m : doit être inférieur à offer_m",
                          section="open_world", key="lock_m")
    if ow.preview_m > ow.horizon_m:
        raise ConfigError(f"{source}, [open_world] preview_m : ne doit pas dépasser horizon_m",
                          section="open_world", key="preview_m")
    if ipc.port_state == ipc.port_commands:
        raise ConfigError(f"{source}, [ipc] port_commands : doit différer de port_state",
                          section="ipc", key="port_commands")
    return cfg


def from_dict(data: dict[str, Any], source: str = "config.toml") -> Config:
    return validate(_merge(Config(), data, source), source)


def from_layers(machine: dict[str, Any], player: dict[str, Any] | None = None,
                machine_source: str = "config.toml", player_source: str = "profil.toml") -> Config:
    """Configuration effective : `machine` puis les réglages joueur de `player` par-dessus."""
    cfg = _merge(Config(), machine, machine_source)
    if not player:
        return validate(cfg, machine_source)
    _merge(cfg, profile_overlay(player, player_source), player_source)
    return validate(cfg, f"{machine_source} + {player_source}")


def _read(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path} : TOML invalide : {exc}", path=path) from None
    except OSError as exc:
        raise ConfigError(f"{path} : lecture impossible : {exc}") from None


_ACTIVE = object()   # `load()` : profil en cours (profiles.current())


def active_profile_file() -> Path | None:
    """`profil.toml` du profil en cours ; None en contexte historique (sans profil)."""
    from . import profiles

    ctx = profiles.current()
    return ctx.root / profiles.FILE_NAME if ctx.id is not None else None


def load(path: Path | None = None, profile_path: Any = _ACTIVE) -> Config:
    """Charge la configuration effective ; un fichier absent donne les valeurs par défaut.

    `profile_path` : `profil.toml` à poser par-dessus (défaut : celui du profil en cours, aucun en
    contexte historique ; None : `config.toml` seul). Lève `ConfigError` si un fichier est
    illisible, mal formé ou contient une valeur invalide.
    """
    path = path or DEFAULT_CONFIG_PATH
    if profile_path is _ACTIVE:
        profile_path = active_profile_file()
    machine = _read(path) if path.exists() else {}
    player = _read(profile_path) if profile_path is not None and profile_path.exists() else {}
    return from_layers(machine, player, str(path), str(profile_path))
