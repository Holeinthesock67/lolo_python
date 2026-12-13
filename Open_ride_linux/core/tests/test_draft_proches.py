"""Lot PF2 : le tri par distance de `draft._near_runners` ne change aucun placement (audit du 12/12).

Référence : `update_lanes` avec tous les autres coureurs donnés à chaque règle, comme avant le lot."""

from __future__ import annotations

import copy
import random

import pytest

from openride_core import draft
from openride_core.draft import BIKE_LENGTH_M, Lane, RIDER_WIDTH_M


def _all_others(runners, length_m, is_loop):
    return [[r for j, r in enumerate(runners) if j != i] for i in range(len(runners))]


def _field(rng: random.Random, n: int, spread_m: float, length_m: float) -> list[list]:
    """Coureurs, véhicules larges et coureurs rangés, serrés ou étalés ; vitesses de 0 à 25 m/s."""
    out = []
    for k in range(n):
        kind = rng.random()
        if kind < 0.15:    # véhicule de la circulation
            lane = Lane(rng.uniform(-0.5, 1.5), 0.6, half_width=rng.uniform(0.8, 1.3), length=rng.uniform(4.0, 12.0))
        elif kind < 0.25:  # coureur au placement coupé (rangé)
            lane = Lane(rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5), auto=False)
        else:
            lane = Lane(rng.uniform(-1.5, 1.5), rng.choice([-0.9, 0.0, 0.9]), follow=rng.random() < 0.8)
        lane.rank = k
        out.append([rng.uniform(0.0, spread_m) % length_m, rng.uniform(0.0, 25.0), lane])
    return out


def _state(field: list[list]) -> list[tuple]:
    return [(s, v, l.m, l.rate, l.target, l.passing, l.blocked) for s, v, l in field]


@pytest.mark.parametrize("seed", range(40))
def test_placement_identique_avec_et_sans_tri(seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
    rng = random.Random(seed)
    length = rng.choice([400.0, 2000.0, 16000.0])
    is_loop = rng.random() < 0.7
    spread = rng.choice([8.0, 40.0, 300.0, length])
    a = _field(rng, rng.randint(2, 24), spread, length)
    b = copy.deepcopy(a)
    wind = (lambda s: (2.0, 4.0)) if rng.random() < 0.3 else None
    half = (lambda s: 1.6) if rng.random() < 0.2 else None
    dt = 0.02
    for step in range(600):
        draft.update_lanes([tuple(r) for r in a], dt, length, is_loop, wind, half)
        with monkeypatch.context() as m:
            m.setattr(draft, "_near_runners", _all_others)
            draft.update_lanes([tuple(r) for r in b], dt, length, is_loop, wind, half)
        assert _state(a) == _state(b), f"graine {seed}, pas {step}"
        for field in (a, b):
            for r in field:   # même avance des deux côtés ; un enfermé roule à la vitesse de celui devant
                if r[2].blocked is not None:
                    r[1] = min(r[1], max(r[2].blocked[1], 0.0))
                r[0] = (r[0] + r[1] * dt) % length if is_loop else r[0] + r[1] * dt
        if step % 97 == 0:    # à-coups de vitesse : rapprochements rapides, dépassements
            k = rng.randrange(len(a))
            a[k][1] = b[k][1] = rng.uniform(0.0, 30.0)


def test_tri_ecarte_les_coureurs_loin() -> None:
    near = Lane(0.0, 0.0)
    far = Lane(0.0, 0.0)
    me = Lane(0.0, 0.0)
    runners = [(100.0, 10.0, me), (105.0, 10.0, near), (5000.0, 10.0, far)]
    kept = draft._near_runners(runners, 16000.0, True)
    assert [r[2] for r in kept[0]] == [near]
    assert kept[2] == []
    assert BIKE_LENGTH_M > 0 and RIDER_WIDTH_M > 0
