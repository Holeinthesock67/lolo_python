"""Lot MR6 : les routes livrées avec le jeu qui manquent sont installées à la fin de « Mettre à jour »
(`contents.install_missing_packs`, `openride-core routes-livrees`, étape de `scripts/update.sh`)."""

from __future__ import annotations

import pytest

from openride_core import contents
from openride_core.contents import ContentDirs, ContentError, install_missing_packs

from test_launch_no_terminal import BASH, GIT, _run_update, _update_repo  # noqa: E402

STATES = {"cols_celebres": "installed", "routes_du_monde": "partial", "tours_celebres": "missing", "vide": None}


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    def item(d, pack):
        state = STATES[pack]
        return None if state is None else {"label": f"Pack « {pack} »", "state": state}
    monkeypatch.setattr(contents, "pack_item", item)
    monkeypatch.setattr(contents, "base_packs", lambda: sorted(STATES))
    return ContentDirs(tmp_path / "w", tmp_path / "p", tmp_path / "r", gpx=tmp_path / "g")


def test_only_incomplete_packs_are_installed(dirs):
    calls = []
    rows = install_missing_packs(dirs, install=lambda d, p, prog: calls.append(p) or "Pack installé : 7 sur 7.")
    assert calls == ["routes_du_monde", "tours_celebres"]          # jamais un pack complet ni inconnu
    assert [(p, a) for p, a, _ in rows] == [("routes_du_monde", "partial"), ("tours_celebres", "missing")]
    assert rows[0][2] == "Pack « routes_du_monde » : Pack installé : 7 sur 7."


def test_essai_installs_nothing(dirs):
    rows = install_missing_packs(dirs, essai=True, install=lambda *a: pytest.fail("rien en essai"))
    assert [t for _, _, t in rows] == ["Pack « routes_du_monde » : à compléter", "Pack « tours_celebres » : à compléter"]


def test_a_failure_does_not_stop_the_other_packs(dirs):
    def install(d, pack, prog):
        if pack == "routes_du_monde":
            raise ContentError("Overpass 504")
        return "Pack installé : 1 sur 1."
    rows = install_missing_packs(dirs, install=install)
    assert "pas maintenant (Overpass 504)" in rows[0][2] and "prochaine mise à jour" in rows[0][2]
    assert rows[1][2].endswith("1 sur 1.")


def test_one_pack_only(dirs):
    calls = []
    install_missing_packs(dirs, packs=["tours_celebres"], install=lambda d, p, prog: calls.append(p) or "ok")
    assert calls == ["tours_celebres"]


# --- scripts/update.sh -------------------------------------------------------------------------------

def _fake_core(proj, calls, script):
    bin_dir = proj / "core" / ".venv" / "bin"
    bin_dir.mkdir(parents=True)
    fake = bin_dir / "openride-core"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\n{script}\n', encoding="utf-8")
    fake.chmod(0o755)


@pytest.mark.skipif(not (BASH and GIT), reason="bash ou git absent")
@pytest.mark.parametrize("kind", ["ajout", "rien", "panne", "sautee"])
def test_update_installs_missing_routes_and_never_fails_on_them(tmp_path, kind):
    work, proj, env = _update_repo(tmp_path)
    calls = tmp_path / "appels.txt"
    script = {"ajout": 'echo "Pack « Routes du monde » : Pack installé : 7 route(s) sur 7."',
              "rien": 'echo "Routes livrées : toutes installées."', "panne": "echo erreur; exit 2",
              "sautee": "exit 0"}[kind]
    _fake_core(proj, calls, script)
    env = {**env, "OPENRIDE_NO_ROUTES": "1" if kind == "sautee" else "0"}
    r = _run_update(proj, env)
    assert r.returncode == 0 and "mis à jour" in r.stdout, r.stdout + r.stderr
    assert (proj / "README.md").read_text(encoding="utf-8") == "v2\n"
    called = calls.read_text(encoding="utf-8").split() if calls.exists() else []
    assert called == ([] if kind == "sautee" else ["routes-livrees"])
    if kind == "ajout":
        assert "7 route(s) sur 7" in r.stdout
    elif kind == "panne":
        assert "à réessayer" in r.stdout
    else:
        assert "Routes livrées" not in r.stdout and "Pack" not in r.stdout
