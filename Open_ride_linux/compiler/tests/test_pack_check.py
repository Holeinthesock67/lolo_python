"""Contrôle d'un pack construit, un rapport par route (plan C « Routes du monde », lot PC1), sans réseau ni Godot.

Le pack est construit comme dans `test_route_recipe.py` : graphe routier synthétique, MNT de test `plane`
(5 % vers le nord), puis rangé comme le paquet (`routes/<id>.world/`, `gpx/<dossier>/<id>.gpx`).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from openride_compiler import cli
from openride_compiler import pack_check as pc
from openride_compiler import route_recipe as rr
from openride_compiler.route_pack import install_pack
from test_route_recipe import PROVIDER, at, fetcher, recipe, two_roads


def built_pack(tmp_path: Path) -> tuple[Path, Path]:
    """Recettes (col-test mesuré, a-mesurer sans références) et pack construit avec col-test seul."""
    src = recipe(tmp_path).parent
    path = recipe(tmp_path, name="a_mesurer")
    path.write_text("\n".join(x for x in path.read_text(encoding="utf-8").splitlines() if not x.startswith("ref_"))
                    + "\n", encoding="utf-8")
    (src / "pack.toml").write_text('name = "Essai"\n', encoding="utf-8")
    target, done, _ = rr.build_pack(src, tmp_path / "travail", fetcher(two_roads()), PROVIDER, log=lambda _m: None)
    assert done == ["col-test"]
    _, _, folder = install_pack(target, tmp_path / "GPX")
    pack = tmp_path / "paquet" / "packs" / "essai"
    (pack / "gpx").mkdir(parents=True)
    shutil.copytree(folder, pack / "gpx" / folder.name)
    assert cli.main(["build", str(folder / "col-test.gpx"), "--out", str(pack / "routes"), "--layers", "route"]) == 0
    return src, pack


def by_id(report: dict) -> dict[str, dict]:
    return {r["id"]: r for r in report["routes"]}


def test_measured_route_is_accepted_and_unmeasured_one_refused(tmp_path: Path) -> None:
    src, pack = built_pack(tmp_path)
    report = pc.check_pack(src, pack, zones=[])
    routes = by_id(report)
    ok = routes["col-test"]
    assert ok["acceptee"], ok
    assert {c["name"] for c in ok["checks"]} >= {"recette", "construction", "format", "référence", "profil", "vie privée"}
    assert ok["measures"]["longueur_m"] == pytest.approx(2000, abs=20)
    assert ok["measures"]["pente_max_montee_pct"] == pytest.approx(5.0, abs=0.5)
    bad = routes["a-mesurer"]
    assert not bad["acceptee"]
    assert [c["name"] for c in bad["checks"] if not c["ok"]] == ["recette", "construction"]
    assert (report["acceptees"], report["refusees"]) == (1, 1)
    md = pc.report_markdown(report)
    assert "Col de test (col-test) : ACCEPTÉE" in md and "REFUSÉE" in md and "à refaire sur le PC" in md


def test_reference_and_profile_limits_refuse(tmp_path: Path) -> None:
    src, pack = built_pack(tmp_path)
    text = (src / "col_test.toml").read_text(encoding="utf-8").replace("ref_length_m = 2000.0", "ref_length_m = 3000.0")
    (src / "col_test.toml").write_text(text, encoding="utf-8")
    r = by_id(pc.check_pack(src, pack, max_grade_pct=4.0, zones=[]))["col-test"]
    failed = {c["name"]: c["detail"] for c in r["checks"] if not c["ok"]}
    assert "longueur" in failed["référence"]
    assert "au plus 4 %" in failed["profil"]


def test_step_in_profile_is_refused(tmp_path: Path) -> None:
    src, pack = built_pack(tmp_path)
    route_file = pack / "routes" / "col-test.world" / "route.json"
    route = json.loads(route_file.read_text(encoding="utf-8"))
    route["alt_m"][10] += 30.0                       # marche de 30 m entre deux points voisins
    route_file.write_text(json.dumps(route), encoding="utf-8")
    ok, detail, _ = pc._profile(route, 25.0)
    assert not ok and "marche" in detail


def test_private_zone_refuses_without_writing_coordinates(tmp_path: Path) -> None:
    src, pack = built_pack(tmp_path)
    lat, lon = at(1000)
    zones = pc.private_zones(f"mot\nzone: {lat}, {lon}, 0.5 # essai\nzone: invalide\n")
    assert len(zones) == 1
    report = pc.check_pack(src, pack, zones=zones)
    r = by_id(report)["col-test"]
    priv = next(c for c in r["checks"] if c["name"] == "vie privée")
    assert not priv["ok"] and not r["acceptee"] and "masquée" in priv["detail"]
    assert f"{lat:.3f}" not in json.dumps(report)


def test_cli_pack_check_writes_reports(tmp_path: Path, capsys, monkeypatch) -> None:
    src, pack = built_pack(tmp_path)
    monkeypatch.setattr(pc, "private_zones", lambda text=None: [])
    out = tmp_path / "rapport"
    assert cli.main(["pack-check", str(src), str(pack), "--out", str(out)]) == 1   # a-mesurer refusée
    printed = capsys.readouterr().out
    assert "col-test" in printed and "REFUSÉE : recette, construction" in printed
    data = json.loads((out / "rapport.json").read_text(encoding="utf-8"))
    assert data["acceptees"] == 1 and (out / "rapport.md").is_file()
    (src / "a_mesurer.toml").unlink()
    assert cli.main(["pack-check", str(src), str(pack), "--out", str(out)]) == 0
    assert cli.main(["pack-check", str(src), str(tmp_path / "absent"), "--out", str(out)]) == 1


# --- présence de la route (demande du 3/12 : « vérifie bien la présence route ») ---------------------------

def _world_route(pack: Path) -> tuple[Path, dict]:
    world = pack / "routes" / "col-test.world"
    return world, json.loads((world / "route.json").read_text(encoding="utf-8"))


def _verdicts(world: Path, route: dict) -> dict[str, tuple[bool, str]]:
    return {name: (ok, detail) for name, ok, detail in pc.road_presence(world, route)}


def _write(world: Path, layer: str, key: str, objs: list) -> None:
    (world / layer).mkdir(exist_ok=True)
    (world / layer / "chunk_0.json").write_text(json.dumps({"version": "1.0", key: objs}), encoding="utf-8")


def test_road_presence_clean_route(tmp_path: Path) -> None:
    _, pack = built_pack(tmp_path)
    v = _verdicts(*_world_route(pack))
    assert v["continuité"][0] and v["eau"][0] and v["ponts"] == (True, "aucun pont")


def test_gap_in_road_is_refused(tmp_path: Path) -> None:
    _, pack = built_pack(tmp_path)
    world, route = _world_route(pack)
    route["x"][20] += 40.0
    ok, detail = _verdicts(world, route)["continuité"]
    assert not ok and "trou" in detail


def test_road_under_lake_is_refused_unless_on_island_or_bridge(tmp_path: Path) -> None:
    _, pack = built_pack(tmp_path)
    world, route = _world_route(pack)
    zs = route["z"]
    z0, z1 = min(zs[30], zs[60]), max(zs[30], zs[60])
    top = max(route["alt_m"]) + 5.0
    lake = {"id": "w1", "kind": "lake", "level_y": top, "outer": [[-50, z0], [50, z0], [50, z1], [-50, z1]], "holes": []}
    _write(world, "water", "areas", [lake])
    ok, detail = _verdicts(world, route)["eau"]
    assert not ok and "lake w1" in detail
    lake["holes"] = [[[-60, z0 - 5], [60, z0 - 5], [60, z1 + 5], [-60, z1 + 5]]]       # île sous toute la portion
    _write(world, "water", "areas", [lake])
    assert _verdicts(world, route)["eau"][0]
    lake["holes"] = []
    _write(world, "water", "areas", [lake])
    n, ds = int(route["n"]), float(route["ds_m"])
    s_lo, s_hi = sorted((30 * ds, 60 * ds))
    deck = [[route["x"][i], route["z"][i], route["alt_m"][i]] for i in range(18, 73)]
    _write(world, "bridges", "bridges", [{"id": "b0", "s0_m": s_lo - 60, "s1_m": s_hi + 60, "points": deck}])
    v = _verdicts(world, route)
    assert v["eau"][0] and v["ponts"][0]                     # sur le pont, la route passe au-dessus du lac
    assert n > 73


def test_bridge_deck_ending_between_samples_is_accepted(tmp_path: Path) -> None:
    """Tablier du compilateur (`bridge_item`) dont la portion finit entre deux échantillons : l'échantillon d'après
    n'est pas un écart à l'axe (fumée rPLANC0, Corniche basque, 3/12 : « 5 m de l'axe » avec un pas de 5 m)."""
    import numpy as np
    from openride_compiler import bridges as BR
    _, pack = built_pack(tmp_path)
    world, route = _world_route(pack)
    ds = float(route["ds_m"])
    s = np.arange(int(route["n"])) * ds
    x, z, y = (np.asarray(route[k], dtype=float) for k in ("x", "z", "alt_m"))
    s0, s1 = 10.4 * ds, 19.6 * ds
    item = BR.bridge_item("b0", s, x, z, y, s0, s1, lambda xs, zs: np.full(np.shape(xs), -100.0))
    assert item is not None
    item["s0_m"], item["s1_m"] = s0, s1
    _write(world, "bridges", "bridges", [item])
    ok, detail = _verdicts(world, route)["ponts"]
    assert ok, detail


def test_bridge_deck_away_from_road_is_refused(tmp_path: Path) -> None:
    _, pack = built_pack(tmp_path)
    world, route = _world_route(pack)
    ds = float(route["ds_m"])
    deck = [[route["x"][i], route["z"][i], route["alt_m"][i] + 2.0] for i in range(10, 21)]
    _write(world, "bridges", "bridges", [{"id": "b0", "s0_m": 10 * ds, "s1_m": 20 * ds, "points": deck}])
    ok, detail = _verdicts(world, route)["ponts"]
    assert not ok and "pont b0" in detail and "2.00 m" in detail


def test_only_restricts_the_report(tmp_path: Path) -> None:
    """Fumée du passage final (3/12) : `--only` ne contrôle que les routes demandées."""
    src, pack = built_pack(tmp_path)
    report = pc.check_pack(src, pack, zones=[], only=["col_test"])
    assert [r["id"] for r in report["routes"]] == ["col-test"] and report["refusees"] == 0


def test_held_route_not_built_is_skipped_not_refused(tmp_path: Path) -> None:
    """Route gardée hors du paquet (`hors_paquet`, 3/12) et donc pas construite : ni refusée ni contrôlée."""
    src, pack = built_pack(tmp_path)
    (src / "a_mesurer.toml").unlink()
    recipe(tmp_path, name="refusee", hors_paquet="sol refusé")
    report = pc.check_pack(src, pack, zones=[])
    assert report["hors_paquet"] == ["refusee"] and report["refusees"] == 0
    assert "Hors du paquet (refusées, à corriger) : refusee" in pc.report_markdown(report)


def test_river_surface_is_read_at_the_road_not_at_its_median(tmp_path: Path) -> None:
    """Rivière en surface (format 1.10) qui descend le long du cours : la route qui la traverse est jugée sur la
    surface locale (`outer_y`), pas sur la médiane `level_y` (Cabo de Gata, rPLANC6 du 4/12)."""
    _, pack = built_pack(tmp_path)
    world, route = _world_route(pack)
    zs, alt = route["z"], route["alt_m"]
    z0, z1 = min(zs[40], zs[42]), max(zs[40], zs[42])
    road = float(alt[41])
    outer = [[-50, z0], [50, z0], [50, z1], [-50, z1], [-400, z1], [-400, z0]]
    # Surface à 2 m sous la route près d'elle, 20 m au-dessus loin en amont : médiane au-dessus de la route.
    near, far = road - 2.0, road + 20.0
    river = {"id": "w2_c0_0", "kind": "river", "level_y": road + 9.0, "outer": outer, "holes": [],
             "outer_y": [near, near, near, near, far, far], "holes_y": []}
    _write(world, "water", "areas", [river])
    assert _verdicts(world, route)["eau"][0]
    river["outer_y"] = [road + 1.0] * 4 + [far, far]                  # surface locale au-dessus de la route
    _write(world, "water", "areas", [river])
    ok, detail = _verdicts(world, route)["eau"]
    assert not ok and "river w2_c0_0" in detail
