# Lot PM2 : autres à-coups à l'apparition du parcours, relevé (EN ATTENTE)

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Relevé des à-coups à l'apparition du parcours | GDScript | AC6, PG1 | Petite | En attente (cahier seul, feu vert du propriétaire) |

Statut : cahier seul, **en attente du feu vert du propriétaire (pas avant le 1er décembre)**. Aucun code, aucun banc.

## Pourquoi

La sonde de l'Alpe d'Huez (30/11, PM1 #1233) a montré une image de 156 ms à l'apparition du parcours : panneau et
portiques construits d'un coup (65 ms) et 10 shaders compilés à leur premier dessin, avant leur préchauffage.
Question du propriétaire : y a-t-il d'autres problèmes du même type ? C'est-à-dire des objets construits, ou des
shaders compilés, tous dans la même image quand le parcours apparaît : autres portiques et arches, jingles, décor
vivant, cyclistes du décor, faune, spectateurs, bots.

## Méthode

- Même sonde que PM1 (recette `sonde_alpe.toml` de la branche `claude/project-thread-gn65yi-sonde-alpe` : sim_bench medium à chaud, un passage pour remplir les
  caches puis un passage lu), étendue à plusieurs parcours et biomes : Alpe d'Huez, DB1 « Tour des nouveaux
  paysages », Tour du lac d'Annecy, Ballon d'Alsace, une démo par biome, un départ en monde ouvert (cache séparé).
- Pour chaque parcours, lire saccades.csv :
  - à 0 m, entre l'apparition du parcours et le départ ;
  - dans les 300 premiers mètres.
- Seuil : toute image de plus de **45 ms** est relevée, avec sa cause, ses étapes et ses pipelines. Les captures du
  banc et la préparation des graphismes sont écartées.
- En complément, lecture du code des constructions faites au premier `update` après le chargement (arches, décor
  vivant, cyclistes, faune, spectateurs, bots, sons) : ce qui est construit d'un coup, ce qui n'est pas préchauffé.

## Livrable

Un tableau : cause, parcours concernés, durée, pipelines, correction proposée (préchauffage avant affichage, pose
une par image, construction en tâche de fond). Les corrections sont ensuite proposées en lots séparés, chacun avec
son critère mesuré par la même sonde.
