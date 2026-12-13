"""Chaîne de traitement GPX → couche route (lot B1 §3.2, format §3 et §4).

Lecture, projection UTM, nettoyage, type de parcours, ré-échantillonnage tous les 10 m,
altitude lissée, pente, cap et coordonnées géographiques. Tout est vectorisé avec numpy,
sauf le nettoyage qui compare chaque point au dernier point gardé.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.signal import savgol_filter

from . import constants as C
from .elevation import ElevationProvider
from .errors import CompileError
from .frame import LocalFrame, utm_transformer, utm_zone_of  # noqa: F401 (réexportés)
from .gpx import GpxPoint



@dataclass
class CompiledRoute:
    route: dict                  # contenu de route.json
    utm_zone: str                # par exemple « 32T »
    grade_clamped_points: int
    alt_source: str = "gpx"      # « gpx » ou nom du fournisseur d'altitude (lot B2)
    alt_check: dict | None = None  # écarts GPX / MNT observés (lot B2 §3.3)


# --- étapes ---------------------------------------------------------------------------------

def _clean(xy: np.ndarray, ele: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Supprime les points à moins de MIN_STEP_M (horizontal) du dernier point gardé."""
    keep = [0]
    lx, ly = xy[0]
    for i in range(1, len(xy)):
        x, y = xy[i]
        if math.hypot(x - lx, y - ly) >= C.MIN_STEP_M:
            keep.append(i)
            lx, ly = x, y
    return xy[keep], ele[keep]


def _cumulative(xy: np.ndarray) -> np.ndarray:
    return np.concatenate(([0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))))


def _close_loop(xy: np.ndarray, ele: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ajoute le premier point à la fin ; retire d'abord les derniers points trop proches du départ."""
    end = len(xy)
    while end > 1 and math.hypot(*(xy[end - 1] - xy[0])) < C.MIN_STEP_M:
        end -= 1
    return np.vstack((xy[:end], xy[:1])), np.concatenate((ele[:end], ele[:1]))


def sample_positions(length_m: float, ds_m: float = C.DS_M) -> np.ndarray:
    """Abscisses s_i = i·ds pour i < n−1, et s_{n−1} = length_m (format §4).

    n = ⌊length / ds⌋ + 1, plus 1 si un reste d'au moins LENGTH_EPS_M existe.
    """
    k = int(length_m // ds_m)
    rem = length_m - k * ds_m
    n = k + 1 if rem < C.LENGTH_EPS_M else k + 2
    s = np.arange(n, dtype=float) * ds_m
    s[-1] = length_m
    return s


def _smooth_altitude(alt_raw: np.ndarray, s: np.ndarray) -> np.ndarray:
    """Savitzky-Golay (fenêtre 11, ordre 2, mode « interp ») sur les points ré-échantillonnés.

    Le filtre suppose un pas régulier, or le dernier point est à `length_m`, souvent à moins
    de 10 m de l'avant-dernier. Les valeurs dont la fenêtre contient ce dernier point sont donc
    recalculées comme le fait le mode « interp » (polynôme d'ordre 2 ajusté sur les 11 derniers
    points), mais avec leurs vraies abscisses. Avec un pas régulier, le résultat est identique.
    """
    alt = savgol_filter(alt_raw, C.SAVGOL_WINDOW, C.SAVGOL_ORDER, mode="interp")
    w, half = C.SAVGOL_WINDOW, C.SAVGOL_WINDOW // 2
    ss, aa = s[-w:], alt_raw[-w:]
    if not np.allclose(np.diff(ss), ss[1] - ss[0]):
        ref = ss[-1]
        coeffs = np.polyfit(ss - ref, aa, C.SAVGOL_ORDER)
        alt[-(half + 1):] = np.polyval(coeffs, ss[-(half + 1):] - ref)
    return alt


REPASS_SAME_ROAD_M = 8.0     # deux passages sur la même chaussée (largeur d'une route, voies comprises)
REPASS_MIN_GAP_M = 100.0     # écart d'abscisse minimal : deux passages, pas deux points voisins
REPASS_MAX_DALT_M = 3.0      # au-delà, croisement à deux niveaux voulu (pont, lacet en spirale) : laissé
REPASS_PARALLEL_SIN = 0.5           # caps à moins de 30° (ou de 150° à 180°) : même route repassée (MR21)
REPASS_PARALLEL_MAX_DALT_M = 12.0   # … au-delà, deux routes superposées (corniche au-dessus d'une autre) : laissées
REPASS_TAPER_M = 100.0       # raccord de part et d'autre d'un repassage


def _unify_repasses(alt: np.ndarray, x: np.ndarray, z: np.ndarray, s: np.ndarray) -> tuple[np.ndarray, int]:
    """Lot MR16 (lac de Garde, Sirmione, 11/12) : la route repasse au même endroit (aller-retour court, boucle dans
    un bourg) ; le lissage donnait aux deux passages des altitudes différentes de 1 à 2 m, d'où deux chaussées et
    deux tunnels décalés en hauteur (bande noire à l'écran). Les deux passages prennent leur altitude moyenne,
    raccordée sur 100 m de part et d'autre. Un écart de plus de 3 m est un vrai passage à deux niveaux, laissé.
    Rend l'altitude et le nombre de points ramenés."""
    from scipy.spatial import cKDTree

    pts = np.column_stack((x, z))
    pairs = cKDTree(pts).query_pairs(REPASS_SAME_ROAD_M, output_type="ndarray")
    if len(pairs) == 0:
        return alt, 0
    i, j = pairs[:, 0], pairs[:, 1]
    # MR21 (Varèse, 12/12) : deux passages parallèles ou en sens inverse (même route, aller-retour vers un village)
    # sont la même chaussée quel que soit l'écart du lissage (jusqu'à 4,6 m : chaussée du dessus et ses talus vus par
    # en dessous, grande zone noire à l'écran) ; seul un croisement en biais au-delà de 3 m est un vrai pont.
    hx, hz = np.gradient(x), np.gradient(z)
    norm = np.hypot(hx, hz) + 1e-9
    cross = np.abs(hx[i] * hz[j] - hz[i] * hx[j]) / (norm[i] * norm[j])   # |sin| de l'angle entre les deux caps
    dalt = np.abs(alt[i] - alt[j])
    same_road = (cross <= REPASS_PARALLEL_SIN) & (dalt <= REPASS_PARALLEL_MAX_DALT_M)
    keep = (np.abs(s[i] - s[j]) > REPASS_MIN_GAP_M) & ((dalt <= REPASS_MAX_DALT_M) | same_road)
    i, j = i[keep], j[keep]
    if len(i) == 0:
        return alt, 0
    total = np.zeros(len(alt))
    count = np.zeros(len(alt))
    for a, b in ((i, j), (j, i)):   # cible de chaque point : moyenne avec tous ses autres passages
        np.add.at(total, a, alt[b])
        np.add.at(count, a, 1.0)
    matched = np.flatnonzero(count)
    target = (alt[matched] * count[matched] + total[matched]) / (2.0 * count[matched])
    d = np.zeros(len(alt))
    d[matched] = target - alt[matched]
    # raccord : entre deux points ramenés proches, interpolation ; ailleurs, décroissance sur REPASS_TAPER_M
    sm, dm = s[matched], d[matched]
    k = np.searchsorted(sm, s)
    lo, hi = np.clip(k - 1, 0, len(sm) - 1), np.clip(k, 0, len(sm) - 1)
    for n in np.flatnonzero(count == 0):
        a, b = lo[n], hi[n]
        da, db = s[n] - sm[a], sm[b] - s[n]
        if a != b and da > 0 and db > 0 and sm[b] - sm[a] <= 2 * REPASS_TAPER_M:
            d[n] = dm[a] + (dm[b] - dm[a]) * da / (sm[b] - sm[a])
        else:
            wa = max(0.0, 1.0 - abs(da) / REPASS_TAPER_M)
            wb = max(0.0, 1.0 - abs(db) / REPASS_TAPER_M)
            d[n] = dm[a] * wa if wa >= wb else dm[b] * wb
    return alt + d, len(matched)


def _grade(alt: np.ndarray, s: np.ndarray, loop: bool) -> np.ndarray:
    """Pente en % par différences centrées (environ 20 m), simples aux extrémités d'un tracé ouvert.

    Boucle : différences centrées circulaires sur les n − 1 points distincts, le dernier
    point reprend la valeur du premier.
    """
    if loop:
        a, ss, length = alt[:-1], s[:-1], s[-1]
        da = np.roll(a, -1) - np.roll(a, 1)
        dsv = np.roll(ss, -1) - np.roll(ss, 1)
        dsv[0] += length
        dsv[-1] += length
        g = 100.0 * da / dsv
        return np.append(g, g[0])
    g = np.empty_like(alt)
    g[1:-1] = (alt[2:] - alt[:-2]) / (s[2:] - s[:-2])
    g[0] = (alt[1] - alt[0]) / (s[1] - s[0])
    g[-1] = (alt[-1] - alt[-2]) / (s[-1] - s[-2])
    return 100.0 * g


def _heading(x: np.ndarray, z: np.ndarray, loop: bool) -> np.ndarray:
    """Cap en degrés dans [0, 360) : atan2(Δx, −Δz) sur les voisins, puis moyenne circulaire sur 3 points."""
    if loop:
        xr, zr = x[:-1], z[:-1]
        dx, dz = np.roll(xr, -1) - np.roll(xr, 1), np.roll(zr, -1) - np.roll(zr, 1)
    else:
        dx, dz = np.empty_like(x), np.empty_like(z)
        dx[1:-1], dz[1:-1] = x[2:] - x[:-2], z[2:] - z[:-2]
        dx[0], dz[0] = x[1] - x[0], z[1] - z[0]
        dx[-1], dz[-1] = x[-1] - x[-2], z[-1] - z[-2]
    raw = np.arctan2(dx, -dz)
    ux, uy = np.sin(raw), np.cos(raw)
    half = C.HEADING_SMOOTH_POINTS // 2
    if loop:
        sx = sum(np.roll(ux, k) for k in range(-half, half + 1))
        sy = sum(np.roll(uy, k) for k in range(-half, half + 1))
    else:
        kernel = np.ones(C.HEADING_SMOOTH_POINTS)
        sx = np.convolve(ux, kernel, mode="same")    # aux extrémités : moyenne des points présents
        sy = np.convolve(uy, kernel, mode="same")
    h = np.degrees(np.arctan2(sx, sy)) % 360.0
    return np.append(h, h[0]) if loop else h


# --- chaîne complète ------------------------------------------------------------------------

def _route_altitude(alt_gpx: np.ndarray, lat: np.ndarray, lon: np.ndarray,
                    provider: ElevationProvider | None) -> tuple[np.ndarray, str, dict | None]:
    """Altitude brute de la route aux points ré-échantillonnés (lot B2 §3.3).

    - altitude GPX complète et pas de fournisseur : le GPX ;
    - altitude GPX absente, en tout ou en partie : le MNT ;
    - altitude GPX aberrante (plus de ALT_OUTLIER_FRACTION des points à plus de
      ALT_OUTLIER_M du MNT) : le MNT, avec un avertissement.
    Renvoie (altitude, source, statistiques de l'écart GPX / MNT ou None).
    """
    gpx_complete = not np.isnan(alt_gpx).any()
    if provider is None:
        if not gpx_complete:
            raise CompileError("altitude absente et aucune source MNT fournie")
        return alt_gpx, "gpx", None
    dem = np.asarray(provider.elevations(lat, lon), dtype=float)
    stats = None
    if gpx_complete:
        known = np.isfinite(dem)
        if not known.any():
            return alt_gpx, "gpx", None
        diff = np.abs(alt_gpx[known] - dem[known])
        fraction = float(np.mean(diff > C.ALT_OUTLIER_M))
        stats = {"compared_points": int(known.sum()), "outlier_fraction": round(fraction, 4),
                 "median_abs_diff_m": round(float(np.median(diff)), 2),
                 "max_abs_diff_m": round(float(diff.max()), 2)}
        if fraction <= C.ALT_OUTLIER_FRACTION:
            return alt_gpx, "gpx", stats
        stats["warning"] = (f"altitude GPX jugée aberrante : {fraction:.1%} des points à plus de "
                            f"{C.ALT_OUTLIER_M:.0f} m du MNT ; altitude prise dans {provider.name}")
    if np.isnan(dem).any():
        raise CompileError(f"altitude inconnue du MNT {provider.name} sur "
                           f"{int(np.isnan(dem).sum())} point(s) de la route")
    return dem, provider.name, stats


def compile_route(points: list[GpxPoint], out_and_back: bool = False,
                  provider: ElevationProvider | None = None) -> CompiledRoute:
    """Transforme les points d'un GPX en couche route (dictionnaire de route.json). Lève CompileError.

    Sans `provider`, l'altitude du GPX est obligatoire (comportement du lot B1).
    """
    if len(points) < 2:
        raise CompileError(f"trace trop courte (0 m < {C.MIN_LENGTH_M:.0f} m)")
    lat = np.array([p.lat for p in points])
    lon = np.array([p.lon for p in points])
    ele = np.array([np.nan if p.ele is None else p.ele for p in points])

    # Projection UTM de la zone du premier point, translatée : x vers l'est, z vers le sud.
    frame = LocalFrame.at(float(lat[0]), float(lon[0]))
    xy = np.column_stack(frame.to_xz(lat, lon))

    xy, ele = _clean(xy, ele)
    length = float(_cumulative(xy)[-1]) if len(xy) > 1 else 0.0
    if length < C.MIN_LENGTH_M:
        raise CompileError(f"trace trop courte ({length:.0f} m < {C.MIN_LENGTH_M:.0f} m)")
    if provider is None and np.isnan(ele).any():
        raise CompileError("altitude absente et aucune source MNT fournie")

    if out_and_back:
        kind = "out_and_back"
        xy = np.vstack((xy, xy[-2::-1]))
        ele = np.concatenate((ele, ele[-2::-1]))
    elif math.hypot(*(xy[-1] - xy[0])) < C.LOOP_GAP_M:
        kind = "loop"
        xy, ele = _close_loop(xy, ele)
    else:
        kind = "open"
    loop = kind == "loop"

    # Ré-échantillonnage tous les 10 m de distance horizontale cumulée.
    s_in = _cumulative(xy)
    length = float(s_in[-1])
    s = sample_positions(length)
    x = np.interp(s, s_in, xy[:, 0])
    z = np.interp(s, s_in, xy[:, 1])
    alt_gpx = np.interp(s, s_in, ele)          # NaN là où l'altitude GPX manque
    if loop:
        x[-1], z[-1] = x[0], z[0]
    if len(s) < C.SAVGOL_WINDOW:   # impossible au-delà de 500 m, gardé par sécurité
        raise CompileError(f"trace trop courte ({length:.0f} m < {C.MIN_LENGTH_M:.0f} m)")

    out_lat, out_lon = frame.to_latlon(x, z)
    alt_raw, alt_source, alt_check = _route_altitude(alt_gpx, out_lat, out_lon, provider)

    alt = _smooth_altitude(alt_raw, s)
    alt, _ = _unify_repasses(alt, x, z, s)
    if loop:
        alt[-1] = alt[0]

    grade = _grade(alt, s, loop)
    clamped = int(np.count_nonzero(np.abs(grade) > C.GRADE_LIMIT_PCT))
    grade = np.clip(grade, -C.GRADE_LIMIT_PCT, C.GRADE_LIMIT_PCT)
    heading = _heading(x, z, loop)

    def r(values, digits: int) -> list[float]:
        return [round(float(v), digits) for v in values]

    route = {
        "version": C.ROUTE_VERSION,
        "ds_m": C.DS_M,
        "n": int(len(s)),
        "length_m": round(length, 3),
        "type": kind,
        "lat": r(out_lat, 7),
        "lon": r(out_lon, 7),
        "alt_m": r(alt, 2),
        "alt_raw_m": r(alt_raw, 2),
        "x": r(x, 2),
        "z": r(z, 2),
        "grade_pct": r(grade, 2),
        "heading_deg": [round(float(h), 2) % 360.0 for h in heading],
    }
    return CompiledRoute(route=route, utm_zone=frame.zone, grade_clamped_points=clamped,
                         alt_source=alt_source, alt_check=alt_check)


# --- couche biome (lot U2) ------------------------------------------------------------------

def biome_tile_keys(route: dict, terrain_tiles: dict | None = None) -> dict[str, list[tuple[int, int]]]:
    """Tuiles de la couche biome : celles du terrain (liste du manifeste ou grilles calculées), sinon la
    même sélection que le terrain (bande autour de la route)."""
    from .terrain import LEVELS, select_tiles

    keys: dict[str, list[tuple[int, int]]] = {}
    for level in LEVELS:
        listed = (terrain_tiles or {}).get(level.name)
        if listed:
            keys[level.name] = sorted((int(k[0]), int(k[1])) for k in listed)
        else:
            keys[level.name] = select_tiles(route["x"], route["z"], level)
    return keys


def _coverage_points(keys: dict[str, list[tuple[int, int]]]) -> tuple[np.ndarray, np.ndarray]:
    """Points (x, z) espacés de 500 m au plus sur l'emprise des tuiles (marge du flou comprise) : de quoi
    connaître tous les carrés de 0,1° de WorldCover à lire."""
    from . import biomes as B

    xs, zs = [], []
    for level in B.LEVELS:
        margin = B.MARGIN * level.cell_m
        n = int(np.ceil((level.tile_m + 2 * margin) / 500.0)) + 1
        t = np.linspace(-margin, level.tile_m + margin, n)
        gx, gz = np.meshgrid(t, t)
        for ix, iz in keys.get(level.name, []):
            xs.append(ix * level.tile_m + gx.ravel())
            zs.append(iz * level.tile_m + gz.ravel())
    if not xs:
        return np.empty(0), np.empty(0)
    return np.concatenate(xs), np.concatenate(zs)


def build_biome(route: dict, frame: LocalFrame, keys: dict[str, list[tuple[int, int]]],
                forced: str | None = None, provider: ElevationProvider | None = None,
                landcover=None, osm_client=None, offline: bool = False, log=None,
                forced_variant: dict | None = None):
    """Couche biome (lot U2) : biome imposé, ou classification WorldCover + OSM + altitude + climat (carte de
    Köppen embarquée, lot U24).

    Sans `--offline`, une source injoignable est remplacée par un repli (OSM et altitude seules, ou
    altitude seule) avec un avertissement ; avec `--offline`, une donnée absente du cache est une erreur.
    """
    from . import biomes as B
    from .osm_layers import biome_areas

    log = log or (lambda message: None)
    if forced is not None:
        return B.build_biome_layer(keys, route["x"], route["z"], forced=forced, to_latlon=frame.to_latlon,
                                   forced_variant=forced_variant)
    sources: list[str] = []
    lc_fn = None
    if landcover is not None:
        cx, cz = _coverage_points(keys)
        lat, lon = frame.to_latlon(cx, cz)
        try:
            landcover.prepare(lat, lon)
            lc_fn = landcover.classes
            sources.append(landcover.name)
        except CompileError as exc:
            if offline:
                raise
            log(f"avertissement : occupation du sol indisponible ({exc}) ; biomes tirés d'OSM, de l'altitude "
                "et du climat seulement")
    areas = []
    if osm_client is not None:
        try:
            areas = biome_areas(osm_client.fetch_biome_for_route(route, frame), frame)
            sources.append("osm")
        except CompileError as exc:
            if offline:
                raise
            log(f"avertissement : polygones OSM des biomes indisponibles ({exc}) ; classification sans OSM")
    if provider is not None:
        sources.append("dem")
    sources.append(B.koppen.SOURCE)
    inputs = B.Inputs(to_latlon=frame.to_latlon, landcover=lc_fn,
                      elevation=provider.elevations if provider is not None else None, osm=areas)
    return B.build_biome_layer(keys, route["x"], route["z"], inputs=inputs, sources=sources,
                               forced_variant=forced_variant)
