#!/usr/bin/env python3
"""File des bancs du PC en étapes courtes, avec reprise (plan du 19 novembre, « échecs partiels »).

Un échec partiel ne doit plus coûter un rebanc de plusieurs heures. La file est décrite dans un fichier TOML :
une entrée par PR, découpée en étapes courtes (une qualité, une tête) ; chaque verdict est écrit au fil de
l'eau dans `etat.json`, et une étape OK sur la même tête n'est jamais rejouée.

    scripts/file_bancs.py lancer file.toml          # fumées de toute la file, puis longues étapes (risque d'abord)
    scripts/file_bancs.py relancer file.toml --pr r907   # seulement les étapes en échec, fumée avant
    scripts/file_bancs.py etat file.toml            # tableau PR × étape (aussi dans etat.md)
    scripts/file_bancs.py lancer file.toml --seulement-fumees

Format de la file :

    [file]
    depot = "~/Games/lolo_python"            # dépôt d'où partent les worktrees (reste sur main, propre)
    sortie = "~/OpenRide/file/nuit-20nov"    # etat.json, etat.md, un dossier par étape, worktrees/, caches/

    avant_etape = "~/outils/portail.sh"     # facultatif : code 0 = on y va ; sinon la file attend et réessaie
                                             # toutes les `attente_s` (60) s : fenêtre de pause du user, Godot ouvert
    apres_etape = "~/outils/pousse_auto.sh {dossier} {pr} {etape} {verdict}"   # facultatif : poussage anonymisé

    [[pr]]
    id = "r907"                  # nom court de la PR dans la file
    pr = 907
    branche = "claude/project-thread-xxxxxx"
    tete = "602eaf1b"            # facultatif : la tête attendue ; la file refuse une autre tête
    risque = 1                   # 1 jamais tourné / cache / départ / format, 2 déjà échoué, 3 confirmation
    cache = "separe"             # "separe" (défaut) : cache du monde ouvert propre à la PR (brut/ seul) ; "reel"
                                 # seulement écrit en toutes lettres (vrai ~/OpenRide/Cache/monde, voir plus bas)
    assemblage = []              # facultatif : branches fusionnées par-dessus, en local (essai assemblé, ex. essai-ow)
    assemblage_strategie = "ours"   # facultatif : option -X de ces fusions (« ours » ou « theirs »)
    fumee = "python3 engine/tests/menu_bench.py --native --scenario w23_mer --qualite low --voies clavier --out {sortie}"
    fumee_delai_min = 8

    [[pr.etape]]
    id = "low"
    commande = "python3 engine/tests/menu_bench.py --native --scenario w23_mer --qualite low --out {sortie}"
    delai_min = 60

    [[pr.etape]]
    id = "main-low"
    sur = "main"                 # dans un worktree de main ; verdict commun à toute la file pour ce commit
    commande = "python3 engine/tests/menu_bench.py --native --scenario w17_cap --qualite low --out {sortie}"

Paquets, matrice et cloud (plan du 20 novembre, file PC trop lente) :

    [[paquet]]                   # 2 à 4 PR dans un seul banc, sur leurs branches assemblées en local
    id = "p1"
    fumee = "…"
    matrice = "python3 engine/tests/menu_bench.py --native --scenario sessions --qualite {qualite} --out {sortie}"
    [[paquet.etape]]
    id = "contacts"
    lieu = "cloud"               # sans GPU : sautée sur le PC, jouée par `lancer FILE --lieu cloud`
    commande = "…"
    [[paquet.membre]]
    pr = 930
    branche = "claude/…"
    tete = "1a2b3c4d"            # obligatoire
    categorie = "logique"        # « Catégorie : » de la section « Recette PC » de la PR (défaut : rendu)

- `categorie` (« rendu » par défaut, « logique ») et `matrice` génèrent une étape par qualité : low, high, medium en
  rendu ; medium seul en logique, fumée obligatoire. Un paquet est rendu dès qu'un de ses membres l'est.
- Un paquet est REFUSÉ, sans rien lancer, si deux membres changent la même constante de VERSIONS (WORLDGEN_VERSION,
  SCHEMA_VERSION, révision IPC) ou si leurs branches ne s'assemblent pas (git merge-tree, à blanc).
- Une étape du paquet en ÉCHEC ou DÉLAI passe SCINDÉ ; la file la rejoue aussitôt PR par PR (« p1.r930 »…), fumée
  comprise, sur la branche seule ; les étapes OK du paquet restent acquises.
- `--lieu cloud` : seulement les étapes `lieu = "cloud"`, sans portail ni fumée du PC (conteneur préparé par
  file_bancs/prepare_cloud.sh, qui pose $GODOT) ; `importer FILE --depuis ETAT.json` recopie leurs verdicts sur le PC.
- `verifier FILE` : têtes et composition des paquets, sans rien lancer ; `categorie CORPS.md` : catégorie lue dans la
  section « Recette PC » d'une PR (« - » : entrée standard).

Les commandes tournent dans `<worktree>/Open_ride_linux`, avec `{sortie}` (dossier de l'étape), `{commun}` (dossier
partagé par la fumée et toutes les étapes d'une même PR, par exemple les mondes construits par la fumée), `{worktree}`
et `{projet}`, `{depot}` (le dépôt du user, pour son environnement Python) remplacés ; `{sortie}/..` est refusé à la
lecture de la file (27 novembre : chaque étape a son dossier, la fumée aussi, donc `{sortie}/../w` de la fumée n'est
pas celui des étapes ; le monde cherché était vide et le banc roulait sur un autre parcours) ; chaque étape a PYTHONPATH sur
les sources du worktree (core et compilateur), le core/.venv du dépôt en tête du PATH (lié dans le worktree),
LC_NUMERIC=C et OPENRIDE_NO_GUI=1, comme job.sh ; le portail reçoit FILE_PR,
FILE_ETAPE et FILE_DUREE_MIN (délai de l'étape, pour ne pas déborder sur la fenêtre du user). Verdicts :
- OK ; CONTACTS : seules des vérifications de contacts ont échoué (non bloquant, lot AS11) ;
- À-COUPS : seuls des à-coups connus (pire image, images lentes), avec ou sans contacts (non bloquant, lot PI1) ;
- ÉCHEC : une vérification du jeu ; DÉLAI : étape arrêtée au bout de `delai_min` ;
- ENVIRONNEMENT : le PC, pas la PR (code 2 des bancs, cache au mauvais schéma, réseau, disque plein) ;
- BLOQUÉ : non jouée car la fumée de la PR n'est pas passée ; REFUSÉ : paquet mal composé (rien n'est lancé) ;
- SCINDÉ : étape d'un paquet en échec, rejouée PR par PR. Si chaque PR seule passe, c'est un défaut d'assemblage :
  compté en échec (code 1, revue O2-02). Une fumée de paquet en échec fait rejouer PR par PR toutes ses étapes.
CONTACTS et À-COUPS ne valent que pour un banc allé au bout (code 1 et ligne de fin « Rapport : ») ; un banc planté
(trace Python, processus tué, signal) est en ÉCHEC même après des lignes de contacts (revue O2-03).
Têtes relues (git fetch) avant les étapes de chaque PR ; une tête différente de `tete`, une branche disparue ou un
réseau coupé donnent ENVIRONNEMENT pour les étapes de cette PR seule, la file continue (revue O2-04).
Cache (revue O2-05, 24 novembre) : par défaut, chaque PR a son cache séparé ; la file ne touche jamais
~/OpenRide/Cache/monde sauf `cache = "reel"` écrit en toutes lettres, et même alors une PR qui change le schéma du
cache (`SCHEMA_VERSION`) ou le code de génération (`compiler/src/openride_compiler/worldgen/`) depuis main est refusée
(ENVIRONNEMENT) sans être lancée.
Témoin sur main (garde-fou 2, 27 novembre : rDPS1 et la pile à-coups ont échoué sur des défauts de l'outil, pas des
PR) : une étape de branche en ÉCHEC est rejouée sur main (précédée de la fumée de la PR, jouée sur main, `{commun}` à
part), une fois par commit de main et par commande. Main passe : ÉCHEC confirmé ; main échoue aussi : ÉCHEC AUSSI SUR
MAIN, défaut de l'outil ou de main, non bloquant pour la PR (code 0 si rien d'autre). `[file] temoin_main = false`
le coupe.
Auto-contrôle de l'outil (garde-fou 3) : avant la file, un banc simulé court sur main (scénario demo, vitesse imposée
40 km/h, 150 s, low), une fois par commit de main : en défaut, rien n'est lancé (code 4, « OUTIL DE BANC EN DÉFAUT »
en tête de etat.md). `[file] autocontrole = false` le coupe, une chaîne le remplace (`{native}` : « --native » au PC).
Reprise : `lancer` rejoue tout ce qui n'est pas OK, CONTACTS ou À-COUPS sur la tête actuelle ; `relancer` rejoue seulement
les étapes en échec (les OK d'une tête précédente restent acquises et sont marquées « sur tête X »).
Délais mesurés (lot DM1, 26 novembre ; 7 h 30 de PC perdues les 25 et 26/11 sur des délais fixes trop courts) :
`delai_min` est un plancher. Chaque étape finie note sa durée dans `~/.local/state/openride/durees_bancs.json`
(`OPENRIDE_DUREES_BANCS`), sous la signature de sa commande (script, scénario, qualité, tour, monde : la même
mesure d'une file à l'autre). Le délai joué est au moins 1,5 × la plus longue des 5 dernières durées finies, et
le double du délai précédent après un DÉLAI sans durée connue, plafonné à 4 × `delai_min`. Banc des menus
(menu_bench.py) jamais joué avec cette commande : au moins 1,5 × la somme des durées de ses passages (scénario × voie)
mesurées sur le PC (file_bancs/durees_menus.json et bancs précédents), 150 s pour un passage jamais mesuré (5 décembre). `verifier` signale aussi
une sous-commande dont le délai interne (`--delai-s N`, `timeout N`) n'est pas sous celui de l'étape.
Pause : un fichier `PAUSE` dans le dossier de sortie arrête la file avant l'étape suivante (« PC libre ») ;
Ctrl-C ou SIGTERM arrête l'étape en cours sans verdict. Code de sortie : 0 si rien n'est en ÉCHEC, DÉLAI ni
ENVIRONNEMENT, 1 sinon, 2 si l'appel ou la file est invalide, 3 si la file est en pause, 4 si l'auto-contrôle de
l'outil est en défaut. Bibliothèque standard seulement.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

OK, CONTACTS, ACOUPS, ECHEC, DELAI, ENV, BLOQUE, A_FAIRE, REFUSE = (
    "OK", "CONTACTS", "À-COUPS", "ÉCHEC", "DÉLAI", "ENVIRONNEMENT", "BLOQUÉ", "À FAIRE", "REFUSÉ")
ACQUIS = (OK, CONTACTS, ACOUPS)                       # verdicts qui ne se rejouent pas sur la même tête
# Témoin sur main (garde-fou 2, 27 novembre) : étape de branche en ÉCHEC rejouée sur main ; main en échec aussi =
# défaut de l'outil ou de main, pas de la PR : non bloquant pour elle (rejoué à la reprise, jamais acquis).
ECHEC_MAIN = "ÉCHEC AUSSI SUR MAIN"
# Auto-contrôle de l'outil (garde-fou 3, 27 novembre) : banc simulé court sur main avant la file, une fois par commit de
# main. Scénario demo exprès (appuis du Click) : la vitesse imposée doit tenir à braquet neutre (GF1b), sur la pente
# du parcours, sur le parcours demandé (GF4). En défaut : la file ne lance rien (code 4).
AUTOCONTROLE = "autocontrole"
AUTOCONTROLE_CMD = ("python engine/tests/sim_bench.py {native}--muet --quality low --scenario demo --world demo "
                    "--speed-kmh 40 --duration 150 --out {sortie}")
AUTOCONTROLE_DELAI_MIN = 12
CODE_OUTIL_EN_DEFAUT = 4
EN_ECHEC = (ECHEC, DELAI, ENV, REFUSE)
FUMEE = "fumee"
CACHES = ("reel", "separe")
CODE_ENV_BANCS = 2                            # menu_bench, sim_bench, recette_pc : Godot ou xvfb-run absent
LIGNE_ECHEC = re.compile(r"^\[ÉCHEC\] (.*)$", re.M)
# Ligne de fin des bancs (menu_bench, sim_bench, perf_probe…) : le banc est allé au bout et a écrit son rapport.
FIN_BANC = re.compile(r"^Rapport : ", re.M)
CODE_BANC_ECHEC = 1                           # code d'un banc terminé avec des vérifications en échec
CONTACT = re.compile(r"contact", re.I)
# À-coups connus (pire image, images lentes, périodicité) : défaut commun suivi par un fil global (lot PI1), non bloquant.
ACOUP = re.compile(r"à-coups|pire image|images lentes", re.I)
# Délais de capture du rendu logiciel d'un conteneur cloud (Xvfb, lavapipe, sans GPU) : une image redemandée ne dit
# rien de la PR (nuit du 20 novembre, captures #932 et #935). Ignorés dans les étapes `lieu = "cloud"` seulement.
DELAI_CAPTURE_CLOUD = re.compile(r"images enregistrées après le chargement.*captures de l'engine", re.I)
STRATEGIES = ("", "ours", "theirs")
# `{sortie}/..` dans une commande : dossier de l'étape seule, jamais partagé (27 novembre, banc pile à-coups).
COMMUN = "commun"                              # dossier `{commun}` de la PR, partagé par ses étapes
SORTIE_PARENT = re.compile(r"\{sortie\}/\.\.")
SCINDE = "SCINDÉ"                              # étape d'un paquet en échec, rejouée PR par PR (voir scissions)
LIEUX = ("pc", "cloud")
RENDU, LOGIQUE = "rendu", "logique"
CATEGORIES = (RENDU, LOGIQUE)
# Matrice selon la catégorie (plan du 20 novembre) : le rendu passe les 3 qualités, risque d'abord (low, high, medium) ;
# la logique, une fumée et medium seulement. En cas de doute, rendu.
MATRICE = {RENDU: ("low", "high", "medium"), LOGIQUE: ("medium",)}
PAQUET_MAX = 4

# Défauts du PC, pas de la PR : une seule réparation, puis seules les étapes touchées sont rejouées.
MOTIFS_ENV = (
    re.compile(r"schéma \S+ au lieu de \S+"),            # cache du monde ouvert au mauvais format (17 novembre)
    re.compile(r"cache réel au schéma"),                  # garde-fou de menu_bench
    re.compile(r"Godot introuvable|xvfb-run introuvable"),
    re.compile(r"No space left on device|Aucun espace disponible"),
    re.compile(r"Temporary failure in name resolution|Network is unreachable|Name or service not known"),
)


class FileInvalide(Exception):
    """Fichier de file mal formé."""


class Assemblage(Exception):
    """Essai assemblé impossible : fusion des branches en conflit."""


class TeteChangee(Exception):
    """La tête de la PR n'est plus celle que la file attend."""


# --- file ----------------------------------------------------------------------------------------

@dataclass
class Etape:
    id: str
    commande: str
    delai_min: float = 60.0
    sur: str = "branche"                      # "branche" ou "main"
    lieu: str = "pc"                          # "pc" (GPU, GTX 1060) ou "cloud" (sans GPU, voir --lieu cloud)

    @property
    def empreinte(self) -> str:
        return hashlib.sha1(self.commande.encode()).hexdigest()[:10]


@dataclass
class Membre:
    """Une PR d'un paquet : sa branche et sa tête fixée, comme une entrée [[pr]]."""
    id: str
    branche: str
    pr: int | None = None
    tete: str | None = None
    categorie: str = RENDU


@dataclass
class PR:
    id: str
    branche: str
    pr: int | None = None
    tete: str | None = None
    risque: int = 2
    cache: str = "separe"                      # "reel" seulement écrit en toutes lettres (revue O2-05)
    etapes: list[Etape] = field(default_factory=list)
    rang: int = 0                              # ordre d'écriture dans la file, à risque égal
    assemblage: list[str] = field(default_factory=list)   # branches fusionnées par-dessus (essai assemblé)
    strategie: str = ""                        # « ours » ou « theirs » : option -X de la fusion d'assemblage
    categorie: str = RENDU                     # « rendu » (low, high, medium) ou « logique » (fumée + medium)
    membres: list[Membre] = field(default_factory=list)   # paquet : les PR réunies (la 1re porte `branche`)
    paquet: str | None = None                  # PR séparée d'un paquet en échec : identifiant du paquet

    @property
    def est_paquet(self) -> bool:
        return bool(self.membres)


@dataclass
class File:
    depot: Path
    sortie: Path
    prs: list[PR]
    avant_etape: str | None = None             # portail : code 0 = on y va, sinon on attend (fenêtre du user, Godot)
    apres_etape: str | None = None             # après chaque étape (poussage anonymisé des résultats)
    attente_s: float = 60.0
    temoin_main: bool = True                   # étape de branche en ÉCHEC rejouée sur main (garde-fou 2)
    autocontrole: str = ""                     # commande de l'auto-contrôle de l'outil (garde-fou 3), vide : coupé

    def par_risque(self) -> list[PR]:
        return sorted(self.prs, key=lambda p: (p.risque, p.rang))


def _etapes(nom: str, d: dict[str, Any], categorie: str) -> list[Etape]:
    """Étapes d'une entrée [[pr]] ou [[paquet]] : fumée, matrice de la catégorie, puis étapes écrites à la main."""
    etapes = []
    if d.get("fumee"):
        etapes.append(Etape(FUMEE, str(d["fumee"]), float(d.get("fumee_delai_min", 8)),
                            lieu=str(d.get("fumee_lieu", "pc"))))
    elif categorie == LOGIQUE:
        raise FileInvalide(f"{nom} : une PR de logique a une `fumee` (matrice : fumée + medium)")
    if d.get("matrice"):
        modele = str(d["matrice"])
        if "{qualite}" not in modele:
            raise FileInvalide(f"{nom} : `matrice` contient {{qualite}}, remplacé par low, high, medium")
        for q in MATRICE[categorie]:
            etapes.append(Etape(q, modele.replace("{qualite}", q), float(d.get("matrice_delai_min", 40))))
    for e in d.get("etape", []):
        if not e.get("id") or not e.get("commande") or e["id"] in (FUMEE, COMMUN):
            raise FileInvalide(f"{nom} : chaque étape a un `id` (pas « {FUMEE} » ni « {COMMUN} ») et une `commande`")
        sur = e.get("sur", "branche")
        if sur not in ("branche", "main"):
            raise FileInvalide(f"{nom}/{e['id']} : `sur` vaut « branche » ou « main »")
        etapes.append(Etape(str(e["id"]), str(e["commande"]), float(e.get("delai_min", 60)), sur,
                            str(e.get("lieu", "pc"))))
    for e in etapes:
        if SORTIE_PARENT.search(e.commande):
            raise FileInvalide(f"{nom}/{e.id} : `{{sortie}}/..` désigne le dossier de cette étape seule, pas celui "
                               "de la fumée ni des autres étapes ; un dossier partagé s'écrit `{commun}`")
        if e.lieu not in LIEUX:
            raise FileInvalide(f"{nom}/{e.id} : `lieu` vaut « pc » ou « cloud »")
    if len({e.id for e in etapes}) != len(etapes):
        raise FileInvalide(f"{nom} : identifiants d'étape en double")
    return etapes


def _categorie(nom: str, valeur: Any) -> str:
    cat = str(valeur or RENDU)
    if cat not in CATEGORIES:
        raise FileInvalide(f"{nom} : catégorie « {cat} » inconnue ({', '.join(CATEGORIES)})")
    return cat


def _commun(nom: str, d: dict[str, Any]) -> tuple[str, str]:
    cache = d.get("cache", "separe")
    if cache not in CACHES:
        raise FileInvalide(f"{nom} : cache « {cache} » inconnu ({', '.join(CACHES)})")
    strategie = str(d.get("assemblage_strategie", ""))
    if strategie not in STRATEGIES:
        raise FileInvalide(f"{nom} : assemblage_strategie « {strategie} » inconnue (ours, theirs)")
    return cache, strategie


def lire_file(chemin: Path) -> File:
    try:
        doc = tomllib.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise FileInvalide(f"{chemin} : {exc}") from exc
    tete = doc.get("file", {})
    depot = Path(str(tete.get("depot", Path.cwd()))).expanduser()
    sortie = Path(str(tete.get("sortie", chemin.with_suffix("")))).expanduser()
    prs: list[PR] = []
    vus: set[str] = set()

    def nouveau(pid: Any, quoi: str) -> str:
        if not pid or "." in str(pid):
            raise FileInvalide(f"{quoi} : `id` obligatoire, sans point (réservé aux PR séparées d'un paquet)")
        if pid in vus or pid == "main":
            raise FileInvalide(f"identifiant de PR en double ou réservé : {pid}")
        vus.add(str(pid))
        return str(pid)

    for rang, d in enumerate(doc.get("pr", [])):
        pid = nouveau(d.get("id"), f"entrée [[pr]] n° {rang + 1}")
        if not d.get("branche"):
            raise FileInvalide(f"entrée [[pr]] n° {rang + 1} : `id` et `branche` obligatoires")
        cache, strategie = _commun(pid, d)
        categorie = _categorie(pid, d.get("categorie"))
        prs.append(PR(pid, str(d["branche"]), d.get("pr"), d.get("tete"), int(d.get("risque", 2)), cache,
                      _etapes(pid, d, categorie), rang, [str(b) for b in d.get("assemblage", [])], strategie,
                      categorie))
    for n, d in enumerate(doc.get("paquet", [])):
        pid = nouveau(d.get("id"), f"entrée [[paquet]] n° {n + 1}")
        membres = []
        for m in d.get("membre", []):
            if not m.get("branche") or not m.get("tete"):
                raise FileInvalide(f"{pid} : chaque [[paquet.membre]] a une `branche` et une `tete` fixée")
            mid = str(m.get("id") or (f"r{m['pr']}" if m.get("pr") else ""))
            if not mid or "." in mid:
                raise FileInvalide(f"{pid} : membre sans `id` ni `pr`")
            membres.append(Membre(mid, str(m["branche"]), m.get("pr"), str(m["tete"]),
                                  _categorie(f"{pid}/{mid}", m.get("categorie"))))
        if not 2 <= len(membres) <= PAQUET_MAX:
            raise FileInvalide(f"{pid} : un paquet réunit de 2 à {PAQUET_MAX} PR ({len(membres)} ici)")
        if len({m.id for m in membres}) != len(membres) or len({m.branche for m in membres}) != len(membres):
            raise FileInvalide(f"{pid} : membres en double")
        # Catégorie du paquet : rendu dès qu'un membre est rendu (le doute va au rendu).
        categorie = LOGIQUE if all(m.categorie == LOGIQUE for m in membres) else RENDU
        if d.get("categorie") and _categorie(pid, d["categorie"]) != categorie:
            raise FileInvalide(f"{pid} : catégorie « {d['categorie']} » contraire à celle des membres ({categorie})")
        cache, strategie = _commun(pid, d)
        prs.append(PR(pid, membres[0].branche, None, membres[0].tete, int(d.get("risque", 2)), cache,
                      _etapes(pid, d, categorie), len(prs), [m.branche for m in membres[1:]], strategie,
                      categorie, membres))
    if not prs:
        raise FileInvalide(f"{chemin} : aucune entrée [[pr]] ni [[paquet]]")
    temoin = tete.get("temoin_main", True)
    if not isinstance(temoin, bool):
        raise FileInvalide("[file] temoin_main vaut true ou false")
    auto = tete.get("autocontrole", True)
    if not isinstance(auto, (bool, str)):
        raise FileInvalide("[file] autocontrole vaut true, false ou une commande")
    auto = (AUTOCONTROLE_CMD if auto is True else "") if isinstance(auto, bool) else auto
    return File(depot, sortie, prs, tete.get("avant_etape"), tete.get("apres_etape"), float(tete.get("attente_s", 60)),
                temoin, auto)


# --- état ----------------------------------------------------------------------------------------

class Etat:
    """etat.json : {"prs": {pr: {etape: verdict}}, "main": {empreinte: verdict}} ; écrit après chaque étape."""

    def __init__(self, chemin: Path) -> None:
        self.chemin = chemin
        self.data: dict[str, Any] = {"prs": {}, "main": {}}
        if chemin.is_file():
            self.data = json.loads(chemin.read_text(encoding="utf-8"))
            self.data.setdefault("prs", {})
            self.data.setdefault("main", {})

    def get(self, pr: PR, e: Etape) -> dict[str, Any] | None:
        if e.sur == "main":
            return self.data["main"].get(e.empreinte)
        return self.data["prs"].get(pr.id, {}).get(e.id)

    def put(self, pr: PR, e: Etape, verdict: dict[str, Any]) -> None:
        if e.sur == "main":
            self.data["main"][e.empreinte] = verdict
        else:
            self.data["prs"].setdefault(pr.id, {})[e.id] = verdict
        self.save()

    def save(self) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.chemin)


# --- délais mesurés (lot DM1) --------------------------------------------------------------------

DUREES_DEFAUT = Path.home() / ".local/state/openride/durees_bancs.json"
DUREES_GARDEES = 5          # durées finies gardées par signature
MARGE_DUREE = 1.5           # délai joué ≥ 1,5 × la plus longue durée récente
PLAFOND_DELAI = 4.0         # jamais plus de 4 × delai_min
SIGNE_RE = re.compile(r"(?:^|[\s/])([\w-]+\.(?:py|sh))\b|--(scenario|qualite|tour|world|seance)[ =]([\w.-]+)")
DELAI_INTERNE_RE = re.compile(r"--delai-s[ =](\d+)|\btimeout\s+(\d+)")


def signature(commande: str) -> str:
    """Ce qui mesure la même chose d'une file à l'autre : scripts, scénario, qualité, tour, monde, séance ;
    les dossiers de sortie et les têtes n'y entrent pas. Commande sans rien de tout cela : son empreinte."""
    morceaux = []
    for m in SIGNE_RE.finditer(commande):
        morceaux.append(m.group(1) if m.group(1) else f"{m.group(2)}={m.group(3)}")
    return " ".join(dict.fromkeys(morceaux)) or "commande:" + hashlib.sha1(commande.encode()).hexdigest()[:10]


def delais_internes(commande: str) -> list[int]:
    """Délais en secondes des sous-commandes (`--delai-s N`, `timeout N`)."""
    return [int(a or b) for a, b in DELAI_INTERNE_RE.findall(commande)]


# Banc des menus sans durée connue pour sa commande (lot DB-PC, 5 décembre : j33d, banc de 4 scénarios × 3 voies de
# la PR 1299, joué avec 20 min par qualité pour ~25 min de passages, trois DÉLAI ; nuit du 4/12, banc complet joué
# avec 150 min pour ~190 min de passages) : sa durée est estimée passage par passage (scénario × voie), d'après les
# durées mesurées sur le PC (file_bancs/durees_menus.json, banc complet du 5/12) et celles des bancs suivants (notées
# dans durees_bancs.json, clé MENUS_CLE), la plus longue des deux. Passage jamais mesuré : PASSAGE_INCONNU_S
# (au-dessus de 90 % des passages mesurés le 5/12, médiane 64 s) ; démarrage du banc : DEMARRAGE_MENUS_S.
DUREES_MENUS = Path(__file__).resolve().parent / "file_bancs" / "durees_menus.json"
MENUS_CLE = "menu_bench:passages"
PASSAGE_INCONNU_S = 150.0
DEMARRAGE_MENUS_S = 60.0
VOIES_MENUS = ("click", "clavier", "souris")
MENUS_OPT_RE = re.compile(r"--(scenario|voies|repeter|partie)[ =](\S+)")


def passages_menus(commande: str, projet: Path | None) -> list[str] | None:
    """Passages « scénario/voie » d'une commande menu_bench.py (None si ce n'en est pas une) : scénarios donnés par
    --scenario (sinon tous ceux de engine/tests/menu_scenarios), voies de chaque scénario (en-tête `voies`) gardées
    par --voies, × --repeter ; --partie K/N garde un passage sur N."""
    if "menu_bench.py" not in commande:
        return None
    opts: dict[str, list[str]] = {}
    for k, v in MENUS_OPT_RE.findall(commande):
        opts.setdefault(k, []).append(v.strip("'\""))
    base = (projet or Path(__file__).resolve().parents[1]) / "engine" / "tests" / "menu_scenarios"
    noms = opts.get("scenario") or sorted(p.stem for p in base.glob("*.json"))
    voies = [v for v in (opts["voies"][-1].split(",") if "voies" in opts else VOIES_MENUS) if v]
    out: list[str] = []
    for nom in noms:
        chemin = Path(nom) if nom.endswith(".json") else base / f"{nom}.json"
        entete: list[str] = list(VOIES_MENUS)
        with contextlib.suppress(OSError, ValueError, AttributeError):
            entete = list(json.loads(chemin.read_text(encoding="utf-8")).get("voies", VOIES_MENUS))
        out += [f"{Path(nom).stem}/{v}" for v in entete if v in voies]
    out *= max(int(opts.get("repeter", ["1"])[-1] or 1), 1)
    if "partie" in opts and "/" in opts["partie"][-1]:
        with contextlib.suppress(ValueError):
            k, n = (int(x) for x in opts["partie"][-1].split("/", 1))
            out = out[k - 1::n]
    return out


def durees_menus_reference() -> dict[str, float]:
    with contextlib.suppress(OSError, ValueError):
        return {k: float(v) for k, v in json.loads(DUREES_MENUS.read_text(encoding="utf-8"))["passages"].items()}
    return {}


class Durees:
    """Durées des étapes finies, communes à toutes les files du PC : {signature: {"durees": [s…], "delai_s": s,
    "verdict": dernier verdict}}."""

    def __init__(self, chemin: Path | None = None) -> None:
        self.chemin = chemin or Path(os.environ.get("OPENRIDE_DUREES_BANCS", DUREES_DEFAUT)).expanduser()
        self.data: dict[str, dict[str, Any]] = {}
        if self.chemin.is_file():
            with contextlib.suppress(ValueError, OSError):
                self.data = json.loads(self.chemin.read_text(encoding="utf-8"))

    def estimation_menus(self, commande: str, projet: Path | None = None) -> tuple[float, int, int] | None:
        """(secondes estimées, passages, passages jamais mesurés) d'un banc des menus ; None pour une autre commande."""
        passages = passages_menus(commande, projet)
        if passages is None:
            return None
        ref, vus = durees_menus_reference(), self.data.get(MENUS_CLE, {})
        total, inconnus = DEMARRAGE_MENUS_S, 0
        for p in passages:
            connues = [x for x in (ref.get(p), vus.get(p)) if x is not None]
            total += max(connues) if connues else PASSAGE_INCONNU_S
            inconnus += not connues
        return total, len(passages), inconnus

    def delai_min(self, e: Etape, projet: Path | None = None) -> tuple[float, str]:
        """(délai joué en minutes, raison écrite si ce n'est pas `delai_min`)."""
        d = self.data.get(signature(e.commande), {})
        plafond = e.delai_min * PLAFOND_DELAI
        durees = [float(x) for x in d.get("durees", [])]
        if durees:
            mesure = MARGE_DUREE * max(durees) / 60
            if mesure > e.delai_min:
                joue = min(mesure, plafond)
                return joue, f"{MARGE_DUREE:g} × la plus longue durée récente ({max(durees) / 60:.0f} min)"
            return e.delai_min, ""
        if d.get("verdict") == DELAI:
            joue = min(max(2 * float(d.get("delai_s", 0)) / 60, e.delai_min), plafond)
            if joue > e.delai_min:
                return joue, f"dernier passage arrêté à {float(d['delai_s']) / 60:.0f} min sans durée connue"
        est = self.estimation_menus(e.commande, projet)
        if est is not None and MARGE_DUREE * est[0] / 60 > e.delai_min:
            secondes, n, inconnus = est
            return (MARGE_DUREE * secondes / 60,
                    f"{MARGE_DUREE:g} × l'estimation du banc des menus : {n} passages, {secondes / 60:.0f} min"
                    + (f" dont {inconnus} jamais mesurés comptés {PASSAGE_INCONNU_S:.0f} s" if inconnus else ""))
        return e.delai_min, ""

    def noter_menus(self, rapport: Path) -> int:
        """Durées des passages allés au bout sans échec dans les resultats.json d'un banc des menus (sous `rapport`),
        notées sous MENUS_CLE (la plus récente par passage) ; nombre de passages notés."""
        vus = self.data.setdefault(MENUS_CLE, {})
        n = 0
        for chemin in sorted(rapport.rglob("resultats.json")) if rapport.is_dir() else []:
            with contextlib.suppress(OSError, ValueError, TypeError, KeyError):
                for r in json.loads(chemin.read_text(encoding="utf-8")):
                    if not r.get("echecs") and r.get("duree_s"):
                        vus[f"{r['scenario']}/{r['voie']}"] = round(float(r["duree_s"]))
                        n += 1
        if n:
            self.ecrire()
        return n

    def noter(self, e: Etape, verdict: str, duree_s: float, delai_s: float) -> None:
        d = self.data.setdefault(signature(e.commande), {"durees": []})
        if verdict != DELAI:
            d["durees"] = ([*d.get("durees", []), round(duree_s)])[-DUREES_GARDEES:]
        d["verdict"], d["delai_s"] = verdict, round(delai_s)
        self.ecrire()

    def ecrire(self) -> None:
        with contextlib.suppress(OSError):
            self.chemin.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.chemin.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.chemin)


# --- verdict d'une étape -------------------------------------------------------------------------

def classer(code: int, journal: str, lieu: str = "pc") -> tuple[str, str]:
    """(verdict, détail) d'une étape terminée, d'après son code de sortie et son journal. En cloud, les délais de
    capture du rendu logiciel sont retirés des échecs (OK si rien d'autre n'a échoué)."""
    if code == 0:
        return OK, ""
    for motif in MOTIFS_ENV:
        m = motif.search(journal)
        if m:
            return ENV, m.group(0)
    if code == CODE_ENV_BANCS:
        return ENV, f"code {code} (outil ou affichage absent)"
    echecs = LIGNE_ECHEC.findall(journal)          # « [ÉCHEC] libellé : mesure » de menu_bench et sim_bench
    if lieu == "cloud" and echecs:
        lents = [ligne for ligne in echecs if DELAI_CAPTURE_CLOUD.search(ligne)]
        echecs = [ligne for ligne in echecs if not DELAI_CAPTURE_CLOUD.search(ligne)]
        if lents and not echecs:
            return OK, f"{len(lents)} délai(s) de capture du rendu logiciel ignoré(s) (cloud)"
    # Non bloquant seulement pour un banc terminé : un plantage après une ligne de contacts reste un ÉCHEC (O2-03).
    termine = code == CODE_BANC_ECHEC and FIN_BANC.search(journal) is not None
    if echecs and termine and all(CONTACT.search(ligne) for ligne in echecs):
        return CONTACTS, f"{len(echecs)} vérification(s) de contacts (non bloquant, AS11)"
    if echecs and termine and all(CONTACT.search(ligne) or ACOUP.search(ligne) for ligne in echecs):
        n = sum(1 for ligne in echecs if ACOUP.search(ligne))
        return ACOUPS, f"{n} à-coup(s) connu(s), {len(echecs) - n} contact(s) (non bloquant, PI1 et AS11) : {echecs[0]}"[:300]
    if echecs and not termine and all(CONTACT.search(ligne) or ACOUP.search(ligne) for ligne in echecs):
        return ECHEC, f"banc non terminé (code {code}, pas de ligne « Rapport : ») après : {echecs[0]}"[:300]
    if echecs:
        return ECHEC, f"{len(echecs)} échec(s), d'abord : {echecs[0]}"[:300]
    return ECHEC, f"code {code}"


# --- git -----------------------------------------------------------------------------------------

def git(depot: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(depot), *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} : {p.stderr.strip()[-300:]}")
    return p.stdout.strip()


def resoudre_tete(f: File, branche: str, reseau: bool) -> str:
    """Tête de `branche` sur origin. Refspec explicite : le dépôt du user ne suit que main
    (`+refs/heads/main:refs/remotes/origin/main`), un simple `git fetch origin <branche>` n'y crée pas la ref distante
    (pilote arrêté le 19 novembre à 10h30)."""
    if reseau:
        git(f.depot, "fetch", "--quiet", "origin", f"+refs/heads/{branche}:refs/remotes/origin/{branche}")
    return git(f.depot, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branche}^{{commit}}")


MARQUE_TETE = ".file_bancs_tete"


def worktree(f: File, nom: str, tete: str, strategie: str = "") -> Path:
    """Worktree détaché dans sortie/worktrees/nom (le dépôt du user reste sur main, propre). `tete` : un commit, ou
    « sha1+sha2+… » pour un essai assemblé : sha1, puis les suivants fusionnés par-dessus (fusion locale, jamais poussée)."""
    shas = tete.split("+")
    wt = f.sortie / "worktrees" / nom
    marque = wt / MARQUE_TETE
    if (wt / ".git").exists():
        if marque.is_file() and marque.read_text(encoding="utf-8").strip() == tete:
            return wt
        git(wt, "reset", "--quiet", "--hard")
        git(wt, "checkout", "--quiet", "--detach", shas[0])
    else:
        wt.parent.mkdir(parents=True, exist_ok=True)
        git(f.depot, "worktree", "add", "--quiet", "--detach", str(wt), shas[0])
    for sha in shas[1:]:
        try:
            option = ["-X", strategie] if strategie else []
            git(wt, "-c", "user.name=file_bancs", "-c", "user.email=file@bancs", "merge", "--quiet", "--no-edit", *option, sha)
        except RuntimeError as exc:
            with contextlib.suppress(RuntimeError):
                git(wt, "merge", "--abort")
            raise Assemblage(f"assemblage en conflit avec {sha[:8]}") from exc
    marque.write_text(tete + "\n", encoding="utf-8")
    return wt


SCHEMA_SRC = "Open_ride_linux/compiler/src/openride_compiler/worldgen/osmdb.py"
WORLDGEN_SRC = "Open_ride_linux/compiler/src/openride_compiler/worldgen/"
SCHEMA_RE = re.compile(r"^SCHEMA_VERSION\s*=\s*(\d+)", re.M)


def schema_cache(texte: str | None) -> str | None:
    m = SCHEMA_RE.search(texte or "")
    return m.group(1) if m else None


# Constantes qu'une seule PR d'un paquet peut changer : deux changements dans un même banc ne se démêlent pas
# (format des carrés du monde ouvert, schéma du cache, révision du contrat IPC).
VERSIONS = {
    "WORLDGEN_VERSION": ("Open_ride_linux/compiler/src/openride_compiler/worldgen/squares.py",
                         re.compile(r"^WORLDGEN_VERSION\s*=\s*(\d+)", re.M)),
    "SCHEMA_VERSION": (SCHEMA_SRC, SCHEMA_RE),
    "révision IPC": ("Open_ride_linux/core/src/openride_core/ipc_server.py",
                     re.compile(r"^CONTRACT_REV\s*=\s*[\"']([^\"']+)[\"']", re.M)),
}


def lire_version(depot: Path, sha: str, chemin: str, motif: re.Pattern) -> str | None:
    try:
        m = motif.search(git(depot, "show", f"{sha}:{chemin}"))
    except RuntimeError:
        return None
    return m.group(1) if m else None


def versions_changees(depot: Path, sha: str, main: str) -> dict[str, tuple[str | None, str | None]]:
    """Constantes de VERSIONS changées par la branche `sha` depuis son point de départ sur main (merge-base) :
    une branche partie avant une montée de main n'est pas comptée comme un changement."""
    base = git(depot, "merge-base", sha, main)
    out = {}
    for nom, (chemin, motif) in VERSIONS.items():
        avant, apres = lire_version(depot, base, chemin, motif), lire_version(depot, sha, chemin, motif)
        if avant != apres:
            out[nom] = (avant, apres)
    return out


def fichiers_changes(depot: Path, sha: str, main: str) -> set[str]:
    base = git(depot, "merge-base", sha, main)
    return {l for l in git(depot, "diff", "--name-only", base, sha).splitlines() if l}


def verifier_paquet(depot: Path, pr: PR, shas: list[str], main: str) -> tuple[list[str], list[str]]:
    """(refus, avis) d'un paquet dont les membres ont les têtes `shas`. Refus : deux membres changent la même
    constante de VERSIONS, ou leurs branches ne s'assemblent pas sans conflit. Avis : fichiers touchés par
    plusieurs membres (le plan veut des PR sur des fichiers distincts ; les docs communes sont fréquentes)."""
    refus, avis = [], []
    par_const: dict[str, list[str]] = {}
    fichiers: dict[str, list[str]] = {}
    for m, sha in zip(pr.membres, shas):
        for nom, (avant, apres) in versions_changees(depot, sha, main).items():
            par_const.setdefault(nom, []).append(f"{m.id} ({avant} → {apres})")
        for chemin in fichiers_changes(depot, sha, main):
            fichiers.setdefault(chemin, []).append(m.id)
    for nom, qui in par_const.items():
        if len(qui) > 1:
            refus.append(f"{nom} changé par {len(qui)} PR : {', '.join(qui)} (une seule par paquet)")
    communs = sorted(c for c, qui in fichiers.items() if len(qui) > 1)
    if communs:
        avis.append(f"{len(communs)} fichier(s) touché(s) par plusieurs PR : {', '.join(communs[:5])}"
                    + (" …" if len(communs) > 5 else ""))
    # Assemblage à blanc (git merge-tree, rien n'est écrit dans le dépôt de travail) : mêmes fusions que worktree().
    courant = shas[0]
    option = ["-X", pr.strategie] if pr.strategie else []
    for m, sha in zip(pr.membres[1:], shas[1:]):
        p = subprocess.run(["git", "-C", str(depot), "merge-tree", "--write-tree", "--name-only", *option, courant, sha],
                           capture_output=True, text=True, check=False)
        if p.returncode == 1:
            conflits = [l for l in p.stdout.splitlines()[1:] if l and not l.startswith(("Auto-merging", "CONFLICT"))]
            refus.append(f"assemblage en conflit avec {m.id} : {', '.join(conflits[:5]) or 'voir git merge'}")
            break
        if p.returncode != 0:
            avis.append(f"assemblage non vérifié à blanc (git trop ancien ?) : {p.stderr.strip()[-120:]}")
            break
        arbre = p.stdout.splitlines()[0]
        courant = git(depot, "-c", "user.name=file_bancs", "-c", "user.email=file@bancs", "commit-tree", arbre,
                      "-p", courant, "-p", sha, "-m", "essai de paquet")
    return refus, avis


def scissions(f: File, etat: Etat) -> list[PR]:
    """PR séparées des paquets en échec : pour chaque membre, la fumée du paquet et seulement les étapes en échec
    (marquées SCINDÉ dans le paquet), sur sa branche seule. Calculées depuis etat.json, donc stables d'un appel à
    l'autre (`etat`, `relancer --pr p1.r930`)."""
    out = []
    for pr in f.prs:
        if not pr.est_paquet:
            continue
        faits = etat.data["prs"].get(pr.id, {})
        echecs = [e for e in pr.etapes if (faits.get(e.id) or {}).get("verdict") == SCINDE]
        if not echecs:
            continue
        fum = [e for e in pr.etapes if e.id == FUMEE and e not in echecs]
        for m in pr.membres:
            out.append(PR(f"{pr.id}.{m.id}", m.branche, m.pr, m.tete, pr.risque, pr.cache, [*fum, *echecs], pr.rang,
                          categorie=m.categorie, paquet=pr.id))
    return out


def toutes(f: File, etat: Etat) -> list[PR]:
    return sorted([*f.prs, *scissions(f, etat)], key=lambda p: (p.risque, p.rang, p.id))


def defauts_assemblage(f: File, etat: Etat, prs: list[PR] | None = None, lieu: str | None = None) -> list[str]:
    """Étapes SCINDÉ d'un paquet que chaque PR seule a passées : l'assemblage qui sera fusionné échoue alors que
    chaque PR passe (revue O2-02). Compté en échec (code 1), jamais un code 0."""
    out = []
    separees = [p for p in toutes(f, etat) if p.paquet]
    for pr in prs if prs is not None else f.prs:
        if not pr.est_paquet:
            continue
        for e in pr.etapes:
            if (lieu and e.lieu != lieu) or (etat.get(pr, e) or {}).get("verdict") != SCINDE:
                continue
            verdicts = [(etat.get(s, e) or {}).get("verdict") for s in separees if s.paquet == pr.id]
            if verdicts and all(v in ACQUIS for v in verdicts):
                out.append(f"{pr.id}/{e.id}")
    return out


AMORCE = ".file_bancs_amorce"
AMORCE_VERSION = "2 brut seul"        # 1 (19 novembre) : copie de tout le cache, balades du user comprises


def cache_separe(f: File, pr: PR, log=print) -> Path:
    """Dossier OPENRIDE_BANC_CACHES de la PR, amorcé une fois depuis le cache réel du monde ouvert avec les seules
    données téléchargées (`brut/` : OSM, tuiles, relief) et leurs lignes de l'index. Jamais `seances/` (balades du
    user), `genere/` (carrés d'autres zones), ni `mesures/` : signalement du 21 novembre, 107 balades anciennes du
    user dans un cache « séparé ». Un cache amorcé par l'ancienne copie complète est refait."""
    racine = f.sortie / "caches" / pr.id
    monde = racine / "monde"
    marque = monde / AMORCE
    if monde.exists() and not (marque.is_file() and marque.read_text(encoding="utf-8").strip() == AMORCE_VERSION):
        log(f"  cache séparé de {pr.id} amorcé par une copie complète : refait avec les données brutes seules")
        shutil.rmtree(monde)
    if not monde.exists():
        racine.mkdir(parents=True, exist_ok=True)
        tmp = racine / "monde.amorce"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        reel = Path.home() / "OpenRide" / "Cache" / "monde"
        if (reel / "brut").is_dir():
            subprocess.run(["cp", "-a", "--reflink=auto", str(reel / "brut"), str(tmp / "brut")], check=True)
        index = reel / "index.sqlite"
        if index.is_file():
            amorcer_index(index, tmp / "index.sqlite")
        (tmp / AMORCE).write_text(AMORCE_VERSION + "\n", encoding="utf-8")
        os.replace(tmp, monde)
    return racine


def amorcer_index(reel: Path, dest: Path) -> None:
    """Copie de l'index du cache réel réduite aux entrées de `brut/` ; les régions installées (nom, emprise,
    épinglage) sont gardées. Les fichiers (`index.sqlite` et son journal `-wal`) sont copiés d'abord, puis seule la
    copie est ouverte : sqlite n'ouvre jamais l'index réel, qui est en mode WAL et recevrait sinon `-shm` et `-wal`
    (revue O2-13 : aucune écriture dans ~/OpenRide/Cache/monde). Index illisible : pas d'index, le cache le
    reconstruit depuis le disque."""
    try:
        for suffix in ("-wal", "-shm", "-journal"):
            Path(f"{dest}{suffix}").unlink(missing_ok=True)
        shutil.copyfile(reel, dest)
        wal = Path(f"{reel}-wal")
        if wal.is_file():
            shutil.copyfile(wal, f"{dest}-wal")
        dst = sqlite3.connect(dest)
        with contextlib.closing(dst):
            dst.execute("DELETE FROM entries WHERE path NOT LIKE 'brut/%'")
            dst.commit()
            dst.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except (sqlite3.Error, OSError):
        for suffix in ("", "-wal", "-shm", "-journal"):
            Path(f"{dest}{suffix}").unlink(missing_ok=True)


# --- exécution -----------------------------------------------------------------------------------

def environnement_etape(depot: Path, projet: Path) -> dict[str, str]:
    """Environnement d'une étape, comme job.sh du fil de fusion : sources du worktree d'abord (PYTHONPATH : core et
    compilateur, sinon « No module named 'openride_compiler' » dans les tests de l'engine, 19 novembre), environnement
    Python du dépôt du user (core/.venv : VIRTUAL_ENV, PATH, et lien core/.venv dans le worktree), chiffres à la C,
    aucune fenêtre bloquante."""
    env = dict(os.environ)
    env.pop("OPENRIDE_BANC_CACHES", None)
    sources = [str(projet / "core" / "src"), str(projet / "compiler" / "src")]
    env["PYTHONPATH"] = os.pathsep.join([*sources, *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])])
    venv = depot / "Open_ride_linux" / "core" / ".venv"
    if (venv / "bin" / "python").exists():
        env["VIRTUAL_ENV"] = str(venv)
        env["PATH"] = os.pathsep.join([str(venv / "bin"), env.get("PATH", "")])
        lien = projet / "core" / ".venv"
        if (projet / "core").is_dir() and not lien.exists() and not lien.is_symlink():
            lien.symlink_to(venv)
    env["LC_NUMERIC"] = "C"
    env["OPENRIDE_NO_GUI"] = "1"
    # Conteneur cloud préparé par file_bancs/prepare_cloud.sh : $GODOT sans accolades dans les commandes
    # (les accolades des commandes sont celles de str.format).
    godot_env = Path.home() / ".cache" / "godot-4.7.2" / "env"
    if not env.get("GODOT") and godot_env.is_file():
        for ligne in godot_env.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("GODOT="):
                env["GODOT"] = ligne.split("=", 1)[1].strip()
    return env


class Arret(Exception):
    """Ctrl-C ou SIGTERM : l'étape en cours est arrêtée sans verdict."""


def jouer(commande: str, cwd: Path, env: dict[str, str], journal: Path, delai_s: float) -> tuple[int | None, str]:
    """Lance la commande dans son groupe de processus ; (code, texte du journal), code None si délai dépassé."""
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("w", encoding="utf-8") as out:
        p = subprocess.Popen(commande, shell=True, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            code: int | None = p.wait(timeout=delai_s)
        except subprocess.TimeoutExpired:
            code = None
        except BaseException:
            tuer(p)
            raise
        if code is None:
            tuer(p)
    return code, journal.read_text(encoding="utf-8", errors="replace")


def tuer(p: subprocess.Popen) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, sig)
        try:
            p.wait(timeout=10)
            return
        except subprocess.TimeoutExpired:
            continue


class Runner:
    def __init__(self, f: File, reseau: bool = True, log=print, lieu: str = "pc") -> None:
        self.f, self.reseau, self.log, self.lieu = f, reseau, log, lieu
        self.etat = Etat(f.sortie / "etat.json")
        self.durees = Durees()
        self.tetes: dict[str, str] = {}
        self.verifies: dict[str, str] = {}         # paquet → têtes déjà vérifiées

    def etapes(self, pr: PR) -> list[Etape]:
        """Étapes jouées ici : celles du lieu (pc ou cloud). En cloud, la fumée du PC ne conditionne rien."""
        return [e for e in pr.etapes if e.lieu == self.lieu]

    def tete(self, branche: str) -> str:
        if branche not in self.tetes:
            self.tetes[branche] = resoudre_tete(self.f, branche, self.reseau)
        return self.tetes[branche]

    def relire(self, pr: PR) -> None:
        """Têtes de la PR relues (git fetch) avant ses étapes : une branche poussée pendant la nuit est vue."""
        for b in (pr.branche, *pr.assemblage):
            self.tetes.pop(b, None)

    def tete_pr(self, pr: PR) -> str:
        if pr.est_paquet:
            shas = []
            for m in pr.membres:
                sha = self.tete(m.branche)
                if not sha.startswith(m.tete or ""):
                    raise TeteChangee(f"{m.id} : tête {sha[:8]} au lieu de {m.tete} (file à mettre à jour)")
                shas.append(sha)
            return "+".join(shas)
        sha = self.tete(pr.branche)
        if pr.tete and not sha.startswith(pr.tete):
            raise TeteChangee(f"tête {sha[:8]} au lieu de {pr.tete} (file à mettre à jour)")
        return "+".join([sha, *(self.tete(b) for b in pr.assemblage)])

    def a_jouer(self, pr: PR, e: Etape, mode: str) -> bool:
        v = self.etat.get(pr, e)
        if v is not None and v["verdict"] == SCINDE:
            return False                          # rejouée PR par PR (scissions), jamais plus en paquet
        if v is None or v["verdict"] not in ACQUIS:
            return True
        try:
            sha = self.tete("main") if e.sur == "main" else self.tete_pr(pr)
        except (TeteChangee, RuntimeError):         # tête changée, branche disparue, réseau : executer le note
            return True
        if v.get("tete") == sha and v.get("empreinte", e.empreinte) == e.empreinte:
            return False
        # Après correction (relancer), une étape OK d'une tête précédente reste acquise (règle 6 du plan).
        return mode == "lancer"

    def pause(self) -> bool:
        return (self.f.sortie / "PAUSE").exists()

    def portail(self, pr: PR, e: Etape) -> bool:
        """Attend que `avant_etape` rende 0 (fenêtre de pause du user, Godot du user fermé…) ; faux si PAUSE."""
        attente = False
        while self.f.avant_etape and self.lieu == "pc":
            env = {**os.environ, "FILE_PR": pr.id, "FILE_ETAPE": e.id,
                   "FILE_DUREE_MIN": f"{self.durees.delai_min(e)[0]:.0f}"}
            p = subprocess.run(self.f.avant_etape, shell=True, env=env, capture_output=True, text=True, check=False)
            if p.returncode == 0:
                break
            if not attente:
                raison = (p.stdout + p.stderr).strip().splitlines()[-1:] or [f"code {p.returncode}"]
                self.log(f"  en attente avant {pr.id}/{e.id} : {raison[0]}")
                attente = True
            if self.pause():
                return False
            time.sleep(self.f.attente_s)
        return not self.pause()

    def apres(self, pr: PR, e: Etape, verdict: str, dossier: Path) -> bool | None:
        if not self.f.apres_etape:
            return None
        cmd = self.f.apres_etape.format(dossier=shlex.quote(str(dossier)), pr=shlex.quote(pr.id),
                                        etape=shlex.quote(e.id), verdict=shlex.quote(verdict))
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=False)
        if p.returncode:
            self.log(f"  après l'étape : code {p.returncode} {(p.stdout + p.stderr).strip()[-200:]}")
        return p.returncode == 0

    def schema_refuse(self, pr: PR, wt: Path, sha: str = "") -> str | None:
        """`cache = "reel"` écrit en toutes lettres : refusé si la PR change le schéma du cache (règle du 19 novembre)
        ou le code de génération des carrés depuis son départ de main (merge-base ; revue O2-05 : des carrés d'une PR écrits sous la même
        WORLDGEN_VERSION seraient relus par le jeu de main). Doute (main illisible, réseau) : refusé aussi."""
        if pr.cache == "separe":
            return None
        conseil = "cache = \"separe\" obligatoire, jamais le cache réel du user"
        try:
            main = self.tete("main")
            src = wt / SCHEMA_SRC
            branche = schema_cache(src.read_text(encoding="utf-8")) if src.is_file() else None
            schema_main = lire_version(self.f.depot, main, SCHEMA_SRC, SCHEMA_RE)
            tetes = [x for x in (sha or "").split("+") if x] or [git(wt, "rev-parse", "HEAD")]
            change = [t for t in tetes if git(self.f.depot, "diff", "--name-only", f"{main}...{t}", "--", WORLDGEN_SRC)]
        except (OSError, RuntimeError) as exc:
            return f"cache réel non vérifiable ({str(exc)[:120]}) : {conseil}"
        if branche and schema_main and branche != schema_main:
            return f"PR qui change le schéma du cache ({schema_main} → {branche}) : {conseil}"
        if change:
            return f"PR qui change la génération du monde ouvert ({WORLDGEN_SRC}) : {conseil}"
        return None

    def noter(self, pr: PR, e: Etape, verdict: str, detail: str, sha: str | None) -> str:
        self.etat.put(pr, e, {"verdict": verdict, "detail": detail, "tete": sha, "empreinte": e.empreinte,
                              "fin": datetime.now().isoformat(timespec="seconds")})
        self.log(f"  {verdict} {detail}")
        return verdict

    def executer(self, pr: PR, e: Etape, commun: Path | None = None) -> str | None:
        """Joue une étape et note son verdict ; None si la file s'est mise en pause avant. `commun` : dossier
        `{commun}` imposé (témoin sur main : celui de la fumée de la PR rejouée sur main)."""
        if not self.portail(pr, e):
            return None
        try:
            sha = self.tete("main") if e.sur == "main" else self.tete_pr(pr)
        except (TeteChangee, RuntimeError) as exc:   # RuntimeError : git fetch (branche supprimée, réseau), O2-04
            return self.noter(pr, e, ENV, str(exc)[:300], None)
        try:
            if pr.est_paquet and e.sur == "branche":
                refus = self.refus_paquet(pr, sha)
                if refus:
                    return self.noter(pr, e, REFUSE, refus, sha)
            nom = "main" if e.sur == "main" else pr.id
            wt = worktree(self.f, nom, sha, "" if e.sur == "main" else pr.strategie)
        except (Assemblage, RuntimeError) as exc:
            return self.noter(pr, e, ENV, str(exc)[:300], sha)
        if e.sur == "branche":
            refus = self.schema_refuse(pr, wt, sha)
            if refus:
                return self.noter(pr, e, ENV, refus, sha)
        dossier = self.f.sortie / ("main" if e.sur == "main" else pr.id) / (e.empreinte if e.sur == "main" else e.id)
        dossier.mkdir(parents=True, exist_ok=True)
        projet = wt / "Open_ride_linux"
        commun = commun or self.f.sortie / ("main" if e.sur == "main" else pr.id) / COMMUN
        commun.mkdir(parents=True, exist_ok=True)
        cmd = e.commande.format(sortie=shlex.quote(str(dossier / "rapport")), commun=shlex.quote(str(commun)),
                                worktree=shlex.quote(str(wt)),
                                projet=shlex.quote(str(projet)), depot=shlex.quote(str(self.f.depot)))
        env = environnement_etape(self.f.depot, projet)
        if pr.cache == "separe" and e.sur == "branche":
            env["OPENRIDE_BANC_CACHES"] = str(cache_separe(self.f, pr, self.log))
        delai, raison = self.durees.delai_min(e, projet if projet.is_dir() else None)
        self.log(f"→ {pr.id}/{e.id} sur {'main' if e.sur == 'main' else pr.branche} {sha[:8]} "
                 f"(délai {delai:.0f} min{f' : {raison}' if raison else ''})")
        t0 = time.monotonic()
        code, texte = jouer(cmd, projet if projet.is_dir() else wt, env, dossier / "journal.txt", delai * 60)
        if code is None:
            verdict, detail = DELAI, f"arrêtée après {delai:.0f} min"
        else:
            verdict, detail = classer(code, texte, e.lieu)
        duree = time.monotonic() - t0
        if verdict not in (ENV, BLOQUE, REFUSE):
            self.durees.noter(e, verdict, duree, delai * 60)
        self.durees.noter_menus(dossier / "rapport")
        resultat = {"verdict": verdict, "detail": detail, "tete": sha, "empreinte": e.empreinte,
                    "duree_s": round(duree), "delai_s": round(delai * 60), "code": code, "dossier": str(dossier),
                    "fin": datetime.now().isoformat(timespec="seconds")}
        self.etat.put(pr, e, resultat)
        self.log(f"  {verdict} {detail}".rstrip())
        pousse = self.apres(pr, e, verdict, dossier)
        if pousse is not None:
            self.etat.put(pr, e, {**resultat, "apres_etape": "OK" if pousse else "ÉCHEC"})
        return verdict

    def refus_paquet(self, pr: PR, sha: str) -> str | None:
        """Composition du paquet vérifiée une fois par jeu de têtes (VERSIONS, assemblage à blanc)."""
        if pr.id not in self.verifies or not self.verifies[pr.id].startswith(sha + "|"):
            refus, avis = verifier_paquet(self.f.depot, pr, sha.split("+"), self.tete("main"))
            for a in avis:
                self.log(f"  {pr.id} : {a}")
            self.verifies[pr.id] = sha + "|" + " ; ".join(refus)
        texte = self.verifies[pr.id].split("|", 1)[1]
        return f"paquet refusé : {texte}" if texte else None

    def fumee_ok(self, pr: PR) -> bool:
        fum = next((e for e in self.etapes(pr) if e.id == FUMEE), None)
        if fum is None:
            return True
        v = self.etat.get(pr, fum)
        return v is not None and v["verdict"] in ACQUIS

    def autocontrole(self) -> str | None:
        """Garde-fou 3 : l'outil de banc mesure-t-il bien ce qu'on lui demande ? Banc court sur main, une fois par
        commit de main (verdict repris ensuite). Rend le verdict, ou None si la file s'est mise en pause."""
        cmd = self.f.autocontrole.replace("{native}", "--native " if self.lieu == "pc" else "")
        e = Etape(AUTOCONTROLE, cmd, AUTOCONTROLE_DELAI_MIN, "main", self.lieu)
        pr = PR(AUTOCONTROLE, "main")
        if self.a_jouer(pr, e, "lancer"):
            self.log("Auto-contrôle de l'outil de banc sur main (garde-fou 3)")
            if self.executer(pr, e) is None:
                return None
        return (self.etat.get(pr, e) or {}).get("verdict", ENV)

    def lancer(self, mode: str = "lancer", seulement: set[str] | None = None, fumees_seules: bool = False) -> int:
        if self.f.autocontrole:
            verdict = self.autocontrole()
            if verdict is None:
                return 3
            if verdict not in ACQUIS:
                self.log(f"OUTIL DE BANC EN DÉFAUT : auto-contrôle {verdict} sur main ; file non lancée (code "
                         f"{CODE_OUTIL_EN_DEFAUT}). Corriger l'outil, ou `[file] autocontrole = false` en connaissance de cause.")
                ecrire_tableau(self.f, self.etat, self.tetes)
                return CODE_OUTIL_EN_DEFAUT
        prs = [p for p in toutes(self.f, self.etat) if not seulement or p.id in seulement or p.paquet in seulement]
        code = self.jouer_liste(prs, mode, fumees_seules)
        if code is not None:
            return code
        # 3. Paquets en échec : séparés PR par PR, seulement les étapes en échec (plan du 20 novembre).
        nouvelles = self.scinder([p for p in prs if p.est_paquet])
        if nouvelles and not fumees_seules:
            code = self.jouer_liste(nouvelles, "lancer", False)
            if code is not None:
                return code
            prs += nouvelles
        ecrire_tableau(self.f, self.etat, self.tetes)
        return self.code(prs)

    def jouer_liste(self, prs: list[PR], mode: str, fumees_seules: bool) -> int | None:
        """Fumées puis longues étapes ; 3 si la file s'est mise en pause, sinon None."""
        # 1. Fumées de toute la file : une PR qui ne peut pas démarrer est écartée en minutes, pas en heures.
        for pr in prs:
            fum = next((e for e in self.etapes(pr) if e.id == FUMEE), None)
            if fum is None:
                continue
            doit = self.a_jouer(pr, fum, "lancer")
            if mode == "relancer":   # après correction : fumée rejouée sur la nouvelle tête avant les étapes
                doit = doit or any(self.a_jouer(pr, e, mode) for e in self.etapes(pr) if e.id != FUMEE)
            if doit:
                self.relire(pr)
                if self.executer(pr, fum) is None:
                    return 3
        if fumees_seules:
            return None
        # 2. Longues étapes, PR par PR dans l'ordre du risque.
        for pr in prs:
            longues = [e for e in self.etapes(pr) if e.id != FUMEE]
            self.relire(pr)
            if not self.fumee_ok(pr):
                for e in longues:
                    if self.a_jouer(pr, e, mode):
                        self.etat.put(pr, e, {"verdict": BLOQUE, "detail": "fumée non passée", "tete": None,
                                              "empreinte": e.empreinte})
                continue
            for e in longues:
                if not self.a_jouer(pr, e, mode):
                    continue
                verdict = self.executer(pr, e)
                if verdict is None:
                    return 3
                if verdict == ECHEC and self.f.temoin_main and e.sur == "branche" and not pr.est_paquet:
                    if self.temoin(pr, e) is None:
                        return 3
        return None

    def temoin(self, pr: PR, e: Etape) -> str | None:
        """Garde-fou 2 (27 novembre, rDPS1 et pile à-coups : des échecs de l'outil pris pour des échecs de PR) :
        l'étape en ÉCHEC est rejouée sur main, précédée de la fumée de la PR rejouée sur main (mêmes mondes dans un
        `{commun}` à elle). Main en ÉCHEC aussi : la PR passe ÉCHEC AUSSI SUR MAIN (non bloquant) ; main OK : ÉCHEC
        confirmé. Verdicts de main partagés par commit et par commande. None si la file s'est mise en pause."""
        fum = next((x for x in self.etapes(pr) if x.id == FUMEE), None)
        commun = self.f.sortie / "main" / COMMUN / (fum.empreinte if fum else "sans-fumee")
        jouees = []
        if fum is not None:
            jouees.append(Etape(f"{FUMEE}.main", fum.commande, fum.delai_min, "main", fum.lieu))
        jouees.append(Etape(f"{e.id}.main", e.commande, e.delai_min, "main", e.lieu))
        temoin, quoi = {"verdict": ENV, "detail": "témoin non joué"}, "étape"
        for t in jouees:
            quoi = "fumée" if t.id.startswith(FUMEE + ".") else "étape"
            self.log(f"  témoin sur main de {pr.id}/{e.id} : {t.id}")
            deja = self.etat.get(pr, t)
            try:
                main_sha = self.tete("main")
            except RuntimeError:
                main_sha = None
            # Déjà jugée sur ce commit de main (par une autre PR, ou à une reprise) : verdict repris, pas rejoué.
            if not (deja and deja.get("tete") == main_sha and deja["verdict"] != ENV) \
                    and self.executer(pr, t, commun) is None:
                return None
            temoin = self.etat.get(pr, t) or temoin
            if temoin["verdict"] not in ACQUIS:
                break
        v = self.etat.get(pr, e) or {}
        main = str(temoin.get("tete") or "?")[:8]
        if temoin["verdict"] == ECHEC and quoi == "étape":
            verdict = ECHEC_MAIN
            detail = f"main {main} échoue aussi (défaut de l'outil ou de main) : {temoin.get('detail', '')}"
        else:
            verdict = ECHEC
            detail = (f"main {main} : {quoi} {temoin['verdict']}" if temoin["verdict"] not in ACQUIS
                      else f"main {main} passe : échec propre à la branche") + f" ; branche : {v.get('detail', '')}"
        self.etat.put(pr, e, {**v, "verdict": verdict, "detail": detail[:300], "temoin_main": temoin["verdict"]})
        self.log(f"  {pr.id}/{e.id} : {verdict} ({detail[:160]})")
        return verdict

    def scinder(self, paquets: list[PR]) -> list[PR]:
        """Marque SCINDÉ les étapes du PC en ÉCHEC ou DÉLAI des paquets (pas ENVIRONNEMENT ni REFUSÉ : le PC ou la
        composition, pas une PR) et rend les PR séparées nouvelles. Une étape cloud n'est jamais séparée d'office :
        ses captures servent à toutes les PR du paquet et se relisent sur la planche (nuit du 20 novembre)."""
        avant = {p.id for p in scissions(self.f, self.etat)}
        for pr in paquets:
            for e in self.etapes(pr):
                v = self.etat.get(pr, e)
                if e.sur == "branche" and e.lieu == "pc" and v and v["verdict"] in (ECHEC, DELAI):
                    self.etat.put(pr, e, {**v, "verdict": SCINDE, "avant": v["verdict"],
                                          "detail": f"{v['verdict']} en paquet, rejouée PR par PR : {v.get('detail', '')}"[:300]})
                    self.log(f"  {pr.id}/{e.id} : {v['verdict']} en paquet, séparé PR par PR")
            # Fumée du paquet en échec : ses longues étapes, BLOQUÉES, sont rejouées PR par PR elles aussi (O2-02),
            # sinon la matrice ne tournerait pour personne.
            fum = next((e for e in self.etapes(pr) if e.id == FUMEE), None)
            if fum is not None and (self.etat.get(pr, fum) or {}).get("verdict") == SCINDE:
                for e in self.etapes(pr):
                    v = self.etat.get(pr, e)
                    if e.sur == "branche" and e.lieu == "pc" and v and v["verdict"] == BLOQUE:
                        self.etat.put(pr, e, {**v, "verdict": SCINDE, "avant": BLOQUE,
                                              "detail": "fumée du paquet en échec, rejouée PR par PR"})
        return [p for p in scissions(self.f, self.etat) if p.id not in avant and p.paquet in {q.id for q in paquets}]

    def code(self, prs: list[PR]) -> int:
        for pr in prs:
            for e in self.etapes(pr):
                v = self.etat.get(pr, e)
                if v is not None and v["verdict"] in EN_ECHEC:
                    return 1
        if defauts_assemblage(self.f, self.etat, prs, self.lieu):
            return 1
        return 0


# --- tableau -------------------------------------------------------------------------------------

def nom_pr(pr: PR) -> str:
    if pr.est_paquet:
        return f"{pr.id} (" + " + ".join(f"#{m.pr}" if m.pr else m.id for m in pr.membres) + ")"
    return f"#{pr.pr} {pr.id}" if pr.pr else pr.id


def tableau(f: File, etat: Etat, tetes: dict[str, str] | None = None) -> str:
    prs = toutes(f, etat)
    noms = list(dict.fromkeys(e.id for pr in prs for e in pr.etapes))
    lignes = ["| PR | " + " | ".join(noms) + " |", "|---|" + "---|" * len(noms)]
    for pr in prs:
        cases = []
        for n in noms:
            e = next((x for x in pr.etapes if x.id == n), None)
            if e is None:
                cases.append("")
                continue
            v = etat.get(pr, e)
            if v is None:
                cases.append(A_FAIRE + (" (cloud)" if e.lieu == "cloud" else ""))
                continue
            txt = v["verdict"]
            branches = ["main"] if e.sur == "main" else [pr.branche, *pr.assemblage]
            connues = [(tetes or {}).get(b) for b in branches]
            tete = "+".join(connues) if all(connues) else None
            if v.get("tete") and tete and v["tete"] != tete:
                txt += f" (sur tête {v['tete'][:8]})"
            cases.append(txt)
        lignes.append(f"| {nom_pr(pr)} | " + " | ".join(cases) + " |")
    return "\n".join(lignes) + "\n"


def ecrire_tableau(f: File, etat: Etat, tetes: dict[str, str] | None = None) -> str:
    txt = tableau(f, etat, tetes)
    details = []
    for pr in toutes(f, etat):
        for e in pr.etapes:
            v = etat.get(pr, e)
            if v and v["verdict"] not in (OK,) and v.get("detail"):
                details.append(f"- {pr.id}/{e.id} : {v['verdict']}, {v['detail']}")
    for x in defauts_assemblage(f, etat):
        details.append(f"- {x} : DÉFAUT D'ASSEMBLAGE, en échec en paquet mais passée par chaque PR seule (compté en échec)")
    auto = etat.data["main"].get(Etape(AUTOCONTROLE, f.autocontrole.replace("{native}", "--native ")).empreinte) \
        or etat.data["main"].get(Etape(AUTOCONTROLE, f.autocontrole.replace("{native}", "")).empreinte)
    if f.autocontrole:
        tete = f" sur main {str(auto.get('tete') or '?')[:8]}" if auto else ""
        txt = (f"Auto-contrôle de l'outil{tete} : {auto['verdict'] if auto else A_FAIRE}"
               + (f", {auto['detail']}" if auto and auto.get("detail") else "")
               + (" : OUTIL DE BANC EN DÉFAUT, file non lancée" if auto and auto["verdict"] not in ACQUIS else "")
               + "\n\n" + txt)
    md = f"# File des bancs : {f.sortie.name}\n\n{txt}" + ("\n" + "\n".join(details) + "\n" if details else "")
    f.sortie.mkdir(parents=True, exist_ok=True)
    (f.sortie / "etat.md").write_text(md, encoding="utf-8")
    return md


# --- ligne de commande ---------------------------------------------------------------------------

@contextlib.contextmanager
def verrou(sortie: Path):
    """Une seule file à la fois sur ce dossier de sortie."""
    sortie.mkdir(parents=True, exist_ok=True)
    with (sortie / ".verrou").open("w") as fd:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FileInvalide(f"une file tourne déjà sur {sortie}") from None
        yield


def _arret(*_: Any) -> None:
    raise Arret()


RECETTE_TITRE = re.compile(r"^(#{2,4})\s*(?:\d+\.\s*)?Recette PC\b.*$", re.M | re.I)
RECETTE_CATEGORIE = re.compile(r"^\s*[-*]?\s*\**\s*Cat[ée]gorie\s*\**\s*:\s*\**\s*(rendu|logique)\b", re.M | re.I)


def categorie_recette(texte: str) -> tuple[str, str]:
    """(catégorie, raison) lue dans la section « Recette PC » d'une PR ou d'un cahier de lot : ligne
    « Catégorie : rendu » ou « Catégorie : logique ». Absente ou illisible : rendu (en cas de doute, rendu)."""
    m = RECETTE_TITRE.search(texte)
    if not m:
        return RENDU, "pas de section « Recette PC » : rendu par défaut"
    suite = texte[m.end():]
    fin = re.search(rf"^#{{1,{len(m.group(1))}}}\s", suite, re.M)
    section = suite[:fin.start()] if fin else suite
    c = RECETTE_CATEGORIE.search(section)
    if not c:
        return RENDU, "ligne « Catégorie : » absente de « Recette PC » : rendu par défaut"
    return c.group(1).lower(), "lue dans « Recette PC »"


def importer(f: File, etat: Etat, autre: Path) -> int:
    """Recopie dans l'état du PC les verdicts des étapes `lieu = "cloud"` d'un etat.json joué en cloud."""
    try:
        data = json.loads(autre.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FileInvalide(f"{autre} : {exc}") from exc
    n = 0
    for pr in toutes(f, etat):
        for e in pr.etapes:
            if e.lieu != "cloud":
                continue
            v = data.get("main", {}).get(e.empreinte) if e.sur == "main" else data.get("prs", {}).get(pr.id, {}).get(e.id)
            if v:
                etat.put(pr, e, {**v, "importe": str(autre)})
                n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="File des bancs du PC en étapes courtes, avec reprise.")
    ap.add_argument("action", choices=("lancer", "relancer", "etat", "verifier", "importer", "categorie"))
    ap.add_argument("file", type=Path, help="fichier de file TOML (categorie : corps de la PR, « - » pour l'entrée)")
    ap.add_argument("--pr", action="append", help="seulement ces PR (identifiant de la file, répétable)")
    ap.add_argument("--seulement-fumees", action="store_true", help="jouer seulement les fumées")
    ap.add_argument("--sans-reseau", action="store_true", help="pas de git fetch : têtes lues dans origin/*")
    ap.add_argument("--lieu", choices=LIEUX, default="pc",
                    help="pc (défaut) : étapes du PC ; cloud : étapes sans GPU (lieu = \"cloud\"), sans portail")
    ap.add_argument("--depuis", type=Path, help="importer : etat.json de la file jouée en cloud")
    args = ap.parse_args(argv)
    try:
        if args.action == "categorie":
            texte = sys.stdin.read() if str(args.file) == "-" else args.file.read_text(encoding="utf-8")
            cat, raison = categorie_recette(texte)
            print(f"{cat} ({raison}) : " + ", ".join(MATRICE[cat]) + (" après la fumée" if cat == LOGIQUE else ""))
            return 0
        f = lire_file(args.file)
        etat0 = Etat(f.sortie / "etat.json")
        inconnues = set(args.pr or ()) - {p.id for p in toutes(f, etat0)}
        if inconnues:
            raise FileInvalide(f"PR absentes de la file : {', '.join(sorted(inconnues))}")
        if args.action == "etat":
            print(ecrire_tableau(f, etat0), end="")
            return 0
        if args.action == "verifier":
            return verifier(f, not args.sans_reseau)
        if args.action == "importer":
            if not args.depuis:
                raise FileInvalide("importer : --depuis ETAT.json obligatoire")
            with verrou(f.sortie):
                n = importer(f, etat0, args.depuis)
                print(f"{n} verdict(s) d'étapes cloud importé(s)")
                print(ecrire_tableau(f, etat0), end="")
            return 0
        with verrou(f.sortie):
            r = Runner(f, reseau=not args.sans_reseau, lieu=args.lieu)
            signal.signal(signal.SIGTERM, _arret)
            try:
                code = r.lancer(args.action, set(args.pr or ()), args.seulement_fumees)
            except (Arret, KeyboardInterrupt):
                print("File arrêtée : l'étape en cours sera rejouée au prochain lancement.")
                code = 130
            print(ecrire_tableau(f, r.etat, r.tetes), end="")
            if code == 3:
                print(f"File en pause (fichier {f.sortie / 'PAUSE'}) : supprimer ce fichier puis relancer.")
            return code
    except (FileInvalide, RuntimeError) as exc:
        print(f"File invalide : {exc}", file=sys.stderr)
        return 2


def verifier(f: File, reseau: bool) -> int:
    """Contrôle de la file sans rien lancer (cloud ou PC) : têtes fixées, et composition de chaque paquet."""
    r = Runner(f, reseau=reseau, log=lambda *_: None)
    code = 0
    for pr in f.prs:
        try:
            sha = r.tete_pr(pr)
        except (TeteChangee, RuntimeError) as exc:
            print(f"{nom_pr(pr)} : {exc}")
            code = 1
            continue
        etapes = ", ".join(f"{e.id}{' (cloud)' if e.lieu == 'cloud' else ''}" for e in pr.etapes)
        print(f"{nom_pr(pr)} : {pr.categorie}, têtes {sha[:8] if '+' not in sha else '+'.join(x[:8] for x in sha.split('+'))} ; {etapes}")
        for e in pr.etapes:
            delai, raison = r.durees.delai_min(e)
            if raison:
                print(f"  avis : {e.id} : délai porté de {e.delai_min:.0f} à {delai:.0f} min ({raison})")
            trop = [s for s in delais_internes(e.commande) if s >= e.delai_min * 60]
            if trop:
                print(f"  avis : {e.id} : sous-commande avec un délai de {max(trop) / 60:.0f} min, pas sous celui de "
                      f"l'étape ({e.delai_min:.0f} min) : l'étape s'arrêtera avant elle")
        if pr.est_paquet:
            refus, avis = verifier_paquet(f.depot, pr, sha.split("+"), r.tete("main"))
            for a in avis:
                print(f"  avis : {a}")
            for x in refus:
                print(f"  REFUSÉ : {x}")
            code = code or (1 if refus else 0)
            if not refus:
                print("  paquet accepté")
    return code


if __name__ == "__main__":
    sys.exit(main())
