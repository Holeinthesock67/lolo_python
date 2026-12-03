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
