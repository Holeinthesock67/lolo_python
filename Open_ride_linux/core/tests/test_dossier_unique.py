"""Lot J9-R4 : dossier unique ~/OpenRide (install_paths.py) et déménagement automatique (dossier_unique.py)."""

from __future__ import annotations

import errno
import os
import re
from pathlib import Path

from openride_core import dossier_unique, install_paths, launcher, profiles

SRC = Path(__file__).resolve().parents[1] / "src" / "openride_core"
ROOT = Path(__file__).resolve().parents[2]


def _write(p: Path, text: str = "x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _old_layout(home: Path, repo: Path) -> None:
    """Un PC d'avant J9-R4 : parcours, caches et paquet aux anciens emplacements, un profil, Cache/monde."""
    _write(home / ".local/share/openride/routes/demo.world/route.json", "{}")
    _write(home / ".local/share/openride/routes/demo.world/terrain/t.bin", "0" * 100)
    _write(home / ".cache/openride/dem/n45.tif", "1" * 50)
    _write(home / ".cache/openride/osm/abc.json", "{}")
    _write(repo / "paquet/packs/cols/pack.toml", "[pack]\n")
    prof = home / "OpenRide/Profils/principal"
    _write(prof / "profil.toml", 'nom = "Joueur"\n')
    _write(prof / "Activities/s1.fit", "fit")
    _write(home / "OpenRide/Cache/monde/regions/r.db", "monde")


def test_choose_rule(tmp_path):
    new, old = tmp_path / "new", tmp_path / "old"
    assert install_paths.choose(new, old) == new           # PC neuf
    old.mkdir()
    assert install_paths.choose(new, old) == old           # pas encore déménagé
    new.mkdir()
    assert install_paths.choose(new, old) == new           # déménagé


def test_paths_never_in_world_cache(tmp_path):
    monde = install_paths.world_cache_dir(tmp_path)
    for _, old, new in install_paths.moves(tmp_path / "repo/paquet", tmp_path):
        for p in (old, new):
            assert monde not in p.parents and p != monde


def test_move_all(tmp_path):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    world_before = dossier_unique.world_cache_print(home)
    assert dossier_unique.needed(repo / "paquet", home)
    report = dossier_unique.migrate(repo / "paquet", home)
    assert report.ok, report.message()
    assert len(report.moved) == 3
    o = home / "OpenRide"
    assert (o / "Parcours/demo.world/terrain/t.bin").read_text() == "0" * 100
    assert (o / "Cache/compilateur/dem/n45.tif").is_file()
    assert (o / "Paquet/packs/cols/pack.toml").is_file()
    # liens de retour en arrière
    for old in (home / ".local/share/openride/routes", home / ".cache/openride", repo / "paquet"):
        assert old.is_symlink()
    assert (home / ".local/share/openride/routes/demo.world/route.json").is_file()
    # Cache/monde : jamais touché
    assert dossier_unique.world_cache_print(home) == world_before
    assert (o / "Cache/monde/regions/r.db").read_text() == "monde"
    # sauvegarde vérifiée des profils, marque et bilan en mots
    copies = list((o / "Sauvegardes/profils/principal").iterdir())
    assert len(copies) == 1 and copies[0].name.endswith("_dossier-unique")
    assert (copies[0] / "Activities/s1.fit").read_text() == "fit"
    assert (o / install_paths.MARQUE).is_file()
    assert "toutes dans le dossier ~/OpenRide" in report.message()
    # les chemins suivent
    assert install_paths.routes_dir(home) == o / "Parcours"
    assert install_paths.cache_dir(home) == o / "Cache/compilateur"
    assert install_paths.paquet_dir(repo / "paquet", home) == o / "Paquet"
    # une seule fois
    assert not dossier_unique.needed(repo / "paquet", home)
    assert dossier_unique.migrate(repo / "paquet", home).message() == ""


def test_nothing_to_do_on_new_pc(tmp_path):
    assert not dossier_unique.needed(tmp_path / "repo/paquet", tmp_path / "home")
    assert install_paths.routes_dir(tmp_path / "home") == tmp_path / "home/OpenRide/Parcours"


def test_switch_off(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    monkeypatch.setenv(dossier_unique.ENV_OFF, "0")
    assert not dossier_unique.needed(repo / "paquet", home)


def test_backup_failure_moves_nothing(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)

    def boom(*a, **k):
        raise dossier_unique.MoveError("disque plein")

    monkeypatch.setattr(dossier_unique, "backup_profiles", boom)
    report = dossier_unique.migrate(repo / "paquet", home)
    assert not report.ok and not report.moved
    assert (home / ".local/share/openride/routes").is_dir()
    assert not (home / ".local/share/openride/routes").is_symlink()
    assert not (home / "OpenRide/Parcours").exists()
    assert "Rien n'a été effacé" in report.message()
    assert install_paths.routes_dir(home) == home / ".local/share/openride/routes"   # le jeu marche comme avant


def test_backup_mismatch_detected(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    from openride_core import profile_backups

    real = profile_backups.create

    def partial(ctx, reason, base=None, now=None):
        dest = real(ctx, reason, base, now)
        (dest / "Activities/s1.fit").unlink()
        return dest

    monkeypatch.setattr(profile_backups, "create", partial)
    report = dossier_unique.migrate(repo / "paquet", home)
    assert not report.moved and "ne correspond pas" in report.failed[0]
    assert not (home / "OpenRide/Parcours").exists()


def test_session_running_postpones(tmp_path):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    ctx = profiles.ProfileContext.for_id("principal", home / "OpenRide/Profils")
    lock = profiles.ProfileLock(ctx)
    lock.acquire()
    try:
        report = dossier_unique.migrate(repo / "paquet", home)
    finally:
        lock.release()
    assert not report.moved and "séance est en cours" in report.failed[0]
    assert (home / ".cache/openride").is_dir() and not (home / ".cache/openride").is_symlink()


def test_existing_new_folder_is_left_alone(tmp_path):
    """Les deux existent (retour en arrière qui a recréé l'ancien dossier) : rien ne bouge, rien n'est fusionné."""
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    _write(home / "OpenRide/Parcours/autre.world/route.json")
    todo = [n for n, _, _ in dossier_unique.pending(repo / "paquet", home)]
    assert "parcours compilés" not in todo


def test_other_disk_copies_and_keeps_old(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    real_rename = os.rename

    def rename(src, dst):
        if str(src).endswith("paquet"):
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        return real_rename(src, dst)

    monkeypatch.setattr(dossier_unique.os, "rename", rename)
    report = dossier_unique.migrate(repo / "paquet", home)
    assert report.ok and len(report.copied_kept) == 1
    assert (repo / "paquet/packs/cols/pack.toml").is_file() and not (repo / "paquet").is_symlink()
    assert (home / "OpenRide/Paquet/packs/cols/pack.toml").is_file()
    assert install_paths.paquet_dir(repo / "paquet", home) == home / "OpenRide/Paquet"
    assert not dossier_unique.needed(repo / "paquet", home)


def test_inventory_mismatch_rolls_back(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    calls = {"n": 0}
    real = dossier_unique.inventory

    def lying(root):
        inv = real(root)
        calls["n"] += 1
        if calls["n"] == 2:   # inventaire « après » du premier dossier
            inv.files += 1
        return inv

    monkeypatch.setattr(dossier_unique, "inventory", lying)
    report = dossier_unique.migrate(repo / "paquet", home)
    assert any("remis à sa place" in f for f in report.failed)
    assert (home / ".local/share/openride/routes/demo.world/route.json").is_file()
    assert not (home / ".local/share/openride/routes").is_symlink()


def test_launcher_shows_report(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    _old_layout(home, repo)
    from openride_core import pack_bundle

    monkeypatch.setattr(pack_bundle, "repo_paquet_dir", lambda: repo / "paquet")
    shown = []
    text = launcher.move_to_single_folder(lambda t, err: shown.append((t, err)), home)
    assert text and shown == [(text, False)]
    assert launcher.move_to_single_folder(lambda t, err: shown.append((t, err)), home) == ""


OLD_PATTERNS = re.compile(r"""\.local["'/ ,]+share["'/ ,]+openride|["']\.cache["']\s*\)?\s*/\s*["']openride|"""
                          r"""\.cache/openride|parents\[3\]\s*/\s*["']paquet""")


def test_no_other_old_paths_in_code():
    """Un seul module dit où sont les données (cahier §5.7) : aucun autre fichier du core, du compilateur ni
    de l'engine ne vise les anciens emplacements (les commentaires et docstrings sont ignorés)."""
    allowed = {"install_paths.py", "engine_args.gd", "pack_bundle.py"}
    bad = []
    for base, pattern in ((SRC, "**/*.py"), (ROOT / "compiler/src/openride_compiler", "**/*.py"),
                          (ROOT / "engine/scripts", "**/*.gd")):
        for f in base.glob(pattern):
            if f.name in allowed:
                continue
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#", 1)[0]
                if OLD_PATTERNS.search(code) and '"""' not in line and "`" not in code:
                    bad.append(f"{f.relative_to(ROOT)}:{i}: {line.strip()}")
    assert not bad, "anciens emplacements hors de install_paths.py :\n" + "\n".join(bad)


def test_engine_rule_matches():
    gd = (ROOT / "engine/scripts/engine_args.gd").read_text(encoding="utf-8")
    assert 'path_join("OpenRide/Parcours")' in gd and 'path_join(".local/share/openride/routes")' in gd
