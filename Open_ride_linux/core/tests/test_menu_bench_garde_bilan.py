"""Banc des menus : geste ignoré par la garde du bilan (« Fin de séance ») rejoué après elle (fil du 3 décembre :
`sessions` à la souris resté sur le bilan, le clic sur « Menu principal » tombé dans les 1,5 s de la garde)."""

import importlib.util
import re
import sys
import time
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"
MENU_FLOW = TESTS.parent / "scripts" / "menu_flow.gd"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, TESTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mb = _load("menu_bench")


class FakeEngine:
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


class FakeReport:
    def __init__(self):
        self.checks = []

    def check(self, ok, label, measure):
        self.checks.append((ok, label, measure))
        return ok


class FakeRun:
    garde_bilan = mb.Run.garde_bilan

    def __init__(self, screen):
        self.engine = FakeEngine()
        self.report = FakeReport()
        self.last = {"screen": screen}
        self.voie = "souris"

    def state(self):
        return self.last


def test_replays_once_after_guard(monkeypatch) -> None:
    monkeypatch.setattr(mb, "GARDE_BILAN_S", 0.01)
    run = FakeRun("summary")
    played = []

    def play():
        played.append(1)
        if len(played) == 1:
            run.engine.add("Souris : clic sur new_session")
            run.engine.add("Bilan : appui A_LONG ignoré (garde de 1.5 s après la fin de séance)")
        return True

    assert run.garde_bilan("clic", play)
    assert len(played) == 2
    assert run.report.checks and run.report.checks[0][0] is None   # INFO, pas un échec


def test_no_replay_without_guard_line() -> None:
    run = FakeRun("summary")
    played = []
    assert run.garde_bilan("clic", lambda: played.append(1) or True)
    assert played == [1] and not run.report.checks


def test_other_screens_untouched() -> None:
    run = FakeRun("home")
    run.engine.add("Bilan : appui A_LONG ignoré (garde de 1.5 s après la fin de séance)")
    played = []
    t0 = time.monotonic()
    assert run.garde_bilan("clic", lambda: played.append(1) or True)
    assert played == [1] and time.monotonic() - t0 < 0.2


def test_engine_line_matches_bench_pattern() -> None:
    """La ligne écrite par menu_flow.gd est celle que le banc cherche."""
    src = MENU_FLOW.read_text(encoding="utf-8")
    m = re.search(r'print\("(Bilan : appui %s ignoré[^"]*)"', src)
    assert m, "ligne de la garde du bilan absente de menu_flow.gd"
    assert re.search(mb.GARDE_BILAN, m.group(1).replace("%s", "A_LONG"))
    assert mb.GARDE_BILAN_S > float(re.search(r"SUMMARY_GUARD_S := ([0-9.]+)", src).group(1))


class _Proc:
    def poll(self):
        return None


class FakeStateRun(FakeRun):
    """Engine qui perd la première demande d'état (gel du fil principal) et sert la suivante."""
    state = mb.Run.state

    def __init__(self, perdues):
        super().__init__("league")
        self.engine.p = _Proc()
        self._req = 0
        self.perdues = perdues
        self.silent_s = 0.0
        self.demandes = 0

    def _send(self, msg):
        self.demandes += 1
        if self.demandes > self.perdues:
            self.engine.add('[test] menu_state {"screen":"league","focus_id":"league_palmares","req":"%s"}' % msg["req"])

    def wait_engine(self, pattern, delay, after):
        return self.engine.wait_for(pattern, 0.05, after)


def test_state_redemande_une_fois() -> None:
    run = FakeStateRun(perdues=1)
    assert run.state()["focus_id"] == "league_palmares" and run.demandes == 2
    assert run.report.checks and run.report.checks[0][0] is None


def test_state_pas_plus_de_deux_demandes() -> None:
    run = FakeStateRun(perdues=5)
    assert run.state() == {} and run.demandes == 2
    assert FakeStateRun(perdues=1).state(timeout=1.0) == {}   # attente courte : pas de seconde demande
