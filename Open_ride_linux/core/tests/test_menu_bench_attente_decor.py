"""Banc des menus : l'attente du décor du départ n'est pas comptée dans le délai d'une étape `journal` du core.

Bancs menus-medium rCM1 (#1301, 5/12) et rMENUS1224 (30/11) : sur le PC, le décor du départ de la démo n'est prêt
qu'environ 61 s après le lancement de l'engine ; la voie souris clique « Démarrer » plus tôt que les autres et
attendait encore 15 à 22 s le décor, au-delà des 15 à 20 s de l'étape « -> RUNNING ». Même passage : le scénario
`qualite` (high dans son en-tête) recevait la qualité imposée par `--qualite medium`."""

import argparse
import importlib.util
import re
import sys
import threading
import time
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
    """Journal du core : lignes horodatées, `wait_for` comme e2e_check.Proc (lignes ajoutées par un fil)."""

    def __init__(self, lines):
        self.lines = list(lines)
        self._cond = threading.Condition()

    def add(self, line):
        with self._cond:
            self.lines.append((mb.now(), line))
            self._cond.notify_all()

    def wait_for(self, pattern, timeout, after=0.0):
        rx = re.compile(pattern)
        deadline = mb.now() + timeout
        with self._cond:
            while True:
                for t, line in self.lines:
                    if t >= after and (m := rx.search(line)):
                        return t, m
                if mb.now() >= deadline:
                    return None
                self._cond.wait(0.02)


class FakeReport:
    def __init__(self):
        self.rows = []

    def check(self, ok, label, measure):
        self.rows.append((ok, label, measure))
        return ok is not False


class FakeRun:
    wait_core = mb.Run.wait_core

    def __init__(self, lines):
        self.core = FakeProc(lines)
        self.report = FakeReport()

    def slowdown(self):
        return 1.0


def test_ligne_trouvee_dans_le_delai_sans_info():
    run = FakeRun([(mb.now(), "core Séance : READY -> RUNNING")])
    assert run.wait_core("-> RUNNING", 0.2) is not None
    assert run.report.rows == []


def test_decor_encore_attendu_puis_depart():
    t = mb.now()
    run = FakeRun([(t, "core Départ au pédalage : attente du décor, du trainer puis de 1 s à 30 tr/min.")])

    def later():
        time.sleep(0.4)
        run.core.add("core Départ : étape decor -> pedalage (14.8 s)")
        time.sleep(0.1)
        run.core.add("core Séance : READY -> RUNNING")

    threading.Thread(target=later, daemon=True).start()
    got = run.wait_core("-> RUNNING", 0.2)
    assert got is not None
    assert run.report.rows and run.report.rows[0][0] is None
    assert "non comptée" in run.report.rows[0][1]


def test_decor_long_juste_fini_donne_un_second_delai():
    t = mb.now()
    run = FakeRun([(t, "core Départ au pédalage : attente du décor, du trainer puis de 1 s à 30 tr/min."),
                   (t, "core Départ : étape decor -> pedalage (14.8 s)")])

    def later():
        time.sleep(0.3)
        run.core.add("core Course : 11 adversaires, 5.0 km")

    threading.Thread(target=later, daemon=True).start()
    assert run.wait_core("Course : 11 adversaires", 0.2) is not None


def test_decor_court_ou_sans_depart_reste_un_echec():
    t = mb.now()
    run = FakeRun([(t, "core Départ : étape decor -> pedalage (0.0 s)")])
    assert run.wait_core("-> RUNNING", 0.1) is None
    assert run.report.rows == []
    run = FakeRun([])
    assert run.wait_core("-> RUNNING", 0.1) is None


def test_qualite_du_scenario_gardee_malgre_qualite_imposee():
    args = argparse.Namespace(qualite="medium")
    base = {**mb.BASE_CONFIG}
    imposed = {"render.quality": args.qualite}
    # même ordre que Run.prepare : la qualité de l'en-tête du scénario passe après `--qualite`
    src = (TESTS / "menu_bench.py").read_text(encoding="utf-8")
    assert '**imposed, **doc.get("config", {})}' in src
    doc = {"config": {"render.quality": "high"}}
    assert {**base, **imposed, **doc["config"]}["render.quality"] == "high"
    assert {**base, **imposed}["render.quality"] == "medium"
