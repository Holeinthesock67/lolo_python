"""Pack local « Mes routes » et programme de l'icône « Construire les routes » (scripts/mes_routes.py, lot MR1)."""

import datetime as dt
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("mes_routes", ROOT / "scripts" / "mes_routes.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mes_routes"] = mod
    spec.loader.exec_module(mod)
    return mod


mr = _load()
PARIS = dt.timezone(dt.timedelta(hours=1))


@pytest.fixture(autouse=True)
def _silence(monkeypatch):
    monkeypatch.setenv("MES_ROUTES_SILENCE", "1")
    monkeypatch.setattr(mr, "MIN_FREE_GB", 0.0)   # l'espace libre du disque de la CI ne compte pas
    monkeypatch.setattr(mr, "overpass_reason", lambda: None)   # pas de réseau dans les tests


def _pack(tmp_path: Path, ids=("crete_a", "crete_b")) -> "mr.Pack":
    pack = mr.Pack(tmp_path / "MesRoutes")
    mr.init_pack(pack)
    for rid in ids:
        (pack.recettes / f"{rid}.toml").write_text('name = "x"\n', encoding="utf-8")
    mr.write_list(pack.a_construire, list(ids), mr.LIST_HEADER)
    return pack


def _no_proc() -> str:
    return ""


# -------------------------------------------------------------------------------------------- liste et pack


def test_init_never_overwrites(tmp_path):
    pack = mr.Pack(tmp_path / "p")
    assert mr.init_pack(pack)
    (pack.recettes / "pack.toml").write_text('name = "à moi"\n', encoding="utf-8")
    mr.write_list(pack.a_construire, ["a"], mr.LIST_HEADER)
    assert mr.init_pack(pack) == []
    assert "à moi" in (pack.recettes / "pack.toml").read_text(encoding="utf-8")
    assert mr.read_list(pack.a_construire) == ["a"]


def test_read_list_comments_blank_and_duplicates(tmp_path):
    f = tmp_path / "l.txt"
    f.write_text("# titre\n\nb  # crêtes\na\nb\n   \n", encoding="utf-8")
    assert mr.read_list(f) == ["b", "a"]
    assert mr.read_list(tmp_path / "absent.txt") == []


# -------------------------------------------------------------------------------------------- garde-fous


@pytest.mark.parametrize("when, minutes, refused", [
    (dt.datetime(2026, 12, 5, 10, 0, tzinfo=PARIS), 0, True),      # samedi 10 h : manche
    (dt.datetime(2026, 12, 5, 9, 0, tzinfo=PARIS), 0, True),       # samedi 9 h pile
    (dt.datetime(2026, 12, 5, 12, 0, tzinfo=PARIS), 60, False),    # samedi midi : fini
    (dt.datetime(2026, 12, 5, 8, 30, tzinfo=PARIS), 60, True),     # déborderait sur 9 h
    (dt.datetime(2026, 12, 5, 7, 30, tzinfo=PARIS), 60, False),    # fini à 8 h 30
    (dt.datetime(2026, 12, 4, 23, 0, tzinfo=PARIS), 660, True),    # vendredi soir, 11 h de travail
    (dt.datetime(2026, 12, 4, 23, 0, tzinfo=PARIS), 120, False),
    (dt.datetime(2026, 12, 6, 10, 0, tzinfo=PARIS), 0, False),     # dimanche
])
def test_saturday_window(when, minutes, refused):
    assert (mr.saturday_reason(when, minutes) is not None) == refused


@pytest.mark.parametrize("line, busy", [
    ("4242 /home/u/.local/bin/openride --trainer ftms", True),
    ("4243 /home/u/Games/build/engine/openride.x86_64 --main-pack x", True),
    ("4244 /home/u/Applications/godot/Godot_v4.7.2-stable_linux.x86_64 --headless", True),
    ("4245 Xvfb :99", True),
    ("4246 python3 scripts/file_bancs.py lancer plan_c_final.toml", True),
    ("4247 /usr/bin/python3 /x/core/.venv/bin/openride-core run", True),
    ("4248 python3 scripts/mes_routes.py construire", False),     # lui-même
    ("4249 vim notes_openride.txt", False),
])
def test_busy_processes(line, busy):
    assert bool(mr.busy_processes(lambda: line + "\n")) == busy


def test_guard_reason_in_words():
    now = dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)
    assert mr.guard(now, 60, _no_proc) is None
    r = mr.guard(now, 60, lambda: "77 Xvfb :99\n")
    assert r and "tourne" in r


# -------------------------------------------------------------------------------------------- passage


class FakeBuilder:
    """Construit sans outil : une route par résultat donné, et note l'ordre."""

    def __init__(self, outcomes):
        self.outcomes, self.seen = outcomes, []

    def __call__(self, pack, out):
        self.pack, self.out = pack, out
        return self

    def build_route(self, rid):
        self.seen.append(rid)
        etat = self.outcomes.get(rid, "À RELIRE")
        return mr.RouteResult(rid, etat=etat, raison="" if etat == "À RELIRE" else "pente 31 %",
                              etapes=[mr.StepResult("construction", etat == "À RELIRE", "", 60.0)])


def _clock(*times):
    it = iter(times)
    last = [times[-1]]

    def now():
        try:
            last[0] = next(it)
        except StopIteration:
            pass
        return last[0]
    return now


def test_construire_one_failure_does_not_stop_others(tmp_path):
    pack = _pack(tmp_path, ("a", "b", "c"))
    fb = FakeBuilder({"b": "ÉCHEC"})
    t0 = dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)
    code = mr.cmd_construire(pack, now=_clock(t0), builder_factory=fb, pgrep=_no_proc, do_push=False)
    assert code == 1
    assert fb.seen == ["a", "b", "c"]
    assert mr.read_list(pack.a_construire) == []
    st = mr.load_status(pack)
    assert st["a"]["etat"] == "À RELIRE" and st["b"]["etat"] == "ÉCHEC" and st["c"]["etat"] == "À RELIRE"
    passage = next(pack.passages.iterdir())
    bilan = (passage / "bilan.md").read_text(encoding="utf-8")
    assert "Routes faites, à relire : **2**" in bilan and "pente 31 %" in bilan
    data = json.loads((passage / "bilan.json").read_text(encoding="utf-8"))
    assert [r["id"] for r in data["routes"]] == ["a", "b", "c"]


def test_network_failure_stays_in_list(tmp_path):
    pack = _pack(tmp_path, ("a", "b"))
    t0 = dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)
    mr.cmd_construire(pack, now=_clock(t0), builder_factory=FakeBuilder({"a": "RÉSEAU"}), pgrep=_no_proc,
                      do_push=False)
    assert mr.read_list(pack.a_construire) == ["a"]


def test_refuses_to_start_when_game_runs(tmp_path):
    pack = _pack(tmp_path)
    fb = FakeBuilder({})
    code = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)), builder_factory=fb,
                             pgrep=lambda: "12 /home/u/.local/bin/openride\n", do_push=False)
    assert code == 1 and fb.seen == [] and not any(pack.passages.iterdir())
    assert mr.read_list(pack.a_construire) == ["crete_a", "crete_b"]


def test_refuses_saturday_morning(tmp_path):
    pack = _pack(tmp_path)
    fb = FakeBuilder({})
    code = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 5, 9, 30, tzinfo=PARIS)), builder_factory=fb,
                             pgrep=_no_proc, do_push=False)
    assert code == 1 and fb.seen == []


def test_stops_between_routes_before_saturday_window(tmp_path):
    pack = _pack(tmp_path, ("a", "b", "c"))
    fb = FakeBuilder({})
    # 1er contrôle 7 h 00, puis le 2e contrôle tombe à 8 h 30 : une route de 60 min déborderait sur 9 h.
    times = [dt.datetime(2026, 12, 5, 7, 0, tzinfo=PARIS), dt.datetime(2026, 12, 5, 7, 0, tzinfo=PARIS),
             dt.datetime(2026, 12, 5, 8, 30, tzinfo=PARIS)]
    code = mr.cmd_construire(pack, now=_clock(*times), builder_factory=fb, pgrep=_no_proc, do_push=False)
    assert code == 1 and fb.seen == ["a"]
    assert mr.read_list(pack.a_construire) == ["b", "c"]
    passage = next(pack.passages.iterdir())
    assert "Arrêt avant la fin" in (passage / "bilan.md").read_text(encoding="utf-8")


def test_essai_runs_nothing(tmp_path):
    pack = _pack(tmp_path)
    fb = FakeBuilder({})
    assert mr.cmd_construire(pack, essai=True, now=_clock(dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)),
                             builder_factory=fb, pgrep=_no_proc) == 0
    assert fb.seen == [] and not any(pack.passages.iterdir())


def test_second_run_is_locked(tmp_path):
    pack = _pack(tmp_path)
    with mr.Lock(pack.root / ".verrou") as ok:
        assert ok
        code = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)),
                                 builder_factory=FakeBuilder({}), pgrep=_no_proc, do_push=False)
    assert code == 1


# -------------------------------------------------------------------------------------------- étapes réelles


def _fake_runner(tmp_path, fail=(), late=(), shots=None, timeouts=None):
    """Joue chaque outil : écrit ce que le vrai outil laisserait (paquet construit, trace, monde compilé, images)."""
    calls = []

    def run(cmd, log, timeout_s, env):
        calls.append(cmd)
        if timeouts is not None:
            timeouts.append(timeout_s)
        log.parent.mkdir(parents=True, exist_ok=True)
        name = next((c for c in cmd if c in ("route-pack-build", "route-pack-install", "build", "pack-check")),
                    Path(cmd[1] if cmd[1] != "-I" else cmd[2]).name)
        if name in late:
            return 124, True
        if name in fail:
            log.write_text("erreur : Overpass 502\n" if name == "route-pack-build" else "refusé\n", encoding="utf-8")
            return 1, False
        if name == "route-pack-build":
            d = Path(cmd[cmd.index("--out") + 1]) / "mes-routes"
            d.mkdir(parents=True)
            (d / "crete.gpx").write_text("<gpx/>", encoding="utf-8")
        elif name == "route-pack-install":
            d = Path(cmd[cmd.index("--gpx-dir") + 1]) / "Mes routes"
            d.mkdir(parents=True)
            (d / "crete.gpx").write_text("<gpx/>", encoding="utf-8")
            (d / "pack.toml").write_text('name = "Mes routes"\n', encoding="utf-8")
            (d / "crete.toml").write_text('name = "Crête"\n', encoding="utf-8")
        elif name == "build":
            w = Path(cmd[cmd.index("--out") + 1]) / "crete.world"
            w.mkdir(parents=True)
            (w / "manifest.json").write_text("{}", encoding="utf-8")
            (w / "route.json").write_text(json.dumps({"length_m": 12000}), encoding="utf-8")
        elif name == "sim_bench.py":
            out = Path(cmd[cmd.index("--out") + 1]) / "nominal"   # comme sim_bench : un dossier par scénario
            out.mkdir(parents=True, exist_ok=True)
            marks = cmd[cmd.index("--at-m") + 1].split(",")
            for i, m in enumerate(marks[: len(marks) if shots is None else shots]):
                (out / f"{i:03d}_m{int(m):05d}.png").write_bytes(b"png")
        return 0, False
    return run, calls


def test_builder_runs_every_step_and_stores_route(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, calls = _fake_runner(tmp_path)
    b = mr.Builder(pack, tmp_path / "passage", runner=run, env={}, has_precheck=False, has_prefetch=False)
    res = b.build_route("crete")
    assert res.etat == "À RELIRE", res.raison
    assert [s.etape for s in res.etapes] == ["construction", "installation de travail", "compilation", "pack-check",
                                             "sol", "points du tour", "route à l'image", "verdict du tour",
                                             "captures"]
    assert (pack.paquet / "routes" / "crete.world" / "manifest.json").is_file()
    assert (pack.paquet / "gpx" / "Mes routes" / "crete.toml").is_file()
    cap = next(c for c in calls if any("sim_bench" in x for x in c))
    assert cap[cap.index("--at-m") + 1] == "3000,6000,9000"
    # fin sur événement, plafond large, et aucune image qui dépende du jour du passage
    assert "--fin-apres-captures" in cap
    assert cap[cap.index("--seasons") + 1] == "off" and cap[cap.index("--day-night") + 1] == "off"
    assert int(cap[cap.index("--duration") + 1]) >= mr.CAPTURE_START_S + mr.capture_duration_s(12000) - 90
    assert all("Cache/monde" not in " ".join(c) for c in calls)
    assert not (tmp_path / "passage" / "crete" / "travail").exists()   # rangée dans paquet/, travail effacé


def test_builder_network_failure_is_network_state(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path, fail=("route-pack-build",))
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False
                     ).build_route("crete")
    assert res.etat == "RÉSEAU"


def test_builder_check_failure_keeps_going(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path, fail=("pack-check",))
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False
                     ).build_route("crete")
    assert res.etat == "ÉCHEC" and "pack-check" in res.raison
    assert res.etapes[-1].etape == "captures"


def test_builder_precheck_refusal_stops_before_pc_work(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    calls = []

    def run(cmd, log, timeout_s, env):
        calls.append(cmd)
        d = Path(cmd[cmd.index("--out") + 1]) / "crete"
        d.mkdir(parents=True)
        (d / "precheck.json").write_text(json.dumps({"id": "crete", "statut": "refus", "controles": [
            {"code": "pente", "etat": "refus", "raison": "pente 63 % sur 100 m"}]}), encoding="utf-8")
        return 1, False
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=True, has_prefetch=False
                     ).build_route("crete")
    assert res.etat == "REFUSÉE" and "63 %" in res.raison and len(calls) == 1
    assert calls[0][calls[0].index("--reprises-differees") + 1] == "0"   # pas d'attente de 10 à 90 min


def test_builder_precheck_network_code_3(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    res = mr.Builder(pack, tmp_path / "p", runner=lambda *a: (3, False), env={}, has_precheck=True,
                     has_prefetch=False).build_route("crete")
    assert res.etat == "RÉSEAU"


def test_missing_recipe(tmp_path):
    pack = _pack(tmp_path, ())
    res = mr.Builder(pack, tmp_path / "p", runner=lambda *a: (0, False), env={}, has_precheck=False,
                     has_prefetch=False).build_route("absente")
    assert res.etat == "ÉCHEC" and "recette absente" in res.raison


# -------------------------------------------------------------------------------------------- installation


def test_install_routes(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path)
    mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False).build_route("crete")
    gpx, routes = tmp_path / "GPX", tmp_path / "routes"
    done, missing = mr.install_routes(pack, ["crete", "pas_faite"], gpx, routes)
    assert done == ["crete"] and missing == ["pas_faite"]
    assert (routes / "crete.world" / "manifest.json").is_file()
    assert (gpx / "Mes routes" / "crete.gpx").is_file() and (gpx / "Mes routes" / "pack.toml").is_file()


def test_capture_formula_matches_plan_c():
    # plan_c_final.sh : 90 + 1,3 × (dernier point + 200) / (60 / 3,6)
    assert mr.capture_points(29200) == [7300, 14600, 21900]
    assert mr.capture_duration_s(29200) == round(90 + 1.3 * (21900 + 200) / (60 / 3.6))


# -------------------------------------------------------------------------------------------- nettoyage


def _img(path: Path, size: int = 1000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def _passage(pack, name, routes, pushed=True):
    p = pack.passages / name
    for rid in routes:
        _img(p / rid / "captures" / "c25.jpg")
        _img(p / rid / "presence" / "km2.png")
        _img(p / rid / "controle" / "rapport.md", 10)
    _img(p / "bilan.md", 0).write_text("Résultats : poussé (x).\n" if pushed else "Résultats : archive prête\n",
                                       encoding="utf-8")
    _img(p / f"mes-routes-{name}.tar.gz")
    return p


def test_clean_keeps_what_review_needs(tmp_path):
    pack = _pack(tmp_path, ())
    old = _passage(pack, "2026-11-01_1000", ["vieille", "a_relire_vieux"])
    _passage(pack, "2026-12-01_1000", ["installee", "refusee"])
    _passage(pack, "2026-12-02_1000", ["a_relire", "doute"], pushed=False)
    _passage(pack, "2026-12-03_1000", ["recente"])
    _passage(pack, "2026-12-04_1000", ["echec"])
    _img(old / "vieille" / "travail" / "build" / "x.bin")
    w = _img(pack.paquet / "routes" / "refusee.world" / "terrain.bin")
    g = _img(pack.paquet / "gpx" / "Mes routes" / "refusee.gpx")
    keep_w = _img(pack.paquet / "routes" / "installee.world" / "terrain.bin")
    mr.save_status(pack, {
        "vieille": {"etat": "PRÊTE", "passage": "2026-11-01_1000"},
        "a_relire_vieux": {"etat": "À RELIRE", "passage": "2026-11-01_1000"},
        "installee": {"etat": "INSTALLÉE", "passage": "2026-12-01_1000"},
        "refusee": {"etat": "REFUSÉE", "passage": "2026-12-01_1000"},
        "a_relire": {"etat": "À RELIRE", "passage": "2026-12-02_1000"},
        "doute": {"etat": "DOUTE", "passage": "2026-12-02_1000"},
        "recente": {"etat": "PRÊTE", "passage": "2026-12-03_1000"},
        "echec": {"etat": "ÉCHEC", "passage": "2026-12-04_1000"},
    })
    before = sorted(str(f) for f in pack.root.rglob("*") if f.is_file())
    freed, lines = mr.clean(pack, essai=True)
    assert freed > 0 and lines
    assert sorted(str(f) for f in pack.root.rglob("*") if f.is_file()) == before   # essai : rien d'effacé

    mr.clean(pack)
    P = pack.passages
    # vieux passage : images effacées sauf celles d'une route encore à relire ; travail effacé ; rapports gardés
    assert not (P / "2026-11-01_1000" / "vieille" / "captures" / "c25.jpg").exists()
    assert not (P / "2026-11-01_1000" / "vieille" / "travail").exists()
    assert (P / "2026-11-01_1000" / "a_relire_vieux" / "captures" / "c25.jpg").exists()
    assert (P / "2026-11-01_1000" / "vieille" / "controle" / "rapport.md").exists()
    assert (P / "2026-11-01_1000" / "bilan.md").exists()
    # routes finies : images effacées, même dans un passage récent
    assert not (P / "2026-12-01_1000" / "installee" / "captures" / "c25.jpg").exists()
    assert not (P / "2026-12-01_1000" / "refusee" / "presence" / "km2.png").exists()
    # à relire, doute, échec, passage récent : tout gardé
    for rid, name in (("a_relire", "2026-12-02_1000"), ("doute", "2026-12-02_1000"),
                      ("recente", "2026-12-03_1000"), ("echec", "2026-12-04_1000")):
        assert (P / name / rid / "captures" / "c25.jpg").exists(), rid
    # archives : effacées une fois poussées, gardées sinon
    assert not (P / "2026-12-01_1000" / "mes-routes-2026-12-01_1000.tar.gz").exists()
    assert (P / "2026-12-02_1000" / "mes-routes-2026-12-02_1000.tar.gz").exists()
    # monde d'une route refusée retiré du paquet, celui d'une route installée gardé
    assert not w.exists() and not g.exists() and keep_w.exists()
    assert mr.clean(pack)[0] == 0


def test_clean_never_leaves_the_pack(tmp_path):
    pack = _pack(tmp_path, ())
    outside = _img(tmp_path / "OpenRide" / "Cache" / "monde" / "tuile.bin")
    _passage(pack, "2026-12-01_1000", ["r"])
    (pack.passages / "2026-12-01_1000" / "r" / "captures" / "lien.jpg").symlink_to(outside)
    mr.save_status(pack, {"r": {"etat": "INSTALLÉE"}})
    mr.clean(pack)
    assert outside.exists()


def test_free_space_reason_in_words(tmp_path):
    full = lambda p: type("U", (), {"free": int(5e9)})()
    assert mr.free_space_reason(tmp_path, 20, usage=full).startswith("il reste 5.0 Go libres")
    assert mr.free_space_reason(tmp_path, 4, usage=full) is None


def test_construire_refuses_when_disk_full(tmp_path, monkeypatch):
    monkeypatch.setattr(mr, "MIN_FREE_GB", 20.0)
    pack = _pack(tmp_path)
    b = FakeBuilder({})
    full = lambda p: type("U", (), {"free": int(1e9)})()
    rc = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 4, 14, 0, tzinfo=PARIS)), builder_factory=b,
                           pgrep=_no_proc, do_push=False, usage=full)
    assert rc == 1 and b.seen == []
    assert mr.read_list(pack.a_construire) == ["crete_a", "crete_b"]


def test_construire_cleans_at_the_end(tmp_path):
    pack = _pack(tmp_path, ("crete_a",))
    _passage(pack, "2026-12-01_1000", ["installee"])
    mr.save_status(pack, {"installee": {"etat": "INSTALLÉE", "passage": "2026-12-01_1000"}})
    rc = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 4, 14, 0, tzinfo=PARIS)),
                           builder_factory=FakeBuilder({}), pgrep=_no_proc, do_push=False)
    assert rc == 0
    assert not (pack.passages / "2026-12-01_1000" / "installee" / "captures" / "c25.jpg").exists()


def test_nettoyer_command(tmp_path, capsys):
    pack = _pack(tmp_path, ())
    _passage(pack, "2026-12-01_1000", ["r"])
    mr.save_status(pack, {"r": {"etat": "REFUSÉE"}})
    assert mr.main(["--dossier", str(pack.root), "nettoyer", "--essai"]) == 0
    assert "à libérer" in capsys.readouterr().out
    assert (pack.passages / "2026-12-01_1000" / "r" / "captures" / "c25.jpg").exists()
    assert mr.main(["--dossier", str(pack.root), "nettoyer"]) == 0
    assert not (pack.passages / "2026-12-01_1000" / "r" / "captures" / "c25.jpg").exists()


# -------------------------------------------------------------------------------------------- environnement


def test_timeout_is_environment_not_route(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path, late=("sim_bench.py",))
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False
                     ).build_route("crete")
    assert res.etat == "ENVIRONNEMENT" and "PC lent" in res.raison


def test_missing_captures_is_environment(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path, shots=1)
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False
                     ).build_route("crete")
    assert res.etat == "ENVIRONNEMENT" and "1 image(s) sur 3" in res.raison


def test_route_failure_wins_over_environment(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path, fail=("pack-check",), late=("sim_bench.py",))
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False
                     ).build_route("crete")
    assert res.etat == "ÉCHEC" and "(environnement)" in res.raison


def test_environment_stays_in_list_then_fails_second_time(tmp_path):
    pack = _pack(tmp_path, ("crete_a", "crete_b"))
    for day in (4, 5):
        b = FakeBuilder({"crete_a": "ENVIRONNEMENT"})
        mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, day, 14, 0, tzinfo=PARIS)), builder_factory=b,
                          pgrep=_no_proc, do_push=False)
        st = mr.load_status(pack)["crete_a"]
        if day == 4:
            assert mr.read_list(pack.a_construire) == ["crete_a"] and st["etat"] == "ENVIRONNEMENT"
            assert st.get("tours", 0) == 0
    assert st["etat"] == "ÉCHEC" and "2 fois" in st["raison"]
    assert mr.read_list(pack.a_construire) == []


def test_timeouts_follow_measured_durations(tmp_path):
    t = mr.Timing(tmp_path / "durees.json")
    assert t.timeout_min("captures", 20, km=10) == 20          # jamais mesuré : plancher
    t.record("captures", 60 * 30, km=10)                       # 30 min pour 10 km sur ce PC lent
    t.save()
    t = mr.Timing(tmp_path / "durees.json")
    assert t.timeout_min("captures", 20, km=10) == pytest.approx(60)   # 2 × 30 min
    assert t.timeout_min("captures", 20, km=20) == pytest.approx(120)  # rapporté au km


def test_builder_records_durations(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path)
    mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=False, has_prefetch=False).build_route("crete")
    data = json.loads((pack.root / "durees.json").read_text(encoding="utf-8"))
    assert {"construction", "compilation", "captures"} <= set(data)


def test_refuses_to_start_when_overpass_is_down(tmp_path, monkeypatch):
    pack = _pack(tmp_path)
    monkeypatch.setattr(mr, "overpass_reason", lambda: "aucun serveur Overpass ne répond (3 essayés)")
    b = FakeBuilder({})
    rc = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 4, 14, 0, tzinfo=PARIS)), builder_factory=b,
                           pgrep=_no_proc, do_push=False)
    assert rc == 1 and b.seen == [] and mr.read_list(pack.a_construire) == ["crete_a", "crete_b"]
    rc = mr.cmd_construire(pack, now=_clock(dt.datetime(2026, 12, 4, 14, 0, tzinfo=PARIS)), builder_factory=b,
                           pgrep=_no_proc, do_push=False, check_network=False)
    assert rc == 0 and b.seen == ["crete_a", "crete_b"]


def test_overpass_reason_in_words(monkeypatch):
    import urllib.request
    monkeypatch.setenv("OPENRIDE_OVERPASS_URLS", "https://a.invalid/api,https://b.invalid/api")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("panne")))
    assert "2 essayés" in mr_real_overpass()


def mr_real_overpass():
    return _load().overpass_reason(timeout_s=0.1)


def test_bilan_says_route_tool_or_network():
    t = dt.datetime(2026, 12, 4, 14, 0, tzinfo=PARIS)
    text = mr.bilan_markdown([mr.RouteResult("a", etat="RÉSEAU"), mr.RouteResult("b", etat="ENVIRONNEMENT"),
                              mr.RouteResult("c", etat="ÉCHEC")], t, t, [], None, [])
    assert "| a | RÉSEAU | réseau" in text and "| b | ENVIRONNEMENT | PC ou outil" in text
    assert "| c | ÉCHEC | route ou jeu" in text


# ------------------------------------------------------------- route nouvelle mesurée au premier passage (MR7)

def test_new_route_is_measured_then_its_refs_are_written(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    recipe = pack.recettes / "crete.toml"
    recipe.write_text('name = "Crête"\nwaypoints = [\n  [43.1, 6.1],\n  [43.2, 6.2],\n]\ntags = ["cote"]\n',
                      encoding="utf-8")
    run, calls = _fake_runner(tmp_path)

    def measuring(cmd, log, timeout_s, env):
        out = run(cmd, log, timeout_s, env)
        if "route-pack-build" in cmd:
            log.write_text("  crete : mesure à recopier : ref_length_m = 29500 ; ref_gain_m = 230\n", encoding="utf-8")
        return out
    res = mr.Builder(pack, tmp_path / "p", runner=measuring, env={}, has_precheck=False, has_prefetch=False
                     ).build_route("crete")
    build = next(c for c in calls if "route-pack-build" in c)
    assert "--mesurer" in build and res.etat == "À RELIRE", res.raison
    lines = recipe.read_text(encoding="utf-8").splitlines()
    assert lines[lines.index("]") + 1].startswith("ref_length_m = 29500") and "ref_gain_m = 230" in lines
    calls.clear()                                   # passage suivant : contrôlée contre ses références
    mr.Builder(pack, tmp_path / "p2", runner=run, env={}, has_precheck=False, has_prefetch=False).build_route("crete")
    assert "--mesurer" not in next(c for c in calls if "route-pack-build" in c)


def test_measured_refs_reads_the_last_line(tmp_path):
    log = tmp_path / "c.log"
    assert mr.measured_refs(log) is None
    log.write_text("x\n  a : mesure à recopier : ref_length_m = 100 ; ref_gain_m = 10\n", encoding="utf-8")
    assert mr.measured_refs(log) == (100, 10)
    assert mr.has_refs("ref_length_m = 1\n") and not mr.has_refs("# ref_length_m dans un commentaire\n")


# ------------------------------------------------------------------------------------- livrer (lot MR5)

RECETTE = '''# Recette écrite par le skill nouvelle-route.
name = "Corniche"
side = "depuis A"
waypoints = [
  [43.4243, 6.7660],
  [43.5088, 6.9391],
]
ref_length_m = 1
tags = ["cote", "ligne"]
'''


def test_delivered_recipe_puts_measured_refs_after_waypoints():
    out = mr.delivered_recipe(RECETTE, 29500, 230, "Livrée.")
    lines = out.splitlines()
    assert lines[0] == "# Livrée."
    assert "ref_length_m = 1" not in out
    i = lines.index("]")
    assert lines[i + 1: i + 3] == ["ref_length_m = 29500", "ref_gain_m = 230"]
    assert lines[-1] == 'tags = ["cote", "ligne"]'


def test_delivered_recipe_needs_waypoints():
    with pytest.raises(ValueError):
        mr.delivered_recipe('name = "x"\n', 1000, 10, "n")


def test_measure_value_rounds_like_the_compiler():
    assert mr.measure_value(29536) == 29500 and mr.measure_value(237) == 240 and mr.measure_value(3) == 10


def _deliverable(tmp_path, etat):
    pack = _pack(tmp_path, ("corniche",))
    (pack.recettes / "corniche.toml").write_text(RECETTE, encoding="utf-8")
    mr.save_status(pack, {"corniche": {"etat": etat, "tours": 0, "passage": "2026-12-08_0900"}})
    return pack


@pytest.mark.parametrize("etat", ["À RELIRE", "DOUTE", "ÉCHEC", "ENVIRONNEMENT"])
def test_livrer_refuses_a_route_not_accepted(tmp_path, capsys, etat):
    pack = _deliverable(tmp_path, etat)
    called = []
    assert mr.cmd_livrer(pack, "corniche", "routes_du_monde", essai=True,
                         measure=lambda *a: called.append(a) or (1000, 10, "")) == 1
    assert not called and "captures acceptées" in capsys.readouterr().out


def test_livrer_refuses_unknown_pack_and_existing_name(tmp_path, capsys):
    pack = _deliverable(tmp_path, "PRÊTE")
    assert mr.cmd_livrer(pack, "corniche", "pas_de_pack", essai=True, measure=lambda *a: (1000, 10, "")) == 1
    assert "pack inconnu" in capsys.readouterr().out
    (pack.recettes / "alpe_d_huez.toml").write_text(RECETTE, encoding="utf-8")
    mr.save_status(pack, {"alpe_d_huez": {"etat": "PRÊTE"}})
    assert mr.cmd_livrer(pack, "alpe_d_huez", "routes_du_monde", essai=True, measure=lambda *a: (1000, 10, "")) == 1
    assert "existe déjà" in capsys.readouterr().out


def test_livrer_essai_shows_the_recipe_without_git(tmp_path, capsys, monkeypatch):
    pack = _deliverable(tmp_path, "PRÊTE")
    monkeypatch.setattr(mr, "git", lambda *a: pytest.fail("pas de git en essai"))
    seen = []

    def measure(recipe, pack_toml, rid, work, project):
        seen.append(pack_toml)
        return 29500, 230, "89 % en voie rapide"
    assert mr.cmd_livrer(pack, "corniche", "routes_du_monde", essai=True, measure=measure) == 0
    out = capsys.readouterr().out
    assert seen[0].parent.name == "routes_du_monde"          # relief du pack visé, pas celui de « Mes routes »
    assert "ref_length_m = 29500" in out and "passage 2026-12-08_0900" in out and "voie rapide" in out


def test_livrer_network_failure_is_not_delivered(tmp_path, capsys):
    pack = _deliverable(tmp_path, "PRÊTE")

    def measure(*a):
        raise RuntimeError("réseau indisponible")
    assert mr.cmd_livrer(pack, "corniche", "routes_du_monde", essai=True, measure=measure) == 1
    assert "pas livrée" in capsys.readouterr().out


# -------------------------------------------------------------------------------------- creer (lot MR5)

def _geo(q, country=None):
    assert country == "fr", country                # recherche limitée au pays annoncé (lot MR12)
    return {"Port A": (43.42424, 6.76543, "Port A, Ville"), "Col B": (43.5, 6.9, "Col B")}.get(q)


def _pre(code, controles=(), mesures=None):
    def run(src, rid, out, project):
        assert (src / "pack.toml").is_file() and (src / f"{rid}.toml").is_file()
        return code, {"controles": list(controles), "mesures": mesures or {"length_m": 29536, "gain_m": 237}}, "fin"
    return run


def _creer(pack, code=0, controles=(), **kw):
    args = dict(rid="corniche", name='Corniche "d\'Or"', lieux=["Port A", "Col B"], region="Var", country="France",
                tags=["cote", "ligne"], geocode=_geo, precheck=_pre(code, controles), find_country=lambda c: "fr",
                wait=lambda p: True)
    args.update(kw)
    return mr.cmd_creer(pack, **args)


def test_creer_writes_recipe_and_ranks_it(tmp_path, capsys):
    pack = _pack(tmp_path, ())
    alert = {"code": "voies", "etat": "alerte", "raison": "89 % en voie rapide"}
    assert _creer(pack, controles=[alert]) == 0
    text = (pack.recettes / "corniche.toml").read_text(encoding="utf-8")
    assert "waypoints = [[43.4242, 6.7654], [43.5000, 6.9000]]" in text
    assert 'name = "Corniche \\"d\'Or\\""' in text and 'side = "depuis Port A"' in text
    assert "ref_length_m" not in text and "Lieux : Port A ; Col B." in text
    assert mr.read_list(pack.a_construire) == ["corniche"]
    st = mr.load_status(pack)["corniche"]
    assert st["etat"] == "À FAIRE" and st["tours"] == 0 and "voie rapide" in st["raison"]
    assert "29.5 km" in capsys.readouterr().out


def test_creer_accepts_coordinates_and_refuses_bad_input(tmp_path):
    pack = _pack(tmp_path, ())
    assert _creer(pack, lieux=["43.1,6.2", "Col B"], geocode=lambda q, country=None: pytest.fail(q) if q != "Col B" else _geo(q, country)) == 0
    assert _creer(pack, rid="Corniche-É") == 2
    assert _creer(pack, rid="autre", tags=["côte"]) == 2
    assert _creer(pack, rid="autre", lieux=["Port A"]) == 2
    assert _creer(pack, rid="autre", lieux=["Port A", "Nulle part"]) == 1
    assert _creer(pack) == 2                       # existe déjà : passer par --correction
    assert not (pack.recettes / "autre.toml").exists()


def test_creer_refusal_then_two_corrections_then_blocked(tmp_path, capsys):
    pack = _pack(tmp_path, ())
    refus = [{"code": "proximite", "etat": "refus", "raison": "point 2 à 357 m de toute route"}]
    assert _creer(pack, code=1, controles=refus) == 1
    assert mr.load_status(pack)["corniche"]["etat"] == "REFUSÉE" and not mr.read_list(pack.a_construire)
    assert _creer(pack, code=1, controles=refus, correction="point 2 déplacé sur le quai") == 1
    assert _creer(pack, code=1, controles=refus, correction="point 2 retiré") == 1
    st = mr.load_status(pack)["corniche"]
    assert st["etat"] == "BLOQUÉE" and st["tours"] == 2
    text = (pack.recettes / "corniche.toml").read_text(encoding="utf-8")
    assert "Tour de correction 1" in text and "Tour de correction 2" in text
    assert _creer(pack, correction="encore") == 1 and "propriétaire" in capsys.readouterr().out


def test_creer_network_is_ranked_and_essai_writes_nothing(tmp_path):
    pack = _pack(tmp_path, ())
    assert _creer(pack, essai=True) == 0 and not (pack.recettes / "corniche.toml").exists()
    assert _creer(pack, code=3) == 0
    assert mr.load_status(pack)["corniche"]["etat"] == "RÉSEAU" and mr.read_list(pack.a_construire) == ["corniche"]


# ------------------------------------------------------------------------------- améliorations (lot MR12, 10/12)

def test_creer_refuses_unknown_country_and_waits_for_a_passage(tmp_path, capsys):
    """Sa Calobra trouvée à Collioure (9/12) : la recherche est limitée au pays annoncé, un pays inconnu est une
    demande invalide. Un passage en cours (verrou) : « creer » attend, et abandonne après l'attente maximale."""
    pack = _pack(tmp_path, ())
    assert _creer(pack, find_country=lambda c: None) == 2 and "pays introuvable" in capsys.readouterr().out
    assert _creer(pack, wait=lambda p: False) == 1 and not (pack.recettes / "corniche.toml").exists()
    naps = []
    with mr.Lock(pack.root / ".verrou") as held:
        assert held
        assert mr.wait_for_passage(pack, max_wait_s=120, step_s=60, sleep=naps.append) is False
    assert naps == [60, 60] and "attente" in capsys.readouterr().out
    assert mr.wait_for_passage(pack, sleep=pytest.fail) is True


def test_creer_lot_runs_every_route_and_reports(tmp_path, capsys):
    pack = _pack(tmp_path, ())
    lot = tmp_path / "lot.toml"
    lot.write_text("""
[[route]]
id = "corniche"
nom = "Corniche"
lieux = ["Port A", "Col B"]
region = "Var"
pays = "France"
etiquettes = "cote,ligne"

[[route]]
id = "nulle"
nom = "Nulle"
lieux = ["Port A", "Nulle part"]
region = "Var"
pays = "France"
""", encoding="utf-8")
    seen = []

    def creer(pack, rid, *a, **kw):
        seen.append((rid, kw["tags"]))
        return _creer(pack, rid=rid, name=a[0], lieux=a[1], tags=kw["tags"], essai=kw["essai"])
    assert mr.cmd_creer_lot(pack, lot, creer=creer) == 1
    assert seen == [("corniche", ["cote", "ligne"]), ("nulle", [])]
    out = capsys.readouterr().out
    assert "corniche : rangée (À FAIRE)" in out and "nulle : refusée" in out and "1 route(s) sur 2" in out
    lot.write_text('[[route]]\nid = "x"\n', encoding="utf-8")
    assert mr.cmd_creer_lot(pack, lot) == 2


def test_recapturer_redoes_checks_without_building(tmp_path):
    """Captures de Lavaux en échec pour une raison extérieure (10/12) : contrôles et images refaits sur le monde
    rangé dans paquet/, sans construction ; la liste « à construire » ne change pas."""
    pack = _pack(tmp_path, ("crete", "autre"))
    run, calls = _fake_runner(tmp_path)
    mr.Builder(pack, tmp_path / "p1", runner=run, env={}, has_precheck=False, has_prefetch=False).build_route("crete")
    calls.clear()
    b = mr.Builder(pack, tmp_path / "p2", runner=run, env={}, has_precheck=False, has_prefetch=False)
    res = b.recheck_route("crete")
    assert res.etat == "À RELIRE", res.raison
    assert [s.etape for s in res.etapes] == ["pack-check", "sol", "points du tour", "route à l'image",
                                             "verdict du tour", "captures"]
    assert not any(c for c in calls if "route-pack-build" in c or "build" in c)
    assert b.recheck_route("autre").etat == "ÉCHEC"                     # jamais construite
    t0 = dt.datetime(2026, 12, 3, 21, 0, tzinfo=PARIS)

    class Rechecker(FakeBuilder):
        def recheck_route(self, rid):
            self.seen.append(("images", rid))
            return mr.RouteResult(rid, etat="À RELIRE")
    fb = Rechecker({})
    assert mr.cmd_construire(pack, now=_clock(t0), builder_factory=fb, pgrep=_no_proc, do_push=False,
                             checks_only=["crete"]) == 0
    assert fb.seen == [("images", "crete")] and mr.read_list(pack.a_construire) == ["crete", "autre"]
    assert mr.load_status(pack)["crete"]["etat"] == "À RELIRE"
    assert mr.cmd_construire(pack, now=_clock(t0), builder_factory=fb, pgrep=_no_proc, do_push=False,
                             checks_only=["autre"]) == 1                 # pas de monde construit


def test_contact_only_capture_failure_goes_to_review(tmp_path):
    """Baie de Somme, 11/12 : seul échec des captures, une moto qui frôle le cycliste (contact de la circulation,
    défaut du jeu suivi par la série AS) ; la route passe à la relecture avec une note. Un autre échec compte."""
    pack = _pack(tmp_path, ("crete",))
    run, _ = _fake_runner(tmp_path)

    def contact(cmd, log, timeout_s, env, extra=""):
        code, late = run(cmd, log, timeout_s, env)
        if Path(cmd[1]).name == "sim_bench.py":
            log.write_text("[ÉCHEC] décor : aucun contact sur la route : 1 (dernier : moto / cycliste à 0 m)\n" + extra
                           + "RÉSULTAT : ÉCHEC (1 vérification(s))\n", encoding="utf-8")
            return 1, False
        return code, late
    res = mr.Builder(pack, tmp_path / "p1", runner=contact, env={}, has_precheck=False,
                     has_prefetch=False).build_route("crete")
    assert res.etat == "À RELIRE" and "contact de la circulation" in res.raison and "moto" in res.raison
    res = mr.Builder(pack, tmp_path / "p2", runner=lambda *a: contact(*a, extra="[ÉCHEC] pire image : 140 ms\n"),
                     env={}, has_precheck=False, has_prefetch=False).recheck_route("crete")
    assert res.etat == "ÉCHEC"


def test_creer_writes_target_length_and_keeps_it_on_correction(tmp_path):
    """Longueur visée et aller-retour voulu écrits dans la recette, gardés au tour de correction (10/12)."""
    pack = _pack(tmp_path, ())
    refus = [{"code": "aller_retour", "etat": "refus", "raison": "la route refait 4,7 km sur la même chaussée"}]
    assert _creer(pack, code=1, controles=refus, target_km=30) == 1
    path = pack.recettes / "corniche.toml"
    assert "longueur_visee_km = 30" in path.read_text(encoding="utf-8")
    assert "aller_retour" not in path.read_text(encoding="utf-8")
    assert _creer(pack, correction="point 2 retiré (aller-retour)", out_and_back=True) == 0
    text = path.read_text(encoding="utf-8")
    assert "longueur_visee_km = 30" in text and "aller_retour = true" in text
    assert "Tour de correction 1" in text


def test_lot_passes_target_length(tmp_path):
    pack = _pack(tmp_path, ())
    seen = []
    lot = tmp_path / "lot.toml"
    lot.write_text('[[route]]\nid = "a"\nnom = "A"\nlieux = ["Port A", "Col B"]\nregion = "Var"\npays = "France"\n'
                   'longueur_km = 30\n', encoding="utf-8")
    assert mr.cmd_creer_lot(pack, lot, creer=lambda *a, **k: seen.append(k) or 0) == 0
    assert seen[0]["target_km"] == 30 and seen[0]["out_and_back"] is None


def test_builder_prefetch_refusal_is_not_network(tmp_path):
    """route-prefetch rend 1 pour une recette refusée : REFUSÉE, pas RÉSEAU ; sans reprise différée (10/12)."""
    pack = _pack(tmp_path, ("crete",))
    calls = []

    def run(cmd, log, timeout, env):
        calls.append(cmd)
        log.write_text("crete : REFUSÉE : point 2 de la recette hors de toute route permise\n", encoding="utf-8")
        return 1, False
    res = mr.Builder(pack, tmp_path / "p", runner=run, env={}, has_precheck=True, has_prefetch=True
                     ).build_route("crete")
    assert res.etat == "REFUSÉE" and "hors de toute route" in res.raison and len(calls) == 1
    assert calls[0][calls[0].index("--reprises-differees") + 1] == "0"
    res = mr.Builder(pack, tmp_path / "p2", runner=lambda *a: (3, False), env={}, has_precheck=True,
                     has_prefetch=True).build_route("crete")
    assert res.etat == "RÉSEAU"


def test_saturday_window_can_be_lifted(monkeypatch):
    """MR17 (12/12) : pas de manche ce samedi, le propriétaire libère le PC (« construire --sans-samedi »)."""
    sat = dt.datetime(2026, 12, 12, 8, 15, tzinfo=PARIS)
    assert mr.saturday_reason(sat, 120) is not None
    monkeypatch.setenv("OPENRIDE_SANS_SAMEDI", "1")
    assert mr.saturday_reason(sat, 120) is None
    assert mr.saturday_reason(sat.replace(hour=10), 0) is None


def test_correction_keeps_the_description(tmp_path):
    """MR17 (12/12, Moselle) : un tour de correction sans --description garde celle de la recette."""
    pack = _pack(tmp_path, ())
    assert _creer(pack, code=0) == 0
    path = pack.recettes / "corniche.toml"
    path.write_text(re.sub(r"(?m)^description = .*$", 'description = "Une phrase écrite à la main."',
                           path.read_text(encoding="utf-8")), encoding="utf-8")
    assert _creer(pack, code=0, correction="point 2 déplacé") == 0
    assert 'description = "Une phrase écrite à la main."' in path.read_text(encoding="utf-8")


def test_far_leg_catches_a_namesake_on_another_island():
    """Kona (12/12) : « Waikoloa Beach » trouvé à Maui, à plus de 100 km du point précédent."""
    kona, airport, maui = (19.64, -155.99), (19.74, -156.04), (20.95, -156.0)
    assert mr.far_leg([kona, airport], 35) is None
    i, km = mr.far_leg([kona, airport, maui], 35)
    assert i == 2 and km > 100
    assert mr.far_leg([kona, maui], None)[0] == 1    # 100 km sans longueur visée


# --- relancer : un passage hors de l'icône, d'un seul geste (MR24) --------------------------------------------

def test_relancer_waits_for_the_pc_holds_the_other_benches_then_gives_the_pc_back(tmp_path, monkeypatch):
    pack = _pack(tmp_path, ("crete",))
    flag = tmp_path / "ROUTES_EN_COURS"
    monkeypatch.setenv("MES_ROUTES_DRAPEAU", str(flag))
    answers = iter(["un banc tourne", "un banc tourne", None])
    slept, calls = [], []

    def construire(p, **kw):
        calls.append((kw.get("checks_only"), flag.exists()))
        return 0

    code = mr.cmd_relancer(pack, recapture=["autre"], sleep=slept.append, busy=lambda: next(answers),
                           construire=construire)
    assert code == 0 and slept == [60.0, 60.0]
    assert calls == [(None, True), (["autre"], True)]      # construit, puis recapture, drapeau posé tout du long
    assert not flag.exists()


def test_relancer_gives_the_pc_back_after_a_crash_and_starts_nothing_on_a_busy_pc(tmp_path, monkeypatch):
    pack = _pack(tmp_path, ("crete",))
    flag = tmp_path / "ROUTES_EN_COURS"
    monkeypatch.setenv("MES_ROUTES_DRAPEAU", str(flag))

    def crash(p, **kw):
        raise RuntimeError("numpy absent")

    with pytest.raises(RuntimeError):
        mr.cmd_relancer(pack, busy=lambda: None, construire=crash)
    assert not flag.exists()                                # 13/12 : drapeau resté après un échec
    started = []
    code = mr.cmd_relancer(pack, sleep=lambda s: None, busy=lambda: "le jeu tourne", max_wait_s=120,
                           construire=lambda p, **kw: started.append(1) or 0)
    assert code == 1 and not started and not flag.exists()


def test_external_pc_check_is_a_command_of_the_machine(monkeypatch):
    import subprocess
    monkeypatch.delenv("MES_ROUTES_PC_LIBRE", raising=False)
    assert mr.external_busy() is None
    monkeypatch.setenv("MES_ROUTES_PC_LIBRE", "pc_libre.sh 1")
    done = lambda code, out="": lambda cmd, timeout_s: subprocess.CompletedProcess(cmd, code, out, "")
    assert mr.external_busy(run=done(0)) is None
    assert "occupé" in mr.external_busy(run=done(1, "banc #1429 en cours"))


def test_external_pc_check_that_waits_is_stopped_with_its_children(monkeypatch):
    """14/12 : un script qui attend le PC libre et compte mes_routes.py ne rendait jamais la main."""
    monkeypatch.setenv("MES_ROUTES_PC_LIBRE", "sleep 30 & sleep 30")
    monkeypatch.setattr(mr, "EXTERNAL_CHECK_TIMEOUT_S", 0.3)
    assert "ne répond pas" in mr.external_busy()
    monkeypatch.setenv("MES_ROUTES_PC_LIBRE", "true")
    assert mr.external_busy() is None


def test_fumee_builds_a_short_repo_route_in_a_throwaway_pack(tmp_path):
    seen = {}

    def construire(pack, **kw):
        seen["todo"] = mr.read_list(pack.a_construire)
        seen["recipe"] = (pack.recettes / "fumee.toml").read_text(encoding="utf-8")
        seen["push"] = kw.get("do_push")
        mr.save_status(pack, {"fumee": {"etat": seen.get("etat", "À RELIRE"), "raison": "sol : 3 échecs"}})
        return 0

    assert mr.SMOKE_RECIPE.is_file()
    assert mr.cmd_fumee(construire=construire, work=tmp_path / "ok") == 0
    assert seen["todo"] == ["fumee"] and "waypoints" in seen["recipe"] and seen["push"] is False
    assert not (tmp_path / "ok").exists()                    # pack jetable effacé
    seen["etat"] = "ÉCHEC"
    assert mr.cmd_fumee(construire=construire, work=tmp_path / "ko") == 1
    assert (tmp_path / "ko" / "MesRoutes" / "statut.json").is_file()   # gardé pour lire les journaux


def test_relancer_fumee_runs_the_smoke_build_and_not_the_list(tmp_path):
    pack = _pack(tmp_path, ("crete",))
    built = []
    code = mr.cmd_relancer(pack, busy=lambda: None, construire=lambda p, **kw: built.append(1) or 0, smoke=lambda: 1)
    assert code == 1 and not built
