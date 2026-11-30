"""Banc des menus, audit du 30/11 (lot BM3) : étape `journal` + `nombre` (nombre exact de lignes de l'engine depuis le
dernier geste brut de souris : bouton tenu = une seule validation), repli clavier compté par événement, scénarios des
écrans jamais ouverts (« Tests de FTP », « Autre séance ») chargés sans clé inconnue."""

import importlib.util
import json
import re
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, TESTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mb = _load("menu_bench")


class FakeProc:
    def __init__(self, lines):
        self.lines = list(lines)   # (instant, ligne)

        class P:
            @staticmethod
            def poll():
                return None
        self.p = P()

    def matching(self, pattern):
        rx = re.compile(pattern)
        return [(t, m) for t, line in self.lines if (m := rx.search(line))]


def _run(lines, geste_t):
    run = mb.Run.__new__(mb.Run)
    run.engine, run.core = FakeProc(lines), FakeProc([])
    run.args = type("A", (), {"captures": "echecs"})()
    run._geste_t = geste_t
    run.slowdown = lambda: 1.0
    run.checks = []
    run.check = lambda ok, label, measure: run.checks.append((ok, label, measure)) or ok
    return run


def test_nombre_compte_depuis_le_dernier_geste() -> None:
    lines = [(1.0, "Souris : clic sur erg"), (5.0, "Souris : clic sur settings")]
    run = _run(lines, geste_t=4.0)
    run.step({"journal": "engine", "motif": "Souris : clic sur ", "nombre": 1, "delai": 0})
    assert run.checks[-1][0] is True


def test_nombre_refuse_une_validation_en_trop() -> None:
    lines = [(5.0, "Souris : clic sur settings"), (5.5, "Souris : clic sur devices")]
    run = _run(lines, geste_t=4.0)
    run.step({"journal": "engine", "motif": "Souris : clic sur ", "nombre": 1, "delai": 0})
    ok, _label, measure = run.checks[-1]
    assert ok is False and measure.startswith("2 ")


def test_scenarios_bm3_charges() -> None:
    for name in ("historique_ftp", "conseil_autre_seance", "souris_appuis"):
        doc = mb.load_scenario(TESTS / "menu_scenarios" / f"{name}.json")
        assert doc["etapes"]
    souris = json.loads((TESTS / "menu_scenarios" / "souris_appuis.json").read_text(encoding="utf-8"))
    tenus = [s for s in souris["etapes"] if "souris" in s and s.get("duree_ms", 0) >= 900]
    assert {s["souris"] for s in tenus} == {"click", "right"}   # appui long des deux boutons (Click : 0,9 s)


def test_ecrans_jamais_ouverts_visites() -> None:
    ecrans = set()
    for path in (TESTS / "menu_scenarios").glob("*.json"):
        for s in json.loads(path.read_text(encoding="utf-8")).get("etapes", []):
            e = s.get("ecran")
            ecrans.update(e if isinstance(e, list) else [e] if e else [])
    assert {"history_ftp", "coach_other"} <= ecrans
