# Lot NR3 : retour d'expérience des échecs de création des routes

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Pré-contrôle complété après le bilan des 16 échecs (28/11 au 3/12) : repassage, relief lu, densité du décor, couches du banc au préchargement | Python | NR1, NR2 | Petite | En cours (codé le 4 décembre, PR ouverte) |

Bilan du 4/12 : sur les 16 échecs de génération rencontrés depuis le 28/11, quatre n'étaient vus ni par le
pré-contrôle (NR1) ni par la tenue au réseau (NR2). Ce lot ajoute ce qui se mesure sans le jeu ; le rendu reste au
banc du PC et à la revue des captures.

## Livraison
- Contrôle `repassage` (alerte) : la route repasse à moins de 15 m d'elle-même, à plus de 100 m d'écart de
  kilomètre, avec plus de 1 m d'écart d'altitude, hors ponts et tunnels (sol en marches ou route qui se recouvre,
  cas de Sevrier, Lyon et Grenoble le 28/11). Mesure `repassages`.
- Relief lu : mesures `relief` et `relief_repli` ; alerte `relief` quand le service (IGN, FABDEM) a dû se replier.
- Densité du décor, mesurée par `route-prefetch` sur la construction d'essai : maisons et végétation par km (maximum
  et km concerné), taille du `.world` par km ; alerte `densite` au-delà de 800 maisons sur un km ou 3 Mo par
  morceau (seuils provisoires, à calibrer ; Madère au km 30). `--out DOSSIER` écrit les rapports.
- `route-prefetch --layers` : mêmes couches que la construction de nuit (le cache était incomplet quand le banc
  demandait plus de couches que le `pack.toml`, rROUTES2 le 30/11).
- Tests : `compiler/tests/test_route_precheck.py`.
- Reste : file des bancs (A3) qui rejoue une seule route ; calibrer les seuils de densité sur les routes du plan C.
