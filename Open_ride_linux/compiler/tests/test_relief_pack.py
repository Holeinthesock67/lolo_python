"""Relief des parcours d'un pack (lot RL4, plan C « Routes du monde »), sans réseau.

Décision du 27/11 : IGN RGE ALTI en France, FABDEM ailleurs, pour les parcours à topographie réelle. Le pack le
demande par `relief` dans son pack.toml ; la route et le terrain proche le suivent, l'horizon reste en Copernicus.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from conftest import ORIGIN, plane
from openride_compiler import cli
from openride_compiler import route_recipe as rr
from openride_compiler.elevation import FabdemProvider, IgnRgeAltiProvider, SyntheticProvider
from openride_compiler.errors import CompileError
from openride_compiler.route_pack import pack_relief
from openride_compiler.terrain import HORIZON, build_terrain
from test_route_recipe import PROVIDER, fetcher, recipe, two_roads


def test_pack_relief_key(tmp_path: Path) -> None:
    assert pack_relief(tmp_path) is None
    (tmp_path / "pack.toml").write_text('name = "Essai"\n', encoding="utf-8")
    assert pack_relief(tmp_path) is None
    (tmp_path / "pack.toml").write_text('name = "Essai"\nrelief = "ign"\n', encoding="utf-8")
    assert pack_relief(tmp_path) == "ign"
    (tmp_path / "pack.toml").write_text('name = "Essai"\nrelief = "lidar"\n', encoding="utf-8")
    with pytest.raises(CompileError, match="relief"):
        pack_relief(tmp_path)


def test_world_routes_pack_asks_for_ground_relief() -> None:
    folder = rr.pack_dir("routes_du_monde")
    assert pack_relief(folder) == "ign"
    assert pack_relief(rr.pack_dir("cols_celebres")) is None          # cols et Annecy inchangés
    assert pack_relief(rr.pack_dir("tours_celebres")) is None


def test_relief_provider_chain() -> None:
    base = cli.make_provider(True)
    assert cli.make_relief_provider(True, None).name == base.name == cli.make_relief_provider(True, "copernicus").name
    fab = cli.make_relief_provider(True, "fabdem")
    assert isinstance(fab, FabdemProvider) and fab.fallback.name == base.name
    ign = cli.make_relief_provider(True, "ign")
    assert isinstance(ign, IgnRgeAltiProvider) and isinstance(ign.fallback, FabdemProvider)
    assert ign.fallback.fallback.name == base.name


def test_build_follows_pack_relief_with_copernicus_horizon(tmp_path: Path, monkeypatch) -> None:
    """La trace d'un pack au relief IGN est compilée avec ce relief ; l'horizon garde Copernicus."""
    src = recipe(tmp_path).parent
    (src / "pack.toml").write_text('name = "Essai"\nrelief = "ign"\n', encoding="utf-8")
    target, done, _ = rr.build_pack(src, tmp_path / "travail", fetcher(two_roads()), PROVIDER, log=lambda _m: None)
    asked: list[str | None] = []
    ground = SyntheticProvider(*ORIGIN, lambda e, n: plane(e, n) + 3.0)
    ground.name = "sol_essai"

    def relief(offline, relief, log=None):
        asked.append(relief)
        return ground if relief == "ign" else cli.make_provider(offline)

    monkeypatch.setattr(cli, "make_relief_provider", relief)
    assert cli.main(["build", str(target / "col-test.gpx"), "--out", str(tmp_path / "routes"),
                     "--layers", "route,terrain"]) == 0
    assert asked == ["ign"]
    manifest = json.loads((tmp_path / "routes" / "col-test.world" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["layers"]["terrain"]["sources"] == ["sol_essai"]
    assert cli.main(["build", str(target / "col-test.gpx"), "--out", str(tmp_path / "r2"), "--layers", "route",
                     "--relief", "copernicus"]) == 0
    assert asked == ["ign", "copernicus"]                         # --relief l'emporte sur le pack


def test_horizon_level_uses_its_own_provider() -> None:
    from openride_compiler.frame import LocalFrame
    route = {"x": [0.0, 0.0], "z": [0.0, -10.0], "alt_m": [100.0, 100.0]}
    near = SyntheticProvider(*ORIGIN, lambda x, z: 0 * x + 100.0)
    far = SyntheticProvider(*ORIGIN, lambda x, z: 0 * x + 500.0)
    tiles = build_terrain(route, LocalFrame.at(*ORIGIN), near, log=lambda m: None, horizon_provider=far)
    horizon = np.concatenate([np.asarray(t).ravel() for t in tiles[HORIZON.name].values()])
    nearest = np.concatenate([np.asarray(t).ravel() for t in tiles["near"].values()])
    assert np.nanmax(nearest) < 150.0 < np.nanmedian(horizon)   # horizon lu sur son relief (abaissé près du proche)


def test_pack_sheets_carry_pack_credits(tmp_path: Path) -> None:
    src = recipe(tmp_path).parent
    (src / "pack.toml").write_text('name = "Essai"\ncredits = "© OSM ; relief IGN et FABDEM"\n', encoding="utf-8")
    target, _, _ = rr.build_pack(src, tmp_path / "travail", fetcher(two_roads()), PROVIDER, log=lambda _m: None)
    assert 'credits = "© OSM ; relief IGN et FABDEM"' in (target / "col-test.toml").read_text(encoding="utf-8")
