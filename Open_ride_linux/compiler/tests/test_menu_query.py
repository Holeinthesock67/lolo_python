"""Recherche de lieux du globe (lot W11 ; carte et régions retirées avec le monde ouvert, lot MO3)."""

from __future__ import annotations

import json

import pytest

from openride_compiler.worldgen import menu_query
from openride_compiler.worldgen.osmdb import OsmDbWriter
from openride_compiler.worldgen.store import WorldCache

LAT, LON = 44.1740, 5.2788      # sommet du Ventoux


@pytest.fixture
def cache(tmp_path) -> WorldCache:
    c = WorldCache(tmp_path / "monde", 10_000_000, dem_dir=tmp_path / "dem", log=lambda _: None)
    c.set_region("provence", "Provence", [4.2, 42.9, 7.7, 45.2])
    c.osm_db_path("provence").parent.mkdir(parents=True, exist_ok=True)
    w = OsmDbWriter(c.osm_db_path("provence"), "geofabrik", "provence")
    # Route presque droite de 3 km avec un léger zigzag de 5 m, plus une route éloignée.
    pts = [(LON + i * 0.0003, LAT + (0.00004 if i % 2 else 0.0)) for i in range(120)]
    w.add_road(1, {"highway": "tertiary"}, list(range(len(pts))), pts)
    w.add_road(2, {"highway": "motorway"}, [900, 901], [(LON, LAT), (LON + 0.01, LAT)])
    w.add_road(3, {"highway": "residential"}, [902, 903], [(LON + 0.5, LAT + 0.5), (LON + 0.51, LAT + 0.5)])
    w.add_point("n1", "mountain_pass", "Mont Ventoux", LON, LAT)
    w.add_point("n2", "village", "Bédoin", 5.18, 44.12)
    w.finish()
    c.add("brut:provence", "osm", c.osm_db_path("provence"), region="provence")
    return c


def test_search(cache) -> None:
    items = menu_query.search(cache, "ventoux")
    assert [(i["name"], i["kind"], i["cached"], i["source"]) for i in items] == [("Mont Ventoux", "mountain_pass", True, "base")]
    assert menu_query.search(cache, "bedoin")[0]["name"] == "Bédoin"
    assert menu_query.search(cache, "zzz") == []


def test_cli_outputs_one_json_line(cache, tmp_path, capsys, monkeypatch) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text(f'[open_world]\ncache_dir = "{cache.root}"\n', encoding="utf-8")
    assert menu_query.main(["--config", str(cfg), "search", "--text", "ventoux"]) == 0
    assert json.loads(capsys.readouterr().out)["items"][0]["name"] == "Mont Ventoux"
    for gone in ("map", "regions", "pin"):        # carte et régions retirées avec le monde ouvert (lot MO3)
        with pytest.raises(SystemExit):
            menu_query.main(["--config", str(cfg), gone])
