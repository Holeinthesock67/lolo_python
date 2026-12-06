"""Tests de `scripts/desinstaller.sh` (désinstallation, audit des écarts de production v6, point I2).

Tout tourne dans le dossier temporaire du test : HOME, dossier du jeu (copie des scripts), commandes de
~/.local/bin, icônes, minuteur de la ligue. systemctl et gio sont des doublures (gio met « à la corbeille » en
déplaçant le dossier dans le dossier temporaire). On vérifie surtout que les données du joueur ne bougent jamais.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash")
GIT = shutil.which("git")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponible")


def _exe(p: Path, texte: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texte, encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IXUSR)


def _install(tmp_path: Path) -> dict[str, Path]:
    home = tmp_path / "home"
    jeu = home / "Games" / "lolo_python"
    proj = jeu / "Open_ride_linux"
    shutil.copytree(ROOT / "scripts", proj / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    _exe(proj / "core" / ".venv" / "bin" / "openride", "#!/bin/sh\nexit 0\n")
    _exe(proj / "core" / ".venv" / "bin" / "openride-core", "#!/bin/sh\nexit 0\n")
    bin_dir = home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    for nom in ("openride", "openride-core"):
        (bin_dir / nom).symlink_to(proj / "core" / ".venv" / "bin" / nom)
    _exe(bin_dir / "openride-compiler", "#!/bin/sh\n# autre installation : jamais touchée\n")
    apps = home / ".local" / "share" / "applications"
    apps.mkdir(parents=True)
    for nom in ("openride", "openride-update", "openride-reinstaller", "openride-mes-routes"):
        (apps / f"{nom}.desktop").write_text("[Desktop Entry]\n", encoding="utf-8")
    (apps / "autre-jeu.desktop").write_text("[Desktop Entry]\n", encoding="utf-8")
    units = home / ".config" / "systemd" / "user"
    units.mkdir(parents=True)
    (units / "openride-rappel-ligue.timer").write_text("[Timer]\n", encoding="utf-8")
    (units / "openride-rappel-ligue.service").write_text("[Service]\n", encoding="utf-8")
    (units / "openride-file-bancs.timer").write_text("[Timer]\n", encoding="utf-8")   # outil de dev : gardé
    jeton = home / ".config" / "openride" / "github-jeton"
    jeton.parent.mkdir(parents=True)
    jeton.write_text("jeton-factice\n", encoding="utf-8")
    donnees = home / "OpenRide"
    for rel in ("Profils/principal/Activities/s1.fit", "Cache/monde/tuile.bin", "config.toml",
                "Outils/Reinstaller-OpenRide", "Sauvegardes/versions/x/archive.json"):
        f = donnees / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(rel, encoding="utf-8")
    fbin = tmp_path / "fbin"
    _exe(fbin / "systemctl", "#!/bin/sh\nexit 0\n")
    corbeille = tmp_path / "corbeille"
    corbeille.mkdir()
    _exe(fbin / "gio", f'#!/bin/sh\n[ "$1" = trash ] && mv "$2" "{corbeille}/" || exit 0\n')
    return {"home": home, "jeu": jeu, "proj": proj, "bin": bin_dir, "apps": apps, "units": units,
            "jeton": jeton, "donnees": donnees, "fbin": fbin, "corbeille": corbeille}


def _env(c: dict[str, Path]) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "OPENRIDE_"))}
    env.update(HOME=str(c["home"]), PATH=f"{c['fbin']}:/usr/bin:/bin", OPENRIDE_NO_GUI="1")
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    return env


def _run(c: dict[str, Path], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([BASH, str(c["proj"] / "scripts" / "desinstaller.sh"), *args], env=_env(c),
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)


def _empreinte(dossier: Path) -> dict[str, bytes]:
    return {str(p.relative_to(dossier)): p.read_bytes()
            for p in sorted(dossier.rglob("*")) if p.is_file() and "Logs" not in p.parts}


def test_essai_lists_the_plan_and_changes_nothing(tmp_path):
    c = _install(tmp_path)
    avant = _empreinte(c["home"])
    r = _run(c, "--essai")
    assert r.returncode == 0, r.stderr
    assert "rappel de la ligue" in r.stdout and "icône" in r.stdout and "github-jeton" in r.stdout
    assert "Gardé, jamais touché" in r.stdout and "Cache/monde" in r.stdout
    assert "Essai : rien n'a été changé." in r.stdout
    assert _empreinte(c["home"]) == avant
    assert (c["bin"] / "openride").is_symlink()


def test_without_terminal_nor_window_it_asks_for_oui_and_changes_nothing(tmp_path):
    c = _install(tmp_path)
    avant = _empreinte(c["home"])
    r = _run(c)
    assert r.returncode == 1
    assert "--oui" in r.stderr and "Annulé" in r.stdout
    assert _empreinte(c["home"]) == avant


def test_uninstall_removes_program_entries_and_keeps_every_player_file(tmp_path):
    c = _install(tmp_path)
    donnees = _empreinte(c["donnees"])
    r = _run(c, "--oui")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not list(c["apps"].glob("openride*.desktop"))
    assert (c["apps"] / "autre-jeu.desktop").is_file()
    assert not (c["units"] / "openride-rappel-ligue.timer").exists()
    assert (c["units"] / "openride-file-bancs.timer").is_file()
    assert not (c["bin"] / "openride").exists() and not (c["bin"] / "openride-core").exists()
    assert (c["bin"] / "openride-compiler").is_file()        # pas un lien vers ce jeu : gardé
    assert not c["jeton"].exists()
    assert c["proj"].is_dir()                                # sans --jeu, le dossier du jeu reste
    assert _empreinte(c["donnees"]) == donnees               # profils, FIT, Cache/monde, Outils intacts
    assert "Vos données sont gardées" in r.stdout
    r2 = _run(c, "--oui")                                     # relancé : rien à faire, rien de cassé
    assert r2.returncode == 0 and "plus rien" in r2.stdout


@pytest.mark.skipif(GIT is None, reason="git non disponible")
def test_jeu_refuses_local_changes_then_archives_and_trashes_the_game_folder(tmp_path):
    c = _install(tmp_path)
    git = ["git", "-C", str(c["jeu"]), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    (c["proj"] / "VERSION").write_text("6.0.0\n", encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "jeu"], check=True)
    donnees = _empreinte(c["donnees"])
    (c["proj"] / "VERSION").write_text("6.0.1\n", encoding="utf-8")
    r = _run(c, "--oui", "--jeu")
    assert r.returncode == 1 and "modifications locales" in r.stderr
    assert c["jeu"].is_dir() and (c["bin"] / "openride").is_symlink()   # refus avant tout changement
    subprocess.run([*git, "checkout", "-q", "--", "."], check=True)
    r = _run(c, "--oui", "--jeu")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not c["jeu"].exists() and (c["corbeille"] / "lolo_python" / "Open_ride_linux").is_dir()
    apres = _empreinte(c["donnees"])
    assert {k: v for k, v in apres.items() if k in donnees} == donnees   # rien de changé ni d'effacé
    assert any(k.startswith("Sauvegardes/versions/6.0.0") for k in apres), sorted(apres)   # archive datée
