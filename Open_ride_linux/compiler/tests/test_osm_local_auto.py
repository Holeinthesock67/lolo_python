"""Carte OpenStreetMap locale du compilateur (lot MR20, 12/12) : Contenus → Installer, fin de « Mettre à jour » et
de « Réinstaller » ne parlent plus qu'à un serveur Overpass local ; sans Docker, refus écrit, jamais de serveur
public. Docker et Geofabrik sont remplacés par des doublures."""

from __future__ import annotations

import io
import json
import urllib.parse

import numpy as np
import pytest

from openride_compiler import osm, osm_local_auto as A
from openride_compiler.errors import NetworkError
from openride_compiler.frame import LocalFrame

QUIET = lambda msg: None  # noqa: E731


@pytest.fixture
def local(monkeypatch, tmp_path):
    """Carte locale active, outil réel (osm_local.py) avec Docker et Geofabrik remplacés."""
    monkeypatch.setenv(A.LOCAL_ENV, "1")
    monkeypatch.delenv(A.URLS_ENV, raising=False)
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "osm_local"))
    tool = A.load_tool()
    calls: list[tuple] = []

    def preparer(rid, bbox=None, proche=None, **kw):
        calls.append(("preparer", rid, bbox, proche))
        z = tool.zone_dir(rid)
        (z / "db").mkdir(parents=True, exist_ok=True)
        (z / "db" / "nodes.map").write_bytes(b"")
        (z / "zone.json").write_text(json.dumps({"rectangle": list(bbox), "proche": list(proche or bbox),
                                                 "region": "essai", "extrait_du": "2026-12-12"}))
        return z

    monkeypatch.setattr(tool, "docker_reason", lambda: None)
    monkeypatch.setattr(tool, "preparer", preparer)
    monkeypatch.setattr(tool, "servir", lambda rid, **kw: calls.append(("servir", rid, kw)) or A.AUTO_URL)
    monkeypatch.setattr(tool, "arreter", lambda *a, **kw: calls.append(("arreter",) + a))
    return tool, calls


def _fake_urlopen(urls):
    def fake(req, timeout=None):
        urls.append(req.full_url)
        return io.BytesIO(json.dumps({"elements": []}).encode())
    return fake


def _client(tmp_path, urls, **kw):
    return osm.OverpassClient(cache_dir=tmp_path / "cache", log=QUIET, urlopen=_fake_urlopen(urls),
                              sleep=lambda s: None, **kw)


def test_local_map_is_the_default_unless_servers_are_chosen():
    assert A.local_mode({}) is True
    assert A.local_mode({"OPENRIDE_OVERPASS_URLS": "http://127.0.0.1:8642/api/interpreter"}) is False
    assert A.local_mode({"OPENRIDE_OSM_LOCAL": "0"}) is False
    assert A.local_mode({"OPENRIDE_OSM_LOCAL": "1", "OPENRIDE_OVERPASS_URLS": "x"}) is True


def test_query_rectangle_and_coast_are_read_from_the_query():
    q = osm.build_overpass_query([(45.0, 6.0, 45.1, 6.1), (45.05, 6.05, 45.2, 6.3)])
    assert A.query_box(q) == (45.0, 6.0, 45.2, 6.3)
    assert not A.is_coast_query(q)
    assert A.is_coast_query(osm.build_coast_query((43.0, 3.0, 43.5, 3.5)))
    assert A.query_box("[out:json];out;") is None


def test_no_docker_is_a_written_network_refusal_and_nothing_goes_public(local, tmp_path, monkeypatch):
    tool, calls = local
    monkeypatch.setattr(tool, "docker_reason", lambda: "Docker absent : installer Docker")
    urls: list[str] = []
    c = _client(tmp_path, urls)
    assert c.endpoints == (A.AUTO_URL,)
    with pytest.raises(NetworkError, match="Docker absent"):
        c.fetch_bbox((45.0, 6.0, 45.1, 6.1))
    assert urls == [] and calls == []


def test_a_cached_answer_needs_neither_docker_nor_network(local, tmp_path, monkeypatch):
    tool, calls = local
    monkeypatch.setattr(tool, "docker_reason", lambda: pytest.fail("Docker consulté"))
    urls: list[str] = []
    c = _client(tmp_path, urls)
    q = osm.build_overpass_query([(45.0, 6.0, 45.1, 6.1)])
    c.cache_dir.mkdir(parents=True)
    c.cache_path_for(q).write_text('{"elements": [1]}')
    assert c.fetch_query(q) == {"elements": [1]}
    assert urls == [] and calls == []


def test_miss_prepares_one_zone_serves_it_on_the_auto_port_and_asks_only_localhost(local, tmp_path):
    tool, calls = local
    urls: list[str] = []
    c = _client(tmp_path, urls)
    c.fetch_bbox((45.0, 6.0, 45.1, 6.1))
    c.fetch_bbox((45.02, 6.02, 45.08, 6.08))     # dans la même zone : ni préparation ni service de plus
    assert [k[0] for k in calls] == ["preparer", "servir"]
    _, rid, rect, near = calls[0]
    assert rid.startswith("auto-")
    assert A.contains(near, (45.0, 6.0, 45.1, 6.1)) and A.contains(rect, near)
    assert calls[1][2] == {"port": A.AUTO_PORT, "name": A.AUTO_CONTAINER}
    assert urls == [A.AUTO_URL, A.AUTO_URL]
    assert all(urllib.parse.urlsplit(u).hostname == "127.0.0.1" for u in urls)
    c.local.stop()
    assert calls[-1] == ("arreter", A.AUTO_CONTAINER)


def test_a_ready_zone_is_reused_without_preparing(local, tmp_path):
    tool, calls = local
    tool.preparer("ma-route", bbox=(44.0, 5.0, 46.0, 7.0), proche=(44.5, 5.5, 45.5, 6.5))
    calls.clear()
    c = _client(tmp_path, [])
    c.fetch_bbox((45.0, 6.0, 45.1, 6.1))
    assert [k[0] for k in calls] == ["servir"] and calls[0][1] == "ma-route"


def test_a_known_route_gets_one_zone_covering_all_of_it_and_its_coast(local, tmp_path):
    tool, calls = local
    frame = LocalFrame.at(45.0, 6.0)
    xs = np.linspace(0.0, 30000.0, 301)          # 30 km vers l'est : trois paquets de requêtes
    route = {"x": xs.tolist(), "z": [0.0] * len(xs), "n": len(xs), "ds_m": 100.0, "length_m": 30000.0}
    c = _client(tmp_path, [])
    c.fetch_for_route(route, frame, chunks_per_packet=10)
    c.fetch_coast(route, frame)
    c.fetch_biome_for_route(route, frame)
    assert [k[0] for k in calls] == ["preparer", "servir"]


def test_explicit_servers_keep_the_old_behaviour(monkeypatch, tmp_path):
    monkeypatch.setenv(A.URLS_ENV, "https://a.invalid/i")
    monkeypatch.delenv(A.LOCAL_ENV, raising=False)
    c = osm.OverpassClient(cache_dir=tmp_path, log=QUIET)
    assert c.local is None and c.endpoints == ("https://a.invalid/i",)


def test_carte_locale_command_says_why(local, monkeypatch, capsys):
    from openride_compiler import cli
    tool, _ = local
    monkeypatch.setattr(tool, "docker_reason", lambda: "Docker absent : installer Docker")
    assert cli.main(["carte-locale"]) == 3
    assert "indisponible" in capsys.readouterr().out
    monkeypatch.setattr(tool, "docker_reason", lambda: None)
    assert cli.main(["carte-locale"]) == 0


def test_a_trace_biome_never_downloads_a_zone_but_uses_a_ready_one(local, tmp_path):
    """Relecture de #1407 : couche biome d'une trace importée (sans décor OSM) : zone prête seulement, sinon
    classement sans OSM, jamais d'extrait Geofabrik téléchargé."""
    tool, calls = local
    c = _client(tmp_path, [])
    c.local.allow_prepare = False
    with pytest.raises(NetworkError, match="aucune zone prête"):
        c.fetch_bbox((45.0, 6.0, 45.1, 6.1))
    assert calls == []
    tool.preparer("ma-route", bbox=(44.0, 5.0, 46.0, 7.0), proche=(44.5, 5.5, 45.5, 6.5))
    c.fetch_bbox((45.0, 6.0, 45.1, 6.1))
    assert [k[0] for k in calls] == ["preparer", "servir"]


def test_build_without_osm_layers_does_not_let_the_biome_prepare(monkeypatch):
    from openride_compiler import cli
    seen = {}

    class Local:
        allow_prepare = True

    class Client:
        local = Local()

    monkeypatch.setattr(cli, "make_biome_osm_client", lambda offline, log=None: Client())
    monkeypatch.setattr(cli, "make_landcover", lambda offline: None)
    monkeypatch.setattr(cli, "build_biome", lambda *a, **kw: seen.setdefault("client", kw["osm_client"]) and (_ for _ in ()).throw(RuntimeError("stop")))
    with pytest.raises(RuntimeError):
        cli._make_biome({}, None, {}, None, None, False)
    assert seen["client"].local.allow_prepare is False


def test_two_clients_of_one_program_share_the_lock_instead_of_waiting_forever(local, tmp_path, monkeypatch):
    """MR22 (13/12) : un second client du même programme attendait le verrou du premier sans fin (route-prefetch
    bloqué 30 min, 6 routes en RÉSEAU)."""
    import threading
    monkeypatch.setattr(A, "_PROCESS_LOCK", {"file": None, "users": 0})   # clients d'autres tests jamais arrêtés
    a, b = _client(tmp_path / "a", []), _client(tmp_path / "b", [])   # caches distincts : b demande aussi
    a.fetch_bbox((45.0, 6.0, 45.1, 6.1))
    done = threading.Event()
    threading.Thread(target=lambda: (b.fetch_bbox((45.0, 6.0, 45.1, 6.1)), done.set()), daemon=True).start()
    assert done.wait(5.0)
    a.local.stop()
    assert A._PROCESS_LOCK["file"] is not None     # b s'en sert encore
    b.local.stop()
    assert A._PROCESS_LOCK == {"file": None, "users": 0}
