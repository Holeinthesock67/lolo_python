"""Lot MR28 (demande du 16/12) : dans le jeu, la version d'une route livrée dans un pack au relief IGN ou FABDEM
passe avant sa copie installée depuis « Mes routes » (relief Copernicus), alors que les deux s'installent sous le
même nom `<id>.world`. Faux packs et faux parcours construits dans le dossier du test."""

import hashlib
import json

from openride_core import catalog, contents, pack_bundle
from openride_core.contents import ContentDirs
from openride_core.demo_world import write_world
from test_mes_routes import mr
from test_pack_bundle import make_bundle


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pack_folder(gpx, folder, name, relief=None):
    d = gpx / folder
    d.mkdir(parents=True, exist_ok=True)
    (d / "pack.toml").write_text(f'name = "{name}"\n' + (f'relief = "{relief}"\n' if relief else ""),
                                 encoding="utf-8")
    return d


def _world(routes, rid, trace, sources):
    """Parcours compilé de `trace`, couche terrain aux sources données."""
    world = write_world(routes, rid, 2000.0)
    man = json.loads((world / "manifest.json").read_text(encoding="utf-8"))
    man["source"] = {"gpx": trace.name, "gpx_sha256": _sha(trace)}
    man.setdefault("layers", {})["terrain"] = {"present": True, "sources": sources}
    (world / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    return world


def _local_copy_setup(tmp_path, sources=("copernicus_glo30",)):
    gpx, routes = tmp_path / "GPX", tmp_path / "routes"
    mine = _pack_folder(gpx, "mes-routes", "Mes routes")
    (mine / "bruges-sluis.gpx").write_text("<gpx>mes routes</gpx>", encoding="utf-8")
    _world(routes, "bruges-sluis", mine / "bruges-sluis.gpx", list(sources))
    return gpx, routes


def test_scan_prefers_the_pack_trace_over_the_mes_routes_copy(tmp_path):
    gpx = tmp_path / "GPX"
    (_pack_folder(gpx, "mes-routes", "Mes routes") / "bruges-sluis.gpx").write_text("<gpx>a</gpx>", encoding="utf-8")
    (_pack_folder(gpx, "routes-du-monde", "Routes du monde", "ign") / "bruges-sluis.gpx").write_text(
        "<gpx>b</gpx>", encoding="utf-8")
    kept, conflicts = catalog.scan_tracks(gpx)
    assert kept == [gpx / "routes-du-monde" / "bruges-sluis.gpx"]
    assert conflicts == [(gpx / "mes-routes" / "bruges-sluis.gpx", gpx / "routes-du-monde" / "bruges-sluis.gpx")]


def test_local_copy_only_for_a_copernicus_copy_of_the_mes_routes_trace(tmp_path):
    gpx, routes = _local_copy_setup(tmp_path)
    assert pack_bundle.local_copy(gpx, routes, "bruges-sluis", "bruges-sluis.gpx", "ign")
    assert not pack_bundle.local_copy(gpx, routes, "bruges-sluis", "bruges-sluis.gpx", "copernicus")
    assert not pack_bundle.local_copy(gpx, routes, "bruges-sluis", "bruges-sluis.gpx", None)
    assert not pack_bundle.local_copy(gpx, routes, "absente", "absente.gpx", "ign")
    gpx2, routes2 = _local_copy_setup(tmp_path / "ign", sources=("ign_rge_alti",))
    assert not pack_bundle.local_copy(gpx2, routes2, "bruges-sluis", "bruges-sluis.gpx", "ign")


def test_set_aside_moves_without_deleting(tmp_path):
    _, routes = _local_copy_setup(tmp_path)
    dest = pack_bundle.set_aside(routes, "bruges-sluis", stamp="2026-12-16")
    assert dest == routes / ".mes-routes-remplacees" / "2026-12-16" / "bruges-sluis.world"
    assert (dest / "manifest.json").is_file() and not (routes / "bruges-sluis.world").exists()
    assert pack_bundle.set_aside(routes, "bruges-sluis") is None
    assert [e.id for e in catalog.list_routes(routes, tmp_path / "rien") if e.id == "bruges-sluis"] == []


def test_network_pack_install_sets_aside_the_copy_before_compiling(tmp_path):
    gpx, routes = _local_copy_setup(tmp_path)
    world = _pack_folder(gpx, "routes-du-monde", "Routes du monde", "ign")
    (world / "bruges-sluis.gpx").write_text("<gpx>pack</gpx>", encoding="utf-8")
    (world / "autre.gpx").write_text("<gpx>autre</gpx>", encoding="utf-8")
    dirs = ContentDirs(tmp_path / "w", tmp_path / "p", routes, gpx=gpx)
    note = contents.set_aside_local_copies(dirs, "Routes du monde")
    assert "1 copie(s) de « Mes routes » remplacée(s)" in note and "ign" in note
    assert not (routes / "bruges-sluis.world").exists()
    assert len(list((routes / ".mes-routes-remplacees").glob("*/bruges-sluis.world"))) == 1
    assert contents.set_aside_local_copies(dirs, "Routes du monde") == ""   # une seule fois
    assert contents.set_aside_local_copies(dirs, "Pack inconnu") == ""


def test_bundle_counts_and_replaces_the_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENRIDE_PAQUET", str(tmp_path / "paquet"))
    pdir = make_bundle(tmp_path / "paquet", cols=("bruges-sluis",), pack="routes_du_monde", name="Routes du monde")
    meta = pdir / "gpx" / "routes_du_monde" / "pack.toml"
    meta.write_text(meta.read_text(encoding="utf-8") + 'relief = "ign"\n', encoding="utf-8")
    pack_bundle.write_manifest(pdir)
    bundle = pack_bundle.load(pdir)
    gpx, routes = _local_copy_setup(tmp_path)
    assert pack_bundle.pack_relief(bundle) == "ign"
    assert pack_bundle.local_copies(bundle, gpx, routes) == {"bruges-sluis"}
    assert pack_bundle.installed_count(bundle, routes) == 1
    assert pack_bundle.installed_count(bundle, routes, exclude={"bruges-sluis"}) == 0
    _, copied = pack_bundle.install(bundle, gpx, routes, replace={"bruges-sluis"})
    assert copied == ["bruges-sluis"]
    man = json.loads((routes / "bruges-sluis.world" / "manifest.json").read_text(encoding="utf-8"))
    assert man["source"]["gpx_sha256"] == bundle.routes[0].gpx_sha256
    assert len(list((routes / ".mes-routes-remplacees").glob("*/bruges-sluis.world"))) == 1
    assert pack_bundle.local_copies(bundle, gpx, routes) == set()


def test_mes_routes_install_keeps_the_ign_version_of_a_pack(tmp_path):
    pack = mr.Pack(tmp_path / "MesRoutes")
    mr.init_pack(pack)
    gpx = tmp_path / "GPX"
    trace = pack.paquet / "gpx" / "mes-routes" / "crete.gpx"
    trace.parent.mkdir(parents=True)
    trace.write_text("<gpx/>", encoding="utf-8")
    (pack.paquet / "routes" / "crete.world").mkdir(parents=True)
    (pack.paquet / "routes" / "crete.world" / "manifest.json").write_text("{}", encoding="utf-8")
    (_pack_folder(gpx, "routes-du-monde", "Routes du monde", "ign") / "crete.gpx").write_text("<gpx/>",
                                                                                              encoding="utf-8")
    done, missing = mr.install_routes(pack, ["crete"], gpx, tmp_path / "routes")
    assert done == ["crete"] and missing == []
    assert not (tmp_path / "routes" / "crete.world").exists()   # la version IGN du pack n'est pas écrasée
    assert mr.pack_version(gpx, "mes-routes", "crete.gpx") == "Routes du monde"
    _pack_folder(gpx, "cols", "Cols célèbres")
    (gpx / "cols" / "col.gpx").write_text("<gpx/>", encoding="utf-8")
    assert mr.pack_version(gpx, "mes-routes", "col.gpx") is None   # relief Copernicus : rien à préférer
