"""Plausibilité chiffrée de l'abri et des watts économisés (audit du drafting du 12 décembre).

Cycliste de référence fictif : 84 kg, CdA 0,32, Crr 0,004, rendement 0,97, FTP fictive 250 W, niveau de la mer.
Chaque test pose un chiffre qu'un humain peut refaire à la main : bornes physiques, équivalence avec la
puissance qu'il faudrait seul, pente ressentie, cohérence du journal, du HUD et du bilan.
"""

import pytest
from openride_core import draft as d
from openride_core import traffic as tr
from openride_core.bots import ConstantPowerBot
from openride_core.config import Config
from openride_core.physics import PhysicsParams, draft_saving_w, resistive_force, steady_speed
from openride_core.tools.session_summary import DRAFT_MIN, Session, compute_summary
from openride_core.wind import draft_grade_offset_pct, grade_offset_pct

from test_draft import FlatRoute, flat_params, make_session, run

P = PhysicsParams()   # 84 kg, CdA 0,32, η 0,97


def solo_power_w(v: float, grade: float = 0.0, alpha: float = 0.0, p: PhysicsParams = P) -> float:
    """Puissance aux pédales pour tenir `v` (m/s), 0 si la gravité suffit."""
    return max(resistive_force(v, grade, 0.0, p, alpha) * v, 0.0) / p.efficiency


def drafted_speed(power_w: float, alpha: float) -> float:
    lo, hi = 0.0, 40.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if solo_power_w(mid, 0.0, alpha) < power_w:
            lo = mid
        else:
            hi = mid
    return lo


@pytest.mark.parametrize("kmh", [20.0, 40.0, 70.0])
@pytest.mark.parametrize("grade", [-8.0, -6.0, 0.0, 8.0])
@pytest.mark.parametrize("alpha", [0.2, 0.4, 0.6])
def test_saving_never_exceeds_the_power_needed_alone(kmh, grade, alpha):
    """Test 1 : jamais plus de watts économisés que de watts nécessaires sans abri (−6 %, 70 km/h, camion 0,60 :
    865 W affichés avant l'audit pour 562 W nécessaires)."""
    v = kmh / 3.6
    assert 0.0 <= draft_saving_w(v, 0.0, P, alpha, grade) <= solo_power_w(v, grade) + 1e-9


def test_descent_behind_a_truck_is_bounded():
    v = 70.0 / 3.6
    assert solo_power_w(v, -6.0) == pytest.approx(562.0, abs=3.0)
    assert draft_saving_w(v, 0.0, P, 0.60, -6.0) == pytest.approx(solo_power_w(v, -6.0), abs=0.5)
    assert draft_saving_w(70.0 / 3.6, 0.0, P, 0.60, -12.0) == 0.0   # la gravité fait tout : rien d'économisé


def test_saving_equals_extra_power_alone_at_250_w():
    """Test 2 : 250 W sur le plat, roue dans la roue (0,40) : 36,8 km/h seul, 43,2 km/h abrité ; les watts
    économisés sont ce qu'il faudrait pédaler de plus seul à cette vitesse (≈ 140 W)."""
    assert steady_speed(250.0, 0.0, P) * 3.6 == pytest.approx(36.8, abs=0.2)
    v = drafted_speed(250.0, 0.40)
    assert v * 3.6 == pytest.approx(43.2, abs=0.2)
    saved = draft_saving_w(v, 0.0, P, 0.40)
    assert saved == pytest.approx(solo_power_w(v) - 250.0, abs=1.0)
    assert saved == pytest.approx(140.0, abs=3.0)
    # ordre de grandeur publié : 30 à 40 % de puissance en moins roue dans la roue
    assert 0.30 <= saved / solo_power_w(v) <= 0.40


@pytest.mark.parametrize("kmh, alpha", [(40.0, 0.40), (50.0, 0.55)])
def test_felt_grade_matches_saved_watts(kmh, alpha):
    """Test 3 : la pente ressentie (feel = grade, sans vent) × m·g·v / 100 = −watts économisés à la roue."""
    v = kmh / 3.6
    offset = grade_offset_pct(v, 0.0, alpha, 0.0, P, 10.0)
    wheel_w = draft_saving_w(v, 0.0, P, alpha) * P.efficiency
    assert -offset * P.mass_kg * 9.80665 * v / 100.0 == pytest.approx(wheel_w, abs=1.0)
    assert grade_offset_pct(40 / 3.6, 0.0, 0.40, 0.0, P, 10.0) == pytest.approx(-1.17, abs=0.02)


def test_ftms_felt_draft_follows_apparent_wind():
    """Ressenti ftms : le trainer applique le vent, l'abri seul passe en pente, au vent apparent (6 m/s de face à
    40 km/h, 0,40 : −2,8 %, et non −1,2 % comme sans vent)."""
    v = 40.0 / 3.6
    assert draft_grade_offset_pct(v, 0.0, 0.40, 0.0, P, 10.0) == pytest.approx(-1.17, abs=0.02)
    assert draft_grade_offset_pct(v, 6.0, 0.40, 0.0, P, 10.0) == pytest.approx(-2.78, abs=0.03)
    assert draft_grade_offset_pct(v, 0.0, 0.0, 0.0, P, 10.0) == 0.0


def test_one_hour_in_the_wheel_energy():
    """Test 8 : 1 h à 250 W roue dans la roue (0,40) : ≈ 504 kJ économisés (140 W × 3 600 s)."""
    v = drafted_speed(250.0, 0.40)
    assert draft_saving_w(v, 0.0, P, 0.40) * 3600.0 / 1000.0 == pytest.approx(504.0, rel=0.02)


def test_combined_caps():
    """Test 6 : dix bots devant, Aspiration + : jamais plus de 0,55 ; camion collé + aspiration : 0,60 au plus."""
    bots = [type("B", (), {"s": 100.0 + 2.0 * i, "id": f"b{i}", "kind": "constant", "lane_m": 1.2 + 0.3 * (i % 3),
                           "v": 12.0})() for i in range(10)]
    from openride_core.powerups import DRAFT_PLUS_CAP, DRAFT_PLUS_REACH_M, DraftBoost

    alpha, _ = d.best_draft(100.0 - d.BIKE_LENGTH_M - 0.3, bots, lane_m=1.2)
    assert 0.40 <= alpha <= d.ALPHA_GROUP_CAP
    boosted, _ = d.best_draft(100.0 - d.BIKE_LENGTH_M - 0.3, bots, lane_m=1.2,
                              boost=DraftBoost(2.0, DRAFT_PLUS_CAP, DRAFT_PLUS_REACH_M))
    assert boosted <= 0.55 + 1e-9
    assert tr.vehicle_coefficient("truck", 0.0) <= tr.VEHICLE_ALPHA_CAP


def test_single_shelter_threshold():
    """Test 5 : un seul seuil « à l'abri » (5 % du plafond de groupe) pour draft_w et le bilan ; le HUD l'a recopié
    (`wind_view_model.gd`, DRAFT_MIN, test engine)."""
    assert d.SHELTER_MIN == pytest.approx(0.05 * d.ALPHA_GROUP_CAP)
    assert d.SAVED_W_MIN_DRAFT == DRAFT_MIN == d.SHELTER_MIN


def _records(s):
    return [ln for ln in s._rec.lines if ln.get("kind") == "record"]


def test_journal_draft_is_the_physics_draft_with_suction(tmp_path, monkeypatch):
    """Test 4 : sans bot, un véhicule qui aspire (abri des véhicules coupé) : le journal porte le même abri que
    la physique et que `draft_w`, et le bilan compte ces secondes et ces kJ ensemble."""
    from test_traffic import tractor_session

    s, v = tractor_session(tmp_path, monkeypatch, 6420, vehicle_draft="off")
    s.traffic.vehicles.remove(v)
    monkeypatch.setattr(tr, "pass_suction", lambda *a, **k: 0.20)
    run(s, 6.0)
    frame = s.state.to_dict()
    assert frame["draft"] == pytest.approx(0.20, abs=1e-3) and frame["draft_w"] > 0
    recs = _records(s)
    sheltered = [r for r in recs if r.get("draft_w")]
    assert sheltered and all(r["draft"] == pytest.approx(0.20, abs=1e-3) for r in sheltered)
    summary = compute_summary(Session(recs, [], "jsonl"), 250.0)
    counted = [r for r in recs if r["draft"] >= d.SHELTER_MIN and r["speed"] >= d.SHELTER_MIN_SPEED_MPS]
    assert summary["draft_time_s"] == len(counted)
    assert summary["draft_kj"] == pytest.approx(sum(r["draft_w"] for r in counted) / 1000.0, abs=0.05)


def test_no_wheel_time_when_stopped():
    """Test 7 : 30 s arrêté derrière un bot (abri 0,40, 0 km/h) : ni temps dans la roue ni énergie."""
    recs = [{"kind": "record", "t": float(i), "ts": 1.0e9 + i, "distance": 0.0, "speed": 0.0, "power": 0,
             "cadence": 0, "draft": 0.40, "draft_w": 0} for i in range(30)]
    summary = compute_summary(Session(recs, [], "jsonl"), 250.0)
    assert summary["draft_time_s"] == 0 and summary["draft_kj"] == 0.0


def test_session_saving_in_the_wheel_is_plausible(tmp_path, monkeypatch):
    """Séance : dans la roue d'un bot, `draft_w` = la formule du pas, et jamais plus que la puissance qu'il
    faudrait seul à cette vitesse."""
    cfg = Config()
    leader = ConstantPowerBot(250.0, bot_id="b1", params=flat_params(cfg), s=d.BIKE_LENGTH_M + 0.4, v=9.0)
    s, _ = make_session(tmp_path, monkeypatch, 6424, 200.0, [leader])
    s.route = FlatRoute()
    s.physics.v = 9.0
    s._on_command("start", {}, 2)
    run(s, 30.0)
    frame = s.state.to_dict()
    assert frame["draft"] == pytest.approx(s._draft_used, abs=1e-3)
    p = s.physics.p
    alone = max(resistive_force(s.physics.v, 0.0, 0.0, p) * s.physics.v, 0.0) / p.efficiency
    assert 20 < frame["draft_w"] <= alone
