#!/usr/bin/env python3
"""Banc des menus : scénarios déclaratifs joués au Click simulé, au clavier et à la souris, de bout en bout.

Usage :
    menu_bench.py [--godot CHEMIN] [--scenario NOM|FICHIER.json]... [--voies click,clavier,souris] [--rotation]
                  [--native] [--out DOSSIER] [--captures echecs|ecrans] [--keep] [--list]
                  [--repeter N] [--fermeture-stricte] [--gdb] [--engine-arg ARG]... [--qualite Q]
    menu_bench.py --couverture [--rotation]   # table écran × voie des scénarios, sans rien lancer

Chaque scénario (`engine/tests/menu_scenarios/*.json`) est joué une fois par voie d'entrée, avec un vrai core
sur Bluetooth simulé (`--trainer sim --input sim --hr sim`, sans `--autostart` : le core démarre en IDLE,
comme depuis l'icône du bureau) et la vraie scène Godot (`--test-mode`), sous Xvfb ou dans une fenêtre
(`--native`). `--rotation` ne joue chaque scénario que sur une voie, tirée de son nom (intégration continue ; ajouter un
scénario ne change pas la voie des autres, 3 décembre). Le core et l'engine ont un HOME temporaire et des ports UDP libres : rien n'est écrit dans le
vrai dossier personnel.

Voies d'entrée (un seul tableau bouton → geste, `GESTES`, d'après la spécification générale §7.1,
`key_map.gd` et `menu_view.gd`) :
- `click` : appui sur le bouton du Zwift Click V2 simulé (fichier de commandes du monde simulé,
  `control_file`) ; tout le chemin réel : notifications Bluetooth, `PressClassifier`, relais du core, engine ;
- `clavier` : touche appuyée puis relâchée après la durée de l'appui, par `Input.parse_input_event` (message
  de test `key`) : même chemin qu'une vraie touche (`_unhandled_input`, `key_map.gd`) ;
- `souris` : molette (+ et −), clic droit (Y) et clic gauche sur l'élément (A maintenu), message de test
  `mouse` ; un événement sans geste de souris (A court, Z, flèches, appuis longs) passe par le clavier et
  le rapport le compte, événement par événement (« repli clavier ») : le jeu n'a pas de geste de souris pour eux
  (menu_view.gd : clic gauche = A long, clic droit = Y, molette = + et −).

Étapes d'un scénario (liste `etapes`, jouées dans l'ordre ; `voies` sur une étape la réserve à ces voies) :
- gestes : `appui` (événement ou liste : PLUS_SHORT, A_LONG, Y_SHORT…), `choisir` (identifiant d'un élément
  de l'écran, ou motif avec `*` : le premier élément actif qui y répond, le dernier avec `"dernier": true` ; focus
  dessus puis A maintenu ; à la souris, clic sur sa rangée), `aller` (focus seulement),
  `touche` (+ `maj`, `duree_ms`), `souris` (+ `element` ou `point`, `duree_ms` : bouton tenu ce temps), `click`
  (+ `duree_s`) : gestes bruts ;
- vérifications, attendues jusqu'à `delai` secondes (5 par défaut) : `ecran` (identifiant, ou liste des
  écrans permis ; + `monde` (menu du monde ouvert affiché ou non, ou son écran : globe, search, map, setup),
  `titre`, `groupe`,
  `contient` et `absent` : textes cherchés dans la ligne d'état, les éléments « libellé — détail », les pastilles
  des appareils et la carte de détail ; `focus`, `elements`, `statut`, `edition` ; `transitoire` : écran d'un instant,
  passé si le menu est déjà sur l'écran de l'étape d'écran suivante), `menu_cache`, `config` ({clé: valeur} de
  config.toml, `null` : absente), `journal` (`core` ou `engine`) + `motif` (au core, après un départ, le `delai` court
  après la fin du décor du départ, DECOR_DEPART_S au plus) (+ `nombre` : exactement ce nombre de lignes
  de l'engine depuis le dernier geste brut `souris`, compté après `delai` secondes), `fichier` (chemin ou motif
  glob dans le HOME, ex. OpenRide/Activities/*.fit) + `existe` (+ `motif` : seuls comptent les fichiers dont le texte
  répond à cette expression, ex. le journal de séance d'une salle Diesel), `sortie` (code de sortie de l'engine) ; dans `config`, la valeur "*" veut dire « présente », et "≠départ" « présente et différente de la valeur du lancement »
  (qualité changée au menu quand `--qualite` impose celle du départ) ;
- condition : `si_ecran` (identifiant ou liste) sur une étape : jouée seulement si le menu est sur cet écran à cet
  instant, sinon sautée (INFO au rapport) ; pour un écran qui ne s'ouvre qu'une fois selon le profil (Collection) ;
- autres : `commande` (+ `args` ; `end_session` attend d'abord que la séance du dernier départ soit partie,
  `delai` 120 s par défaut), `attendre` (secondes), `distance_km` (attend le cycliste à cette position de la
  route, `delai` 900 s par défaut), `capture` (nom), `relancer` (core et engine arrêtés proprement puis relancés sur le
  même HOME : persistance des réglages) ;
- gabarit : `depart_monde_ouvert` ({`recherche` : texte tapé au clavier, `contient` : lieu attendu dans les résultats
  (défaut : `recherche`), `cap` : étapes jouées sur l'écran du cap avant « Démarrer »}) : le départ du monde ouvert,
  le seul possible (`open_world_start`, lot W18 : après le préchargement, l'engine envoie `start` lui-même, sans accueil
  ni écran Prêt), jusqu'à la séance en route ; captures `carte`, `cap` et `depart`. Un scénario qui attend « Monde
  ouvert prêt » sans ce gabarit est refusé au chargement : un changement du départ se corrige à un seul endroit.

En-tête d'un scénario : `description`, `voies` (défaut : les trois), `appareils` (`prets` ou `unilateral`),
`config` ({clé: valeur} écrite dans config.toml avant le lancement), `entrainement` (vrai : `erg_court.zwo`
dans ~/OpenRide/Workouts), `telechargements` ({fichier: nom de l'entraînement} dans ~/Téléchargements), `plans`
(vrai : plans de référence de `core/plans/` installés dans ~/OpenRide/Plans), `demo_jeu` (vrai : le Col du lacet du jeu, 40 km, au lieu de sa variante de recette de 5 km, lot DL1),
`velodrome` (vrai : piste du
vélodrome des contenus de départ, lot VD10), `grand_prix_parcours` (vrai : deux parcours d'essai du Grand Prix,
étiquette « grandprix » : `gp-ligne`, copie de la démo de 5 km, et `gp-boucle`, copie de la piste de 250 m, lot GP13 ;
depuis le lot GPL1, seule la boucle est un parcours du mode, la ligne étiquetée reste un parcours libre), `fichiers` ({chemin dans le
HOME: contenu}, texte ou objet JSON, posés avant le lancement : records, profil…), `archives` ({chemin .zip dans le HOME: {nom: contenu, "@dossier": dossier du dépôt rangé dans l'archive}}, lot O29), `compilateur`
(`doublure` : `core/tests/data/stub_compiler.py` à la place d'`openride-compiler`, par `OPENRIDE_COMPILER` ; sans
réseau, en quelques secondes : import de traces du lot O23).
`seances_courbe` (dossier des journaux dans le HOME, ex. `OpenRide/Profils/cycliste-1/Activities/.journal` : séances
fabriquées d'un cycliste fictif à FTP 250 W, `openride_core.tools.courbe_fictive`, écran « Ma puissance », lot PP3).
`course_interrompue` ({`profil`, `mode` : `race`, `grandprix` ou `survivor`, `secondes`}, lot RC3) : course roulée en
temps accéléré par le vrai core juste avant le lancement (`openride_core.tools.course_interrompue`), laissée sans fin
comme après un arrêt brutal du PC : le menu propose « Reprendre la course ».
`recette` (vrai : recette longue du PC ou du cloud, jouée seulement quand `--scenario` la nomme, comme `reseau`, sans
réseau : `rogue_tunnels`, 4/12).
`reseau` (vrai : le scénario a besoin d'Internet, recherche Nominatim et routes OpenStreetMap ; recette du PC,
jouée seulement quand `--scenario` la nomme, jamais dans la liste par défaut ni en intégration continue, lot W17).
`caches_reels` (vrai : le générateur du monde ouvert lit et complète les caches du vrai dossier personnel :
`~/OpenRide/Cache/monde` (régions OSM, tuiles vectorielles, monde généré) et `~/.cache/openride/` (relief, WorldCover,
OSM) ; le reste du HOME reste temporaire ; recette du PC, lot W17). Avec `OPENRIDE_BANC_CACHES=DOSSIER`, le cache du
monde ouvert est DOSSIER/monde (cache séparé d'une PR, `scripts/file_bancs.py`) ; sans elle, le banc refuse de démarrer si
une base du cache réel n'a pas le `SCHEMA_VERSION` de la branche (incident du 17 novembre : cache du jeu réécrit en schéma 2).

Rapport dans `--out` : `rapport.html` (tableau scénario × voie, vérifications, captures), `resultats.json`
et `resume.txt`. Une capture est prise à chaque échec, avec l'état du menu. Code de sortie : 0 si toutes les
vérifications passent, 1 sinon, 2 si Godot ou xvfb-run manque.

Fermeture de Godot (lots X55, X58) : `--repeter N` joue chaque passage N fois (critère « 10 fermetures de suite ») ;
Répétition d'un essai avec un vrai profil (28 novembre) : `--profils-source DOSSIER` copie un dossier `Profils`
(sauvegarde du joueur) dans le HOME du banc, `--parcours ID,…` y copie des parcours compilés du jeu ; les sources ne
sont que lues, le rapport montre de vraies données et reste sur le PC.

`--fermeture-stricte` compte en échec un arrêt de Godot bloqué après sa ligne de fin (INFO sinon, comme le lanceur
qui l'arrête après ENGINE_SHUTDOWN_S) ; `--gdb` lance Godot sous gdb (`pile_gdb.py`, sans sudo) et, s'il bloque,
écrit la pile de ses fils dans `pile_gdb.txt` et son résumé au rapport ; `--engine-arg` ajoute un argument
à la commande de Godot (ex. `--engine-arg=--rendering-driver --engine-arg=opengl3`) ; `--qualite low|medium|high`
impose le préréglage graphique à tous les scénarios.
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import html
import json
import os
import re
import shlex
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import tomllib
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

TESTS_DIR = Path(__file__).resolve().parent
ENGINE_DIR = TESTS_DIR.parent
REPO = ENGINE_DIR.parent
SCENARIOS_DIR = TESTS_DIR / "menu_scenarios"
DISTANCE_POLL_S = 2.0   # étape `distance_km` : position du cycliste relue toutes les 2 s
REAL_HOME = Path.home()      # avant tout changement de HOME : caches réels des scénarios `caches_reels`


def real_caches_env() -> dict[str, str]:
    """Caches du compilateur (relief, WorldCover, OSM) du vrai dossier personnel."""
    base = REAL_HOME / ".cache" / "openride"
    return {"OPENRIDE_DEM_CACHE": str(base / "dem"), "OPENRIDE_LANDCOVER_CACHE": str(base / "landcover"),
            "OPENRIDE_OSM_CACHE": str(base / "osm")}


# Cache du monde ouvert séparé (file des bancs, 19 novembre) : `OPENRIDE_BANC_CACHES=DOSSIER` fait lire et écrire
# le cache du monde ouvert des scénarios `caches_reels` dans DOSSIER/monde au lieu de ~/OpenRide/Cache/monde.
# Une PR qui change le format du cache (banc de la mer #907, schéma 2, 17 novembre) ne touche plus le jeu du user.
# Les caches du compilateur (relief, WorldCover, OSM brut téléchargé, sans format propre au dépôt) restent partagés.
VARIABLE_CACHES_BANC = "OPENRIDE_BANC_CACHES"
SCHEMA_RE = re.compile(r"^SCHEMA_VERSION\s*=\s*(\d+)", re.M)


def open_world_cache_dir() -> tuple[Path, bool]:
    """(dossier du cache du monde ouvert des scénarios `caches_reels`, vrai s'il s'agit du cache réel du user)."""
    separe = os.environ.get(VARIABLE_CACHES_BANC)
    if separe:
        return Path(separe).expanduser() / "monde", False
    return REAL_HOME / "OpenRide" / "Cache" / "monde", True


def branch_schema_version() -> str | None:
    """SCHEMA_VERSION de la base OSM du monde ouvert dans ce dépôt (lu dans le source : pas d'import du compilateur)."""
    src = REPO / "compiler" / "src" / "openride_compiler" / "worldgen" / "osmdb.py"
    with contextlib.suppress(OSError):
        m = SCHEMA_RE.search(src.read_text(encoding="utf-8"))
        return m.group(1) if m else None
    return None


def cache_schemas(cache_dir: Path) -> dict[str, str]:
    """{base SQLite du cache (chemin relatif) : schema_version de sa table meta}, lues en lecture seule."""
    found: dict[str, str] = {}
    for db in sorted((cache_dir / "brut").glob("**/*.sqlite")):
        with contextlib.suppress(sqlite3.DatabaseError, OSError):
            con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
            try:
                row = con.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
            finally:
                con.close()
            if row is not None:
                found[str(db.relative_to(cache_dir))] = str(row[0])
    return found


def schema_guard(cache_dir: Path, branch: str | None) -> str | None:
    """Message de refus si la branche n'a pas le schéma du cache réel (elle le réécrirait ou le refuserait), sinon None."""
    if branch is None:
        return None
    other = {rel: v for rel, v in cache_schemas(cache_dir).items() if v != branch}
    if not other:
        return None
    rel, v = next(iter(other.items()))
    return (f"cache réel au schéma {v} ({rel}), branche au schéma {branch} : banc refusé pour ne pas toucher "
            f"le cache du jeu ; relancer avec {VARIABLE_CACHES_BANC}=DOSSIER (cache séparé, file_bancs.py cache = \"separe\")")
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(REPO / "core" / "src"))

from openride_core.input_providers import ClickPair  # noqa: E402
from openride_core.launcher import ENGINE_DONE, ENGINE_SELF_KILLED, ENGINE_SHUTDOWN_S, build_supervisor  # noqa: E402
from e2e_check import free_udp_ports, now  # noqa: E402
from sim_bench import ERG_SHORT_ZWO, BenchProc, Report  # noqa: E402
import pile_gdb  # noqa: E402
import perf_probe  # noqa: E402
import quality_guard  # noqa: E402
import rendu_jeu  # noqa: E402

VOIES = ("click", "clavier", "souris")
MAX_FAILURES = 5   # au-delà, le passage s'arrête : les échecs suivants ne seraient que des conséquences
# Après le hello_ack, l'engine peut rester plusieurs secondes sans traiter ses messages (premières images, shaders
# compilés sur une vraie carte : GTX 1060 du PC, 31 octobre). Le banc attend sa première réponse avant la première
# vérification, en redemandant l'état : sinon « écran home : engine sans réponse » sur le PC, jamais dans le cloud.
ENGINE_READY_S = 60.0
ENGINE_READY_ASK_S = 3.0   # délai de chaque demande d'état pendant cette attente
# L'engine peut aussi se taire un moment APRÈS sa première réponse (PC, 31 octobre : prêt en 0,7 s puis « écran home :
# engine sans réponse » ; puis un A_LONG au Click traité plus de 11 s après l'appui, « Bip : A_LONG » manqué alors que
# l'écran avait bien changé). Toute attente d'une ligne de l'engine (Run.wait_engine : réponse à menu_state, bip d'un
# geste, clic de souris, journal) ne compte donc pas ses silences dans son délai, jusqu'à ENGINE_SILENT_S de silence,
# et le rapport note la durée du silence. Silence : aucune ligne du journal de l'engine depuis SILENCE_GAP_S (en
# --test-mode, il écrit une ligne par trame `state` du core, plusieurs fois par seconde).
ENGINE_SILENT_S = 60.0
SILENCE_GAP_S = 1.0
# Attente de la ligne de l'engine qui accuse un geste de souris, multipliée par `slowdown()` comme les autres attentes
# (lot PB7, 28 novembre : « choisir demo » à la souris en échec sur un runner lent alors que l'écran Prêt arrivait).
CLICK_WAIT_S = 10.0
STATE_RETRY_MIN_S = 5.0   # Run.state : pas de seconde demande pour les attentes courtes (prêt de l'engine)
# Garde du bilan (menu_flow.SUMMARY_GUARD_S, 1,5 s) : sur « Fin de séance », le jeu ignore les validations arrivées
# juste après la fin de séance (second appui du Click qui déborde). Un clic de souris direct, sans déplacement du focus,
# y tombait : « choisir new_session » réussi au banc, écran resté sur le bilan (sessions, souris, 3 décembre). L'engine
# écrit GARDE_BILAN quand il ignore un appui ; le banc le note (INFO), attend la fin de la garde et rejoue le geste.
GARDE_BILAN = r"Bilan : appui \S+ ignoré"
GARDE_BILAN_S = 1.6
WAIT_SLICE_S = 0.5
SESSION_START_S = 120.0   # `end_session` : attente de la séance partie (départ du dernier `start`, décor compris)
# Décor du départ (lot DB-PC, 5 décembre) : après `start`, le core attend que l'engine ait dessiné le décor du parcours
# (étape « decor » du départ au pédalage, lot O36) ; mesuré sur le PC en medium, banc des menus complet de la nuit du
# 4 au 5/12 : 9 à 16 s au clavier et au Click, plus de 23 s à la souris (passage annulé). Les vérifications du journal
# du core qui suivent un départ (« -> RUNNING » en 20 s, « Course : 11 adversaires » en 15 s, « Mode WTF » en 10 s)
# comptaient ce décor dans leur délai : 9 passages souris en échec sans défaut du jeu. Elles attendent donc d'abord
# la fin de l'étape « decor » (DECOR_DEPART_S au plus, × ralentissement du rendu), puis leur propre délai.
DEPART_DEBUT = r"Départ au pédalage : attente"
DEPART_DECOR_FINI = r"Départ : étape decor -> |Départ annulé|Séance : READY -> "
DECOR_DEPART_S = SESSION_START_S
COURT_S, LONG_S, FLOU_S = 0.15, 1.1, 0.7
# Écart entre le relâchement d'un appui au Click et l'appui suivant : le core ignore un même événement
# revenu dans les ClickPair.DEDUP_S (relais du boîtier « − », 5 à 40 ms plus tard) ; en dessous, deux
# « + » enchaînés n'en font qu'un.
CLICK_GAP_S = ClickPair.DEDUP_S + 0.1
# Touches et gestes de souris simulés accusés par l'engine (« [test] recu id=N », lot TI2) : renvoi du même message
# toutes les TEST_ACK_S sans accusé, TEST_ACK_MAX_S (× ralentissement du rendu) au plus.
TEST_ACK_S = 2.0
TEST_ACK_MAX_S = 30.0
# Touche simulée (voie clavier) : un seul datagramme UDP vers le port des trames `state`. Pendant un blocage du fil
# principal de l'engine (gels du monde ouvert, bancs rGL2 du 24/11 : « engine muet 14,5 s »), le tampon du noyau se
# remplit de trames `state` et le datagramme de la touche peut être perdu. Un geste non reçu dit maintenant si
# l'engine a accusé la touche (« [test] key done=<touche> ») : sans accusé, c'est le banc qui l'a perdue (lot GF8,
# fil « Fiabiliser les outils de banc »). Pas de renvoi aveugle : au cloud (1 à 3 images/s), une touche tardive renvoyée
# faisait un double appui (trains #1170 et #1172 du 27-28/11). Depuis le lot TI2, chaque touche ou geste de souris
# porte un `test_id` accusé par l'engine dès sa lecture ; le même message est renvoyé sans accusé et l'engine en
# ignore les copies (`send_gesture`).

# Un seul tableau bouton → geste : événement du Click -> (bouton du Click V2 simulé, durée en s),
# (touche Godot, Maj, durée en ms), geste de souris (None : pas de geste, repli au clavier). « − » au Click : bouton
# B du boîtier droit, qui marche aussi avec un seul boîtier relié (le gauche se tait sans déblocage Zwift).
GESTES: dict[str, dict[str, Any]] = {
    "PLUS_SHORT": {"click": ("+", COURT_S), "clavier": ("Plus", False, 150), "souris": "wheel_down"},
    "PLUS_LONG": {"click": ("+", LONG_S), "clavier": ("Plus", False, 1100), "souris": None},
    "PLUS_UNCLEAR": {"click": ("+", FLOU_S), "clavier": ("Plus", False, 700), "souris": None},
    "MINUS_SHORT": {"click": ("B", COURT_S), "clavier": ("Minus", False, 150), "souris": "wheel_up"},
    "MINUS_LONG": {"click": ("B", LONG_S), "clavier": ("Minus", False, 1100), "souris": None},
    "MINUS_UNCLEAR": {"click": ("B", FLOU_S), "clavier": ("Minus", False, 700), "souris": None},
    "A_SHORT": {"click": ("A", COURT_S), "clavier": ("A", False, 150), "souris": None},
    "A_LONG": {"click": ("A", LONG_S), "clavier": ("A", False, 1100), "souris": "click"},
    "Y_SHORT": {"click": ("Y", COURT_S), "clavier": ("Y", False, 150), "souris": "right"},
    "Z_SHORT": {"click": ("Z", COURT_S), "clavier": ("Z", False, 150), "souris": None},
    "Z_LONG": {"click": ("Z", LONG_S), "clavier": ("Z", False, 1100), "souris": None},
    "LEFT_SHORT": {"click": ("LEFT", COURT_S), "clavier": ("Left", False, 150), "souris": None},
    "RIGHT_SHORT": {"click": ("RIGHT", COURT_S), "clavier": ("Right", False, 150), "souris": None},
    "UP_SHORT": {"click": ("UP", COURT_S), "clavier": ("Up", False, 150), "souris": None},
    "DOWN_SHORT": {"click": ("DOWN", COURT_S), "clavier": ("Down", False, 150), "souris": None},
}

READY = {"trainer": {"appear_at": 0.3, "connect_delay_s": 0.3},
         "click": {"appear_at": 0.5, "connect_delay_s": 0.3},
         "hr": {"appear_at": 0.5, "connect_delay_s": 0.2}, "events": []}
# Boîtier « − » qui n'apparaît jamais : un seul boîtier relié (unilatéral).
UNILATERAL = {**READY, "click": {"appear_at": 0.5, "connect_delay_s": 0.3, "minus": {"appear_at": 100000}}}
APPAREILS = {"prets": READY, "unilateral": UNILATERAL}
# Réglages de départ du banc (le scénario peut les changer) : rendu léger sous Xvfb, fenêtre et non plein écran.
# `depart.echauffement_min` 0 : pas d'échauffement avant les courses (lot EL1) ; le scénario `elimination` le remet
# par son en-tête `config`.
BASE_CONFIG = {"render.quality": "low", "render.display": "windowed", "depart.echauffement_min": 0}


def config_matches(got: Any, want: Any, start: Any) -> bool:
    """Valeur lue dans config.toml pour une étape `config` : "*" présente, "≠départ" présente et différente de la
    valeur écrite au lancement (`start`), sinon égale à `want`."""
    if want == "*":
        return got is not None
    if want == "≠départ":
        return got is not None and got != start
    return got == want

def pick_item(st: dict[str, Any], pattern: str, last: bool = False) -> str | None:
    """Élément actif de l'écran dont l'identifiant répond au motif `pattern` : le premier, ou le dernier si `last`
    (ex. la date la plus lointaine de la classique, qui ne s'ouvre jamais le jour du banc ; fil du 5 décembre)."""
    found = [it["id"] for it in st.get("items", []) if it["enabled"] and fnmatch.fnmatchcase(it["id"], pattern)]
    if not found:
        return None
    return found[-1] if last else found[0]


STEP_KEYS = {"appui", "choisir", "aller", "touche", "maj", "duree_ms", "souris", "element", "point", "click",
             "duree_s", "ecran", "monde", "titre", "groupe", "contient", "absent", "focus", "elements", "statut", "edition",
             "menu_cache", "config", "journal", "motif", "fichier", "existe", "sortie", "commande", "args",
             "attendre", "distance_km", "capture", "relancer", "delai", "voies", "note", "nombre",
             "depart_monde_ouvert", "transitoire", "si_ecran", "dernier"}
HEAD_KEYS = {"description", "voies", "appareils", "config", "entrainement", "telechargements", "plans", "fichiers", "archives",
             "compilateur", "velodrome", "grand_prix_parcours", "parcours_copies", "reseau", "caches_reels", "etapes",
             "course_interrompue", "seances_courbe", "demo_jeu", "recette"}


def descendants(pid: int) -> list[int]:
    """Processus descendants de `pid` (lus dans /proc), les plus profonds d'abord."""
    children: dict[int, list[int]] = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = stat.read_text().rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            continue
        children.setdefault(int(fields[1]), []).append(int(stat.parent.name))
    out: list[int] = []
    todo = [pid]
    while todo:
        for child in children.get(todo.pop(), []):
            out.append(child)
            todo.append(child)
    return out[::-1]


def threads_of(pid: int) -> list[str]:
    """Fils d'un processus lus dans /proc, sans débogueur (ptrace refusé hors des ancêtres) : « nom (état, attente
    dans le noyau) », regroupés avec leur nombre. Dit où un processus bloqué attend (fermeture de l'engine)."""
    counts: dict[str, int] = {}
    for task in sorted(Path(f"/proc/{pid}/task").glob("[0-9]*")):
        try:
            name = (task / "comm").read_text().strip()
            state = (task / "stat").read_text().rsplit(")", 1)[1].split()[0]
            wchan = (task / "wchan").read_text().strip() or "-"
        except (OSError, IndexError):
            continue
        key = f"{name} ({state}, {wchan if wchan != '0' else '-'})"
        counts[key] = counts.get(key, 0) + 1
    return [f"{k} ×{n}" if n > 1 else k for k, n in counts.items()]


def write_grand_prix_routes(routes: Path) -> None:
    """Parcours d'essai du Grand Prix (lot GP13) : `gp-ligne` (démo de 5 km en ligne) et `gp-boucle` (piste de 250 m
    en boucle), copiés et étiquetés « grandprix ». Lot GPL1 : seule la boucle est un parcours du mode (absente de la
    liste générale) ; la ligne étiquetée reste un parcours libre (absente de la liste du mode)."""
    from openride_core.velodrome import write_velodrome

    shutil.copytree(ENGINE_DIR / "demo" / "demo.world", routes / "gp-ligne.world")
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(write_velodrome(Path(tmp)), routes / "gp-boucle.world")
    for rid, name in (("gp-ligne", "Course en ligne (essai)"), ("gp-boucle", "Boucle (essai)")):
        mpath = routes / f"{rid}.world" / "manifest.json"
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        manifest["name"] = name
        manifest["library"] = {**(manifest.get("library") or {}), "name": name, "tags": ["grandprix"]}
        mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# Caches de rendu de Godot et du pilote graphique, rangés dans le HOME (lot ML2) : shaders compilés, pipelines Vulkan,
# cache de Mesa et de NVIDIA. Le HOME du banc étant neuf, chaque passage partait à froid (15 s de compilation au
# premier rendu sur le PC, banc rML2 du 17 novembre) ; `--caches-rendu DOSSIER` les garde d'un passage à l'autre.
RENDER_CACHES = (".local/share/godot/app_userdata/OpenRide Engine/shader_cache",
                 ".local/share/godot/app_userdata/OpenRide Engine/vulkan", ".cache/mesa_shader_cache", ".cache/nvidia")


def copy_render_caches(src_home: Path, dst_home: Path) -> int:
    """Copie les caches de rendu (RENDER_CACHES) de `src_home` vers `dst_home` ; renvoie le nombre de dossiers copiés."""
    n = 0
    for rel in RENDER_CACHES:
        if (src_home / rel).is_dir():
            shutil.copytree(src_home / rel, dst_home / rel, dirs_exist_ok=True)
            n += 1
    return n


def render_caches_empty(saved: Path | None) -> bool:
    """Vrai si ce passage part sans cache de rendu (pas de `--caches-rendu`, ou dossier encore sans fichier) : il
    compilera tout, comme un premier lancement. Même règle que `sim_bench.caches_empty` (lot BF1), lot BF2."""
    if saved is None:
        return True
    return not any(p.is_file() for rel in RENDER_CACHES if (saved / rel).is_dir() for p in (saved / rel).rglob("*"))


def probe_paths(cmd: list[str]) -> list[Path]:
    """Fichiers de la sonde (`--perf-probe=CHEMIN`) passés à l'engine."""
    return [Path(c.split("=", 1)[1]) for c in cmd if c.startswith("--perf-probe=")]


def write_demo_copies(routes: Path, n: int) -> None:
    """`n` copies de la démo (« Copie 01 »…), parcours libres : liste des parcours aussi longue que celle du pack
    des cols, sans le compilateur (lot ML2)."""
    for i in range(1, n + 1):
        rid, name = f"copie-{i:02d}", f"Copie {i:02d}"
        shutil.copytree(ENGINE_DIR / "demo" / "demo.world", routes / f"{rid}.world")
        mpath = routes / f"{rid}.world" / "manifest.json"
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        manifest["name"] = name
        mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_archive(path: Path, members: dict[str, Any]) -> None:
    """Archive `.zip` d'un scénario (`archives`) : `"@dossier": "chemin/du/dépôt"` y range ce dossier (sous son
    nom), les autres clés sont des fichiers texte (ou JSON) qui remplacent ceux du dossier."""
    import zipfile

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        folder = members.get("@dossier")
        texts = {k: v for k, v in members.items() if k != "@dossier"}
        if folder:
            src = ENGINE_DIR.parent / folder
            for f in sorted(src.rglob("*")):
                arc = f"{src.name}/{f.relative_to(src)}"
                if f.is_file() and arc not in texts:
                    zf.write(f, arc)
        for arc, content in texts.items():
            zf.writestr(arc, content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))



HELLO_ACK_S = 40.0   # attente du hello_ack de l'engine (7 s d'habitude en CI)


def hello_diagnostic(engine: Any, core: Any, waited_s: float) -> str:
    """Pourquoi l'engine n'a pas répondu : processus vivant ou code de sortie, hello vu par le core, nombre de lignes
    et dernières lignes de son journal (planté, bloqué au chargement, ou hello perdu)."""
    rc = engine.p.poll()
    etat = "engine encore vivant" if rc is None else f"engine arrêté (code {rc})"
    vu = core is not None and bool(core.matching(r"Reçu 'hello' de l'engine"))
    lignes = [line for _, line in engine.lines if line.strip()]
    fin = " | ".join(line.strip()[:120] for line in lignes[-3:]) or "journal vide"
    return (f"{etat} après {waited_s:.0f} s ; hello {'reçu' if vu else 'jamais reçu'} par le core ; "
            f"{len(lignes)} ligne(s) au journal de l'engine, dernières : {fin}")


class ScenarioError(Exception):
    """Scénario illisible ; le message dit où."""


OPEN_WORLD_READY = "Monde ouvert prêt"
START_KEYS = {"recherche", "contient", "cap"}


def open_world_start(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Étapes du départ du monde ouvert (gabarit `depart_monde_ouvert`), de l'accueil à la séance en route.

    Lot W18 : après « Démarrer » sur l'écran du cap et le préchargement, le menu se ferme et l'engine envoie `start`
    lui-même (départ au pédalage, lot O36) : ni accueil, ni « Session libre », ni écran Prêt."""
    search = str(spec["recherche"])
    keys = [{"voies": ["clavier"], "touche": "Space" if c == " " else c} for c in search]
    return [
        {"ecran": "home", "delai": 15},
        {"choisir": "open_world"},
        {"monde": "globe", "delai": 10},
        *keys,
        {"note": "Recherche par nom : bases OSM du cache réel, sinon Nominatim (réseau) ; aucune coordonnée dans le dépôt",
         "monde": "search", "contient": [str(spec.get("contient", search))], "delai": 60},
        {"touche": "Enter"},
        {"monde": "map", "absent": ["Chargement de la carte"], "delai": 90},
        {"capture": "carte"},
        {"touche": "Enter"},
        {"monde": "setup", "contient": ["Cap :"], "delai": 30},
        *spec.get("cap", []),
        {"capture": "cap"},
        {"touche": "Enter"},
        {"note": "Monde ouvert préchargé : route engagée, séance prête (attendu avant la fermeture du menu, qui en "
                 "dépend : 300 s fixes ne suffisaient pas en montagne, Grenoble du 26/11)",
         "journal": "core", "motif": OPEN_WORLD_READY, "delai": 900},
        {"monde": False, "delai": 60},
        {"note": "Lot W18 : le monde prêt, l'engine envoie start de lui-même (départ au pédalage)",
         "journal": "core", "motif": "Commande start ", "delai": 60},
        {"attendre": 2},
        {"capture": "depart"},
        {"note": "Départ au pédalage : le cycliste simulé roule à 180 W", "journal": "core", "motif": "-> RUNNING",
         "delai": 120},
    ]


def _check_step(name: str, where: str, step: dict[str, Any]) -> None:
    unknown = set(step) - STEP_KEYS
    if unknown:
        raise ScenarioError(f"{name}, {where} : clés inconnues {sorted(unknown)}")
    evs = step.get("appui", [])
    for ev in [evs] if isinstance(evs, str) else evs:
        if ev not in GESTES:
            raise ScenarioError(f"{name}, {where} : événement {ev!r} inconnu")
    if step.get("journal") and OPEN_WORLD_READY in str(step.get("motif", "")):
        raise ScenarioError(f"{name}, {where} : départ du monde ouvert recopié : utiliser l'étape depart_monde_ouvert")


def expand_steps(name: str, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Étapes du scénario contrôlées, gabarit `depart_monde_ouvert` développé (`voies` de l'étape gabarit gardées)."""
    out: list[dict[str, Any]] = []
    for i, step in enumerate(steps):
        where = f"étape {i + 1}"
        _check_step(name, where, step)
        if "depart_monde_ouvert" not in step:
            out.append(step)
            continue
        spec = step["depart_monde_ouvert"]
        if set(step) - {"depart_monde_ouvert", "voies", "note"} or not isinstance(spec, dict) \
                or set(spec) - START_KEYS or not str(spec.get("recherche", "")).strip():
            raise ScenarioError(f"{name}, {where} : depart_monde_ouvert attend {{recherche, contient, cap}} seuls")
        for k, sub in enumerate(spec.get("cap", [])):
            _check_step(name, f"{where}, cap {k + 1}", sub)
            if "depart_monde_ouvert" in sub:
                raise ScenarioError(f"{name}, {where} : depart_monde_ouvert dans son propre cap")
        for sub in open_world_start(spec):
            if "voies" in step:
                sub = {**sub, "voies": [v for v in sub.get("voies", step["voies"]) if v in step["voies"]]}
            out.append(sub)
    return out


def load_scenario(path: Path) -> dict[str, Any]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ScenarioError(f"{path.name} : lecture impossible : {exc}") from None
    unknown = set(doc) - HEAD_KEYS
    if unknown:
        raise ScenarioError(f"{path.name} : clés inconnues {sorted(unknown)}")
    if doc.get("appareils", "prets") not in APPAREILS:
        raise ScenarioError(f"{path.name} : appareils {doc['appareils']!r} inconnus ({', '.join(APPAREILS)})")
    for v in doc.get("voies", VOIES):
        if v not in VOIES:
            raise ScenarioError(f"{path.name} : voie {v!r} inconnue")
    doc["etapes"] = expand_steps(path.name, doc.get("etapes", []))
    return doc


def scenarios() -> dict[str, Path]:
    return {p.stem: p for p in sorted(SCENARIOS_DIR.glob("*.json"))}


def toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(str(v), ensure_ascii=False)


def config_text(values: dict[str, Any]) -> str:
    sections: dict[str, list[str]] = {}
    for key, v in values.items():
        section, name = key.rsplit(".", 1)
        sections.setdefault(section, []).append(f"{name} = {toml_value(v)}")
    return "".join(f"\n[{s}]\n" + "\n".join(lines) + "\n" for s, lines in sections.items())


def config_get(data: dict[str, Any], key: str) -> Any:
    node: Any = data
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


class Run:
    """Un scénario joué sur une voie : core et engine lancés, gestes, vérifications et captures."""

    def __init__(self, args: argparse.Namespace, name: str, doc: dict[str, Any], voie: str, out: Path) -> None:
        self.args, self.name, self.doc, self.voie, self.out = args, name, doc, voie, out
        self.report = Report()
        self.shots: list[dict[str, Any]] = []
        self.replis = 0
        self.replis_par: dict[str, int] = {}   # repli clavier de la voie souris, par événement
        self._geste_t = 0.0                    # début du dernier geste brut `souris` (étape `journal` + `nombre`)
        self.state_port = self.cmd_port = 0
        self.engine: BenchProc | None = None
        self.core: BenchProc | None = None
        self.tmp = self.home = self.config = self.control = self.routes = Path()
        self._req = 0
        self.last: dict[str, Any] = {}
        self.silent_s = 0.0   # silences de l'engine comptés depuis le début du passage (wait_engine)
        self.duration_s = 0.0
        self._click_free = 0.0   # instant où le Click simulé peut recevoir l'appui suivant (CLICK_GAP_S)
        self._chose_t = -1.0   # instant du dernier « choisir » (diagnostic d'un écran manqué après lui)
        self._test_id = 0   # identifiant des touches et gestes de souris simulés (accusé et renvoi, lot TI2)

    # --- dialogue avec l'engine -------------------------------------------------------------

    def _send(self, msg: dict[str, Any]) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.sendto(json.dumps(msg).encode(), ("127.0.0.1", self.state_port))

    def send_gesture(self, msg: dict[str, Any]) -> None:
        """Touche ou geste de souris simulé (lot TI2) : un `test_id` ; même message renvoyé toutes les TEST_ACK_S
        (silences de l'engine non comptés) tant que l'engine n'a pas écrit « [test] recu id=N ». Pendant un gel de
        l'engine, le tampon UDP déborde de trames `state` et le seul datagramme se perdait (« souris wheel_down :
        sans réponse », main du 2 et du 3/12). L'engine ignore les copies d'un id déjà reçu : pas de double appui,
        contrairement au renvoi aveugle retiré au lot GF8."""
        assert self.engine is not None
        self._test_id += 1
        msg = dict(msg, test_id=self._test_id)
        pattern = rf"\[test\] recu id={self._test_id}\b"
        t0 = now()
        deadline = t0 + TEST_ACK_MAX_S * self.slowdown()
        sends = 0
        while True:
            self._send(msg)
            sends += 1
            if self.wait_engine(pattern, TEST_ACK_S, t0) is not None:
                break
            if now() >= deadline or self.engine.p.poll() is not None:
                self.report.check(None, "geste simulé sans accusé de l'engine",
                                  f"{msg.get('action')} {msg.get('key', msg.get('kind', ''))} : {sends} envoi(s)")
                return
        if sends > 1:
            self.report.check(None, "geste simulé renvoyé", f"{msg.get('action')} {msg.get('key', msg.get('kind', ''))} : "
                                                           f"accusé après {sends} envois ({now() - t0:.1f} s)")

    def slowdown(self) -> float:
        """Délais des étapes allongés sous Vulkan logiciel (rendu_jeu.slowdown : 1 à 3 images/s au cloud)."""
        if self.engine is None:
            return 1.0
        return rendu_jeu.slowdown("\n".join(m.group(0) for _, m in self.engine.matching(r"^Vulkan .*$")))

    def wait_engine(self, pattern: str, delay: float, after: float) -> tuple[float, re.Match[str]] | None:
        """Ligne du journal de l'engine écrite après `after` qui correspond à `pattern`, attendue `delay` secondes
        sans compter les silences de l'engine (ENGINE_SILENT_S au plus) ; None si elle ne vient pas."""
        assert self.engine is not None
        deadline = now() + delay
        silent = 0.0
        while True:
            t = now()
            got = self.engine.wait_for(pattern, WAIT_SLICE_S, after=after)
            if got is not None or self.engine.p.poll() is not None:
                break
            last = self.engine.lines[-1][0] if self.engine.lines else self.engine.t_start
            if now() - last >= SILENCE_GAP_S:
                silent += now() - t
            if now() >= deadline + min(silent, ENGINE_SILENT_S):
                break
        self.silent_s += silent
        return got

    def state(self, timeout: float = 10.0) -> dict[str, Any]:
        """État des menus (message de test `menu_state`) ; {} si l'engine ne répond pas. Une demande restée sans
        réponse alors que l'engine écrit encore est redemandée une fois (fil du 3 décembre : ligue_palmares à la
        souris, fil principal gelé 6 s après la molette, demande envoyée pendant le gel jamais servie, écran
        pourtant juste ; même forme que les « engine muet » des Records, de l'Historique et de la Collection en CI)."""
        assert self.engine is not None
        for essai in (1, 2):
            self._req += 1
            req = f"{self.voie}-{self._req}"
            t = now()
            self._send({"type": "_test", "action": "menu_state", "req": req})
            got = self.wait_engine(r"\[test\] menu_state (\{.*\"req\":\"" + re.escape(req) + r"\".*\})$", timeout, t)
            if got is not None or essai == 2 or self.engine.p.poll() is not None or timeout < STATE_RETRY_MIN_S:
                break
            self.report.check(None, "état du menu sans réponse", f"demande {req} perdue, redemandée")
        self.last = json.loads(got[1].group(1)) if got else {}
        return self.last

    def wait_distance(self, km: float, delay: float) -> None:
        """Attend que le cycliste ait atteint `km` sur la route de la séance (`s_m` de `menu_state`, position
        sur la route engagée en monde ouvert) ; captures en distance des recettes de balade."""
        deadline = now() + delay
        s = 0.0
        while now() < deadline and self.engine is not None and self.engine.p.poll() is None:
            s = float(self.state().get("s_m") or 0.0)
            if s >= km * 1000.0:
                break
            time.sleep(DISTANCE_POLL_S)
        self.check(s >= km * 1000.0, f"cycliste à {km:g} km", f"{s / 1000.0:.2f} km")

    def silence(self, since: float) -> str:
        """Mention du rapport pour les silences de l'engine comptés depuis `since` (valeur de self.silent_s)."""
        return f" (engine muet {self.silent_s - since:.1f} s)" if self.silent_s - since >= SILENCE_GAP_S else ""

    def capture(self, tag: str, why: str = "") -> dict[str, Any]:
        assert self.engine is not None
        path = (self.out / f"{len(self.shots):02d}_{tag}.png").resolve()
        t = now()
        self._send({"type": "_test", "action": "screenshot", "path": str(path), "tag": tag})
        ok = self.wait_engine(r"\[test\] screenshot \{", 8.0, t) is not None
        st = self.state()
        info = {"tag": tag, "file": path.name if ok else "", "why": why, "screen": st.get("screen", ""),
                "title": st.get("title", ""), "rows": [r["text"] for r in st.get("rows", [])], "hint": st.get("hint", "")}
        self.shots.append(info)
        return info

    def wait_session_started(self, timeout: float) -> None:
        """Avant `end_session` : attend que la séance lancée par le dernier départ soit partie (RUNNING ou PAUSED, ou
        déjà finie). Le core ignore `end_session` en READY et, pendant le départ au pédalage (lot O36), le prend pour
        une annulation : retour à l'écran Prêt au lieu du bilan. Sur la CI, la préparation du décor peut tenir le
        départ plus de 40 s (Grand Prix de `bots_elo`, trains #1050 et #1062) : une attente fixe ne suffit pas."""
        assert self.core is not None
        starts = self.core.matching(r"Commande (start|start_run|start_open_world) ")
        if not starts:
            return
        t0 = starts[-1][0]
        got = self.core.wait_for(r"Séance : \S+ -> (RUNNING|PAUSED|FINISHED|ERROR)\b", timeout, after=t0)
        detail = got[1].group(0) if got else f"absente après {timeout:.0f} s"
        if got is None:
            depart = [line for _, line in list(self.core.lines) if "Départ" in line]
            if depart:
                detail += " ; " + depart[-1].split(" core ", 1)[-1]
        self.check(got is not None, "séance partie avant end_session", detail)

    def wait_departure_decor(self) -> float:
        """Attend la fin de l'étape « decor » du dernier départ au pédalage s'il est en cours (DECOR_DEPART_S au plus,
        × ralentissement du rendu) ; durée attendue, 0 sans départ en cours. Le délai d'une vérification du journal
        du core qui suit un départ ne compte ainsi que ce qui vient après le décor (mesures du 5 décembre)."""
        assert self.core is not None
        debuts = self.core.matching(DEPART_DEBUT)
        if not debuts:
            return 0.0
        t0 = debuts[-1][0]
        if any(t >= t0 for t, _ in self.core.matching(DEPART_DECOR_FINI)):
            return 0.0
        t = now()
        self.core.wait_for(DEPART_DECOR_FINI, DECOR_DEPART_S * self.slowdown(), after=t0)
        return now() - t

    def check(self, ok: bool, label: str, measure: str) -> bool:
        self.report.check(ok, label, measure)
        if not ok and self.engine is not None and self.engine.p.poll() is None:
            self.capture(f"echec_{len(self.shots):02d}", f"{label} : {measure}")
        return ok

    # --- gestes ----------------------------------------------------------------------------

    def _received(self, ev: str, t: float, hold_s: float, menu_shown: bool, voie: str = "") -> bool:
        """Attend la ligne de l'engine qui prouve que le geste est arrivé (bip, appui ambigu, souris)."""
        assert self.engine is not None
        if not menu_shown and ev == "Y_SHORT":
            return True   # Y en séance : pause demandée par le core, sans relais à l'engine
        pattern = r"Appui ambigu : " + ev if ev.endswith("_UNCLEAR") else r"(Bip|Souris) : " + ev
        since = self.silent_s
        got = self.wait_engine(pattern, hold_s + 10.0, t)
        return got is not None or self.check(False, f"{ev} reçu par l'engine ({self.voie})",
                                             f"aucune ligne « {pattern} »" + self.silence(since)
                                             + (self.key_note(ev, t) if (voie or self.voie) == "clavier" else ""))

    def key_note(self, ev: str, t: float) -> str:
        """Voie clavier : la touche a-t-elle été accusée par l'engine ? Sans accusé, le datagramme de la touche a été
        perdu par le banc (outil, souvent pendant un blocage de l'engine), pas par le jeu (lot GF8)."""
        key = GESTES[ev]["clavier"][0]
        done = [x for x, _ in self.engine.matching(r"\[test\] key done=" + re.escape(key) + r" ") if x >= t]
        return " ; touche accusée par l'engine, perdue après" if done else \
            " ; touche jamais accusée par l'engine : perdue par le banc (outil), pas par le jeu"

    def garde_bilan(self, label: str, play: Callable[[], bool]) -> bool:
        """Joue `play` ; sur « Fin de séance », si l'engine a ignoré l'appui (GARDE_BILAN), le rejoue une fois après la
        garde. Hors du bilan, aucune attente de plus."""
        assert self.engine is not None
        if self.last.get("screen") != "summary":
            return play()
        t = now()
        ok = play()
        if self.engine.wait_for(GARDE_BILAN, 0.3, after=t) is None:
            return ok
        self.report.check(None, f"{label} : appui ignoré par la garde du bilan",
                          f"rejoué après {GARDE_BILAN_S:.1f} s ({self.voie})")
        time.sleep(GARDE_BILAN_S)
        self.state()
        return play()

    def gesture(self, ev: str) -> bool:
        return self.garde_bilan(ev, lambda: self._gesture(ev))

    def _gesture(self, ev: str) -> bool:
        """Joue l'événement `ev` par la voie du passage (repli au clavier sans geste de souris)."""
        assert self.engine is not None
        g = GESTES[ev]
        menu_shown = bool(self.last.get("visible", True))
        voie = self.voie
        if voie == "souris" and (g["souris"] is None or not menu_shown):
            voie = "clavier"
            self.replis += 1
            self.replis_par[ev] = self.replis_par.get(ev, 0) + 1
        t = now()
        if voie == "click":
            button, hold = g["click"]
            time.sleep(max(self._click_free - now(), 0.0))
            t = now()
            with self.control.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"action": "press", "button": button, "duration_s": hold}) + "\n")
            self._click_free = t + hold + CLICK_GAP_S
        elif voie == "clavier":
            key, shift, hold_ms = g["clavier"]
            hold = hold_ms / 1000.0
            self.send_gesture({"type": "_test", "action": "key", "key": key, "shift": shift, "hold_ms": hold_ms})
        else:
            hold = 0.0
            item = ""
            if g["souris"] == "click":
                item = self.settled_focus(5.0 * self.slowdown())
                if not item:
                    return self.check(False, "A_LONG à la souris : élément sous le focus",
                                      f"aucun focus sur l'écran « {self.last.get('screen', '')} » (menu en cours de mise à jour)")
            self.send_gesture({"type": "_test", "action": "mouse", "kind": g["souris"], "item": item})
            if g["souris"] == "click":
                got = self.wait_engine(r"Souris : clic sur|\[test\] mouse hidden", CLICK_WAIT_S * self.slowdown(), t)
                self.state()
                return (got is not None and "clic sur" in got[1].group(0)) or self.check(
                    False, f"A_LONG à la souris : clic sur « {item} »", got[1].group(0) if got else "sans réponse")
        ok = self._received(ev, t, hold, menu_shown, voie)
        self.state()
        return ok

    def settled_focus(self, delay: float) -> str:
        """Élément sous le focus d'un menu posé (lot BM2). Un écran reconstruit après une réponse du core (écran Prêt
        du vélodrome après le choix de l'épreuve) n'a un instant aucun focus : cliquer sur l'état lu à ce moment-là
        visait le centre de l'écran (« clic sur «  » : sans réponse », #1093 et #953). On relit l'état jusqu'à ce que
        le focus soit revenu, `delay` secondes au plus, silences de l'engine non comptés (wait_engine)."""
        deadline = now() + delay
        since = self.silent_s
        st = self.last
        while True:
            if st.get("focus_id"):
                return str(st["focus_id"])
            if now() >= deadline + min(self.silent_s - since, ENGINE_SILENT_S):
                return ""
            time.sleep(0.15)
            st = self.state()

    def settled_items(self, item: str, delay: float) -> dict[str, Any]:
        """État d'un menu posé qui montre `item` avec un focus (lot BM2) : une liste remplie par une réponse du core
        (écran « Contenus » juste ouvert, #1108 : « choisir « content:starter » : focus «  » ») n'a d'abord ni
        éléments ni focus. Relu jusqu'à `delay` secondes, silences de l'engine non comptés ; le dernier état sinon."""
        deadline = now() + delay
        since = self.silent_s
        while True:
            st = self.state()
            ids = [it["id"] for it in st.get("items", []) if it["enabled"]]
            if (item in ids and st.get("focus_id") in ids) or now() >= deadline + min(self.silent_s - since,
                                                                                     ENGINE_SILENT_S):
                return st
            time.sleep(0.15)

    def move_focus(self, item: str) -> bool:
        """Focus sur l'élément `item` par appuis courts sur + ou − (le plus court chemin, la liste boucle)."""
        self.settled_items(item, 5.0 * self.slowdown())
        for _ in range(40):
            st = self.state()
            if st.get("focus_id") == item:
                return True
            items = [it for it in st.get("items", []) if it["enabled"]]
            ids = [it["id"] for it in items]
            if item not in ids or st.get("focus_id") not in ids:
                return False
            fi, ti, n = ids.index(st["focus_id"]), ids.index(item), len(ids)
            if not self.gesture("PLUS_SHORT" if (ti - fi) % n <= (fi - ti) % n else "MINUS_SHORT"):
                return False
        return False

    def _mouse_click(self, item: str) -> bool:
        t = now()
        self.send_gesture({"type": "_test", "action": "mouse", "kind": "click", "item": item})
        got = self.wait_engine(r"Souris : clic sur " + re.escape(item) + r"$", CLICK_WAIT_S * self.slowdown(), t)
        self.state()
        return got is not None

    def choose(self, item: str, last: bool = False) -> bool:
        assert self.engine is not None
        self._chose_t = now()
        st = self.state()
        if "*" in item:   # motif (ex. « b:*_semaine ») : premier élément actif dont l'identifiant y répond
            found = pick_item(st, item, last)
            if found is None:
                return False
            item = found
        if self.voie == "souris" and any(r["id"] == item for r in st.get("rows", [])):
            return self.garde_bilan(f"clic sur « {item} »", lambda: self._mouse_click(item))
        return self.move_focus(item) and self.gesture("A_LONG")

    # --- vérifications ---------------------------------------------------------------------

    def _screen_ok(self, st: dict[str, Any], step: dict[str, Any]) -> list[str]:
        """Écarts entre l'état `st` et ce qu'attend l'étape (liste vide : tout va)."""
        bad = []
        if not st:
            return ["engine sans réponse"]
        text = " | ".join([st.get("status", "")] + [f"{it['label']} — {it['detail']}" if it["detail"] else it["label"]
                                                     for it in st.get("items", [])] + [st.get("devices", ""), st.get("card", "")]
                         + [st.get("world_menu", {}).get(k, "") for k in ("body", "help", "hint")])
        if "menu_cache" in step:
            if st.get("visible") == bool(step["menu_cache"]):
                bad.append(f"menu {'visible' if st.get('visible') else 'caché'}")
            return bad
        if "ecran" in step:
            if not st.get("visible") and not st.get("world_menu", {}).get("visible"):
                bad.append("menu caché")
            if st.get("screen") not in ([step["ecran"]] if isinstance(step["ecran"], str) else step["ecran"]):
                bad.append(f"écran « {st.get('screen')} »")
            if st.get("visible") and st.get("markers"):   # 2.0.1 : arche de départ lue à travers le menu
                bad.append("portiques des segments visibles derrière le menu")
        if "monde" in step:
            world = st.get("world_menu", {})
            if bool(world.get("visible")) != bool(step["monde"]):
                bad.append(f"menu du monde ouvert {'affiché' if world.get('visible') else 'fermé'}")
            elif isinstance(step["monde"], str) and world.get("state") != step["monde"]:
                bad.append(f"monde ouvert : écran « {world.get('state')} »")
        if "titre" in step and st.get("title") != step["titre"]:
            bad.append(f"titre « {st.get('title')} »")
        if "groupe" in step and st.get("group") != step["groupe"]:
            bad.append(f"groupe « {st.get('group')} »")
        if "focus" in step and st.get("focus_id") != step["focus"]:
            bad.append(f"focus sur « {st.get('focus_id')} »")
        if "edition" in step and bool(st.get("editing")) != bool(step["edition"]):
            bad.append(f"édition {st.get('editing')}")
        if "statut" in step and not re.search(step["statut"], st.get("status", "")):
            bad.append(f"ligne d'état « {st.get('status')} »")
        ids = [it["id"] for it in st.get("items", [])]
        for want in step.get("elements", []):
            if want not in ids:
                bad.append(f"élément « {want} » absent")
        for want in step.get("contient", []):
            if want not in text:
                bad.append(f"« {want} » absent")
        for unwanted in step.get("absent", []):
            if unwanted in text:
                bad.append(f"« {unwanted} » présent")
        return bad

    def wait_screen(self, step: dict[str, Any], suivant: dict[str, Any] | None = None) -> None:
        """Attend l'écran de l'étape. Délai allongé sous Vulkan logiciel comme les autres étapes (`slowdown`, lot BM2 :
        il ne l'était pas ici). Étape `transitoire` (écran qui ne dure qu'un instant, « Compilation de … ») : si le
        menu est déjà sur l'écran de l'étape d'écran suivante `suivant`, l'étape est passée (#964 : runner muet 13 s,
        compilation finie avant la première lecture)."""
        deadline = now() + float(step.get("delai", 5.0)) * self.slowdown()
        since = self.silent_s
        while True:
            st = self.state()
            bad = self._screen_ok(st, step)
            if bad and step.get("transitoire") and suivant is not None and not self._screen_ok(st, suivant):
                self.check(True, f"écran {step.get('ecran', '')} (transitoire)",
                           f"déjà passé : écran suivant « {st.get('screen', '')} » atteint" + self.silence(since))
                return
            # Délai de l'étape, silences de l'engine non comptés (wait_engine).
            limit = deadline + min(self.silent_s - since, ENGINE_SILENT_S)
            if not bad or now() >= limit or self.engine.p.poll() is not None:
                break
            time.sleep(0.15)
        what = step.get("ecran") or ("menu caché" if step.get("menu_cache") else
                                     f"monde ouvert {step['monde']}" if "monde" in step else "menu visible")
        detail = ", ".join(f"{k}={step[k]!r}" for k in ("titre", "groupe", "focus", "contient", "elements") if k in step)
        self.check(not bad, f"écran {what}" + (f" ({detail})" if detail else ""),
                   ("; ".join(bad) if bad else f"« {st.get('title', '')} »") + self.silence(since)
                   + (after_choose(self) if bad else ""))

    def on_screen(self, want: str | list[str]) -> bool:
        """Étape `si_ecran` : vrai si le menu est sur cet écran (ou l'un d'eux) à cet instant. Sert aux écrans qui ne
        s'ouvrent qu'une fois selon le profil (première ouverture de la Collection sur un vrai profil copié, 4/12)."""
        screen = self.state().get("screen")
        if screen in ([want] if isinstance(want, str) else want):
            return True
        self.report.check(None, f"étape réservée à l'écran « {want} » sautée", f"écran « {screen} »")
        return False

    def wait_config(self, want: dict[str, Any], delay: float) -> None:
        deadline = now() + delay
        while True:
            try:
                data = tomllib.loads(self.config.read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError) as exc:
                data = {"_erreur": str(exc)}
            bad = {k: config_get(data, k) for k, v in want.items() if not config_matches(config_get(data, k), v,
                                                                                      self.start_config.get(k))}
            if not bad or now() >= deadline:
                break
            time.sleep(0.2)
        self.check(not bad, "config.toml : " + ", ".join(f"{k} = {v!r}" for k, v in want.items()),
                   "lu : " + ", ".join(f"{k} = {v!r}" for k, v in bad.items()) if bad else "OK")

    def wait_exit(self, code: int, delay: float) -> None:
        """Code de sortie de l'engine, avec la règle du lanceur (lot X55) : si Godot ne sort pas ENGINE_SHUTDOWN_S
        après sa ligne de fin (scène libérée, code annoncé), le processus est arrêté et ce code retenu ; le rapport le
        note (INFO) avec les fils de Godot. Sans ligne de fin dans le délai : échec, avec la dernière étape de la
        fermeture écrite par l'engine (« Fermeture : … ») et les fils de Godot, pour savoir où elle attend."""
        assert self.engine is not None
        t0 = now()
        rc = None
        done = None
        while now() < t0 + delay and rc is None:
            rc = self.engine.p.poll()
            got = self.engine.matching(ENGINE_DONE.pattern)
            done = got[-1] if got else None
            if rc is None and done is not None and now() - done[0] >= ENGINE_SHUTDOWN_S:
                break
            time.sleep(0.2)
        if rc is not None:
            if rc in ENGINE_SELF_KILLED:   # lot X58 : sortie immédiate après la ligne de fin, code de la ligne
                time.sleep(0.5)            # la ligne peut être encore dans le tuyau
                got = self.engine.matching(ENGINE_DONE.pattern)
                if got:
                    announced = int(got[-1][1].group(1))
                    self.report.check(announced == code, f"l'engine sort avec le code {code}",
                                      f"code {announced} annoncé, sortie immédiate en {now() - t0:.1f} s")
                    return
            self.report.check(rc == code, f"l'engine sort avec le code {code}", f"code {rc} en {now() - t0:.1f} s")
            return
        threads = self.godot_threads()
        if done is not None and now() - done[0] >= ENGINE_SHUTDOWN_S:
            announced = int(done[1].group(1))
            self.report.check(False if self.args.fermeture_stricte else None,
                              "arrêt de Godot bloqué après la libération de la scène",
                              f"processus arrêté après {ENGINE_SHUTDOWN_S:.0f} s, comme par le lanceur ; fils de Godot : "
                              + ("; ".join(threads) or "introuvables"))
            self.gdb_stacks()
            self.report.check(announced == code, f"l'engine sort avec le code {code}", f"code {announced} annoncé")
            self.stop_engine()
            return
        steps = self.engine.matching(r"Fermeture : (.*)$")
        self.report.check(False, f"l'engine sort avec le code {code}",
                          f"toujours en marche après {delay:.0f} s ; dernière étape : "
                          + (steps[-1][1].group(1) if steps else "aucune ligne « Fermeture : »")
                          + " ; fils de Godot : " + ("; ".join(threads) or "introuvables"))

    def gdb_stacks(self) -> None:
        """Avec --gdb : SIGINT au Godot bloqué, gdb écrit la pile de ses fils puis le tue (pile_gdb.py) ; texte dans
        pile_gdb.txt, résumé (une ligne par fil) au rapport."""
        assert self.engine is not None
        if not self.args.gdb:
            return
        godot = [pid for pid in descendants(self.engine.p.pid)
                 if Path(f"/proc/{pid}/comm").is_file() and Path(f"/proc/{pid}/comm").read_text().startswith("Godot")]
        if godot:
            with contextlib.suppress(ProcessLookupError):
                os.kill(godot[0], signal.SIGINT)
        got = self.engine.wait_for(re.escape(pile_gdb.FIN), 60.0)
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.engine.p.wait(10.0)
        with self.engine._cond:
            text = pile_gdb.extraire([line for _, line in self.engine.lines])
        (self.out / "pile_gdb.txt").write_text(text, encoding="utf-8")
        summary = pile_gdb.resume_pile(text)
        self.report.check(None, "pile gdb de Godot bloqué (pile_gdb.txt)",
                          " | ".join(summary) if got and summary else "pile non écrite par gdb")

    def godot_threads(self) -> list[str]:
        """Fils du processus Godot (sous xvfb-run ou non), aussi écrits dans fils_engine.txt."""
        assert self.engine is not None
        godot = [pid for pid in [self.engine.p.pid, *descendants(self.engine.p.pid)]
                 if Path(f"/proc/{pid}/comm").is_file() and Path(f"/proc/{pid}/comm").read_text().startswith("Godot")]
        threads = threads_of(godot[0]) if godot else []
        (self.out / "fils_engine.txt").write_text("\n".join(threads) + "\n", encoding="utf-8")
        return threads

    # --- lancement -------------------------------------------------------------------------

    def prepare(self) -> None:
        doc = self.doc
        self.out.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="openride-menus-"))
        self.home = self.tmp / "home"
        self.routes = self.home / ".local" / "share" / "openride" / "routes"
        self.routes.mkdir(parents=True)
        # Col du lacet : variante de recette (5 km) des bancs, celle du jeu (40 km) si le scénario le demande (lot DL1)
        demo_dir = ENGINE_DIR / "demo" / ("jeu" if doc.get("demo_jeu") else "") / "demo.world"
        shutil.copytree(demo_dir, self.routes / "demo.world")
        if doc.get("entrainement"):
            wdir = self.home / "OpenRide" / "Workouts"
            wdir.mkdir(parents=True)
            (wdir / "erg_court.zwo").write_text(ERG_SHORT_ZWO, encoding="utf-8")
        if doc.get("velodrome"):   # piste du vélodrome des contenus de départ (lot VD10)
            from openride_core.contents import install_velodromes
            install_velodromes(self.routes)
        if doc.get("grand_prix_parcours"):   # parcours d'essai du Grand Prix (lot GP13), sans le compilateur
            write_grand_prix_routes(self.routes)
        if doc.get("parcours_copies"):   # liste des parcours longue (lot ML2) : copies de la démo
            write_demo_copies(self.routes, int(doc["parcours_copies"]))
        if doc.get("plans"):
            from openride_core.plans import install_builtin
            install_builtin(self.home / "OpenRide" / "Plans", self.home / "OpenRide" / "Workouts")
        if doc.get("telechargements"):
            dl = self.home / "Téléchargements"
            dl.mkdir(parents=True)
            for fname, wname in doc["telechargements"].items():
                (dl / fname).write_text(ERG_SHORT_ZWO.replace("ERG court (banc simulé)", wname), encoding="utf-8")
        for rel, content in doc.get("fichiers", {}).items():
            path = self.home / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False),
                            encoding="utf-8")
        for rel, members in doc.get("archives", {}).items():
            write_archive(self.home / rel, members)
        if doc.get("seances_courbe"):   # séances fabriquées d'un cycliste fictif, FTP 250 W (« Ma puissance », lot PP3)
            from openride_core.tools.courbe_fictive import write_sessions
            write_sessions(self.home / doc["seances_courbe"])
        copy_real_sources(self.args, self.home, self.routes)   # copie d'un vrai profil et de vrais parcours (répétition)
        if self.args.caches_rendu is not None:   # caches de rendu d'un passage précédent (lot ML2)
            copy_render_caches(self.args.caches_rendu, self.home)
        self.state_port, self.cmd_port = free_udp_ports(2)
        self.config = self.tmp / "config.toml"
        # Valeurs écrites au lancement, gardées pour la valeur « ≠départ » des étapes `config` (--qualite change
        # la qualité de départ : un scénario qui la change au menu ne peut pas viser une valeur fixe, 22 novembre).
        self.start_config = {**BASE_CONFIG, **self.real_caches_config(), **doc.get("config", {}),
                             **({"render.quality": self.args.qualite} if self.args.qualite else {})}
        self.config.write_text(f"[ipc]\nport_state = {self.state_port}\nport_commands = {self.cmd_port}\n"
                               + config_text(self.start_config), encoding="utf-8")
        self.control = self.tmp / "click.jsonl"
        scen = {**APPAREILS[doc.get("appareils", "prets")], "control_file": str(self.control)}
        (self.tmp / "scenario.json").write_text(json.dumps(scen), encoding="utf-8")

    def real_caches_config(self) -> dict:
        """Cache du monde ouvert du vrai dossier personnel (en-tête `caches_reels`)."""
        if not self.doc.get("caches_reels"):
            return {}
        return {"open_world.cache_dir": str(open_world_cache_dir()[0])}

    def start(self, n: int = 0) -> bool:
        a = self.args
        env = {**os.environ, "HOME": str(self.home), "PYTHONUNBUFFERED": "1",
               "PYTHONPATH": os.pathsep.join([str(REPO / "core" / "src"), str(REPO / "compiler" / "src")])}
        for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "OPENRIDE_COMPILER"):
            env.pop(k, None)
        if self.doc.get("caches_reels"):
            cache_dir, reel = open_world_cache_dir()
            refus = schema_guard(cache_dir, branch_schema_version()) if reel else None
            if not self.report.check(refus is None, "cache du monde ouvert au schéma de la branche",
                                     refus or f"{cache_dir}{'' if reel else ' (cache séparé)'}"):
                return False
            env.update(real_caches_env())
        if self.doc.get("compilateur") == "doublure":
            env["OPENRIDE_COMPILER"] = shlex.join([sys.executable, str(REPO / "core" / "tests" / "data" / "stub_compiler.py")])
        suffix = f"_{n}" if n else ""
        course = self.doc.get("course_interrompue")
        if course and not n:   # lot RC3 : journal d'une course interrompue, aux heures de ce lancement
            done = subprocess.run([sys.executable, "-m", "openride_core.tools.course_interrompue", "--config",
                                   str(self.config), "--profil", str(course.get("profil", "cycliste-a")),
                                   "--mode", str(course.get("mode", "race")),
                                   "--secondes", str(course.get("secondes", 90))],
                                  env=env, capture_output=True, text=True, timeout=300)
            (self.out / "course_interrompue.log").write_text(done.stdout + done.stderr, encoding="utf-8")
            if not self.report.check(done.returncode == 0, "course interrompue écrite", done.stdout.strip()
                                     or done.stderr.strip()[-300:]):
                return False
        argv = [sys.executable, "-m", "openride_core", "run", "--config", str(self.config), "--trainer", "sim",
                "--input", "sim", "--hr", "sim", "--sim-scenario", str(self.tmp / "scenario.json")]
        self.core = BenchProc("core", argv, env, self.out / f"core{suffix}.log")
        if not self.report.check(self.core.wait_for(r"Core démarré", 20.0) is not None, "démarrage du core",
                                 "« Core démarré »"):
            return False
        cmd = rendu_jeu.godot_cmd([str(a.godot), "--path", str(ENGINE_DIR), "--resolution", "1280x720",
                                   "--audio-driver", "Dummy", *a.engine_arg], a.native, 1280, 720)
        if a.gdb:   # Godot lancé sous gdb, son parent : pile de ses fils sans sudo (pile_gdb.py, lot X58)
            prefix = pile_gdb.gdb_prefix(self.tmp / "pile.gdb")
            assert prefix is not None, "gdb vérifié au lancement du banc"
            at = cmd.index(str(a.godot))
            cmd = [*cmd[:at], *prefix, *cmd[at:]]
        # Arguments de l'engine tirés de config.toml par le vrai lanceur (qualité, caméra, mode d'affichage…).
        sup = build_supervisor(["--config", str(self.config)], env={"GODOT": str(a.godot),
                                                                     "OPENRIDE_ENGINE": str(ENGINE_DIR)})
        cmd += sup.engine_cmd[sup.engine_cmd.index("--"):] + [f"--routes-dir={self.routes}", "--test-mode"]
        if a.sonde:   # sonde de performance de l'engine (lot X13) : moteur.csv, saccades.csv, taches.csv (lot ML2)
            cmd.append(f"--perf-probe={self.out / f'sonde{suffix}' / 'moteur.csv'}")
        # Lot BF2 : à caches de rendu vides, le départ se juge à froid (perf_probe report lit la marque posée à côté
        # de moteur.csv). Banc r1097 du 26/11 : passage « chaud » d'ea1_lac jugé à 150 ms sur des caches vides.
        cold = render_caches_empty(self.args.caches_rendu)
        self.report.check(None, "caches de rendu", "vides avant ce passage : départ jugé à froid (premier lancement)"
                          if cold else "gardés d'un passage précédent : départ jugé à chaud")
        for probe in probe_paths(cmd):
            perf_probe.write_shaders_mark(probe.parent, "froid" if cold else "chaud")
        self.engine = BenchProc("engine", cmd, env, self.out / f"engine{suffix}.log")
        ok = self.engine.wait_for(r"hello_ack reçu", HELLO_ACK_S) is not None
        measure = "hello_ack"
        if not ok:
            # 27 novembre (train #1151, passage collection) : 1 passage sur 18 sans hello_ack en 40 s, vert au rejeu, sans
            # rien au journal pour trancher. Diagnostic écrit, puis une seule relance de l'engine, dite au rapport.
            self.report.check(None, "engine sans hello_ack", hello_diagnostic(self.engine, self.core, HELLO_ACK_S))
            self.stop_engine()
            self.engine = BenchProc("engine", cmd, env, self.out / f"engine{suffix}_relance.log")
            ok = self.engine.wait_for(r"hello_ack reçu", HELLO_ACK_S) is not None
            measure = ("hello_ack après une relance de l'engine (premier lancement : voir l'INFO « engine sans "
                       f"hello_ack », journal engine{suffix}.log)" if ok
                       else "pas de hello_ack, même après une relance : "
                       + hello_diagnostic(self.engine, self.core, HELLO_ACK_S))
        self.report.check(ok, "engine relié au core", measure)
        if ok:
            self.check_quality("au départ")
        return ok and self.wait_engine_ready()

    def wait_engine_ready(self) -> bool:
        """Attend la première réponse de l'engine à une demande d'état (ENGINE_READY_S au plus)."""
        t0 = now()
        while not self.state(ENGINE_READY_ASK_S) and now() - t0 < ENGINE_READY_S and self.engine.p.poll() is None:
            pass
        ok = bool(self.last)
        return self.report.check(ok, "engine prêt (première réponse à menu_state)",
                                 f"{now() - t0:.1f} s" if ok else f"sans réponse en {ENGINE_READY_S:.0f} s")

    def check_quality(self, when: str) -> None:
        """Qualité réellement appliquée (lot X32) : celle que config.toml demande à cet instant (au départ : celle
        passée par le lanceur ; à l'arrêt : celle d'un réglage changé au menu et enregistré)."""
        assert self.engine is not None
        try:
            data = tomllib.loads(self.config.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            data = {}
        wanted = str(config_get(data, "render.quality") or "low")
        seq = [m.group(0) for _, m in self.engine.matching(quality_guard.APPLIED.pattern)]
        ok, msg = quality_guard.check("\n".join(seq), wanted)
        self.report.check(bool(ok), f"qualité réellement appliquée {when}", msg)
        r_err = rendu_jeu.check_log("\n".join(m.group(0) for _, m in self.engine.matching(r"^.*(Vulkan|OpenGL|Compatibility).*$")))
        self.report.check(r_err is None, f"rendu du jeu (Forward+) {when}", r_err or "Vulkan, Forward+")

    def stop_engine(self) -> None:
        assert self.engine is not None
        # xvfb-run ne transmet pas SIGTERM à Godot : le moteur et son Xvfb sont arrêtés d'abord.
        for pid in descendants(self.engine.p.pid):
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)
        self.engine.stop(signal.SIGTERM, timeout=5.0)

    def stop(self) -> None:
        if self.engine is not None and self.engine.p.poll() is None:
            self.check_quality("à l'arrêt")
            self.stop_engine()
        if self.core is not None:
            rc = self.core.stop(signal.SIGINT, timeout=15.0)
            self.report.check(rc == 0, "arrêt du core", f"code de sortie {rc}")
            self.core = None

    def cleanup(self) -> None:
        if self.args.caches_rendu is not None and self.home != Path():   # caches gardés pour le passage suivant
            copy_render_caches(self.home, self.args.caches_rendu)
        if not self.args.keep:
            shutil.rmtree(self.tmp, ignore_errors=True)

    # --- déroulé ---------------------------------------------------------------------------

    def step(self, step: dict[str, Any], suivant: dict[str, Any] | None = None) -> bool:
        """Joue une étape ; faux si le passage ne peut pas continuer (engine arrêté)."""
        assert self.engine is not None and self.core is not None
        delay = float(step.get("delai", 5.0)) * self.slowdown()
        if "appui" in step:
            for ev in [step["appui"]] if isinstance(step["appui"], str) else step["appui"]:
                if not self.gesture(ev):
                    break
        elif "choisir" in step:
            self.check(self.choose(step["choisir"], bool(step.get("dernier"))), f"choisir « {step['choisir']} »",
                       f"écran « {self.last.get('screen')} », focus « {self.last.get('focus_id')} »")
        elif "aller" in step:
            self.check(self.move_focus(step["aller"]), f"focus sur « {step['aller']} »",
                       f"écran « {self.last.get('screen')} », focus « {self.last.get('focus_id')} »")
        elif "touche" in step:
            t = now()
            self.send_gesture({"type": "_test", "action": "key", "key": step["touche"], "shift": bool(step.get("maj")),
                        "hold_ms": int(step.get("duree_ms", 150))})
            self.wait_engine(r"\[test\] key ", int(step.get("duree_ms", 150)) / 1000.0 + 10.0, t)
            time.sleep(0.2)
        elif "souris" in step:
            item = step.get("element", "")
            if item and not any(r["id"] == item for r in self.state().get("rows", [])):
                # Rangée hors de la partie affichée de la liste : la molette l'amène, comme le ferait le cycliste.
                if not self.move_focus(item):
                    self.check(False, f"souris : molette jusqu'à « {item} »", "élément introuvable")
                    return True
            t = now()
            self._geste_t = t
            hold_ms = int(step.get("duree_ms", 0))
            self.send_gesture({"type": "_test", "action": "mouse", "kind": step["souris"], "item": step.get("element", ""),
                        "at": step.get("point", []), "hold_ms": hold_ms})
            got = self.wait_engine(r"\[test\] mouse (done|hidden)", CLICK_WAIT_S * self.slowdown() + hold_ms / 1000.0, t)
            self.check(got is not None and got[1].group(1) == "done", f"souris {step['souris']} "
                       f"{step.get('element', step.get('point', ''))}", got[1].group(0) if got else "sans réponse")
            time.sleep(0.2)
        elif "click" in step:
            with self.control.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"action": "press", "button": step["click"],
                                    "duration_s": float(step.get("duree_s", COURT_S))}) + "\n")
            time.sleep(float(step.get("duree_s", COURT_S)) + 0.5)
        elif "ecran" in step or "menu_cache" in step or "monde" in step:
            self.wait_screen(step, suivant)
        elif "config" in step:
            self.wait_config(step["config"], delay if "delai" in step else 3.0)
        elif "journal" in step and "nombre" in step:
            # Nombre exact de lignes de l'engine depuis le dernier geste brut de souris (bouton tenu : une seule
            # validation, un seul retour), compté après `delai` secondes pour laisser venir une ligne en trop.
            time.sleep(delay)
            n = len([x for x, _ in self.engine.matching(step["motif"]) if x >= self._geste_t])
            self.check(n == int(step["nombre"]), f"journal de l'engine : « {step['motif']} » × {step['nombre']}",
                       f"{n} ligne(s) depuis le geste")
        elif "journal" in step:
            decor = self.wait_departure_decor() if step["journal"] == "core" else 0.0
            got = (self.core.wait_for(step["motif"], delay) if step["journal"] == "core"
                   else self.wait_engine(step["motif"], delay, 0.0))
            detail = got[1].group(0) if got else f"absent après {delay:.0f} s"
            if decor >= 1.0:
                detail += f" (après {decor:.0f} s de décor du départ)"
            if got is None and step["journal"] == "core":
                # Départ au pédalage (lot O36) : la dernière étape du départ dit où l'attente s'est arrêtée (décor
                # de l'engine encore en préparation, trainer, pédalage).
                depart = [line for _, line in list(self.core.lines) if "Départ" in line]
                if depart:
                    detail += " ; " + depart[-1].split(" core ", 1)[-1]
            self.check(got is not None, f"journal du {step['journal']} : « {step['motif']} »", detail)
        elif "fichier" in step:
            want = bool(step.get("existe", True))
            motif = re.compile(step["motif"]) if "motif" in step else None

            def found() -> list[str]:
                # `motif` (4/12) : seuls comptent les fichiers dont le texte y répond (journal de séance .jsonl).
                out = []
                for p in self.home.glob(step["fichier"]):
                    if motif is not None:
                        try:
                            if not motif.search(p.read_text(encoding="utf-8", errors="replace")):
                                continue
                        except OSError:
                            continue
                    out.append(str(p.relative_to(self.home)))
                return sorted(out)
            deadline = now() + delay
            while bool(found()) != want and now() < deadline:
                time.sleep(0.2)
            self.check(bool(found()) == want, f"fichier ~/{step['fichier']}"
                       + (f" contenant « {step['motif']} »" if motif else "") + f" {'présent' if want else 'absent'}",
                       ", ".join(found()) or "absent")
        elif "sortie" in step:
            self.wait_exit(int(step["sortie"]), delay if "delai" in step else 10.0)
            return False
        elif "commande" in step:
            if step["commande"] == "end_session":
                self.wait_session_started(delay if "delai" in step else SESSION_START_S * self.slowdown())
            self._send({"type": "_test", "action": "command", "name": step["commande"], "args": step.get("args", {})})
            time.sleep(1.0)
        elif "attendre" in step:
            time.sleep(float(step["attendre"]))
        elif "distance_km" in step:
            self.wait_distance(float(step["distance_km"]), delay if "delai" in step else 900.0)
        elif "capture" in step:
            self.capture(step["capture"])
        elif "relancer" in step:
            self.stop()
            self.restarts = getattr(self, "restarts", 0) + 1
            return self.start(self.restarts)
        if self.args.captures == "ecrans" and "ecran" in step:
            self.capture(str(self.last.get("screen", "ecran")))
        return self.engine.p.poll() is None

    def play(self) -> None:
        t0 = now()
        print(f"== {self.name} ({self.voie}) ==", flush=True)
        self.prepare()
        try:
            if self.start():
                etapes = self.doc.get("etapes", [])
                for i, step in enumerate(etapes):
                    if self.voie not in step.get("voies", VOIES):
                        continue
                    if "si_ecran" in step and not self.on_screen(step["si_ecran"]):
                        continue
                    suivant = next((e for e in etapes[i + 1:] if "ecran" in e and self.voie in e.get("voies", VOIES)),
                                   None)
                    if not self.step(step, suivant):
                        break
                    if self.report.failed >= MAX_FAILURES:
                        self.report.check(False, f"passage interrompu après {MAX_FAILURES} échecs",
                                          f"étape {i + 1} sur {len(self.doc['etapes'])}")
                        break
                if self.replis:
                    self.report.check(None, "souris : gestes joués au clavier (pas de geste de souris dans le jeu)",
                                      f"{self.replis} : " + ", ".join(f"{e} × {n}" for e, n in sorted(self.replis_par.items())))
        finally:
            self.stop()
            self.cleanup()
            self.duration_s = now() - t0


# --- rapport -------------------------------------------------------------------------------------

def after_choose(run: Any) -> str:
    """Écran manqué : ce que l'engine et le core ont fait depuis le dernier « choisir » (action du menu, bandeau,
    erreur du core, changement de profil), pour qu'un échec intermittent se lise dans le journal de la CI sans
    l'archive du banc (stabilisation du 29/11, « profils (souris) » : écran « Qui roule ? » resté affiché)."""
    if getattr(run, "_chose_t", -1.0) < 0.0 or getattr(run, "engine", None) is None:
        return ""
    seen = [m.group(0)[:160] for t, m in run.engine.matching(
        r"(menu_action |banner text=|Erreur du core|Souris : clic sur|hello_ack).*") if t >= run._chose_t]
    if getattr(run, "core", None) is not None:
        seen += ["core : " + m.group(0)[:160] for t, m in run.core.matching(
            r"(Profil de joueur|Profils modifiables|ERROR|busy).*") if t >= run._chose_t]
    return " ; depuis le choix : " + (" | ".join(seen[-8:]) if seen else "aucune action ni erreur notée")


def write_reports(out: Path, runs: list[Run]) -> Path:
    names = list(dict.fromkeys(r.name for r in runs))
    voies = [v for v in VOIES if any(r.voie == v for r in runs)]
    by = {(r.name, r.voie): r for r in runs}

    def cell(r: Run | None) -> str:
        if r is None:
            return "<td>—</td>"
        total = sum(ok is not None for ok, _, _ in r.report.rows)
        cls = "ok" if r.report.failed == 0 else "ko"
        return (f"<td class='{cls}'><a href='#{html.escape(r.name)}-{r.voie}'>{total - r.report.failed}/{total}</a>"
                f"<br><small>{r.duration_s:.0f} s</small></td>")

    parts = ["<!doctype html><meta charset='utf-8'><title>Banc des menus</title>",
             "<style>body{font-family:sans-serif;margin:16px;max-width:1400px}table{border-collapse:collapse}"
             "td,th{border:1px solid #999;padding:4px 10px;text-align:center}td.ok{background:#dfd}td.ko{background:#fdd}"
             "img{width:420px;border:1px solid #888}figure{display:inline-block;margin:6px;vertical-align:top;"
             "max-width:430px}li.ko{color:#b00}li.ok{color:#070}li.info{color:#555}figcaption{font-size:12px}</style>",
             "<h1>Banc des menus</h1>", "<table><tr><th>Scénario</th>"
             + "".join(f"<th>{v}</th>" for v in voies) + "</tr>"]
    for n in names:
        parts.append(f"<tr><th style='text-align:left'>{html.escape(n)}</th>"
                     + "".join(cell(by.get((n, v))) for v in voies) + "</tr>")
    parts.append("</table>")
    for r in runs:
        parts.append(f"<h2 id='{html.escape(r.name)}-{r.voie}'>{html.escape(r.name)} — {r.voie}</h2>"
                     f"<p>{html.escape(r.doc.get('description', ''))}</p><ul>")
        for ok, label, measure in r.report.rows:
            cls, word = ("info", "INFO") if ok is None else ("ok", "OK") if ok else ("ko", "ÉCHEC")
            parts.append(f"<li class='{cls}'>{word} {html.escape(label)} : {html.escape(measure)}</li>")
        parts.append("</ul>")
        for s in r.shots:
            img = f"<img src='{html.escape(r.name)}/{r.voie}/{html.escape(s['file'])}'>" if s["file"] else ""
            parts.append(f"<figure>{img}<figcaption><b>{html.escape(s['tag'])}</b> : écran {html.escape(s['screen'])}, "
                         f"« {html.escape(s['title'])} »<br>{html.escape(s['why'])}<br>"
                         f"{html.escape(' | '.join(s['rows']))}</figcaption></figure>")
    path = out / "rapport.html"
    path.write_text("\n".join(parts), encoding="utf-8")
    results = [{"scenario": r.name, "voie": r.voie, "echecs": r.report.failed, "duree_s": round(r.duration_s, 1),
                "verifications": [{"ok": ok, "quoi": label, "mesure": measure} for ok, label, measure in r.report.rows]}
               for r in runs]
    (out / "resultats.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"{r.name:24s} {r.voie:8s} {'OK' if r.report.failed == 0 else f'{r.report.failed} ÉCHEC(S)':12s} "
             f"{r.duration_s:5.0f} s" for r in runs]
    (out / "resume.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def voie_tournante(name: str, voies: list[str]) -> str:
    """Voie d'un scénario sous `--rotation` : tirée de son nom (CRC-32), et non plus de sa place dans la liste.
    Ajouter ou retirer un scénario ne change donc plus la voie des autres (reste de l'audit du 30 novembre)."""
    return voies[zlib.crc32(name.encode("utf-8")) % len(voies)]


def ecrans_par_voie(chosen: list[tuple[str, dict[str, Any]]], voies: list[str], rotation: bool) -> dict[str, set[str]]:
    """Écrans vérifiés (étapes `ecran`) par voie pour ces scénarios : table de couverture de `--couverture`."""
    table: dict[str, set[str]] = {}
    for name, doc in chosen:
        mine = [v for v in voies if v in doc.get("voies", VOIES)]
        if rotation and mine:
            mine = [voie_tournante(name, mine)]
        for step in doc.get("etapes", []):
            if "ecran" not in step:
                continue
            ecrans = [step["ecran"]] if isinstance(step["ecran"], str) else step["ecran"]
            for v in mine:
                if v in step.get("voies", VOIES):
                    for e in ecrans:
                        table.setdefault(e, set()).add(v)
    return table


def texte_couverture(table: dict[str, set[str]], voies: list[str]) -> str:
    """Table écran × voie en texte, puis les écrans auxquels il manque une voie."""
    lines = [f"{'écran':24s} " + " ".join(f"{v:8s}" for v in voies)]
    for ecran in sorted(table):
        lines.append(f"{ecran:24s} " + " ".join(f"{'oui' if v in table[ecran] else '-':8s}" for v in voies))
    manque = [e for e in sorted(table) if not set(voies) <= table[e]]
    lines.append(f"{len(table)} écrans ; {len(table) - len(manque)} sur toutes les voies"
                 + (f" ; incomplets : {', '.join(manque)}" if manque else ""))
    return "\n".join(lines) + "\n"


def parse_partie(text: str | None) -> tuple[int, int] | None:
    """« K/N » de --partie, avec 1 ≤ K ≤ N ; None sans découpage."""
    if not text:
        return None
    try:
        k, n = (int(x) for x in text.split("/"))
    except ValueError:
        raise ValueError(f"--partie attend K/N (par exemple 2/3), reçu {text!r}") from None
    if not 1 <= k <= n:
        raise ValueError(f"--partie attend 1 ≤ K ≤ N, reçu {text!r}")
    return k, n


def copy_real_sources(args: argparse.Namespace, home: Path, routes: Path) -> None:
    """Répétition d'un essai (28 novembre) : COPIE des profils du joueur et de parcours compilés dans le HOME du banc.

    `--profils-source DOSSIER` : un dossier `Profils` (ex. une sauvegarde `~/OpenRide/Profils.avant-maj-…`) copié
    en entier dans `OpenRide/Profils` du HOME temporaire, à la place des profils du scénario ; le dossier source n'est
    que lu. `--parcours ID,…` : parcours `<ID>.world` copiés depuis `--parcours-source` (défaut : les parcours du
    jeu). Le rapport et les captures montrent alors de vraies données : `--out` doit rester sur le PC."""
    src = getattr(args, "profils_source", None)
    if src is not None:
        dest = home / "OpenRide" / "Profils"
        if dest.exists():
            shutil.rmtree(dest)
        # Verrou d'une séance laissé de côté ; caches du profil (`.cache` : courbe de puissance, historique) GARDÉS,
        # comme dans le jeu : sans eux le core redécode tous les FIT au premier accueil et sature 5 min (répétition
        # du 28/11, py-spy : power_curve._load_fit depuis list_collection), ce qu'un joueur ne voit jamais.
        shutil.copytree(src, dest, symlinks=True, ignore=shutil.ignore_patterns(".verrou"))
        remap_profile_caches(dest)
    for rid in getattr(args, "parcours", None) or []:
        world = args.parcours_source / f"{rid}.world"
        if not world.is_dir():
            raise FileNotFoundError(f"parcours introuvable : {world}")
        shutil.copytree(world, routes / f"{rid}.world", dirs_exist_ok=True)
        for extra in args.parcours_source.glob(f"{rid}.*"):   # fiche (.json, .toml) et segments du parcours
            if extra.is_file():
                shutil.copy2(extra, routes / extra.name)


_PROFILS_PREFIX = re.compile(r'"(?:[^"\\]|\\.)*?/Profils/')


def remap_profile_caches(dest: Path) -> int:
    """Caches d'un profil copié (`*/.cache/*.json`) rendus valides dans le HOME du banc ; nombre de fichiers changés.

    Leurs entrées sont rangées par chemin absolu des séances (`…/OpenRide/Profils/<id>/Activities/…`) : le préfixe
    jusqu'à `/Profils/` est remplacé par le dossier copié, taille et date des fichiers étant gardées par la copie."""
    target = json.dumps(str(dest.resolve()) + "/")[:-1]   # chaîne JSON ouverte, sans le guillemet final
    changed = 0
    for path in dest.glob("*/.cache/*.json"):
        text = path.read_text(encoding="utf-8")
        new = _PROFILS_PREFIX.sub(lambda m: target, text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
    return changed


def check_real_sources(args: argparse.Namespace) -> str | None:
    """Refus avant tout passage : source absente, ou source dans le HOME qu'un banc ne doit jamais écrire."""
    src = getattr(args, "profils_source", None)
    if src is not None and not (src / ".migration").is_file() and not any(src.glob("*/profil.toml")):
        return f"--profils-source : {src} n'est pas un dossier Profils (aucun */profil.toml)"
    if getattr(args, "parcours", None):
        missing = [r for r in args.parcours if not (args.parcours_source / f"{r}.world").is_dir()]
        if missing:
            return f"--parcours : introuvables dans {args.parcours_source} : {', '.join(missing)}"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--godot", type=Path, default=Path(os.environ.get(
        "GODOT", Path.home() / "Applications/godot/Godot_v4.7.2-stable_linux.x86_64")))
    ap.add_argument("--scenario", action="append", help="nom (menu_scenarios/) ou fichier JSON ; défaut : tous")
    ap.add_argument("--voies", default=",".join(VOIES), help="voies d'entrée, séparées par des virgules")
    ap.add_argument("--rotation", action="store_true",
                    help="une seule voie par scénario, à tour de rôle (intégration continue : trois fois plus court)")
    ap.add_argument("--partie", metavar="K/N",
                    help="joue seulement la partie K des N (scénarios K, K+N, K+2N…, rotation des voies inchangée) : "
                         "intégration continue répartie sur N machines")
    ap.add_argument("--native", action="store_true", help="fenêtre sur l'écran réel au lieu de Xvfb")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--captures", choices=["echecs", "ecrans"], default="echecs",
                    help="captures aux échecs seulement (défaut) ou aussi à chaque écran vérifié")
    ap.add_argument("--keep", action="store_true", help="garde le HOME temporaire")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--couverture", action="store_true",
                    help="table écran × voie des scénarios choisis (avec --rotation : celle d'une PR), sans rien lancer")
    ap.add_argument("--repeter", type=int, default=1, metavar="N", help="chaque passage joué N fois (fermetures de suite)")
    ap.add_argument("--fermeture-stricte", action="store_true",
                    help="arrêt de Godot bloqué après sa ligne de fin compté en échec (INFO sinon)")
    ap.add_argument("--gdb", action="store_true", help="Godot lancé sous gdb : pile de ses fils s'il ne se ferme pas")
    ap.add_argument("--engine-arg", action="append", default=[], help="argument ajouté à la commande de Godot")
    ap.add_argument("--qualite", choices=["low", "medium", "high"],
                    help="préréglage graphique imposé à tous les scénarios (render.quality, défaut : low ou celui du scénario)")
    ap.add_argument("--caches-rendu", type=Path, metavar="DOSSIER",
                    help="caches de rendu (shaders, pipelines, pilote) repris de DOSSIER et rangés dedans à la fin : "
                         "démarrage à chaud comme le jeu (défaut : HOME neuf, démarrage à froid)")
    ap.add_argument("--sonde", action="store_true",
                    help="sonde de performance de l'engine : sonde/moteur.csv et saccades.csv de chaque passage (lot ML2)")
    ap.add_argument("--profils-source", type=Path, metavar="DOSSIER",
                    help="COPIE de ce dossier Profils dans le HOME du banc (répétition d'un essai avec un vrai profil, "
                         "jamais écrit) ; rapport et captures à garder sur le PC")
    ap.add_argument("--parcours", type=lambda v: [x for x in v.split(",") if x], metavar="ID,…",
                    help="parcours compilés copiés dans le HOME du banc depuis --parcours-source")
    ap.add_argument("--parcours-source", type=Path, default=REAL_HOME / ".local" / "share" / "openride" / "routes",
                    metavar="DOSSIER", help="dossier des parcours de --parcours (défaut : ceux du jeu, seulement lus)")
    args = ap.parse_args(argv)
    if (refus := check_real_sources(args)) is not None:
        print(refus)
        return 2
    known = scenarios()
    if args.list:
        for name, path in known.items():
            doc = load_scenario(path)
            print(f"{name:24s} {','.join(doc.get('voies', VOIES)):22s} {doc.get('description', '')}")
        return 0
    try:
        partie = parse_partie(args.partie)
    except ValueError as exc:
        print(exc)
        return 2
    voies = [v for v in args.voies.split(",") if v]
    if any(v not in VOIES for v in voies):
        print(f"voies inconnues : {args.voies} (permises : {', '.join(VOIES)})")
        return 2
    if not args.couverture and not os.access(args.godot, os.X_OK):
        print(f"Godot introuvable : {args.godot}")
        return 2
    if args.gdb and shutil.which("gdb") is None:
        print("gdb introuvable : sudo apt install gdb")
        return 2
    if not args.couverture and not args.native and shutil.which("xvfb-run") is None:
        print("xvfb-run introuvable : sudo apt install xvfb xauth, ou --native (fenêtre sur l'écran)")
        return 2
    chosen: list[tuple[str, Path]] = []
    # Un scénario `reseau` (données réelles téléchargées : recettes du PC) ne se joue que nommé par --scenario.
    names = args.scenario or [n for n, p in known.items()
                              if not load_scenario(p).get("reseau") and not load_scenario(p).get("recette")]
    for name in names:
        path = known.get(name) or Path(name)
        if not path.is_file():
            print(f"scénario inconnu : {name} (--list pour la liste)")
            return 2
        chosen.append((path.stem, path))
    if args.couverture:
        print(texte_couverture(ecrans_par_voie([(n, load_scenario(p)) for n, p in chosen], voies, args.rotation), voies),
              end="")
        return 0
    out = args.out or Path(tempfile.mkdtemp(prefix="openride-banc-menus-"))
    runs: list[Run] = []
    for i, (name, path) in enumerate(chosen):
        if partie and i % partie[1] != partie[0] - 1:
            continue   # l'indice i reste celui de la liste entière : la rotation des voies ne dépend pas du découpage
        doc = load_scenario(path)
        mine = [v for v in voies if v in doc.get("voies", VOIES)]
        if args.rotation and mine:
            mine = [voie_tournante(name, mine)]
        for voie in mine:
            for k in range(1, args.repeter + 1):
                label = f"{name}_{k}" if args.repeter > 1 else name
                run = Run(args, label, doc, voie, out / label / voie)
                run.play()
                runs.append(run)
    report = write_reports(out, runs)
    failed = [r for r in runs if r.report.failed]
    print((out / "resume.txt").read_text(encoding="utf-8"), end="")
    print(f"Rapport : {report}\n{'OK' if not failed else f'{len(failed)} passage(s) en échec sur {len(runs)}'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "scripts"))
    from isolation_tests import verrou_suite   # une seule suite de tests ou banc à la fois

    with verrou_suite("menu_bench"):
        code = main()
    sys.exit(code)
