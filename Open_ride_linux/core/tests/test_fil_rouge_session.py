"""Lot FIL1 : fil rouge branché dans la séance libre (réglage `ride.fil_rouge`, trame, journal, bilan)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import jsonschema
import pytest

from openride_core import fit_export, profile, settings
from openride_core.bots import ConstantPowerBot
from openride_core.config import PROFILE_KEYS, Config
from openride_core.game_modes import registry as game_modes
from openride_core.input_providers import NullProvider
from openride_core.journal import read_journal
from openride_core.mock_driver import MockDriver
from openride_core.session import CoreSession

IPC_DIR = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "ipc"
DT = 0.02
T0_WALL = 1_790_000_000.0

ERG_ZWO = """<?xml version="1.0" encoding="UTF-8"?>
<workout_file><name>ERG</name><workout><SteadyState Duration="600" Power="0.70"/></workout></workout_file>
"""


def validator(name: str) -> jsonschema.Draft202012Validator:
    return jsonschema.Draft202012Validator(json.loads((IPC_DIR / f"{name}.schema.json").read_text("utf-8")))


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(fit_export, "ACTIVITIES_DIR", tmp_path / "act")
    monkeypatch.setattr(profile, "PROFILE_PATH", tmp_path / "profile.json")
    wall = [T0_WALL]
    monkeypatch.setattr(time, "time", lambda: wall[0])
    workouts = tmp_path / "Workouts"
    workouts.mkdir()
    (workouts / "erg.zwo").write_text(ERG_ZWO, encoding="utf-8")

    def make(port: int, fil: str = "on", bots=None) -> tuple[CoreSession, list]:
        cfg = Config()
        cfg.ipc.port_state, cfg.ipc.port_commands = port, port + 1
        cfg.depart.mode = "immediat"
        cfg.ride.fil_rouge = fil
        s = CoreSession(cfg, driver=MockDriver(base_power_w=160.0, ramp_amplitude_w=0.0),
                        inputs=[NullProvider()], journal_dir=tmp_path / "journal",
                        routes_root=tmp_path / "routes", workouts_dir=workouts, bots=bots,
                        records_path=tmp_path / "records.json", powerups_path=tmp_path / "powerups.toml",
                        wtf_path=tmp_path / "wtf.toml")
        errors: list[tuple[str, str]] = []
        s.server.send_raw = lambda m, max_size=None: None
        s.server.send_error = lambda code, msg: errors.append((code, msg))
        s.server.send_input_event = lambda ev: None
        s._on_command("select_route", {"route_id": "demo"}, 1)
        return s, errors

    def run(s: CoreSession, seconds: float, check=None) -> None:
        for i in range(int(round(seconds / DT))):
            wall[0] += DT
            s._step(DT, wall[0])
            if i % 15 == 0:
                game_modes.BY_ID["fil_rouge"].fill_frame(s._mode_ctx)
                if check:
                    check(s)

    return make, run, tmp_path


def test_free_ride_missions_frame_journal_and_summary(env):
    make, run, tmp_path = env
    s, errors = make(6720, bots=[ConstantPowerBot(150.0, bot_id="b1")])
    s._on_command("start", {}, 2)
    assert s.state.session_state == "RUNNING" and s.fil_rouge is not None and not errors
    state_v = validator("state")
    seen: list[dict] = []

    def check(sess):
        frame = sess.state.to_dict()
        state_v.validate(frame)
        assert len(json.dumps(frame, ensure_ascii=False).encode()) < 4096
        if frame["fil_rouge"]["mission"]:
            seen.append(frame["fil_rouge"]["mission"])

    run(s, 59, check)
    assert not seen and s.state.fil_rouge["next_s"] >= 1        # rien avant 1 min
    run(s, 400, check)
    assert seen and s.fil_rouge.done >= 1
    s._on_command("end_session", {"save": True}, 3)
    summary = s.state.summary
    assert summary["fil_rouge"]["of"] >= 1 and len(summary["fil_rouge"]["missions"]) == summary["fil_rouge"]["of"]
    assert s.fil_rouge is None and s.state.fil_rouge is None
    state_v.validate(s.state.to_dict())
    lines = read_journal(next((tmp_path / "journal").glob("*.jsonl")))
    kinds = [ln.get("kind") for ln in lines]
    assert "fil_rouge" in kinds and "fil_rouge_summary" in kinds


def test_off_by_default_and_only_in_free_ride(env):
    make, run, _ = env
    assert Config().ride.fil_rouge == "off"
    s, _ = make(6730, fil="off")
    s._on_command("start", {}, 2)
    run(s, 2)
    assert s.fil_rouge is None and "fil_rouge" not in s.state.to_dict()
    s, _ = make(6740)
    s._on_command("start", {"mode": "wtf"}, 2)
    assert s.wtf is not None and s.fil_rouge is None
    s, _ = make(6750)
    s._on_command("select_workout", {"workout_id": "erg"}, 2)
    s._on_command("start", {}, 3)
    assert s.state.session_state == "RUNNING" and s.erg is not None and s.fil_rouge is None


def test_erg_from_pause_cancels_the_mission(env):
    make, run, _ = env
    s, errors = make(6760)
    s._on_command("start", {}, 2)
    run(s, 62)
    assert s.fil_rouge.mission is not None
    s._on_command("pause", {}, 3)
    s._on_command("set_ride_mode", {"mode": "erg", "target_w": 150}, 4)
    s._on_command("resume", {}, 5)
    run(s, 1)
    assert s.state.mode == "ERG" and s.fil_rouge.mission is None and s.fil_rouge.done == 0, errors


def test_setting_in_ride_menu_follows_the_profile():
    item = next(it for it in settings.current(Config()) if it["key"] == "ride.fil_rouge")
    assert item["group"] == "ride" and item["choices"] == ["on", "off"] and item["value"] == "off"
    assert item["help"] and settings.get("ride.fil_rouge").scope == "profil"
    assert ("ride", "fil_rouge") in PROFILE_KEYS
