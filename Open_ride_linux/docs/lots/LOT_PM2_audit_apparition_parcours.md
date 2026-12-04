# Lot PM2 : autres à-coups à l'apparition du parcours, relevé

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Relevé des à-coups à l'apparition du parcours | GDScript | AC6, PG1 | Petite | Livré le 2 décembre 2026 (PR #1234, train #1239) : relevé seul |

Statut : feu vert du propriétaire le 2/12 ; relevé fait (ci-dessous) sur les sondes déjà passées et le code. Aucun code
changé. Le banc étendu à d'autres parcours reste à passer sur le PC.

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

## Relevé (2/12)

Sondes lues (saccades.csv, lecture principale, pas la sonde de contrôle) :

- Alpe d'Huez, main du 30/11, medium à chaud (archive `sonde_alpe_30.tgz`) ;
- DB1 « Tour des nouveaux paysages », banc de pile j27h du 27/11 : low, medium et high à froid, medium à chaud.

Écartées : la préparation des graphismes, les captures du banc, et l'image de 130 à 145 ms du lancement du jeu (avant
tout monde, sans étape). Les images de plus de 45 ms sont toutes à 0 m, entre l'apparition du parcours et le départ :
**en roulant, rien au-dessus de 45 ms dans les 300 premiers mètres**, sur les cinq sondes.

| # | Cause | Où | Durée | Pipelines | Correction proposée |
| --- | --- | --- | --- | --- | --- |
| A | Panneau de pied de montée et portiques construits d'un coup avant leur préchauffage (`arches` 65 ms) | Alpe, chaud | 156 ms, une image | 10 | **PM1 (#1233)** : préchauffer d'abord, poser une marque par image |
| B | Première image du parcours : ruban de route (`route road:-1` 22 à 27 ms) et premiers objets OSM (`osm 0` à `osm 3`, 9 à 13 ms chacun) construits dans la même image | DB1 à froid ; Alpe à chaud (moindre) | 149 à 254 ms à froid ; 49 ms à chaud | 5 à froid, 3 à chaud | Étaler : la route, puis une pièce OSM par image ; les pipelines manquants rejoignent le catalogue (catalogue à refaire, connu) |
| C | Tuiles proches et leurs arbres (`arbres near:x:y` 11 à 37 ms) | DB1 à froid (low, high, medium) | 60 à 100 ms, 3 ou 4 images dans les 3 premières secondes | 0 | Construire les arbres d'une tuile proche en tâche de fond, ou en plusieurs images ; rien à chaud |
| D | Préchauffage des 15 apparences de cyclistes du décor, une par image (pas de 4 à 6 ms, mais images de 46 à 63 ms contre 35 à 40 ms autour) | Toutes les sondes, chaud compris | 0,7 s à environ 20 images/s, sur l'écran de départ | 0 | Faire ces apparences sous l'écran de chargement (avant l'apparition du parcours), ou une image libre entre deux |
| E | **Un pipeline compilé 1,3 à 1,7 s après la fin du préchauffage**, qu'aucune étape ne nomme | Toutes les sondes, **chaud compris** | 47 à 77 ms (61 ms medium à chaud) | 1 | D'abord le nommer : la sonde note les objets ajoutés à la scène dans l'image. Candidats : retrait des doublures, cyclistes du décor montrés, affichage de départ. Puis l'ajouter au catalogue ou au préchauffage |
| F | Bots d'une course (Grand Prix, peloton) : `bots_view.update_view` donne un avatar à **chaque** bot qui n'en a pas, dans la même image (« même au-delà du budget »), avec son étiquette de nom | **Non mesuré** (sondes sans bots) | Inconnue | Inconnu | Sonder un départ de course avec peloton avant tout correctif ; si l'à-coup est là, un avatar par image au départ (niveau le plus simple d'abord) |
| G | Faune, foule, passants, sons | Toutes | 2 à 3 ms dans la première image (`decor faune`), rien seul au-dessus du seuil | 0 | Rien |

Monde ouvert : sans objet (abandonné le 30/11).

## Suite proposée (lots séparés, chacun après feu vert)

1. E en premier : il touche tous les départs, même à chaud. Petit lot de sonde (nommer les objets ajoutés), puis le
   correctif.
2. F : une sonde de départ de course avec peloton (menu_bench), puis le correctif si l'à-coup est mesuré.
3. B et C : premier lancement seulement (caches froids) ; à reprendre avec le catalogue des graphismes à refaire.
4. D : confort, au plus bas.
5. Le banc étendu de la méthode (Tour du lac d'Annecy, Ballon d'Alsace, une démo par biome) sur la branche de PM1,
   pour confirmer A et chercher d'autres causes propres à un parcours.

## Livraison

Livré le 2 décembre 2026 (PR #1234, train #1239) : relevé seul. Note de changement recopiée dans `CHANGELOG.md` et `docs/SUIVI_AVANCEMENT.md` par la passe de doc du 3 décembre 2026.
