"""Lot BR6 : attaque avant l'arche du Dernier survivant (essai du 5 décembre 2026).

Constat de l'essai (« les bots attaquent pas, réserve à fond ») : 0 attaque, 0 réponse, réserve presque intacte.
Les attaques ne partaient qu'en montée ou au dernier kilomètre d'un sprint, et un bot à plus de 5 s du dernier
(« à l'abri ») se taisait jusqu'au bout. Désormais, chaque bot a une occasion d'attaquer avant chaque arche
(toujours s'il est menacé), avec une puissance dosée pour dépenser sa part de la réserve.
"""

from __future__ import annotations

import pytest

from openride_core import bot_tactics as bt
from openride_core.bots import SURVIVAL_SAFE_CP, ProfileBot
from openride_core.rogue.wbal import WbalState

from test_survivor_session import env  # noqa: F401  (fixture partagée)

DT = 0.05


def bot(profile: str = "rouleur") -> ProfileBot:
    b = ProfileBot(profile, bot_id="bot1")
    b.set_scale(1.0)
    bt.start_race([b], 1, "survivor")
    b.t = 60.0                      # après la mise en route
    b.physics.v = 10.0
    return b


@pytest.fixture
def always(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tous les tempéraments attaquent à chaque arche (le tirage n'est pas le sujet de ces tests)."""
    monkeypatch.setattr(bt, "ARCH_ATTACK_CHANCE", {k: 1.0 for k in bt.ARCH_ATTACK_CHANCE})


def test_safe_bot_attacks_on_the_approach_of_the_arch(always) -> None:
    b = bot()
    b.survival = (1500.0, False, True, 300.0, 0, 4)          # loin de l'arche : économie
    assert b.mode_speaks()
    b.step(DT)
    assert b.tactics.attacks == 0 and b.power_w <= SURVIVAL_SAFE_CP * b.cp_w + 1e-6
    b.survival = (590.0, False, True, 300.0, 0, 4)           # passé le point tiré (entre 1 200 et 600 m)
    assert not b.mode_speaks()
    b.step(DT)
    assert b.tactics.attacks == 1 and b.move() == "attack"
    lo, hi = bt.ARCH_ATTACK_FACTOR
    assert lo * b.cp_w - 1e-6 <= b.power_w <= hi * b.cp_w + 1e-6
    b.survival = (299.0, False, True, 300.0, 0, 4)           # début du sprint de survie : l'attaque s'arrête
    b.step(DT)
    assert b.move() is None and b.power_w <= SURVIVAL_SAFE_CP * b.cp_w + 1e-6


def test_one_attack_per_arch_and_a_new_one_at_the_next(always) -> None:
    b = bot()
    for d in (590.0, 500.0, 400.0):
        b.survival = (d, False, False, 300.0, 0, 4)
        b.step(DT)
    assert b.tactics.attacks == 1
    b.tactics._end_attack()
    b.survival = (450.0, False, False, 300.0, 0, 4)
    b.step(DT)
    assert b.tactics.attacks == 1                            # même arche : pas de deuxième attaque
    b.survival = (590.0, False, False, 300.0, 1, 3)
    b.step(DT)
    assert b.tactics.attacks == 2


def test_threatened_bot_always_attacks_but_not_on_an_empty_reserve() -> None:
    b = bot()                                                # tempérament réel, chance de 1 quand menacé
    b.survival = (590.0, True, False, 300.0, 0, 4)
    b.step(DT)
    assert b.tactics.attacks == 1
    tired = bot()
    tired.wbal = WbalState(w_bal_j=0.25 * tired.w_prime_j)   # sous 30 % : pas d'attaque d'arche
    tired.survival = (590.0, True, False, 300.0, 0, 4)
    tired.step(DT)
    assert tired.tactics.attacks == 0


def test_share_of_the_reserve_and_everything_at_the_last_arch(always) -> None:
    b = bot()
    b.survival = (590.0, False, False, 300.0, 0, 4)
    b.step(DT)
    assert b.tactics.attack_floor == pytest.approx(100.0 - 90.0 / 4, abs=0.5)   # un quart de ce qui dépasse 10 %
    last = bot()
    last.survival = (590.0, False, False, 300.0, 3, 1)
    last.step(DT)
    assert last.tactics.attack_floor == pytest.approx(bt.ATTACK_STOP_RESERVE_PCT)
    assert last.power_w >= b.power_w - 1e-6                 # plus de réserve à dépenser : plus fort


def test_attack_stops_at_its_share_of_the_reserve(always) -> None:
    b = bot()
    b.survival = (1190.0, False, False, 250.0, 0, 4)
    b.tactics._triggers[("arche", 0)] = 1190.0
    b.step(DT)
    floor = b.tactics.attack_floor
    for _ in range(int(400 / DT)):
        b.step(DT)
        if b.move() is None:
            break
    assert b.move() is None and b.wbal_pct >= floor - 1.0


def test_no_arch_attack_at_the_start_nor_without_arch_index(always) -> None:
    b = bot()
    b.t = 5.0                                                # mise en route : première arche dès 1 km
    b.survival = (590.0, False, False, 300.0, 0, 4)
    b.step(DT)
    assert b.tactics.attacks == 0
    track = bot()
    track.survival = (590.0, False, True, 300.0)            # consigne du vélodrome : pas d'index d'arche
    assert track.mode_speaks() and not track.tactics.arch_window(track.survival)


def test_arch_window_off_when_the_mode_has_no_attacks() -> None:
    b = ProfileBot("rouleur", bot_id="bot1")
    b.set_scale(1.0)
    bt.start_race([b], 1, "track_full")                     # élimination du vélodrome : pas d'attaque
    assert not b.tactics.arch_window((590.0, False, False, 300.0, 0, 4))


def test_strong_rider_bots_attack_at_every_arch_and_spend_their_reserve(env) -> None:
    """La course de l'essai du 5 décembre : cycliste bien plus fort que des bots en endurance. Avant : 0 ou 1
    attaque, réserve des bots entre 50 et 85 % au bout de 20 min ; maintenant une attaque par arche au moins."""
    make, run = env[0], env[1]
    s, _, errors = make(7610, power_w=250.0, opponents=4, spacing_km=1, objective="endurance")
    s.bot_tactics_seed = 1
    s._on_command("start", {"mode": "survivor"}, 2)
    assert not errors
    bots, surv = list(s.bots), s.survivor
    run(s, 1200.0)
    assert sum(b.tactics.attacks for b in bots) >= len(surv.arches)
    assert sum(b.wbal_pct for b in bots) / len(bots) < 50.0
    assert surv.winner is not None
