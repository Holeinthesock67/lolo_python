"""Scénarios du banc simulé et appuis joués (lot X33) : scénarios lisibles, clés connues, vérifications
tirées des scénarios sur des journaux fabriqués, cas négatifs. Sans Godot : `sim_bench_inputs.py` est pur."""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

import pytest

ENGINE_TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"
sys.path.insert(0, str(ENGINE_TESTS))

import sim_bench  # noqa: E402
import sim_bench_inputs as si  # noqa: E402
from openride_core import powerups  # noqa: E402

T0 = 1_000_000.0


def _records(spec: list[tuple[float, int, float, int]]) -> list[dict]:
    """(t, biais, cible, bloc) -> lignes `record` du journal de séance, une par seconde."""
    return [{"kind": "record", "ts": T0 + t, "erg_bias_pct": b, "target_w": w, "block": blk, "speed": 9.0}
            for t, b, w, blk in spec]


@pytest.mark.parametrize("name", sorted(sim_bench.bench_scenarios()))
def test_every_bench_scenario_resolves(name: str) -> None:
    sname, spec, settings, _ = sim_bench.resolve_scenario(name)
    assert sname == name and isinstance(spec.get("events", []), list)
    for x in settings["inputs"]:
        assert set(x) <= si.INPUT_KEYS
    for x in settings["expect"]:
        assert set(x) <= si.EXPECT_KEYS


def test_biome_scenarios_force_known_biomes() -> None:
    """Lot U17 : un scénario `biome_<id>` par biome mesuré, chacun forçant un biome du thème par défaut ;
    les six du premier jalon (U-Q5) sont là."""
    theme = json.loads((ENGINE_TESTS.parent / "themes" / "default" / "theme.json").read_text(encoding="utf-8"))
    names = [n for n in sim_bench.bench_scenarios() if n.startswith("biome_")]
    for name in names:
        _, _, settings, _ = sim_bench.resolve_scenario(name)
        assert settings["biome"] == name.removeprefix("biome_") and settings["biome"] in theme["biomes"]
    first = {"temperate_grassland", "temperate_forest", "farmland", "alpine", "mediterranean", "coast"}
    assert first <= {n.removeprefix("biome_") for n in names}


def test_x33_scenarios_cover_the_recipes() -> None:
    _, spec, settings, _ = sim_bench.resolve_scenario("serie_t")
    presses = [e for e in spec["events"] if e["action"] == "press"]
    assert presses and all(e["button"] == "Z" for e in presses)      # Z au Click simulé, chemin Bluetooth
    assert settings["powerups"]["obtain"]["arch_every_m"] == 1000
    refs = {x.get("recette") for x in settings["expect"]}
    assert {"T11 §1", "T11 §2", "T11 §3"} <= refs
    _, spec, settings, _ = sim_bench.resolve_scenario("erg_boutons")
    keys = [x["key"] for x in settings["inputs"] if "key" in x]
    buttons = [x["button"] for x in settings["inputs"] if "button" in x]
    assert {"Equal", "Minus", "PageUp", "PageDown", "Z", "Y", "Escape"} <= set(keys)
    assert {"+", "-", "Z", "Y"} <= set(buttons) and settings["workout"] == "erg_court"
    assert {x["recette"] for x in settings["inputs"]} == {"J7 au Click", "J7 au clavier"}
    assert any(x.get("journal") == "powerup" and x.get("max") == 0 for x in settings["expect"])
    _, _, settings, _ = sim_bench.resolve_scenario("course_bots")
    assert len(settings["bot_profiles"]) == 4
    _, _, settings, _ = sim_bench.resolve_scenario("peloton")   # lot PL1 : 11 bots, la limite du core
    assert len(settings["bot_profiles"]) == 11


def test_powerups_table_is_valid_toml_for_the_core(tmp_path: Path) -> None:
    text = sim_bench.toml_text({"obtain": {"arch_every_m": 1000, "per_segment": True}})
    assert tomllib.loads(text) == {"obtain": {"arch_every_m": 1000, "per_segment": True}}
    (tmp_path / "powerups.toml").write_text(text, encoding="utf-8")
    assert powerups.load_table(tmp_path / "powerups.toml").arch_every_m == 1000


@pytest.mark.parametrize("bad, msg", [
    ([{"t": 1, "key": "Z", "button": "Z"}], "l'un des deux"),
    ([{"t": 1}], "l'un des deux"),
    ([{"t": 1, "button": "Q"}], "inconnu"),
    ([{"t": 1, "key": "Y", "state": "STOPPED"}], "PAUSED ou RUNNING"),
    ([{"t": 1, "key": "Y", "couleur": 1}], "inconnue"),
    ([{"t": -1, "key": "Y"}], "temps"),
    ([{"t": 1, "key": "Equal", "bias": 2.5}], "entier"),
])
def test_bad_inputs_are_named(bad: list, msg: str) -> None:
    with pytest.raises(si.InputsError, match=msg):
        si.validate_inputs(bad)


@pytest.mark.parametrize("bad, msg", [
    ([{"journal": "segment", "log": "core", "motif": "x"}], "une seule"),
    ([{"log": "gpu", "motif": "x"}], "core ou engine"),
    ([{"file": "OpenRide/records.json"}], "contains"),
    ([{"widget": "x", "seuil": 2}], "inconnue"),
])
def test_bad_expectations_are_named(bad: list, msg: str) -> None:
    with pytest.raises(si.InputsError, match=msg):
        si.validate_expect(bad)


def test_click_buttons_become_press_events() -> None:
    inputs = si.validate_inputs([{"t": 9, "key": "Z"}, {"t": 5, "button": "+", "duration_s": 1.2, "bias": 10}])
    assert [x["t"] for x in inputs] == [5, 9]
    assert si.click_events(inputs) == [{"t": 5.0, "action": "press", "button": "+", "duration_s": 1.2}]


def test_bias_block_and_pause_checks_pass_on_a_good_journal() -> None:
    rows = _records([(68, 0, 250, 2), (69, 0, 250, 2), (72, 2, 255, 2), (73, 2, 255, 2),
                     (88, 2, 255, 2), (90, 2, 255, 3), (91, 2, 255, 3)])
    rows.append({"kind": "event", "ts": T0 + 101.2, "event": "pause"})
    inputs = si.validate_inputs([
        {"t": 70, "key": "Equal", "hold_ms": 150, "bias": 2, "recette": "J7 c"},
        {"t": 88.5, "button": "Z", "block": 1},
        {"t": 101, "key": "Y", "state": "PAUSED"},
    ])
    checks = si.input_checks(inputs, rows, T0, ["Equal", "Y"])
    assert all(ok for ok, _, _ in checks), checks
    assert checks[0][1].startswith("[J7 c] touche Equal 150 ms à 70 s")
    assert "rapport 1.020" in checks[1][2]


def test_keyboard_cut_from_the_core_fails_on_the_key_presses() -> None:
    """Critère 2 : l'engine joue la touche (« key done ») mais n'envoie pas `input_event` : le biais ne bouge pas."""
    rows = _records([(68, 0, 250, 2), (69, 0, 250, 2), (72, 0, 250, 2), (73, 0, 250, 2)])
    checks = si.input_checks(si.validate_inputs([{"t": 70, "key": "Equal", "bias": 2}]), rows, T0, ["Equal"])
    assert [ok for ok, _, _ in checks] == [True, False]
    assert "biais +0 → +0 %" in checks[1][2]


def test_wrong_ratio_missing_samples_and_unplayed_key_fail() -> None:
    rows = _records([(68, 0, 250, 2), (69, 0, 250, 2), (72, 2, 270, 2)])
    ok, _, measure = si.input_checks(si.validate_inputs([{"t": 70, "button": "+", "bias": 2}]), rows, T0, [])[0]
    assert not ok and "attendu 1.020" in measure
    ok, _, measure = si.input_checks(si.validate_inputs([{"t": 200, "button": "+", "bias": 2}]), rows, T0, [])[0]
    assert not ok and "pas d'échantillon" in measure
    checks = si.input_checks(si.validate_inputs([{"t": 70, "key": "Z"}]), rows, T0, [])
    assert checks == [(False, "touche Z à 70 s : touche jouée par l'engine", "aucun « key done »")]
    rows = _records([(68, 0, 250, 2), (69, 0, 250, 2), (72, 2, 150, 3)])
    ok, _, measure = si.input_checks(si.validate_inputs([{"t": 70, "button": "+", "bias": 2}]), rows, T0, [])[0]
    assert not ok and "bloc changé" in measure


def test_expectations_on_journal_logs_screen_and_files(tmp_path: Path) -> None:
    rows = [{"kind": "segment", "segment_id": "climb1", "pr": True}, {"kind": "powerup", "ts": T0 + 20, "powerup": "aero"}]
    rows += _records([(t, 0, 0, 0) for t in range(10, 40)])
    (tmp_path / "OpenRide").mkdir()
    (tmp_path / "OpenRide" / "records.json").write_text(json.dumps({"demo": {"climb1": []}}), encoding="utf-8")
    shots = [{"file": "001.png", "widgets": {"bonus_held": "Z : Aéro"}}, {"file": "002.png", "widgets": {}}]
    expect = si.validate_expect([
        {"journal": "segment", "where": {"segment_id": "climb1"}, "recette": "T11 §1"},
        {"journal": "segment", "where": {"segment_id": "sprint1"}},
        {"journal": "powerup", "max": 0},
        {"log": "engine", "motif": r"\[test\] event_sound kind=", "min": 1},
        {"widget": "bonus_held", "contains": "Aéro"},
        {"file": "OpenRide/records.json", "contains": ["climb1", "sprint1"]},
        {"bonus_speed": 15},
    ])
    checks = si.expect_checks(expect, rows, "", "[test] event_sound kind=segment_pr\n", shots, tmp_path, T0)
    assert [ok for ok, _, _ in checks] == [True, False, False, True, True, False, None]
    assert checks[0][1].startswith("[T11 §1] ")
    assert checks[2][2] == "1 (au plus 0 attendu)"
    assert checks[5][2] == "manque sprint1"
    assert "aero à 20 s : 32.4 → 32.4 km/h" in checks[6][2]


def test_keys_done_reads_the_engine_log() -> None:
    log = "[test] key done=Equal shift=false hold_ms=150\nautre\n[test] key done=PageUp shift=false hold_ms=150\n"
    assert si.keys_done(log) == ["Equal", "PageUp"]


@pytest.mark.parametrize("name,opponents", [("dernier_survivant", 2), ("dernier_survivant_onze", 11)])
def test_survivor_bench_scenario_writes_a_valid_config_and_mode(name: str, opponents: int) -> None:
    """Série DS : les scénarios `dernier_survivant` (démonstration de 5 km) et `dernier_survivant_onze` (lot DS8 :
    11 adversaires sur la démonstration étirée à 12 km, `demo_long`) lancent le mode (`--mode survivor` du core)
    avec un plateau dans les bornes du réglage et qui tient sur leur parcours, écrit dans config.toml par
    `bench.config`."""
    from openride_core import survivor
    from openride_core.__main__ import build_parser
    from openride_core.config import BOUNDS as CONFIG_BOUNDS
    from openride_core.demo_world import DEMO_RECETTE_LENGTH_M as DEMO_LENGTH_M   # bancs : 5 km (lot DL1)

    _, _, settings, _ = sim_bench.resolve_scenario(name)
    assert settings["mode"] == "survivor"
    cfg = tomllib.loads(sim_bench.toml_text(settings["config"]))
    sv = cfg["survivor"]
    lo, hi = CONFIG_BOUNDS[("survivor", "opponents")]
    assert sv["opponents"] == opponents and lo <= opponents <= hi
    length = {"demo": DEMO_LENGTH_M, "demo_long": sim_bench.DEMO_LONG_M}[settings.get("world", "demo")]
    assert survivor.course_length_m(sv["opponents"], sv["spacing_km"]) <= length
    args = build_parser().parse_args(["run", "--autostart", "--mode", "survivor"])
    assert args.mode == "survivor"


@pytest.mark.parametrize("name,opponents", [("grand_prix", 4), ("grand_prix_onze", 11)])
def test_grandprix_bench_scenario_writes_a_valid_config_and_mode(name: str, opponents: int) -> None:
    """Série GP (lots GP7 et GP8) : le scénario `grand_prix` lance le mode (`--mode grandprix` du core et du banc)
    avec un plateau et un format de course dans les bornes du réglage, sur le Circuit des Prés (lot GPL1 : le Grand
    Prix se court sur une boucle) ; `grand_prix_onze` (lot GP10) de même à 11 adversaires, annoncés au journal du core."""
    from openride_core.__main__ import build_parser
    from openride_core.config import BOUNDS as CONFIG_BOUNDS, CHOICES as CONFIG_CHOICES

    _, _, settings, _ = sim_bench.resolve_scenario(name)
    assert settings["mode"] == "grandprix" and settings["world"] == "circuit"
    gp = tomllib.loads(sim_bench.toml_text(settings["config"]))["grandprix"]
    assert "distance_km" not in gp
    for key in ("opponents", "laps", "box_every_m"):
        lo, hi = CONFIG_BOUNDS[("grandprix", key)]
        assert lo <= gp[key] <= hi, key
    assert gp["opponents"] == opponents
    assert any(f"Grand Prix des objets : {opponents} adversaires" in e["motif"] for e in settings["expect"])
    assert gp["chaos"] in CONFIG_CHOICES[("grandprix", "chaos")]
    assert build_parser().parse_args(["run", "--autostart", "--mode", "grandprix"]).mode == "grandprix"


def test_circuit_world_of_the_benches_is_the_base_game_circuit() -> None:
    """Lot GPL1 : le monde `circuit` des bancs est le Circuit des Prés du jeu de base (même identifiant, même tour)."""
    demo_biomes = pytest.importorskip("openride_compiler.demo_biomes")
    assert sim_bench.CIRCUIT_M == demo_biomes.CIRCUIT_M and "demo-circuit" in demo_biomes.GAME_DEMOS
    assert sim_bench.CIRCUIT_NAME == "demo-circuit"


@pytest.mark.parametrize("name", ["grand_prix", "grand_prix_onze"])
def test_grandprix_bench_captures_fall_just_before_each_box_row_and_after_each_z(name: str) -> None:
    """Lot GP7 : les captures en distance tombent 35 m avant chaque rangée de boîtes (dans la fenêtre envoyée par le
    core), rangées du circuit et du chaos choisis comptées sur les deux tours (lot GPL1), et des appuis sur Z lancent
    les objets pendant la course."""
    from openride_core.grandprix.boxes import row_positions
    from openride_core.grandprix.effects import CHAOS
    from openride_core.grandprix.mode import FRAME_AHEAD_M

    _, _, settings, _ = sim_bench.resolve_scenario(name)
    gp = settings["config"]["grandprix"]
    rows = row_positions(gp["laps"] * sim_bench.CIRCUIT_M, gp["box_every_m"] / CHAOS[gp["chaos"]], sim_bench.CIRCUIT_M)
    assert len(settings["at_m"]) >= 4 and not settings.get("every_m")
    for at, row in zip(settings["at_m"], rows):
        assert 0 < row - at <= min(60.0, FRAME_AHEAD_M)
    z = [x for x in settings["inputs"] if x.get("key") == "Z"]
    assert len(z) >= 10 and all(float(x["t"]) < settings["duration_s"] for x in z)


@pytest.mark.parametrize("scenario, item", [("grand_prix_gp4_voiture", "team_car"),
                                            ("grand_prix_gp4_furtif", "stealth")])
def test_grandprix_gp4_bench_plays_only_its_item(tmp_path: Path, scenario: str, item: str) -> None:
    """Lot GP4 : chaque scénario écrit un grandprix.toml valide qui ne joue que son objet, tiré dans toutes les tranches,
    appuie sur Z autour de chaque rangée de boîtes et capture juste après chaque rangée (objets des bots)."""
    from openride_core.grandprix import items as gp_items
    from openride_core.grandprix.boxes import row_positions
    from openride_core.grandprix.effects import CHAOS

    _, _, settings, _ = sim_bench.resolve_scenario(scenario)
    assert settings["mode"] == "grandprix"
    (tmp_path / "grandprix.toml").write_text(sim_bench.toml_text(settings["grandprix"]), encoding="utf-8")
    table = gp_items.load_table(tmp_path / "grandprix.toml")
    assert table.enabled == {item}
    assert all(table.weights[b][item] > 0 for b in gp_items.BRACKETS)
    gp = settings["config"]["grandprix"]
    rows = row_positions(gp["laps"] * sim_bench.CIRCUIT_M, gp["box_every_m"] / CHAOS[gp["chaos"]], sim_bench.CIRCUIT_M)   # lot GPL1
    assert [round(r) for r in rows[:4]] == [round(m - 30) for m in settings["at_m"][::2]]
    z = [x["t"] for x in settings["inputs"] if x.get("key") == "Z"]
    assert len(z) >= 30 and max(z) < settings["duration_s"]


# --- fin de séance (défaut trouvé au banc #931) -------------------------------------------------

def _core_log(*spec: tuple[float, str]) -> list[tuple[float, str]]:
    return [(T0 + t, f"12:00:00 INFO openride_core.session: {line}") for t, line in spec]


def test_session_end_reads_new_state_after_arrow() -> None:
    """« Séance : RUNNING -> FINISHED » : l'état lu est FINISHED, pas le premier mot de la ligne."""
    log = _core_log((0, "Séance : READY -> RUNNING"), (100, "Séance : RUNNING -> FINISHED"))
    ok, detail = sim_bench.session_end_verdict(log, T0 + 90)
    assert ok and detail == "FINISHED après end_session"


def test_session_end_accepts_finished_before_end_session() -> None:
    """Parcours fini avant la durée demandée : FINISHED arrive avant `end_session`, la séance est finie."""
    log = _core_log((0, "Séance : READY -> RUNNING"), (60, "Séance : RUNNING -> FINISHED"))
    ok, detail = sim_bench.session_end_verdict(log, T0 + 90, rel=lambda t: t - T0)
    assert ok and detail == "FINISHED avant end_session (parcours fini à 60.0 s)"


def test_session_end_fails_when_still_running() -> None:
    log = _core_log((0, "Séance : READY -> RUNNING"), (30, "Séance : RUNNING -> PAUSED"),
                    (40, "Séance : PAUSED -> RUNNING"))
    assert sim_bench.session_end_verdict(log, T0 + 90) == (False, "dernier état lu : RUNNING")
    assert sim_bench.session_end_verdict(_core_log((0, "Core démarré")), T0 + 90)[0] is False


def test_session_end_last_state_wins_over_earlier_finished() -> None:
    """Endurance : un tour fini puis relancé ne compte pas comme fin de séance."""
    log = _core_log((60, "Séance : RUNNING -> FINISHED"), (61, "Séance : FINISHED -> READY"),
                    (62, "Séance : READY -> RUNNING"))
    assert sim_bench.session_end_verdict(log, T0 + 90) == (False, "dernier état lu : RUNNING")


class _FakeEngine:
    """Caméra qui avance de 100 m par lecture du journal, process vivant."""

    def __init__(self):
        self.s, self.p = 0.0, type("P", (), {"poll": staticmethod(lambda: None)})()

    def wait_for(self, pattern, timeout, after=0.0):
        import re as _re
        self.s += 100.0
        return (after + 0.01, _re.search(r"s=([0-9.]+)", f"[test] cam s={self.s}"))


def _bench_for_marks(end_after: bool, duration: float):
    b = sim_bench.Bench.__new__(sim_bench.Bench)
    b.spec, b.inputs, b.every_m, b.at_m = {}, [], 0.0, [300.0, 600.0]
    b.end_after_marks, b.duration, b.ready_at, b.t_core = end_after, duration, 0.0, sim_bench.now()
    b.shots_taken = []
    b._shot = lambda engine, port, tag: b.shots_taken.append(tag)
    return b


def test_capture_loop_ends_after_last_mark_when_asked() -> None:
    """Lot MR1 (5/12) : « --fin-apres-captures » finit la séance à la dernière image, sans attendre la durée."""
    import time as _t
    b = _bench_for_marks(True, 3600.0)
    t0 = _t.monotonic()
    b._capture_loop(_FakeEngine(), 0)
    assert b.shots_taken == ["m00300", "m00600"] and _t.monotonic() - t0 < 5


def test_capture_loop_keeps_duration_by_default() -> None:
    b = _bench_for_marks(False, 0.5)
    b._capture_loop(_FakeEngine(), 0)
    assert b.shots_taken == ["m00300", "m00600"]   # puis la durée de 0,5 s est tenue
