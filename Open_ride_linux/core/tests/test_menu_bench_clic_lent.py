"""Banc des menus : attente du clic à la souris allongée sur un rendu lent (lot PB7, 28 novembre).

« choisir demo » (erg_libre, persistance) et « choisir erg » (ni4_menus) échouaient à la souris sur des runners
lents : l'écran attendu arrivait, mais la ligne « Souris : clic sur … » venait après les 10 s fixes, seules attentes
du banc à ne pas suivre `slowdown()`."""

import importlib.util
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


class FakeRun:
    choose = mb.Run.choose
    garde_bilan = mb.Run.garde_bilan
    _mouse_click = mb.Run._mouse_click

    def __init__(self, slow):
        self.slow = slow
        self.voie = "souris"
        self.engine = object()
        self.waits = []
        self.sent = []
        self.last = {}   # hors du bilan : pas de garde (fil du 3 décembre)

    def slowdown(self):
        return self.slow

    def state(self, timeout=10.0):
        return {"rows": [{"id": "demo"}], "items": [{"id": "demo", "enabled": True}]}

    def _send(self, msg):
        self.sent.append(msg)

    def send_gesture(self, msg):   # accusé et renvoi (lot TI2) : testés dans test_tests_instables.py
        self._send(msg)

    def wait_engine(self, pattern, delay, after):
        self.waits.append(delay)
        return (0.0, None)


def test_clic_souris_attend_selon_le_rendu():
    for slow in (1.0, 10.0):
        run = FakeRun(slow)
        assert run.choose("demo")
        assert run.sent[0]["kind"] == "click"
        assert run.waits == [mb.CLICK_WAIT_S * slow]


def test_aucune_attente_de_souris_en_dur():
    src = (TESTS / "menu_bench.py").read_text("utf-8")
    assert 'mouse hidden", 10.0' not in src and 're.escape(item) + r"$", 10.0' not in src
    assert 'mouse (done|hidden)", 10.0' not in src
