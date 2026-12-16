"""Lot MR28 (demande du 16/12) : une route construite dans « Mes routes » (relief Copernicus) puis livrée dans un
pack du jeu est remplacée par la version du pack (relief IGN en France, FABDEM ailleurs) quand le pack s'installe
(Contenus → Installer, fin de « Mettre à jour ») ; l'ancienne est mise de côté, jamais effacée, et remise si le
pack n'a pas pu l'installer. « Construire les routes » n'installe plus une route déjà livrée."""

import json

import pytest

from openride_core import contents, pack_bundle
from openride_core.contents import ContentDirs
from openride_core.demo_world import write_world
from test_mes_routes import mr
from test_pack_bundle import _service, make_bundle

PACK = "routes_du_monde"
ROUTE_ID = "routes:routes_du_monde"


def _title(world):
    return json.loads((world / "manifest.json").read_text(encoding="utf-8")).get("name")


def _mes_routes(tmp_path, rid="col-a"):
    """Route installée par « Construire les routes » : trace dans GPX/Mes routes, parcours compilé à elle."""
    folder = tmp_path / "GPX" / "Mes routes"
    folder.mkdir(parents=True)
    (folder / "pack.toml").write_text('name = "Mes routes"\n', encoding="utf-8")
    (folder / f"{rid}.gpx").write_text("<gpx>copernicus</gpx>", encoding="utf-8")
    (folder / f"{rid}.toml").write_text('name = "Ma version"\n', encoding="utf-8")
    write_world(tmp_path / "routes", rid, 1800.0, title="Version Mes routes")
    return folder


@pytest.fixture
def bundled(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENRIDE_PAQUET", str(tmp_path / "paquet"))
    return make_bundle(tmp_path / "paquet", pack=PACK, name="Routes du monde")


def test_a_mes_routes_copy_counts_as_missing_and_is_replaced(bundled, tmp_path, monkeypatch):
    mine = _mes_routes(tmp_path)
    svc = _service(tmp_path, monkeypatch)
    dirs = ContentDirs(tmp_path / "Workouts", tmp_path / "Plans", tmp_path / "routes", gpx=tmp_path / "GPX")
    assert contents.mes_routes_copies(dirs, ["col-a", "col-b"]) == ["col-a"]
    assert {it["id"]: it for it in svc.items()}[ROUTE_ID]["state"] == "missing"   # col-a compte comme absente
    job = svc.start(ROUTE_ID)
    svc.run(job)
    assert not job.failed, job.message
    assert "1 route(s) de « Mes routes » remplacée(s) par la version du pack" in job.message
    assert _title(tmp_path / "routes" / "col-a.world") == "Col 0"           # version du paquet
    assert not (mine / "col-a.gpx").exists() and (mine / "pack.toml").is_file()
    backup = next((tmp_path / "routes-remplacees").iterdir())
    assert _title(backup / "col-a.world") == "Version Mes routes"           # rien n'est effacé
    assert (backup / "traces" / "col-a.gpx").is_file() and (backup / "traces" / "col-a.toml").is_file()
    assert {it["id"]: it for it in svc.items()}[ROUTE_ID]["state"] == "installed"
    assert contents.mes_routes_copies(dirs, ["col-a"]) == []                 # rien à refaire la fois suivante


def test_a_route_the_pack_cannot_install_keeps_its_mes_routes_version(bundled, tmp_path, monkeypatch):
    mine = _mes_routes(tmp_path)
    svc = _service(tmp_path, monkeypatch)

    def broken(*_a, **_k):
        raise pack_bundle.BundleError("paquet du pack abîmé")

    monkeypatch.setattr(pack_bundle, "install", broken)
    job = svc.start(ROUTE_ID)
    svc.run(job)
    assert job.failed
    assert _title(tmp_path / "routes" / "col-a.world") == "Version Mes routes"
    assert (mine / "col-a.gpx").read_text(encoding="utf-8") == "<gpx>copernicus</gpx>"


def test_other_packs_and_player_routes_are_untouched(bundled, tmp_path, monkeypatch):
    """Sans pack « Mes routes », ou pour une route qui n'en vient pas, rien ne change (jamais d'écrasement)."""
    write_world(tmp_path / "routes", "col-a", 1800.0, title="À moi")
    svc = _service(tmp_path, monkeypatch)
    job = svc.start(ROUTE_ID)
    svc.run(job)
    assert not job.failed and "remplacée" not in job.message
    assert _title(tmp_path / "routes" / "col-a.world") == "À moi"
    assert not (tmp_path / "routes-remplacees").exists()


def test_construire_les_routes_does_not_install_a_delivered_route(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mr, "delivered_pack", lambda rid, repo=None: "routes_du_monde" if rid == "crete" else None)
    pack = mr.Pack(tmp_path / "MesRoutes")
    done, missing = mr.install_routes(pack, ["crete"], tmp_path / "GPX", tmp_path / "routes")
    assert done == ["crete"] and missing == []
    assert not (tmp_path / "routes").exists()
    assert "version du pack gardée" in capsys.readouterr().out


def test_delivered_pack_reads_the_repo_recipes(tmp_path):
    packs = tmp_path / mr.PACKS_REL / "routes_du_monde"
    packs.mkdir(parents=True)
    (packs / "crete.toml").write_text("", encoding="utf-8")
    assert mr.delivered_pack("crete", tmp_path) == "routes_du_monde"
    assert mr.delivered_pack("autre", tmp_path) is None
