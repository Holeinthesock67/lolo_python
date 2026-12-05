"""Écarts de la ligue d'hiver au cahier CH (lot CH8) : « Mettre la saison en pause » (`league_pause`), calendrier
des 8 manches dans le message `league` (`season.calendar`), semaines gelées (`paused_weeks`)."""

from datetime import timedelta

from openride_core import league

from test_grandprix_session import env, validator  # noqa: F401  (fixture partagée)

MON = league.date(2026, 11, 23)


def _status(sent):
    return [m for m in sent if m.get("type") == "league"][-1]


def _places(s):
    return {k: n for n, k in enumerate([league.ME] + [r.key for r in s.rivals], 1)}


# --- module pur --------------------------------------------------------------------------------------------

def test_calendar_lists_the_eight_rounds_with_results():
    s = league.new_season(MON, seed=5)
    s.record(0, _places(s), MON)
    s.advance(MON + timedelta(weeks=2))   # semaine 2 non courue : simulée pour les rivaux
    cal = league.calendar(s)
    assert len(cal) == league.WEEKS and cal[0] == 1
    assert cal[1] in ("s", "n")
    assert cal[2:] == [None] * 6   # manche de la semaine et suivantes, pas encore courues
    s.results[3] = league.RoundResult({}, "neutre")
    assert league.calendar(s)[3] == "n"


def test_engine_round_names_match_the_core():
    """Noms courts des manches recopiés dans l'engine (le message `league` n'a pas la place de les porter)."""
    import re
    from pathlib import Path

    gd = Path(__file__).resolve().parents[2] / "engine" / "scripts" / "league_view_model.gd"
    lines = gd.read_text("utf-8").splitlines()
    line = next(x for x in lines if x.startswith("const ROUND_SHORTS"))
    assert re.findall(r'"([^"]*)"', line) == [r.short for r in league.ROUNDS]
    points = next(x for x in lines if x.startswith("const POINTS"))
    assert [int(v) for v in re.findall(r"\d+", points)] == list(league.POINTS)
    pause = next(x for x in lines if x.startswith("const PAUSE_MAX_WEEKS"))
    assert int(re.findall(r"\d+", pause)[0]) == league.PAUSE_MAX_WEEKS


def test_calendar_moves_after_a_pause():
    s = league.new_season(MON, seed=6)
    s.pause(MON + timedelta(days=2))
    s.resume(MON + timedelta(weeks=2, days=1))   # deux lundis franchis en pause
    today = MON + timedelta(weeks=2, days=1)
    msg = league.status(s, today)
    validator("league").validate(msg)
    assert msg["season"]["paused_weeks"] == 2 and msg["season"]["week"] == 1
    assert s.round_day(0, today) == league.date(2026, 12, 7)   # lundi = start + (i + paused_weeks) semaines


def test_status_with_calendar_classic_and_history_fits_the_datagram(tmp_path):
    from openride_core.ipc_budget import encode

    path = tmp_path / league.FILE_NAME
    for n in range(1, 12):
        s = league.new_season(MON, seed=n)
        s.number = n
        s.closed = "fin"
        league.save(league.archive_path(path, n), s)
    s = league.new_season(MON, seed=1)
    s.choose_classic(league.date(2026, 12, 20), MON)
    for i in range(league.WEEKS - 1):   # sept manches courues : calendrier plein
        s.results[i] = league.RoundResult(_places(s), "joueur", day=MON.isoformat())
    msg = league.status(s, MON + timedelta(weeks=7), 3, past=league.history(path, s))
    validator("league").validate(msg)
    assert len(encode(msg)) <= 4096, len(encode(msg))


# --- séance ------------------------------------------------------------------------------------------------

def test_pause_then_resume_from_the_menu(env):
    make, _, _, tmp_path = env
    s, sent, errors = make(7500)
    s._on_command("league_pause", {"paused": True}, 2)
    assert errors and "pas de saison" in errors[-1][1]
    errors.clear()
    s._on_command("league_new", {}, 3)
    start = league.load(tmp_path / "ligue.json").start
    s._league_today = lambda: start + timedelta(days=2)
    s._on_command("league_pause", {"paused": True}, 4)
    assert not errors
    msg = _status(sent)
    validator("league").validate(msg)
    assert msg["request_cmd_id"] == 4 and msg["season"]["paused"] and not msg["season"]["round"]["open"]
    assert "pause" in msg["season"]["home_line"]
    assert league.load(tmp_path / "ligue.json").paused
    s._on_command("start", {"mode": "race", "league": True}, 5)   # pas de manche pendant la pause
    assert errors and "pas de manche" in errors[-1][1]
    s._on_command("league_pause", {"paused": True}, 6)
    assert "déjà en pause" in errors[-1][1]
    errors.clear()
    s._league_today = lambda: start + timedelta(weeks=1, days=2)   # un lundi franchi en pause
    s._on_command("league_pause", {"paused": False}, 7)
    assert not errors
    msg = _status(sent)
    assert not msg["season"]["paused"] and msg["season"]["paused_weeks"] == 1 and msg["season"]["week"] == 1
    assert msg["season"]["round"]["open"]
    s._on_command("league_pause", {"paused": False}, 8)
    assert "pas en pause" in errors[-1][1]
    s._on_command("league_pause", {}, 9)
    assert "paused vrai ou faux" in errors[-1][1]


def test_pause_longer_than_four_weeks_closes_the_season(env):
    make, _, _, tmp_path = env
    s, sent, errors = make(7510)
    s._on_command("league_new", {}, 2)
    start = league.load(tmp_path / "ligue.json").start
    s._league_today = lambda: start + timedelta(days=1)
    s._on_command("league_pause", {"paused": True}, 3)
    s._league_today = lambda: start + timedelta(weeks=5, days=1)
    s._on_command("league_pause", {"paused": False}, 4)
    msg = _status(sent)
    assert msg["season"]["closed"] == "pause" and msg["season"]["trophy"] is None
    s._on_command("league_pause", {"paused": True}, 5)
    assert errors and "close" in errors[-1][1]


def test_no_pause_during_a_round(env):
    make, _, _, tmp_path = env
    s, sent, errors = make(7520)
    s._on_command("league_new", {}, 2)
    s._on_command("start", {"mode": "race", "league": True}, 3)
    assert not errors and s._league_run is not None
    s._on_command("league_pause", {"paused": True}, 4)
    assert errors and "pendant une manche" in errors[-1][1]
    assert not league.load(tmp_path / "ligue.json").paused
