"""Banc des menus : une vérification du journal du core qui suit un départ attend d'abord la fin du décor du départ
(lot DB-PC, 5 décembre : banc complet du PC, 9 passages souris en échec sur « -> RUNNING » en 20 s, « Course :
11 adversaires » en 15 s, « Mode WTF » en 10 s, alors que le décor du départ tenait 15 à 24 s)."""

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


class FakeCore:
    def __init__(self):
        self.lines = []

    def add(self, line):
        self.lines.append((time.monotonic(), line))

    def wait_for(self, pattern, timeout, after=0.0):
        rx = re.compile(pattern)
        deadline = time.monotonic() + timeout
        while True:
            for t, line in list(self.lines):
                if t >= after and (m := rx.search(line)):
                    return t, m
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.01)

    def matching(self, pattern):
        rx = re.compile(pattern)
        return [(t, m) for t, line in list(self.lines) if (m := rx.search(line))]


class FakeRun:
    wait_departure_decor = mb.Run.wait_departure_decor

    def __init__(self):
        self.core = FakeCore()

    def slowdown(self):
        return 1.0


def test_sans_depart_en_cours_aucune_attente():
    run = FakeRun()
    assert run.wait_departure_decor() == 0.0
    run.core.add("Départ au pédalage : attente du décor, du trainer puis de 1 s à 30 tr/min.")
    run.core.add("Départ : étape decor -> pedalage (15.3 s)")
    assert run.wait_departure_decor() == 0.0


def test_attend_la_fin_du_decor_hors_delai_de_l_etape():
    run = FakeRun()
    run.core.add("Départ au pédalage : attente du décor, du trainer puis de 1 s à 30 tr/min.")

    def plus_tard():
        time.sleep(0.3)
        run.core.add("Départ : étape decor -> pedalage (0.3 s)")
        run.core.add("Séance : READY -> RUNNING")

    threading.Thread(target=plus_tard, daemon=True).start()
    attendu = run.wait_departure_decor()
    assert attendu >= 0.25
    assert run.core.wait_for("-> RUNNING", 0.5) is not None   # le délai de l'étape commence après le décor


def test_attente_bornee(monkeypatch):
    monkeypatch.setattr(mb, "DECOR_DEPART_S", 0.2)
    run = FakeRun()
    run.core.add("Départ au pédalage : attente du décor, du trainer puis de 1 s à 30 tr/min.")
    assert 0.15 <= run.wait_departure_decor() < 1.0
