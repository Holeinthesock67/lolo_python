"""Épingles des parcours sur le globe du menu (lot SP1, sélecteur de parcours, décision du propriétaire du 30 novembre).

Le globe du menu ne sert plus au monde ouvert (abandonné) : il montre les parcours installés, une épingle chacun,
et « Lancer ce parcours » ouvre l'écran Prêt du parcours. Tout est local : aucune requête réseau.

Deux sources, module pur (aucune entrée-sortie) :

- un parcours compilé depuis une vraie trace (`compiler.name` du manifeste = `openride-compiler` : cols et tours du
  pack, traces importées) : origine du manifeste (premier point de la route), **arrondie au dixième de degré**
  (une dizaine de kilomètres), assez pour un globe et jamais la position exacte d'un départ privé ; lieu écrit :
  `region` puis `country` de la fiche ;
- un parcours de démonstration (biomes inventés, origine fictive 45° N, 2° E commune à tous) : `DEMO_PINS`, la
  région du monde que son paysage évoque, au degré près, avec le nom de cette région.

Les autres (démonstration de recette, vélodrome, parcours sans origine) n'ont pas d'épingle : ils restent dans la
liste des parcours.
"""

from __future__ import annotations

from typing import Any

REAL_COMPILER = "openride-compiler"
PIN_DECIMALS = 1

# Parcours de démonstration du jeu de base (`openride_compiler.demo_biomes.DEMO_SET`) : (latitude, longitude, lieu
# écrit sur l'épingle). Paysage inventé : l'épingle est posée dans une région connue pour ce paysage.
DEMO_PINS: dict[str, tuple[float, float, str]] = {
    "demo": (42.8, 0.5, "Pyrénées (parcours inventé)"),
    "demo-biomes-paysages": (61.0, 6.0, "Fjords de Norvège"),
    "demo-japon": (35.7, 138.3, "Japon"),
    "demo-circuit": (46.0, 3.0, "Bocage du centre de la France"),
    "demo-recif": (-18.0, 147.0, "Grande Barrière de corail"),
    "demo-volcan": (19.4, -155.3, "Hawaï"),
    "demo-biomes-sud": (14.0, -4.0, "Sahel"),
    "demo-biomes-nord": (68.0, 25.0, "Laponie"),
    "demo-biomes-forets": (-38.0, 146.0, "Victoria, Australie"),
    "demo-corniche": (43.7, 7.3, "Côte d'Azur"),
    "demo-vignes": (47.0, 4.8, "Bourgogne"),
    "demo-alpages": (46.6, 8.0, "Alpes suisses"),
    "demo-littoral": (48.3, -4.4, "Bretagne"),
    "demo-jungle": (-3.5, -62.0, "Amazonie"),
    "demo-savane": (-2.3, 34.8, "Serengeti"),
    "demo-landes": (57.3, -4.5, "Highlands d'Écosse"),
    "demo-canyons": (36.5, -112.0, "Plateau du Colorado"),
    "demo-dunes": (24.5, 9.5, "Sahara"),
    "demo-delta": (10.0, 105.8, "Delta du Mékong"),
    "demo-taiga": (62.0, 31.0, "Carélie"),
    "demo-bush": (-33.7, 150.3, "Montagnes Bleues, Australie"),
    "demo-grands-cedres": (47.8, -123.8, "Péninsule Olympique"),
    "demo-nuages": (10.3, -84.8, "Monteverde, Costa Rica"),
    "demo-chenes": (47.6, 1.9, "Sologne"),
    "demo-banquise": (78.5, 16.0, "Svalbard"),
    "demo-altiplano": (-19.5, -67.5, "Altiplano, Bolivie"),
    "demo-steppes": (47.5, 104.0, "Mongolie"),
    "demo-toundra": (64.0, -110.0, "Grand Nord canadien"),
    "demo-prairies": (45.3, 2.8, "Massif central"),
    "demo-oliviers": (43.7, 5.5, "Provence"),
    "demo-moissons": (48.3, 1.6, "Beauce"),
    "demo-lagune": (25.8, -80.1, "Miami Beach (ville néon inventée)"),   # Avenue de la Lagune, lot NV6
}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _place_of(library: dict | None) -> str:
    """Lieu écrit d'un vrai parcours : « région, pays » de la fiche, ce qui existe des deux."""
    lib = library or {}
    parts = [str(lib[k]).strip() for k in ("region", "country") if isinstance(lib.get(k), str) and lib[k].strip()]
    return ", ".join(parts)


def pin_of(route_id: str, manifest: dict | None, library: dict | None = None) -> dict | None:
    """Épingle `{lat, lon, place}` d'un parcours, ou None s'il n'en a pas (voir l'en-tête du module)."""
    if route_id in DEMO_PINS:
        lat, lon, place = DEMO_PINS[route_id]
        return {"lat": lat, "lon": lon, "place": place}
    manifest = manifest or {}
    compiler = manifest.get("compiler")
    if not isinstance(compiler, dict) or compiler.get("name") != REAL_COMPILER:
        return None
    origin = manifest.get("origin")
    if not isinstance(origin, dict):
        return None
    lat, lon = _number(origin.get("lat")), _number(origin.get("lon"))
    if lat is None or lon is None or not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        return None
    return {"lat": round(lat, PIN_DECIMALS), "lon": round(lon, PIN_DECIMALS), "place": _place_of(library)}
