"""Classique de la ligue d'hiver (série CH, lot CH5) : date choisie (`league_classic`), course de 1 h 30 en mode
Course contre les 11 rivaux à partir de cette date, points × 1,5 en plus des 6 meilleures manches, encart du
bilan, « Prochaine course » de la séance conseillée, refus."""

import json
from datetime import timedelta

import pytest

from openride_core import coach, league

from test_grandprix_session import env, validator  # noqa: F401  (fixture partagée)

MON = league.date(2026, 11, 23)


@pytest.fixture
def short_classic(monkeypatch):
    monkeypatch.setattr(league, "CLASSIC_TARGET_S", 120.0)   # une classique d'un tour sur l'anneau de 1,5 km


def _status(sent):
    return [m for m in sent if m.get("type") == "league"][-1]


def _saturday(s, tmp_path, weeks=0):
    start = league.load(tmp_path / "ligue.json").start
    day = start + timedelta(weeks=weeks, days=5)
    s._league_today = lambda: day
    return day


# --- module pur --------------------------------------------------------------------------------------------

def test_classic_status_and_date_removed():
    s = league.new_season(MON, seed=3)
    st = league.classic_status(s, MON)
    assert st == {"day": None, "from": "2026-11-28", "open": False, "done": False, "place": None, "points": None}
    s.choose_classic(league.date(2026, 12, 13), MON)
    assert league.classic_status(s, MON)["day"] == "2026-12-13"
    assert not s.classic_open(league.date(2026, 12, 12)) and s.classic_open(league.date(2026, 12, 13))
    s.choose_classic(None, MON)   # date retirée : plus simulée en fin de saison
    assert s.classic_day is None
    s.advance(MON + timedelta(weeks=9))
    assert s.closed == "fin" and s.classic is None


def test_classic_counts_one_and_a_half_on_top_of_best_six():
    s = league.new_season(MON, seed=4)
    day = league.date(2026, 11, 29)
    s.choose_classic(day, MON)
    places = {k: n for n, k in enumerate([league.ME] + [r.key for r in s.rivals], 1)}
    before = s.standings()
    s.record_classic(places, day)
    line = league.round_summary(s, league.CLASSIC_INDEX, before, easy=False)
    assert line["classic"] is True and line["title"] == "Classique de la ligue"
    assert line["place"] == 1 and line["points"] == 25 and line["classic_points"] == 37.5
    assert line["round"] == 1 and line["general_after"] == 1
    st = league.classic_status(s, day)
    assert st["done"] and st["place"] == 1 and st["points"] == 37.5 and st["from"] is None
    with pytest.raises(league.LeagueError):
        s.record_classic(places, day)   # une seule tentative
    with pytest.raises(league.LeagueError):
        s.choose_classic(league.date(2026, 12, 5), day)


def test_classic_laps_reach_an_hour_and_a_half():
    speed = 9.0   # 32 km/h
    assert league.laps_for(1500.0, speed) == 10   # manche : bornée à 10 tours
    laps = league.laps_for(1500.0, speed, league.CLASSIC_TARGET_S, league.CLASSIC_LAPS)
    assert laps == 32 and laps * 1500.0 / speed == pytest.approx(league.CLASSIC_TARGET_S, rel=0.05)


def test_status_with_classic_and_history_fits_the_datagram(tmp_path):
    from openride_core.ipc_budget import encode

    path = tmp_path / league.FILE_NAME
    for n in range(1, 12):
        s = league.new_season(MON, seed=n)
        s.number = n
        s.closed = "fin"
        league.save(league.archive_path(path, n), s)
    s = league.new_season(MON, seed=1)
    s.choose_classic(league.date(2026, 12, 20), MON)
    msg = league.status(s, MON, 3, past=league.history(path, s))
    assert len(msg["history"]) == league.HISTORY_MAX and msg["season"]["classic"]["day"] == "2026-12-20"
    validator("league").validate(msg)
    assert len(encode(msg)) <= 4096, len(encode(msg))


# --- séance ------------------------------------------------------------------------------------------------

def test_choose_date_then_race_the_classic(env, short_classic):
    make, run, _, tmp_path = env
    s, sent, errors = make(7400)
    s._on_command("league_new", {}, 2)
    day = _saturday(s, tmp_path)
    s._on_command("start", {"mode": "race", "league": True, "classic": True}, 3)
    assert errors and "pas ouverte" in errors[-1][1]
    errors.clear()
    s._on_command("league_classic", {"day": day.isoformat()}, 4)
    assert not errors
    msg = _status(sent)
    validator("league").validate(msg)
    assert msg["season"]["classic"]["day"] == day.isoformat() and msg["season"]["classic"]["open"]
    assert coach.saved_race(tmp_path / 'conseil.json') == (day, "championnat")   # « Prochaine course » de la séance conseillée
    s._on_command("start", {"mode": "race", "league": True, "classic": True}, 5)
    assert not errors and s.state.session_state == "RUNNING" and len(s.bots) == 11
    assert s._league_run["classic"] and s._league_run["index"] == league.CLASSIC_INDEX
    run(s, 900)
    if s.state.session_state == "RUNNING":
        s._on_command("end_session", {"save": True}, 6)
    assert s.state.session_state == "FINISHED" and not errors
    validator("state").validate(s.state.to_dict())
    box = s.state.summary["league"]
    assert box["classic"] is True and box["classic_points"] == league.points_for(box["place"]) * 1.5
    season = league.load(tmp_path / "ligue.json")
    assert season.classic.source == "joueur" and season.classic.places[league.ME] == box["place"]
    assert season.results == {}   # la manche de la semaine reste à courir
    journal = next((tmp_path / "journal").glob("*.jsonl"))
    lines = [json.loads(x) for x in journal.read_text("utf-8").splitlines()]
    assert any(x.get("kind") == "league_start" and x.get("classic") for x in lines)
    assert any(x.get("kind") == "league_round" and x.get("classic") for x in lines)
    # Une seule tentative.
    s2, sent2, errors2 = make(7410)
    s2._league_today = lambda: day
    s2._on_command("start", {"mode": "race", "league": True, "classic": True}, 2)
    assert errors2 and "pas ouverte" in errors2[-1][1]
    s2._on_command("league_status", {}, 3)
    assert _status(sent2)["season"]["classic"]["done"]


def test_classic_refusals(env):
    make, _, _, tmp_path = env
    s, sent, errors = make(7420)
    s._on_command("league_classic", {"day": "2026-11-28"}, 2)
    assert errors and "pas de saison" in errors[-1][1]
    s._on_command("league_new", {}, 3)
    day = _saturday(s, tmp_path)
    s._on_command("league_classic", {"day": (day + timedelta(days=2)).isoformat()}, 4)   # un lundi
    assert "samedi ou un dimanche" in errors[-1][1]
    s._on_command("league_classic", {"day": "demain"}, 5)
    assert "invalide" in errors[-1][1]
    s._on_command("league_classic", {"day": day.isoformat()}, 6)
    s._on_command("start", {"mode": "grandprix", "league": True, "classic": True}, 7)
    assert "mode race" in errors[-1][1]
    line, _, errl = make(7430, route_id="demo")   # parcours en ligne court
    line._league_today = lambda: day
    line._on_command("start", {"mode": "race", "league": True, "classic": True}, 2)
    assert errl and "35 km" in errl[-1][1]
    assert s.state.session_state == "READY"


def test_classic_date_keeps_an_earlier_announced_race(env):
    make, _, _, tmp_path = env
    s, _, errors = make(7440)
    s._on_command("league_new", {}, 2)
    day = _saturday(s, tmp_path)
    later = day + timedelta(weeks=2)
    coach.save_next_race(coach.parse_race((day + timedelta(days=3)).isoformat(), "course", day),
                        tmp_path / "conseil.json")
    s._on_command("league_classic", {"day": later.isoformat()}, 3)
    assert not errors and coach.saved_race(tmp_path / 'conseil.json')[1] == "course"   # course du cycliste avant la classique : gardée
    coach.clear_next_race(tmp_path / 'conseil.json')
    s._on_command("league_classic", {"day": later.isoformat()}, 4)
    assert coach.saved_race(tmp_path / 'conseil.json') == (later, "championnat")
    s._on_command("league_classic", {"day": day.isoformat()}, 5)   # date changée : la prochaine course suit
    assert coach.saved_race(tmp_path / 'conseil.json') == (day, "championnat")
    s._on_command("league_classic", {"day": None}, 6)   # date retirée : effacée
    assert coach.saved_race(tmp_path / 'conseil.json') is None
