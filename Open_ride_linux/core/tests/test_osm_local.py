"""Carte OpenStreetMap locale de « Mes routes » (lot MR18, 12/12 : overpass-api.de a banni nos requêtes)."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ol = _load("osm_local", ROOT / "scripts" / "osm_local" / "osm_local.py")
mr = _load("mes_routes_ol", ROOT / "scripts" / "mes_routes.py")


def _square(w, s, e, n):
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


def test_smallest_geofabrik_region_holding_the_rectangle_is_picked():
    index = {"features": [
        {"geometry": _square(-10, 35, 30, 70), "properties": {"id": "europe", "urls": {"pbf": "u/europe.osm.pbf"}}},
        {"geometry": _square(3, 50, 8, 54), "properties": {"id": "netherlands", "urls": {"pbf": "u/nl.osm.pbf"}}},
        {"geometry": _square(4.5, 52.2, 5.3, 53.0), "properties": {"id": "noord-holland",
                                                                   "urls": {"pbf": "u/nh.osm.pbf"}}},
        {"geometry": None, "properties": {"id": "vide", "urls": {}}},
    ]}
    assert ol.pick_region(index, (52.4, 4.9, 52.6, 5.1))["id"] == "noord-holland"
    # rectangle à cheval sur la limite de la province : le pays entier
    assert ol.pick_region(index, (52.1, 4.9, 52.6, 5.1))["id"] == "netherlands"


def test_rectangle_has_the_margin_in_kilometres():
    s, w, n, e = ol.bbox_of([(45.0, 6.0), (45.1, 6.1)], 15.0)
    assert abs((45.0 - s) * 111 - 15) < 0.1 and abs((n - 45.1) * 111 - 15) < 0.1
    assert w < 6.0 - 0.18 and e > 6.1 + 0.18   # plus large en longitude qu'en latitude à 45°


def test_ready_zone_is_reused_when_it_holds_the_new_rectangle(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    z = tmp_path / "zones" / "r"
    (z / "db").mkdir(parents=True)
    (z / "db" / "nodes.map").write_bytes(b"")
    (z / "zone.json").write_text(json.dumps({"rectangle": [45.0, 6.0, 46.0, 7.0], "region": "x",
                                             "extrait_du": "2026-12-12"}))
    monkeypatch.setattr(ol, "ensure_image", lambda: (_ for _ in ()).throw(AssertionError("pas de reconstruction")))
    assert ol.preparer("r", bbox=(45.2, 6.2, 45.8, 6.8)) == z


def test_old_region_extracts_are_deleted(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    (tmp_path / "regions").mkdir()
    old, new = tmp_path / "regions" / "a-latest.osm.pbf", tmp_path / "regions" / "b-latest.osm.pbf"
    old.write_bytes(b"x")
    new.write_bytes(b"x")
    os.utime(old, (0, 0))
    ol.purge_regions()
    assert not old.exists() and new.exists()


def test_local_map_is_the_default_unless_servers_are_named(monkeypatch):
    monkeypatch.setattr(mr.shutil, "which", lambda name: "/usr/bin/docker")
    assert mr.osm_local_default({}) is True
    assert mr.osm_local_default({"OPENRIDE_OVERPASS_URLS": "https://x/api"}) is False
    assert mr.osm_local_default({"OPENRIDE_OSM_LOCAL": "0"}) is False
    monkeypatch.setattr(mr.shutil, "which", lambda name: None)
    assert mr.osm_local_default({}) is False


def test_builder_prepares_and_serves_the_local_map_before_the_network_steps(tmp_path):
    pack = mr.Pack(tmp_path / "MesRoutes")
    pack.recettes.mkdir(parents=True)
    (pack.recettes / "r.toml").write_text('name = "R"\n', encoding="utf-8")
    seen = []

    def run(cmd, log, timeout_s, env):
        seen.append((" ".join(cmd[1:3]), env.get("OPENRIDE_OVERPASS_URLS")))
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("carte : panne\n" if "preparer" in cmd else "")
        return (1 if "preparer" in cmd else 0), False

    b = mr.Builder(pack, tmp_path / "p", runner=run, env={"OPENRIDE_OSM_LOCAL": "1"}, has_precheck=True,
                   has_prefetch=True)
    res = b.build_route("r")
    assert res.etat == "RÉSEAU" and "carte locale" in res.raison
    assert [s[0].split()[-1] for s in seen] == ["preparer", "arreter"]   # rien vers Overpass, serveur arrêté


def test_local_map_failure_in_creer_is_a_network_state(tmp_path, monkeypatch):
    monkeypatch.setattr(mr, "osm_local_default", lambda env: True)

    class R:
        def __init__(self, code, out=""):
            self.returncode, self.stdout, self.stderr = code, out, ""

    calls = []

    def run(cmd, **kw):
        calls.append(cmd[2] if len(cmd) > 2 else cmd[-1])
        return R(1, "aucune région Geofabrik ne contient le rectangle\n") if "preparer" in cmd else R(0)

    code, data, last = mr.run_precheck(tmp_path, "r", tmp_path / "o", tmp_path, run=run)
    assert code == 3 and "Geofabrik" in last
    assert "route-precheck" not in calls


def test_kept_tag_keys_cover_every_compiler_query():
    """La couche proche ne garde que les clés de `CLES` : une requête du compilateur sur une autre clé serait vide."""
    import re
    src = ROOT / "compiler" / "src" / "openride_compiler"
    used = {m for f in src.glob("*.py") if f.name != "fake_osm.py"
            for m in re.findall(r'(?:node|way|relation|nwr)\["([a-z:_]+)"', f.read_text(encoding="utf-8"))}
    assert used and used <= set(ol.CLES), used - set(ol.CLES)
