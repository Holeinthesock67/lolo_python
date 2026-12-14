"""Pré-contrôle des recettes sans le jeu (lot NR1) et tenue au réseau (lot NR2), sans réseau.

Graphe routier synthétique et MNT de test `plane` (5 % vers le nord), comme `test_route_recipe.py`.
"""

from __future__ import annotations

import io
import json
import re
import urllib.error
from pathlib import Path

import numpy as np
import pytest

from conftest import ORIGIN, plane
from openride_compiler import cli
from openride_compiler import osm
from openride_compiler import route_precheck as PC
from openride_compiler import route_recipe as rr
from openride_compiler.elevation import SyntheticProvider
from openride_compiler.errors import EXIT_NETWORK, CacheMissError, NetworkError
from test_route_recipe import at, fetcher, recipe, two_roads, way

PROVIDER = SyntheticProvider(*ORIGIN, plane)
QUIET = lambda msg: None   # noqa: E731
COORD = re.compile(r"\d+\.\d{3,}")          # une coordonnée écrite (degrés à 3 décimales ou plus)


def check(tmp_path: Path, response: dict | None = None, provider=PROVIDER, zones=(), **kw) -> PC.PrecheckResult:
    r = rr.load_recipe(recipe(tmp_path, **kw))
    return PC.precheck_recipe(r, fetcher(response or two_roads()), provider, zones=list(zones))


def states(res: PC.PrecheckResult) -> dict[str, str]:
    out: dict[str, str] = {}
    for c in res.controles:   # le pire état d'un code
        if out.get(c.code) != PC.REFUSE:
            out[c.code] = c.etat if out.get(c.code) != PC.ALERT or c.etat == PC.REFUSE else PC.ALERT
    return out


# --- NR1 : contrôles -----------------------------------------------------------------------------------------

def test_good_recipe_is_accepted_with_measures(tmp_path: Path) -> None:
    res = check(tmp_path)
    assert res.statut == PC.STATUS_OK, res.summary()
    assert res.mesures["length_m"] == pytest.approx(2000, abs=5)
    assert res.mesures["gain_m"] == pytest.approx(100, abs=3)
    assert res.mesures["pente_max_pct"] == pytest.approx(5.0, abs=0.5)
    assert res.mesures["source_altitude"] == "gpx"
    assert states(res)["source_altitude"] == PC.OK and states(res)["tunnels"] == PC.OK


def _tunnel_world():
    """Tunnel de 400 m (km 0,8 à 1,2) sous une montagne de 300 m : le cas d'Irohazaka le 3/12."""
    coords = {1: at(0), 2: at(800), 3: at(1200), 9: at(2000)}
    ways = [way(10, [1, 2], coords), way(11, [2, 3], coords, tunnel="yes"), way(12, [3, 9], coords)]

    def bump(x, z):
        north = -np.asarray(z, dtype=float)
        return plane(x, z) + np.where((north > 850.0) & (north < 1150.0), 300.0, 0.0)
    return {"elements": ways}, SyntheticProvider(*ORIGIN, bump)


def test_altitude_source_switch_is_refused_like_irohazaka(tmp_path: Path) -> None:
    response, provider = _tunnel_world()
    res = check(tmp_path, response, provider)
    st = states(res)
    assert res.statut == PC.STATUS_REFUSED
    assert st["source_altitude"] == PC.REFUSE
    reason = next(c.raison for c in res.controles if c.code == "source_altitude")
    assert "MNT pour toute la route" in reason and "tunnel" in reason and "du km 0,9 au km 1,1" in reason
    assert res.mesures["source_altitude"] == "mnt" and res.mesures["gain_mnt_m"] > 300
    assert st["pente"] == PC.REFUSE          # le profil du MNT passe la montagne
    assert st["tunnels"] == PC.ALERT          # 20 % de la route en tunnel
    assert st["reference"] == PC.OK           # le GPX, lui, avait le bon dénivelé


def test_short_tunnel_keeps_gpx_altitude(tmp_path: Path) -> None:
    coords = {1: at(0), 2: at(950), 3: at(1030), 9: at(2000)}
    ways = [way(10, [1, 2], coords), way(11, [2, 3], coords, tunnel="yes"), way(12, [3, 9], coords)]

    def bump(x, z):
        north = -np.asarray(z, dtype=float)
        return plane(x, z) + np.where((north > 960.0) & (north < 1020.0), 300.0, 0.0)
    res = check(tmp_path, {"elements": ways}, SyntheticProvider(*ORIGIN, bump))
    assert states(res)["source_altitude"] == PC.OK, res.summary()
    assert res.mesures["tunnels"] == 1 and res.mesures["tunnel_max_m"] == pytest.approx(80, abs=15)


@pytest.mark.parametrize("length,gain,needle", [(2600.0, 100.0, "longueur"), (2000.0, 160.0, "dénivelé")])
def test_wrong_reference_is_refused_in_words(tmp_path: Path, length: float, gain: float, needle: str) -> None:
    res = check(tmp_path, length=length, gain=gain)
    assert res.statut == PC.STATUS_REFUSED
    assert re.search(rf"{needle} \d+ m au lieu de", res.summary())


def test_steep_route_is_refused(tmp_path: Path) -> None:
    steep = SyntheticProvider(*ORIGIN, lambda x, z: 1000.0 - 0.30 * np.asarray(z, dtype=float))
    res = check(tmp_path, provider=steep, gain=600.0)
    assert states(res)["pente"] == PC.REFUSE and re.search(r"pente maximale 30,\d %", res.summary())


def test_moderately_steep_route_is_an_alert(tmp_path: Path) -> None:
    steep = SyntheticProvider(*ORIGIN, lambda x, z: 1000.0 - 0.20 * np.asarray(z, dtype=float))
    res = check(tmp_path, provider=steep, gain=400.0)
    assert res.statut == PC.STATUS_ALERT and states(res)["pente"] == PC.ALERT


def test_waypoint_off_road_names_the_point_not_its_coordinates(tmp_path: Path) -> None:
    res = check(tmp_path, end_north=2600.0)     # arrivée 600 m au-delà de la fin de la route
    assert res.statut == PC.STATUS_REFUSED
    assert "point 2 de la recette hors de toute route permise" in res.summary()
    assert not COORD.search(json.dumps(res.as_dict(), ensure_ascii=False))


def test_no_path_is_refused_with_leg_number(tmp_path: Path) -> None:
    coords = {1: at(0), 2: at(900), 3: at(1100), 9: at(2000)}
    res = check(tmp_path, {"elements": [way(10, [1, 2], coords), way(11, [3, 9], coords)]})
    assert "aucun chemin routier permis entre le point 1 et le point 2" in res.summary()


def test_fast_roads_and_detour_are_alerts(tmp_path: Path) -> None:
    coords = {1: at(0), 3: at(0, 3000), 4: at(2000, 3000), 9: at(2000)}
    res = check(tmp_path, {"elements": [way(11, [1, 3, 4, 9], coords, highway="primary")]}, length=8000.0)
    st = states(res)
    assert st["voies"] == PC.ALERT and st["detour"] == PC.ALERT and res.statut == PC.STATUS_ALERT


def test_private_zone_is_refused_without_saying_where(tmp_path: Path) -> None:
    lat, lon = at(1000)
    res = check(tmp_path, zones=[(lat, lon, 0.2)])
    assert res.statut == PC.STATUS_REFUSED and states(res)["vie_privee"] == PC.REFUSE
    assert not COORD.search(json.dumps(res.as_dict(), ensure_ascii=False))
    assert PC.private_zones(f"zone: {lat:.4f}, {lon:.4f}, 0.2  # maison\nautre\n") == [
        (round(lat, 4), round(lon, 4), 0.2)]


def test_length_budget(tmp_path: Path) -> None:
    r = rr.load_recipe(recipe(tmp_path))
    res = PC.precheck_recipe(r, fetcher(two_roads()), PROVIDER, length_km=(5.0, 40.0), zones=[])
    assert states(res)["budget"] == PC.ALERT and "hors de la plage 5 à 40 km" in res.summary()


def test_reports_are_written_without_coordinates(tmp_path: Path) -> None:
    good = check(tmp_path)
    bad = check(tmp_path, length=2600.0, name="col_faux")
    PC.write_reports(tmp_path / "rapport", [good, bad], "recettes")
    batch = json.loads((tmp_path / "rapport" / "precheck.json").read_text(encoding="utf-8"))
    assert [r["statut"] for r in batch["routes"]] == ["ok", "refus"]
    one = json.loads((tmp_path / "rapport" / "col-faux" / "precheck.json").read_text(encoding="utf-8"))
    assert one["id"] == "col-faux" and {"code", "etat", "raison"} <= set(one["controles"][0])
    md = (tmp_path / "rapport" / "precheck.md").read_text(encoding="utf-8")
    assert "REFUSÉE" in md and "longueur" in md
    for f in (tmp_path / "rapport").rglob("precheck.*"):
        assert not COORD.search(f.read_text(encoding="utf-8")), f


# --- NR2 : état RÉSEAU et reprises différées -----------------------------------------------------------------

def test_network_failure_is_not_a_refusal(tmp_path: Path) -> None:
    def down(query: str) -> dict:
        raise NetworkError("Overpass injoignable")
    res = PC.precheck_safe(rr.load_recipe(recipe(tmp_path)), down, PROVIDER, zones=[])
    assert res.statut == PC.STATUS_NETWORK and "pas une faute de la recette" in res.summary()

    def missing(query: str) -> dict:
        raise CacheMissError("réponse absente du cache")
    res = PC.precheck_safe(rr.load_recipe(recipe(tmp_path)), missing, PROVIDER, zones=[])
    assert res.statut == PC.STATUS_NETWORK and "absente du cache (--offline)" in res.summary()


def test_deferred_retries_put_the_route_at_the_end_of_the_queue() -> None:
    now = [0.0]
    sleeps: list[float] = []
    calls: list[tuple[str, int]] = []

    def sleep(s: float) -> None:
        sleeps.append(s)
        now[0] += s

    def work(rid: str, attempt: int) -> PC.PrecheckResult:
        calls.append((rid, attempt))
        down = rid == "b" and attempt < 3
        return PC.PrecheckResult(rid, rid, statut=PC.STATUS_NETWORK if down else PC.STATUS_OK)

    out = PC.run_queue(["a", "b", "c"], work, (600.0, 1800.0, 5400.0), sleep=sleep, clock=lambda: now[0], log=QUIET)
    assert calls == [("a", 1), ("b", 1), ("c", 1), ("b", 2), ("b", 3)]
    assert sleeps == [600.0, 1800.0]
    assert list(out) == ["a", "b", "c"] and out["b"].statut == PC.STATUS_OK and out["b"].essais == 3


def test_deferred_retries_stop_after_the_last_delay() -> None:
    now = [0.0]

    def sleep(s: float) -> None:
        now[0] += s
    out = PC.run_queue(["a"], lambda rid, k: PC.PrecheckResult(rid, rid, statut=PC.STATUS_NETWORK), (1.0,),
                       sleep=sleep, clock=lambda: now[0], log=QUIET)
    assert out["a"].statut == PC.STATUS_NETWORK and out["a"].essais == 2


def test_parse_options() -> None:
    assert PC.parse_delays(None) == (600.0, 1800.0, 5400.0)
    assert PC.parse_delays("0") == () and PC.parse_delays("1,2") == (60.0, 120.0)
    assert PC.parse_length_range("5,40") == (5.0, 40.0) and PC.parse_length_range(None) is None
    with pytest.raises(Exception):
        PC.parse_length_range("40,5")


# --- NR2 : miroirs Overpass ----------------------------------------------------------------------------------

GOOD = json.dumps({"elements": [{"type": "node", "id": 1, "lat": 0.0, "lon": 0.0}]}).encode()


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeHttp:
    def __init__(self, answers) -> None:
        self.answers = list(answers)
        self.calls: list[str] = []

    def __call__(self, req, timeout=None):
        self.calls.append(req.full_url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return Resp(answer)


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x", code, "erreur", {}, None)


def client(tmp_path: Path, answers, sleeps=None, **kw):
    fake = FakeHttp(answers)
    return osm.OverpassClient(cache_dir=tmp_path / "osm", log=QUIET, urlopen=fake,
                              sleep=(sleeps.append if sleeps is not None else lambda s: None), **kw), fake


def test_502_switches_to_the_next_mirror_at_once(tmp_path: Path) -> None:
    sleeps: list[float] = []
    c, fake = client(tmp_path, [http_error(502), GOOD, GOOD], sleeps)
    assert c.fetch_query("q1")["elements"]
    # overpass-api.de retiré des miroirs (lot MR20 : il nous a bannis le 12/12)
    assert [osm._host(u) for u in fake.calls] == ["overpass.kumi.systems", "overpass.private.coffee"]
    assert sleeps == [] and c.mirror_switches == 1
    c.fetch_query("q2")                                  # le serveur qui a répondu passe en premier
    assert osm._host(fake.calls[-1]) == "overpass.private.coffee"
    used = []
    with osm.record_used() as used:
        c.fetch_query("q1")                              # en cache : servi sans réseau, noté pour l'archive
    assert used == [c.cache_path_for("q1")] and len(fake.calls) == 3


def test_html_error_page_switches_mirror(tmp_path: Path) -> None:
    page = (b'<?xml version="1.0"?><html><body><p>The data</p><p><strong>Error</strong>: runtime error: open64: 2 '
            b'No such file or directory /opt/osm/db//osm3s_osm_base</p></body></html>')
    logs: list[str] = []
    fake = FakeHttp([page, GOOD])
    c = osm.OverpassClient(cache_dir=tmp_path / "osm", log=logs.append, urlopen=fake, sleep=lambda s: None)
    assert c.fetch_query("q")["elements"] and len(fake.calls) == 2
    assert any("page d'erreur du serveur : Error : runtime error: open64" in m for m in logs)
    assert not c.cache_path_for("q").read_bytes().startswith(b"<")


def test_all_mirrors_down_is_a_network_error_after_backoff(tmp_path: Path) -> None:
    sleeps: list[float] = []
    n = len(osm.DEFAULT_OVERPASS_URLS) * (osm.RETRIES + 1)
    c, fake = client(tmp_path, [http_error(504)] * n, sleeps)
    with pytest.raises(NetworkError, match=f"{len(osm.DEFAULT_OVERPASS_URLS)} serveur"):
        c.fetch_query("q")
    assert len(fake.calls) == n and sleeps == [2.0, 4.0, 8.0]


def test_single_endpoint_and_env_list(tmp_path: Path, monkeypatch) -> None:
    c, fake = client(tmp_path, [GOOD], endpoint="https://seul.invalid/api/interpreter")
    c.fetch_query("q")
    assert c.endpoints == ("https://seul.invalid/api/interpreter",)
    monkeypatch.setenv(osm.OVERPASS_URLS_ENV, "https://a.invalid/i, https://b.invalid/i")
    assert osm.overpass_urls() == ("https://a.invalid/i", "https://b.invalid/i")


def test_offline_cache_miss_is_an_environment_error(tmp_path: Path) -> None:
    c, _ = client(tmp_path, [], offline=True)
    with pytest.raises(CacheMissError):
        c.fetch_query("q")


# --- commandes ---------------------------------------------------------------------------------------------

class FakeClient:
    def __init__(self, response=None, error: Exception | None = None) -> None:
        self.response, self.error = response, error

    def fetch_query(self, query: str) -> dict:
        if self.error:
            raise self.error
        return self.response or two_roads()


def test_cli_route_precheck_exit_codes_and_reports(tmp_path: Path, monkeypatch, capsys) -> None:
    src = recipe(tmp_path).parent
    monkeypatch.setattr(cli, "make_osm_client", lambda offline, log=None: FakeClient())
    out = tmp_path / "rapports"
    assert cli.main(["route-precheck", str(src), "--out", str(out)]) == 0
    assert "col-test : ACCEPTÉE" in capsys.readouterr().out
    assert (out / "col-test" / "precheck.json").is_file() and (out / "precheck.md").is_file()

    recipe(tmp_path, name="col_faux", length=2600.0)
    assert cli.main(["route-precheck", str(src), "--only", "col_faux"]) == 1
    assert "col-faux : REFUSÉE : longueur" in capsys.readouterr().out

    monkeypatch.setattr(cli, "make_osm_client", lambda offline, log=None: FakeClient(error=NetworkError("502")))
    assert cli.main(["route-precheck", str(src), "--only", "col_test", "--reprises-differees", "0"]) == EXIT_NETWORK
    assert "RÉSEAU" in capsys.readouterr().out
    assert cli.main(["route-precheck", str(src), "--only", "inconnue"]) == 1


def test_cli_route_prefetch_fills_cache_for_offline_build(tmp_path: Path, monkeypatch, capsys) -> None:
    src = recipe(tmp_path).parent
    cache = tmp_path / "osm"
    fake = FakeHttp([json.dumps(two_roads()).encode()])

    def make(offline, log=None):
        return osm.OverpassClient(cache_dir=cache, offline=offline, log=QUIET, urlopen=fake, sleep=lambda s: None)
    monkeypatch.setattr(cli, "make_osm_client", make)
    archive = tmp_path / "archive"
    assert cli.main(["route-prefetch", str(src), "--archive", str(archive)]) == 0
    assert "col-test : cache rempli" in capsys.readouterr().out
    archived = list((archive / "col-test" / "osm").glob("*.json"))
    assert len(archived) == 1 and json.loads(archived[0].read_text())["elements"]
    assert json.loads((archive / "col-test" / "precheck.json").read_text())["statut"] == "ok"
    # La nuit : pré-contrôle hors ligne sur le cache rempli, sans réseau.
    assert cli.main(["route-precheck", str(src), "--reprises-differees", "0"]) == 0
    assert len(fake.calls) == 1


# --- bilan des échecs du 4/12 : repassage, relief lu, densité du décor, couches du banc --------------------------

def test_repass_at_another_altitude_is_an_alert(tmp_path: Path) -> None:
    """Aller vers le nord, demi-tour par une boucle à l'est, retour à 10 m de l'aller : le relief (pente vers
    l'est) met les deux passages à des altitudes différentes (cas de Sevrier, Lyon et Grenoble le 28/11)."""
    coords = {1: at(0), 2: at(1000), 3: at(1000, 10), 4: at(200, 10)}
    ways = [way(10, [1, 2, 3, 4], coords, oneway="yes")]
    tilted = SyntheticProvider(*ORIGIN, lambda x, z: 1000.0 + 0.2 * np.asarray(x, dtype=float)
                               - 0.05 * np.asarray(z, dtype=float))
    r = rr.load_recipe(recipe(tmp_path, length=1810.0, gain=55.0, end_north=200.0))
    r.waypoints = [r.waypoints[0], (at(1000, 5)[0], at(1000, 5)[1]), at(200, 10)]
    res = PC.precheck_recipe(r, fetcher({"elements": ways}), tilted, zones=[])
    assert states(res)["repassage"] == PC.ALERT, res.summary()
    assert res.mesures["repassages"] >= 1


def test_repass_on_flat_ground_and_bridge_crossing_are_fine() -> None:
    pts = [at(i * 10.0) for i in range(101)] + [at(1000 - i * 10.0, 8) for i in range(1, 80)]
    s = np.concatenate(([0.0], np.cumsum([rr.haversine_m(*a, *b) for a, b in zip(pts, pts[1:])])))
    flat = np.full(len(pts), 500.0)
    off = np.zeros(len(pts), dtype=bool)
    assert PC.repass_places(pts, s, flat, off) == []
    stepped = flat + np.where(np.arange(len(pts)) > 100, 3.0, 0.0)
    assert len(PC.repass_places(pts, s, stepped, off)) == 1
    assert PC.repass_places(pts, s, stepped, np.arange(len(pts)) > 100) == []   # 2e passage sur un pont


def test_relief_fallback_is_reported(tmp_path: Path) -> None:
    class Ign:
        name, failures, disabled = "ign_rge_alti", 3, True
        fallback = PROVIDER

        def elevations(self, lat, lon):
            return PROVIDER.elevations(lat, lon)
    res = check(tmp_path, provider=Ign())
    assert res.mesures["relief"] == "ign_rge_alti" and res.mesures["relief_repli"] == "synthetic"
    assert states(res)["relief"] == PC.ALERT
    assert check(tmp_path).mesures["relief"] == "synthetic" and "relief" not in states(check(tmp_path))


def test_world_density_and_alert(tmp_path: Path) -> None:
    world = tmp_path / "r.world"
    (world / "buildings").mkdir(parents=True)
    (world / "vegetation").mkdir()
    (world / "buildings" / "chunk_0.json").write_text(json.dumps({"buildings": [{}] * 10}))
    (world / "buildings" / "chunk_3.json").write_text(json.dumps({"buildings": [{}] * 900}))
    (world / "vegetation" / "chunk_3.json").write_text(json.dumps({"areas": [{}] * 4}))
    d = PC.world_density(world)
    assert d["maisons_km_max"] == 900 and d["maisons_km_max_au_km"] == 3 and d["vegetation_km_max"] == 4
    res = PC.PrecheckResult("r", "r", mesures={"length_m": 5000})
    PC.density_controls(res, d)
    assert states(res)["densite"] == PC.ALERT and "900 maisons au km 3" in res.controles[-1].raison
    assert res.mesures["taille_world_octets_par_km"] > 0


def test_cli_route_prefetch_uses_the_night_layers(tmp_path: Path, monkeypatch, capsys) -> None:
    src = recipe(tmp_path).parent
    seen: list = []
    monkeypatch.setattr(cli, "make_osm_client", lambda offline, log=None: FakeClient())
    real = cli.cmd_build

    def spy(args):
        seen.append(args.layers)
        return real(args)
    monkeypatch.setattr(cli, "cmd_build", spy)
    out = tmp_path / "rapports"
    assert cli.main(["route-prefetch", str(src), "--layers", "route,terrain", "--out", str(out)]) == 0
    assert seen == [("route", "terrain")]
    rep = json.loads((out / "col-test" / "precheck.json").read_text(encoding="utf-8"))
    assert "taille_world_octets" in rep["mesures"] and any(c["code"] == "densite" for c in rep["controles"])


# --- Aller-retour sur la même chaussée (Camargue, 10/12) --------------------------------------------------------

def _out_and_back(tmp_path: Path, extra: str = "", pts: list | None = None, nodes: int = 7) -> PC.PrecheckResult:
    """Départ au sud, demi-tour 3 km au nord (point 2), arrivée 1 km au nord : 2 km refaits sur la même route."""
    pts = pts or [at(0), at(3000), at(1000)]
    coords = {i: at(500 * i) for i in range(nodes)}
    road = {"elements": [way(10, list(range(nodes)), coords)]}
    wps = ", ".join(f"[{la:.4f}, {lo:.4f}]" for la, lo in pts)
    path = tmp_path / "recettes" / "camargue_test.toml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(f'name = "Aller-retour"\nregion = "Gard"\ncountry = "France"\nwaypoints = [{wps}]\n'
                    f'tags = ["plat"]\n{extra}', encoding="utf-8")
    return PC.precheck_recipe(rr.load_recipe(path), fetcher(road), PROVIDER, zones=[])


def test_out_and_back_is_refused_with_the_turning_point(tmp_path: Path) -> None:
    res = _out_and_back(tmp_path)
    assert states(res)["aller_retour"] == PC.REFUSE and res.statut == PC.STATUS_REFUSED
    reason = next(c.raison for c in res.controles if c.code == "aller_retour")
    assert "au point 2" in reason and "aller_retour = true" in reason
    assert 1600 <= res.mesures["aller_retour_m"] <= 2000


def test_short_spur_is_refused_too_unless_the_recipe_wants_it(tmp_path: Path) -> None:
    """MR24 (14/12) : l'alerte du détour court (île de Ré, 11/12) a été ignorée à Varèse (centres de village, 300 à
    500 m) et à Kona (aéroport, 2,2 km). Refus qui nomme le point ; « aller_retour = true » le garde."""
    pts = [at(0), at(8000), at(6400)]                                           # 1,6 km sur 9,6 km
    res = _out_and_back(tmp_path, pts=pts, nodes=17)
    assert states(res)["aller_retour"] == PC.REFUSE and res.statut == PC.STATUS_REFUSED
    assert "point 2" in next(c.raison for c in res.controles if c.code == "aller_retour")
    assert states(_out_and_back(tmp_path, "aller_retour = true\n", pts=pts, nodes=17))["aller_retour"] == PC.OK
    village = _out_and_back(tmp_path, pts=[at(0), at(4000), at(3500)], nodes=17)   # 500 m vers un centre de village
    assert states(village)["aller_retour"] == PC.REFUSE and 150 <= village.mesures["aller_retour_m"] <= 500


def test_wanted_out_and_back_is_accepted(tmp_path: Path) -> None:
    res = _out_and_back(tmp_path, "aller_retour = true\n")
    assert states(res)["aller_retour"] == PC.OK


def test_straight_route_and_hairpins_are_not_out_and_back(tmp_path: Path) -> None:
    assert states(check(tmp_path))["aller_retour"] == PC.OK
    # Deux lacets voisins à 15 m l'un de l'autre, mais 15 m plus haut : pas la même chaussée.
    pts = [at(n) for n in range(0, 1001, 10)] + [at(n, 15) for n in range(1000, -1, -10)]
    s = np.concatenate(([0.0], np.cumsum([rr.haversine_m(*a, *b) for a, b in zip(pts, pts[1:])])))
    alt = np.arange(len(pts)) * 0.5
    assert PC.retrace(pts, s, alt)[0] == 0.0
    shared, turn = PC.retrace(pts, s, np.zeros(len(pts)))   # même altitude : aller-retour
    assert shared > 600 and turn == pytest.approx(1007, abs=20)


def test_target_length_alerts_beyond_twenty_percent(tmp_path: Path) -> None:
    assert states(check(tmp_path, longueur_visee_km=2.1))["budget"] == PC.OK
    assert states(check(tmp_path, longueur_visee_km=3.0))["budget"] == PC.ALERT
