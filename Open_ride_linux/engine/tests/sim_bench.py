#!/usr/bin/env python3
"""Banc d'essai simulé : vrai core sur Bluetooth simulé, vrai engine, captures et rapport.

Usage :
    sim_bench.py --godot CHEMIN [--scenario NOM|FICHIER.json]... [--world demo|demo_long|circuit|village|osm|pont|tunnel|DOSSIER.world]
                 [--workout erg_court|FICHIER.zwo] [--duration S] [--every S] [--difficulty PCT]
                 [--size 1280x720] [--quality low] [--native] [--display windowed|borderless|fullscreen] [--camera subjective|follow_near|follow_far|side] [--camera-height M]
                 [--culling on|off] [--forest on|off] [--crowd climbs|all] [--load-guard on|off] [--probe] [--speed-kmh V] [--biome ID] [--at-m M1,M2…] [--out DOSSIER] [--list]

Pour chaque scénario, le banc lance `openride-core run --trainer sim --input sim --hr sim
--sim-scenario … --autostart` (vrais pilotes FTMS, Click et ceinture devant les appareils
simulés de `ble_sim.py`) puis la vraie scène Godot (`main.tscn`, `--test-mode`), sous Xvfb
(Vulkan logiciel, Forward+ comme le jeu : rendu_jeu.py) ou, avec `--native`, dans une fenêtre sur l'écran réel pour regarder l'essai.
Le core et l'engine ont un HOME temporaire et des ports UDP libres : rien n'est écrit dans le
vrai dossier personnel.

Pendant la séance, le banc demande à l'engine une capture toutes les `--every` secondes et
juste après chaque événement du scénario (coupure, appui, silence…), avec le texte du HUD et
du bandeau. À la fin : `end_session`, arrêt propre du core, `log_report` sur le journal du
core, `openride-core summary` sur la séance, puis `rapport.html` : vérifications, courbes de la
séance (altitude, puissance et cible, fréquence cardiaque, pente envoyée, braquet) avec les
événements, et planche des captures.

Avec `--probe`, l'engine écrit chaque seconde ses mesures de rendu et `perf_probe.py` relève nvidia-smi
et le CPU des processus : rapport dans `<scénario>/sonde/` (lot X13). Le scénario `endurance` (lot X16)
roule une heure, relance le parcours à chaque fin et vérifie images/s, saccades et croissance de la mémoire.
`--display` (avec `--native`) choisit le mode d'affichage de l'engine (`display_mode.gd`) : fenêtre de
`--size` par défaut, `borderless` ou `fullscreen` à la définition native de l'écran, pour comparer les modes
avec la sonde. `--culling on` active le tri de ce que la caméra ne voit pas (lot S1, coupé par défaut faute de gain
mesuré) : scénario `rendu_invisible`, à comparer avec `--culling off` (défaut). `--load-guard on` laisse le garde-fou
de charge couper des effets quand le GPU sature (lot Y6) ; coupé par défaut pour mesurer les préréglages tels quels.
`--forest off` coupe les forêts lointaines en imposteurs (lot Y5, actives par défaut comme dans le jeu) : banc avant/après.

Scénarios : ceux du core (`sim_scenarios.SCENARIOS`), ceux du banc (`sim_bench_scenarios/*.json`,
qui peuvent fixer `world`, `biome` (lot U17), `workout`, `duration_s` et `difficulty_pct` dans une section
`bench`), ou un fichier JSON au format de `docs/SIMULATION_BLE.md`. `--list` les énumère.
Décor vivant (lot P30) : chaque capture relève les objets affichés par sorte et les sons du décor démarrés
(`decor` de la ligne `screenshot`) ; le rapport les trace et `decor.csv` les garde. La section `bench` peut
demander `decor_expect` (sortes vues au moins une fois, ex. `["birds", "animals"]`) et `sounds_expect`
(groupes de sons dont un au moins doit démarrer, ex. `[["raptor_cry", "crow_caw"]]`).
Appuis et attentes (lot X33, `sim_bench_inputs.py`) : section `inputs` (touche du clavier par le message de test
`key`, ou bouton du Click simulé par le chemin Bluetooth complet), chacun avec son effet attendu au journal de
séance (biais et cible ERG, bloc, pause et reprise) et une capture juste après ; `bench.expect` (lignes du
journal de séance, motifs des journaux du core et de l'engine, éléments du HUD, fichiers du HOME), chaque
attente avec son renvoi à l'étape de la recette ; `bench.powerups` (contenu de `~/OpenRide/powerups.toml`,
ex. arches rapprochées), `bench.grandprix` (contenu de `~/OpenRide/grandprix.toml`, ex. objets du lot GP4 seuls,
scénario `grand_prix_gp4`) et `bench.bot_profiles` (`--bot-profile` du core). Série DS : `bench.mode` (ou `--mode`) donne
le mode de la séance (`start.mode`, ex. `survivor`, scénario `dernier_survivant`) et `bench.config` des sections
ajoutées à config.toml (ex. `{"survivor": {"opponents": 2}}`). Lot AS6 : scénario `circulation_proche`
(`[ride] traffic_bench_s`, passages forcés d'un tracteur lent puis d'un camion qui double) et `bench.vehicle_draft_expect`
(abri derrière un véhicule reçu au journal de séance), pour mesurer le coût des véhicules proches.

Fiabilité (lot X35) : les captures périodiques commencent après le chargement du parcours (`route_loaded`
puis SETTLE_S) et une capture sans réponse est redemandée une fois ; seules les captures demandées après le
chargement comptent dans la vérification « captures de l'engine ». L'engine met à part, dans la sonde, les
images d'une capture (pic de lecture et d'écriture du PNG). Avant de construire le monde `village` ou `osm`,
le banc vérifie que le compilateur installé connaît chaque couche demandée. `--speed-kmh` (ou `speed_kmh`
dans la section `bench`) fait tenir cette vitesse au trainer simulé, difficulté 100 % (pente reçue = pente
du parcours), avec la vérification « vitesse médiane à ± 10 % ».

Code de sortie : 0 si toutes les vérifications passent, 1 sinon, 2 si Godot ou xvfb-run manque, ou si le
compilateur installé ne connaît pas une couche du monde demandé.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

TESTS_DIR = Path(__file__).resolve().parent
ENGINE_DIR = TESTS_DIR.parent
REPO = ENGINE_DIR.parent
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(REPO / "core" / "src"))

from e2e_check import Proc, free_udp_ports, now, send_cmd, snapshot_home  # noqa: E402
import bancs_processus  # noqa: E402
import perf_probe  # noqa: E402
import quality_guard  # noqa: E402
import rendu_jeu  # noqa: E402
import sim_bench_inputs as inputs_mod  # noqa: E402
from openride_core import sim_scenarios  # noqa: E402
from openride_core.config import CHOICES as CONFIG_CHOICES  # noqa: E402
from openride_core.tools.guide import Guide  # noqa: E402

BENCH_SCENARIOS_DIR = TESTS_DIR / "sim_bench_scenarios"
# Sortes du décor vivant relevées à chaque capture (living_decor.gd `test_info`, lot P30) : clé -> libellé, couleur.
DECOR_KINDS = {"birds": ("oiseaux", "#2980b9"), "animals": ("animaux", "#8e5a2b"), "vehicles": ("véhicules", "#c0392b"),
               "distant_vehicles": ("véhicules lointains", "#e67e22"), "cyclists": ("cyclistes", "#27ae60"),
               "aircraft": ("ciel", "#8e44ad"), "boats": ("bateaux", "#16a085")}
CMD_ID_BASE = 20_000
SETTLE_S = 5.0          # après route_loaded : premières tuiles et premier décor avant la première capture
PREP_TIMEOUT_S = 300.0   # préparation des graphismes au premier lancement (lot PG1) : 49 doublures, ~25 s sur la GTX 1060
SHOT_TIMEOUT_S = 5.0    # attente de la réponse d'une capture, une fois redemandée
SPEED_TOLERANCE = 0.10  # vitesse imposée : médiane à ± 10 %
LATENCY_MIN_PRESSES = 10   # lot X7 : appuis du Click appariés de bout en bout
LATENCY_P95_MS = 150.0     # notification → image affichée, p95 (strict en fenêtre réelle)
SPEED_WARMUP_S = 20.0   # départ arrêté : hors médiane de la vitesse
# Vitesse imposée sur un parcours vallonné (monde ouvert, ± 13 %) : le cycliste simulé ne freine pas. En descente
# et à l'abri d'un cycliste du décor il va plus vite que la vitesse imposée, puis il garde cet élan longtemps
# (constante de temps de l'ordre de 25 s sur le plat). Ces échantillons-là ne disent rien de la vitesse tenue.
SPEED_DESCENT_PCT = 0.0     # pente envoyée sous ce seuil : descente, hors médiane
SPEED_DRAFT_MAX = 0.02      # abri au-delà : hors médiane
SPEED_COAST_S = 15.0        # élan gardé après une descente ou un abri : hors médiane
SPEED_MIN_SAMPLES = 30      # en dessous : médiane sur tout le parcours, avec la mention
SPEED_DROPPED_ACTIONS = ("press", "rider")   # vitesse imposée : actions du scénario retirées (braquet neutre)
GRADE_GAP_MAX = 0.5         # vitesse imposée : écart médian toléré entre pente envoyée et pente du parcours (points)
RELAUNCH_CMD_ID_BASE = 10_000   # relances de l'essai d'endurance, sous end_session
# Changement d'état de la séance au journal du core (« Séance : RUNNING -> FINISHED ») : l'état lu est le
# NOUVEL état, après la flèche, jamais le premier mot de la ligne.
SESSION_TRANSITION = re.compile(r"Séance : \S+ -> (\w+)")
# Lot S1 : apparitions ignorées pendant le premier chargement (m de route).
POP_WARMUP_M = 100.0
GODOT_ISSUE = re.compile(r"SCRIPT ERROR|ERROR:|WARNING:")
# Mêmes tolérances que visual_check.py (avertissements connus du mode test et de Xvfb).
GODOT_TOLERATED = re.compile(
    r"ObjectDB instances (were )?leaked|resources still in use at exit|[Mm]esh.*(null|nul)|V-Sync|set_use_vsync|"
    r"XOpenIM failed|XCreateIC couldn't create")   # méthode de saisie X du bureau, hors OpenRide
# Lignes du journal du core gardées pour la frise des événements.
CORE_EVENT = re.compile(r"Reconnexion|reconnect|perdu|coupé|déconnect|connecté|renvoi|refus|ERROR|"
                        r"PAUSED|RUNNING|FINISHED|silence|plus de données|ceinture|Click|contrôle", re.I)
ERG_SHORT_ZWO = """<workout_file>
  <author>OpenRide</author><name>ERG court (banc simulé)</name>
  <description>Échauffement, trois répétitions et retour au calme : 5 min 30.</description>
  <sportType>bike</sportType>
  <workout>
    <Warmup Duration="60" PowerLow="0.50" PowerHigh="0.70"/>
    <IntervalsT Repeat="3" OnDuration="60" OffDuration="30" OnPower="1.05" OffPower="0.55"/>
    <SteadyState Duration="30" Power="0.80"/>
    <Cooldown Duration="30" PowerLow="0.60" PowerHigh="0.40"/>
  </workout>
</workout_file>
"""


# Caches de shaders (lot PI1) : le HOME temporaire du banc les vidait à chaque passage, et chaque banc mesurait un
# premier lancement (banc rPI1 : ~25 s de compilation de shaders au chargement, en low, medium et high). « chaud » :
# caches de Godot (shaders, pipelines Vulkan) et du pilote gardés d'un passage à l'autre dans un dossier du banc,
# comme le jeu au quotidien ; « froid » : vides, comme un premier lancement après une installation.
SHADER_CACHE_LINKS = (
    (".local/share/godot/app_userdata/OpenRide Engine/shader_cache", "godot_shader_cache"),
    (".local/share/godot/app_userdata/OpenRide Engine/vulkan", "godot_vulkan"),
    (".cache/nvidia", "nvidia"),
    (".cache/mesa_shader_cache", "mesa"),
    (".cache/mesa_shader_cache_db", "mesa_db"),
)
SHADER_CACHE_DIR = Path.home() / ".cache" / "openride-bench" / "shaders"


def link_shader_caches(home: Path, mode: str, root: Path) -> list[Path]:
    """Mode « chaud » : liens du HOME temporaire `home` vers les caches gardés dans `root` (créés au besoin) ;
    « froid » : rien (caches vides). Renvoie les liens posés. Lot BF1, pour savoir quelle étape coûte à froid :
    « froid-pilote » garde seulement le cache de Godot (shaders déjà traduits en SPIR-V, celui qu'un export pourrait
    livrer) et vide ceux du pilote et des pipelines Vulkan ; « froid-godot » fait l'inverse."""
    if mode == "froid":
        return []
    keep = {"chaud": None, "froid-pilote": {"godot_shader_cache"},
            "froid-godot": {"godot_vulkan", "nvidia", "mesa", "mesa_db"}}[mode]
    out = []
    for rel, name in SHADER_CACHE_LINKS:
        if keep is not None and name not in keep:
            continue
        target = root / name
        target.mkdir(parents=True, exist_ok=True)
        link = home / rel
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=True)
        out.append(link)
    return out


def caches_empty(mode: str, root: Path) -> bool:
    """Vrai si les caches que le mode `mode` garde (tous en « chaud ») n'ont encore aucun fichier : ce passage
    compilera tout, comme un premier lancement (lot BF1)."""
    keep = {"chaud": None, "froid-pilote": {"godot_shader_cache"},
            "froid-godot": {"godot_vulkan", "nvidia", "mesa", "mesa_db"}}.get(mode, set())
    names = [name for _, name in SHADER_CACHE_LINKS if keep is None or name in keep]
    return not any(p.is_file() for name in names if (root / name).is_dir() for p in (root / name).rglob("*"))


class BenchProc(Proc):
    """Comme Proc, sans erreur si le processus écrit encore après la fermeture de son journal."""

    def _read(self) -> None:
        try:
            super()._read()
        except ValueError:
            pass


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[bool | None, str, str]] = []

    def check(self, ok: bool | None, label: str, measure: str) -> bool:
        """ok None : mesure donnée à titre indicatif (INFO), jamais comptée comme un échec."""
        print(f"[{'INFO' if ok is None else 'OK' if ok else 'ÉCHEC'}] {label} : {measure}", flush=True)
        self.rows.append((ok, label, measure))
        return ok is not False

    @property
    def failed(self) -> int:
        return sum(ok is False for ok, _, _ in self.rows)


# --- scénarios ---------------------------------------------------------------------------------

def session_end_verdict(lines: list[tuple[float, str]], t_end: float,
                        rel: Any = lambda t: t) -> tuple[bool, str]:
    """Fin de séance d'après les changements d'état du core : réussie si le dernier état est FINISHED (ou
    ERROR), que FINISHED soit venu de `end_session` (envoyé à `t_end`) ou avant, quand le parcours finit
    avant la durée demandée. `rel` convertit un instant en secondes depuis le début du banc."""
    states = [(t, m.group(1)) for t, line in lines if (m := SESSION_TRANSITION.search(line))]
    if not states:
        return False, "aucun changement d'état de la séance lu"
    t, last = states[-1]
    if last == "FINISHED":
        return True, ("FINISHED après end_session" if t >= t_end
                      else f"FINISHED avant end_session (parcours fini à {rel(t):.1f} s)")
    if last == "ERROR":
        return True, "ERROR"
    return False, f"dernier état lu : {last}"


def bench_scenarios() -> dict[str, Path]:
    return {p.stem: p for p in sorted(BENCH_SCENARIOS_DIR.glob("*.json"))}


def resolve_scenario(name: str) -> tuple[str, dict[str, Any], dict[str, Any], str]:
    """(nom, scénario BLE, réglages du banc, argument --sim-scenario) d'un nom ou d'un fichier."""
    bench = bench_scenarios()
    if name in sim_scenarios.SCENARIOS:
        return name, sim_scenarios.load_scenario(name), {}, name
    path = bench.get(name) or Path(name)
    if not path.is_file():
        raise SystemExit(f"scénario inconnu : {name} (--list pour la liste)")
    doc = json.loads(path.read_text(encoding="utf-8"))
    settings = doc.pop("bench", {}) or {}
    try:
        settings["inputs"] = inputs_mod.validate_inputs(doc.pop("inputs", []))
        settings["expect"] = inputs_mod.validate_expect(settings.get("expect", []))
    except inputs_mod.InputsError as exc:
        raise SystemExit(f"scénario {path.name} : {exc}") from None
    # Boutons du Click joués comme les autres appuis du scénario Bluetooth (événements `press`).
    doc["events"] = sorted(doc.get("events", []) + inputs_mod.click_events(settings["inputs"]),
                           key=lambda e: float(e.get("t", 0)))
    spec = sim_scenarios.validate(doc)
    return path.stem, spec, settings, ""


def list_scenarios() -> None:
    print("Scénarios du core :")
    for k, v in sim_scenarios.SCENARIOS.items():
        print(f"  {k:24s} {v.get('description', '')}")
    print("Scénarios du banc (engine/tests/sim_bench_scenarios/) :")
    for k, p in bench_scenarios().items():
        doc = json.loads(p.read_text(encoding="utf-8"))
        print(f"  {k:24s} {doc.get('description', '')}")


def scenario_duration(spec: dict[str, Any]) -> float:
    ts = [float(e.get("t", 0)) + float(e.get("seconds", 0) or 0) for e in spec.get("events", [])]
    return max(ts, default=0.0)


def toml_text(table: dict[str, Any]) -> str:
    """TOML d'une table à un niveau de sections (`bench.powerups` -> powerups.toml)."""
    def val(v: Any) -> str:
        return ("true" if v else "false") if isinstance(v, bool) else json.dumps(v)
    lines = [f"{k} = {val(v)}" for k, v in table.items() if not isinstance(v, dict)]
    for section, body in table.items():
        if isinstance(body, dict):
            lines += ["", f"[{section}]"] + [f"{k} = {val(v)}" for k, v in body.items()]
    return "\n".join(lines).strip() + "\n"


# --- parcours ----------------------------------------------------------------------------------

DEMO_LONG_NAME = "demo-long"
DEMO_LONG_M = 12_000.0
# Circuit des Prés (lot O38), boucle de 3 km du jeu de base : monde des bancs du Grand Prix des objets, qui se court
# sur une boucle seulement (lot GPL1) ; écrit par le générateur des démonstrations (`make_biome_world.py --circuit`).
CIRCUIT_NAME = "demo-circuit"
CIRCUIT_M = 3000.0   # longueur d'un tour (`openride_compiler.demo_biomes.CIRCUIT_M`, vérifiée par les tests du core)
LAP_JUMP_M = 500.0   # recul de `s` entre deux positions de la caméra (1/20 s) qui ne peut être qu'un tour bouclé


def prepare_world(kind: str, routes: Path, tmp: Path) -> str:
    """Écrit le parcours dans le dossier des parcours du core et renvoie son identifiant."""
    routes.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": str(REPO / "core" / "src")}
    if kind == "demo":
        subprocess.run([sys.executable, "-m", "openride_core.tools.fake_world", "--demo", "--recette", "--terrain",
                        "--out", str(routes)], check=True, env=env, stdout=subprocess.DEVNULL)
        return "demo"
    if kind == "demo_long":
        # Même générateur et même terrain que la démonstration, étiré à 12 km (lot DS8 : 11 arches à 1 km).
        subprocess.run([sys.executable, "-m", "openride_core.tools.fake_world", "--name", DEMO_LONG_NAME,
                        "--length", str(DEMO_LONG_M), "--terrain", "--out", str(routes)],
                       check=True, env=env, stdout=subprocess.DEVNULL)
        return DEMO_LONG_NAME
    if kind == "circuit":
        problem = compiler_problem(())
        if problem:
            print(f"ÉCHEC monde circuit : {problem}", file=sys.stderr)
            raise SystemExit(2)
        work = tmp / "world-circuit"
        subprocess.run([sys.executable, str(TESTS_DIR / "make_biome_world.py"), "--out", str(work), "--circuit",
                        "--name", CIRCUIT_NAME, "--title", "Circuit des Prés"], check=True, stdout=subprocess.DEVNULL)
        shutil.copytree(work / f"{CIRCUIT_NAME}.world", routes / f"{CIRCUIT_NAME}.world", dirs_exist_ok=True)
        return CIRCUIT_NAME
    if kind in ("village", "osm", "pont", "tunnel"):
        script = {"village": "make_sim_world.py", "osm": "make_osm_world.py", "pont": "make_bridge_world.py",
                  "tunnel": "make_tunnel_world.py"}[kind]
        problem = compiler_problem(world_layers(kind))
        if problem:
            print(f"ÉCHEC monde {kind} : {problem}", file=sys.stderr)
            raise SystemExit(2)
        work = tmp / f"world-{kind}"
        subprocess.run([sys.executable, str(TESTS_DIR / script), "--out", str(work)], check=True,
                       stdout=subprocess.DEVNULL)
        world = next(work.glob("*.world"))
        shutil.copytree(world, routes / world.name, dirs_exist_ok=True)
        return world.stem
    src = Path(kind).expanduser()
    if not (src / "manifest.json").is_file():
        # Code 2 (environnement) et non 1 : le banc n'a rien mesuré, la PR n'est pas en cause (27 novembre).
        print(f"ENVIRONNEMENT parcours introuvable : {kind} (demo, demo_long, circuit, village, osm, pont, tunnel "
              "ou dossier .world)", file=sys.stderr)
        raise SystemExit(2)
    shutil.copytree(src, routes / src.name, dirs_exist_ok=True)
    return src.stem


def world_layers(kind: str) -> tuple[str, ...]:
    """Couches que le script du monde `village`, `osm`, `pont` (lot EA4) ou `tunnel` (lot EA5) demande au compilateur."""
    import make_bridge_world
    import make_osm_world
    import make_sim_world
    import make_tunnel_world
    return ("route", "terrain") + {"village": make_sim_world.LAYERS, "osm": make_osm_world.LAYERS,
                                   "pont": make_bridge_world.LAYERS, "tunnel": make_tunnel_world.LAYERS}[kind]


def missing_layers(wanted: tuple[str, ...], known: tuple[str, ...]) -> list[str]:
    return [la for la in wanted if la not in known]


def compiler_problem(wanted: tuple[str, ...]) -> str:
    """Message d'arrêt si le compilateur installé manque ou ne connaît pas une couche ; vide sinon."""
    try:
        from openride_compiler import cli
    except ImportError as exc:
        return f"compilateur non installé ({exc}) : pip install -e compiler"
    missing = missing_layers(wanted, tuple(cli.LAYERS))
    if missing:
        return (f"compilateur installé trop ancien : couche(s) {', '.join(missing)} inconnue(s) ; "
                "réinstaller (`pip install -e compiler`)")
    return ""


# --- une séance --------------------------------------------------------------------------------

class Bench:
    def __init__(self, args: argparse.Namespace, name: str, spec: dict[str, Any], settings: dict[str, Any],
                 scenario_arg: str, out: Path) -> None:
        self.args = args
        self.name = name
        self.spec = spec
        self.scenario_arg = scenario_arg
        # --world donné explicitement l'emporte sur le monde du scénario (même scénario, autre parcours).
        # Refuser plutôt que deviner (27 novembre) : un --world vide (W=$(find …) qui ne trouve rien) n'est jamais
        # remplacé par le parcours du scénario ni par demo ; banc d'environnement invalide (code 2).
        if args.world is not None and not str(args.world).strip():
            print(f"ENVIRONNEMENT {name} : --world vide (monde introuvable avant le banc ?) : aucun parcours "
                  "par défaut, banc non lancé", file=sys.stderr)
            raise SystemExit(2)
        self.world = str(args.world or settings.get("world") or "demo")
        # Biome forcé (lot U17) : `--biome=` de l'engine, sur tout le parcours ; --biome l'emporte sur `bench.biome`.
        self.biome = str(getattr(args, "biome", None) or settings.get("biome") or "")
        self.workout = settings.get("workout", args.workout)
        self.difficulty = settings.get("difficulty_pct", args.difficulty)
        # Vitesse imposée (lot X35) : le cycliste simulé (stratégie `vitesse`) tient cette vitesse sur la pente reçue, qui n'est la
        # pente du parcours qu'à difficulté 100 %.
        self.speed_kmh = args.speed_kmh or settings.get("speed_kmh")
        if self.speed_kmh:
            if self.difficulty is not None and float(self.difficulty) != 100.0:
                raise SystemExit(f"{name} : vitesse imposée avec la difficulté {self.difficulty} % : la vitesse "
                                 "imposée demande la difficulté 100 % (pente reçue = pente du parcours)")
            self.difficulty = 100.0
            # Braquet neutre tenu (27 novembre, banc rDPS1 à 49 km/h pour 40, sur main aussi) : le cycliste simulé
            # règle ses watts sur la pente REÇUE, le jeu fait la vitesse sur la pente du PARCOURS ; les 30 appuis du
            # Click du scénario `demo` montaient le braquet de ~10 crans (+5 points reçus). Appuis du Click et
            # changements de watts du cycliste retirés : sans effet voulu sur une vitesse imposée.
            events = [ev for ev in spec.get("events", []) if ev.get("action") not in SPEED_DROPPED_ACTIONS]
            self.speed_dropped = len(spec.get("events", [])) - len(events)
            self.spec = {**spec, "events": events,
                         "rider": {"strategy": "vitesse", "speed_kmh": float(self.speed_kmh)}}
            self.scenario_arg = ""   # scénario modifié : écrit dans un fichier
        self.env_invalid: list[str] = []   # banc faussé par l'outil : code 2 (ENVIRONNEMENT), pas un échec de la PR
        self.ready_at = SETTLE_S     # temps relatif de la première capture comptée (après le chargement)
        self.duration = float(args.duration or settings.get("duration_s") or
                              min(max(scenario_duration(spec) + 15.0, 45.0), 600.0))
        self.every = float(args.every or settings.get("every_s") or 15.0)
        self.decor_expect = [str(k) for k in settings.get("decor_expect", [])]
        self.vehicle_draft_expect = bool(settings.get("vehicle_draft_expect"))   # lot AS6 : abri d'un véhicule reçu
        self.sounds_expect = [[str(k) for k in group] for group in settings.get("sounds_expect", [])]
        # Lot X33 : appuis joués (clavier ; ceux du Click sont déjà des événements du scénario), attentes,
        # valeurs des bonus et bots à profil.
        self.inputs: list[dict[str, Any]] = settings.get("inputs", [])
        self.expect: list[dict[str, Any]] = settings.get("expect", [])
        self.powerups: dict[str, Any] | None = settings.get("powerups")
        self.grandprix: dict[str, Any] | None = settings.get("grandprix")   # grandprix.toml (lot GP4)
        self.bot_profiles = [str(p) for p in settings.get("bot_profiles", [])]
        # Série DS : mode de la séance (`start.mode`, ex. survivor) et sections ajoutées à config.toml
        # (`bench.config`, ex. {"survivor": {"opponents": 2}}) ; --mode l'emporte sur `bench.mode`.
        self.mode = str(getattr(args, "mode", None) or settings.get("mode") or "")
        self.config: dict[str, Any] = settings.get("config", {}) or {}
        self.rows: list[dict[str, Any]] = []      # journal de séance entier (records, jeu, événements)
        self.home: Path | None = None
        # Lot S1 : captures tous les N mètres de route (même endroit d'un essai à l'autre) au lieu de toutes
        # les N secondes ; contrôles des tuiles (apparitions, jointures, trous) stricts si le scénario le demande.
        self.every_m = float(getattr(args, "every_m", None) or settings.get("every_m") or 0.0)
        # Lot O37 : captures à des distances choisies (`--at-m 200,5800`, ex. le panneau d'un sommet).
        self.end_after_marks = bool(getattr(args, "fin_apres_captures", False))
        self.at_m = sorted(float(v) for v in (getattr(args, "at_m", None) or settings.get("at_m") or []))
        # Première capture en distance (défaut : `every_m`) : décale la série, p. ex. juste avant chaque rangée de
        # boîtes du Grand Prix (lot GP7).
        self.first_m = float(settings.get("first_m") or self.every_m)
        self.strict_tiles = bool(settings.get("strict_tiles"))
        # Essai d'endurance (lot X16) : sonde de performance et vérifications de durée.
        self.endurance = bool(settings.get("endurance"))
        self.probe = bool(args.probe or self.endurance)
        self.laps = 0
        self._stop_relaunch = threading.Event()
        self.out = out
        self.report = Report()
        self.shots: list[dict[str, Any]] = []
        self.core_events: list[tuple[float, str]] = []
        self.banners: list[tuple[float, str]] = []
        self.summary_text = ""
        self.log_report_text = ""
        self.records: list[dict[str, Any]] = []
        self.t_core = 0.0
        self.t0_wall = 0.0
        self.sampler: perf_probe.SystemSampler | None = None
        self.probe_summary: dict[str, Any] | None = None
        self.applied_quality = ""   # qualité lue au journal de l'engine (lot X32), affichée au rapport

    # Temps relatif au « Core démarré » (même origine que les événements du scénario).
    def rel(self, t: float) -> float:
        return t - self.t_core

    def run(self) -> Report:
        a = self.args
        r = self.report
        self.out.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="openride-bench-"))
        home = tmp / "home"
        home.mkdir()
        self.home = home
        # Lot BF1 (banc PC du 26/11) : un passage « chaud » sur des caches encore vides (premier passage d'une PR,
        # cache séparé par PR) est un premier lancement : jugé à froid, et dit au journal.
        self.shaders_judged = a.shaders
        if a.shaders != "froid" and caches_empty(a.shaders, a.shader_cache_dir):
            self.shaders_judged = "froid"
            r.check(None, "caches de shaders", f"vides avant ce passage « {a.shaders} » : premier lancement, jugé à froid")
        link_shader_caches(home, a.shaders, a.shader_cache_dir)
        for name, table in (("powerups.toml", self.powerups), ("grandprix.toml", self.grandprix)):
            if table is not None:
                (home / "OpenRide").mkdir(exist_ok=True)
                (home / "OpenRide" / name).write_text(toml_text(table), encoding="utf-8")
        routes = home / ".local" / "share" / "openride" / "routes"
        route_id = prepare_world(self.world, routes, tmp)
        # Garde-fou 4 (27 novembre) : ce que le banc a réellement utilisé, en tête du journal et du rapport.
        self.provenance = provenance(self.world, route_id)
        r.check(None, "banc joué sur", provenance_text(self.provenance))
        state_port, cmd_port = free_udp_ports(2)
        cfg_lines = [f"[ipc]\nport_state = {state_port}\nport_commands = {cmd_port}\n"]
        # Le core renvoie [render] quality à l'engine au démarrage (réglages O4) : sans cette ligne, sa valeur
        # par défaut (low) remplaçait --quality et un banc « medium » mesurait du low.
        cfg_lines.append(render_section(a.quality, getattr(a, "seasons", None), getattr(a, "day_night", None),
                                        getattr(a, "month", None)))
        if self.difficulty is not None:
            cfg_lines.append(f"[trainer]\ndifficulty_pct = {float(self.difficulty)}\n")
        # Échauffement avant une course (lot EL1) : un banc mesure la course, pas les 10 min d'échauffement ;
        # `bench.config` {"depart": {"echauffement_min": N}} le remet.
        conf = {**self.config, "depart": {"echauffement_min": 0, **self.config.get("depart", {})}}
        cfg_lines.append(toml_text(conf))
        cfg = tmp / "config.toml"
        cfg.write_text("\n".join(cfg_lines), encoding="utf-8")
        argv = [sys.executable, "-m", "openride_core", "run", "--config", str(cfg), "--trainer", "sim",
                "--input", "sim", "--hr", "sim", "--autostart", "--route", route_id]
        for prof in self.bot_profiles:
            argv += ["--bot-profile", prof]
        if self.mode:
            argv += ["--mode", self.mode]
        if a.latence:
            argv.append("--latence")   # lignes [latence] du core et de l'engine (lot X7)
        if self.scenario_arg:
            argv += ["--sim-scenario", self.scenario_arg]
        else:
            scen = tmp / f"{self.name}.json"
            scen.write_text(json.dumps(self.spec), encoding="utf-8")
            argv += ["--sim-scenario", str(scen)]
        if self.workout:
            wdir = home / "OpenRide" / "Workouts"
            wdir.mkdir(parents=True)
            if self.workout == "erg_court":
                (wdir / "erg_court.zwo").write_text(ERG_SHORT_ZWO, encoding="utf-8")
                wid = "erg_court"
            else:
                src = Path(self.workout).expanduser()
                shutil.copy(src, wdir / src.name)
                wid = src.stem
            argv += ["--workout", wid]
        env = {**os.environ, "HOME": str(home), "PYTHONUNBUFFERED": "1",
               "PYTHONPATH": str(REPO / "core" / "src")}
        for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            env.pop(k, None)
        width, height = (int(v) for v in a.size.lower().split("x"))
        print(f"== {self.name} : parcours {route_id}, {self.duration:.0f} s"
              f"{', ERG ' + str(self.workout) if self.workout else ', SIM'}"
              f"{f', difficulté {self.difficulty} %' if self.difficulty is not None else ''} ==", flush=True)
        core = engine = None
        try:
            core = BenchProc("core", argv, env, self.out / "core.log")
            started = core.wait_for(r"Core démarré", 20.0)
            if not r.check(started is not None, "démarrage du core",
                           "« Core démarré » lu" if started else "pas de « Core démarré » en 20 s"):
                return r
            self.t_core = started[0]
            cmd = rendu_jeu.godot_cmd([a.godot, "--path", str(ENGINE_DIR), "--resolution", f"{width}x{height}",
                                       "--audio-driver", "Dummy"], a.native, width, height)
            if getattr(a, "gpu_profile", False):   # temps GPU par passe, dans engine.log
                cmd.append("--gpu-profile")
            cmd += ["--", f"--ipc-state-port={state_port}", f"--ipc-cmd-port={cmd_port}",
                    f"--routes-dir={routes}", "--test-mode", f"--quality={a.quality}",
                    f"--display={a.display}", f"--camera={a.camera}", f"--culling={a.culling}",
                    f"--forest={a.forest}", f"--load-guard={a.load_guard}", f"--crowd={a.crowd}",
                    "--graphics-prep=on"]   # lot PG1 : le banc mesure le jeu tel quel, préparation comprise
            if a.camera_height is not None:   # vue follow_far plus haute (lot Y5 : voir les forêts lointaines)
                cmd.append(f"--camera-height={a.camera_height:g}")
            if self.biome:
                cmd.append(f"--biome={self.biome}")
            if self.probe:   # sonde de performance (lot X13) : mesures de l'engine et du système chaque seconde
                cmd.append(f"--perf-probe={(self.out / 'moteur.csv').resolve()}")
                self.sampler = perf_probe.SystemSampler()
                self.sampler.start()
            engine = BenchProc("engine", [str(c) for c in cmd], env, self.out / "engine.log")
            ack = engine.wait_for(r"hello_ack reçu", 30.0)
            r.check(ack is not None, "engine relié au core",
                    f"hello_ack {self.rel(ack[0]):.1f} s après le démarrage du core" if ack else "pas de hello_ack en 30 s")
            if engine.matching(r"Préparation des graphismes : \d+ doublures"):
                # Lot PG1 : au premier lancement, le parcours attend la préparation des graphismes (une doublure par
                # image) ; ses 30 s comptent depuis la fin de la préparation, notée à part (banc r1097 du 26/11).
                prep = engine.wait_for(r"Préparation des graphismes (finie|interrompue)", PREP_TIMEOUT_S)
                r.check(None, "préparation des graphismes",
                        f"{prep[1].group(1)} à {self.rel(prep[0]):.1f} s" if prep
                        else f"pas finie en {PREP_TIMEOUT_S:.0f} s")
            loaded = engine.wait_for(rf"route_loaded id={re.escape(route_id)}", 30.0)
            r.check(loaded is not None, "parcours chargé par l'engine",
                    f"{route_id} à {self.rel(loaded[0]):.1f} s" if loaded else f"{route_id} non chargé en 30 s")
            self.ready_at = (self.rel(loaded[0]) if loaded else self.rel(now())) + SETTLE_S
            relauncher = None
            if self.endurance:   # parcours fini avant la durée voulue : on repart, comme « Rouler encore »
                relauncher = threading.Thread(target=self._relaunch_loop, args=(core, cmd_port, route_id),
                                              daemon=True)
                relauncher.start()
            presser = None
            if any("key" in x for x in self.inputs):
                presser = threading.Thread(target=self._key_loop, args=(engine, state_port), daemon=True)
                presser.start()
            self._capture_loop(engine, state_port)
            self._stop_relaunch.set()
            if presser is not None:
                presser.join(timeout=5.0)
            if relauncher is not None:
                relauncher.join(timeout=40.0)
                r.check(True, "tours du parcours", f"{self.laps + 1} (relances après la fin du parcours : {self.laps})")
            alive = engine.p.poll() is None
            r.check(alive, "engine vivant jusqu'à la fin",
                    f"{self.duration:.0f} s" if alive else f"code de sortie {engine.p.returncode}")
            t_end = now()
            self.end_unix = time.time()   # fin du roulage jugé par la sonde (fenêtre des à-coups, 27 novembre)
            send_cmd(cmd_port, CMD_ID_BASE, "end_session", {"save": True})
            core.wait_for(r"Séance : \S+ -> FINISHED", 10.0, after=t_end)
            time.sleep(1.0)
            self._shot(engine, state_port, "fin")
            time.sleep(1.5)
            self._collect(core, engine)
            ok, detail = session_end_verdict(core.lines, t_end, self.rel)
            r.check(ok, "fin de séance", detail)
        finally:
            for p in (engine,):
                if p is not None:
                    # xvfb-run ne transmet pas SIGTERM à Godot : Godot et Xvfb d'abord (revue vague 5, O3-05).
                    if p.p.poll() is None:
                        bancs_processus.arreter_descendants(p.p.pid)
                    p.stop(signal.SIGTERM, timeout=5.0)
            if self.sampler is not None:
                self.sampler.stop()
            rc = core.stop(signal.SIGINT, timeout=15.0) if core is not None else None
            if core is not None:
                r.check(rc == 0, "arrêt du core", f"code de sortie {rc}")
        self._after(home)
        if not a.keep:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print(f"Dossier temporaire gardé : {tmp}")
        return r

    def _shot(self, engine: Proc, port: int, tag: str) -> None:
        """Capture ; redemandée une fois sans réponse en SHOT_TIMEOUT_S. Les captures demandées avant la fin du
        chargement (`ready_at`) sont gardées mais marquées `early` : elles ne comptent pas dans la vérification."""
        idx = len(self.shots)
        path = (self.out / f"{idx:03d}_{tag}.png").resolve()
        t = now()
        msg = {"type": "_test", "action": "screenshot", "path": str(path), "tag": tag}
        import socket
        got = None
        tries = 0
        while got is None and tries < 2:
            tries += 1
            sent = now()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.sendto(json.dumps(msg).encode(), ("127.0.0.1", port))
            got = engine.wait_for(rf'\[test\] screenshot (\{{.*"tag":"{re.escape(tag)}".*\}})$', SHOT_TIMEOUT_S,
                                  after=sent)
        info: dict[str, Any] = {"tag": tag, "t": self.rel(t), "file": path.name, "ok": False,
                                "early": self.rel(t) < self.ready_at, "retried": tries > 1,
                                "delay_s": round(got[0] - t, 2) if got else None}
        if got:
            try:
                data = json.loads(got[1].group(1))
                info.update(ok=bool(data.get("ok")), fps=data.get("fps"), meshes=data.get("meshes"),
                            quality=data.get("quality"),
                            session_state=str(data.get("session_state", "")),   # lot NI1 : plus de ligne d'état à l'écran
                            draw_calls=data.get("draw_calls"),
                            decor={k: int(data.get("decor", {}).get(k, 0)) for k in DECOR_KINDS},
                            sounds=dict(data.get("decor", {}).get("sounds", {})),
                            contacts=data.get("decor", {}).get("contacts"),
                            last_contact=str(data.get("decor", {}).get("last_contact", "")),
                            widgets={k: v.get("text", "") for k, v in data.get("widgets", {}).items()
                                     if v.get("visible")})
            except ValueError:
                pass
        self.shots.append(info)

    def _capture_loop(self, engine: Proc, port: int) -> None:
        """Captures périodiques (au temps, ou tous les `every_m` mètres) et juste après chaque événement du
        scénario, jusqu'à la durée voulue."""
        plan: list[tuple[float, str]] = []
        t = max(3.0, self.ready_at)
        by_distance = self.every_m > 0.0 or bool(self.at_m)
        while t < self.duration and not by_distance:
            plan.append((t, f"t{int(t):03d}"))
            t += self.every
        for k, ev in enumerate(self.spec.get("events", [])):
            et = float(ev.get("t", 0))
            if et >= self.duration:
                continue
            label = f"{ev.get('device', 'trainer') if ev.get('action') != 'press' else 'click'}_{ev.get('action')}"
            plan.append((et + 2.0, f"ev{k}_{label}"))
            if ev.get("seconds") and et + float(ev["seconds"]) < self.duration:
                plan.append((et + float(ev["seconds"]) - 0.5, f"ev{k}_{label}_fin"))
        for k, x in enumerate(self.inputs):   # lot X33 : capture juste après chaque touche
            if "key" in x and float(x["t"]) < self.duration:
                plan.append((float(x["t"]) + inputs_mod.held_s(x) + 1.5, f"in{k}_{re.sub(r'[^A-Za-z0-9]', '', x['key'])}"))
        plan.sort()
        next_m = self.first_m if self.every_m > 0.0 else math.inf
        marks = list(self.at_m)
        cam_after = 0.0
        # Distance parcourue sur une boucle (lot GPL1, Grand Prix sur le Circuit des Prés) : `s` de la caméra
        # repart de 0 à chaque tour ; un saut en arrière de plus de LAP_JUMP_M ajoute le tour fini.
        last_s, lap_offset = 0.0, 0.0
        while True:
            t_rel = now() - self.t_core
            if t_rel >= self.duration:
                return
            if engine.p.poll() is not None:
                self.report.check(False, "engine vivant", f"engine arrêté à {self.rel(now()):.0f} s")
                return
            if plan and plan[0][0] <= t_rel:
                self._shot(engine, port, plan.pop(0)[1])
                continue
            if self.end_after_marks and self.at_m and not marks and not plan and self.every_m <= 0.0:
                return   # fin sur événement : toutes les captures demandées sont prises (4/12, pas de délai fixe)
            until = min(plan[0][0] if plan else self.duration, self.duration) - t_rel
            if not by_distance:
                time.sleep(max(0.0, until))
                continue
            # Position de la caméra lue au journal du mode test (« [test] cam s=… », 20 fois par seconde).
            got = engine.wait_for(r"\[test\] cam s=([0-9.]+)", min(0.2, max(until, 0.01)), after=cam_after)
            if got is None:
                continue
            cam_after = got[0] + 1e-6
            raw_s = float(got[1].group(1))
            if raw_s < last_s - LAP_JUMP_M:
                lap_offset += last_s - raw_s
            last_s = raw_s
            s_m = raw_s + lap_offset
            if s_m >= next_m and t_rel >= self.ready_at:   # pas de capture comptée pendant le chargement (X35)
                self._shot(engine, port, f"d{int(next_m):05d}")
                while next_m <= s_m:
                    next_m += self.every_m
            elif marks and s_m >= marks[0] and t_rel >= self.ready_at:
                self._shot(engine, port, f"m{int(marks[0]):05d}")
                while marks and marks[0] <= s_m:
                    marks.pop(0)

    def _key_loop(self, engine: Proc, port: int) -> None:
        """Lot X33 : touches de `inputs` envoyées à l'engine au temps voulu (message de test `key`)."""
        import socket
        for x in [x for x in self.inputs if "key" in x]:
            wait = float(x["t"]) - (now() - self.t_core)
            if wait > 0:
                time.sleep(wait)
            if float(x["t"]) >= self.duration or engine.p.poll() is not None:
                return
            msg = {"type": "_test", "action": "key", "key": x["key"], "shift": bool(x.get("shift", False)),
                   "hold_ms": int(x.get("hold_ms", 100))}
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.sendto(json.dumps(msg).encode(), ("127.0.0.1", port))

    def _tile_checks(self, log: list[str]) -> None:
        """Lot S1 : apparitions soudaines dans le champ (une tuile qui manque dans le champ est un trou ou un
        pop) et jointures des tuiles proches voisines, lues au journal du mode test de l'engine."""
        r = self.report
        strict = True if self.strict_tiles else None
        pops = [m for ln in log if (m := re.search(r"\[test\] pop key=(\S+) dist=(\d+) s=([0-9.]+)", ln))
                and float(m.group(3)) > POP_WARMUP_M]
        r.check(not pops if strict else None, "aucune tuile n'apparaît dans le champ à moins de 1 km",
                f"{len(pops)} apparition(s)" + (f", ex. {pops[0].group(1)} à {pops[0].group(2)} m (s = {float(pops[0].group(3)):.0f} m)"
                                                if pops else ""))
        seams = [m for ln in log if (m := re.search(r"\[test\] seam key=(\S+) voisine=(\S+) ecart=([0-9.]+)", ln))]
        r.check(not seams if strict else None, "jointures des tuiles proches voisines",
                f"{len(seams)} bord(s) disjoint(s)" + (f", ex. {seams[0].group(1)} / {seams[0].group(2)} : "
                                                      f"{seams[0].group(3)} m" if seams else ""))

    def _relaunch_loop(self, core: Proc, cmd_port: int, route_id: str) -> None:
        """Essai d'endurance : à chaque fin de parcours, recharge le parcours et repart."""
        after = now()
        cmd_id = RELAUNCH_CMD_ID_BASE
        while not self._stop_relaunch.is_set():
            fin = core.wait_for(r"-> FINISHED", 1.0, after=after)
            if fin is None:
                continue
            after = fin[0] + 1e-3
            if self._stop_relaunch.is_set():
                return
            cmd_id += 1
            send_cmd(cmd_port, cmd_id, "select_route", {"route_id": route_id})
            ready = core.wait_for(r"-> READY", 30.0, after=after)
            if ready is None or self._stop_relaunch.is_set():
                return
            cmd_id += 1
            send_cmd(cmd_port, cmd_id, "start", {"mode": self.mode} if self.mode else {})
            started = core.wait_for(r"READY -> RUNNING", 10.0, after=ready[0])
            if started is not None:
                self.laps += 1
                after = started[0]

    def _collect(self, core: Proc, engine: Proc) -> None:
        for t, m in core.matching(r".+"):
            line = m.string
            if CORE_EVENT.search(line) and "Perf" not in line and "Reçu 'hello'" not in line:
                self.core_events.append((self.rel(t), line))
        for t, m in engine.matching(r"\[test\] banner text=(.*)$"):
            self.banners.append((self.rel(t), m.group(1)))

    def _after(self, home: Path) -> None:
        r = self.report
        a = self.args
        if self.sampler is not None:
            rows = perf_probe.merge(perf_probe.read_engine_csv(self.out / "moteur.csv"), self.sampler.rows)
            journals = sorted((home / "OpenRide" / "Activities" / ".journal").glob("*.jsonl"))
            window = riding_window(journals[-1] if journals else None, getattr(self, "end_unix", None))
            self.probe_summary = perf_probe.write_report(rows, self.out / "sonde", f"Sonde de performance : {self.name}",
                                                         real_window=a.native, engine_dir=self.out,
                                                         shaders=getattr(self, "shaders_judged", a.shaders),   # lot BF1
                                                         window=window)
            r.check(self.probe_summary["rows"] > 0, "sonde de performance",
                    f"{self.probe_summary['rows']} relevés, rapport sonde/rapport.html")
            if window is not None:
                start, end = window
                r.check(None, "fenêtre jugée par la sonde",
                        ("du premier mètre" if start is not None else "du début (premier mètre non trouvé au journal)")
                        + (" à l'ordre end_session" if end is not None else " à la fin des relevés")
                        + " ; préparation et écran de bilan relevés à part")
            if self.endurance:
                for ok, label, measure in perf_probe.endurance_checks(rows, real_window=a.native):
                    r.check(ok, label, measure)
            for ok, label, measure in self.probe_summary.get("budgets", []):   # budgets du préréglage (lot X14)
                r.check(ok, label, measure)
        # Captures.
        ok = [s for s in self.shots if s.get("ok")]
        r.check(*capture_check(self.shots), "captures de l'engine")
        fps = [s["fps"] for s in ok if isinstance(s.get("fps"), (int, float)) and s["tag"][:1] in ("t", "d")]
        if fps:
            fps_line = (f"images par seconde de l'engine : min {min(fps):.0f}, médiane "
                        f"{sorted(fps)[len(fps) // 2]:.0f}, max {max(fps):.0f} ({len(fps)} relevés)")
            print("   " + fps_line)
            (self.out / "fps.csv").write_text("t_s,fps,maillages,appels_de_dessin,qualite,capture\n" + "".join(
                f"{s['t']:.1f},{s.get('fps')},{s.get('meshes')},{s.get('draw_calls')},{s.get('quality') or ''},"
                f"{s['file']}\n" for s in ok), encoding="utf-8")
        engine_text = (self.out / "engine.log").read_text(encoding="utf-8", errors="replace")
        # Qualité réellement appliquée (lot X32) : un banc « medium » qui rend du low est un échec.
        q_ok, q_msg = quality_guard.check(engine_text, a.quality)
        r.check(q_ok if q_ok is not None else False, "qualité réellement appliquée", q_msg)
        seq = quality_guard.applied_sequence(engine_text)
        self.applied_quality = seq[-1][0] if seq else "?"
        if self.probe_summary is not None:
            p_ok, p_msg = perf_probe.quality_check(self.probe_summary, a.quality)
            r.check(p_ok, "qualité notée par la sonde", p_msg)
        # Erreurs Godot.
        log = engine_text.splitlines()
        issues = [ln for ln in log if GODOT_ISSUE.search(ln) and not GODOT_TOLERATED.search(ln)]
        r.check(not issues, "erreurs et avertissements de Godot", "aucun" if not issues else " | ".join(issues[:3]))
        r_err = rendu_jeu.check_log(engine_text)
        r.check(r_err is None, "rendu du jeu (Forward+)", r_err or "Vulkan, Forward+")
        self._tile_checks(log)
        # Exceptions du core.
        core_log = (self.out / "core.log").read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3}) .*Core démarré", core_log, re.M)
        if m:   # heure murale du « Core démarré » : origine des événements, comme `ts` du journal
            self.t0_wall = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")) + int(m.group(2)) / 1000
        tb = core_log.count("Traceback")
        r.check(tb == 0, "exceptions du core", f"{tb} trace(s) Python dans core.log")
        loaded = ROUTE_LOADED.findall(core_log)
        prov = getattr(self, "provenance", None)
        if prov is not None:
            prov["charge"] = [(rid, float(m)) for rid, m in loaded]
            ok = bool(loaded) and loaded[0][0] == prov["parcours"]   # le premier ; un enchaînement en ajoute d'autres
            r.check(ok, "parcours chargé par le core = parcours demandé",
                    ", ".join(f"{rid} ({m / 1000:.1f} km)" for rid, m in prov["charge"]) or "aucun « Parcours … chargé »")
        # Journal de séance, FIT, bilan et log_report.
        journals = sorted((home / "OpenRide" / "Activities" / ".journal").glob("*.jsonl"))
        fits = sorted((home / "OpenRide" / "Activities").glob("*.fit"))
        r.check(bool(journals) and bool(fits), "journal et FIT écrits",
                f"{len(journals)} journal(aux), {len(fits)} FIT")
        if journals:
            for line in journals[-1].read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                self.rows.append(row)
                if row.get("kind") in ("record", "device", "event"):
                    self.records.append(row)
            shutil.copy(journals[-1], self.out / "seance.jsonl")
        env = {**os.environ, "HOME": str(home), "PYTHONPATH": str(REPO / "core" / "src")}
        target = str(fits[-1]) if fits else (str(journals[-1]) if journals else "")
        if target:
            p = subprocess.run([sys.executable, "-m", "openride_core", "summary", target], env=env,
                               capture_output=True, text=True)
            self.summary_text = p.stdout + p.stderr
            r.check(p.returncode == 0, "openride-core summary", "bilan lu" if p.returncode == 0 else p.stderr[-200:])
        p = subprocess.run([sys.executable, "-m", "openride_core.tools.log_report", str(self.out / "core.log")],
                           env=env, capture_output=True, text=True)
        self.log_report_text = p.stdout + p.stderr
        r.check(p.returncode == 0, "log_report", "analyse du journal du core lue" if p.returncode == 0
                else p.stderr[-200:])
        if a.latence:
            self._latency_checks(env)
        self._scenario_checks()
        (self.out / "log_report.txt").write_text(self.log_report_text, encoding="utf-8")
        (self.out / "summary.txt").write_text(self.summary_text, encoding="utf-8")
        write_html(self)
        del a

    def _latency_checks(self, env: dict[str, str]) -> None:
        """Lot X7 : appuis du Click appariés de bout en bout (au moins LATENCY_MIN_PRESSES) et p95 de la
        notification à l'image affichée sous LATENCY_P95_MS (indicatif sous Xvfb, strict avec --native)."""
        r = self.report
        p = subprocess.run([sys.executable, "-m", "openride_core.tools.log_report", "--json", "--latence",
                            str(self.out / "core.log"), str(self.out / "engine.log")], env=env, capture_output=True, text=True)
        try:
            lat = json.loads(p.stdout)
        except ValueError:
            r.check(False, "latence des appuis", (p.stderr or p.stdout)[-200:])
            return
        (self.out / "latence.json").write_text(json.dumps(lat, ensure_ascii=False, indent=2), encoding="utf-8")
        r.check(lat["complete"] >= LATENCY_MIN_PRESSES, "latence : appuis appariés de bout en bout",
                f"{lat['complete']} sur {lat['presses']} (au moins {LATENCY_MIN_PRESSES})")
        e2e = lat["hops"].get("bout en bout (notification → image)")
        if e2e:
            r.check(e2e["p95_ms"] < LATENCY_P95_MS if self.args.native else None, "latence : notification → image",
                    f"médiane {e2e['median_ms']:.0f} ms, p95 {e2e['p95_ms']:.0f} ms, max {e2e['max_ms']:.0f} ms "
                    f"(seuil p95 {LATENCY_P95_MS:.0f} ms{'' if self.args.native else ', non appliqué sous Xvfb'})")
        for label, h in lat["hops"].items():
            if not label.startswith("bout en bout"):
                r.check(None, f"latence : {label}", f"médiane {h['median_ms']:.1f} ms, p95 {h['p95_ms']:.1f} ms")

    def _scenario_checks(self) -> None:
        """Attentes tirées des événements : ce que l'écran et le journal doivent montrer."""
        r = self.report
        recs = [x for x in self.records if x.get("kind") == "record"]
        t0 = self.t0_wall
        if self.vehicle_draft_expect:   # lot AS6 (circulation_proche) : passages forcés, sans bot
            sheltered = [x for x in recs if float(x.get("draft") or 0.0) >= 0.05]
            r.check(bool(sheltered), "circulation : abri derrière un véhicule reçu",
                    f"{len(sheltered)} s sur {len(recs)}, {max(float(x['draft']) for x in sheltered):.2f} au plus"
                    if sheltered else f"aucun abri sur {len(recs)} s")
        devs = [x for x in self.records if x.get("kind") == "device"]
        for ev in self.spec.get("events", []):
            t = float(ev.get("t", 0))
            if t + 8 > self.duration:
                continue
            dev, act = ev.get("device", "trainer"), ev.get("action")
            if act == "drop":
                downs = [d for d in devs if d.get("device") == dev and d.get("state") == "down"
                         and d["ts"] - t0 >= t - 1]
                ups = [d for d in devs if d.get("device") == dev and d.get("state") == "up"
                       and downs and d["ts"] >= downs[0]["ts"]]
                back = f", revenu {ups[0]['ts'] - t0 - t:.1f} s après" if ups else ", pas revenu"
                r.check(bool(downs) and (bool(ups) or dev in ("click_plus", "click_minus")),
                        f"coupure de {dev} à {t:.0f} s : « down » puis « up » au journal",
                        f"down {downs[0]['ts'] - t0 - t:+.1f} s{back}" if downs else "aucune ligne down")
            if act == "silence" and float(ev.get("seconds", 0)) >= 6:
                end = t + float(ev["seconds"])
                seen = [s for s in self.shots if t + 5 <= s["t"] <= end + 1 and s.get("session_state") == "PAUSED"]
                r.check(bool(seen), f"trainer muet à {t:.0f} s : séance en pause dans l'engine",
                        f"{seen[0]['file']} : PAUSED" if seen else "aucune capture en PAUSED")
                after = [s for s in self.shots if end + 4 <= s["t"] <= end + 25]
                running = [s for s in after if s.get("session_state") == "RUNNING"]
                if after:
                    r.check(bool(running), f"reprise après le silence de {t:.0f} s",
                            f"{running[0]['file']} : RUNNING" if running else "toujours en pause à l'écran")
        if self.workout and recs:
            targets = [x["target_w"] for x in recs if x.get("target_w")]
            r.check(bool(targets), "consignes ERG au journal",
                    f"{len(targets)} échantillons avec cible, de {min(targets):.0f} à {max(targets):.0f} W"
                    if targets else "aucune cible ERG dans le journal")
            erg_shots = [s for s in self.shots if s.get("widgets", {}).get("erg_title")]
            r.check(bool(erg_shots), "bandeau ERG à l'écran",
                    f"{len(erg_shots)} capture(s), ex. « {erg_shots[0]['widgets']['erg_title']} »" if erg_shots
                    else "bandeau ERG jamais visible")
        if recs and not self.workout:
            grades = [x.get("grade") for x in recs if x.get("grade") is not None]
            sent = [x.get("grade_sent") for x in recs if x.get("grade_sent") is not None]
            if grades and sent:
                print(f"   pente du parcours {min(grades):.1f} à {max(grades):.1f} %, "
                      f"pente envoyée {min(sent):.1f} à {max(sent):.1f} %")
        if self.speed_kmh:
            if getattr(self, "speed_dropped", 0):
                r.check(None, "vitesse imposée : braquet neutre tenu",
                        f"{self.speed_dropped} appui(s) du Click ou changement(s) de watts du scénario retirés")
            coherent, measure = grade_coherence(recs)
            label = "pente envoyée = pente du parcours (vitesse imposée)"
            if not r.check(coherent, label, measure):
                self.env_invalid.append(label)
            r.check(*speed_check(recs, float(self.speed_kmh)), f"vitesse imposée {float(self.speed_kmh):.0f} km/h")
        self._decor_checks()
        self._input_checks()
        hr = [x.get("hr") for x in recs if x.get("hr")]
        if "hr" in self.spec:
            r.check(bool(hr), "fréquence cardiaque au journal",
                    f"{len(hr)} échantillons, {min(hr)} à {max(hr)} bpm" if hr else "aucune fréquence cardiaque")

    def _input_checks(self) -> None:
        """Lot X33 : effet de chaque appui de `inputs` et attentes de `bench.expect`, renvoi à la recette."""
        if not self.inputs and not self.expect:
            return
        engine_text = (self.out / "engine.log").read_text(encoding="utf-8", errors="replace")
        core_text = (self.out / "core.log").read_text(encoding="utf-8", errors="replace")
        inputs = [x for x in self.inputs if float(x["t"]) + 8 <= self.duration]
        for ok, label, measure in inputs_mod.input_checks(inputs, self.rows, self.t0_wall,
                                                          inputs_mod.keys_done(engine_text)):
            self.report.check(ok, label, measure)
        for ok, label, measure in inputs_mod.expect_checks(self.expect, self.rows, core_text, engine_text,
                                                           self.shots, self.home or Path(), self.t0_wall):
            self.report.check(ok, label, measure)

    def _decor_checks(self) -> None:
        """Décor vivant (lot P30) : `decor.csv`, sortes vues et sons démarrés demandés par le scénario."""
        shots = [x for x in self.shots if x.get("decor")]
        if not shots:
            return
        lines = ["t_s;" + ";".join(DECOR_KINDS) + ";sons"]
        for x in shots:
            sounds = " ".join(f"{k}={n}" for k, n in sorted(x.get("sounds", {}).items()))
            lines.append(f"{x['t']:.1f};" + ";".join(str(x["decor"][k]) for k in DECOR_KINDS) + f";{sounds}")
        (self.out / "decor.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for k in self.decor_expect:
            seen = [x["decor"].get(k, 0) for x in shots]
            label = DECOR_KINDS.get(k, (k, ""))[0]
            self.report.check(max(seen) > 0, f"décor : {label} vus",
                              f"{sum(1 for v in seen if v)} captures sur {len(seen)}, {max(seen)} au plus")
        # Lot P32 : compteur de contacts du décor (véhicules, cyclistes du décor, bots, cycliste), cumulé : 0 à la fin
        counted = [x for x in shots if x.get("contacts") is not None]
        if counted:
            last = counted[-1]
            self.report.check(int(last["contacts"]) == 0, "décor : aucun contact sur la route",
                              f"{last['contacts']} (dernier : {last['last_contact']})" if last["contacts"]
                              else f"0 sur {len(counted)} captures")
        heard = shots[-1].get("sounds", {})
        for group in self.sounds_expect:
            got = {k: heard[k] for k in group if heard.get(k)}
            self.report.check(bool(got), f"son du décor : {' ou '.join(group)}",
                              ", ".join(f"{k} ×{n}" for k, n in got.items()) or "jamais démarré")


def capture_check(shots: list[dict[str, Any]]) -> tuple[bool, str]:
    """Captures demandées après le chargement : toutes enregistrées ? Avec les redemandes et les délais."""
    counted = [s for s in shots if not s.get("early")]
    ok = [s for s in counted if s.get("ok")]
    delays = sorted(s["delay_s"] for s in shots if isinstance(s.get("delay_s"), (int, float)))
    retried = sum(1 for s in shots if s.get("retried"))
    early = len(shots) - len(counted)
    msg = f"{len(ok)}/{len(counted)} images enregistrées après le chargement"
    if early:
        msg += f" (+{early} avant, hors compte : {sum(1 for s in shots if s.get('early') and s.get('ok'))} enregistrée(s))"
    if retried:
        msg += f", {retried} redemandée(s)"
    if delays:
        msg += f", réponse en {delays[len(delays) // 2]:.2f} s (médiane), {delays[-1]:.2f} s au pire"
    return bool(counted) and len(ok) == len(counted), msg


def shot_timing(s: dict[str, Any]) -> str:
    """Délai de réponse d'une capture pour la légende du rapport."""
    d = s.get("delay_s")
    out = f" · réponse en {d:.2f} s" if isinstance(d, (int, float)) else " · pas de réponse"
    if s.get("retried"):
        out += " · redemandée"
    if s.get("early"):
        out += " · avant la fin du chargement"
    return out


def speed_check(recs: list[dict[str, Any]], target_kmh: float, tolerance: float = SPEED_TOLERANCE,
                warmup_s: float = SPEED_WARMUP_S) -> tuple[bool, str]:
    """Vitesse médiane du journal (m/s, 1 Hz) après la mise en vitesse, comparée à la vitesse imposée.

    Seuls comptent les échantillons où la vitesse imposée se tient : ni descente, ni abri, ni élan d'une
    descente ou d'un abri des `SPEED_COAST_S` dernières secondes (le cycliste simulé ne freine pas)."""
    ts = [x["ts"] for x in recs if isinstance(x.get("ts"), (int, float))]
    if not ts:
        return False, "aucun échantillon de vitesse au journal"
    t0 = min(ts)
    rows = sorted((x for x in recs if isinstance(x.get("speed"), (int, float))
                   and isinstance(x.get("ts"), (int, float)) and x["ts"] - t0 >= warmup_s), key=lambda x: x["ts"])
    if not rows:
        return False, f"aucun échantillon de vitesse après {warmup_s:.0f} s"
    held, last_free = [], -math.inf
    for x in rows:
        grade = x.get("grade_sent", x.get("grade"))
        draft = x.get("draft")
        free = (isinstance(grade, (int, float)) and grade < SPEED_DESCENT_PCT) or \
            (isinstance(draft, (int, float)) and draft > SPEED_DRAFT_MAX)
        if free:
            last_free = x["ts"]
        elif x["ts"] - last_free > SPEED_COAST_S:
            held.append(float(x["speed"]) * 3.6)
    every = sorted(float(x["speed"]) * 3.6 for x in rows)
    if len(held) >= SPEED_MIN_SAMPLES:
        v, note = sorted(held), (f" ; hors descentes, abri et élan : {len(held)}/{len(every)} s retenues"
                                 if len(held) < len(every) else "")
    else:
        v, note = every, f" ; pas assez de plat ni de montée tenus ({len(held)} s) : tout le parcours compté"
    med = v[len(v) // 2]
    ok = abs(med - target_kmh) <= tolerance * target_kmh
    return ok, (f"médiane {med:.1f} km/h sur {len(v)} s (attendu {target_kmh:.1f} ± {tolerance * target_kmh:.1f}), "
                f"de {v[0]:.1f} à {v[-1]:.1f} km/h{note}")


def riding_window(journal: Path | None, end_unix: float | None) -> tuple[float | None, float | None] | None:
    """Fenêtre du roulage pour la sonde (fil « Bilan des à-coups », 27 novembre) : premier enregistrement du journal à
    1 m parcouru au moins, jusqu'à l'envoi de `end_session` (heures Unix). L'écran de bilan (29 à 37 images « menu
    affichage summary » à chaque passage) et la barre de préparation ne sont plus jugés avec le roulage."""
    start = None
    if journal is not None and journal.is_file():
        for line in journal.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("kind") == "record" and isinstance(row.get("distance"), (int, float)) \
                    and row["distance"] >= perf_probe.START_DISTANCE_M and isinstance(row.get("ts"), (int, float)):
                start = float(row["ts"])
                break
    if start is None and end_unix is None:
        return None
    return start, end_unix


# --- provenance (garde-fou 4) -------------------------------------------------------------------

ROUTE_LOADED = re.compile(r"Parcours « ([^»]+) » chargé : (\d+) m")


def _git(*args: str) -> str:
    try:
        p = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.strip() if p.returncode == 0 else ""


def provenance(world: str, route_id: str) -> dict[str, Any]:
    """Monde demandé, parcours préparé, têtes réellement utilisées (27 novembre : un banc qui s'était trompé de monde
    ne se voyait qu'en relisant les saccades). `main` : point de départ de la tête sur origin/main (ou main)."""
    head = _git("rev-parse", "HEAD")
    main = _git("merge-base", "HEAD", "origin/main") or _git("merge-base", "HEAD", "main")
    return {"monde": world, "parcours": route_id, "tete": head[:8] or "?",
            "branche": _git("rev-parse", "--abbrev-ref", "HEAD") or "?", "main": main[:8] or "?",
            "modifie": bool(_git("status", "--porcelain", "--untracked-files=no")), "charge": []}


def provenance_text(p: dict[str, Any]) -> str:
    world = p["monde"] if p["monde"] == p["parcours"] else f"{p['monde']} → parcours {p['parcours']}"
    return (f"monde {world} ; tête {p['tete']} ({p['branche']}{', fichiers modifiés' if p['modifie'] else ''}), "
            f"partie de main {p['main']}")


def grade_coherence(recs: list[dict[str, Any]], warmup_s: float = SPEED_WARMUP_S,
                    gap_max: float = GRADE_GAP_MAX) -> tuple[bool, str]:
    """Vitesse imposée : la stratégie `vitesse` du cycliste simulé règle ses watts sur la pente reçue, la vitesse du
    jeu se fait sur la pente du parcours. Les deux doivent rester égales (braquet neutre, difficulté 100 %), hors
    abri (supplément de pente voulu) : écart médian au plus `gap_max` points, sinon le verdict de vitesse est faussé
    par l'outil (27 novembre : +1,3 à +5,2 points sur rDPS1)."""
    ts = [x["ts"] for x in recs if isinstance(x.get("ts"), (int, float))]
    if not ts:
        return False, "aucun échantillon de pente au journal"
    t0 = min(ts)
    gaps = sorted(abs(float(x["grade_sent"]) - float(x["grade"])) for x in recs
                  if isinstance(x.get("grade_sent"), (int, float)) and isinstance(x.get("grade"), (int, float))
                  and isinstance(x.get("ts"), (int, float)) and x["ts"] - t0 >= warmup_s
                  and not (isinstance(x.get("draft"), (int, float)) and x["draft"] > SPEED_DRAFT_MAX))
    if not gaps:
        return False, "aucun échantillon de pente envoyée hors abri"
    med = gaps[len(gaps) // 2]
    ok = med <= gap_max
    return ok, (f"écart médian {med:.2f} point(s) sur {len(gaps)} s (au plus {gap_max:.1f}), jusqu'à {gaps[-1]:.1f}"
                + ("" if ok else " : vitesse jugée sur une autre pente que celle du jeu, banc faussé (ENVIRONNEMENT)"))


# --- rapport HTML ------------------------------------------------------------------------------

def svg_chart(records: list[dict[str, Any]], key: str, label: str, color: str, events: list[tuple[float, str]],
              key2: str | None = None, color2: str = "#888", width: int = 900, height: int = 120) -> str:
    recs = [x for x in records if x.get("kind") == "record" and x.get(key) is not None]
    if len(recs) < 2:
        return ""
    t0 = recs[0]["ts"]
    xs = [x["ts"] - t0 for x in recs]
    vals = [float(x[key]) for x in recs]
    vals2 = [float(x[key2]) if x.get(key2) is not None else None for x in recs] if key2 else []
    allv = vals + [v for v in vals2 if v is not None]
    lo, hi = min(allv), max(allv)
    if hi - lo < 1e-6:
        hi = lo + 1.0
    tmax = max(xs[-1], 1.0)

    def pt(x: float, v: float) -> str:
        return f"{40 + x / tmax * (width - 50):.1f},{10 + (1 - (v - lo) / (hi - lo)) * (height - 25):.1f}"

    line = " ".join(pt(x, v) for x, v in zip(xs, vals))
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="{html.escape(label)}">',
             f'<text x="2" y="12" class="lbl">{html.escape(label)}</text>',
             f'<text x="2" y="{height - 8}" class="lbl">{lo:.0f}</text><text x="2" y="26" class="lbl">{hi:.0f}</text>']
    for et, txt in events:
        if 0 <= et <= tmax:
            x = 40 + et / tmax * (width - 50)
            parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{height}" class="ev"><title>{html.escape(txt)}</title></line>')
    if key2:
        seg = " ".join(pt(x, v) for x, v in zip(xs, vals2) if v is not None)
        parts.append(f'<polyline points="{seg}" fill="none" stroke="{color2}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    parts.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.6"/></svg>')
    return "".join(parts)


def svg_fps(shots: list[dict[str, Any]], width: int = 900, height: int = 120) -> str:
    """Images par seconde de l'engine relevées à chaque capture, en fonction du temps."""
    pts = [(s["t"], float(s["fps"])) for s in shots if isinstance(s.get("fps"), (int, float))]
    if len(pts) < 2:
        return ""
    tmax = max(max(t for t, _ in pts), 1.0)
    hi = max(max(v for _, v in pts), 1.0)
    line = " ".join(f"{40 + t / tmax * (width - 50):.1f},{10 + (1 - v / hi) * (height - 25):.1f}" for t, v in pts)
    return (f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="Images par seconde">'
            f'<text x="2" y="12" class="lbl">Images par seconde de l\'engine (à chaque capture)</text>'
            f'<text x="2" y="{height - 8}" class="lbl">0</text><text x="2" y="26" class="lbl">{hi:.0f}</text>'
            f'<polyline points="{line}" fill="none" stroke="#27ae60" stroke-width="1.6"/></svg>')


def svg_decor(shots: list[dict[str, Any]], width: int = 900, height: int = 140) -> str:
    """Objets du décor vivant affichés par sorte à chaque capture (lot P30)."""
    pts = [x for x in shots if x.get("decor")]
    if len(pts) < 2:
        return ""
    tmax = max(max(x["t"] for x in pts), 1.0)
    hi = max(max(max(x["decor"].values()) for x in pts), 1)
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="Décor vivant">',
             '<text x="2" y="12" class="lbl">Décor vivant : objets affichés par sorte (à chaque capture)</text>',
             f'<text x="2" y="{height - 8}" class="lbl">0</text><text x="2" y="26" class="lbl">{hi}</text>']
    for i, (k, (label, color)) in enumerate(DECOR_KINDS.items()):
        line = " ".join(f"{40 + x['t'] / tmax * (width - 50):.1f},{10 + (1 - x['decor'][k] / hi) * (height - 25):.1f}"
                        for x in pts)
        parts.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.6"/>')
        parts.append(f'<text x="{60 + i * 120}" y="12" class="lbl" fill="{color}" style="fill:{color}">{html.escape(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def decor_table(shots: list[dict[str, Any]]) -> str:
    """Tableau du décor vivant : par sorte, captures où elle est vue, médiane et maximum ; sons démarrés."""
    pts = [x for x in shots if x.get("decor")]
    if not pts:
        return ""
    rows = []
    for k, (label, _) in DECOR_KINDS.items():
        vals = sorted(x["decor"][k] for x in pts)
        rows.append(f"<tr><td>{html.escape(label)}</td><td>{sum(1 for v in vals if v)}/{len(vals)}</td>"
                    f"<td>{vals[len(vals) // 2]}</td><td>{vals[-1]}</td></tr>")
    heard = pts[-1].get("sounds", {})
    sounds = ", ".join(f"{html.escape(k)} ×{n}" for k, n in sorted(heard.items())) or "aucun"
    return ("<h2>Décor vivant</h2><table><tr><td><b>Sorte</b></td><td><b>Captures où elle est vue</b></td>"
            "<td><b>Médiane</b></td><td><b>Maximum</b></td></tr>" + "".join(rows) +
            f"</table><p>Sons du décor démarrés pendant la séance : {sounds}. Détail : <a href=\"decor.csv\">decor.csv</a>.</p>")


def write_html(b: Bench) -> None:
    rows = "".join(f'<tr class="{"info" if ok is None else "ok" if ok else "ko"}">'
                   f'<td>{"INFO" if ok is None else "OK" if ok else "ÉCHEC"}</td><td>{html.escape(lb)}</td>'
                   f"<td>{html.escape(ms)}</td></tr>" for ok, lb, ms in b.report.rows)
    events = [(float(e.get("t", 0)), f"{e.get('t')} s : {e.get('device', 'trainer')} {e.get('action')}")
              for e in b.spec.get("events", [])]
    charts = "".join([
        svg_chart(b.records, "alt", "Altitude (m)", "#5b7f3a", events),
        svg_chart(b.records, "power", "Puissance (W, tirets : cible ERG)", "#c0392b", events, "target_w", "#2c3e50"),
        svg_chart(b.records, "hr", "Fréquence cardiaque (bpm)", "#8e44ad", events),
        svg_chart(b.records, "grade", "Pente du parcours (%, tirets : pente envoyée)", "#d35400", events,
                  "grade_sent", "#16a085"),
        svg_chart(b.records, "gear", "Braquet", "#2980b9", events),
        svg_chart(b.records, "speed", "Vitesse (m/s)", "#34495e", events),
        svg_fps(b.shots),
        svg_decor(b.shots),
    ])
    shots = []
    for s in b.shots:
        w = s.get("widgets", {})
        txt = " · ".join(f"{k} : {v}" for k, v in w.items() if v and k in
                         ("power", "speed", "grade", "hr", "notice", "banner", "erg_title", "erg_target"))
        shots.append(f'<figure><a href="{s["file"]}"><img src="{s["file"]}" loading="lazy" alt="{html.escape(s["tag"])}"></a>'
                     f'<figcaption><b>{s["t"]:.0f} s · {html.escape(s["tag"])}</b> · {s.get("fps", "?")} img/s'
                     f' · {s.get("meshes", "?")} maillages · {s.get("draw_calls", "?")} appels de dessin'
                     f'{shot_timing(s)}'
                     f'<br>{html.escape(txt)}</figcaption></figure>')
    evlines = "\n".join(f"{t:7.1f} s  {line}" for t, line in b.core_events[-400:])
    banners = "\n".join(f"{t:7.1f} s  {txt}" for t, txt in b.banners) or "(aucun)"
    doc = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Banc simulé {html.escape(b.name)}</title>
<style>
:root {{ --bg:#fafafa; --fg:#222; --muted:#666; --card:#fff; --line:#ddd; --ok:#1e8449; --ko:#c0392b; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#16181b; --fg:#e8e8e8; --muted:#9aa; --card:#1f2226; --line:#333; }} }}
body {{ background:var(--bg); color:var(--fg); font:15px/1.45 system-ui,sans-serif; margin:0 auto; max-width:1200px; padding:16px; }}
table {{ border-collapse:collapse; width:100%; }} td {{ border-bottom:1px solid var(--line); padding:4px 6px; vertical-align:top; }}
tr.ok td:first-child {{ color:var(--ok); font-weight:600; }} tr.ko td:first-child {{ color:var(--ko); font-weight:600; }}
.chart {{ width:100%; height:auto; background:var(--card); border:1px solid var(--line); margin:4px 0; }}
.chart .lbl {{ font-size:11px; fill:var(--muted); }} .chart .ev {{ stroke:#e67e22; stroke-width:1; stroke-dasharray:2 3; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:10px; }}
figure {{ margin:0; background:var(--card); border:1px solid var(--line); }} figure img {{ width:100%; display:block; }}
figcaption {{ font-size:12px; padding:4px 6px; color:var(--muted); }}
pre {{ background:var(--card); border:1px solid var(--line); padding:8px; overflow:auto; max-height:360px; font-size:12px; }}
</style></head><body>
<h1>Banc simulé : {html.escape(b.name)}</h1>
{provenance_html(getattr(b, "provenance", None))}
<p>{html.escape(str(b.spec.get("description", "")))}<br>Parcours <b>{html.escape(b.world)}</b>,
{f"ERG {html.escape(str(b.workout))}" if b.workout else "SIM"}, {b.duration:.0f} s,
{f"difficulté {b.difficulty} %, " if b.difficulty is not None else ""}{b.args.size} {html.escape(b.applied_quality or "?")} (qualité appliquée ; demandée {b.args.quality}){html.escape(cycle_note(b.args))}
{f"(écran réel, affichage {b.args.display})" if b.args.native else "(Xvfb, Vulkan logiciel, Forward+)"}.</p>
<h2>Vérifications</h2><table>{rows}</table>
{'<p><a href="sonde/rapport.html">Sonde de performance du moteur</a> (lot X13).</p>' if b.probe_summary else ""}
<h2>Courbes de la séance</h2><p>Lignes orange : événements du scénario.</p>{charts}
{decor_table(b.shots)}
<h2>Captures</h2><div class="grid">{"".join(shots)}</div>
<h2>Bandeau de l'engine</h2><pre>{html.escape(banners)}</pre>
<h2>Bilan (openride-core summary)</h2><pre>{html.escape(b.summary_text)}</pre>
<h2>log_report</h2><pre>{html.escape(b.log_report_text)}</pre>
<h2>Journal du core (lignes d'événements)</h2><pre>{html.escape(evlines)}</pre>
</body></html>"""
    (b.out / "rapport.html").write_text(doc, encoding="utf-8")


def provenance_html(p: dict[str, Any] | None) -> str:
    """Encadré en tête du rapport : sur quoi le banc a réellement roulé (garde-fou 4)."""
    if not p:
        return ""
    charge = ", ".join(f"{rid} ({m / 1000:.1f} km)" for rid, m in p.get("charge", [])) or "inconnu"
    return (f'<p style="border:2px solid var(--line);padding:6px 10px"><b>Joué sur :</b> {html.escape(provenance_text(p))}'
            f"<br><b>Parcours chargé par le core :</b> {html.escape(charge)}</p>")


def write_index(out: Path, results: list[tuple[str, Report]]) -> None:
    def joue(r: Report) -> str:   # garde-fou 4 : ligne « banc joué sur » du passage
        return next((m for _, label, m in r.rows if label == "banc joué sur"), "")
    rows = "".join(f'<tr><td><a href="{html.escape(n)}/rapport.html">{html.escape(n)}</a></td>'
                   f'<td>{len(r.rows) - r.failed}/{len(r.rows)}</td><td>{"OK" if not r.failed else "ÉCHEC"}</td>'
                   f'<td>{html.escape(joue(r))}</td></tr>'
                   for n, r in results)
    (out / "index.html").write_text(
        '<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Banc simulé</title>'
        '<style>body{font:15px system-ui;margin:16px;background:#fafafa;color:#222}td{padding:4px 10px;'
        'border-bottom:1px solid #ddd}@media (prefers-color-scheme: dark){body{background:#16181b;color:#eee}'
        'a{color:#8cf}}</style></head><body><h1>Banc simulé</h1><table><tr><th>Scénario</th><th>Vérifications</th>'
        f"<th>Résultat</th><th>Joué sur</th></tr>{rows}</table></body></html>", encoding="utf-8")



def home_changes(before: dict, after: dict, out: Path, home: Path) -> list[str]:
    """Entrées de ~/OpenRide changées pendant le banc, hors rapports des bancs.

    Le dossier des rapports et ses parents (dont la date de modification change) sont attendus,
    comme tout ~/OpenRide/sim_bench : un autre passage de l'outil y écrit ses rapports (pré-vols
    enchaînés, 7am du 29 octobre). La date de ~/OpenRide seule ne compte pas : un fichier ajouté ou
    retiré apparaît de lui-même."""
    out = out.resolve()
    reports = (home / "OpenRide" / "sim_bench").resolve()
    # Passages de « Construire les routes » (scripts/mes_routes.py) : le programme y écrit le journal du banc
    # pendant qu'il tourne (essai MR1 du 7/12 : faux échec « HOME réel inchangé » sur captures.log).
    passages = (home / "OpenRide" / "MesRoutes" / "passages").resolve()
    # Lot MR12 (10/12) : écrits par d'autres outils que le jeu pendant le banc, faux échecs des captures de Lavaux
    # et de l'Ardèche : caches du compilateur (relief et cartes téléchargés par un pré-contrôle « creer ») et
    # listes du scanner de confidentialité (privacy_denylist*.txt, mises à jour par le crochet du dépôt).
    compiler_cache = (home / "OpenRide" / "Cache" / "compilateur").resolve()
    # Lot MR15 (11/12, Saumur) : listes, statut et recettes de « Mes routes », écrits par les outils de création
    # (pas par le jeu) pendant qu'un banc tourne ; paquet/ et le reste du dossier restent surveillés.
    mes_routes = (home / "OpenRide" / "MesRoutes").resolve()
    mr_tools = {mes_routes, mes_routes / "a_construire.txt", mes_routes / "a_installer.txt", mes_routes / "statut.json",
                mes_routes / "recettes"}
    # MR17 (12/12, Saumur) : dossier de session de Claude Code lancé dans ~/OpenRide (tâches planifiées), pas le jeu
    claude_dir = (home / "OpenRide" / ".claude").resolve()
    expected = {out, *out.parents, (home / "OpenRide").resolve(), (home / "OpenRide" / "Cache").resolve(), *mr_tools}
    changed = set()
    for p, _ in set(before.items()) ^ set(after.items()):
        r = Path(p).resolve()
        if not (r.is_relative_to(out) or r.is_relative_to(reports) or r.is_relative_to(passages)
                or r.is_relative_to(compiler_cache) or _privacy_list(r, home) or r in expected
                or r.is_relative_to(mes_routes / "recettes") or r.is_relative_to(claude_dir)):
            changed.add(p)
    return sorted(changed)

def _privacy_list(r: Path, home: Path) -> bool:
    """Liste du scanner de confidentialité à la racine de ~/OpenRide (privacy_denylist*.txt, lot MR12)."""
    return r.parent == (home / "OpenRide").resolve() and r.name.startswith("privacy_denylist") and r.suffix == ".txt"


## Section [render] du config.toml du banc : la qualité, et les saisons, le jour et la nuit, le mois s'ils sont
## demandés (banc rS1 du 14 novembre : le banc mesurait toujours l'été, réglages coupés). Une seule section
## [render] : une table répétée rendrait le TOML illisible, d'où l'option plutôt que `bench.config`.
def render_section(quality: str, seasons: str | None = None, day_night: str | None = None,
                   month: str | None = None) -> str:
    lines = ["[render]", f'quality = "{quality}"']
    for key, value in (("seasons", seasons), ("day_night", day_night), ("month", month)):
        if value:
            lines.append(f'{key} = "{value}"')
    return "\n".join(lines) + "\n"

def cycle_note(args: Any) -> str:
    """Saisons, jour et nuit, mois demandés au banc, pour l'en-tête du rapport (vide : réglages coupés)."""
    parts = [f"{label} {getattr(args, key, None)}" for key, label in
             (("seasons", "saisons"), ("day_night", "jour et nuit"), ("month", "mois")) if getattr(args, key, None)]
    return "".join(", " + p for p in parts)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--godot", type=Path, default=Path(os.environ.get(
        "GODOT", Path.home() / "Applications/godot/Godot_v4.7.2-stable_linux.x86_64")))
    ap.add_argument("--scenario", action="append", help="scénario (répétable ; défaut : demo)")
    ap.add_argument("--world", help="demo (défaut), demo_long (la démonstration étirée à 12 km, lot DS8), circuit (Circuit des Prés, boucle de 3 km du Grand Prix, lot GPL1), village (bâtiments, montée et descente), osm, pont (ponts dessinés, lot EA4), tunnel (tunnel sous une crête, lot EA5) ou dossier .world ; "
                    "l'emporte sur le monde du scénario")
    ap.add_argument("--biome", help="biome forcé sur tout le parcours (lot U17, ex. sand_desert) ; "
                    "l'emporte sur le biome du scénario (scénarios biome_*)")
    ap.add_argument("--workout", help="ERG : erg_court (5 min 30 intégré) ou fichier .zwo")
    ap.add_argument("--mode", choices=("ride", "wtf", "survivor", "grandprix", "race"),
                    help="mode de la séance (start.mode), ex. survivor ; défaut : bench.mode du scénario, sinon ride")
    ap.add_argument("--duration", type=float, help="durée de chaque séance en s (défaut : fin du scénario + 15 s)")
    ap.add_argument("--every", type=float, help="intervalle des captures en s (défaut : celui du scénario, sinon 15)")
    ap.add_argument("--difficulty", type=float, help="[trainer] difficulty_pct de la configuration")
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--quality", default="low", help="low, medium, high (défaut low)")
    ap.add_argument("--seasons", choices=CONFIG_CHOICES[("render", "seasons")],
                    help="réglage render.seasons de la séance (défaut : off, l'été d'aujourd'hui ; "
                         "ex. autumn ou winter pour mesurer feuilles qui tombent et arbres d'hiver)")
    ap.add_argument("--day-night", choices=CONFIG_CHOICES[("render", "day_night")],
                    help="réglage render.day_night de la séance (défaut : off, soleil fixe)")
    ap.add_argument("--month", choices=CONFIG_CHOICES[("render", "month")],
                    help="réglage render.month de la séance (saisons « date » ; défaut : pc)")
    ap.add_argument("--speed-kmh", type=float, help="vitesse tenue par le trainer simulé (difficulté 100 %%, lot X35)")
    ap.add_argument("--native", action="store_true", help="fenêtre sur l'écran réel, sans Xvfb")
    ap.add_argument("--camera", default="subjective", choices=("subjective", "follow_near", "follow_far", "side"),
                    help="vue de caméra mesurée (lot V12, exigence 2.0-CAM-5 : au moins 55 images/s en low pour chacune)")
    ap.add_argument("--display", default="windowed", choices=("windowed", "borderless", "fullscreen"),
                    help="mode d'affichage de l'engine (défaut windowed ; les pleins écrans demandent --native)")
    ap.add_argument("--at-m", type=lambda v: [float(x) for x in v.split(",") if x.strip()],
                    help="captures aux distances données en mètres, séparées par des virgules (lot O37, "
                         "ex. 200,5790 : départ et panneau d'un sommet)")
    ap.add_argument("--fin-apres-captures", action="store_true",
                    help="avec --at-m : la séance finit dès la dernière capture prise ; --duration n'est plus qu'un "
                         "plafond (programme « Construire les routes », décor du départ de durée variable)")
    ap.add_argument("--every-m", type=float,
                    help="captures tous les N mètres de route au lieu de toutes les N secondes (lot S1)")
    ap.add_argument("--culling", default="off", choices=("on", "off"),
                    help="tri de ce que la caméra ne voit pas (lot S1, défaut off faute de gain mesuré ; on : essai)")
    ap.add_argument("--camera-height", type=float,
                    help="hauteur de la vue follow_far en m (défaut du jeu : 6 ; lot Y5 : voir par-dessus les arbres proches)")
    ap.add_argument("--forest", default="on", choices=("on", "off"),
                    help="forêts lointaines en imposteurs au-delà de 1,5 km (lot Y5, défaut on comme le jeu ; off : banc avant)")
    ap.add_argument("--crowd", default="climbs", choices=("climbs", "all"),
                    help="spectateurs sur les montées d'au moins 3 km (défaut, comme le jeu) ou sur toutes "
                         "(lot Y21 : la montée de 1,5 km du village pour mesurer les spectateurs)")
    ap.add_argument("--load-guard", default="off", choices=("on", "off"),
                    help="garde-fou de charge de l'engine (lot Y6, défaut off : préréglages mesurés tels quels)")
    ap.add_argument("--latence", action="store_true",
                    help="latence des appuis du Click jusqu'à l'image (lot X7) : core et engine avec --latence")
    ap.add_argument("--gpu-profile", action="store_true",
                    help="option --gpu-profile de Godot : temps GPU de chaque passe de rendu dans engine.log")
    ap.add_argument("--probe", action="store_true",
                    help="sonde de performance du moteur (lot X13) : rapport dans <scénario>/sonde/")
    ap.add_argument("--out", type=Path, default=Path.home() / "OpenRide" / "sim_bench" / time.strftime("%Y-%m-%d_%H%M%S"))
    ap.add_argument("--keep", action="store_true", help="garder le HOME temporaire")
    ap.add_argument("--shaders", default="chaud", choices=("chaud", "froid", "froid-pilote", "froid-godot"),
                    help="caches de shaders : chaud (défaut, gardés d'un passage à l'autre comme au quotidien) ou "
                         "froid (vides, premier lancement après une installation) (lot PI1) ; froid-pilote : seul "
                         "le cache de Godot gardé, froid-godot : seuls ceux du pilote et de Vulkan (lot BF1)")
    ap.add_argument("--shader-cache-dir", type=Path, default=SHADER_CACHE_DIR,
                    help="dossier des caches de shaders gardés en mode chaud (défaut ~/.cache/openride-bench/shaders)")
    ap.add_argument("--list", action="store_true", help="énumérer les scénarios et quitter")
    ap.add_argument("--muet", action="store_true", help="sans bips de départ et de fin")
    args = ap.parse_args(argv)
    if args.list:
        list_scenarios()
        return 0
    if not os.access(args.godot, os.X_OK):
        print(f"Godot introuvable : {args.godot} (option --godot ou variable GODOT)")
        return 2
    if not args.native and shutil.which("xvfb-run") is None:
        print("xvfb-run introuvable : installer xvfb, xauth et mesa-vulkan-drivers (ou lancer avec --native)")
        return 2
    if args.display != "windowed" and not args.native:
        print("--display borderless ou fullscreen : à mesurer sur l'écran réel, ajouter --native")
        return 2
    real_home = Path.home()
    before = snapshot_home(real_home)
    results: list[tuple[str, Report]] = []
    env_invalid: list[tuple[str, str]] = []
    # Bip au départ de chaque scénario et au verdict, journal guide.jsonl : utile pour l'endurance
    # d'une heure (lot X16), qu'on lance avant de faire autre chose.
    guide = Guide("Banc simulé", args.out / "guide.jsonl", sound=False if args.muet else None, screen=False)
    names = args.scenario or ["demo"]
    for k, name in enumerate(names):
        sname, spec, settings, sarg = resolve_scenario(name)
        bench = Bench(args, sname, spec, settings, sarg, args.out / sname)
        guide.step(f"Scénario {sname}", bench.duration,
                   "endurance : rien à faire, ne pas mettre le PC en veille" if bench.endurance else "",
                   index=k + 1, total=len(names))
        rep = bench.run()
        env_invalid += [(sname, label) for label in bench.env_invalid]
        guide.measure(sname, "OK" if not rep.failed else f"{rep.failed} échec(s)", ok=not rep.failed)
        results.append((sname, rep))
    changed = home_changes(before, snapshot_home(real_home), args.out, real_home)
    ok_home = not changed
    print(f"[{'OK' if ok_home else 'ÉCHEC'}] HOME réel inchangé : "
          + ("oui" if ok_home else f"modifiés : {changed[:5]}"))
    write_index(args.out, results)
    failed = sum(r.failed for _, r in results) + (not ok_home)
    print(f"Rapport : {args.out / 'index.html'}")
    verdict = "banc simulé OK" if not failed else f"ÉCHEC ({failed} vérification(s))"
    guide.finish(not failed, f"Banc fini : {verdict}")
    guide.close()
    print("RÉSULTAT : " + verdict)
    invalid = [f"{name} : {label}" for name, label in env_invalid]
    if invalid:
        print("ENVIRONNEMENT banc faussé par l'outil : " + " ; ".join(invalid), file=sys.stderr)
        return 2
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "scripts"))
    from isolation_tests import verrou_suite   # une seule suite de tests ou banc à la fois

    bancs_processus.signaux_en_exception()   # SIGTERM, SIGHUP : nettoyage des `finally` (O3-08)
    with verrou_suite("sim_bench"):
        code = main()
    sys.exit(code)
