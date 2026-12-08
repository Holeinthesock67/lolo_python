"""Essai d'endurance (lot EN1) : horloge murale décalée du core, anneau de la ligue, critères, sans Godot ni core
lancé en entier (l'essai à blanc `essai_endurance.py --court --sans-engine` est la vérification de bout en bout)."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

import pytest

ENGINE_TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"
sys.path.insert(0, str(ENGINE_TESTS))

import essai_endurance as ee  # noqa: E402
from openride_core.route import load_world  # noqa: E402


def test_clock_offset_seen_by_child_and_monotonic_untouched(tmp_path: Path) -> None:
    (tmp_path / "montre.py").write_text(
        "import time\nprint(time.time(), time.monotonic())\n", encoding="utf-8")
    clock = ee.Clock(tmp_path / "horloge.json")
    target = datetime(2027, 1, 13, 18, 0)
    clock.set(target)
    env = {"PYTHONPATH": str(tmp_path), "PATH": "/usr/bin:/bin"}
    out = subprocess.run([sys.executable, str(ENGINE_TESTS / "horloge_decalee.py"), "montre", str(clock.path)],
                         capture_output=True, text=True, env=env, check=True, timeout=30).stdout.split()
    assert abs(float(out[0]) - target.timestamp()) < 5.0
    assert abs(float(out[1]) - time.monotonic()) < 60.0   # horloge monotone du système, non décalée


def test_clock_file_is_json_with_offset(tmp_path: Path) -> None:
    clock = ee.Clock(tmp_path / "h.json")
    data = json.loads(clock.path.read_text("utf-8"))
    assert abs(data["decalage_s"]) < 5.0 and "jour" in data


def test_ring_is_a_closed_loop(tmp_path: Path) -> None:
    ee.write_ring(tmp_path, 3000.0)
    world = tmp_path / f"{ee.ROUTE_ID}.world"
    data = json.loads((world / "route.json").read_text("utf-8"))
    assert data["type"] == "loop" and abs(data["length_m"] - 3000.0) < 20.0
    assert data["x"][0] == data["x"][-1] == 0.0 and data["z"][-1] == 0.0
    assert (world / "manifest.json").is_file()
    assert load_world(world).route.is_loop


def test_next_monday_is_strictly_after() -> None:
    assert ee.next_monday(date(2026, 11, 22)) == date(2026, 11, 23)   # dimanche → lundi
    assert ee.next_monday(date(2026, 11, 23)) == date(2026, 11, 30)   # lundi → lundi suivant


def test_gpu_budgets_match_perf_targets() -> None:
    targets = json.loads((ENGINE_TESTS / "perf_targets.json").read_text("utf-8"))["presets"]
    assert {q: float(v["gpu_ms_median_max"]) for q, v in targets.items()} == ee.GPU_BUDGET_MS


def test_limits_documented() -> None:
    doc = (ENGINE_TESTS.parents[1] / "docs" / "ESSAI_ENDURANCE.md").read_text("utf-8")
    for text in ("≤ 20 Mo/h", "≤ 400 Mo", "≤ 100 Mo/h", "≤ + 300 Mo", "≤ 50 Mo/h", "≤ + 10 %", "≤ 6 par heure",
                 "≤ 15 Mo par heure", "≤ 1 500 Ko", "≤ 100 Ko", "≤ 200 Ko", "≤ 200 Mo"):
        assert text in doc, text


def test_race_over_follows_arrival_rule_of_rt2() -> None:
    """Depuis RT2, l'arrivée ne ferme plus la séance : le banc reconnaît l'issue et demande le bilan (essai rJ24D :
    manche 1 jamais close, manches 2 et 3 sans READY)."""
    arrival = "INFO core Arrivée (race), 4e sur 12 : la séance continue au calme jusqu'à « Terminer et enregistrer »."
    assert ee.race_over("race", ["Course : 11 adversaires", arrival])
    assert not ee.race_over("race", ["Course : 11 adversaires, 1.5 km"])
    assert ee.race_over("grandprix", ["Arrivée (grandprix), 2e sur 12 : la séance continue"])
    rival = "Dernier survivant : Rival éliminé à l'arche {}."
    assert not ee.race_over("survivor", [rival.format(k) for k in range(1, 11)])
    assert ee.race_over("survivor", [rival.format(k) for k in range(1, 12)])   # dernier en course
    assert ee.race_over("survivor", ["Dernier survivant : cycliste éliminé à l'arche 3."])
    assert ee.race_over("track", ["Épreuve de piste elimination : event = out, rider = me, reason = last."])
    assert ee.race_over("track", ["Épreuve de piste elimination : event = finish, winner = bot3."])
    assert not ee.race_over("track", ["Épreuve de piste elimination : event = out, rider = bot2, reason = last."])


def test_each_round_terrain_has_a_route(tmp_path: Path) -> None:
    from openride_core import league

    assert {r.terrain for r in league.ROUNDS} <= set(ee.TERRAIN_ROUTES)
    assert ee.FIELD == league.FIELD_SIZE
    ee.write_line(tmp_path, ee.line_length_m(90.0))
    line = load_world(tmp_path / f"{ee.LINE_ID}.world").route
    assert not line.is_loop and line.length_m >= 2000.0 - 20.0
    assert ee.line_length_m(None) >= 14_000.0   # ~27 min de course


def test_closing_an_open_session_before_select_route() -> None:
    class Core:
        lines = [(0.0, "Séance : READY -> RUNNING")]

        def wait_for(self, *_a, **_k):
            return (1.0, "Séance : RUNNING -> FINISHED")

    bench = ee.Endurance.__new__(ee.Endurance)
    bench.core, bench.checks, sent = Core(), [], []
    bench.cmd = lambda name, args=None: sent.append(name)
    assert bench.session_state() == "RUNNING"
    ee.time.sleep, real = (lambda _s: None), ee.time.sleep
    try:
        bench.close_open_session()
    finally:
        ee.time.sleep = real
    assert sent == ["end_session"] and bench.checks[-1]["ok"]
    bench.core.lines, sent[:] = [(0.0, "Séance : RUNNING -> FINISHED")], []
    bench.close_open_session()
    assert sent == []


def test_court_slope_starts_at_manche_5_row() -> None:
    """Essai court (EN1c) : la pente de mémoire part de la première ligne de la sonde à l'heure du départ de la
    manche 5 (heure murale), pas de la fin de la mise en route."""
    rows = [{"t_s": float(t), "unix_s": 1000.0 + t} for t in range(0, 100, 10)]
    assert ee.row_t_at(rows, 1035.0) == 40.0
    assert ee.row_t_at(rows, 1000.0) == 0.0
    assert ee.row_t_at(rows, 2000.0) is None
    assert ee.COURT_SLOPE_FROM_MANCHE == 5


def test_transition_window_around_start_and_summary() -> None:
    """Saccade d'un changement de manche (EN1c) : de 2 s avant à 12 s après un départ ou une fin, pas au-delà."""
    marks = [100.0, 400.0]
    assert ee.in_transition({"unix_s": 98.5}, marks)
    assert ee.in_transition({"unix_s": 111.9}, marks)
    assert ee.in_transition({"unix_s": 405.0}, marks)
    assert not ee.in_transition({"unix_s": 97.0}, marks)
    assert not ee.in_transition({"unix_s": 113.0}, marks)
    assert not ee.in_transition({"t_s": 105.0}, marks)   # sans heure murale : jamais rangée en transition


def test_court_rule_documented() -> None:
    doc = (ENGINE_TESTS.parents[1] / "docs" / "ESSAI_ENDURANCE.md").read_text("utf-8")
    assert "à partir du départ de la manche 5" in doc and "listée à part" in doc


# --- engine relancé (lot EN1d) ---------------------------------------------------------------------

def test_engine_crash_cause_reads_gpu_loss() -> None:
    """Journal de l'engine du 6/12 : fence Vulkan en -4 (DEVICE_LOST) puis signal 11 → « GPU perdu »."""
    gpu = ("ERROR: Couldn't wait for Vulkan fence (VkResult error -4)\n   at: print_lost_device_info\n"
           "handle_crash: Program crashed with signal 11\n")
    assert ee.engine_crash_cause(gpu).startswith("GPU perdu")
    assert ee.engine_crash_cause("handle_crash: Program crashed with signal 6\n") == "plantage de Godot (signal 6)"
    assert ee.engine_crash_cause("") == "cause non lue dans le journal de l'engine"


def test_chain_engine_rows_keeps_wall_clock_order() -> None:
    first = [{"t_s": 0.0, "unix_s": 1000.0}, {"t_s": 10.0, "unix_s": 1010.0}]
    second = [{"t_s": 0.0, "unix_s": 1100.0}, {"t_s": 1.0, "unix_s": 1101.0}]   # engine relancé : t_s repart de 0
    rows = ee.chain_engine_rows([first, second])
    assert [r["t_s"] for r in rows] == [0.0, 10.0, 100.0, 101.0]
    assert ee.chain_engine_rows([first]) == first and ee.chain_engine_rows([]) == []


class _FakeProc:
    def __init__(self, rc: int | None) -> None:
        self.returncode = rc

    def poll(self) -> int | None:
        return self.returncode


class _FakeEngine:
    def __init__(self, rc: int | None) -> None:
        self.p = _FakeProc(rc)


class _FakeCore:
    def __init__(self) -> None:
        self.lines: list[tuple[float, str]] = [(0.0, "Séance : READY -> RUNNING")]

    def wait_for(self, pattern: str, *_a, **_k):
        return (ee.now(), "Séance : PAUSED -> RUNNING") if "RUNNING" in pattern else None


def _bench(tmp_path: Path, relaunch_ok: bool = True) -> tuple[ee.Endurance, list[str]]:
    bench = ee.Endurance.__new__(ee.Endurance)
    bench.checks, bench.engine_incidents, bench.engine_runs, sent = [], [], [], []
    bench.core, bench.engine = _FakeCore(), _FakeEngine(-6)
    bench.engine_log = tmp_path / "engine.log"
    bench.engine_log.write_text("ERROR: Couldn't wait for Vulkan fence (VkResult error -4)\n", encoding="utf-8")
    bench.cmd = lambda name, args=None: sent.append(name)

    def launch() -> bool:
        bench.engine = _FakeEngine(None)
        bench.core.lines.append((ee.now(), "Séance : RUNNING -> PAUSED (engine_lost)"))
        return relaunch_ok

    bench.launch_engine = launch
    return bench, sent


def test_engine_death_is_relaunched_and_session_resumed(tmp_path: Path, monkeypatch) -> None:
    """Mort de l'engine (cas du 6/12) : relance, `resume` envoyé, une ligne INFO « engine relancé », aucun échec."""
    monkeypatch.setattr(ee.time, "sleep", lambda _s: None)
    bench, sent = _bench(tmp_path)
    bench.ensure_engine("manche 1")
    assert sent == ["resume"]
    assert [c["ok"] for c in bench.checks] == [None]
    assert bench.checks[0]["label"] == "engine relancé (manche 1)"
    assert "code de sortie -6" in bench.checks[0]["measure"] and "GPU perdu" in bench.checks[0]["measure"]
    inc = bench.engine_incidents[0]
    assert inc["code"] == -6 and inc["relance"].startswith("reliée") and inc["reprise"].startswith("séance reprise")
    bench.ensure_engine("manche 1")   # engine relancé vivant : rien de plus
    assert len(bench.engine_incidents) == 1


def test_engine_relaunch_limit_gives_one_failure_and_stops(tmp_path: Path, monkeypatch) -> None:
    """Au-delà de MAX_ENGINE_RELAUNCH : un seul échec et arrêt de l'essai (plus de 17 échecs en cascade)."""
    monkeypatch.setattr(ee.time, "sleep", lambda _s: None)
    bench, _ = _bench(tmp_path)
    for _ in range(ee.MAX_ENGINE_RELAUNCH):
        bench.engine = _FakeEngine(-6)
        bench.ensure_engine("saison")
    bench.engine = _FakeEngine(-6)
    with pytest.raises(ee._Stop):
        bench.ensure_engine("saison")
    assert sum(1 for c in bench.checks if c["ok"] is False) == 1
    assert sum(1 for c in bench.checks if c["ok"] is None) == ee.MAX_ENGINE_RELAUNCH
    assert bench.engine_incidents[-1]["relance"] == "non : limite atteinte"


def test_engine_relaunch_without_hello_ack_fails(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(ee.time, "sleep", lambda _s: None)
    bench, sent = _bench(tmp_path, relaunch_ok=False)
    with pytest.raises(ee._Stop):
        bench.ensure_engine("séance")
    assert [c["ok"] for c in bench.checks] == [False] and sent == []


def test_verdict_has_engine_relaunch_section(tmp_path: Path) -> None:
    bench = ee.Endurance.__new__(ee.Endurance)
    bench.a = ee.argparse.Namespace(phase="saison", quality="medium", seance_min=120.0, court=False, native=True)
    bench.out, bench.files_rows, bench.weeks, bench.phases, bench.marks = tmp_path, [], [], [], []
    bench.engine = _FakeEngine(None)
    bench.checks = [{"ok": None, "label": "engine relancé (manche 1)", "measure": "code de sortie -6"}]
    bench.engine_incidents = [{"heure": "2026-12-06 22:05:04", "unix_s": 1.0, "phase": "manche 1", "code": -6,
                               "cause": "GPU perdu (VK_ERROR_DEVICE_LOST)", "journal": "engine.log",
                               "relance": "reliée au core en 9.0 s", "reprise": "séance reprise après 10 s de pause"}]
    bench.write([])
    md = (tmp_path / "verdict.md").read_text("utf-8")
    assert md.startswith("# Essai d'endurance : RÉUSSI, engine relancé 1 fois")
    assert "## Engine relancé" in md and "| 2026-12-06 22:05:04 | manche 1 | -6 | GPU perdu" in md
    data = json.loads((tmp_path / "verdict.json").read_text("utf-8"))
    assert data["engine_relance"][0]["code"] == -6


def test_engine_relaunch_documented() -> None:
    doc = (ENGINE_TESTS.parents[1] / "docs" / "ESSAI_ENDURANCE.md").read_text("utf-8")
    assert "Engine relancé" in doc and f"{ee.MAX_ENGINE_RELAUNCH} fois" in doc
