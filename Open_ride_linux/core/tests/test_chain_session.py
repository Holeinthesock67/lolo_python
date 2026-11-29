"""Lot PE1b : enchaînement de parcours branché dans la séance (série PE, demande du 22 novembre 2026).

À l'arrivée d'un parcours en ligne en session libre : « Enchaîner un autre parcours » (`chain_open`), liste
« Parcours suivant », choix (`chain_route`), hyperespace d'au moins 3 s à plat, départ du nouveau parcours à 0 m
sans s'arrêter, distance gardée ; une seule séance, un seul journal et un seul FIT, un tour par parcours."""

import asyncio
import json
import time
from pathlib import Path

import jsonschema
import pytest

from openride_core import chain as chain_mod
from openride_core import fit_export, profile
from openride_core.config import Config
from openride_core.demo_world import write_world
from openride_core.input_providers import NullProvider
from openride_core.journal import read_journal
from openride_core.mock_driver import MockDriver
from openride_core.records import RecordBook
from openride_core.resume import load_resume_state
from openride_core.session import CoreSession
from openride_core.tools import fit_check

DT = 0.02
T0_WALL = 1_790_000_000.0
IPC_DIR = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "ipc"


def validator(name: str) -> jsonschema.Draft202012Validator:
    return jsonschema.Draft202012Validator(json.loads((IPC_DIR / f"{name}.schema.json").read_text("utf-8")))


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(fit_export, "ACTIVITIES_DIR", tmp_path / "act")
    monkeypatch.setattr(profile, "PROFILE_PATH", tmp_path / "profile.json")
    wall = [T0_WALL]
    monkeypatch.setattr(time, "time", lambda: wall[0])
    routes = tmp_path / "routes"
    write_world(routes, "col_a", 600.0, title="Col A")
    write_world(routes, "col_b", 500.0, title="Col B")

    def make(port: int, route_id: str = "col_a") -> tuple[CoreSession, list]:
        cfg = Config()
        cfg.ipc.port_state, cfg.ipc.port_commands = port, port + 1
        cfg.ride.vehicle_draft = "off"
        s = CoreSession(cfg, driver=MockDriver(base_power_w=250.0, ramp_amplitude_w=0.0),
                        inputs=[NullProvider()], journal_dir=tmp_path / "journal", routes_root=routes,
                        records_path=tmp_path / "records.json",
                        powerups_path=tmp_path / "powerups.toml")
        errors: list[tuple[str, str]] = []
        s.server.send_raw = lambda m, max_size=None: None
        s.server.send_error = lambda code, msg: errors.append((code, msg))
        s.server.send_input_event = lambda ev: None
        s.gpx_dir = tmp_path / "gpx"
        s._spawn = lambda coro: asyncio.run(coro)   # tâches de fond jouées tout de suite (fil compris)
        s._on_command("select_route", {"route_id": route_id}, 1)
        return s, errors

    def run(s: CoreSession, seconds: float) -> None:
        for _ in range(int(round(seconds / DT))):
            if s.state.session_state != "RUNNING":
                return
            wall[0] += DT
            s._step(DT, wall[0])

    def ride_to_end(s: CoreSession) -> None:
        s.physics.s = s.route.length_m - 1.0   # juste avant le bout
        run(s, 2.0)

    return make, run, ride_to_end, tmp_path


def test_two_chained_routes_make_one_session_and_one_fit(env):
    make, run, ride_to_end, tmp_path = env
    s, errors = make(7100)
    s._on_command("start", {}, 2)
    assert not errors and s.state.session_state == "RUNNING"
    run(s, 3.0)
    assert s.state.chain is None, "rien à proposer avant l'arrivée"
    s._on_command("chain_open", {}, 3)
    assert errors.pop()[0] == "busy"

    ride_to_end(s)
    assert s.state.arrival["kind"] == "route"
    assert s.state.chain == {"leg": 1, "can_chain": True}
    validator("state").validate(s.state.to_dict())

    s._on_command("chain_open", {}, 4)
    assert not errors
    ch = s.state.chain
    assert ch["phase"] == "choose" and "col_b" in [c["id"] for c in ch["offer"]]
    assert "col_a" not in [c["id"] for c in ch["offer"]], "pas le parcours qu'on vient de finir"
    validator("state").validate(s.state.to_dict())
    s._on_command("chain_cancel", {}, 5)
    assert "phase" not in s.state.chain
    s._on_command("chain_open", {}, 6)

    distance = s.physics.distance
    s._on_command("chain_route", {"route_id": "col_b"}, 7)
    assert not errors
    # parcours lu dans le fil : déjà à la place de l'ancien, cycliste à 0 m, distance et vitesse gardées
    assert s.state.route_id == "col_b" and s.route.length_m == pytest.approx(500.0)
    assert s.physics.s == 0.0 and s.physics.direction == 1 and s.physics.distance == pytest.approx(distance)
    assert s.physics.v > 1.0, "on ne s'arrête pas"
    assert s.state.chain["phase"] == "warp" and s.state.chain["target"] == {"id": "col_b", "name": "Col B"}
    assert s.state.arrival is None
    validator("state").validate(s.state.to_dict())
    run(s, 1.0)
    assert s.physics.s == 0.0 and s.physics.distance > distance + 3.0, "on attend au départ, la distance court"
    assert s.state.grade == 0.0
    s._on_command("u_turn", {}, 8)   # pas de demi-tour pendant l'hyperespace
    s._on_command("scene_ready", {"route_id": "col_b"}, 9)
    run(s, 1.0)
    assert s.state.chain["phase"] == "warp", "au moins 3 s d'hyperespace"
    run(s, 1.5)
    assert s.state.chain is None and len(s._chain.legs) == 2, "nouveau parcours : plus rien à montrer"
    run(s, 2.0)
    assert s.physics.s > 5.0 and s.race is not None and s.race.route_id == "col_b"

    ride_to_end(s)
    assert s.state.arrival["kind"] == "route" and s.state.chain == {"leg": 2, "can_chain": True}
    s._on_command("chain_open", {}, 10)
    assert [c["id"] for c in s.state.chain["offer"]][-1] == "col_a", "un parcours déjà roulé vient en dernier"
    assert s.state.chain["offer"][-1].get("ridden") is True

    journal = s._rec.path
    s._on_command("end_session", {"save": True}, 11)
    assert s.state.session_state == "FINISHED" and s.state.chain is None
    lines = list(read_journal(journal))
    chains = [ln for ln in lines if ln.get("kind") == "chain"]
    assert len(chains) == 1 and chains[0]["route_id"] == "col_b" and chains[0]["leg"] == 2
    assert next(ln for ln in lines if ln.get("kind") == "header")["route_id"] == "col_a"
    fit = s.state.summary["fit_path"]
    messages, fit_errors, ok = fit_check.decode(Path(fit))
    assert ok and not fit_errors
    assert messages["session"][0]["num_laps"] == 2, "un tour du FIT par parcours"


def test_chaining_is_refused_outside_a_free_ride(env):
    make, run, ride_to_end, _ = env
    s, errors = make(7110)
    s._on_command("start", {"bots": [{"kind": "constant", "power_w": 200}]}, 2)
    assert s.state.session_state == "RUNNING" and s.bots
    ride_to_end(s)
    assert s.state.arrival["kind"] == "route"
    assert s.state.chain == {"leg": 1, "can_chain": False} or s.state.chain is None
    s._on_command("chain_open", {}, 3)
    assert errors[-1] == ("busy", chain_mod.REFUSALS["bots"])


def test_unreadable_route_brings_the_list_back_without_it(env):
    make, run, ride_to_end, tmp_path = env
    s, errors = make(7120)
    s._on_command("start", {}, 2)
    ride_to_end(s)
    s._on_command("chain_open", {}, 3)
    (tmp_path / "routes" / "col_b.world" / "route.json").write_text("{", encoding="utf-8")
    s._on_command("chain_route", {"route_id": "col_b"}, 4)
    assert errors and errors[-1][0] in ("route_invalid", "route_not_found")
    assert s.state.route_id == "col_a"
    assert "col_b" not in [c["id"] for c in (s.state.chain or {}).get("offer", [])]


def test_resume_after_a_crash_goes_back_to_the_chained_route(env, tmp_path):
    make, run, ride_to_end, _ = env
    s, errors = make(7130)
    s._on_command("start", {}, 2)
    ride_to_end(s)
    s._on_command("chain_open", {}, 3)
    s._on_command("chain_route", {"route_id": "col_b"}, 4)
    s._on_command("scene_ready", {"route_id": "col_b"}, 5)
    run(s, 8.0)
    assert len(s._chain.legs) == 2
    journal = s._rec.path
    rs = load_resume_state(journal)
    assert rs.route_id == "col_a" and rs.current_route_id == "col_b"
    assert rs.direction == 1, "le demi-tour de l'arrivée était sur l'ancien parcours"
    assert 0.0 < rs.s < 100.0 and rs.distance is not None and rs.distance > rs.s + 5.0

    s2, _ = make(7140)
    s2.resume_session(journal)
    assert s2.state.route_id == "col_b" and s2.state.session_state == "PAUSED"
    assert s2._chain is not None and s2._chain.ridden == ["col_a", "col_b"]


def test_records_rebuild_reads_each_leg_on_its_own_route(env):
    make, run, ride_to_end, tmp_path = env
    s, _ = make(7150)
    s._on_command("start", {}, 2)
    ride_to_end(s)
    s._on_command("chain_open", {}, 3)
    s._on_command("chain_route", {"route_id": "col_b"}, 4)
    s._on_command("scene_ready", {"route_id": "col_b"}, 5)
    run(s, 4.0)
    journal = s._rec.path
    s._on_command("end_session", {"save": True}, 6)
    world_b = s.route   # parcours en cours à la fin : col_b
    book = RecordBook.rebuild("col_b", [journal], list(s._segments), world_b.length_m)
    assert "col_a" not in book.routes
