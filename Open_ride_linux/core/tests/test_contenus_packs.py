"""Packs depuis « Réglages › Contenus » (lot O29) : pack des cols, archives de thèmes et de parcours,
thèmes installés, place disque. Le compilateur est remplacé par un faux script (aucun réseau)."""

import json
import sys
import zipfile

from openride_core import contents, launch_compile
from openride_core.contents import COLS_ID, ContentDirs, ContentService
from test_contract_ipc import assert_valid

FAKE_COMPILER = '''
import json, sys
from pathlib import Path
args = sys.argv[1:]
Path(sys.argv[0]).with_name("appels.jsonl").open("a").write(json.dumps(args) + "\\n")
def opt(name):
    return Path(args[args.index(name) + 1])
if args[0] == "route-pack-build":
    gpx = opt("--gpx-dir") / "cols_celebres"
    gpx.mkdir(parents=True, exist_ok=True)
    (gpx / "pack.toml").write_text('name = "Cols célèbres"\\n')
    for i in range(3):
        print(f"  col{i} : 10.0 km, 800 m de dénivelé positif", file=sys.stderr, flush=True)
        (gpx / f"col{i}.gpx").write_text("<gpx/>")
    print("  refusé : col3 : point hors route", file=sys.stderr)
    sys.exit(1)
if args[0] == "carte-locale" and Path(sys.argv[0]).with_name("sans_docker").exists():
    print("carte locale indisponible : Docker absent : installer Docker", file=sys.stderr)
    sys.exit(3)
if args[0] == "theme-install":
    (opt("--themes-dir") / "foret").mkdir(parents=True)
    (opt("--themes-dir") / "foret" / "theme.json").write_text("{}")
if args[0] == "route-pack-install":
    if "casse" in args[1]:
        print("openride-compiler : archive refusée : chemin interdit", file=sys.stderr)
        sys.exit(2)
    d = opt("--gpx-dir") / "vosges"
    d.mkdir(parents=True)
    (d / "pack.toml").write_text('name = "Vosges"\\n')
'''


def setup(tmp_path, monkeypatch):
    script = tmp_path / "compilateur.py"
    script.write_text(FAKE_COMPILER, encoding="utf-8")
    monkeypatch.setattr(launch_compile, "compiler_base_cmd", lambda: [sys.executable, str(script)])
    recipes = tmp_path / "pkg" / "route_packs" / "cols_celebres"
    recipes.mkdir(parents=True)
    (recipes / "pack.toml").write_text('name = "Cols célèbres"\n', encoding="utf-8")
    for i in range(4):
        (recipes / f"col{i}.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(contents, "_compiler_package", lambda: tmp_path / "pkg")
    monkeypatch.setattr(contents, "_demo_names", lambda: [])
    home = tmp_path / "home"
    (home / "Téléchargements").mkdir(parents=True)
    with zipfile.ZipFile(home / "Téléchargements" / "foret.zip", "w") as zf:
        zf.writestr("foret/theme.json", json.dumps({"name": "Forêt"}))
        zf.writestr("foret/sol.jpg", b"x" * 2_000_000)
    with zipfile.ZipFile(home / "Téléchargements" / "vosges.zip", "w") as zf:
        zf.writestr("pack.toml", 'name = "Vosges"\n')
        zf.writestr("ballon.gpx", "<gpx/>")
    (home / "Téléchargements" / "photos.zip").write_bytes(b"pas une archive")
    themes = tmp_path / "Themes"
    (themes / "hiver").mkdir(parents=True)
    (themes / "hiver" / "theme.json").write_text("{}", encoding="utf-8")
    (themes / ".utilisation.json").write_text(json.dumps({"hiver": "2026-10-29T18:00:00"}), encoding="utf-8")
    d = ContentDirs(tmp_path / "Workouts", tmp_path / "Plans", tmp_path / "routes", gpx=tmp_path / "GPX",
                    themes=themes, home=home, themes_max_gb=5.0)
    return ContentService(d), script.with_name("appels.jsonl")


def by_id(svc):
    return {it["id"]: it for it in svc.items()}


def test_listing(tmp_path, monkeypatch):
    svc, _ = setup(tmp_path, monkeypatch)
    items = by_id(svc)
    cols = items[COLS_ID]
    assert cols["network"] and cols["state"] == "missing" and cols["kind"] == "route_pack"
    archives = [it for it in items.values() if it["id"].startswith("archive:")]
    assert sorted(it["label"] for it in archives) == ["Pack de parcours « Vosges »", "Thème « Forêt »"]
    theme = next(it for it in archives if it["kind"] == "theme")
    assert theme["size_mb"] == 1.9 and not theme["network"] and "Téléchargements" in theme["detail"]
    hiver = items["theme:hiver"]
    assert hiver["state"] == "installed" and "29/10/2026" in hiver["detail"]
    msg = svc.message(1)
    assert msg["themes_max_mb"] == 5120.0 and msg["disk_free_mb"] > 0
    assert_valid(msg)


def test_cols_pack_built_installed_and_compiled(tmp_path, monkeypatch):
    svc, calls = setup(tmp_path, monkeypatch)
    seen = []
    job = svc.start(COLS_ID)
    job.set_progress = lambda pct, f=job.set_progress: (seen.append(pct), f(pct))[1]
    svc.run(job)
    assert not job.failed, job.message
    assert job.message == "Pack installé : 3 col(s) sur 4, 1 refusé(s)."
    assert seen[:3] == [20, 40, 60] and 80 in seen
    names = [json.loads(line)[0] for line in calls.read_text().splitlines()]
    assert names == ["carte-locale", "route-pack-build", "build-all"]   # carte locale vérifiée d'abord (MR20)
    items = by_id(svc)
    assert items[COLS_ID]["state"] == "partial" and "routes:cols_celebres" not in [
        i for i in items if i != COLS_ID]   # pas de seconde ligne pour le pack des cols


def test_archives_installed(tmp_path, monkeypatch):
    svc, calls = setup(tmp_path, monkeypatch)
    items = by_id(svc)
    for kind in ("theme", "route_pack"):
        cid = next(i for i, it in items.items() if it["id"].startswith("archive:") and it["kind"] == kind)
        job = svc.start(cid)
        svc.run(job)
        assert not job.failed, job.message
    names = [json.loads(line)[0] for line in calls.read_text().splitlines()]
    assert names == ["theme-install", "route-pack-install", "carte-locale", "build-all"]
    after = by_id(svc)
    assert not [i for i in after if i.startswith("archive:")]   # remplacées par les lignes installées
    assert after["theme:foret"]["label"] == "Thème « foret »" and after["theme:foret"]["state"] == "installed"
    assert after["routes:vosges"]["label"] == "Pack de parcours « Vosges »"


def test_compiler_error_reported(tmp_path, monkeypatch):
    svc, _ = setup(tmp_path, monkeypatch)
    bad = tmp_path / "home" / "Téléchargements" / "casse.zip"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("pack.toml", 'name = "Cassé"\n')
    cid = next(i for i, it in by_id(svc).items() if "Cassé" in it["label"])
    job = svc.start(cid)
    svc.run(job)
    assert job.failed and job.message == "Installation impossible : archive refusée : chemin interdit"


def test_without_compiler(tmp_path, monkeypatch):
    svc, _ = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(contents, "_compiler_package", lambda: None)
    assert COLS_ID not in by_id(svc)


def test_without_docker_the_pack_waits_and_nothing_is_built(tmp_path, monkeypatch):
    """Lot MR20 : sans carte locale (Docker absent), rien n'est construit ni demandé aux serveurs publics ; la mise
    à jour (`install_missing_packs`) dit pourquoi et réessaie la fois suivante."""
    svc, calls = setup(tmp_path, monkeypatch)
    (tmp_path / "sans_docker").write_text("")
    done = contents.install_missing_packs(svc.dirs, packs=[COLS_ID.removeprefix("routes:")])
    names = [json.loads(line)[0] for line in calls.read_text().splitlines()]
    assert names == ["carte-locale"]
    assert len(done) == 1 and "Docker absent" in done[0][2] and "prochaine mise à jour" in done[0][2]


def test_recipe_added_after_the_bundle_keeps_the_pack_to_complete(tmp_path, monkeypatch):
    """Audit du 12/12 (lot MR20) : une route livrée après la construction du paquet (absente de sa liste de recettes)
    laisse le pack « partiel » et à construire, au lieu de « installé » pour toujours ; une recette connue du paquet
    mais refusée à sa construction, ou mise hors du paquet, n'est jamais reprise."""
    from types import SimpleNamespace
    svc, _ = setup(tmp_path, monkeypatch)
    recipes = tmp_path / "pkg" / "route_packs" / "cols_celebres"
    (recipes / "col3.toml").write_text('name = "refusée à la construction du paquet"\n', encoding="utf-8")
    (recipes / "col4.toml").write_text('hors_paquet = "refusée au contrôle"\n', encoding="utf-8")
    (recipes / "Col Neuf.toml").write_text('name = "Col neuf"\n', encoding="utf-8")
    monkeypatch.setattr(contents.pack_bundle, "recipe_files",
                        lambda pack: sorted(p for p in recipes.glob("*.toml") if p.name != "pack.toml"))
    bundle = SimpleNamespace(routes=[SimpleNamespace(id=f"col{i}") for i in range(3)], name="Cols célèbres",
                             credits="", total_bytes=0, gpx_pack=tmp_path / "sans-paquet",
                             manifest={"built": "2026-12-01", "recettes": ["col0", "col1", "col2", "col3"]})
    monkeypatch.setattr(contents, "_bundle", lambda pack: bundle)
    for i in range(3):
        (svc.dirs.routes / f"col{i}.world").mkdir(parents=True)
        (svc.dirs.routes / f"col{i}.world" / "manifest.json").write_text("{}")
    assert contents.recipes_beyond_bundle("cols_celebres", bundle, svc.dirs) == ["col-neuf"]
    item = contents.pack_item(svc.dirs, "cols_celebres")
    assert item["state"] == "partial" and item["network"] is True
    (svc.dirs.routes / "col-neuf.world").mkdir()
    (svc.dirs.routes / "col-neuf.world" / "manifest.json").write_text("{}")
    assert contents.pack_item(svc.dirs, "cols_celebres")["state"] == "installed"
    # manifeste d'avant MR20 (sans liste) : seules les recettes commitées après sa construction
    bundle.manifest = {"built": "2026-12-01"}
    monkeypatch.setattr(contents, "_committed_after", lambda path, day: path.stem == "col3")
    (svc.dirs.routes / "col-neuf.world" / "manifest.json").unlink()
    assert contents.recipes_beyond_bundle("cols_celebres", bundle, svc.dirs) == ["col3"]
