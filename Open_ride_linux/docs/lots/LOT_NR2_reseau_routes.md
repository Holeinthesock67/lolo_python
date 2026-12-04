# Lot NR2 : tenue au réseau de la création des routes

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Miroirs Overpass, état RÉSEAU distinct d'un refus, reprises différées, `route-prefetch` pour une nuit en `--offline` | Python | NR1 | Petite | En cours (codé le 3 décembre, PR ouverte) |

Chantier A2 de la conception « Automatiser la création de parcours » (3/12). Au contrôle final du plan C, quatre
routes (Grenoble, Lyon, Tromsø, Cabo de Gata) ont été perdues sur deux passages pour des erreurs 502 d'Overpass.

## Livraison
- `osm.OverpassClient` : miroirs dans l'ordre (overpass-api.de, overpass.kumi.systems, overpass.private.coffee ;
  `OPENRIDE_OVERPASS_URLS`), bascule immédiate sur 429, 5xx, délai, réponse coupée ou page d'erreur HTML ; reprises
  à 2, 4, 8 s après un tour complet ; même clé de cache.
- `errors.NetworkError` (serveur injoignable, Overpass ou MNT) et `errors.CacheMissError` (`--offline`), sous-classes
  de `CompileError`.
- `route_precheck.run_queue` : route en RÉSEAU remise en fin de file et rejouée après 10, 30, 90 min.
- `openride-compiler route-prefetch PACK [--only] [--archive DOSSIER]` : construction d'essai en ligne dans un
  dossier jetable (couches du `pack.toml`), cache rempli pour la nuit ; archive des réponses OpenStreetMap.
- Tests : `compiler/tests/test_route_precheck.py`.
- Reste : branchement dans la file des bancs (chantier A3, une route par entrée) ; essai de 30 min sur le PC.
