"""Lot FIL1 : fil rouge de la séance libre (`fil_rouge.py`) et micro-défis communs (`micro_challenges.py`)."""

from __future__ import annotations

import random

import pytest

from openride_core import fil_rouge as F
from openride_core.fil_rouge import FilInput, FilRouge, Mission, Rival, terrain_ahead
from openride_core.micro_challenges import Challenge

FTP = 250.0
DT = 0.1
FLAT = lambda: (0.0, 0.0)   # noqa: E731
NOBODY = lambda: []         # noqa: E731


def ride(fil: FilRouge, seconds: float, *, power=150.0, cadence=88.0, v=8.0, s0=None, terrain=FLAT, rivals=NOBODY,
         ok=True) -> float:
    s = fil._s if s0 is None else s0
    for _ in range(int(round(seconds / DT))):
        s += v * DT
        fil.step(FilInput(DT, s, power, cadence, measures_ok=ok), terrain, rivals)
    fil._s = s
    return s


def new(seed=0) -> FilRouge:
    fil = FilRouge(FTP, seed=seed)
    fil._s = 0.0
    return fil


# --- micro-défis communs -----------------------------------------------------------------------------------------

def test_challenge_defaults_are_those_of_wtf():
    ch = Challenge("sprint", 375.0)
    verdicts = [ch.step(400.0, 90.0, DT) for _ in range(52)]
    assert verdicts.index(True) in (49, 50)            # 5 s au-dessus de la cible (arrondis des flottants)
    assert all(v is None for v in verdicts[:49])
    cap = Challenge("cap", 150.0)
    verdicts = [cap.step(200.0, 90.0, DT) for _ in range(32)]
    assert verdicts.index(False) in (29, 30)           # raté passé 3 s de dépassement
    assert all(v is None for v in verdicts[:29]) and verdicts[-1] is False   # verdict gardé


def test_challenge_close_judges_on_elapsed_time():
    ch = Challenge("cadence", 90.0, 180.0, tol=5.0, frac=0.6)
    for _ in range(100):                               # 10 s à 92 tr/min
        ch.step(150.0, 92.0, DT)
    assert ch.close() is True and ch.verdict is True
    bad = Challenge("cadence", 90.0, 180.0, tol=5.0, frac=0.6)
    for _ in range(100):
        bad.step(150.0, 70.0, DT)
    assert bad.close() is False


def test_unknown_challenge_refused():
    with pytest.raises(ValueError):
        Challenge("yoyo", 1.0)


# --- terrain devant -----------------------------------------------------------------------------------------------

def test_terrain_ahead_measures_climb_and_descent():
    climb = lambda x: 5.0 if x < 400 else 0.0         # noqa: E731
    assert terrain_ahead(climb, 0.0) == (400.0, 0.0)
    down = lambda x: -4.0                             # noqa: E731
    assert terrain_ahead(down, 0.0) == (0.0, F.LOOK_M)


# --- rythme et variété -----------------------------------------------------------------------------------------------

def test_first_mission_after_one_minute_then_every_two_to_three():
    fil = new()
    ride(fil, F.FIRST_S - 1)
    assert fil.mission is None and fil.frame(0.0)["next_s"] == 1
    ride(fil, 1.5)
    assert fil.mission is not None and fil.mission.n == 1
    starts = []
    for _ in range(3000):                              # 5 min à 0,1 s
        before = fil.mission
        ride(fil, DT)
        if fil.mission is not None and fil.mission is not before:
            starts.append(fil.clock)
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert gaps and all(F.PERIOD_S[0] - 0.2 <= g <= F.PERIOD_S[1] + 0.2 for g in gaps), gaps


def test_never_twice_the_same_and_whole_bag_before_repeat():
    fil = new(seed=3)
    kinds = []
    for _ in range(40):
        fil.mission = None
        fil.next_at = fil.clock
        ride(fil, DT)
        kinds.append(fil.mission.kind)
        fil._finish(True)
    assert all(a != b for a, b in zip(kinds, kinds[1:]))
    flat = [k for k in F.KINDS if k not in F.TERRAIN_KINDS]
    assert set(kinds[:len(flat)]) == set(flat)         # sans terrain ni bot : toutes les missions du plat d'abord


def test_terrain_and_rival_come_first_when_there():
    fil = new()
    fil.next_at = 0.0
    climb = lambda: (400.0, 0.0)                       # noqa: E731
    ride(fil, DT, terrain=climb)
    assert fil.mission.kind == "climb" and fil.mission.dist_m == 400.0
    fil._finish(True)
    fil.next_at = fil.clock
    ride(fil, DT, rivals=lambda: [Rival("b1", fil._s + 80.0)])
    assert fil.mission.kind == "chase" and fil.frame(fil._s)["mission"]["rival"] == "b1"


# --- missions ------------------------------------------------------------------------------------------------------

def test_cadence_mission_is_judged_over_500_m():
    m = Mission(1, "cadence", 0.0, FTP, cadence=95.0)
    s, verdict = 0.0, None
    while verdict is None:
        s += 8.0 * DT
        verdict = m.step(FilInput(DT, s, 150.0, 93.0), None)
    assert verdict is True and 500.0 <= s < 501.0
    frame = m.frame(s)
    assert frame["kind"] == "cadence" and frame["target"] == 95 and frame["left_m"] == 0


def test_sprint_is_dosed_below_wtf():
    m = Mission(1, "sprint", 0.0, FTP)
    assert m.target == 325.0                           # 130 % de la FTP (WTF : 150 %)
    verdicts = [m.step(FilInput(DT, i * 0.8, 330.0, 100.0), None) for i in range(60)]
    assert True in verdicts


def test_descent_cap_and_climb_average():
    d = Mission(1, "descent", 0.0, FTP, dist_m=300.0)
    assert d.target == 125.0
    s, verdict = 0.0, None
    while verdict is None:
        s += 12.0 * DT
        verdict = d.step(FilInput(DT, s, 100.0, 80.0), None)
    assert verdict is True                             # resté sous 125 W jusqu'au bas
    c = Mission(2, "climb", 0.0, FTP, dist_m=200.0)
    s, verdict = 0.0, None
    while verdict is None:
        s += 4.0 * DT
        verdict = c.step(FilInput(DT, s, 190.0, 80.0), None)
    assert verdict is False                            # 190 W < 80 % de 250 W


def test_chase_won_when_passed_lost_when_too_slow_or_gone():
    rival = Rival("b1", 50.0)
    m = Mission(1, "chase", 0.0, FTP, rival=rival)
    assert m.step(FilInput(DT, 30.0, 300.0, 90.0), 60.0) is None
    assert m.progress(30.0) == pytest.approx(0.4)
    assert m.step(FilInput(DT, 61.0, 300.0, 90.0), 60.0) is True
    slow = Mission(2, "chase", 0.0, FTP, rival=rival)
    verdicts = [slow.step(FilInput(DT, 0.0, 100.0, 80.0), 50.0) for _ in range(int(F.CHASE_S / DT) + 1)]
    assert verdicts[-1] is False
    gone = Mission(3, "chase", 0.0, FTP, rival=rival)
    assert gone.step(FilInput(DT, 1.0, 200.0, 90.0), None) is False


# --- compte, coupures, ERG, bilan -------------------------------------------------------------------------------------

def test_dropouts_do_not_count_and_erg_cancels():
    fil = new()
    ride(fil, 120, ok=False)                           # coupure : l'horloge du fil rouge ne court pas
    assert fil.clock == 0.0 and fil.mission is None
    ride(fil, F.FIRST_S + 1)
    assert fil.mission is not None
    fil.suspend()                                      # ERG : annulée, pas comptée
    assert fil.mission is None and fil.done == 0 and fil.last is None
    lines = fil.take_journal()
    assert lines and lines[-1]["ok"] is None and lines[-1]["kind"] == "fil_rouge"
    assert fil.frame(0.0)["next_s"] == int(F.REST_S)


def test_summary_and_frame_counts():
    fil = new(seed=1)
    for verdict in (True, False, True):
        fil.mission = None
        fil.next_at = fil.clock
        ride(fil, DT)
        fil._finish(verdict)
    summary = fil.summary()
    assert summary["ok"] == 2 and summary["of"] == 3 and [m["ok"] for m in summary["missions"]] == [True, False, True]
    frame = fil.frame(0.0)
    assert frame["mission"] is None and frame["ok"] == 2 and frame["of"] == 3 and frame["last"]["ok"] is True
    assert len(fil.take_journal()) == 3 and fil.take_journal() == []


def test_seeded_runs_are_reproducible():
    a, b = new(seed=7), new(seed=7)
    for fil in (a, b):
        ride(fil, 600, power=random.Random(1).choice((140.0, 260.0)))
    assert a.summary() == b.summary() and a.count == b.count
