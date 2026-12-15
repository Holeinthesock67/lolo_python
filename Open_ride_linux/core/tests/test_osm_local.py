"""Carte OpenStreetMap locale de « Mes routes » (lot MR18, 12/12 : overpass-api.de a banni nos requêtes)."""
import importlib.util
import json
import sys
from pathlib import Path  # noqa: F401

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


def test_smallest_geofabrik_regions_covering_the_rectangle_are_picked():
    def feat(rid, box, parent=None):
        return {"geometry": _square(*box), "properties": {"id": rid, "parent": parent, "urls": {"pbf": f"u/{rid}"}}}
    index = {"features": [
        feat("europe", (-10, 35, 30, 70)),
        feat("netherlands", (3, 50, 8, 54), "europe"),
        feat("noord-holland", (4.5, 52.2, 5.3, 53.0), "netherlands"),
        feat("flevoland", (5.3, 52.2, 6.0, 53.0), "netherlands"),
        {"geometry": None, "properties": {"id": "vide", "urls": {}}},
    ]}
    ids = lambda bbox: sorted(r["id"] for r in ol.pick_regions(index, bbox))   # noqa: E731
    assert ids((52.4, 4.9, 52.6, 5.1)) == ["noord-holland"]
    # à cheval sur deux provinces voisines : les deux, pas le pays entier
    assert ids((52.4, 5.1, 52.6, 5.5)) == ["flevoland", "noord-holland"]
    # en partie hors des provinces : le pays seul (la province, déjà dedans, est retirée)
    assert ids((52.1, 4.9, 52.6, 5.1)) == ["netherlands"]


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


def test_serving_a_ready_zone_builds_a_missing_image_first(tmp_path, monkeypatch):
    """MR22 (13/12) : zone déjà prête, image d'une nouvelle étiquette absente : « docker run » échouait (code 125)."""
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    z = tmp_path / "zones" / "r"
    (z / "db").mkdir(parents=True)
    (z / "zone.json").write_text("{}")
    calls = []
    monkeypatch.setattr(ol, "require_docker", lambda: None)
    monkeypatch.setattr(ol, "ensure_image", lambda: calls.append("image"))
    monkeypatch.setattr(ol, "arreter", lambda name=None: calls.append("arreter"))

    def docker(*args, **kw):
        calls.append(args[0])
        raise SystemExit("arrêt du test")
    monkeypatch.setattr(ol, "_docker", docker)
    try:
        ol.servir("r", wait_s=0)
    except SystemExit:
        pass
    assert calls[:3] == ["image", "arreter", "run"]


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
    # MR20 : sans Docker, la carte locale reste choisie et refuse avec la raison écrite (jamais de repli public)
    assert mr.osm_local_default({}) is True
    assert ol.docker_reason().startswith("Docker absent")


def test_no_docker_stops_preparing_with_the_written_help(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    monkeypatch.setattr(ol.shutil, "which", lambda name: None)
    with pytest.raises(SystemExit, match="Docker absent.*usermod"):
        ol.preparer("r", bbox=(45.0, 6.0, 45.1, 6.1))


def test_kept_region_extract_is_checked_against_the_md5_of_its_own_day(tmp_path, monkeypatch):
    """Geofabrik republie chaque jour : l'extrait gardé se vérifie contre la somme gardée avec lui (MR20)."""
    import hashlib
    import pytest
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    pbf = tmp_path / "regions" / "a-latest.osm.pbf"
    pbf.parent.mkdir(parents=True)
    pbf.write_bytes(b"extrait d'hier")
    (tmp_path / "regions" / "a-latest.osm.pbf.json").write_text(json.dumps(
        {"md5": hashlib.md5(b"extrait d'hier").hexdigest(), "extrait_du": "2026-12-11"}))
    monkeypatch.setattr(ol, "require_docker", lambda: None)
    monkeypatch.setattr(ol, "ensure_image", lambda: None)
    monkeypatch.setattr(ol, "pick_regions", lambda index, bbox: [{"id": "a", "urls": {"pbf": "https://g/a-latest.osm.pbf"}}])
    monkeypatch.setattr(ol, "load_index", lambda: {})
    monkeypatch.setattr(ol.urllib.request, "urlopen", lambda *a, **k: pytest.fail("réseau appelé"))
    done = []
    monkeypatch.setattr(ol, "_run_in_image", lambda mounts, script: done.append(script))
    z = ol.preparer("r", bbox=(45.0, 6.0, 45.1, 6.1), garder_region=True)
    info = json.loads((z / "zone.json").read_text())
    assert done and info["md5"] == [hashlib.md5(b"extrait d'hier").hexdigest()]
    assert info["extrait_du"] == "2026-12-11"   # date de l'extrait, pas celle du téléchargement


def test_image_tag_follows_the_docker_files():
    assert ol.IMAGE.startswith(f"openride-osm-local:{ol.OSM3S_VERSION}-") and ol.IMAGE == ol._image_tag()


def test_find_zone_uses_the_near_layer_except_for_the_coast(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    z = tmp_path / "zones" / "r"
    (z / "db").mkdir(parents=True)
    (z / "db" / "nodes.map").write_bytes(b"")
    (z / "zone.json").write_text(json.dumps({"rectangle": [44.0, 5.0, 46.0, 7.0], "proche": [44.8, 5.8, 45.2, 6.2]}))
    assert ol.find_zone((44.9, 5.9, 45.1, 6.1)) == z
    assert ol.find_zone((44.2, 5.2, 45.1, 6.1)) is None
    assert ol.find_zone((44.2, 5.2, 45.1, 6.1), coast=True) == z


def test_builder_prepares_and_serves_the_local_map_before_the_network_steps(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))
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
    # panne qui ne vient pas du réseau : ENVIRONNEMENT, compté (MR20), plus RÉSEAU réessayé sans fin
    assert res.etat == "ENVIRONNEMENT" and "carte locale" in res.raison
    assert [s[0].split()[-1] for s in seen] == ["preparer", "arreter"]   # rien vers Overpass, serveur arrêté


def test_compiler_steps_use_the_served_zone_not_the_compiler_auto_map(tmp_path, monkeypatch):
    """MR22 (13/12) : avec OPENRIDE_OSM_LOCAL=1 hérité, le compilateur ignorait le serveur de la zone et prenait sa
    carte automatique (8643), bloquée sur son verrou : 30 min puis RÉSEAU pour chaque route."""
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))
    pack = mr.Pack(tmp_path / "MesRoutes")
    pack.recettes.mkdir(parents=True)
    (pack.recettes / "r.toml").write_text('name = "R"\n', encoding="utf-8")
    seen = []

    def run(cmd, log, timeout_s, env):
        seen.append((cmd, dict(env)))
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")
        return (1 if "route-prefetch" in cmd else 0), False   # arrêt après l'étape réseau

    b = mr.Builder(pack, tmp_path / "p", runner=run, env={"OPENRIDE_OSM_LOCAL": "1"}, has_precheck=True,
                   has_prefetch=True)
    b.build_route("r")
    b.build_route("r")   # deuxième route : toujours la carte locale de « Mes routes »
    prefetch = [env for cmd, env in seen if "route-prefetch" in cmd]
    assert len(prefetch) == 2
    assert all(e["OPENRIDE_OSM_LOCAL"] == "0" and e["OPENRIDE_OVERPASS_URLS"] == mr.OSM_LOCAL_URL for e in prefetch)
    assert sum("servir" in cmd for cmd, _ in seen) == 2 and sum("arreter" in cmd for cmd, _ in seen) == 2
    # MR24 : la zone se prépare avec la recette du pack en cours (pack jetable de l'essai de fumée, 14/12)
    prep = [cmd for cmd, _ in seen if "preparer" in cmd]
    assert prep and all(cmd[cmd.index("--recette") + 1] == str(pack.recettes / "r.toml") for cmd in prep)


def test_local_map_failure_in_creer_is_a_network_state(tmp_path, monkeypatch):
    monkeypatch.setattr(mr, "osm_local_default", lambda env: True)

    class R:
        def __init__(self, code, out=""):
            self.returncode, self.stdout, self.stderr = code, out, ""

    calls = []

    def run(cmd, **kw):
        calls.append(cmd[2] if len(cmd) > 2 else cmd[-1])
        return R(1, "<urlopen error [Errno -3] Temporary failure in name resolution>\n") if "preparer" in cmd else R(0)

    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))
    code, data, last = mr.run_precheck(tmp_path, "r", tmp_path / "o", tmp_path, run=run)
    assert code == 3 and "Temporary failure" in last
    assert "route-precheck" not in calls


def test_local_map_without_docker_in_creer_is_an_environment_state(tmp_path, monkeypatch):
    """MR20 (audit du 12/12) : Docker absent n'est pas une panne du réseau : ENVIRONNEMENT (compté), pas RÉSEAU."""
    monkeypatch.setattr(mr, "osm_local_default", lambda env: True)
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))

    class R:
        def __init__(self, code, out=""):
            self.returncode, self.stdout, self.stderr = code, out, ""

    run = lambda cmd, **kw: R(1, "Docker absent : installer Docker\n") if "preparer" in cmd else R(0)  # noqa: E731
    code, _, last = mr.run_precheck(tmp_path, "r", tmp_path / "o", tmp_path, run=run)
    assert code == 2 and "Docker absent" in last


def test_network_failure_reads_http_codes_only_in_context(tmp_path):
    log = tmp_path / "l.log"
    log.write_text("montée de 504 m, 429 virages\n")
    assert not mr.network_failure(log)
    log.write_text("HTTP Error 504: Gateway Time-out\n")
    assert mr.network_failure(log)


def test_route_outside_the_zone_widens_it_and_is_rebuilt_once(tmp_path, monkeypatch):
    """MR20 (audit du 12/12) : `couvre` après la compilation ; hors zone, zone élargie au parcours, une reconstruction."""
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))
    pack = mr.Pack(tmp_path / "MesRoutes")
    pack.recettes.mkdir(parents=True)
    (pack.recettes / "r.toml").write_text('name = "R"\nwaypoints = [[45.0, 6.0], [45.1, 6.1]]\n', encoding="utf-8")
    seen = []

    def run(cmd, log, timeout_s, env):
        args = cmd[1:]
        seen.append(" ".join(a for a in args if not a.startswith("/")))
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")
        if "route-pack-build" in args:
            out = Path(args[args.index("--out") + 1]) / "p"
            out.mkdir(parents=True, exist_ok=True)
        if "route-pack-install" in args:
            g = Path(args[args.index("--gpx-dir") + 1]) / "p"
            g.mkdir(parents=True, exist_ok=True)
            (g / "r.gpx").write_text("<gpx/>")
        if args[:2] == ["-m", "openride_compiler"] and args[2] == "build":
            w = Path(args[args.index("--out") + 1]) / "r.world"
            w.mkdir(parents=True, exist_ok=True)
            (w / "route.json").write_text('{"lat": [45.0], "lon": [6.0], "length_m": 1000}')
        if "couvre" in args:
            return 1, False
        return 0, False

    b = mr.Builder(pack, tmp_path / "p", runner=run, env={"OPENRIDE_OSM_LOCAL": "1"}, has_precheck=False,
                   has_prefetch=False)
    res = b.build_route("r")
    preps = [x for x in seen if x.startswith("preparer")]
    assert len(preps) == 2 and "--monde" in preps[1]
    assert sum("couvre" in x for x in seen) == 2
    assert res.etat == "ÉCHEC" and "hors de la zone" in res.raison



def test_kept_tag_keys_cover_every_compiler_query():
    """La couche proche ne garde que les clés de `CLES` : une requête du compilateur sur une autre clé serait vide."""
    import re
    src = ROOT / "compiler" / "src" / "openride_compiler"
    used = {m for f in src.glob("*.py") if f.name != "fake_osm.py"
            for m in re.findall(r'(?:node|way|relation|nwr)\["([a-z:_]+)"', f.read_text(encoding="utf-8"))}
    assert used and used <= set(ol.CLES), used - set(ol.CLES)


def test_osm3s_archive_is_pinned_on_first_download_then_checked(tmp_path, monkeypatch):
    """MR20 (audit du 12/12) : archive osm-3s vérifiée par son SHA-256 (figé, sinon noté au premier téléchargement)."""
    import pytest
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))
    monkeypatch.setattr(ol, "OSM3S_SHA256", "")
    payload = [b"archive v1"]
    monkeypatch.setattr(ol, "_download", lambda url, dest: dest.write_bytes(payload[0]) and "2026-12-12")
    ol.osm3s_archive(tmp_path)
    assert (tmp_path / "ol" / f"osm3s_v{ol.OSM3S_VERSION}-officielle.sha256").is_file()
    ol.osm3s_archive(tmp_path)                       # même archive : acceptée
    payload[0] = b"archive changee"
    with pytest.raises(SystemExit, match="SHA-256"):
        ol.osm3s_archive(tmp_path)


def test_unused_zones_are_purged_but_not_the_current_one(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path))
    for rid in ("vieille", "courante", "recente"):
        (tmp_path / "zones" / rid).mkdir(parents=True)
        (tmp_path / "zones" / rid / "zone.json").write_text("{}")
    for rid in ("vieille", "courante"):
        os.utime(tmp_path / "zones" / rid / "zone.json", (0, 0))
    ol.purge_zones(keep="courante")
    assert sorted(p.name for p in (tmp_path / "zones").iterdir()) == ["courante", "recente"]


def test_osm3s_falls_back_to_github_when_the_official_site_refuses(tmp_path, monkeypatch):
    import urllib.error
    monkeypatch.setenv("OPENRIDE_OSM_LOCAL_DIR", str(tmp_path / "ol"))
    seen = []

    def download(url, dest):
        seen.append(url)
        if "dev.overpass-api.de" in url:
            raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)
        dest.write_bytes(b"sources")
        return "2026-12-12"

    monkeypatch.setattr(ol, "_download", download)
    ol.osm3s_archive(tmp_path)
    assert "codeload.github.com/drolbr/Overpass-API" in seen[-1]
    assert (tmp_path / "ol" / f"osm3s_v{ol.OSM3S_VERSION}-github.sha256").is_file()
