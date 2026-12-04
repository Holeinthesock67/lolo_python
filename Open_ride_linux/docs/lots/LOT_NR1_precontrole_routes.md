# Lot NR1 : pré-contrôle des recettes de route sans le jeu

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Pré-contrôle d'une recette de route dans le cloud, sans Godot : `route-precheck`, raisons de refus en mots | Python | O16 | Moyenne | En cours (codé le 3 décembre, PR ouverte, essai réel à faire) |

Chantier A1 de la conception « Automatiser la création de parcours » (3/12, version courte choisie par le
propriétaire). Une erreur de recette doit se voir en 2 minutes dans le cloud, pas après une nuit de bancs sur le
PC : Irohazaka, refusée au contrôle final du plan C (715 m au lieu de 440 m), l'aurait été tout de suite.

## Livraison
- `compiler/src/openride_compiler/route_precheck.py` et `openride-compiler route-precheck PACK [--only ID,ID]
  [--out DOSSIER] [--offline] [--reprises-differees 10,30,90] [--longueur-km MIN,MAX]`.
- Contrôles : proximité des points (refus au-delà de 250 m, alerte au-delà de 100 m), chemin permis par tronçon,
  détour, source d'altitude prédite (règle de `pipeline._route_altitude` : plus de 5 % des points à plus de 50 m du
  MNT = MNT pour toute la route, refus), longueur et dénivelé à ± 5 %, pente sur 100 m (refus au-delà de 25 %,
  alerte au-delà de 18 %), marches de plus de 40 %, tunnels (alerte au-delà de 1 km ou 10 %), ponts, voies rapides
  (alerte au-delà de 20 %), plage de longueur, zones privées de la liste locale.
- Rapports `precheck.json` et `precheck.md` (lot et route), sans coordonnée : un point est désigné par son numéro
  dans la recette, un lieu par son kilomètre. Codes de sortie : 0, 1 (refus), 3 (RÉSEAU, lot NR2).
- Tests : `compiler/tests/test_route_precheck.py` (cas d'Irohazaka reproduit sur un tunnel synthétique).
- Reste : seuils d'alerte à calibrer sur les routes du plan C ; essai réel quand un serveur Overpass répond au
  cloud (le 3/12 au soir, aucun ne répondait) ou sur le PC.
