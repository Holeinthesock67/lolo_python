#!/usr/bin/env python3
"""Niveau de la CI et règle du banc PC (lot CI1, décision du propriétaire du 4 décembre : « doser selon le risque »).

La décision du 26 novembre (« pas d'allègement ») est remplacée par trois niveaux :

- **rapide** sur chaque demande de fusion : analyse statique, compilation 3.11, tests Python courts (fichiers de
  moins de `SEUIL_RAPIDE_S` secondes dans `scripts/durees_tests.json`, soit ~90 % des fichiers et ~20 % du temps)
  plus TOUS les tests liés aux fichiers changés (test changé, `test_<module>*.py`, test qui nomme un module
  changé) ; job engine (tests sans écran, essai de bout en bout, captures des flancs) seulement si le rendu ou le
  contrat avec l'engine est touché. Pas de banc des menus.
- **complet** avant chaque fusion : branche de train (`train/…`), envoi sur main, run lancé à la main ou du lundi,
  étiquette `suite-complete` posée par le fil de fusion sur une PR fusionnée seule, ou PR qui change l'outillage
  des tests (workflow, garde-fou, contraintes) : les 3 parties Python, le job engine et le banc des menus. Le job
  « suite complète (avant fusion) » n'est VERT que dans ce niveau : une CI rapide verte ne vaut pas pour une fusion.
- **banc PC obligatoire** (règle automatique, indépendante du niveau) : la PR touche l'engine (hors tests et
  docs), le pilote du trainer ou la physique (`BANC_PC`). La CI pose alors l'étiquette `banc-pc-requis` et donne,
  dans le résumé du run, l'entrée prête pour `scripts/file_bancs.py` (tête, branche, catégorie lue dans la section
  « Recette PC » de la PR). Une PR qui porte cette étiquette ne fusionne pas sans un banc PC OK sur sa tête.

La mise à jour du jeu installé ne change pas (suite complète + accord écrit du propriétaire).

    python3 scripts/niveau_ci.py --base SHA [--evenement pull_request] [--branche B] [--etiquettes a,b]
                                 [--selection FICHIER] [--sortie-gh FICHIER] [--resume FICHIER]
    python3 scripts/niveau_ci.py --fichiers engine/scripts/main.gd core/src/openride_core/physics.py
    python3 scripts/niveau_ci.py --base SHA --entree-banc --pr 1234 --tete abcd1234 --corps corps.md

Chemins depuis Open_ride_linux/ ; ceux du reste du dépôt gardent leur préfixe (`../.github/…`).
Bibliothèque standard seulement.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

PROJET = Path(__file__).resolve().parents[1]          # Open_ride_linux/
SOUS_DOSSIER = PROJET.name
DUREES = PROJET / "scripts" / "durees_tests.json"

RAPIDE, COMPLET = "rapide", "complet"
SEUIL_RAPIDE_S = 20.0            # fichiers de test plus courts : joués à chaque PR (≈ 263 / 298 fichiers, ≈ 11 min)
ETIQUETTE_COMPLETE = "suite-complete"
ETIQUETTE_BANC = "banc-pc-requis"
PREFIXE_TRAIN = "train/"

# Outillage des tests : une PR qui le change joue la suite complète (sinon elle jugerait son propre réglage).
OUTILLAGE = re.compile(r"^(\.\./\.github/workflows/openride\.yml$|scripts/(isolation_tests|niveau_ci)\.py$|"
                       r"(core|compiler)/tests/conftest\.py$|constraints\.txt$|(core|compiler)/pyproject\.toml$)")

# Job engine en niveau rapide : rendu, scènes, shaders, contrat IPC, données du monde que l'engine affiche.
ENGINE_CI = re.compile(r"^(engine/|docs/contracts/|core/src/openride_core/(ipc_\w+\.py|revisions_ipc/|"
                       r"demo_world\.py|live_route\.py)|compiler/src/openride_compiler/worldgen/)")

# Règle du banc PC (décision du 4 décembre) : engine, pilote du trainer, physique. Une seule liste, à tenir ici.
BANC_PC = (
    (re.compile(r"^engine/(?!tests/)(?!.*\.md$)"), "engine (rendu, scènes, menus)"),
    (re.compile(r"^core/src/openride_core/(ftms_driver|ftms)\.py$"), "pilote du trainer"),
    (re.compile(r"^core/src/openride_core/(physics|surface_physics|wind|gearing)\.py$"), "physique"),
)


@dataclass
class Niveau:
    niveau: str = RAPIDE
    raisons: list[str] = field(default_factory=list)
    engine: bool = False
    raison_engine: str = ""
    banc_pc: bool = False
    raisons_banc: list[str] = field(default_factory=list)
    selection: dict[str, list[str]] = field(default_factory=dict)   # {"core": [...], "compiler": [...]} (rapide)


def git(*args: str) -> str:
    p = subprocess.run(["git", *args], cwd=PROJET, capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} : {p.stderr.strip()[-300:]}")
    return p.stdout


def fichiers_changes(base: str, tete: str = "HEAD") -> list[str]:
    """Fichiers changés entre la base de la PR et la tête, relatifs à Open_ride_linux/ (« ../ » hors du projet)."""
    out = []
    for ligne in git("diff", "--name-only", base, tete).splitlines():
        if not ligne:
            continue
        out.append(ligne[len(SOUS_DOSSIER) + 1:] if ligne.startswith(SOUS_DOSSIER + "/") else "../" + ligne)
    return out


def lire_durees(chemin: Path = DUREES) -> dict[str, float]:
    try:
        return {str(k): float(v) for k, v in json.loads(chemin.read_text(encoding="utf-8"))["fichiers"].items()}
    except (OSError, ValueError, KeyError):
        return {}


def _module_nomme(texte: str, module: str) -> bool:
    return re.search(rf"(openride_(core|compiler)(\.\w+)*\.{module}\b|import[^\n]*\b{module}\b)", texte) is not None


def tests_lies(changes: list[str], projet: Path = PROJET) -> dict[str, set[str]]:
    """{suite: fichiers « core/tests/test_x.py »} : tests changés, `test_<module>*.py` d'un module changé, et tests
    dont le texte importe ou nomme un module changé (filet plus large que celui d'avant_poussee.py)."""
    out: dict[str, set[str]] = {"core": set(), "compiler": set()}
    modules: dict[str, set[str]] = {"core": set(), "compiler": set()}
    for c in changes:
        parts = Path(c).parts
        if len(parts) < 2 or parts[0] not in out:
            continue
        suite, nom = parts[0], Path(c).name
        if parts[1] == "tests" and nom.endswith(".py") and (projet / c).is_file():
            if nom.startswith("test_"):
                out[suite].add(c)
            elif nom != "conftest.py":                     # aide de test : les tests qui l'importent
                modules[suite].add(Path(nom).stem)
        elif parts[1] == "src" and nom.endswith(".py"):
            stem = Path(nom).stem if nom != "__init__.py" else Path(c).parent.name
            modules[suite].add(stem)
            for t in (projet / suite / "tests").glob(f"test_{stem}*.py"):
                out[suite].add(t.relative_to(projet).as_posix())
    for suite, mods in modules.items():
        if not mods:
            continue
        for t in sorted((projet / suite / "tests").rglob("test_*.py")):
            texte = t.read_text(encoding="utf-8", errors="replace")
            if any(_module_nomme(texte, m) for m in mods):
                out[suite].add(t.relative_to(projet).as_posix())
    return out


def selection_rapide(changes: list[str], durees: dict[str, float], projet: Path = PROJET) -> dict[str, list[str]]:
    """Tests du niveau rapide : fichiers courts (ou jamais mesurés : un test neuf est joué) et tests liés."""
    lies = tests_lies(changes, projet)
    out: dict[str, list[str]] = {}
    for suite in ("core", "compiler"):
        tous = sorted(t.relative_to(projet).as_posix() for t in (projet / suite / "tests").rglob("test_*.py"))
        out[suite] = [t for t in tous if durees.get(t, 0.0) <= SEUIL_RAPIDE_S or t in lies[suite]]
    return out


def decider(changes: list[str], evenement: str = "pull_request", branche: str = "", etiquettes: list[str] = (),
            durees: dict[str, float] | None = None, projet: Path = PROJET) -> Niveau:
    n = Niveau()
    if evenement != "pull_request":
        n.raisons.append(f"événement {evenement} (main, lundi ou run lancé à la main)")
    if branche.startswith(PREFIXE_TRAIN):
        n.raisons.append(f"branche de train {branche}")
    if ETIQUETTE_COMPLETE in etiquettes:
        n.raisons.append(f"étiquette {ETIQUETTE_COMPLETE} (fusion d'une PR seule)")
    outils = [c for c in changes if OUTILLAGE.match(c)]
    if outils:
        n.raisons.append("outillage des tests changé : " + ", ".join(outils[:4]))
    n.niveau = COMPLET if n.raisons else RAPIDE
    if n.niveau == RAPIDE:
        n.raisons.append("PR ordinaire : contrôles rapides (la suite complète passe sur le train)")
    moteur = [c for c in changes if ENGINE_CI.match(c)]
    n.engine = n.niveau == COMPLET or bool(moteur)
    n.raison_engine = ("niveau complet" if n.niveau == COMPLET else
                       "touche " + ", ".join(moteur[:4]) if moteur else "engine, contrat IPC et monde inchangés")
    for motif, quoi in BANC_PC:
        touches = [c for c in changes if motif.match(c)]
        if touches:
            n.raisons_banc.append(f"{quoi} : " + ", ".join(touches[:4]) + (" …" if len(touches) > 4 else ""))
    n.banc_pc = bool(n.raisons_banc)
    if n.niveau == RAPIDE:
        n.selection = selection_rapide(changes, lire_durees() if durees is None else durees, projet)
    return n


def entree_banc(pr: int, branche: str, tete: str, corps: str) -> str:
    """Membre de paquet pour scripts/file_bancs.py (catégorie lue dans « Recette PC », rendu par défaut)."""
    sys.path.insert(0, str(PROJET / "scripts"))
    from file_bancs import categorie_recette   # noqa: PLC0415  (bibliothèque standard, même dossier)

    cat, raison = categorie_recette(corps)
    return (f"[[paquet.membre]]\npr = {pr}\nbranche = \"{branche}\"\ntete = \"{tete[:8]}\"\n"
            f"categorie = \"{cat}\"   # {raison}\n")


def resume(n: Niveau, entree: str = "") -> str:
    lignes = [f"### Niveau de la CI : {n.niveau.upper()}", ""]
    lignes += [f"- {r}" for r in n.raisons]
    lignes += [f"- job engine : {'oui' if n.engine else 'non'} ({n.raison_engine})"]
    if n.niveau == RAPIDE:
        nb = sum(len(v) for v in n.selection.values())
        lignes += [f"- tests Python : {nb} fichiers (courts + liés aux changements) ; banc des menus au train",
                   "", "**CI rapide : ne vaut pas pour une fusion.** Le job « suite complète (avant fusion) » "
                   f"reste sauté ; il passe sur le train ou avec l'étiquette `{ETIQUETTE_COMPLETE}`."]
    lignes += ["", f"### Banc PC : {'OBLIGATOIRE' if n.banc_pc else 'non requis'}", ""]
    if n.banc_pc:
        lignes += [f"- {r}" for r in n.raisons_banc]
        lignes += ["", f"Étiquette `{ETIQUETTE_BANC}` posée : pas de fusion sans banc PC OK sur cette tête."]
        if entree:
            lignes += ["", "Entrée pour la file du PC (`scripts/file_bancs.py`) :", "", "```toml", entree.rstrip(), "```"]
    else:
        lignes += ["- ni engine, ni pilote du trainer, ni physique touchés"]
    return "\n".join(lignes) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--base", help="commit de base de la PR (fichiers changés : git diff BASE HEAD)")
    src.add_argument("--fichiers", nargs="*", help="fichiers changés, relatifs à Open_ride_linux/")
    ap.add_argument("--evenement", default="pull_request")
    ap.add_argument("--branche", default="", help="branche de tête de la PR")
    ap.add_argument("--etiquettes", default="", help="étiquettes de la PR, séparées par des virgules")
    ap.add_argument("--selection", type=Path, help="écrire la liste des fichiers de test du niveau rapide")
    ap.add_argument("--sortie-gh", type=Path, help="fichier $GITHUB_OUTPUT : niveau, engine, banc_pc")
    ap.add_argument("--resume", type=Path, help="ajouter le résumé (Markdown) à ce fichier ($GITHUB_STEP_SUMMARY)")
    ap.add_argument("--entree-banc", action="store_true", help="donner l'entrée de file_bancs si le banc est requis")
    ap.add_argument("--pr", type=int, default=0)
    ap.add_argument("--tete", default="")
    ap.add_argument("--corps", type=Path, help="corps de la PR (section « Recette PC »)")
    a = ap.parse_args(argv)
    try:
        changes = fichiers_changes(a.base) if a.base else list(a.fichiers or [])
    except RuntimeError as exc:
        print(f"niveau_ci : {exc}", file=sys.stderr)
        return 2
    n = decider(changes, a.evenement, a.branche, [e for e in a.etiquettes.split(",") if e])
    entree = ""
    if n.banc_pc and a.entree_banc:
        corps = a.corps.read_text(encoding="utf-8") if a.corps and a.corps.is_file() else ""
        entree = entree_banc(a.pr, a.branche, a.tete, corps)
    texte = resume(n, entree)
    print(texte, end="")
    if a.selection:
        a.selection.write_text("".join(f"{t}\n" for s in n.selection.values() for t in s), encoding="utf-8")
    if a.sortie_gh:
        with a.sortie_gh.open("a", encoding="utf-8") as f:
            f.write(f"niveau={n.niveau}\nengine={str(n.engine).lower()}\nbanc_pc={str(n.banc_pc).lower()}\n")
    if a.resume:
        with a.resume.open("a", encoding="utf-8") as f:
            f.write(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())
