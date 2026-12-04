"""Épingles des parcours sur le globe du menu (lot SP1, sélecteur de parcours)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from openride_compiler import demo_biomes
from openride_core.catalog import list_routes
from openride_core.demo_world import build_manifest, build_route
from openride_core.ipc_lists import route_entry_to_dict
from openride_core.route_pins import DEMO_PINS, REAL_COMPILER, pin_of

SCHEMA = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "ipc" / "routes.schema.json"


def _world(root: Path, world_id: str, compiler: str, lat: float, lon: float, library: dict | None = None) -> None:
    route = build_route(1000.0)
    manifest = build_manifest(world_id, route, library=library)
    manifest["compiler"] = {"name": compiler, "version": "1.0.0"}
    manifest["origin"] = {"lat": lat, "lon": lon, "alt_m": 700.0, "utm_zone": "32T"}
    wdir = root / f"{world_id}.world"
    wdir.mkdir(parents=True)
    (wdir / "route.json").write_text(json.dumps(route), encoding="utf-8")
    (wdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_vraie_trace_origine_arrondie_et_region() -> None:
    manifest = {"compiler": {"name": REAL_COMPILER}, "origin": {"lat": 45.05612, "lon": 6.03854}}
    pin = pin_of("alpe-d-huez", manifest, {"region": "Oisans"})
    assert pin == {"lat": 45.1, "lon": 6.0, "place": "Oisans"}


def test_pas_d_epingle_sans_vraie_origine() -> None:
    assert pin_of("velodrome", {"compiler": {"name": "openride-velodrome"}, "origin": {"lat": 45.0, "lon": 2.0}}) is None
    assert pin_of("x", {"compiler": {"name": REAL_COMPILER}}) is None
    assert pin_of("x", {"compiler": {"name": REAL_COMPILER}, "origin": {"lat": "45", "lon": 6.0}}) is None
    assert pin_of("x", {"compiler": {"name": REAL_COMPILER}, "origin": {"lat": 95.0, "lon": 6.0}}) is None
    assert pin_of("x", None) is None


def test_chaque_demonstration_du_jeu_de_base_a_son_epingle() -> None:
    """Les démonstrations du jeu de base (dont les 23 routes d'un biome) ont une épingle nommée, hors de
    l'origine fictive commune (45° N, 2° E) ; celles de recette n'en ont pas."""
    base = [name for name, _t, _w, _g, _s, game in demo_biomes.DEMO_SET if game]
    assert len(base) >= 23
    for name in base:
        pin = pin_of(name, {"compiler": {"name": demo_biomes.GENERATOR}, "origin": {"lat": 45.0, "lon": 2.0}})
        assert pin is not None, name
        assert pin["place"], name
        assert (pin["lat"], pin["lon"]) != demo_biomes.ORIGIN, name
    assert set(DEMO_PINS) - {"demo"} == set(base), "table des épingles alignée sur DEMO_SET"
    assert pin_of("demo-biomes-gravel", {"compiler": {"name": demo_biomes.GENERATOR}}) is None


def test_epingles_distinctes() -> None:
    points = [(lat, lon) for lat, lon, _ in DEMO_PINS.values()]
    assert len(set(points)) == len(points)


def test_catalogue_et_message_routes(tmp_path: Path) -> None:
    routes = tmp_path / "routes"
    gpx = tmp_path / "GPX"
    routes.mkdir()
    gpx.mkdir()
    _world(routes, "tour-du-lac-d-annecy", REAL_COMPILER, 45.89912, 6.12933, {"region": "Haute-Savoie"})
    _world(routes, "demo-savane", demo_biomes.GENERATOR, 45.0, 2.0)
    _world(routes, "velodrome", "openride-velodrome", 45.0, 2.0)
    by_id = {e.id: e for e in list_routes(routes, gpx)}
    assert by_id["tour-du-lac-d-annecy"].pin == {"lat": 45.9, "lon": 6.1, "place": "Haute-Savoie"}
    assert by_id["demo-savane"].pin["place"] == "Serengeti"
    assert by_id["velodrome"].pin is None
    assert by_id["demo"].pin is not None   # parcours de démonstration absent du disque : épingle quand même
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    items = [route_entry_to_dict(e) for e in by_id.values()]
    jsonschema.validate({"type": "routes", "v": 1, "request_cmd_id": 1, "part": 1, "parts": 1, "truncated": False,
                         "items": items}, schema)
    as_dict = {i["id"]: i for i in items}
    assert as_dict["tour-du-lac-d-annecy"]["pin"] == {"lat": 45.9, "lon": 6.1, "place": "Haute-Savoie"}
    assert "pin" not in as_dict["velodrome"]
