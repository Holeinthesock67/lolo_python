"""Contrôle (`verify`) et résumé (`info`) d'un dossier `.world` (format §10).

Contrôles : structure et manifeste, nombre de valeurs de chaque tableau de la route,
cohérence entre `length_m`, `n` et `ds_m`, accord manifeste / route, boucle fermée,
plages de valeurs ; terrain : taille des tuiles, présence des tuiles listées, égalité des
bords partagés, absence de NaN à moins de 25 m de la route ; segments (format 1.3) : bornes
dans le parcours, identifiants uniques, types et catégories connus ; mer et côte (format 1.6, lot U3) :
aires `sea` refermées au niveau 0, lignes de côte et plages, compteurs du manifeste ; biome (format 1.6, lot U2) :
présence des tuiles listées, contenu (identifiants, une grille de 289 poids par biome, somme 255 en chaque
point, 4 biomes au plus, variante régionale du lot U4) et égalité des bords partagés.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

from . import constants as C
from . import segments_layer as SEG
from .osm_layers import area_chunk_and_y, nearest_chunk_and_y, ring_centroid, signed_area, vegetation_chunk_and_y
from .terrain import ALL_LEVELS, NEAR, TILE_BYTES, RouteAxis, read_tile, tile_coords, tile_filename

TILE_RE = re.compile(r"tile_(-?\d+)_(-?\d+)\.f32")
BIOME_TILE_RE = re.compile(r"tile_(-?\d+)_(-?\d+)\.json")
CHUNK_RE = re.compile(r"chunk_(\d+)\.json")
RANGES = {
    "lat": (-90.0, 90.0),
    "lon": (-180.0, 180.0),
    "grade_pct": (-C.GRADE_LIMIT_PCT, C.GRADE_LIMIT_PCT),
}
BANK_MAX_DEG = 50.0   # colonne facultative `bank_deg` (format 1.7), même borne que `openride_core.route`


def _load(path: Path, problems: list[str]) -> dict | None:
    if not path.is_file():
        problems.append(f"{path.name} absent")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        problems.append(f"{path.name} illisible : {exc}")
        return None
    if not isinstance(data, dict):
        problems.append(f"{path.name} n'est pas un objet JSON")
        return None
    return data


def _is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _check_manifest(m: dict, problems: list[str]) -> None:
    if m.get("format") != C.FORMAT_NAME:
        problems.append(f"manifest : format inattendu {m.get('format')!r}")
    version = str(m.get("format_version", ""))
    try:
        major = int(version.split(".")[0])
        if major > C.SUPPORTED_MAJOR:
            problems.append(f"manifest : format_version {version} trop récent")
    except ValueError:
        problems.append(f"manifest : format_version illisible {version!r}")
    if not isinstance(m.get("name"), str) or not m.get("name"):
        problems.append("manifest : name absent")
    origin = m.get("origin")
    if not isinstance(origin, dict) or not all(_is_number(origin.get(k)) for k in ("lat", "lon", "alt_m")):
        problems.append("manifest : origin incomplet (lat, lon, alt_m)")
    if not isinstance(m.get("projection"), str):
        problems.append("manifest : projection absente")
    route = m.get("route")
    if not isinstance(route, dict) or route.get("present") is not True:
        problems.append("manifest : couche route absente")


def _check_route(r: dict, mroute: dict, problems: list[str]) -> None:
    n, ds, length, kind = r.get("n"), r.get("ds_m"), r.get("length_m"), r.get("type")
    if not str(r.get("version", "")).startswith("1."):
        problems.append(f"route : version inattendue {r.get('version')!r}")
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 2):
        problems.append(f"route : n invalide {n!r}")
        return
    if not (_is_number(ds) and ds > 0 and _is_number(length) and length > 0):
        problems.append("route : ds_m ou length_m invalide")
        return
    if kind not in ("open", "loop", "out_and_back"):
        problems.append(f"route : type inconnu {kind!r}")
    for key in ("n", "ds_m", "length_m", "type"):
        if key in mroute and mroute[key] != r.get(key):
            problems.append(f"manifest et route.json en désaccord sur {key} ({mroute[key]!r} ≠ {r.get(key)!r})")

    last_regular = (n - 2) * ds
    if not last_regular < length <= last_regular + ds + 0.01:
        problems.append(f"route : length_m = {length} incohérent avec n = {n} et ds_m = {ds}")

    surface = r.get("surface")   # facultative, depuis 1.6 (lot U20)
    if surface is not None:
        if not isinstance(surface, list) or len(surface) != n:
            problems.append(f"route : « surface » doit avoir {n} valeurs")
        elif any(v not in C.SURFACES for v in surface):
            problems.append(f"route : « surface » hors de {', '.join(C.SURFACES)}")

    bank = r.get("bank_deg")   # facultative, depuis 1.7 (lot VD1) ; mêmes contrôles que le core (K4-09)
    if bank is not None:
        if not isinstance(bank, list) or len(bank) != n:
            problems.append(f"route : « bank_deg » doit avoir {n} valeurs")
        elif any(not _is_number(v) for v in bank):
            problems.append("route : « bank_deg » contient des valeurs non numériques")
        elif any(not -BANK_MAX_DEG <= v <= BANK_MAX_DEG for v in bank):
            problems.append(f"route : « bank_deg » hors de ± {BANK_MAX_DEG:.0f}°")

    cols: dict[str, list] = {}
    for key in C.ROUTE_FIELDS + ("alt_raw_m",):
        col = r.get(key)
        if col is None and key == "alt_raw_m":
            continue
        if not isinstance(col, list):
            problems.append(f"route : tableau « {key} » absent")
            continue
        if len(col) != n:
            problems.append(f"route : « {key} » a {len(col)} valeurs au lieu de {n}")
        bad = sum(1 for v in col if not _is_number(v))
        if bad:
            problems.append(f"route : « {key} » contient {bad} valeur(s) non numérique(s)")
            continue
        cols[key] = col
        lo_hi = RANGES.get(key)
        if lo_hi and any(not lo_hi[0] <= v <= lo_hi[1] for v in col):
            problems.append(f"route : « {key} » sort de [{lo_hi[0]}, {lo_hi[1]}]")
    if "heading_deg" in cols and any(not 0.0 <= v < 360.0 for v in cols["heading_deg"]):
        problems.append("route : « heading_deg » sort de [0, 360)")

    if kind == "loop" and "x" in cols and "z" in cols and len(cols["x"]) == len(cols["z"]) == n:
        gap = math.hypot(cols["x"][-1] - cols["x"][0], cols["z"][-1] - cols["z"][0])
        if gap > 1.0:
            problems.append(f"route : boucle non fermée ({gap:.1f} m entre la fin et le départ)")
        if "alt_m" in cols and len(cols["alt_m"]) == n and abs(cols["alt_m"][-1] - cols["alt_m"][0]) > 0.01:
            problems.append("route : boucle dont l'altitude finale diffère de celle du départ")
    if all(k in cols and len(cols[k]) == n for k in ("x", "z", "alt_m")):
        problems.extend(repass_problems(cols["x"], cols["z"], cols["alt_m"], float(ds)))


REPASS_CHECK_DIST_M = 8.0      # mêmes seuils que `pipeline._unify_repasses` (largeur d'une route, voies comprises)
REPASS_CHECK_GAP_M = 100.0
REPASS_CHECK_SIN = 0.5
REPASS_CHECK_MAX_DALT_M = 12.0   # au-delà : deux routes superposées, voulu
REPASS_CHECK_TOLERANCE_M = 1.5   # écart admis entre deux passages de la même chaussée (pente entre deux points voisins)


def repass_problems(x, z, alt, ds: float) -> list[str]:
    """MR24 : deux passages de la même chaussée (parallèles ou en sens inverse, à moins de 8 m) doivent avoir la même
    altitude dans le monde fini, sinon le jeu dessine deux chaussées l'une sur l'autre (bande ou masse noire à
    l'écran : lac de Garde le 11/12, Varèse les 12 et 14/12). Le défaut n'était vu qu'aux images ; il est compté ici
    sur `route.json`, après toutes les passes du compilateur (lissage, ponts)."""
    from scipy.spatial import cKDTree

    x, z, alt = (np.asarray(v, dtype=float) for v in (x, z, alt))
    pairs = cKDTree(np.column_stack((x, z))).query_pairs(REPASS_CHECK_DIST_M, output_type="ndarray")
    if len(pairs) == 0:
        return []
    i, j = pairs[:, 0], pairs[:, 1]
    hx, hz = np.gradient(x), np.gradient(z)
    norm = np.hypot(hx, hz) + 1e-9
    cross = np.abs(hx[i] * hz[j] - hz[i] * hx[j]) / (norm[i] * norm[j])
    keep = ((j - i) * ds > REPASS_CHECK_GAP_M) & (cross <= REPASS_CHECK_SIN)
    i, j = i[keep], j[keep]
    if len(i) == 0:
        return []
    dist = np.hypot(x[i] - x[j], z[i] - z[j])
    order = np.argsort(dist)                     # pour chaque point, son passage le plus proche seulement
    _, first = np.unique(i[order], return_index=True)
    k = order[first]
    dalt = np.abs(alt[i[k]] - alt[j[k]])
    bad = (dalt > REPASS_CHECK_TOLERANCE_M) & (dalt <= REPASS_CHECK_MAX_DALT_M)
    if not bad.any():
        return []
    w = k[bad][int(np.argmax(dalt[bad]))]
    return [f"route : {int(bad.sum())} point(s) où la route repasse sur sa propre chaussée à une autre altitude, le "
            f"pire au km {i[w] * ds / 1000:.2f} et au km {j[w] * ds / 1000:.2f} ({abs(alt[i[w]] - alt[j[w]]):.1f} m "
            "d'écart) : deux chaussées superposées à l'écran ; point de passage à déplacer pour ne pas repasser"]


def _check_terrain(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    """Tuiles de terrain : taille, présence des tuiles listées, bords partagés, pas de NaN près de la route."""
    terrain = layers.get("terrain") if isinstance(layers, dict) else None
    if not isinstance(terrain, dict) or not terrain.get("present"):
        return
    listed = terrain.get("tiles") if isinstance(terrain.get("tiles"), dict) else {}
    grids: dict[str, dict[tuple[int, int], np.ndarray]] = {}
    for level in ALL_LEVELS:
        level_grids: dict[tuple[int, int], np.ndarray] = {}
        folder = world / "terrain" / level.name
        for tile in sorted(folder.glob("tile_*.f32")):
            size = tile.stat().st_size
            if size != TILE_BYTES:
                problems.append(f"terrain : {level.name}/{tile.name} fait {size} octets au lieu de {TILE_BYTES}")
                continue
            m = TILE_RE.fullmatch(tile.name)
            if m:
                level_grids[(int(m.group(1)), int(m.group(2)))] = read_tile(tile)
        for entry in listed.get(level.name, []) or []:
            try:
                ix, iz = int(entry[0]), int(entry[1])
            except (TypeError, ValueError, IndexError):
                problems.append(f"terrain : entrée de tuile illisible {entry!r}")
                continue
            if not (folder / tile_filename(ix, iz)).is_file():
                problems.append(f"terrain : tuile listée absente {level.name}/{tile_filename(ix, iz)}")
        grids[level.name] = level_grids

        # Bords partagés : colonne 100 = colonne 0 de la voisine à l'est, ligne 100 = ligne 0 au sud.
        bad_edges = 0
        for (ix, iz), g in level_grids.items():
            east = level_grids.get((ix + 1, iz))
            if east is not None and g[:, -1].tobytes() != east[:, 0].tobytes():
                bad_edges += 1
            south = level_grids.get((ix, iz + 1))
            if south is not None and g[-1, :].tobytes() != south[0, :].tobytes():
                bad_edges += 1
        if bad_edges:
            problems.append(f"terrain : {bad_edges} bord(s) partagé(s) différent(s) au niveau {level.name}")

    # Pas de NaN à moins de BLEND_OUTER_M de l'axe de la route (niveau proche).
    if route is None or not grids.get(NEAR.name):
        return
    try:
        axis = RouteAxis(route["x"], route["z"], route["alt_m"])
    except (KeyError, TypeError, ValueError):
        return
    nan_samples = 0
    for (ix, iz), g in grids[NEAR.name].items():
        nan = np.isnan(g)
        if not nan.any():
            continue
        gx, gz = tile_coords(ix, iz, NEAR)
        dist, _ = axis.nearest(gx[nan], gz[nan], C.BLEND_OUTER_M)
        nan_samples += int(np.isfinite(dist).sum())
    if nan_samples:
        problems.append(f"terrain : {nan_samples} échantillon(s) NaN à moins de "
                        f"{C.BLEND_OUTER_M:.0f} m de la route")


def biome_tile_problems(tile: object) -> list[str]:
    """Règles d'une tuile de biome (§8 quater), y compris celles que le schéma ne peut pas exprimer."""
    from .biomes import BIOMES, GRID, MAX_BIOMES_PER_TILE, TOTAL

    if not isinstance(tile, dict):
        return ["n'est pas un objet JSON"]
    out: list[str] = []
    if not str(tile.get("version", "")).startswith("1."):
        out.append(f"version inattendue {tile.get('version')!r}")
    if tile.get("grid") != GRID:
        out.append(f"grid {tile.get('grid')!r} au lieu de {GRID}")
    biomes, weights = tile.get("biomes"), tile.get("weights")
    if not isinstance(biomes, list) or not 1 <= len(biomes) <= MAX_BIOMES_PER_TILE:
        return out + [f"biomes : de 1 à {MAX_BIOMES_PER_TILE} identifiants attendus"]
    unknown = [b for b in biomes if b not in BIOMES]
    if unknown:
        out.append(f"biome(s) inconnu(s) {unknown}")
    if len(set(map(str, biomes))) != len(biomes):
        out.append("biomes en double")
    if not isinstance(weights, list) or len(weights) != len(biomes):
        return out + ["une grille de poids par biome attendue"]
    n = GRID * GRID
    if any(not isinstance(g, list) or len(g) != n for g in weights):
        return out + [f"chaque grille doit compter {n} poids"]
    if any(not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= TOTAL for g in weights for v in g):
        return out + ["poids hors de 0 à 255 ou non entiers"]
    sums = np.sum(np.asarray(weights, dtype=np.int64), axis=0)
    bad = int(np.count_nonzero(sums != TOTAL))
    if bad:
        out.append(f"{bad} point(s) dont la somme des poids diffère de {TOTAL}")
    if "variant" not in tile:
        out.append("variant absent")
    else:
        out += _variant_problems(tile["variant"])
    return out


def _variant_problems(variant: object) -> list[str]:
    """Variante régionale (lot U4) : null, ou {"ground", "roofs"} et `landscape` facultatif (lot U25), pris
    dans l'énumération du contrat."""
    from .regional import MEMBERS, REQUIRED_MEMBERS

    if variant is None:
        return []
    if (not isinstance(variant, dict) or not set(REQUIRED_MEMBERS) <= set(variant)
            or not set(variant) <= set(MEMBERS)):
        return [f"variant : null ou objet {{ground, roofs[, landscape]}} attendu, reçu {variant!r}"]
    return [f"variant : {member} {variant[member]!r} inconnu" for member, ids in MEMBERS.items()
            if variant.get(member) is not None and variant[member] not in ids]


def _biome_grids(tile: dict) -> dict[str, np.ndarray]:
    from .biomes import GRID
    return {b: np.asarray(g, dtype=np.int64).reshape(GRID, GRID) for b, g in zip(tile["biomes"], tile["weights"])}


def _same_edge(a: dict[str, np.ndarray], b: dict[str, np.ndarray], edge_a, edge_b) -> bool:
    zero = np.zeros(17, dtype=np.int64)
    return all(np.array_equal(edge_a(a[k]) if k in a else zero, edge_b(b[k]) if k in b else zero)
               for k in set(a) | set(b))


def _check_biome(world: Path, layers: dict, problems: list[str]) -> None:
    """Tuiles de biome : présence des tuiles listées, contenu, bords partagés identiques."""
    from .biomes import BIOMES

    layer = layers.get("biome") if isinstance(layers, dict) else None
    if not isinstance(layer, dict) or not layer.get("present"):
        return
    for key in ("default_biome", "forced"):
        value = layer.get(key)
        if value is not None and value not in BIOMES:
            problems.append(f"biome : {key} inconnu {value!r}")
    listed = layer.get("tiles") if isinstance(layer.get("tiles"), dict) else {}
    for level in ("near", "far"):
        folder = world / "biome" / level
        grids: dict[tuple[int, int], dict[str, np.ndarray]] = {}
        for entry in listed.get(level, []) or []:
            try:
                ix, iz = int(entry[0]), int(entry[1])
            except (TypeError, ValueError, IndexError):
                problems.append(f"biome : entrée de tuile illisible {entry!r}")
                continue
            if not (folder / f"tile_{ix}_{iz}.json").is_file():
                problems.append(f"biome : tuile listée absente {level}/tile_{ix}_{iz}.json")
        for path in sorted(folder.glob("tile_*.json")):
            m = BIOME_TILE_RE.fullmatch(path.name)
            if not m:
                continue
            try:
                tile = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                problems.append(f"biome : {level}/{path.name} illisible : {exc}")
                continue
            issues = biome_tile_problems(tile)
            if issues:
                problems.extend(f"biome : {level}/{path.name} : {i}" for i in issues)
                continue
            grids[(int(m.group(1)), int(m.group(2)))] = _biome_grids(tile)
        bad_edges = 0
        for (ix, iz), g in grids.items():
            east = grids.get((ix + 1, iz))
            if east is not None and not _same_edge(g, east, lambda a: a[:, -1], lambda b: b[:, 0]):
                bad_edges += 1
            south = grids.get((ix, iz + 1))
            if south is not None and not _same_edge(g, south, lambda a: a[-1, :], lambda b: b[0, :]):
                bad_edges += 1
        if bad_edges:
            problems.append(f"biome : {bad_edges} bord(s) partagé(s) différent(s) au niveau {level}")


def _check_ring(ring: object, outer: bool, label: str, problems: list[str]) -> bool:
    if not isinstance(ring, list) or len(ring) < 3:
        problems.append(f"{label} : anneau de moins de 3 sommets")
        return False
    for pt in ring:
        if not isinstance(pt, list) or len(pt) != 2 or not (_is_number(pt[0]) and _is_number(pt[1])):
            problems.append(f"{label} : sommet invalide {pt!r}")
            return False
    if ring[0] == ring[-1]:
        problems.append(f"{label} : premier point répété à la fin de l'anneau")
        return False
    area = signed_area(ring)
    if outer and area <= 0:
        problems.append(f"{label} : anneau extérieur non antihoraire (aire = {area:.2f})")
        return False
    if not outer and area >= 0:
        problems.append(f"{label} : trou non horaire (aire = {area:.2f})")
        return False
    return True


def _check_buildings(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    b_layer = layers.get("buildings") if isinstance(layers, dict) else None
    if not isinstance(b_layer, dict) or not b_layer.get("present"):
        return
    folder = world / "buildings"
    if not folder.is_dir():
        problems.append("buildings : dossier absent")
        return
    axis = RouteAxis(route["x"], route["z"], route["alt_m"]) if route is not None else None
    for chunk_file in sorted(folder.glob("chunk_*.json")):
        m = CHUNK_RE.fullmatch(chunk_file.name)
        if not m:
            continue
        k = int(m.group(1))
        data = _load(chunk_file, problems)
        if data is None:
            continue
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"buildings/{chunk_file.name} : version inattendue {data.get('version')!r}")
        items = data.get("buildings")
        if not isinstance(items, list):
            problems.append(f"buildings/{chunk_file.name} : « buildings » n'est pas une liste")
            continue
        for item in items:
            if not isinstance(item, dict):
                problems.append(f"buildings/{chunk_file.name} : élément non objet")
                continue
            bid = item.get("id", "?")
            label = f"buildings/{chunk_file.name} ({bid})"
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            if not _is_number(item.get("base_y")):
                problems.append(f"{label} : base_y invalide")
            if not (_is_number(item.get("height_m")) and float(item["height_m"]) > 0):
                problems.append(f"{label} : height_m invalide")
            outer = item.get("outer")
            holes = item.get("holes")
            if not isinstance(holes, list):
                problems.append(f"{label} : holes n'est pas une liste")
                holes = []
            outer_ok = _check_ring(outer, True, label, problems)
            for h in holes:
                _check_ring(h, False, label, problems)
            if outer_ok and route is not None and axis is not None:
                cx, cz = ring_centroid(outer)
                expected_k, _ = nearest_chunk_and_y(cx, cz, route, axis, C.OSM_BAND_M)
                if expected_k != k:
                    problems.append(f"{label} : tronçon {k} incohérent avec la position (attendu {expected_k})")


def _check_sea_area(item: dict, label: str, problems: list[str]) -> None:
    """Aire `sea` (format 1.6 §8) : anneaux refermés (contrôlés par `_check_ring`) et niveau 0. La mer
    s'étend jusqu'au bord du terrain : pas de contrôle de distance à la route ni de tronçon, le
    rangement par tronçon dépend du producteur (compilateur par carrés de 1 km, démo par bandes)."""
    if item.get("level_y") != C.SEA_LEVEL_Y:
        problems.append(f"{label} : level_y de la mer {item.get('level_y')!r} (attendu {C.SEA_LEVEL_Y})")


def _check_coast(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    """Couche côte (format 1.6 §8 quinquies, lot U3) : lignes, plages, tronçons et compteurs."""
    c_layer = layers.get("coast") if isinstance(layers, dict) else None
    if not isinstance(c_layer, dict) or not c_layer.get("present"):
        return
    folder = world / "coast"
    if not folder.is_dir():
        problems.append("coast : dossier absent")
        return
    n_lines = n_beaches = 0
    for chunk_file in sorted(folder.glob("chunk_*.json")):
        m = CHUNK_RE.fullmatch(chunk_file.name)
        if not m:
            continue
        data = _load(chunk_file, problems)
        if data is None:
            continue
        name = f"coast/{chunk_file.name}"
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"{name} : version inattendue {data.get('version')!r}")
        lines = data.get("lines") if isinstance(data.get("lines"), list) else []
        beaches = data.get("beaches") if isinstance(data.get("beaches"), list) else []
        if not isinstance(data.get("lines"), list) or not isinstance(data.get("beaches"), list):
            problems.append(f"{name} : « lines » ou « beaches » n'est pas une liste")
        for item in lines:
            n_lines += 1
            label = f"{name} ({item.get('id', '?') if isinstance(item, dict) else '?'})"
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
                problems.append(f"{label} : ligne sans id")
                continue
            if item.get("shore") not in C.COAST_SHORES:
                problems.append(f"{label} : rivage inconnu {item.get('shore')!r}")
            pts = item.get("points")
            if (not isinstance(pts, list) or len(pts) < 2
                    or any(not isinstance(p, list) or len(p) != 2 or not all(_is_number(v) for v in p) for p in pts)):
                problems.append(f"{label} : points (x, z) invalides")
                continue
        for item in beaches:
            n_beaches += 1
            label = f"{name} ({item.get('id', '?') if isinstance(item, dict) else '?'})"
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
                problems.append(f"{label} : plage sans id")
                continue
            if item.get("kind") not in C.COAST_BEACH_KINDS:
                problems.append(f"{label} : sorte de plage inconnue {item.get('kind')!r}")
            holes = item.get("holes") if isinstance(item.get("holes"), list) else []
            _check_ring(item.get("outer"), True, label, problems)
            for h in holes:
                _check_ring(h, False, label, problems)
    if c_layer.get("lines_count") != n_lines or c_layer.get("beaches_count") != n_beaches:
        problems.append(f"coast : compteurs du manifeste ({c_layer.get('lines_count')} ligne(s), "
                        f"{c_layer.get('beaches_count')} plage(s)) différents des fichiers "
                        f"({n_lines}, {n_beaches})")


def _check_vegetation(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    v_layer = layers.get("vegetation") if isinstance(layers, dict) else None
    if not isinstance(v_layer, dict) or not v_layer.get("present"):
        return
    folder = world / "vegetation"
    if not folder.is_dir():
        problems.append("vegetation : dossier absent")
        return
    axis = RouteAxis(route["x"], route["z"], route["alt_m"]) if route is not None else None
    for chunk_file in sorted(folder.glob("chunk_*.json")):
        m = CHUNK_RE.fullmatch(chunk_file.name)
        if not m:
            continue
        k = int(m.group(1))
        data = _load(chunk_file, problems)
        if data is None:
            continue
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"vegetation/{chunk_file.name} : version inattendue {data.get('version')!r}")
        items = data.get("areas")
        if not isinstance(items, list):
            problems.append(f"vegetation/{chunk_file.name} : « areas » n'est pas une liste")
            continue
        for item in items:
            if not isinstance(item, dict):
                problems.append(f"vegetation/{chunk_file.name} : élément non objet")
                continue
            vid = item.get("id", "?")
            label = f"vegetation/{chunk_file.name} ({vid})"
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            kind = item.get("kind")
            if kind not in C.VEGETATION_WOODED_KINDS + C.VEGETATION_OPEN_KINDS:
                problems.append(f"{label} : kind inconnu {kind!r}")
            density = item.get("density")
            if kind in C.VEGETATION_OPEN_KINDS:
                density_ok = _is_number(density) and float(density) == C.DENSITY_OPEN
            else:
                density_ok = _is_number(density) and 0.0 < float(density) <= 1.0
            if not density_ok:
                problems.append(f"{label} : density invalide {density!r}")
            outer = item.get("outer")
            holes = item.get("holes")
            if not isinstance(holes, list):
                problems.append(f"{label} : holes n'est pas une liste")
                holes = []
            outer_ok = _check_ring(outer, True, label, problems)
            for h in holes:
                _check_ring(h, False, label, problems)
            if outer_ok and route is not None and axis is not None:
                expected_k, _ = vegetation_chunk_and_y(outer, str(kind), route, axis)
                if expected_k != k:
                    problems.append(f"{label} : tronçon {k} incohérent avec la position (attendu {expected_k})")


def _check_poi(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    p_layer = layers.get("poi") if isinstance(layers, dict) else None
    if not isinstance(p_layer, dict) or not p_layer.get("present"):
        return
    folder = world / "poi"
    if not folder.is_dir():
        problems.append("poi : dossier absent")
        return
    axis = RouteAxis(route["x"], route["z"], route["alt_m"]) if route is not None else None
    for chunk_file in sorted(folder.glob("chunk_*.json")):
        m = CHUNK_RE.fullmatch(chunk_file.name)
        if not m:
            continue
        k = int(m.group(1))
        data = _load(chunk_file, problems)
        if data is None:
            continue
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"poi/{chunk_file.name} : version inattendue {data.get('version')!r}")
        items = data.get("points")
        if not isinstance(items, list):
            problems.append(f"poi/{chunk_file.name} : « points » n'est pas une liste")
            continue
        for item in items:
            if not isinstance(item, dict):
                problems.append(f"poi/{chunk_file.name} : élément non objet")
                continue
            pid = item.get("id", "?")
            label = f"poi/{chunk_file.name} ({pid})"
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            if item.get("kind") not in C.POI_KINDS:
                problems.append(f"{label} : kind inconnu {item.get('kind')!r}")
            x, y, z = item.get("x"), item.get("y"), item.get("z")
            if not (_is_number(x) and _is_number(y) and _is_number(z)):
                problems.append(f"{label} : coordonnées (x, y, z) invalides")
                continue
            if not (_is_number(item.get("radius_m")) and float(item["radius_m"]) > 0):
                problems.append(f"{label} : radius_m invalide")
            if route is not None and axis is not None:
                expected_k, _ = nearest_chunk_and_y(float(x), float(z), route, axis, C.OSM_BAND_M)
                if expected_k != k:
                    problems.append(f"{label} : tronçon {k} incohérent avec la position (attendu {expected_k})")


def _check_water(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    w_layer = layers.get("water") if isinstance(layers, dict) else None
    if not isinstance(w_layer, dict) or not w_layer.get("present"):
        return
    folder = world / "water"
    if not folder.is_dir():
        problems.append("water : dossier absent")
        return
    axis = RouteAxis(route["x"], route["z"], route["alt_m"]) if route is not None else None
    for chunk_file in sorted(folder.glob("chunk_*.json")):
        m = CHUNK_RE.fullmatch(chunk_file.name)
        if not m:
            continue
        k = int(m.group(1))
        data = _load(chunk_file, problems)
        if data is None:
            continue
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"water/{chunk_file.name} : version inattendue {data.get('version')!r}")
        lines = data.get("lines")
        areas = data.get("areas")
        if not isinstance(lines, list):
            problems.append(f"water/{chunk_file.name} : « lines » n'est pas une liste")
            lines = []
        if not isinstance(areas, list):
            problems.append(f"water/{chunk_file.name} : « areas » n'est pas une liste")
            areas = []
        for item in lines:
            if not isinstance(item, dict):
                problems.append(f"water/{chunk_file.name} : ligne non objet")
                continue
            lid = item.get("id", "?")
            label = f"water/{chunk_file.name} ({lid})"
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            if item.get("kind") not in C.WATER_LINE_KINDS:
                problems.append(f"{label} : kind de ligne inconnu {item.get('kind')!r}")
            if not (_is_number(item.get("width_m")) and float(item["width_m"]) > 0):
                problems.append(f"{label} : width_m invalide")
            pts = item.get("points")
            if not isinstance(pts, list) or len(pts) < 2:
                problems.append(f"{label} : points de ligne invalides")
                continue
            bad_pt = False
            for pt in pts:
                if not isinstance(pt, list) or len(pt) != 3 or not all(_is_number(v) for v in pt):
                    problems.append(f"{label} : point [x, z, y] invalide {pt!r}")
                    bad_pt = True
                    break
            if not bad_pt and route is not None and axis is not None:
                # Règle du producteur : chaque sommet va au tronçon de son point de route le plus proche. Le
                # centre du morceau ne suffit pas quand la route repasse près d'elle-même (aller-retour, routes
                # parallèles) : il peut être plus près de l'autre passage que chacun des sommets.
                near = {nearest_chunk_and_y(float(p[0]), float(p[1]), route, axis, C.OSM_BAND_M)[0] for p in pts}
                if k not in near:
                    expected = sorted(v for v in near if v is not None)
                    problems.append(f"{label} : tronçon {k} incohérent avec la position "
                                    f"(attendu {expected[0] if len(expected) == 1 else expected})")
        for item in areas:
            if not isinstance(item, dict):
                problems.append(f"water/{chunk_file.name} : zone non objet")
                continue
            aid = item.get("id", "?")
            label = f"water/{chunk_file.name} ({aid})"
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            if item.get("kind") not in C.WATER_AREA_KINDS:
                problems.append(f"{label} : kind de zone inconnu {item.get('kind')!r}")
            if not _is_number(item.get("level_y")):
                problems.append(f"{label} : level_y invalide")
            outer = item.get("outer")
            holes = item.get("holes")
            if not isinstance(holes, list):
                problems.append(f"{label} : holes n'est pas une liste")
                holes = []
            outer_ok = _check_ring(outer, True, label, problems)
            for h in holes:
                _check_ring(h, False, label, problems)
            if outer_ok and item.get("kind") == "river":
                _check_river_levels(item, outer, holes, label, problems)
            if outer_ok and item.get("kind") == "sea":
                _check_sea_area(item, label, problems)
            elif outer_ok and route is not None and axis is not None:
                expected_k, _ = area_chunk_and_y(outer, route, axis)   # règle du bord (K3-04)
                if expected_k != k:
                    problems.append(f"{label} : tronçon {k} incohérent avec la position (attendu {expected_k})")


def _check_river_levels(item: dict, outer: list, holes: list, label: str, problems: list[str]) -> None:
    """Aire `river` (format 1.10, §8) : `outer_y` de la longueur de `outer`, `holes_y` parallèle à `holes`,
    altitudes finies (K3-07). Facultatifs : absents, l'engine prend `level_y`."""
    oy = item.get("outer_y")
    if oy is not None and (not isinstance(oy, list) or len(oy) != len(outer)
                           or not all(_is_number(v) for v in oy)):
        problems.append(f"{label} : outer_y invalide (une altitude finie par sommet de outer)")
    hy = item.get("holes_y")
    if hy is not None:
        if not isinstance(hy, list) or len(hy) != len(holes):
            problems.append(f"{label} : holes_y invalide (une liste par île)")
        else:
            for h, ys in zip(holes, hy):
                if (not isinstance(ys, list) or not isinstance(h, list) or len(ys) != len(h)
                        or not all(_is_number(v) for v in ys)):
                    problems.append(f"{label} : holes_y invalide (une altitude finie par sommet de l'île)")
                    break


def _check_bridges(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    """Couche bridges (format 1.9, §8 septies, lot EA4) : ponts par tronçon, axe sur la route du parcours."""
    _check_structures(world, layers, route, problems, "bridges", "bridge", "pont")


def _check_tunnels(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    """Couche tunnels (format 1.11, §8 octies, lot EA5) : tunnels par tronçon, axe sur la route du parcours."""
    _check_structures(world, layers, route, problems, "tunnels", "tunnel", "tunnel")


def _check_structures(world: Path, layers: dict, route: dict | None, problems: list[str], layer: str, kind: str,
                      noun: str) -> None:
    """Ouvrages d'une couche (ponts ou tunnels, même forme) : fichiers par tronçon, id, kind, demi-largeur, axe
    [x, z, y] sur la route du parcours ; piles [x, z, y_tablier, y_pied] pour les ponts ; compte du manifeste."""
    b_layer = layers.get(layer) if isinstance(layers, dict) else None
    if not isinstance(b_layer, dict) or not b_layer.get("present"):
        return
    folder = world / layer
    count = 0
    for chunk_file in sorted(folder.glob("chunk_*.json")) if folder.is_dir() else []:
        if not CHUNK_RE.fullmatch(chunk_file.name):
            continue
        data = _load(chunk_file, problems)
        if data is None:
            continue
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"{layer}/{chunk_file.name} : version inattendue {data.get('version')!r}")
        items = data.get(layer)
        if not isinstance(items, list):
            problems.append(f"{layer}/{chunk_file.name} : « {layer} » n'est pas une liste")
            continue
        for item in items:
            label = f"{layer}/{chunk_file.name} ({item.get('id', '?') if isinstance(item, dict) else '?'})"
            if not isinstance(item, dict):
                problems.append(f"{label} : {noun} non objet")
                continue
            count += 1
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            if item.get("kind") != kind:
                problems.append(f"{label} : kind inconnu {item.get('kind')!r}")
            if not (_is_number(item.get("half_width_m")) and float(item["half_width_m"]) > 0):
                problems.append(f"{label} : half_width_m invalide")
            pts = item.get("points")
            if not (isinstance(pts, list) and len(pts) >= 2
                    and all(isinstance(p, list) and len(p) == 3 and all(_is_number(v) for v in p) for p in pts)):
                problems.append(f"{label} : axe [x, z, y] invalide")
                continue
            if kind == "bridge":
                piers = item.get("piers")
                if not (isinstance(piers, list)
                        and all(isinstance(p, list) and len(p) == 4 and all(_is_number(v) for v in p) for p in piers)):
                    problems.append(f"{label} : piles [x, z, y_tablier, y_pied] invalides")
            if route is not None:
                axis = RouteAxis(route["x"], route["z"], route["alt_m"])
                gap, _ = axis.nearest(np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float), 50.0)
                if not np.all(np.isfinite(gap) & (gap < 1.0)):
                    problems.append(f"{label} : axe {'du tablier' if kind == 'bridge' else 'du tube'} hors de la "
                                    "route du parcours")
    if isinstance(b_layer.get("count"), int) and b_layer["count"] != count:
        problems.append(f"{layer} : {count} {noun}(s) dans les fichiers, {b_layer['count']} au manifeste")


def _check_roads(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    """Couche roads (format 1.5, §8 ter) : routes voisines découpées par tronçon, hors de la route du parcours."""
    r_layer = layers.get("roads") if isinstance(layers, dict) else None
    if not isinstance(r_layer, dict) or not r_layer.get("present"):
        return
    folder = world / "roads"
    if not folder.is_dir():
        problems.append("roads : dossier absent")
        return
    axis = RouteAxis(route["x"], route["z"], route["alt_m"]) if route is not None else None
    for chunk_file in sorted(folder.glob("chunk_*.json")):
        m = CHUNK_RE.fullmatch(chunk_file.name)
        if not m:
            continue
        k = int(m.group(1))
        data = _load(chunk_file, problems)
        if data is None:
            continue
        if not str(data.get("version", "")).startswith("1."):
            problems.append(f"roads/{chunk_file.name} : version inattendue {data.get('version')!r}")
        lines = data.get("lines")
        if not isinstance(lines, list):
            problems.append(f"roads/{chunk_file.name} : « lines » n'est pas une liste")
            continue
        for item in lines:
            if not isinstance(item, dict):
                problems.append(f"roads/{chunk_file.name} : ligne non objet")
                continue
            label = f"roads/{chunk_file.name} ({item.get('id', '?')})"
            if not isinstance(item.get("id"), str) or not item.get("id"):
                problems.append(f"{label} : id invalide")
            if item.get("kind") not in C.ROAD_KINDS:
                problems.append(f"{label} : kind inconnu {item.get('kind')!r}")
            lanes = item.get("lanes")
            if not (isinstance(lanes, int) and not isinstance(lanes, bool) and 1 <= lanes <= 8):
                problems.append(f"{label} : lanes invalide {lanes!r}")
            if not isinstance(item.get("oneway"), bool):
                problems.append(f"{label} : oneway n'est pas un booléen")
            speed = item.get("speed_kmh")
            if not (_is_number(speed) and 0 < float(speed) <= 150):
                problems.append(f"{label} : speed_kmh invalide {speed!r}")
            pts = item.get("points")
            if not isinstance(pts, list) or len(pts) < 2:
                problems.append(f"{label} : points de ligne invalides")
                continue
            if not all(isinstance(pt, list) and len(pt) == 3 and all(_is_number(v) for v in pt) for pt in pts):
                problems.append(f"{label} : point [x, z, y] invalide")
                continue
            if route is None or axis is None:
                continue
            xs = np.array([p[0] for p in pts], dtype=float)
            zs = np.array([p[1] for p in pts], dtype=float)
            gap, _ = axis.nearest(xs, zs, C.OSM_BAND_M)
            if np.isfinite(gap).any() and float(np.nanmin(np.where(np.isfinite(gap), gap, np.inf))) < C.ROAD_ROUTE_GAP_M - 0.5:
                problems.append(f"{label} : point à moins de {C.ROAD_ROUTE_GAP_M:.0f} m de la route du parcours")
            for px, pz in ((xs[0], zs[0]), (xs[-1], zs[-1])):
                expected_k, _ = nearest_chunk_and_y(float(px), float(pz), route, axis, C.OSM_BAND_M)
                if expected_k != k:
                    problems.append(f"{label} : tronçon {k} incohérent avec la position (attendu {expected_k})")
                    break


def _check_segments(world: Path, layers: dict, route: dict | None, problems: list[str]) -> None:
    """Couche segments (format 1.3, §8 bis) : bornes dans le parcours, identifiants uniques, types."""
    s_layer = layers.get("segments") if isinstance(layers, dict) else None
    if not isinstance(s_layer, dict) or not s_layer.get("present"):
        return
    data = _load(world / str(s_layer.get("file", SEG.LAYER_FILE)), problems)
    if data is None:
        return
    if not str(data.get("version", "")).startswith("1."):
        problems.append(f"segments : version inattendue {data.get('version')!r}")
    items = data.get("segments")
    if not isinstance(items, list):
        problems.append("segments : « segments » n'est pas une liste")
        return
    if len(items) > SEG.MAX_SEGMENTS:
        problems.append(f"segments : {len(items)} segments, au plus {SEG.MAX_SEGMENTS}")
    if s_layer.get("count") is not None and s_layer.get("count") != len(items):
        problems.append(f"segments : manifeste count = {s_layer.get('count')}, fichier : {len(items)}")
    length = float(route["length_m"]) if route is not None else None
    seen: set[str] = set()
    for k, item in enumerate(items, 1):
        if not isinstance(item, dict):
            problems.append(f"segments : élément {k} non objet")
            continue
        sid = item.get("id")
        label = f"segments ({sid if isinstance(sid, str) else k})"
        if not isinstance(sid, str) or not sid:
            problems.append(f"{label} : id invalide")
        elif sid in seen:
            problems.append(f"{label} : identifiant en double")
        else:
            seen.add(sid)
        kind = item.get("type")
        if kind not in SEG.TYPES:
            problems.append(f"{label} : type inconnu {kind!r}")
        cat = item.get("category")
        if kind == "climb" and cat not in SEG.CATEGORIES:
            problems.append(f"{label} : catégorie inconnue {cat!r}")
        if kind == "sprint" and cat is not None:
            problems.append(f"{label} : un sprint n'a pas de catégorie")
        if item.get("source") not in ("auto", "manual"):
            problems.append(f"{label} : source inconnue {item.get('source')!r}")
        s0, s1 = item.get("s_start"), item.get("s_end")
        if not (_is_number(s0) and _is_number(s1)):
            problems.append(f"{label} : s_start ou s_end invalide")
            continue
        if not float(s0) < float(s1):
            problems.append(f"{label} : s_start ({s0}) doit être inférieur à s_end ({s1})")
        if float(s0) < 0 or (length is not None and float(s1) > length + 0.1):
            problems.append(f"{label} : {s0}–{s1} m hors du parcours")


def verify_world(world: Path) -> list[str]:
    """Liste des problèmes d'un `.world` ; liste vide si le parcours est valide."""
    world = Path(world)
    if not world.is_dir():
        return [f"dossier introuvable : {world}"]
    problems: list[str] = []
    manifest = _load(world / "manifest.json", problems)
    if manifest is None:
        return problems
    _check_manifest(manifest, problems)
    mroute = manifest.get("route") if isinstance(manifest.get("route"), dict) else {}
    route = _load(world / str(mroute.get("file", "route.json")), problems)
    if route is not None:
        before = len(problems)
        _check_route(route, mroute, problems)
        if len(problems) > before:
            route = None                      # route invalide : pas de contrôle de bande
    layers = manifest.get("layers", {})
    _check_terrain(world, layers, route, problems)
    _check_biome(world, layers, problems)
    _check_buildings(world, layers, route, problems)
    _check_vegetation(world, layers, route, problems)
    _check_poi(world, layers, route, problems)
    _check_water(world, layers, route, problems)
    _check_coast(world, layers, route, problems)
    _check_roads(world, layers, route, problems)
    _check_bridges(world, layers, route, problems)
    _check_tunnels(world, layers, route, problems)
    _check_segments(world, layers, route, problems)
    return problems


def world_info(world: Path) -> dict:
    """Résumé d'un `.world` valide : nom, longueur, type, pentes extrêmes, D+, points limités."""
    world = Path(world)
    manifest = json.loads((world / "manifest.json").read_text(encoding="utf-8"))
    mroute = manifest.get("route", {})
    route = json.loads((world / mroute.get("file", "route.json")).read_text(encoding="utf-8"))
    alt = route["alt_m"]
    climb = sum(max(b - a, 0.0) for a, b in zip(alt, alt[1:]))
    return {
        "name": manifest.get("name"),
        "length_m": route["length_m"],
        "type": route["type"],
        "grade_max_pct": max(route["grade_pct"]),
        "grade_min_pct": min(route["grade_pct"]),
        "climb_m": round(climb, 1),
        "grade_clamped_points": mroute.get("grade_clamped_points", 0),
        "alt_source": mroute.get("alt_source", "gpx"),
        "terrain": manifest.get("layers", {}).get("terrain", {"present": False}),
        "biome": manifest.get("layers", {}).get("biome", {"present": False}),
        "segments": _segments_for_info(world, manifest),
    }


def _segments_for_info(world: Path, manifest: dict) -> list[dict] | None:
    """Segments de la couche, ou None si elle est absente."""
    s_layer = manifest.get("layers", {}).get("segments") or {}
    if not s_layer.get("present"):
        return None
    data = json.loads((world / s_layer.get("file", SEG.LAYER_FILE)).read_text(encoding="utf-8"))
    return data["segments"]
