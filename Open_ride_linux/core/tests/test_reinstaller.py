"""Tests de « Réinstaller OpenRide » (`scripts/Reinstaller-OpenRide`, lots J9-R1 et J9-R2, cahier J9 §5).

Tout tourne dans le dossier temporaire du test (HOME, dossier du jeu, « disque externe » donné par
OPENRIDE_DISQUES), en mode automatique (OPENRIDE_REPONSES) : aucune fenêtre, aucun réseau. Les étapes lourdes
de la réinstallation (pip, Godot, vérification courte) sont remplacées ici par des doublures ; la répétition
complète, avec les vraies, est `scripts/repetition_reinstallation.py` (cahier §5.5).
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROG = ROOT / "scripts" / "Reinstaller-OpenRide"
GIT = shutil.which("git")


def charger():
    loader = importlib.machinery.SourceFileLoader("reinstaller_openride", str(PROG))
    spec = importlib.util.spec_from_loader("reinstaller_openride", loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["reinstaller_openride"] = mod   # les dataclasses lisent le module par son nom
    loader.exec_module(mod)
    return mod


@pytest.fixture
def ri(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    disque = tmp_path / "disque"
    disque.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("OPENRIDE_JEU_DIR", str(home / "Games" / "lolo_python"))
    monkeypatch.setenv("OPENRIDE_DISQUES", f"{disque}=ext4")
    monkeypatch.setenv("OPENRIDE_REPONSES", "{}")
    monkeypatch.setenv("OPENRIDE_NO_GUI", "1")
    monkeypatch.delenv("OPENRIDE_PAQUET", raising=False)
    mod = charger()
    mod.HOME_TEST = home
    mod.DISQUE_TEST = disque
    return mod


def ecrire(p: Path, texte: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texte, encoding="utf-8")
    return p


def donnees_joueur(home: Path) -> None:
    o = home / "OpenRide"
    ecrire(o / "config.toml", "[engine]\ngodot = \"\"\n")
    ecrire(o / "Profils" / "cycliste-1" / "profil.toml", 'nom = "Cycliste 1"\n')
    ecrire(o / "Profils" / "cycliste-1" / "Activities" / "s1.fit", "séance 1")
    ecrire(o / "Profils" / "cycliste-1" / ".verrou", "")
    ecrire(o / "Profils" / "cycliste-1" / "ligue.json", '{"saison": 1}')
    ecrire(o / "GPX" / "col.gpx", "<gpx/>")
    ecrire(o / "Themes" / "neige" / "theme.json", "{}")
    ecrire(o / "Cache" / "monde" / "tuile_1.bin", "monde")
    ecrire(o / "Logs" / "lanceur.log", "journal")
    ecrire(o / "Sauvegardes" / "profils" / "x" / "copie.toml", "")
    ecrire(home / ".local" / "share" / "openride" / "routes" / "demo.world" / "route.json", "{}")
    ecrire(home / ".cache" / "openride" / "dem" / "carre.tif", "relief")


# --- versions figées -------------------------------------------------------------------------------------

def test_versions_toml_matches_version_constraints_and_program_defaults(ri):
    figees = tomllib.loads((ROOT / "versions.toml").read_text(encoding="utf-8"))
    assert figees["jeu"]["version"] == (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert figees["godot"]["url"].endswith(figees["godot"]["fichier"] + ".zip")
    assert re.fullmatch(r"[0-9a-f]{128}", figees["godot"]["sha512"])
    for cle in ("version", "fichier", "url", "sha512", "sha512_archive"):
        assert ri.VERSIONS_DEFAUT["godot"][cle] == figees["godot"][cle], cle   # défaut des versions anciennes
    assert ri.VERSIONS_DEFAUT["python"]["version"] == figees["python"]["version"]
    verrou = (ROOT / figees["python"]["verrouillees"]).read_text(encoding="utf-8")
    exactes = dict(ln.split("==") for ln in verrou.splitlines() if ln and not ln.startswith("#"))
    assert all(re.fullmatch(r"[\w.+-]+", v) for v in exactes.values())
    for ln in (ROOT / "constraints.txt").read_text(encoding="utf-8").splitlines():
        if "==" in ln and not ln.startswith("#"):
            nom, version = ln.split("==")
            if nom in exactes:
                assert exactes[nom] == version, f"{nom} : {exactes[nom]} ≠ constraints.txt {version}"
    for nom in ("bleak", "fit-tool", "numpy", "scipy", "pyproj", "rasterio", "jsonschema", "setuptools"):
        assert nom in exactes, nom
    assert ri.lire_toml(ROOT / "versions.toml")["godot"]["sha512"] == figees["godot"]["sha512"]


def test_program_is_one_executable_python_file_with_the_standard_library_only():
    assert os.access(PROG, os.X_OK)
    texte = PROG.read_text(encoding="utf-8")
    assert texte.startswith("#!/usr/bin/env python3\n")
    imports = set(re.findall(r"^(?:from|import) ([\w.]+)", texte, re.M))
    tiers = {i.split(".")[0] for i in imports} - set(sys.stdlib_module_names) - {"__future__"}
    assert not tiers, tiers
    r = subprocess.run([sys.executable, str(PROG), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--sauvegarder" in r.stdout


def test_exclusion_rule_is_written_once(ri):
    assert ri.EXCLUS == ("Sauvegardes", "Logs", "Journaux")
    lisezmoi = (ROOT / "docs" / "INSTALLATION.md").read_text(encoding="utf-8")
    assert all(f"`{x}/`" in lisezmoi for x in ri.EXCLUS)


# --- sauvegardes rapides -------------------------------------------------------------------------------

def test_quick_backup_copies_player_data_with_hard_links_and_keeps_ten(ri, monkeypatch):
    home = ri.HOME_TEST
    donnees_joueur(home)
    temps = iter(range(100))
    monkeypatch.setattr(ri, "maintenant", lambda: ri.datetime(2026, 12, 3, 20, next(temps) % 60, 0))
    d1 = ri.sauvegarde_rapide("lancement")
    assert (d1 / "Profils" / "cycliste-1" / "Activities" / "s1.fit").read_text(encoding="utf-8") == "séance 1"
    assert not (d1 / "Profils" / "cycliste-1" / ".verrou").exists()
    assert (d1 / "config.toml").is_file() and (d1 / "GPX" / "col.gpx").is_file()
    assert not (d1 / "Cache").exists() and not (d1 / "Logs").exists() and not (d1 / "Sauvegardes").exists()
    d2 = ri.sauvegarde_rapide("mise-a-jour")
    f1, f2 = (d / "Profils" / "cycliste-1" / "ligue.json" for d in (d1, d2))
    assert f1.stat().st_ino == f2.stat().st_ino   # inchangé : lien dur vers la copie d'avant
    live = home / "OpenRide" / "Profils" / "cycliste-1" / "ligue.json"
    assert live.stat().st_ino != f2.stat().st_ino   # jamais vers le fichier vivant
    for _ in range(11):
        ri.sauvegarde_rapide("lancement")
    assert len(ri.rapides()) == ri.RAPIDES_GARDEES == 10
    assert not d1.exists()


def test_quick_backup_from_the_command_line(ri):
    donnees_joueur(ri.HOME_TEST)
    env = {**os.environ}
    r = subprocess.run([sys.executable, str(PROG), "--sauvegarde-rapide", "lancement"], env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert len(ri.rapides()) == 1


# --- grosse sauvegarde sur disque externe ----------------------------------------------------------------

def _copies(ri):
    return ri._copies_disque(ri.DISQUE_TEST / ri.DOSSIER_DISQUE)


def test_full_backup_copies_everything_except_the_exclusions(ri, monkeypatch):
    home = ri.HOME_TEST
    donnees_joueur(home)
    paquet = ecrire(home / "Games" / "lolo_python" / "Open_ride_linux" / "paquet" / "packs" / "cols" / "pack.toml", "")
    monde_avant = ri.empreinte_cache_monde()
    assert ri.sauvegarder(ri.Fenetres()) == 0
    [copie] = _copies(ri)
    racine = copie.parent.parent
    assert (racine / "Donnees" / "derniere.txt").read_text(encoding="utf-8").strip() == copie.name
    assert racine == ri.DISQUE_TEST / "OpenRide"   # répertoire créé à la racine du disque
    assert sorted(p.name for p in ri.DISQUE_TEST.iterdir()) == ["OpenRide"]   # rien d'autre sur le disque
    assert (copie / "Profils" / "cycliste-1" / "Activities" / "s1.fit").is_file()
    assert (copie / "Themes" / "neige" / "theme.json").is_file()
    assert (copie / "Cache" / "monde" / "tuile_1.bin").is_file()
    assert (copie / "Parcours" / "demo.world" / "route.json").is_file()
    assert (copie / "Cache" / "compilateur" / "dem" / "carre.tif").is_file()
    assert (copie / "Paquet" / "packs" / "cols" / "pack.toml").is_file() and paquet.is_file()
    for exclu in ri.EXCLUS:
        assert not (copie / exclu).exists()
    lieux = json.loads((copie / ri.FICHIER_EMPLACEMENTS).read_text(encoding="utf-8"))["emplacements"]
    assert ["Parcours", "~/.local/share/openride/routes"] in lieux
    assert "Tout est sauvegardé" in (racine / "derniere-sauvegarde.txt").read_text(encoding="utf-8")
    assert os.access(racine / ri.NOM_FICHIER, os.X_OK)   # le programme, à la racine du disque
    assert (racine / "LISEZMOI.txt").read_bytes() == (ROOT / "docs" / "INSTALLATION.md").read_bytes()
    assert ri.empreinte_cache_monde() == monde_avant   # Cache/monde lu seulement
    # deuxième sauvegarde : seuls les fichiers changés sont recopiés
    ecrire(home / "OpenRide" / "Profils" / "cycliste-1" / "Activities" / "s2.fit", "séance 2")
    monkeypatch.setattr(ri, "maintenant", lambda: ri.datetime(2030, 1, 1, 8, 30))
    assert ri.sauvegarder(ri.Fenetres()) == 0
    neuve, vieille = _copies(ri)
    assert neuve.name == "2030-01-01_08h30"
    a, b = (c / "Cache" / "monde" / "tuile_1.bin" for c in (neuve, vieille))
    assert a.stat().st_ino == b.stat().st_ino
    assert (neuve / "Profils" / "cycliste-1" / "Activities" / "s2.fit").is_file()
    assert not (vieille / "Profils" / "cycliste-1" / "Activities" / "s2.fit").exists()


@pytest.mark.parametrize("fs", ["exfat", "vfat", "msdos"])
def test_full_backup_refuses_fat_and_exfat_and_explains(ri, monkeypatch, capsys, fs):
    monkeypatch.setenv("OPENRIDE_DISQUES", f"{ri.DISQUE_TEST}={fs}")
    donnees_joueur(ri.HOME_TEST)
    assert ri.sauvegarder(ri.Fenetres()) == 1
    err = capsys.readouterr().err
    assert "NTFS" in err and "ext4" in err and "jamais un disque seul" in err
    assert not (ri.DISQUE_TEST / ri.DOSSIER_DISQUE).exists()
    assert list(ri.DISQUE_TEST.iterdir()) == []   # rien écrit sur le disque


def test_ntfs_backup_keeps_no_symlink_on_the_disk_and_restores_links_and_rights(ri, monkeypatch, tmp_path):
    """Disque NTFS (lisible sous Windows) : ni lien symbolique ni droits Linux sur le disque ; le manifeste
    les garde et la remise les refait."""
    monkeypatch.setenv("OPENRIDE_DISQUES", f"{ri.DISQUE_TEST}=ntfs3")
    home = ri.HOME_TEST
    donnees_joueur(home)
    o = home / "OpenRide"
    outil = ecrire(o / "Outils" / "outil.sh", "#!/bin/sh\n")
    outil.chmod(0o755)
    os.symlink("neige", o / "Themes" / "hiver")
    ecrire(o / "GPX" / "a:b.gpx", "<gpx/>")
    assert ri.sauvegarder(ri.Fenetres()) == 0
    [copie] = _copies(ri)
    racine = copie.parent.parent
    assert not any(p.is_symlink() for p in racine.rglob("*"))
    m = json.loads((copie / ri.FICHIER_MANIFESTE).read_text(encoding="utf-8"))
    assert m["liens"] == {"Themes/hiver": "neige"} and m["droits"]["Outils/outil.sh"] == "755"
    assert m["disque"] == "ntfs3" and m["liens_durs"] is True
    assert any(n.startswith("GPX/a:b.gpx (caractère interdit") for n in m["noms_windows"])
    assert "lisibles sous Windows" in (racine / "derniere-sauvegarde.txt").read_text(encoding="utf-8")
    # remise sur un PC vide : lien refait, droits remis
    shutil.rmtree(o / "Themes")
    shutil.rmtree(o / "Outils")
    (o / "GPX" / "col.gpx").chmod(0o777)   # ce qu'un disque NTFS rend
    ri.remettre_donnees(copie, ri.projet(), "20261207-180000", ri.Journal("t"), ri.Fenetres())
    assert (o / "Themes" / "hiver").is_symlink() and os.readlink(o / "Themes" / "hiver") == "neige"
    assert (o / "Outils" / "outil.sh").stat().st_mode & 0o777 == 0o755
    assert (o / "GPX" / "col.gpx").stat().st_mode & 0o777 == 0o644
    assert not (o / ri.FICHIER_MANIFESTE).exists()


def test_ntfs_through_ntfs3g_is_recognised_by_lsblk_and_exfat_fuse_is_not(ri, monkeypatch):
    monkeypatch.setenv("OPENRIDE_DISQUES", f"{ri.DISQUE_TEST}=fuseblk")
    monkeypatch.setattr(ri, "_peripherique", lambda pt: "/dev/sdz1")
    monkeypatch.setattr(ri.shutil, "which", lambda n: "/usr/bin/" + n)
    for vrai, accepte in (("ntfs", True), ("exfat", False)):
        monkeypatch.setattr(ri.subprocess, "run", lambda *a, vrai=vrai, **k: subprocess.CompletedProcess(
            a, 0, stdout=vrai + "\n", stderr=""))
        assert ri.type_fs(ri.DISQUE_TEST) == vrai
        assert (ri.type_fs(ri.DISQUE_TEST) in ri.FS_ACCEPTES) is accepte


def test_hard_links_are_tried_for_real_and_backup_goes_on_without_them(ri, monkeypatch):
    racine = ri.DISQUE_TEST
    assert ri.liens_durs_ok(racine) is True
    assert list(racine.iterdir()) == []   # l'essai ne laisse rien
    donnees_joueur(ri.HOME_TEST)
    assert ri.sauvegarder(ri.Fenetres()) == 0
    monkeypatch.setattr(ri, "liens_durs_ok", lambda r: False)
    monkeypatch.setattr(ri, "maintenant", lambda: ri.datetime(2030, 1, 1, 8, 30))
    assert ri.sauvegarder(ri.Fenetres()) == 0
    neuve, vieille = _copies(ri)
    a, b = (c / "Cache" / "monde" / "tuile_1.bin" for c in (neuve, vieille))
    assert a.stat().st_ino != b.stat().st_ino   # recopié en entier, sans partage
    assert json.loads((neuve / ri.FICHIER_MANIFESTE).read_text(encoding="utf-8"))["liens_durs"] is False


def test_windows_names_are_listed(ri):
    plan = ri.Plan(elements=[ri.Element(Path("/x"), r, "fichier") for r in (
        "GPX/ok.gpx", "GPX/a?b.gpx", "GPX/CON.txt", "GPX/fin.", "GPX/Col.gpx", "GPX/col.gpx", "P/" + "x" * 250)])
    noms = ri.noms_windows(plan)
    assert [n.split(" (")[0] for n in noms] == ["GPX/a?b.gpx", "GPX/CON.txt", "GPX/fin.", "GPX/col.gpx",
                                                "P/" + "x" * 250]
    assert "casse" in noms[3] and "trop long" in noms[4]


def test_ntfs_dates_rounded_to_100_ns_still_share_unchanged_files(ri, tmp_path):
    donnees_joueur(ri.HOME_TEST)
    src = ri.HOME_TEST / "OpenRide" / "GPX" / "col.gpx"
    precedente = tmp_path / "prec"
    ecrire(precedente / "GPX" / "col.gpx", "<gpx/>")
    ns = src.stat().st_mtime_ns
    os.utime(precedente / "GPX" / "col.gpx", ns=(ns, ns - ns % 100))
    plan = ri.planifier(precedente, ri.projet())
    [el] = [e for e in plan.elements if e.rel == "GPX/col.gpx"]
    assert el.lien_dur


def test_nothing_is_deleted_outside_the_openride_folder_of_the_disk(ri, tmp_path):
    racine = ri.DISQUE_TEST / ri.DOSSIER_DISQUE
    assert ri.dans_dossier(racine / "Donnees" / "2026-12-07_18h30", racine / "Donnees")
    assert not ri.dans_dossier(racine / "Donnees", racine / "Donnees")
    assert not ri.dans_dossier(ri.DISQUE_TEST / "Photos", racine)
    assert not ri.dans_dossier(racine / ".." / "Photos", racine)


def test_old_copies_are_deleted_only_with_consent_and_never_the_last(ri, monkeypatch):
    donnees_joueur(ri.HOME_TEST)
    for jour in range(1, 12):
        monkeypatch.setattr(ri, "maintenant", lambda j=jour: ri.datetime(2026, 12, j, 9, 0))
        assert ri.sauvegarder(ri.Fenetres()) == 0
    assert len(_copies(ri)) == 11   # pas d'accord (réponse par défaut) : tout est gardé
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"effacer_anciennes": True}))
    monkeypatch.setattr(ri, "maintenant", lambda: ri.datetime(2026, 12, 12, 9, 0))
    assert ri.sauvegarder(ri.Fenetres()) == 0
    copies = _copies(ri)
    assert len(copies) == ri.COPIES_GARDEES_DISQUE
    assert copies[0].name.startswith("2026-12-12")


def test_full_backup_stops_when_the_disk_is_too_small_without_deleting(ri, monkeypatch, capsys):
    donnees_joueur(ri.HOME_TEST)
    monkeypatch.setattr(ri.shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(10, 10, 0))
    assert ri.sauvegarder(ri.Fenetres()) == 1
    assert "pas assez de place" in capsys.readouterr().err
    assert _copies(ri) == []


def test_backup_before_update_does_nothing_without_disk(ri, monkeypatch):
    monkeypatch.setenv("OPENRIDE_DISQUES", "")
    assert ri.sauvegarder(ri.Fenetres(), avant_maj=True) == 0


def test_disk_error_during_copy_says_nothing_was_lost(ri, monkeypatch, capsys):
    donnees_joueur(ri.HOME_TEST)
    vrai = shutil.copy2

    def debranche(src, dst, *a, **k):
        if "Donnees" in str(dst):
            raise OSError(ri.errno.EIO, "Erreur d'entrée/sortie")
        return vrai(src, dst, *a, **k)
    monkeypatch.setattr(ri.shutil, "copy2", debranche)
    assert ri.sauvegarder(ri.Fenetres()) == 1
    assert "Rien n'a été perdu sur le PC" in capsys.readouterr().err
    assert _copies(ri) == []
    assert "ÉCHEC" in (ri.DISQUE_TEST / ri.DOSSIER_DISQUE / "derniere-sauvegarde.txt").read_text(encoding="utf-8")


# --- réinstallation -------------------------------------------------------------------------------------

def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}).stdout.strip()


def origine(tmp_path: Path) -> Path:
    """Dépôt d'origine à deux versions étiquetées v9.0.0 et v9.0.1 (Open_ride_linux/VERSION)."""
    work = tmp_path / "travail"
    proj = work / "Open_ride_linux"
    ecrire(proj / "VERSION", "9.0.0\n")
    ecrire(proj / "scripts" / "Reinstaller-OpenRide", PROG.read_text(encoding="utf-8"))
    git(tmp_path, "init", "-q", "-b", "main", str(work))
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "v9.0.0")
    git(work, "tag", "v9.0.0")
    ecrire(proj / "VERSION", "9.0.1\n")
    git(work, "commit", "-q", "-am", "v9.0.1")
    git(work, "tag", "v9.0.1")
    bare = tmp_path / "origine.git"
    git(tmp_path, "clone", "-q", "--bare", str(work), str(bare))
    return bare


@pytest.fixture
def sans_lourd(ri, monkeypatch):
    """pip, Godot, install.sh et vérification courte remplacés : le déroulé seul est vérifié ici."""
    appels: list[str] = []

    def deps(proj, choix, figees, journal, ui):
        appels.append(f"deps:{choix.source}")
        (ri.openride_dir()).mkdir(parents=True, exist_ok=True)
        return proj / "core" / ".venv" / "bin" / "python", Path("/bin/true")
    monkeypatch.setattr(ri, "installer_dependances", deps)
    monkeypatch.setattr(ri, "verification_courte", lambda *a, **k: [("Le core démarre", True, "")])
    monkeypatch.setattr(ri, "verifier_icones", lambda *a, **k: [])
    monkeypatch.setattr(ri, "creer_archive", lambda *a, **k: None)
    return appels


@pytest.mark.skipif(GIT is None, reason="git absent")
def test_reinstall_from_github_keeps_the_old_folder_and_restores_quick_backups(ri, sans_lourd, tmp_path,
                                                                               monkeypatch, capsys):
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", str(origine(tmp_path)))
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"source": "github", "version": "v9.0.0"}))
    home = ri.HOME_TEST
    donnees_joueur(home)
    ri.sauvegarde_rapide("lancement")
    shutil.rmtree(home / "OpenRide" / "Profils")   # profils perdus, sauvegardes rapides gardées
    ecrire(home / "Games" / "lolo_python" / "Open_ride_linux" / "paquet" / "p.toml", "paquet")
    assert ri.reinstaller(ri.Fenetres()) == 0
    out = capsys.readouterr().out
    assert "Tout est bon, vous pouvez rouler" in out
    jeu = home / "Games" / "lolo_python"
    assert (jeu / "Open_ride_linux" / "VERSION").read_text(encoding="utf-8").strip() == "9.0.0"
    assert git(jeu, "rev-parse", "--is-shallow-repository") == "true"   # le seul commit voulu, pas des Go
    git(jeu, "fetch", "--quiet")                                          # comme scripts/update.sh
    assert git(jeu, "rev-parse", "--abbrev-ref", "main@{u}") == "origin/main"
    assert subprocess.run(["git", "-C", str(jeu), "merge-base", "--is-ancestor", "HEAD", "origin/main"]).returncode == 0
    assert git(jeu, "rev-list", "--count", "HEAD..origin/main") == "1"   # update.sh avancera d'un commit
    [ancien] = list(jeu.parent.glob("lolo_python.avant-reinstallation-*"))
    assert (ancien / "Open_ride_linux" / "paquet" / "p.toml").is_file()       # jamais effacé
    assert (jeu / "Open_ride_linux" / "paquet" / "p.toml").is_file()         # paquet/ hors git repris
    assert (home / "OpenRide" / "Profils" / "cycliste-1" / "ligue.json").is_file()
    version = json.loads((home / "OpenRide" / ".version.json").read_text(encoding="utf-8"))
    assert version["jeu"] == "9.0.0" and version["etiquette"] == "v9.0.0" and version["python"] == "3.14"
    assert version["godot"] == "4.7.2-stable"   # version ancienne sans versions.toml : défauts du programme
    assert list((home / "OpenRide" / "Journaux").glob("reinstallation-*.log"))


@pytest.mark.skipif(GIT is None, reason="git absent")
def test_reinstall_everything_from_the_disk_without_network(ri, sans_lourd, tmp_path, monkeypatch, capsys):
    """Archive datée du jeu et copie des données sur le disque, puis PC vidé (sauf Cache/monde) : tout
    revient, identique, sans réseau ; Cache/monde n'est pas touché ; la version précédente se remet aussi."""
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", str(origine(tmp_path)))
    monkeypatch.setenv("OPENRIDE_SANS_RESEAU", "1")
    home = ri.HOME_TEST
    jeu = home / "Games" / "lolo_python"
    git(tmp_path, "clone", "-q", os.environ["OPENRIDE_DEPOT_URL"], str(jeu))
    monkeypatch.setattr(ri, "creer_archive", charger().creer_archive)
    for tag in ("v9.0.0", "v9.0.1"):
        git(jeu, "checkout", "-q", tag)
        assert ri.creer_archive(ri.projet(), ri.Journal("archive"), roues=False) is not None
    ecrire(ri.projet() / "paquet" / "packs" / "cols" / "pack.toml", "cols")
    donnees_joueur(home)
    assert ri.sauvegarder(ri.Fenetres()) == 0
    disque = ri.DISQUE_TEST / ri.DOSSIER_DISQUE
    assert len(ri.archives(disque / "Jeu")) == 2
    profils_avant = {p.relative_to(home / "OpenRide"): p.read_bytes()
                     for p in (home / "OpenRide" / "Profils").rglob("*") if p.is_file() and p.name != ".verrou"}
    monde_avant = ri.empreinte_cache_monde()
    # crash : plus rien, sauf Cache/monde
    shutil.rmtree(jeu)
    for d in (home / "OpenRide").iterdir():
        if d.name != "Cache":
            shutil.rmtree(d) if d.is_dir() else d.unlink()
    shutil.rmtree(home / ".local")
    shutil.rmtree(home / ".cache")
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"source": "disque", "donnees": True}))
    assert ri.reinstaller(ri.Fenetres()) == 0, capsys.readouterr()
    assert "Tout est bon, vous pouvez rouler" in capsys.readouterr().out
    assert sans_lourd == ["deps:disque"]
    assert (ri.projet() / "VERSION").read_text(encoding="utf-8").strip() == "9.0.1"   # la plus récente
    profils_apres = {p.relative_to(home / "OpenRide"): p.read_bytes()
                     for p in (home / "OpenRide" / "Profils").rglob("*") if p.is_file()}
    assert profils_apres == profils_avant
    assert ri.empreinte_cache_monde() == monde_avant
    assert (home / ".local" / "share" / "openride" / "routes" / "demo.world" / "route.json").is_file()
    assert (home / ".cache" / "openride" / "dem" / "carre.tif").is_file()
    assert (ri.projet() / "paquet" / "packs" / "cols" / "pack.toml").read_text(encoding="utf-8") == "cols"
    assert (home / "OpenRide" / "Themes" / "neige" / "theme.json").is_file()
    assert len(ri.archives(ri.archives_pc())) == 1   # l'archive du disque gardée aussi sur le PC
    # retour en arrière : la version précédente, depuis le disque, données gardées
    vieille = str(ri.archives(disque / "Jeu")[1][0])
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"source": "disque", "version": vieille,
                                                         "donnees": False}))
    assert ri.reinstaller(ri.Fenetres()) == 0
    assert (ri.projet() / "VERSION").read_text(encoding="utf-8").strip() == "9.0.0"
    assert (home / "OpenRide" / "Profils" / "cycliste-1" / "ligue.json").is_file()
    assert ri.empreinte_cache_monde() == monde_avant


def test_full_backup_after_single_folder_move(ri):
    """Lot J9-R4 : après le déménagement, tout est sous ~/OpenRide (anciens emplacements = liens, sautés) ; fiche IA
    et skills copiées sur le disque."""
    home = ri.HOME_TEST
    donnees_joueur(home)
    o = home / "OpenRide"
    for ancien, nom in ((home / ".local/share/openride/routes", "Parcours"), (home / ".cache/openride", "Cache/compilateur")):
        (o / nom).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ancien), str(o / nom))
        ancien.symlink_to(o / nom, target_is_directory=True)
    assert ri.emplacements() == [("", "~/OpenRide")]
    assert ri.sauvegarder(ri.Fenetres()) == 0
    [copie] = _copies(ri)
    racine = copie.parent.parent
    assert (copie / "Parcours" / "demo.world" / "route.json").is_file()
    assert (copie / "Cache" / "compilateur" / "dem" / "carre.tif").is_file()
    lieux = json.loads((copie / ri.FICHIER_EMPLACEMENTS).read_text(encoding="utf-8"))["emplacements"]
    assert lieux == [["", "~/OpenRide"]]
    assert (racine / "PROCEDURE_IA.md").read_bytes() == (ROOT / "docs" / "PROCEDURE_IA_REINSTALLATION.md").read_bytes()
    for skill in ri.SKILLS:
        assert (racine / "Outils" / "skills" / skill / "SKILL.md").is_file()


def test_restore_never_overwrites_cache_and_puts_current_data_aside(ri, tmp_path):
    home = ri.HOME_TEST
    copie = tmp_path / "copie"
    ecrire(copie / "Profils" / "a" / "profil.toml", "copie")
    ecrire(copie / "Cache" / "monde" / "tuile_1.bin", "copie")
    ecrire(copie / "Cache" / "monde" / "tuile_2.bin", "copie")
    ecrire(copie / "Cache" / "compilateur" / "dem" / "x.tif", "copie")
    ecrire(home / "OpenRide" / "Profils" / "a" / "profil.toml", "PC")
    ecrire(home / "OpenRide" / "Cache" / "monde" / "tuile_1.bin", "PC")
    n, de_cote = ri.remettre_donnees(copie, ri.projet(), "20261203-210000", ri.Journal("t"), ri.Fenetres())
    o = home / "OpenRide"
    assert (o / "Profils" / "a" / "profil.toml").read_text(encoding="utf-8") == "copie"
    assert (de_cote / "Profils" / "a" / "profil.toml").read_text(encoding="utf-8") == "PC"
    assert (o / "Cache" / "monde" / "tuile_1.bin").read_text(encoding="utf-8") == "PC"   # jamais écrasé
    assert (o / "Cache" / "monde" / "tuile_2.bin").read_text(encoding="utf-8") == "copie"   # absent : remis
    # dossier unique (lot J9-R4) : caches du compilateur remis dans ~/OpenRide, lien à l'ancien emplacement
    assert (o / "Cache" / "compilateur" / "dem" / "x.tif").read_text(encoding="utf-8") == "copie"
    assert (home / ".cache" / "openride").is_symlink()
    assert (home / ".cache" / "openride" / "dem" / "x.tif").is_file()
    assert ri.comparer_copie(copie, ri.projet()) == []


def test_reinstall_cancelled_changes_nothing(ri, monkeypatch, capsys):
    monkeypatch.setenv("OPENRIDE_SANS_RESEAU", "1")
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", "https://github.com/exemple/absent.git")
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"source": "github"}))
    assert ri.reinstaller(ri.Fenetres()) == 1
    err = capsys.readouterr().err
    assert "pas de réseau" in err and "Journal détaillé" in err
    assert not (ri.HOME_TEST / "Games").exists()


def test_desktop_entries_for_reinstall_and_backup():
    for nom, opt in (("openride-reinstaller", ""), ("openride-sauvegarde", " --sauvegarder")):
        texte = (ROOT / "scripts" / "desktop" / f"{nom}.desktop.in").read_text(encoding="utf-8")
        assert f"Exec=@REINSTALLER@{opt}\n" in texte and "Terminal=false" in texte
    assert "@LANCER@" in (ROOT / "scripts" / "desktop" / "openride.desktop.in").read_text(encoding="utf-8")


def test_lisezmoi_has_the_eleven_chapters_and_the_game_version():
    texte = (ROOT / "docs" / "INSTALLATION.md").read_text(encoding="utf-8")
    titres = re.findall(r"^## (\d+)\. ", texte, re.M)
    assert titres == [str(i) for i in range(1, 12)]
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert f"Version du jeu décrite : {version}" in texte   # contrôle de la CI (cahier §5.8)
    for mot in ("Cache/monde", "OpenRide/Reinstaller-OpenRide", "Réinstaller OpenRide", "NTFS", "Copernicus"):
        assert mot in texte


def test_backup_from_the_game_writes_its_state_in_words_and_never_deletes(ri, monkeypatch):
    """Lot J9-R6 : `--sauvegarder --depuis-le-jeu ETAT` : sans fenêtre, disque déjà choisi une fois depuis l'icône,
    état en JSON lu par le core ; les réponses fixées sont ignorées (rien n'est effacé depuis le jeu)."""
    donnees_joueur(ri.HOME_TEST)
    etat = ri.HOME_TEST / "etat.json"
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"effacer_anciennes": True}))
    assert ri.main(["--sauvegarder", "--depuis-le-jeu", str(etat)]) == 1   # jamais choisi : il le dit
    lu = json.loads(etat.read_text(encoding="utf-8"))
    assert lu["etat"] == "echec" and "icône" in lu["texte"]
    assert not (ri.DISQUE_TEST / ri.DOSSIER_DISQUE).exists()
    for jour in range(1, 12):   # 11 copies depuis l'icône (sans accord)
        monkeypatch.setattr(ri, "maintenant", lambda j=jour: ri.datetime(2026, 12, j, 9, 0))
        assert ri.sauvegarder(ri.Fenetres("auto")) == 0
    avant = len(_copies(ri))
    monkeypatch.setattr(ri, "maintenant", lambda: ri.datetime(2026, 12, 20, 9, 0))
    monkeypatch.setattr(ri, "attendre_jeu_ferme", lambda *a: pytest.fail("depuis le jeu : pas d'attente"))
    assert ri.main(["--sauvegarder", "--depuis-le-jeu", str(etat)]) == 0
    lu = json.loads(etat.read_text(encoding="utf-8"))
    assert lu["etat"] == "fini" and lu["texte"].startswith("Tout est sauvegardé")
    assert len(_copies(ri)) == avant + 1   # rien d'effacé malgré OPENRIDE_REPONSES
    assert not list(etat.parent.glob("etat.json.tmp"))
def test_archives_made_in_the_same_second_put_the_highest_version_first(ri, tmp_path, monkeypatch):
    """Deux archives faites dans la même seconde (répétition, CI) : la plus haute version d'abord, quel que soit
    l'ordre du disque."""
    for nom, version in (("a", "9.0.1"), ("b", "9.0.0"), ("c", "9.0.10")):
        d = tmp_path / "Jeu" / nom
        ecrire(d / ri.FICHIER_ARCHIVE, json.dumps({"version": version, "faite": "2026-12-03T22:00:00"}))
        ecrire(d / "depot.git.tar", "")
    for ordre in (sorted, lambda x: sorted(x, reverse=True)):
        vrai = ri.Path.iterdir
        monkeypatch.setattr(ri.Path, "iterdir", lambda self, v=vrai, o=ordre: iter(o(list(v(self)))))
        assert [m["version"] for _, m in ri.archives(tmp_path / "Jeu")] == ["9.0.10", "9.0.1", "9.0.0"]


# --- dépôt GitHub privé (fin de projet, docs/PASSAGE_EN_PRIVE.md) ----------------------------------------

def test_private_repo_token_goes_to_git_by_environment_only(ri, monkeypatch, tmp_path):
    monkeypatch.delenv("OPENRIDE_GITHUB_JETON", raising=False)
    monkeypatch.delenv("OPENRIDE_DEPOT_URL", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "vide"))          # pas de gh : seul le fichier compte
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")                # réglage déjà passé par l'environnement : gardé
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "http.sslVerify")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    env = ri.env_git("https://github.com/Holeinthesock67/lolo_python.git")
    assert env["GIT_TERMINAL_PROMPT"] == "0" and env["GIT_CONFIG_COUNT"] == "1"   # dépôt public : rien
    assert "jeton en lecture seule" in ri.aide_depot_prive()
    fichier = ri.chemin_jeton()
    assert fichier == ri.HOME_TEST / ".config" / "openride" / "github-jeton"
    ecrire(fichier, "github_pat_factice\n")
    env = ri.env_git("https://github.com/Holeinthesock67/lolo_python.git")
    assert env["GIT_CONFIG_COUNT"] == "2" and env["GIT_CONFIG_KEY_0"] == "http.sslVerify"
    assert env["GIT_CONFIG_KEY_1"] == "http.https://github.com/.extraheader"
    cle = env["GIT_CONFIG_VALUE_1"].removeprefix("Authorization: Basic ")
    assert ri.base64.b64decode(cle).decode() == "x-access-token:github_pat_factice"
    assert ri.aide_depot_prive() == ""
    assert ri.env_git(str(tmp_path / "depot-local"))["GIT_CONFIG_COUNT"] == "1"   # jamais hors de GitHub
    monkeypatch.setenv("OPENRIDE_GITHUB_JETON", "jeton_env")
    assert ri.jeton_github() == "jeton_env"


@pytest.mark.skipif(GIT is None, reason="git non disponible")
def test_private_repo_token_never_lands_in_the_journal_nor_git_config(ri, monkeypatch, tmp_path):
    monkeypatch.setenv("OPENRIDE_GITHUB_JETON", "jeton_secret_factice")
    monkeypatch.setattr(ri, "depot_url", lambda: "https://github.com/Holeinthesock67/lolo_python.git")
    journal = ri.Journal("essai")
    dest = tmp_path / "clone"
    dest.mkdir()
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")   # aucun réseau : l'adresse est refusée tout de suite
    ri.recuperer_superficiel(dest, "https://github.com/Holeinthesock67/lolo_python.git", "refs/heads/main", journal)
    assert "jeton_secret_factice" not in journal.chemin.read_text(encoding="utf-8")
    assert "jeton_secret_factice" not in (dest / ".git" / "config").read_text(encoding="utf-8")
    texte = ri.base64.b64encode(b"x-access-token:jeton_secret_factice").decode()
    assert texte not in journal.chemin.read_text(encoding="utf-8")


@pytest.mark.skipif(GIT is None, reason="git absent")
def test_game_archive_falls_back_to_github_when_the_pc_repository_is_incomplete(ri, tmp_path, monkeypatch):
    """Dépôt du PC en clone partiel (objets manquants) : la copie locale du commit échoue ; le même commit est
    repris depuis le dépôt d'origine (GitHub), et l'archive datée est faite quand même."""
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", str(origine(tmp_path)))
    jeu = ri.HOME_TEST / "Games" / "lolo_python"
    git(tmp_path, "clone", "-q", os.environ["OPENRIDE_DEPOT_URL"], str(jeu))
    vrai = ri.recuperer_superficiel
    urls: list[str] = []

    def recuperer(dest, url, ref, journal):
        urls.append(url)
        return False if Path(url) == jeu else vrai(dest, url, ref, journal)
    monkeypatch.setattr(ri, "recuperer_superficiel", recuperer)
    journal = ri.Journal("archive")
    dest = ri.creer_archive(ri.projet(), journal, roues=False)
    assert dest is not None and ri.lire_archive(dest)["commit"] == git(jeu, "rev-parse", "HEAD")
    assert urls == [str(jeu), os.environ["OPENRIDE_DEPOT_URL"]]
    assert "reprise depuis GitHub" in journal.chemin.read_text(encoding="utf-8")


def test_backup_says_when_the_game_copy_is_missing(ri, monkeypatch, capsys):
    """Données copiées, mais aucune version du jeu sur le disque : le bilan ne dit pas « Tout est sauvegardé »."""
    donnees_joueur(ri.HOME_TEST)
    (ri.HOME_TEST / "Games" / "lolo_python" / ".git").mkdir(parents=True)

    def rate(*a, **k):
        raise ri.Echec("la copie du code (git fetch --depth 1) a échoué")
    monkeypatch.setattr(ri, "creer_archive", rate)
    assert ri.sauvegarder(ri.Fenetres()) == 1
    [copie] = _copies(ri)
    assert (copie / "Profils" / "cycliste-1" / "Activities" / "s1.fit").is_file()   # données bien copiées
    bilan = (copie.parent.parent / "derniere-sauvegarde.txt").read_text(encoding="utf-8")
    assert "la copie du jeu manque" in bilan and "Tout est sauvegardé" not in bilan
    assert "sans Internet" in capsys.readouterr().err


# --- lot J9-R8 : paquet vraiment archivé, routes livrées remises, icônes vérifiées ------------------------

@pytest.mark.skipif(GIT is None, reason="git absent")
def test_game_archive_copies_the_package_content_behind_the_compatibility_link(ri, tmp_path, monkeypatch):
    """Depuis le dossier unique (J9-R4), paquet/ du jeu est un lien vers ~/OpenRide/Paquet : l'archive garde
    le contenu des packs, pas le seul lien."""
    import tarfile
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", str(origine(tmp_path)))
    jeu = ri.HOME_TEST / "Games" / "lolo_python"
    git(tmp_path, "clone", "-q", os.environ["OPENRIDE_DEPOT_URL"], str(jeu))
    ecrire(ri.openride_dir() / "Paquet" / "packs" / "routes_du_monde" / "pack.toml", "monde")
    (ri.projet() / "paquet").symlink_to(ri.openride_dir() / "Paquet", target_is_directory=True)
    dest = ri.creer_archive(ri.projet(), ri.Journal("archive"), roues=False)
    assert dest is not None and ri.lire_archive(dest)["paquet"] is True
    with tarfile.open(dest / "paquet.tar") as t:
        membre = t.getmember("paquet/packs/routes_du_monde/pack.toml")
        assert membre.isfile() and t.extractfile(membre).read() == b"monde"


def test_package_folder_falls_back_to_the_single_folder(ri):
    assert ri.dossier_paquet(ri.projet()) is None
    ecrire(ri.openride_dir() / "Paquet" / "packs" / "cols" / "pack.toml", "")
    assert ri.dossier_paquet(ri.projet()) == ri.openride_dir() / "Paquet"


def _faux_core(proj: Path, sortie: str, code: int = 0) -> Path:
    core = ecrire(proj / "core" / ".venv" / "bin" / "openride-core",
                  f"#!/bin/sh\necho \"$@\" >> \"$(dirname \"$0\")/appels\"\nprintf '%s\\n' {json.dumps(sortie, ensure_ascii=False)}\n"
                  f"exit {code}\n")
    core.chmod(0o755)
    return core


@pytest.mark.parametrize("sortie, code, attendu", [
    ("Routes livrées : toutes installées.", 0, "toutes installées"),
    ("Routes du monde : Pack installé : 30 route(s) sur 30.", 0, "celles qui manquaient sont installées"),
    ("Routes du monde : pas maintenant (réseau) ; réessayé à la prochaine mise à jour", 0, "sauf 1 pack(s)"),
    ("openride-core: error: argument command: invalid choice: 'routes-livrees'", 2, "ne sait pas encore"),
    ("Traceback", 1, "à réessayer"),
])
def test_reinstall_installs_the_missing_delivered_routes(ri, sortie, code, attendu):
    core = _faux_core(ri.projet(), sortie, code)
    texte = ri.installer_routes_livrees(ri.projet(), ri.Journal("reinstallation"), ri.Fenetres())
    assert attendu in texte
    assert (core.parent / "appels").read_text(encoding="utf-8").split() == ["routes-livrees"]


def test_delivered_routes_step_never_blocks_the_reinstall(ri, monkeypatch):
    assert "introuvable" in ri.installer_routes_livrees(ri.projet(), ri.Journal("r"), ri.Fenetres())
    core = _faux_core(ri.projet(), "x")
    monkeypatch.setenv("OPENRIDE_NO_ROUTES", "1")
    assert "sautée" in ri.installer_routes_livrees(ri.projet(), ri.Journal("r"), ri.Fenetres())
    assert not (core.parent / "appels").exists()


def test_reinstall_summary_lists_the_delivered_routes(ri, sans_lourd, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", str(origine(tmp_path)))
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"source": "github", "version": "v9.0.0"}))
    monkeypatch.setattr(ri, "installer_routes_livrees", lambda *a: "Routes livrées : toutes installées")
    assert ri.reinstaller(ri.Fenetres()) == 0
    assert "Routes livrées : toutes installées" in capsys.readouterr().out


def test_short_check_looks_for_the_update_and_routes_icons(ri):
    apps = ri.HOME_TEST / ".local" / "share" / "applications"
    ecrire(ri.projet() / "scripts" / "install-icone-routes.sh", "")
    verifs = ri.verifier_icones(ri.projet())
    assert [ok for _, ok, _ in verifs] == [False, False]
    assert "Mettre à jour" in verifs[0][0] and "Construire les routes" in verifs[1][0]
    ecrire(apps / "openride-update.desktop", "")
    ecrire(apps / "openride-mes-routes.desktop", "")
    assert all(ok for _, ok, _ in ri.verifier_icones(ri.projet()))
    (ri.projet() / "scripts" / "install-icone-routes.sh").unlink()   # version d'avant MR1 : pas contrôlée
    assert [n for n, _, _ in ri.verifier_icones(ri.projet())] == ["L'icône « Mettre à jour » est en place"]


# --- lot AG1 (audit de cohérence du 12/12) -----------------------------------------------------------------------

def test_league_reminder_state_is_said_in_words(ri, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert ri.etat_rappel_ligue().startswith("Rappel de la ligue : absent")
    assert "install-rappel-ligue.sh" in ri.etat_rappel_ligue()
    unites = ri.HOME_TEST / ".config" / "systemd" / "user"
    unites.mkdir(parents=True)
    (unites / "openride-rappel-ligue.timer").write_text("[Timer]\n", encoding="utf-8")
    assert ri.etat_rappel_ligue() == "Rappel de la ligue : en place (samedi 18 h et dimanche midi)"


def test_install_sh_puts_the_league_reminder_back_without_blocking():
    texte = (ROOT / "scripts" / "install.sh").read_text(encoding="utf-8")
    assert 'if ! PATH="${BIN_DIR}:${PATH}" bash "${SCRIPT_DIR}/install-rappel-ligue.sh"' in texte
    assert 'OPENRIDE_NO_RAPPEL' in texte


# --- lot RI1 (audit du 12/12) : carte locale dite en mots, skills prises dans le dépôt ---------------------

def _faux_osm_local(proj: Path, sortie: str, code: int) -> None:
    ecrire(proj / "scripts" / "osm_local" / "osm_local.py",
           f"import sys\nassert sys.argv[1:] == ['docker']\nprint({sortie!r})\nsys.exit({code})\n")


def test_local_map_state_is_said_in_words_and_never_blocks(ri):
    proj = ri.projet()
    assert ri.etat_carte_locale(proj, ri.Journal("r")) is None   # version du jeu d'avant la carte locale
    _faux_osm_local(proj, "Docker utilisable", 0)
    assert "Docker prêt" in ri.etat_carte_locale(proj, ri.Journal("r"))
    _faux_osm_local(proj, "Docker absent : installer Docker (sudo apt install docker.io)", 1)
    texte = ri.etat_carte_locale(proj, ri.Journal("r"))
    assert "pas prête" in texte and "Docker absent" in texte and "LISEZMOI chapitre 8" in texte
    assert "roule quand même" in texte


def test_reinstall_summary_says_docker_without_failing(ri, sans_lourd, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OPENRIDE_DEPOT_URL", str(origine(tmp_path)))
    monkeypatch.setenv("OPENRIDE_REPONSES", json.dumps({"source": "github", "version": "v9.0.0"}))
    monkeypatch.setattr(ri, "installer_routes_livrees", lambda *a: "Routes livrées : toutes installées")
    monkeypatch.setattr(ri, "etat_carte_locale", lambda *a: "Carte locale pour construire des routes : pas prête (Docker absent)")
    assert ri.reinstaller(ri.Fenetres()) == 0
    assert "Carte locale pour construire des routes : pas prête" in capsys.readouterr().out


def test_skills_are_copied_from_the_repository_before_the_claude_account_copy(ri):
    proj = ri.projet()
    for nom in ri.SKILLS:
        ecrire(proj / "docs" / "skills" / nom / "SKILL.md", f"dépôt {nom}")
        ecrire(ri.maison() / ".claude" / "skills" / nom / "SKILL.md", f"compte {nom}")
    dest = ri.openride_dir() / "Outils" / "skills"
    assert ri.copier_skills(proj, dest) == len(ri.SKILLS)
    for nom in ri.SKILLS:
        assert (dest / nom / "SKILL.md").read_text(encoding="utf-8") == f"dépôt {nom}"
    shutil.rmtree(proj / "docs" / "skills" / "revue-captures")   # repli : la copie du compte
    ri.copier_skills(proj, dest)
    assert (dest / "revue-captures" / "SKILL.md").read_text(encoding="utf-8") == "compte revue-captures"


def test_release_workflow_can_attach_a_newer_lisezmoi():
    wf = (ROOT.parent / ".github" / "workflows" / "openride-reinstaller.yml").read_text(encoding="utf-8")
    assert "lisezmoi_depuis" in wf and 'git show "FETCH_HEAD:Open_ride_linux/docs/INSTALLATION.md" > LISEZMOI.txt' in wf
