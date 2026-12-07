#!/usr/bin/env python3
"""Répétition de réinstallation sur un dossier vierge (lot J9-R3, cahier J9 §5.5).

Fait, dans un dossier personnel temporaire (jamais le vrai), ce que ferait le propriétaire après un crash,
avec le vrai programme `scripts/Reinstaller-OpenRide`, le vrai pip, le vrai Godot et la vraie vérification
courte. Le code essayé est celui du HEAD de ce dépôt, publié dans un dépôt d'origine temporaire avec deux
versions étiquetées (v9.0.0 = HEAD, v9.0.1 = HEAD + un fichier témoin) :

  1. première installation « jeu de base depuis GitHub » (v9.0.0) ;
  2. données du joueur : un profil, une séance factice, une saison de ligue, un Cache/monde factice ;
  3. mise à jour par scripts/update.sh (v9.0.1), puis archive datée de la version ;
  4. grosse sauvegarde sur un « disque externe » (dossier donné par OPENRIDE_DISQUES, type NTFS « ntfs3 » déclaré) ;
  5. crash : dossier du jeu, Godot, ~/OpenRide (sauf Cache/monde), parcours et caches effacés ;
  6. « Tout remettre depuis le disque externe », sans réseau, avec la copie du programme rangée sur le disque ;
  7. retour à la version précédente depuis le disque, sans réseau.

Critères vérifiés (§5.5) : 2 (bilan « Tout est bon »), 3 (profils identiques à la sauvegarde), 4 (versions
installées = versions.toml), 5 (Cache/monde inchangé), 7 (tout remis depuis le disque), 8 (version précédente,
sans réseau). Restent au PC, par la file des bancs : 1 (lancement par l'icône, en suivant le LISEZMOI seul),
6 (séance courte depuis l'icône) et le vrai disque NTFS.

    scripts/repetition_reinstallation.py [--python python3.14] [--godot-zip FICHIER.zip] [--garder]

Réseau nécessaire (PyPI, et GitHub pour Godot sans --godot-zip). Une ligne [OK] ou [ÉCHEC] par vérification,
puis « RÉSULTAT : … ». Code de sortie 0 si tout passe.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parent
PROG = PROJECT / "scripts" / "Reinstaller-OpenRide"
echecs = 0
total = 0


def check(ok: bool, libelle: str, mesure: str = "") -> bool:
    global echecs, total
    total += 1
    echecs += 0 if ok else 1
    print(f"[{'OK' if ok else 'ÉCHEC'}] {libelle}{' : ' + mesure if mesure else ''}", flush=True)
    return ok


def etape(texte: str) -> None:
    print(f"\n== {texte}", flush=True)


def git(cwd: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "Répétition", "GIT_AUTHOR_EMAIL": "repetition@example.invalid",
           "GIT_COMMITTER_NAME": "Répétition", "GIT_COMMITTER_EMAIL": "repetition@example.invalid"}
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env).stdout.strip()


def empreinte(racine: Path, sauter: tuple[str, ...] = ()) -> dict[str, str]:
    out = {}
    for p in sorted(racine.rglob("*")):
        rel = p.relative_to(racine).as_posix()
        if p.is_file() and not p.is_symlink() and not rel.startswith(sauter) and p.name != ".verrou":
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--python", default=shutil.which("python3.14") or "python3.14",
                    help="Python figé (défaut : python3.14 du PATH)")
    ap.add_argument("--godot-zip", type=Path, help="archive officielle de Godot déjà téléchargée")
    ap.add_argument("--garder", action="store_true", help="garder le dossier temporaire")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="openride-repetition-"))
    home = tmp / "home"
    home.mkdir()
    disque = tmp / "disque"
    disque.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENRIDE_")}
    env.update(HOME=str(home), OPENRIDE_NO_GUI="1", OPENRIDE_PYTHON_FIGE=args.python,
               OPENRIDE_DISQUES=f"{disque}=ntfs3", PATH=f"{home}/.local/bin:{env.get('PATH', '/usr/bin:/bin')}")
    if args.godot_zip:
        env["OPENRIDE_GODOT_URL"] = args.godot_zip.resolve().as_uri()
    print(f"Répétition de réinstallation dans {tmp} (HOME temporaire, disque simulé {disque})")

    def lancer(prog_args: list[str], reponses: dict | None = None, **extra: str) -> subprocess.CompletedProcess:
        e = {**env, **extra}
        if reponses is not None:
            e["OPENRIDE_REPONSES"] = json.dumps(reponses)
        debut = time.monotonic()
        r = subprocess.run(prog_args, env=e, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                           timeout=3600)
        r.duree = time.monotonic() - debut   # type: ignore[attr-defined]
        (tmp / "sorties.log").open("a", encoding="utf-8").write(f"$ {prog_args}\n{r.stdout}\n{r.stderr}\n")
        return r

    etape("0. Dépôt d'origine à deux versions (HEAD de ce dépôt)")
    head = git(REPO, "rev-parse", "HEAD")
    origine = tmp / "origine.git"   # historique court : le dépôt complet pèse des Go
    git(tmp, "init", "-q", "--bare", "-b", "main", str(origine))
    git(REPO, "update-ref", "refs/openride/repetition", head)
    try:
        git(origine, "fetch", "-q", "--depth", "20", REPO.as_uri(), "refs/openride/repetition:refs/heads/main")
    finally:
        git(REPO, "update-ref", "-d", "refs/openride/repetition")
    git(origine, "tag", "v9.0.0", head)
    travail = tmp / "travail"
    git(tmp, "clone", "-q", origine.as_uri(), str(travail))
    (travail / "Open_ride_linux" / "docs" / "REPETITION_TEMOIN.md").write_text("version 9.0.1\n", encoding="utf-8")
    git(travail, "add", "-A")
    git(travail, "commit", "-q", "-m", "Témoin de la version 9.0.1")
    git(travail, "tag", "v9.0.1")
    git(travail, "push", "-q", "origin", "main", "v9.0.1")
    env["OPENRIDE_DEPOT_URL"] = str(origine)
    check(True, "origine prête", f"v9.0.0 = {head[:8]}")
    prog = str(PROG)
    jeu = home / "Games" / "lolo_python"
    proj = jeu / "Open_ride_linux"
    figees = tomllib.loads((PROJECT / "versions.toml").read_text(encoding="utf-8"))

    etape("1. Première installation : jeu de base depuis GitHub, version v9.0.0")
    r = lancer([args.python, prog], {"source": "github", "version": "v9.0.0"})
    check(r.returncode == 0 and "Tout est bon, vous pouvez rouler" in r.stdout, "bilan « Tout est bon »",
          f"code {r.returncode} en {r.duree:.0f} s")
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        return fin(tmp, args.garder)
    check(not (proj / "docs" / "REPETITION_TEMOIN.md").exists(), "version v9.0.0 installée")
    for nom in ("openride", "openride-reinstaller", "openride-sauvegarde", "openride-update"):
        check((home / ".local" / "share" / "applications" / f"{nom}.desktop").is_file(), f"icône {nom}")
    routes = home / ".local" / "share" / "applications" / "openride-mes-routes.desktop"
    check(routes.is_file() and f"{proj}/scripts/mes_routes.py" in routes.read_text(encoding="utf-8")
          and (home / "OpenRide" / "MesRoutes").is_dir(), "icône « Construire les routes » et pack MesRoutes")

    etape("2. Données du joueur")
    core = proj / "core" / ".venv" / "bin" / "openride-core"
    r = lancer([str(core), "profil", "create", "Cycliste 1"])
    check(r.returncode == 0, "profil « Cycliste 1 » créé", r.stdout.strip()[-80:])
    profil = next((home / "OpenRide" / "Profils").glob("cycliste-1*"), home / "OpenRide" / "Profils" / "cycliste-1")
    (profil / "Activities").mkdir(parents=True, exist_ok=True)
    (profil / "Activities" / "2026-12-01_seance.fit").write_bytes(os.urandom(4096))   # séance factice
    (profil / "ligue.json").write_text('{"saison": 1, "manches": [25]}', encoding="utf-8")
    monde = home / "OpenRide" / "Cache" / "monde"
    monde.mkdir(parents=True, exist_ok=True)
    (monde / "tuile_factice.bin").write_bytes(os.urandom(65536))
    monde_avant = empreinte(monde)
    for f, contenu in ((home / ".local/share/openride/routes/essai.world/route.json", "{}"),   # parcours compilé
                       (home / "OpenRide/Themes/essai/theme.json", "{}"),                        # thème
                       (proj / "paquet/packs/essai/pack.toml", "[pack]\n")):                     # paquet (hors git)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(contenu, encoding="utf-8")

    etape("3. Mise à jour par scripts/update.sh (v9.0.1), puis archive datée")
    r = lancer(["bash", str(proj / "scripts" / "update.sh")], None, OPENRIDE_NO_PIP="1")
    check(r.returncode == 0 and (proj / "docs" / "REPETITION_TEMOIN.md").is_file(), "mise à jour vers v9.0.1",
          r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:])
    check(bool(list((home / "OpenRide" / "Sauvegardes" / "rapides").glob("*_mise-a-jour"))),
          "sauvegarde rapide avant la mise à jour")
    r = lancer([args.python, prog, "--archiver"])
    check(r.returncode == 0, "archive datée de v9.0.1", r.stdout.strip()[-120:])

    etape("3b. Premier lancement : regroupement des données dans ~/OpenRide (lot J9-R4)")
    vpy = proj / "core" / ".venv" / "bin" / "python"
    r = lancer([str(vpy), "-c", "from openride_core import launcher; "
                "print(launcher.move_to_single_folder(lambda t, e: None))"])
    check(r.returncode == 0 and "toutes dans le dossier ~/OpenRide" in r.stdout, "bilan du regroupement en mots",
          (r.stdout.strip() or r.stderr.strip())[-160:])
    check((home / "OpenRide/Parcours/essai.world/route.json").is_file()
          and (home / "OpenRide/Paquet/packs/essai/pack.toml").is_file(), "parcours et paquet dans ~/OpenRide")
    check((home / ".local/share/openride/routes").is_symlink() and (proj / "paquet").is_symlink(),
          "liens laissés aux anciens emplacements")
    check(bool(list((home / "OpenRide/Sauvegardes/profils").glob("*/*_dossier-unique"))),
          "profils sauvegardés avant le regroupement")
    check(empreinte(monde) == monde_avant, "Cache/monde inchangé par le regroupement")

    etape("4. Grosse sauvegarde sur le disque externe (simulé)")
    profils_avant = empreinte(home / "OpenRide" / "Profils")
    r = lancer([str(home / "OpenRide" / "Outils" / "Reinstaller-OpenRide"), "--sauvegarder"], {})
    check(r.returncode == 0 and "Tout est sauvegardé" in r.stdout, "bilan « Tout est sauvegardé »",
          f"code {r.returncode} en {r.duree:.0f} s")
    racine = disque / "OpenRide"
    jeux = sorted(p.name for p in (racine / "Jeu").iterdir()) if (racine / "Jeu").is_dir() else []
    check(len(jeux) == 2, "deux versions du jeu sur le disque", ", ".join(jeux))
    check(all((racine / "Jeu" / j / "roues").is_dir() and (racine / "Jeu" / j / "godot").is_dir() for j in jeux),
          "chaque version a ses bibliothèques Python et Godot (sans réseau ensuite)")
    check(os.access(racine / "Reinstaller-OpenRide", os.X_OK) and (racine / "LISEZMOI.txt").is_file(),
          "programme et LISEZMOI à la racine du disque")

    etape("5. Crash : le PC a tout perdu, sauf ~/OpenRide/Cache/monde")
    shutil.rmtree(jeu)
    shutil.rmtree(home / "Applications", ignore_errors=True)
    for d in (home / "OpenRide").iterdir():
        if d.name != "Cache":
            shutil.rmtree(d) if d.is_dir() and not d.is_symlink() else d.unlink()
    for d in (home / ".local", home / ".cache"):
        shutil.rmtree(d, ignore_errors=True)
    check(not jeu.exists() and not (home / "OpenRide" / "Profils").exists(), "dossier vierge")

    etape("6. Tout remettre depuis le disque externe, sans réseau")
    r = lancer([args.python, str(racine / "Reinstaller-OpenRide")], {"source": "disque", "donnees": True},
               OPENRIDE_SANS_RESEAU="1", PIP_INDEX_URL="http://127.0.0.1:9/", OPENRIDE_GODOT_URL="http://127.0.0.1:9/x")
    check(r.returncode == 0 and "Tout est bon, vous pouvez rouler" in r.stdout, "bilan « Tout est bon » (critère 2)",
          f"code {r.returncode} en {r.duree:.0f} s")
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
    check(empreinte(home / "OpenRide" / "Profils") == profils_avant,
          "profils identiques à la sauvegarde (critère 3)", f"{len(profils_avant)} fichiers")
    version = json.loads((home / "OpenRide" / ".version.json").read_text(encoding="utf-8")) \
        if (home / "OpenRide" / ".version.json").is_file() else {}
    godot = Path(version.get("godot_chemin", "/absent"))
    check(version.get("godot") == figees["godot"]["version"] and godot.is_file()
          and hashlib.sha512(godot.read_bytes()).hexdigest() == figees["godot"]["sha512"],
          "Godot installé = versions.toml (critère 4)", version.get("godot", "?"))
    vpy = proj / "core" / ".venv" / "bin" / "python"
    pyv = subprocess.run([str(vpy), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
                         capture_output=True, text=True).stdout.strip() if vpy.exists() else "?"
    check(pyv == figees["python"]["version"] == version.get("python"), "Python installé = versions.toml (critère 4)", pyv)
    gele = subprocess.run([str(vpy), "-m", "pip", "freeze", "--exclude-editable"], capture_output=True,
                          text=True).stdout.split() if vpy.exists() else []
    verrou = {ln for ln in (PROJECT / "requirements-figees.txt").read_text(encoding="utf-8").split()
              if "==" in ln and not ln.startswith("setuptools")}
    check(verrou <= set(gele), "bibliothèques = requirements-figees.txt (critère 4)",
          f"{len(verrou & set(gele))}/{len(verrou)}")
    check(empreinte(monde) == monde_avant, "Cache/monde inchangé (critère 5)")
    check((proj / "docs" / "REPETITION_TEMOIN.md").is_file(), "dernière version remise (v9.0.1, critère 7)")
    check((home / "OpenRide/Parcours/essai.world/route.json").is_file(), "parcours compilés remis (critère 7)")
    check((home / ".local/share/openride/routes").is_symlink(), "lien de l'ancien emplacement des parcours remis")
    check((home / "OpenRide/Themes/essai/theme.json").is_file(), "thèmes remis (critère 7)")
    check((home / "OpenRide/Paquet/packs/essai/pack.toml").is_file(), "paquet remis (critère 7)")
    check((racine / "PROCEDURE_IA.md").is_file() and (racine / "Outils/skills/nouvelle-route/SKILL.md").is_file(),
          "fiche IA et skills sur le disque externe")

    etape("7. Retour à la version précédente depuis le disque, sans réseau (critère 8)")
    vieille = sorted((racine / "Jeu").iterdir())[0]
    r = lancer([args.python, str(home / "OpenRide" / "Outils" / "Reinstaller-OpenRide")],
               {"source": "disque", "version": str(vieille), "donnees": False}, OPENRIDE_SANS_RESEAU="1",
               PIP_INDEX_URL="http://127.0.0.1:9/")
    check(r.returncode == 0 and "Tout est bon" in r.stdout, "bilan « Tout est bon »", f"code {r.returncode} en {r.duree:.0f} s")
    check(not (proj / "docs" / "REPETITION_TEMOIN.md").exists(), "version v9.0.0 remise")
    check(empreinte(home / "OpenRide" / "Profils") == profils_avant, "profils gardés")
    check(empreinte(monde) == monde_avant, "Cache/monde inchangé")
    return fin(tmp, args.garder)


def fin(tmp: Path, garder: bool) -> int:
    print(f"\n{total} vérifications, {echecs} échec(s)")
    print("RÉSULTAT : répétition réussie" if echecs == 0 else "RÉSULTAT : ÉCHEC")
    if garder or echecs:
        print(f"Dossier gardé : {tmp} (sorties dans sorties.log, journaux dans home/OpenRide/Journaux/)")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if echecs == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
