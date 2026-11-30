"""Historique dans le menu (lot O28, contrat IPC révision 1.5) : `list_history` -> message `history`,
`history_session` -> bilan d'une séance passée, avec les calculs de `history`, `summary` et `ftp-test`."""

from __future__ import annotations

import asyncio

from openride_core import profiles
from openride_core.tools.history import compute_history
from openride_core.tools.session_summary import compute_summary, load_session

from test_profils_joueurs import home, make, of  # noqa: F401  (fixture `home`)
from test_progression import write_journal

DAY = 86_400.0
FTP_LINE = {"kind": "ftp_test", "ts": 1_760_000_000.0 + 3 * DAY + 1300, "test": "ramp", "ftp_w": 236,
            "method": "ramp_75", "ref_power_w": 315, "held_s": 60.0, "step_w": 20, "warnings": [],
            "previous_ftp_w": 200}


def rides(home):
    jdir = profiles.ProfileContext.for_id("cycliste-a", home / "Profils").journal_dir
    write_journal(jdir / "2025-10-09_10-00_demo.jsonl", km=30, minutes=60, start_ts=1_760_000_000.0)
    write_journal(jdir / "2025-10-12_10-00_demo.jsonl", km=10, minutes=20, start_ts=1_760_000_000.0 + 3 * DAY,
                  extra_lines=[FTP_LINE])
    (jdir / "2025-10-13_10-00_demo.jsonl").write_text("pas du json\n", encoding="utf-8")
    return jdir


def test_history_list_matches_the_command(home, monkeypatch):
    jdir = rides(home)
    s, frames = make(home, monkeypatch)
    asyncio.run(s._send_history("list_history", {}, 3))
    (msg,) = of(frames, "history")
    ref = compute_history(jdir.parent, ftp=200.0)
    assert [i["id"] for i in msg["sessions"]] == ["2025-10-12_10-00_demo.jsonl", "2025-10-09_10-00_demo.jsonl"]
    first = next(x for x in ref["sessions"] if x["filename"] == msg["sessions"][0]["id"])
    assert all(msg["sessions"][0][k] == first[k] for k in ("date", "duration_s", "np_w", "tss", "status"))
    assert msg["unreadable"] == 1 and not msg["truncated"]
    assert [w["count"] for w in msg["weeks"]] == [w["count"] for w in ref["weeks"]]
    (test,) = msg["ftp_tests"]
    assert test["ftp_w"] == 236 and test["previous_ftp_w"] == 200 and test["reliable"]


def test_one_session_summary_and_bad_ids(home, monkeypatch):
    jdir = rides(home)
    s, frames = make(home, monkeypatch)
    errors: list[str] = []
    s.server.send_error = lambda code, text: errors.append(code)
    asyncio.run(s._send_history("history_session", {"id": "2025-10-09_10-00_demo.jsonl"}, 4))
    (msg,) = of(frames, "history_session")
    ref = compute_summary(load_session(jdir / "2025-10-09_10-00_demo.jsonl"), 200.0)
    assert msg["summary"]["tss"] == ref["tss"] and msg["summary"]["np_w"] == ref["np_w"]
    assert msg["summary"]["fit_path"] is None and msg["summary"]["distance_m"] == 30000.0
    for bad in ({"id": "../config.toml"}, {"id": "autre.fit"}, {}, {"id": "2025-10-13_10-00_demo.jsonl"}):
        asyncio.run(s._send_history("history_session", bad, 5))
    assert errors == ["bad_args"] * 4


def test_empty_history(home, monkeypatch):
    s, frames = make(home, monkeypatch)
    asyncio.run(s._send_history("list_history", {}, 6))
    (msg,) = of(frames, "history")
    assert msg["sessions"] == [] and msg["weeks"] == [] and msg["ftp_tests"] == []


def test_history_sessions_carry_their_cards(home, monkeypatch):
    """Lot BC6 (révision 1.8) : une séance qui a fait gagner des cartes de la collection porte leurs clés."""
    rides(home)
    s, frames = make(home, monkeypatch)
    asyncio.run(s._send_history("list_history", {}, 3))
    (msg,) = of(frames, "history")
    cards = {x["id"]: x.get("cards") for x in msg["sessions"]}
    # La première séance tient 200 W sur 20 min : trophée de puissance du lot PP7b.
    assert cards == {"2025-10-12_10-00_demo.jsonl": ["ftp_premier"],
                     "2025-10-09_10-00_demo.jsonl": ["premiere_seance", "watts_20min_200"]}


def test_history_without_collection_still_answers(home, monkeypatch):
    """Une collection qui ne se calcule pas ne prive pas de l'historique (séances sans `cards`)."""
    rides(home)
    s, frames = make(home, monkeypatch)
    import openride_core.ipc_lists as ipc_lists

    def broken(*_a, **_k):
        raise RuntimeError("catalogue illisible")
    monkeypatch.setattr(ipc_lists, "collection_earned", broken)
    asyncio.run(s._send_history("list_history", {}, 3))
    (msg,) = of(frames, "history")
    assert len(msg["sessions"]) == 2 and all("cards" not in x for x in msg["sessions"])


def test_reopening_history_joins_the_running_computation(home, monkeypatch):
    """Lot HL1 : rouvrir l'Historique pendant « Chargement… » ne relance pas un second calcul ; chaque requête
    reçoit la réponse avec son propre `request_cmd_id`."""
    rides(home)
    s, frames = make(home, monkeypatch)
    calls = []
    real = s._history_with_cards
    monkeypatch.setattr(s, "_history_with_cards", lambda *a: calls.append(a[0]) or real(*a))

    async def both():
        await asyncio.gather(s._send_history("list_history", {}, 3), s._send_history("list_history", {}, 4))

    asyncio.run(both())
    msgs = of(frames, "history")
    assert len(calls) == 1
    assert sorted(m["request_cmd_id"] for m in msgs) == [3, 4]
    assert msgs[0]["sessions"] == msgs[1]["sessions"]
    asyncio.run(s._send_history("list_history", {}, 5))   # calcul fini : une nouvelle ouverture recalcule
    assert len(calls) == 2
