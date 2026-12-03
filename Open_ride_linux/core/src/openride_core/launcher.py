"""Lanceur unique `openride` : démarre le core et l'engine, les surveille, arrête tout proprement (lot K6).

    openride [options de « openride-core run »]      # défaut : --trainer ftms --input click (menus, lot N6)
             [--no-compile] [--compile-only] [--compile-timeout SECONDES]

Compilation au lancement (lot N11) :
- Au démarrage, vérifie les traces GPX nouvelles ou modifiées (`to_compile` ou `outdated`).
- Les compile via `openride-compiler build-all` avec journalisation et notification bureau (`notify-send`).
- `--no-compile` : saute cette étape.
- `--compile-only` : effectue la compilation puis quitte immédiatement.
- `--compile-timeout` : délai maximal en secondes (défaut : 300 s).

Remplace à terme `scripts/openride-dev.sh`, avec le même comportement de référence :
- un journal par lancement, `~/OpenRide/Logs/openride_AAAA-MM-JJ_HH-MM-SS.log` (lot M8) : sortie du
  core, sortie de Godot (lignes préfixées `[engine] `) et messages du lanceur (`[openride] `,
  horodatés comme le core). `~/run_trainer.log` est un lien vers le dernier journal ; on garde
  les 20 derniers et 200 Mo au plus. `OPENRIDE_LOG` remplace ce journal tournant (sans lien ni
  rotation). Sans terminal (raccourci de bureau), les messages ne vont que dans le journal ;
- l'engine (`GODOT --path engine -- --ipc-state-port=… --ipc-cmd-port=…`) reçoit les ports et la
  section `[render]` de la configuration (`--config` éventuel, sinon `~/OpenRide/config.toml`) ;
  variables `GODOT`, `GODOT_ARGS`, `OPENRIDE_ENGINE` (dossier du projet Godot), `OPENRIDE_PERF_PROBE`
  (fichier CSV de la sonde de performance du moteur, `--perf-probe`, lot X13) et `OPENRIDE_DISPLAY`
  (`windowed`, `borderless` ou `fullscreen` : remplace `[render] display` le temps d'un lancement,
  par exemple `OPENRIDE_DISPLAY=windowed` pour garder une fenêtre pendant un essai) ;
- au démarrage, le thème choisi (`[render] theme`, s'il est installé dans `~/OpenRide/Themes`) est daté dans
  `~/OpenRide/Themes/.utilisation.json` : `theme-install` retire d'abord les packs oubliés (lot U15).

Supervision :
- l'engine se ferme normalement (code 0) → arrêt propre du core (SIGINT), 10 s au plus, puis
  SIGKILL et `openride-core release-trainer` ;
- l'engine plante (code ≠ 0) → il est relancé, au plus 3 fois en 2 minutes ; s'il reste absent
  plus de 2 s (heartbeat perdu), le core met la séance en pause (`engine_lost`, contrat IPC §6) et
  la reprend au retour de l'engine ; une relance plus rapide passe sans pause ;
  au-delà, abandon : arrêt propre du core, code 1 ;
- le core s'arrête normalement → l'engine est arrêté ;
- le core plante (code ≠ 0, lot N8) → le trainer est relâché (`release-trainer`), puis le core est
  relancé sans arrêter l'engine, au plus 3 fois en 10 minutes : avec `--resume JOURNAL` si une
  séance était en cours (journal de ce lancement non terminé), elle reprend alors en pause
  (`core_restarted`) au même endroit ; sinon relance simple. Au-delà, l'engine est arrêté et
  `openride-core recover` fait le FIT de la séance ;
- SIGINT, SIGTERM ou SIGHUP (terminal fermé) reçus par le lanceur → même arrêt propre des deux.

Relance demandée depuis le menu (lot N13) :
- l'engine se ferme avec le code 64 (`EXIT_RELAUNCH`, après l'enregistrement de nouveaux appareils)
  → arrêt propre du core (trainer relâché), puis core et engine relancés : le core relit
  `config.toml` et se connecte aux appareils choisis. Ce n'est pas un plantage : le compteur de
  relances de l'engine n'avance pas. En session simulée, le code 64 ramène au vrai matériel ;
- code 65 (`EXIT_SIM`, menu « Session simulée ») → même relance, mais le core reçoit
  `--trainer sim --input sim --hr sim --sim-scenario nominal` (HomeTrainer, Click et ceinture
  simulés, `docs/SIMULATION_BLE.md`) et `--profil _essai` (profil d'essai, série MJ, lot MJ2 :
  les séances simulées n'écrivent rien dans le vrai profil), et l'engine `--sim-session` ; les
  relances après un plantage gardent le mode en cours, et la reprise cherche alors les journaux
  du profil d'essai.

Fermeture bloquée de l'engine (lot X55) : l'engine écrit en dernier « Fermeture : scène libérée, arrêt des
serveurs de Godot (code N) ». Sur le PC (écran réel, pilote NVIDIA), après un clic de souris sur « Quitter »,
l'arrêt de Godot qui suit restait bloqué, tout le travail du jeu déjà fait (séance, `bye`). Passé
`ENGINE_SHUTDOWN_S` après cette ligne, le lanceur arrête le processus et retient le code annoncé : 0 ferme
OpenRide, 64 et 65 relancent comme d'habitude. Depuis le lot X58, l'engine s'arrête lui-même (SIGKILL) juste
après cette ligne, l'arrêt de Godot 4.7 pouvant attendre à jamais ses fils de travail (godotengine/godot#125097) :
une sortie par SIGKILL après la ligne compte avec le code annoncé, sans attente ; `ENGINE_SHUTDOWN_S` reste le
filet si le processus ne sort toujours pas.

Lancement sans terminal (lot N14) :
- premier démarrage : sans `~/OpenRide/config.toml`, il est créé depuis
  `scripts/config.example.toml`, avec `~/OpenRide/GPX/` et `~/OpenRide/Workouts/`, et le core
  reçoit `--first-run` ; une fenêtre d'information rappelle `openride-core devices --save` ;
- un arrêt sur erreur (Godot introuvable, configuration invalide, port IPC occupé, trainer
  réservé par une autre application, plantages répétés du core) s'affiche dans une fenêtre
  (`zenity`, sinon `kdialog`, sinon `notify-send`), avec l'emplacement du journal, et le lanceur
  sort avec le code 1 ;
- `openride --release-trainer` (entrée de bureau « Libérer le trainer ») lance
  `openride-core release-trainer` et en donne le résultat en notification ;
- pendant `scripts/update.sh` (verrou `~/OpenRide/.update.lock`), le lanceur refuse de démarrer ;
- `OPENRIDE_NO_GUI=1` : ni fenêtre ni notification (tests).

Les commandes du core, de l'engine et de la libération du trainer sont des paramètres de
`Supervisor` : les tests les remplacent par de faux programmes.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import IO, Callable

from . import __version__
from . import system_probe

DEFAULT_GODOT = Path.home() / "Applications" / "godot" / "Godot_v4.7.2-stable_linux.x86_64"
DEFAULT_LOG = Path.home() / "run_trainer.log"   # lien vers le dernier journal du lanceur
LOGS_DIR = Path.home() / "OpenRide" / "Logs"
LOG_PREFIX = "openride_"
KEEP_LOGS = 20
MAX_LOGS_BYTES = 200 * 1024 * 1024
DEFAULT_ENGINE_DIR = Path(__file__).resolve().parents[3] / "engine"
# Sans --autostart depuis le lot N6 : parcours et entraînement se choisissent dans les menus de l'engine.
DEFAULT_CORE_ARGS = ["--trainer", "ftms", "--input", "click"]
# Arguments de l'engine (engine/scripts/engine_args.gd) que `build_supervisor` ne tire pas de config.toml,
# avec leur raison (lot X53) : `core/tests/test_options_menus.py` vérifie que chaque argument lu par
# l'engine est passé ici depuis la configuration ou rangé dans cette liste, jamais les deux.
ENGINE_ARGS_NOT_FROM_CONFIG: dict[str, str] = {
    "--sim-session": "posé par le lanceur en session simulée (code 65)",
    "--test-mode": "outils de test",
    "--routes-dir": "outils de test",
    "--culling": "essai du lot S1, aucun gain mesuré",
    "--forest": "banc avant/après du lot Y5 (forêts lointaines coupées)",
    "--crowd": "bancs du lot Y21 (spectateurs sur toutes les montées)",
    "--camera-height": "bancs du lot Y5 (vue follow_far plus haute, par-dessus les arbres proches)",
    "--horizon": "bancs du lot JP4 (avec et sans relief d'horizon)",
    "--graphics-prep": "bancs du lot PG1 (préparation des graphismes forcée ou coupée ; jeu : à la clé de prepare.json)",
    "--graphics-catalog-dir": "outils de test du lot PG1 (catalogue des graphismes d'un banc)",
}

# Code de sortie de l'engine : « tout relancer » (menu « Appareils », lot N13 ; engine/scripts/main.gd).
EXIT_RELAUNCH = 64
EXIT_SIM = 65
ENGINE_DONE = re.compile(r"Fermeture : scène libérée, arrêt des serveurs de Godot \(code (\d+)\)")
# Lot X58 : l'engine s'arrête lui-même par SIGKILL juste après sa ligne de fin (arrêt de Godot 4.7 bloqué,
# godotengine/godot#125097) ; -9 direct, 137 à travers un shell (xvfb-run) ou gdb. Le code est celui de la ligne.
ENGINE_SELF_KILLED = (-9, 128 + 9)
ENGINE_SHUTDOWN_S = 3.0   # attente de la sortie de Godot après sa dernière ligne (une sortie normale : < 1 s)
# Options du core en session simulée (remplacent --trainer, --input, --hr, --sim-scenario et --profil) :
# matériel simulé et profil d'essai (série MJ, lot MJ2).
SIM_PROFILE = "_essai"
SIM_CORE_ARGS = ["--trainer", "sim", "--input", "sim", "--hr", "sim", "--sim-scenario", "nominal",
                 "--profil", SIM_PROFILE]
SIM_OPTIONS = ("--trainer", "--input", "--hr", "--sim-scenario", "--profil")
SIM_ENGINE_ARG = "--sim-session"

STOP_SIGNALS = tuple(s for s in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGHUP", None)) if s is not None)


def log_timestamp(t: float | None = None) -> str:
    """Horodatage au format `asctime` du module logging, celui du journal du core."""
    t = time.time() if t is None else t
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + f",{int(t % 1 * 1000):03d}"


@dataclass
class LogRotation:
    """Journal tournant du lanceur : un fichier par lancement, lien `run_trainer.log` vers le dernier."""
    logs_dir: Path = LOGS_DIR
    link: Path | None = DEFAULT_LOG
    keep: int = KEEP_LOGS
    max_bytes: int = MAX_LOGS_BYTES
    notes: list[str] = field(default_factory=list, init=False)   # messages pour le journal

    def logs(self) -> list[Path]:
        """Journaux existants, du plus ancien au plus récent (le nom porte la date)."""
        return sorted(p for p in self.logs_dir.glob(f"{LOG_PREFIX}*.log") if p.is_file())

    def prune(self) -> list[Path]:
        """Supprime les plus anciens pour qu'avec le nouveau il en reste `keep` et `max_bytes` au plus."""
        logs, removed = self.logs(), []
        sizes = {p: p.stat().st_size for p in logs}
        total = sum(sizes.values())
        while logs and (len(logs) > self.keep - 1 or total > self.max_bytes):
            old = logs.pop(0)
            total -= sizes[old]
            try:
                old.unlink()
                removed.append(old)
            except OSError as exc:
                self.notes.append(f"journal ancien non supprimé : {old} ({exc})")
        return removed

    def prepare(self, now: float | None = None) -> Path:
        """Crée le dossier, fait la rotation, choisit le nom du journal et pose le lien."""
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        removed = self.prune()
        if removed:
            self.notes.append(f"{len(removed)} ancien(s) journal(aux) supprimé(s) dans {self.logs_dir}")
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S", time.localtime(time.time() if now is None else now))
        path, n = self.logs_dir / f"{LOG_PREFIX}{stamp}.log", 2
        while path.exists():   # deux lancements dans la même seconde
            path, n = self.logs_dir / f"{LOG_PREFIX}{stamp}_{n}.log", n + 1
        path.touch()
        if self.link is not None:
            self._link(path)
        return path

    def _link(self, target: Path) -> None:
        link = self.link
        assert link is not None
        try:
            if link.exists() and not link.is_symlink():
                old = link.with_name(link.name + ".ancien")
                if old.exists() or old.is_symlink():
                    self.notes.append(f"{link} est un fichier ordinaire et {old} existe déjà : lien non posé")
                    return
                link.rename(old)   # l'ancien journal unique est gardé, une seule fois
                self.notes.append(f"ancien {link.name} renommé en {old.name}")
            tmp = link.with_name(f".{link.name}.{os.getpid()}.tmp")
            tmp.unlink(missing_ok=True)
            tmp.symlink_to(target)
            os.replace(tmp, link)
        except OSError as exc:
            self.notes.append(f"lien {link} impossible : {exc}")


CONFIG_TEMPLATE = Path(__file__).resolve().parents[3] / "scripts" / "config.example.toml"
FIRST_RUN_INFO = ("Bienvenue dans OpenRide. Au premier écran, « Rechercher et appairer » relie le home "
                  "trainer, le Zwift Click et la ceinture cardio. Les entraînements, deux plans et des "
                  "parcours de démonstration s'installent pendant ce temps (Réglages › Contenus).")
PORT_IN_USE_RE = re.compile(r"Impossible de démarrer l'IPC UDP.*(Address already in use|déjà utilisée|Errno 98)")
TRAINER_REFUSED_RE = re.compile(r"Le trainer refuse le contrôle FTMS")
ENGINE_PORT_BUSY_RE = re.compile(r"\[engine\] Port UDP (\d+) indisponible")   # ipc_client.gd, port d'état pris

MSG_PORT_IN_USE = ("Le port IPC d'OpenRide est déjà utilisé : une autre fenêtre d'OpenRide est sans doute "
                   "ouverte. Fermez-la puis relancez OpenRide.")
MSG_ENGINE_PORT_BUSY = ("Le port d'état d'OpenRide ({port}) est pris par un autre programme. "
                        "Fermez ce programme, ou choisissez un autre port dans [ipc] de ~/OpenRide/config.toml, "
                        "puis relancez OpenRide.")
MSG_TRAINER_REFUSED = ("Le home trainer est réservé par une autre application. Fermez l'application Zwift "
                       "(ou autre) ou lancez OpenRide → Libérer le trainer, puis relancez OpenRide.")


UPDATE_LOCK = Path.home() / "OpenRide" / ".update.lock"   # tenu par scripts/update.sh (flock)


def update_in_progress(lock: Path = UPDATE_LOCK) -> bool:
    """Vrai si `scripts/update.sh` tient son verrou : le code et le venv sont en cours de remplacement."""
    try:
        import fcntl
    except ImportError:   # Windows : pas de scripts/update.sh
        return False
    try:
        fd = os.open(lock, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except OSError:
        return True
    finally:
        os.close(fd)
    return False


def _run_dialog(cmd: list[str]) -> bool:
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


def desktop_message(message: str, error: bool = True) -> None:
    """Fenêtre de bureau : zenity, sinon kdialog, sinon notify-send ; rien sans aucun des trois."""
    import shutil

    title = "OpenRide"
    if os.environ.get("OPENRIDE_NO_GUI") == "1":
        return
    if shutil.which("zenity"):
        _run_dialog(["zenity", "--error" if error else "--info", "--no-wrap", f"--title={title}",
                     f"--text={message}"])
    elif shutil.which("kdialog"):
        _run_dialog(["kdialog", f"--title={title}", "--error" if error else "--msgbox", message])
    elif shutil.which("notify-send"):
        _run_dialog(["notify-send", "-u", "critical" if error else "normal", title, message])


def desktop_question(question: str) -> bool:
    """Question oui ou non dans une fenêtre (zenity, sinon kdialog) ; faux sans l'un des deux ou sur « Non »."""
    import shutil

    if os.environ.get("OPENRIDE_NO_GUI") == "1":
        return False
    if shutil.which("zenity"):
        cmd = ["zenity", "--question", "--no-wrap", "--title=OpenRide", f"--text={question}",
               "--ok-label=Oui", "--cancel-label=Non"]
    elif shutil.which("kdialog"):
        cmd = ["kdialog", "--title", "OpenRide", "--yesno", question]
    else:
        return False
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, check=False).returncode == 0
    except OSError:
        return False


def terminal_question(question: str) -> bool:
    try:
        return input(f"openride : {question} [o/N] ").strip().lower() in ("o", "oui", "y", "yes")
    except EOFError:
        return False


def ensure_first_run(home: Path | None = None, template: Path | None = None) -> bool:
    """Premier démarrage : crée la configuration et les dossiers ; vrai si la configuration manquait."""
    from . import config as config_mod

    home = home or config_mod.OPENRIDE_HOME
    cfg_path = home / "config.toml"
    for sub in ("GPX", "Workouts"):
        (home / sub).mkdir(parents=True, exist_ok=True)
    if cfg_path.exists():
        return False
    template = template or CONFIG_TEMPLATE
    text = template.read_text(encoding="utf-8") if template.is_file() else "# Configuration OpenRide\n"
    cfg_path.write_text(text, encoding="utf-8")
    return True


def migrate_profiles(home: Path | None = None) -> str | None:
    """Migration du joueur d'avant les profils vers `Profils/principal/` (série MJ, lot MJ5) ;
    renvoie un message si elle est annulée ou impossible (OpenRide démarre alors sans profil)."""
    from . import migration_profils as mig
    from .config import ConfigError

    if not mig.needed(home):
        return None
    try:
        state = mig.migrate(home)
    except ConfigError:
        return None   # configuration invalide : le lanceur l'affiche ; la migration reprendra une fois corrigée
    except (mig.MigrationError, OSError, ValueError) as exc:
        return (f"Migration vers les profils de joueurs impossible : {exc}. OpenRide démarre sans profil ; "
                "elle sera retentée au prochain lancement.")
    if state == mig.CANCELLED:
        return ("Migration vers les profils de joueurs annulée : la progression recalculée ne correspondait pas. "
                "Tes fichiers sont remis comme avant (détail dans ~/OpenRide/Profils/.migration_ecart.txt).")
    return None


def check_profiles(message: Callable[[str, bool], None], ask: Callable[[str], bool],
                   base: Path | None = None) -> None:
    """Profils abîmés, avant le core (revue S5-01 et S5-05) ; rien n'est jamais effacé.

    - `profil.toml` illisible : question au joueur ; sur accord, l'ancien fichier est mis de côté et un fichier
      lisible est écrit avec tout ce qui se lit encore (`profiles.set_aside_description`). Sur refus, le profil
      reste tel quel : s'il est celui du lancement, le lanceur s'arrête avec un message (jamais l'autre joueur
      à sa place, `profiles.default_id`).
    - `profile.json` abîmé ou manquant à côté d'une copie : copie remise en place (`profile.repair`) et fenêtre
      qui le dit. Un profil tenu par une autre séance n'est pas touché.
    """
    from . import profile as profile_mod
    from . import profiles

    for pid, reason in profiles.unreadable(base):
        root = (base if base is not None else profiles.profiles_dir()) / pid
        question = (f"Le profil « {pid} » ne peut pas être lu (réglages du joueur, profil.toml) :\n{reason}\n\n"
                    "Le réparer ? L'ancien fichier est gardé à côté, rien n'est effacé : ce qui se lit encore "
                    "(nom, FTP, poids…) est repris, le reste revient à sa valeur par défaut. Les séances, "
                    "l'expérience et les records ne bougent pas. Une sauvegarde du profil peut aussi être "
                    "restaurée ensuite depuis « Gérer : <profil> ».")
        if not ask(question):
            print(f"openride : profil {pid} illisible, laissé tel quel : {reason}", file=sys.stderr)
            continue
        try:
            kept, lost = profiles.set_aside_description(root, pid)
        except (OSError, profiles.ProfileContextError) as exc:
            message(f"Profil « {pid} » non réparé : {exc}. Le fichier est laissé tel quel.", True)
            continue
        lost_text = (f" Remis par défaut : {', '.join(lost)}, à vérifier dans Réglages." if lost else "")
        print(f"openride : profil {pid} réparé, ancien profil.toml gardé sous {kept.name}", flush=True)
        message(f"Profil « {pid} » réparé : l'ancien fichier est gardé sous {kept.name}.{lost_text}", False)
    for ctx in profiles.list_contexts(base):
        lock = profiles.ProfileLock(ctx)
        try:
            lock.acquire()
        except profiles.ProfileContextError:
            continue   # séance en cours sur ce profil : elle a son propre profil en mémoire
        try:
            text = profile_mod.repair(ctx.profile_path).message(ctx.name or ctx.id or "")
        finally:
            lock.release()
        if text:
            print(f"openride : {text}", file=sys.stderr)
            message(text, True)


def migrate_settings(home: Path | None = None) -> list[str]:
    """Réglages retirés du menu remis par défaut dans les fichiers du joueur (lot NI2, `migration_reglages.py`) ;
    une ligne au journal par fichier changé ; une erreur d'écriture n'empêche pas de démarrer."""
    from . import migration_reglages

    try:
        done = migration_reglages.migrate(home)
    except OSError as exc:
        print(f"openride : réglages retirés non migrés : {exc}", file=sys.stderr)
        return []
    for line in done:
        print(f"openride : {line}", flush=True)
    return done


def _default_echo() -> bool:
    try:
        return sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


@dataclass
class Supervisor:
    core_cmd: list[str]
    engine_cmd: list[str]
    release_cmd: list[str]
    log_path: Path
    stop_timeout_s: float = 10.0       # délai laissé au core pour relâcher le trainer
    engine_stop_timeout_s: float = 5.0
    engine_shutdown_s: float = ENGINE_SHUTDOWN_S
    max_restarts: int = 3
    restart_window_s: float = 120.0
    restart_delay_s: float = 1.0
    startup_grace_s: float = 2.0       # le core doit tenir ce temps avant le lancement de l'engine
    poll_s: float = 0.1
    say: Callable[[str], None] = field(default=lambda msg: print(f"openride : {msg}", flush=True))
    clock: Callable[[], float] = time.monotonic
    rotation: LogRotation | None = None   # journal tournant ; None : `log_path` tel quel
    echo: Callable[[], bool] = _default_echo   # vrai : messages aussi au terminal (`say`)
    reader_join_s: float = 2.0         # délai pour vider la sortie de l'engine après son arrêt
    compile_enabled: bool = True       # compilation au lancement (lot N11)
    compile_only: bool = False         # quitte après la compilation sans lancer le core
    compile_timeout_s: float = 300.0   # délai maximal de compilation
    compiler_cmd: list[str] | None = None
    routes_dir: Path | None = None
    gpx_dir: Path | None = None
    notify: Callable[[str], None] | None = None
    journal_dir: Path | None = None    # journaux de séance (reprise après plantage, lot N8) ; None : pas de reprise
    sim_journal_dir: Path | None = None   # journaux du profil d'essai, en session simulée (lot MJ2)
    recover_cmd: list[str] | None = None   # `openride-core recover` ; le chemin du journal est ajouté
    core_max_restarts: int = 3
    core_restart_window_s: float = 600.0
    alert: Callable[[str], None] | None = None   # fenêtre d'erreur (lot N14) ; None : journal seul
    theme_name: str = ""               # thème choisi, daté au démarrage dans la bibliothèque (lot U15)
    themes_dir: Path | None = None     # ~/OpenRide/Themes ; None : rien n'est daté
    active_profile_path: Path | None = None   # `.profil_actif` écrit par le core (lot MJ7) ; None : ignoré
    # Vent du jour (lot P33) : lit la météo si `[wind] mode = "local"` et renvoie la ligne du journal (None :
    # rien lu) ; appelé dans un fil à part, jamais par le core ; None : jamais de lecture.
    local_wind: Callable[[], str | None] | None = None
    local_wind_check_s: float = 60.0   # le réglage du menu est relu à ce rythme
    local_wind_retry_s: float = 15 * 60.0   # après un échec (hors ligne)
    # Arguments de l'engine relus dans la configuration (revue S3-02) : appelé avant chaque nouvelle instance de
    # l'engine (relance du menu, plantage), pour que les réglages changés depuis le lancement s'appliquent ;
    # None : `engine_cmd` gardé tel quel.
    engine_cmd_reader: Callable[[], list[str]] | None = None
    # Lot RS1 : rendu logiciel imposé (banc, CI) : pas d'alerte ; ligne `[mémoire]` à ce rythme (0 : jamais).
    software_render_ok: bool = field(default_factory=system_probe.software_render_expected)
    memory_probe_s: float = 60.0

    started_pids: list[int] = field(default_factory=list, init=False)
    restarts: int = field(default=0, init=False)
    core_restarts: int = field(default=0, init=False)
    relaunches: int = field(default=0, init=False)   # relances demandées depuis le menu (codes 64 et 65)
    sim_mode: bool = field(default=False, init=False)   # session simulée en cours (code 65)
    _launched_at: float = field(default=0.0, init=False)   # heure Unix du lancement (journaux de ce lancement)
    _log_scan_pos: int = field(default=0, init=False)
    _next_log_scan: float = field(default=0.0, init=False)
    _stop_signal: int | None = field(default=None, init=False)
    _log: IO[bytes] | None = field(default=None, init=False)
    _log_lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    _readers: list[threading.Thread] = field(default_factory=list, init=False)
    _engine_done: tuple[float, int] | None = field(default=None, init=False)   # (heure, code) de la ligne de fin
    _local_wind_thread: threading.Thread | None = field(default=None, init=False)
    _next_local_wind: float = field(default=0.0, init=False)
    _pids: dict[str, int | None] = field(default_factory=lambda: {"core": None, "engine": None}, init=False)
    _next_memory_probe: float = field(default=0.0, init=False)
    _software_alerted: bool = field(default=False, init=False)
    _gpu_logged: bool = field(default=False, init=False)

    # --- vent du jour (lot P33) -------------------------------------------------------

    def _local_wind_tick(self, force: bool = False) -> None:
        """Lance la lecture du vent du jour dans un fil à part ; ni le lanceur ni le core ne l'attendent."""
        if self.local_wind is None:
            return
        busy = self._local_wind_thread is not None and self._local_wind_thread.is_alive()
        if busy or (not force and self.clock() < self._next_local_wind):
            return
        self._next_local_wind = self.clock() + self.local_wind_check_s
        self._local_wind_thread = threading.Thread(target=self._local_wind_work, name="vent-du-jour", daemon=True)
        self._local_wind_thread.start()

    def _local_wind_work(self) -> None:
        try:
            line = self.local_wind() if self.local_wind is not None else None
        except Exception as exc:   # hors ligne, délai, configuration illisible : séances sans vent
            self._next_local_wind = self.clock() + self.local_wind_retry_s
            self._say_warning(f"vent du jour indisponible ({exc}) : séances sans vent ; "
                              f"nouvel essai dans {self.local_wind_retry_s / 60:.0f} min.")
            return
        if line:
            self._say(line)

    # --- journal -----------------------------------------------------------------------

    def _write_log(self, data: bytes) -> None:
        if self._log is None:
            return
        with self._log_lock:
            try:
                self._log.write(data)
            except (OSError, ValueError):
                pass

    def _say(self, msg: str) -> None:
        """Message du lanceur : au journal (horodaté, `[openride] `) et au terminal s'il y en a un."""
        self._write_log(f"{log_timestamp()} INFO    [openride] {msg}\n".encode())
        if self._log is None or self.echo():
            self.say(msg)

    def _say_warning(self, msg: str) -> None:
        """Avertissement du lanceur : au journal (`WARNING [openride]`) et au terminal s'il y en a un."""
        self._write_log(f"{log_timestamp()} WARNING [openride] {msg}\n".encode())
        if self._log is None or self.echo():
            self.say(f"avertissement : {msg}")

    def _alert(self, msg: str) -> None:
        """Erreur qui arrête le lanceur : au journal et dans une fenêtre, avec le chemin du journal."""
        self._say_warning(msg)
        if self.alert is not None:
            try:
                self.alert(f"{msg}\n\nJournal : {self.log_path}")
            except Exception as exc:   # une fenêtre impossible ne doit rien bloquer
                self._write_log(
                    f"{log_timestamp()} WARNING [openride] fenêtre d'alerte impossible : {exc}\n".encode())

    def _log_text(self, new_only: bool = False) -> str:
        try:
            with self.log_path.open("rb") as fh:
                if new_only:
                    fh.seek(self._log_scan_pos)
                data = fh.read()
                if new_only:
                    self._log_scan_pos = fh.tell()
        except OSError:
            return ""
        return data.decode("utf-8", errors="replace")

    def _open_log(self) -> None:
        if self.rotation is not None:
            self.log_path = self.rotation.prepare()
            self._log = self.log_path.open("ab", buffering=0)
            self._say(f"OpenRide {__version__}")
            for note in self.rotation.notes:
                self._say(note)
            self.rotation.notes.clear()
        else:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log = self.log_path.open("wb", buffering=0)
            self._say(f"OpenRide {__version__}")
        self._say(f"journal : {self.log_path}")

    def _pump(self, stream: IO[bytes]) -> None:
        """Recopie la sortie de l'engine dans le journal, ligne à ligne, préfixée `[engine] `."""
        try:
            for line in iter(stream.readline, b""):
                if not line.endswith(b"\n"):
                    line += b"\n"
                self._write_log(b"[engine] " + line)
                text = line.decode("utf-8", "replace")
                if " - Using Device" in text:
                    self._check_render_device(text)
                done = ENGINE_DONE.search(text)
                if done:
                    self._engine_done = (time.monotonic(), int(done.group(1)))
        except (OSError, ValueError):
            pass
        finally:
            stream.close()

    # --- sonde système (lot RS1) ---------------------------------------------------------

    def _check_render_device(self, line: str) -> None:
        """Ligne de Godot qui nomme le périphérique de rendu : alerte si c'est le processeur (llvmpipe)."""
        device = system_probe.software_device(line)
        if device is None:
            return
        if self.software_render_ok:
            self._say(f"[gpu] rendu logiciel voulu (banc ou CI) : {device}")
            return
        self._say_warning(f"[gpu] RENDU LOGICIEL : Godot dessine avec le processeur ({device}) et non avec la "
                          "carte graphique ; images très lentes et gels attendus. Redémarrer le PC.")
        if self._software_alerted:
            return
        self._software_alerted = True
        if self.alert is not None:
            try:   # fenêtre lancée à part (`_run_dialog`) : la lecture de la sortie de l'engine continue
                self.alert(f"{system_probe.MSG_SOFTWARE_RENDER.format(device=device)}\n\nJournal : {self.log_path}")
            except Exception as exc:
                self._write_log(
                    f"{log_timestamp()} WARNING [openride] fenêtre d'alerte impossible : {exc}\n".encode())

    def _log_gpu_driver(self) -> None:
        """Une ligne `[gpu]` par lancement : versions du pilote NVIDIA (noyau et bibliothèques)."""
        if self._gpu_logged:
            return
        self._gpu_logged = True
        try:
            line = system_probe.nvidia_line()
        except Exception as exc:   # une sonde ne doit jamais empêcher la séance
            line = f"[gpu] pilote NVIDIA illisible : {exc}"
        if line is None:
            return
        if "VERSIONS DIFFÉRENTES" in line:
            self._say_warning(line)
        else:
            self._say(line)

    def _memory_tick(self) -> None:
        """Ligne `[mémoire]` au journal toutes les `memory_probe_s` secondes (mémoire du PC et des programmes)."""
        if self.memory_probe_s <= 0 or self.clock() < self._next_memory_probe:
            return
        self._next_memory_probe = self.clock() + self.memory_probe_s
        try:
            line = system_probe.memory_line(dict(self._pids))
        except Exception as exc:
            line = f"[mémoire] lecture impossible : {exc}"
        if line is None:
            return
        if "PRESQUE PLEINE" in line:
            self._say_warning(line)
        else:
            self._say(line)

    # --- processus ---------------------------------------------------------------------

    def _spawn(self, cmd: list[str], **kw) -> subprocess.Popen:
        # Nouvelle session : un Ctrl+C du terminal n'atteint que le lanceur, qui arrête tout dans l'ordre.
        p = subprocess.Popen(cmd, start_new_session=True, **kw)
        self.started_pids.append(p.pid)
        return p

    def _core_cmd(self) -> list[str]:
        return sim_core_cmd(self.core_cmd) if self.sim_mode else list(self.core_cmd)

    def _follow_active_profile(self) -> None:
        """Profil choisi au menu depuis le lancement (lot MJ7) : le core relancé (plantage, relance du
        menu) le reprend, avec ses journaux pour la reprise. Le profil d'essai n'est jamais suivi."""
        if self.active_profile_path is None or self.sim_mode:
            return
        from . import profiles

        wanted = profiles.read_active(self.active_profile_path)
        if wanted is None or wanted == profiles.TRIAL_ID or wanted == _option_arg(self.core_cmd, "--profil"):
            return
        try:
            ctx = profiles.ProfileContext.for_id(wanted)
        except profiles.ProfileContextError:
            return
        self.core_cmd = with_profile(self.core_cmd, wanted)
        if self.recover_cmd is not None:
            self.recover_cmd = with_profile(self.recover_cmd, wanted)
        self.journal_dir = ctx.journal_dir
        self._say(f"profil du menu repris à la relance : {wanted}.")

    def _refresh_engine_cmd(self) -> None:
        """Relit les arguments de l'engine avant une nouvelle instance (revue S3-02) : décor vivant, relief, qualité,
        thème, caméra ou affichage changés au menu sont pris. Lecture impossible : anciens arguments gardés."""
        if self.engine_cmd_reader is None:
            return
        try:
            fresh = list(self.engine_cmd_reader())
        except Exception as exc:   # configuration devenue invalide : l'engine repart comme avant
            self._say_warning(f"réglages de l'affichage non relus ({exc}) : arguments du lancement gardés.")
            return
        if fresh == self.engine_cmd:
            return
        changed = [a for a in fresh if a not in self.engine_cmd]
        self.engine_cmd = fresh
        self._say("réglages de l'affichage repris à la relance : " + (" ".join(changed) or "ordre changé") + ".")

    def _engine_cmd(self) -> list[str]:
        return [*self.engine_cmd, SIM_ENGINE_ARG] if self.sim_mode else list(self.engine_cmd)

    def _start_core(self, extra: list[str] | None = None) -> subprocess.Popen:
        if self._log is None:
            self._open_log()
        p = self._spawn([*self._core_cmd(), *(extra or [])], stdin=subprocess.DEVNULL,
                        stdout=self._log, stderr=subprocess.STDOUT)
        self._pids["core"] = p.pid
        return p

    def _unfinished_journal(self) -> Path | None:
        """Journal d'une séance de ce lancement que le core n'a pas terminée (lot N8)."""
        directory = self.sim_journal_dir if self.sim_mode else self.journal_dir
        if directory is None:
            return None
        from .resume import find_unfinished_journal

        return find_unfinished_journal(directory, since=self._launched_at - 1.0)

    def _recover(self, journal: Path | None) -> None:
        if journal is None or self.recover_cmd is None:
            return
        cmd = with_profile(self.recover_cmd, SIM_PROFILE) if self.sim_mode else self.recover_cmd
        try:
            p = self._spawn([*cmd, str(journal)], stdin=subprocess.DEVNULL,
                            stdout=self._log or subprocess.DEVNULL, stderr=subprocess.STDOUT)
            if not self._wait(p, 60.0):
                p.kill()
                p.wait()
            if p.returncode == 0:
                self._say(f"séance enregistrée en FIT depuis {journal}.")
            else:
                self._say(f"`openride-core recover` a échoué (code {p.returncode}) ; le journal reste : {journal}")
        except OSError as exc:
            self._say(f"`openride-core recover` impossible : {exc}")

    def _start_engine(self) -> subprocess.Popen:
        self._engine_done = None
        if self._log is None:
            p = self._spawn(self._engine_cmd(), stdin=subprocess.DEVNULL)
            self._pids["engine"] = p.pid
            return p
        self._log_gpu_driver()
        p = self._spawn(self._engine_cmd(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self._pids["engine"] = p.pid
        reader = threading.Thread(target=self._pump, args=(p.stdout,), name="engine-log", daemon=True)
        reader.start()
        self._readers.append(reader)
        return p

    def _join_readers(self) -> None:
        deadline = time.monotonic() + self.reader_join_s
        for r in self._readers:
            r.join(max(0.0, deadline - time.monotonic()))
        self._readers = [r for r in self._readers if r.is_alive()]

    @staticmethod
    def _wait(p: subprocess.Popen, timeout: float) -> bool:
        try:
            p.wait(timeout=timeout)
            return True
        except subprocess.TimeoutExpired:
            return False

    def _stop_core(self, core: subprocess.Popen) -> None:
        if core.poll() is None:
            core.send_signal(signal.SIGINT)
            if not self._wait(core, self.stop_timeout_s):
                self._say(f"le core ne s'arrête pas en {self.stop_timeout_s:.0f} s : arrêt forcé puis libération du trainer.")
                core.kill()
                core.wait()
                self._release_trainer()
        core.wait()

    def _release_trainer(self) -> None:
        try:
            p = self._spawn(self.release_cmd, stdin=subprocess.DEVNULL,
                            stdout=self._log or subprocess.DEVNULL, stderr=subprocess.STDOUT)
            if not self._wait(p, 60.0):
                p.kill()
                p.wait()
        except OSError as exc:
            self._say(f"libération du trainer impossible : {exc}")

    def _engine_exit(self, engine: subprocess.Popen) -> int | None:
        """Code de sortie de l'engine, None s'il tourne. Arrêt de Godot bloqué `engine_shutdown_s` après la ligne de
        fin (scène libérée) : processus arrêté, code annoncé par cette ligne retenu."""
        if engine.poll() is not None:
            if engine.returncode in ENGINE_SELF_KILLED:
                self._join_readers()   # la ligne de fin peut être encore dans le tuyau
                if self._engine_done is not None:
                    return self._engine_done[1]   # sortie immédiate après la ligne de fin (lot X58) : code annoncé
            return engine.returncode
        done = self._engine_done
        if done is None or time.monotonic() - done[0] < self.engine_shutdown_s:
            return None
        self._say(f"l'engine ne sort pas {self.engine_shutdown_s:.0f} s après avoir libéré sa scène (arrêt de Godot "
                  f"bloqué) : processus arrêté, code {done[1]} retenu.")
        engine.kill()
        engine.wait()
        return done[1]

    def _stop_engine(self, engine: subprocess.Popen | None) -> None:
        if engine is None:
            return
        if engine.poll() is None:
            engine.terminate()
            if not self._wait(engine, self.engine_stop_timeout_s):
                engine.kill()
        engine.wait()
        self._join_readers()

    # --- compilation au lancement ------------------------------------------------------

    def _run_compilation(self) -> int:
        from .launch_compile import run_startup_compilation

        return run_startup_compilation(
            routes_dir=self.routes_dir,
            gpx_dir=self.gpx_dir,
            timeout_s=self.compile_timeout_s,
            compiler_cmd=self.compiler_cmd,
            log_file=self._log,
            say=self._say,
            say_warning=self._say_warning,
            notify=self.notify,
        )

    # --- signaux -----------------------------------------------------------------------

    def _on_signal(self, signum: int, _frame) -> None:
        self._stop_signal = signum

    # --- boucle ------------------------------------------------------------------------

    def run(self) -> int:
        previous = {s: signal.signal(s, self._on_signal) for s in STOP_SIGNALS}
        core: subprocess.Popen | None = None
        engine: subprocess.Popen | None = None
        self._launched_at = time.time()
        try:
            if self.compile_enabled:
                if self._log is None:
                    self._open_log()
                compile_code = self._run_compilation()
                if self.compile_only:
                    return compile_code
                if self._stop_signal is not None:
                    return 0

            if self.themes_dir is not None and self.theme_name:
                record_theme_use(self.themes_dir, self.theme_name)
            self._local_wind_tick(force=True)   # parcours compilés : leurs départs sont connus
            core = self._start_core()
            deadline = self.clock() + self.startup_grace_s
            while self.clock() < deadline and core.poll() is None and self._stop_signal is None:
                time.sleep(self.poll_s)
            if core.poll() is not None:
                self._say(f"le core s'est arrêté au démarrage (code {core.returncode}) ; voir {self.log_path}")
                self._print_log_tail(20, only_alerts=False)
                if PORT_IN_USE_RE.search(self._log_text()):
                    self._alert(MSG_PORT_IN_USE)
                else:
                    self._alert(f"OpenRide n'a pas pu démarrer (le core s'est arrêté, code {core.returncode}).")
                return 1
            if self._stop_signal is not None:
                return self._finish(core, None, 0)

            engine = self._start_engine()
            crashes: list[float] = []
            core_crashes: list[float] = []
            while True:
                time.sleep(self.poll_s)
                self._local_wind_tick()
                self._memory_tick()
                if self._stop_signal is not None:
                    self._say(f"signal {signal.Signals(self._stop_signal).name} reçu : arrêt de la séance.")
                    return self._finish(core, engine, 0)

                if self._trainer_refused():
                    self._alert(MSG_TRAINER_REFUSED)
                    return self._finish(core, engine, 1)

                if core.poll() is not None:
                    code = core.returncode
                    if code == 0:
                        self._stop_engine(engine)
                        return self._finish(core, engine, 0)
                    self._follow_active_profile()
                    journal = self._unfinished_journal()
                    now = self.clock()
                    core_crashes = [t for t in core_crashes if now - t < self.core_restart_window_s] + [now]
                    self._release_trainer()   # le core n'a pas pu rendre le trainer
                    if len(core_crashes) > self.core_max_restarts:
                        self._say(f"le core a planté {len(core_crashes)} fois en "
                                  f"{self.core_restart_window_s / 60:.0f} min (code {code}) : abandon. "
                                  "La séance est dans le journal : `openride-core recover` en fait un FIT.")
                        self._stop_engine(engine)
                        self._recover(journal)
                        self._alert(f"Le core d'OpenRide a planté {len(core_crashes)} fois de suite : arrêt. "
                                    "La séance est enregistrée en FIT si elle avait commencé.")
                        return self._finish(core, engine, 1)
                    n = len(core_crashes)
                    if journal is not None:
                        self._say(f"le core a planté (code {code}) : relance {n}/{self.core_max_restarts} "
                                  f"avec reprise de la séance en pause ({journal.name}).")
                        core = self._start_core(["--resume", str(journal)])
                    else:
                        self._say(f"le core a planté hors séance (code {code}) : relance {n}/{self.core_max_restarts}.")
                        core = self._start_core()
                    self.core_restarts += 1
                    continue

                code = self._engine_exit(engine)
                if code is not None:
                    if code == 0:
                        return self._finish(core, engine, 0)
                    if code in (EXIT_RELAUNCH, EXIT_SIM):
                        self.sim_mode = code == EXIT_SIM
                        self._say("relance demandée depuis le menu"
                                  + (" en session simulée (sans matériel)" if self.sim_mode else "")
                                  + " : arrêt du core puis nouveau lancement.")
                        self._join_readers()
                        self._stop_core(core)
                        self._follow_active_profile()
                        core = self._start_core()
                        if not self._core_survives_startup(core):
                            self._say(f"le core s'est arrêté à la relance (code {core.returncode}) ; voir {self.log_path}")
                            self._alert(f"OpenRide n'a pas pu redémarrer (le core s'est arrêté, code {core.returncode}).")
                            return self._finish(core, engine, 1)
                        self._refresh_engine_cmd()
                        engine = self._start_engine()
                        self.relaunches += 1
                        continue
                    now = self.clock()
                    crashes = [t for t in crashes if now - t < self.restart_window_s] + [now]
                    if len(crashes) > self.max_restarts:
                        self._say(f"l'engine a planté {len(crashes)} fois en {self.restart_window_s:.0f} s : abandon.")
                        self._alert(self._engine_crash_message(len(crashes), code))   # revue S3-04 : fenêtre
                        return self._finish(core, engine, 1)
                    self._say(f"l'engine a planté (code {code}) : relance {len(crashes)}/{self.max_restarts}, "
                             "la séance passe en pause si l'engine reste absent plus de 2 s.")
                    if self.restart_delay_s > 0:
                        time.sleep(self.restart_delay_s)
                    self._refresh_engine_cmd()
                    engine = self._start_engine()
                    self.restarts += 1
        finally:
            for p in (engine, core):
                if p is not None and p.poll() is None:   # filet de sécurité : jamais d'orphelin
                    p.kill()
                    p.wait()
            self._join_readers()
            if self._log is not None:
                with self._log_lock:
                    self._log.close()
                    self._log = None
            for s, h in previous.items():
                signal.signal(s, h)

    def _engine_crash_message(self, n: int, code: int) -> str:
        """Texte de la fenêtre après des plantages répétés de l'engine (revue S3-04), cause reconnue au journal."""
        head = (f"L'affichage d'OpenRide (Godot) a planté {n} fois en {self.restart_window_s / 60:.0f} min "
                f"(dernier code {code}) : arrêt.")
        busy = ENGINE_PORT_BUSY_RE.search(self._log_text())
        if busy:
            return f"{head}\n\n{MSG_ENGINE_PORT_BUSY.format(port=busy.group(1))}"
        return (f"{head}\n\nCauses fréquentes : pilote graphique en défaut ou mis à jour sans redémarrage, "
                "ou réglage d'affichage trop lourd pour la carte. Redémarrez le PC puis relancez OpenRide ; "
                "si le défaut revient, joignez le journal ci-dessous (ou un fichier de diagnostic).")

    def _core_survives_startup(self, core: subprocess.Popen) -> bool:
        deadline = self.clock() + self.startup_grace_s
        while self.clock() < deadline and core.poll() is None and self._stop_signal is None:
            time.sleep(self.poll_s)
        return core.poll() is None

    def _trainer_refused(self) -> bool:
        """Lit au plus une fois par seconde la suite du journal : refus du contrôle FTMS ?"""
        if self._log is None:
            return False
        now = time.monotonic()
        if now < self._next_log_scan:
            return False
        self._next_log_scan = now + 1.0
        return bool(TRAINER_REFUSED_RE.search(self._log_text(new_only=True)))

    def _finish(self, core: subprocess.Popen, engine: subprocess.Popen | None, code: int) -> int:
        self._stop_engine(engine)
        self._stop_core(core)
        if self._log is not None:
            self._log.flush()
        self._say(f"arrêté. Journal complet : {self.log_path}")
        self._print_log_tail(15, only_alerts=True)
        return code

    def _print_log_tail(self, n: int, only_alerts: bool) -> None:
        if not self.echo():   # sans terminal, le journal suffit : rien en double
            return
        try:
            lines = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return
        if only_alerts:
            lines = [ln for ln in lines if re.search(r"WARNING|ERROR", ln)]
            if lines:
                print("--- Avertissements ---")
        for ln in lines[-n:]:
            print(ln)


# --- ligne de commande -------------------------------------------------------------------

def _without_options(cmd: list[str], names: tuple[str, ...]) -> list[str]:
    """`cmd` sans les options `names` (`--nom V` et `--nom=V`)."""
    out: list[str] = []
    skip = False
    for a in cmd:
        if skip:
            skip = False
            continue
        if a in names:
            skip = True
            continue
        if a.split("=", 1)[0] in names:
            continue
        out.append(a)
    return out


def with_profile(cmd: list[str], profile_id: str) -> list[str]:
    """`cmd` avec `--profil profile_id` à la place de tout `--profil` donné (série MJ)."""
    return [*_without_options(cmd, ("--profil",)), "--profil", profile_id]


def sim_core_cmd(core_cmd: list[str]) -> list[str]:
    """Commande du core en session simulée : matériel simulé et profil d'essai (`SIM_CORE_ARGS`)."""
    return [*_without_options(core_cmd, SIM_OPTIONS), *SIM_CORE_ARGS]


def extract_launcher_args(args: list[str]) -> tuple[list[str], bool, bool, float]:
    """Extrait les arguments propres au lanceur (--no-compile, --compile-only, --compile-timeout)."""
    core_args: list[str] = []
    no_compile = False
    compile_only = False
    compile_timeout = 300.0
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--no-compile":
            no_compile = True
            i += 1
        elif a == "--compile-only":
            compile_only = True
            i += 1
        elif a == "--compile-timeout":
            if i + 1 >= len(args):
                raise ValueError("--compile-timeout requiert une valeur en secondes")
            compile_timeout = float(args[i + 1])
            i += 2
        elif a.startswith("--compile-timeout="):
            compile_timeout = float(a.split("=", 1)[1])
            i += 1
        else:
            core_args.append(a)
            i += 1
    return core_args, no_compile, compile_only, compile_timeout


def _option_arg(args: list[str], name: str) -> str | None:
    """Valeur de l'option `name` (`--nom V` ou `--nom=V`) dans les arguments du core, ou None."""
    for i, a in enumerate(args):
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
        if a == name and i + 1 < len(args):
            return args[i + 1]
    return None


THEMES_DIR = Path.home() / "OpenRide" / "Themes"
THEME_USE_FILE = ".utilisation.json"   # lu par openride_compiler.theme_packs (bibliothèque des thèmes, lot U15)


def record_theme_use(themes_dir: Path, theme: str, when: datetime | None = None) -> None:
    """Date de dernière utilisation du thème choisi (`{nom: date ISO}`), pour que `theme-install` retire d'abord
    les packs oubliés. Le thème intégré n'est pas daté (jamais retiré) ; fichier illisible : recommencé ;
    erreur d'écriture : ignorée (la séance démarre quand même)."""
    if theme == "default" or not (themes_dir / theme).is_dir():
        return
    path = themes_dir / THEME_USE_FILE
    try:
        uses = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):   # absent ou illisible : recommencé
        uses = {}
    if not isinstance(uses, dict):
        uses = {}
    uses[theme] = (when or datetime.now()).isoformat(timespec="seconds")
    tmp = path.with_name(path.name + ".tmp")   # même dossier : remplacement atomique
    try:
        tmp.write_text(json.dumps(uses, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def _config_arg(args: list[str]) -> Path | None:
    value = _option_arg(args, "--config")
    return Path(value) if value is not None else None


def worldgen_command(env: dict[str, str] | None = None) -> list[str]:
    """Commande du générateur du monde ouvert (lot W9) : `OPENRIDE_WORLDGEN`, sinon le paquet du compilateur
    lancé par le même Python que le core (installé dans le même environnement, `scripts/install.sh`)."""
    env = os.environ if env is None else env
    if env.get("OPENRIDE_WORLDGEN"):
        return shlex.split(env["OPENRIDE_WORLDGEN"])
    return [sys.executable, "-m", "openride_compiler.worldgen.process"]


def worldmenu_command(env: dict[str, str] | None = None) -> list[str]:
    """Requêtes du menu du monde ouvert (lot W11) : `OPENRIDE_WORLDMENU`, sinon `menu_query` du compilateur."""
    env = os.environ if env is None else env
    if env.get("OPENRIDE_WORLDMENU"):
        return shlex.split(env["OPENRIDE_WORLDMENU"])
    return [sys.executable, "-m", "openride_compiler.worldgen.menu_query"]


def local_wind_reader(config_path: Path | None, ctx, routes_root: Path | None = None,
                      cache_path: Path | None = None) -> Callable[[], str | None]:
    """Lecture du vent du jour pour le superviseur (lot P33) : relit `[wind] mode` (fichier de la machine et
    profil choisi au menu, lot MJ7) et ne touche au réseau qu'en mode `local`."""
    from . import config as config_mod
    from . import local_weather, profiles

    def read() -> str | None:
        current = ctx
        wanted = profiles.read_active()
        if wanted is not None and wanted not in (ctx.id, profiles.TRIAL_ID):
            try:
                current = profiles.ProfileContext.for_id(wanted)
            except profiles.ProfileContextError:
                pass
        profile_file = current.root / profiles.FILE_NAME if current.id is not None else None
        if config_mod.load(config_path, profile_file).wind.mode != "local":
            return None
        return local_weather.refresh(routes_root or config_mod.ROUTES_DIR, cache_path)

    return read


def build_supervisor(core_args: list[str], env: dict[str, str] | None = None) -> Supervisor:
    """Construit le superviseur réel ; lève `ConfigError` ou `FileNotFoundError` avec un message lisible."""
    from . import config as config_mod
    from . import profiles

    env = os.environ if env is None else env
    raw_args = list(core_args) if core_args else list(DEFAULT_CORE_ARGS)
    clean_core_args, no_compile, compile_only, compile_timeout = extract_launcher_args(raw_args)
    clean_core_args = clean_core_args or list(DEFAULT_CORE_ARGS)
    config_path = _config_arg(clean_core_args)
    # Profil de joueur (série MJ, lot MJ1) : `--profil` passe au core ; reprise et FIT dans son dossier.
    # Activé avant la lecture de la configuration : ses réglages (caméra…) sont dans son `profil.toml` (MJ4).
    profile_id = _option_arg(clean_core_args, "--profil")
    ctx = profiles.resolve(profile_id, env) or profiles.ProfileContext.legacy()   # ProfileContextError si refusé
    profiles.activate(ctx)
    profile_args = ["--profil", ctx.id] if ctx.id is not None else []
    cfg = config_mod.load(config_path)   # ConfigError si invalide

    godot = Path(env.get("GODOT") or cfg.engine.godot or DEFAULT_GODOT).expanduser()
    if not (godot.is_file() and os.access(godot, os.X_OK)):
        raise FileNotFoundError(f"Godot introuvable : {godot} (relancer scripts/install.sh, ou [engine] godot "
                                "dans ~/OpenRide/config.toml, ou GODOT=/chemin/vers/godot)")
    engine_dir = Path(env.get("OPENRIDE_ENGINE") or DEFAULT_ENGINE_DIR).expanduser()
    if not (engine_dir / "project.godot").is_file():
        raise FileNotFoundError(f"projet Godot introuvable : {engine_dir} (définir OPENRIDE_ENGINE)")

    def engine_cmd_for(cfg) -> list[str]:
        return [
            str(godot),
            "--path",
            str(engine_dir),
            *shlex.split(env.get("GODOT_ARGS", "")),
            "--",
            f"--ipc-state-port={cfg.ipc.port_state}",
            f"--ipc-cmd-port={cfg.ipc.port_commands}",
            f"--quality={cfg.render.quality}",
            f"--theme={cfg.render.theme}",
            f"--texture-level={cfg.render.texture_level}",
            f"--visual-grade={cfg.render.visual_grade_scale}",
            f"--camera={cfg.render.camera}",
            f"--gravel={cfg.gravel.mode}",
            f"--biome={cfg.render.biome}",
            f"--living={'on' if cfg.render.living else 'off'}",
            f"--load-guard={'on' if cfg.render.load_guard else 'off'}",
            f"--display={env.get('OPENRIDE_DISPLAY') or cfg.render.display}",
            *([f"--perf-probe={env['OPENRIDE_PERF_PROBE']}"] if env.get("OPENRIDE_PERF_PROBE") else []),
        ]

    def engine_cmd_reader() -> list[str]:
        # Profil choisi au menu depuis le lancement (comme le core relancé, lot MJ7) ; profil d'essai jamais suivi.
        current = ctx
        wanted = profiles.read_active()
        if wanted is not None and wanted not in (ctx.id, profiles.TRIAL_ID):
            try:
                current = profiles.ProfileContext.for_id(wanted)
            except profiles.ProfileContextError:
                pass
        profile_file = current.root / profiles.FILE_NAME if current.id is not None else None
        return engine_cmd_for(config_mod.load(config_path, profile_file))   # ConfigError : gardé par le lanceur

    core = [sys.executable, "-m", "openride_core"]
    config_args = ["--config", str(config_path)] if config_path else []
    return Supervisor(
        core_cmd=[*core, "run", *clean_core_args],
        engine_cmd=engine_cmd_for(cfg),
        engine_cmd_reader=engine_cmd_reader,
        release_cmd=[*core, "release-trainer", *config_args],
        recover_cmd=[*core, "recover", *profile_args],
        journal_dir=ctx.journal_dir,
        sim_journal_dir=profiles.ProfileContext.for_id(SIM_PROFILE).journal_dir,
        log_path=Path(env["OPENRIDE_LOG"]).expanduser() if env.get("OPENRIDE_LOG") else DEFAULT_LOG,
        rotation=None if env.get("OPENRIDE_LOG") else LogRotation(),
        compile_enabled=not no_compile,
        compile_only=compile_only,
        compile_timeout_s=compile_timeout,
        theme_name=cfg.render.theme,
        themes_dir=THEMES_DIR,
        active_profile_path=profiles.active_file(),
        local_wind=local_wind_reader(config_path, ctx),
    )


def release_trainer_from_desktop(args: list[str], notify: Callable[[str, bool], None]) -> int:
    """Entrée de bureau « Libérer le trainer » : `openride-core release-trainer`, résultat notifié."""
    config_path = _config_arg(args)
    cmd = [sys.executable, "-m", "openride_core", "release-trainer",
           *(["--config", str(config_path)] if config_path else [])]
    try:
        code = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120).returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        notify(f"Trainer non libéré : {exc}", True)
        return 1
    if code == 0:
        notify("Trainer libéré : une autre application peut s'y connecter.", False)
    else:
        notify("Trainer non libéré : allumez-le, approchez-le du PC et réessayez.", True)
    return 0 if code == 0 else 1


def main(argv: list[str] | None = None, message: Callable[[str, bool], None] | None = None,
         ask: Callable[[str], bool] | None = None) -> int:
    """`openride` ; `message(texte, erreur)` affiche une fenêtre (défaut : sans terminal seulement) ;
    `ask(question)` pose une question oui ou non (fenêtre, ou terminal quand il y en a un)."""
    from . import config as config_mod
    from . import config_repair
    from .config import ConfigError

    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if args and args[0] == "--version":
        print(f"openride {__version__}")
        return 0
    if message is None:
        message = (lambda text, error: None) if _default_echo() else desktop_message
    if ask is None:
        ask = terminal_question if _default_echo() else desktop_question
    if "--release-trainer" in args:
        args.remove("--release-trainer")
        return release_trainer_from_desktop(args, message)

    def fail(text: str) -> int:
        print(f"openride : {text}", file=sys.stderr)
        message(f"OpenRide ne peut pas démarrer : {text}", True)
        return 1

    if update_in_progress():
        return fail("une mise à jour est en cours. Relancez OpenRide quand elle sera terminée.")
    first_run = False
    if _config_arg(args) is None:
        try:
            first_run = ensure_first_run()
        except OSError as exc:
            return fail(f"création de ~/OpenRide impossible : {exc}")
        warning = migrate_profiles()
        if warning:
            print(f"openride : {warning}", file=sys.stderr)
            message(warning, True)
        migrate_settings()
    check_profiles(message, ask)
    for _ in range(config_repair.MAX_REPAIRS + 1):
        try:
            sup = build_supervisor(args)
            break
        except ConfigError as exc:
            # Lot O34 : valeur invalide remise par défaut (ou fichier illisible remis à neuf) sur accord.
            config_path = _config_arg(args) or config_mod.DEFAULT_CONFIG_PATH
            fix = config_repair.proposal(exc, Path(config_path).expanduser(), config_mod.active_profile_file(),
                                         CONFIG_TEMPLATE)
            if fix is None or not ask(fix.question):
                return fail(f"configuration invalide : {exc}")
            try:
                print(f"openride : {fix.apply()}", flush=True)
            except OSError as err:
                return fail(f"configuration invalide : {exc} (réparation impossible : {err})")
        except ValueError as exc:
            from .profiles import FILE_NAME, ProfileContextError

            if isinstance(exc, ProfileContextError) and FILE_NAME in str(exc):
                return fail(f"{exc}. Le profil n'est remplacé par aucun autre : relance OpenRide et accepte la "
                            "réparation (l'ancien fichier est gardé), ou corrige ce fichier.")
            return fail(str(exc))
        except FileNotFoundError as exc:
            return fail(str(exc))
    else:
        return fail("configuration invalide : trop de valeurs à réparer, voir ~/OpenRide/config.toml")
    sup.alert = lambda text: message(text, True)
    if first_run:
        sup.core_cmd.append("--first-run")
        message(FIRST_RUN_INFO, False)
    return sup.run()


if __name__ == "__main__":
    raise SystemExit(main())
