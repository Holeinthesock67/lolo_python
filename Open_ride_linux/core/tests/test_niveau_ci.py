"""Lot CI1 (décision du 4 décembre) : niveau de la CI selon le risque et règle automatique du banc PC
(`scripts/niveau_ci.py`), sélection des tests du niveau rapide (`OPENRIDE_TESTS_SELECTION`, isolation_tests.py)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJET = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJET / "scripts"))

import isolation_tests  # noqa: E402
import niveau_ci as nc  # noqa: E402


def test_pr_ordinaire_rapide_sans_engine_ni_banc() -> None:
    n = nc.decider(["core/src/openride_core/league.py", "docs/changements/CI1.md"], durees={})
    assert n.niveau == nc.RAPIDE and not n.engine and not n.banc_pc


@pytest.mark.parametrize("evenement, branche, etiquettes, fichiers", [
    ("push", "", [], []),
    ("schedule", "", [], []),
    ("workflow_dispatch", "", [], []),
    ("pull_request", "train/1204-035316", [], ["core/src/openride_core/league.py"]),
    ("pull_request", "claude/x", ["suite-complete"], ["docs/a.md"]),
    ("pull_request", "claude/x", [], ["../.github/workflows/openride.yml"]),
    ("pull_request", "claude/x", [], ["scripts/isolation_tests.py"]),
    ("pull_request", "claude/x", [], ["constraints.txt"]),
])
def test_suite_complete_avant_fusion_et_sur_l_outillage(evenement, branche, etiquettes, fichiers) -> None:
    n = nc.decider(fichiers, evenement, branche, etiquettes, durees={})
    assert n.niveau == nc.COMPLET and n.engine, n.raisons


@pytest.mark.parametrize("fichier, attendu", [
    ("engine/scripts/main.gd", True),
    ("engine/shaders/terrain.gdshader", True),
    ("engine/scenes/menu.tscn", True),
    ("core/src/openride_core/ftms_driver.py", True),
    ("core/src/openride_core/ftms.py", True),
    ("core/src/openride_core/physics.py", True),
    ("core/src/openride_core/surface_physics.py", True),
    ("core/src/openride_core/wind.py", True),
    ("core/src/openride_core/gearing.py", True),
    ("engine/tests/menu_bench.py", False),
    ("engine/README.md", False),
    ("core/src/openride_core/league.py", False),
    ("core/tests/test_physics.py", False),
    ("compiler/src/openride_compiler/worldgen/squares.py", False),
])
def test_regle_du_banc_pc(fichier, attendu) -> None:
    n = nc.decider([fichier], durees={})
    assert n.banc_pc is attendu, n.raisons_banc


@pytest.mark.parametrize("fichier", [
    "engine/scripts/main.gd", "engine/tests/run_engine_tests.sh", "docs/contracts/ipc_v1.md",
    "core/src/openride_core/ipc_server.py", "core/src/openride_core/revisions_ipc/a_numeroter/X.txt",
    "compiler/src/openride_compiler/worldgen/squares.py",
])
def test_job_engine_au_niveau_rapide_si_rendu_ou_contrat(fichier) -> None:
    n = nc.decider([fichier], durees={})
    assert n.niveau == nc.RAPIDE and n.engine


def test_rendu_ou_trainer_jamais_sans_engine_ou_banc() -> None:
    """Risque principal du 4 décembre : un changement de rendu ou de trainer qui échappe au banc."""
    for f in ("engine/scripts/terrain_tiles.gd", "core/src/openride_core/ftms_driver.py"):
        n = nc.decider([f], durees={})
        assert n.banc_pc and "banc-pc-requis" in nc.resume(n)


def test_selection_rapide_courts_neufs_et_lies(tmp_path) -> None:
    (tmp_path / "core" / "src" / "openride_core").mkdir(parents=True)
    t = tmp_path / "core" / "tests"
    t.mkdir()
    (t / "test_court.py").write_text("", encoding="utf-8")
    (t / "test_neuf.py").write_text("", encoding="utf-8")
    (t / "test_long.py").write_text("", encoding="utf-8")
    (t / "test_ftms_driver_long.py").write_text("", encoding="utf-8")           # nommé d'après le module
    (t / "test_seance_longue.py").write_text("from openride_core.ftms_driver import X\n", encoding="utf-8")
    (t / "test_autre_long.py").write_text("from openride_core import league\n", encoding="utf-8")
    durees = {"core/tests/test_court.py": 2.0, "core/tests/test_long.py": 300.0,
              "core/tests/test_ftms_driver_long.py": 100.0, "core/tests/test_seance_longue.py": 120.0,
              "core/tests/test_autre_long.py": 90.0}
    sel = nc.selection_rapide(["core/src/openride_core/ftms_driver.py"], durees, tmp_path)
    assert sel["core"] == ["core/tests/test_court.py", "core/tests/test_ftms_driver_long.py",
                           "core/tests/test_neuf.py", "core/tests/test_seance_longue.py"]
    assert nc.selection_rapide(["core/tests/test_long.py"], durees, tmp_path)["core"] == [
        "core/tests/test_court.py", "core/tests/test_long.py", "core/tests/test_neuf.py"]


def test_entree_de_la_file_des_bancs() -> None:
    e = nc.entree_banc(1234, "claude/x", "abcdef0123456789", "## Recette PC\nCatégorie : logique\n")
    assert 'pr = 1234' in e and 'tete = "abcdef01"' in e and 'categorie = "logique"' in e
    assert 'categorie = "rendu"' in nc.entree_banc(1, "b", "t", "")      # en cas de doute, rendu


def test_sortie_pour_github(tmp_path) -> None:
    sortie, sel = tmp_path / "out", tmp_path / "sel.txt"
    assert nc.main(["--fichiers", "core/src/openride_core/physics.py", "--sortie-gh", str(sortie),
                    "--selection", str(sel)]) == 0
    assert sortie.read_text(encoding="utf-8").splitlines() == ["niveau=rapide", "engine=false", "banc_pc=true"]
    assert "core/tests/test_physics.py" in sel.read_text(encoding="utf-8").splitlines()


def test_selection_de_pytest(tmp_path) -> None:
    """Vraie collecte pytest : seuls les fichiers de la sélection, puis répartis en parties sans perte."""
    suite = tmp_path / "suite"
    suite.mkdir()
    (suite / "conftest.py").write_text(
        f"import sys\nsys.path.insert(0, {str(PROJET / 'scripts')!r})\n"
        "from isolation_tests import brancher_pytest\nglobals().update(brancher_pytest())\n", encoding="utf-8")
    for i in range(6):
        (suite / f"test_m{i}.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    choix = tmp_path / "sel.txt"
    choix.write_text("test_m1.py\ntest_m3.py\ntest_m4.py\n", encoding="utf-8")
    vus: list[str] = []
    for k in (1, 2):
        env = {**os.environ, "OPENRIDE_TESTS_PARTIE": f"{k}/2", isolation_tests.VARIABLE_SELECTION: str(choix),
               isolation_tests.VARIABLE_VERROU: "1"}
        res = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--collect-only",
                              str(suite)], capture_output=True, text=True, env=env, cwd=suite)
        assert res.returncode == 0, res.stdout + res.stderr
        vus += [ligne.split("::")[0].split("/")[-1] for ligne in res.stdout.splitlines() if "::test_" in ligne]
    assert sorted(vus) == ["test_m1.py", "test_m3.py", "test_m4.py"]


def test_selection_illisible_arrete_la_suite(tmp_path) -> None:
    assert isolation_tests.lire_selection(None) is None
    with pytest.raises(SystemExit):
        isolation_tests.lire_selection(str(tmp_path / "absent.txt"))
