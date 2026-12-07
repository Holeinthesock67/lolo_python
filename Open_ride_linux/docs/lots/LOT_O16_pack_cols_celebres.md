# Lot O16 – Pack de départ : cols célèbres (Alpes, Pyrénées, Vosges, Teide, Japon…)

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Pack de départ : cols célèbres (Alpe d'Huez, Ventoux, Vosges, Teide, Japon…) construits depuis OpenStreetMap, sans trace réelle dans le dépôt | Python | O15 | Moyenne | **Livré le 27 octobre** (issue #158) ; recettes corrigées le 7 novembre (PR #740) ; recette J4 passée le 15 novembre |

## 1. Objectif

Le propriétaire veut trouver dans la bibliothèque (O15), dès l'installation, quelques cols célèbres : l'Alpe d'Huez, la montée du Teide, le Mont Ventoux, etc. Ce lot fournit ce **pack de départ**.

**Confidentialité et licences (règle du dépôt) :** le pack ne contient que des montées célèbres et publiques (aucun lieu lié au domicile du propriétaire, aucune boucle personnelle) et aucune trace réelle enregistrée par quelqu'un. Les traces personnelles du propriétaire restent seulement sur son PC (`~/OpenRide/GPX/`). La géométrie vient d'OpenStreetMap (licence ODbL, attribution obligatoire) et l'altitude du MNT Copernicus déjà utilisé par le compilateur : on ne recopie aucun GPX tiers.

## 2. À lire

1. `docs/lots/00_INDEX.md`, `docs/lots/LOT_O15_bibliotheque_parcours.md` (fiches `.toml`, `pack.toml`, `route-pack-install`), `docs/lots/LOT_I3_osm_batiments_forets.md` (accès Overpass et cache), `docs/lots/LOT_B2_compilateur_terrain.md`.
2. Code : `compiler/src/openride_compiler/osm.py` (`OverpassClient`, cache `~/.cache/openride/osm/`), `compiler/src/openride_compiler/route_pack.py` (O15), `compiler/src/openride_compiler/cli.py`.

## 3. Prérequis

O15 fusionné.

## 4. Travail demandé

- **Régions :** les recettes portent un pays ; pour le Japon, les noms sont donnés en lettres latines (et en japonais dans `description` si souhaité, l'affichage devant alors gérer les caractères japonais, à vérifier par O12).
- **Recettes plutôt que traces :** le dépôt contient, pour chaque col, une petite **recette** `compiler/src/openride_compiler/route_packs/cols_celebres/` (un `<id>.toml` par col) : nom, description, région (pays et massif), points de passage publics et célèbres (départ, éventuels points intermédiaires, sommet) donnés par des coordonnées arrondies à 4 décimales, versant choisi, longueur et dénivelé de référence (pour le contrôle), étiquettes (`col`, `classique`, `hc`…), crédits « © contributeurs OpenStreetMap, ODbL ».
- **Construction de la trace** (`openride-compiler route-pack-build cols_celebres`) : récupère par Overpass les routes ouvertes aux vélos autour des points (`highway` hors `motorway`, `trunk` avec `bicycle=no`, chemins non revêtus exclus sauf mention), calcule le plus court chemin entre points successifs sur ce graphe, ré-échantillonne et écrit un GPX dans un dossier de travail, puis un pack installable (O15) avec les fiches. Réseau seulement à la première construction ; ensuite le cache suffit.
- **Contrôle :** la longueur et le dénivelé obtenus doivent être à ± 5 % de la référence de la recette ; sinon la trace est refusée avec un message (point de passage à corriger).
- **Contenu proposé** (le propriétaire peut retirer ou ajouter des cols avant la livraison) : Alpe d'Huez (depuis Le Bourg-d'Oisans), Mont Ventoux (depuis Bédoin), Col du Galibier (depuis Valloire), Col du Tourmalet (depuis Luz-Saint-Sauveur), Teide (depuis Vilaflor, Tenerife), Passo dello Stelvio (depuis Prato allo Stelvio), Monte Zoncolan (depuis Ovaro), Alto de l'Angliru (depuis La Vega), Grand Colombier (depuis Culoz), Col de la Madeleine (depuis La Chambre) ; dans les Vosges (demande du propriétaire) : Grand Ballon (depuis Willer-sur-Thur), La Planche des Belles Filles (depuis Plancher-les-Mines), Ballon d'Alsace (depuis Saint-Maurice-sur-Moselle) ; au Japon (demande du propriétaire) : Fuji Subaru Line jusqu'à la 5e station du mont Fuji (depuis Fujiyoshida), Norikura Echo Line, la route goudronnée la plus haute du Japon (depuis Norikura Kōgen), Irohazaka et ses 48 virages (route montante, depuis Nikkō). Aucun lieu proche du domicile du propriétaire, et aucun col n'est choisi d'après ses sorties.
- **Installation :** au premier démarrage (N14) ou par le menu, proposition d'installer le pack (construction en arrière-plan, notification à la fin) ; jamais d'installation silencieuse qui télécharge.
- Documentation : `README.md` (pack de départ, crédits OSM), et le guide d'utilisation s'il existe (lot O6).

## 5. Fichiers concernés

- **Nouveaux :** `compiler/src/openride_compiler/route_packs/cols_celebres/pack.toml` et une recette `.toml` par col, `compiler/src/openride_compiler/route_recipe.py`, `compiler/tests/test_route_recipe.py` (graphe routier synthétique, sans réseau).
- **Modifiés :** `compiler/src/openride_compiler/cli.py`, `compiler/pyproject.toml` (inclure les recettes dans le paquet), `README.md`, `docs/SUIVI_AVANCEMENT.md` (une ligne).
- **Interdits :** tout GPX, FIT ou TCX dans le dépôt ; toute coordonnée liée au domicile ou aux sorties du propriétaire ; l'engine, le contrat IPC.

## 6. Modifications de contrat autorisées

Aucune.

## 7. Critères d'acceptation

1. `pytest -q` passe dans `compiler/` sans réseau (graphe et réponses Overpass simulés).
2. Graphe synthétique avec deux chemins possibles : le plus court qui respecte les exclusions est choisi ; un point de passage hors de toute route est refusé avec un message clair.
3. Contrôle à ± 5 % : une recette dont la référence est fausse est refusée.
4. Le pack produit s'installe avec `route-pack-install` (O15) et ses fiches portent les crédits OSM.
5. Aucun fichier de trace ni coordonnée hors des recettes listées (recherche dans la PR).

**Sur le PC cible (le propriétaire) :** construire le pack (réseau), vérifier dans la bibliothèque longueur, dénivelé et pente de l'Alpe d'Huez, du Grand Ballon et de la Norikura Echo Line face aux valeurs connues, rouler l'un d'eux.

## 8. Hors périmètre

- Parcours de plaine ou classiques sur pavés (pack ultérieur possible avec le même outil).
- Itinéraires calculés librement entre deux villes (pas de calculateur d'itinéraire général).

## 9. Livraison

Livré le 27 octobre 2026 (issue #158), thread « Développer les lots O restants ».

- Recettes : 16 fichiers `.toml` et `pack.toml` dans `compiler/src/openride_compiler/route_packs/cols_celebres/`, dans le paquet (et non dans un dossier `route_packs` à la racine du compilateur) pour être installés avec lui (`package-data` de `compiler/pyproject.toml`). Clés : `name`, `region`, `country`, `side`, `waypoints` (4 décimales au plus), `ref_length_m`, `ref_gain_m`, `tags`, `unpaved`, `description`, `credits`.
- `compiler/src/openride_compiler/route_recipe.py` : requête Overpass des `highway` permis dans la boîte des points élargie de 1,5 km, graphe orienté (sens uniques, `oneway:bicycle=no`), exclusions `bicycle=no`, accès privé, `motorroad`, surfaces non revêtues, `track` et `path` non revêtus ; accroche à 250 m au plus ; Dijkstra ; ré-échantillonnage à 10 m ; altitude du MNT ; contrôle à ± 5 % ; GPX (licence ODbL dans les métadonnées) et fiche `.toml` avec les crédits OpenStreetMap.
- `openride-compiler route-pack-build PACK [--out] [--only] [--offline] [--install] [--gpx-dir]` : un col refusé n'empêche pas les autres ; code de sortie 1 s'il y a un refus.
- Tests : `compiler/tests/test_route_recipe.py` (critères 1 à 5 : graphe synthétique, exclusions, sens uniques, point hors route, référence fausse, pack installé et compilé avec crédits, recettes livrées sans trace ni coordonnée dans les fiches).
- Proposition d'installation au premier démarrage ou par le menu : à faire avec l'écran de la bibliothèque (O12), le launcher étant hors de ce lot.
- **Coordonnées et références saisies sans accès au réseau** : la première construction sur le PC dira, col par col, si un point de passage ou une référence est à corriger (message du contrôle à ± 5 %).
- **Recettes corrigées le 7 novembre** (première construction réelle : 3 cols sur 16 passaient). Points de passage refaits d'après les routes OSM pour 11 cols (départ, sommet sur la route, points intermédiaires qui gardent l'itinéraire dans la boîte téléchargée ou sur la bonne route : D 974 du Ventoux, D 13B6 et col Amic du Grand Ballon, virage ouest de la Subaru Line, TF-21 du Teide). Longueurs de référence revues pour le Grand Ballon par le col Amic (15,9 km) et le Teide depuis Vilaflor (26 km). Le contrôle garde ± 5 %, mais l'altitude est interpolée entre les deux entrées dans les tunnels et sur les ponts, et le dénivelé contrôlé est mesuré sur le profil moyenné sur 300 m (200 m le 7 novembre, 300 m le 8, choix du propriétaire) : dans les lacets, le MNT à 30 m voit le talus à chaque virage (Alpe d'Huez : 1 318 m bruts pour 1 103 m d'écart départ-arrivée). Construction des 16 cols validée hors ligne avec les réponses Overpass téléchargées sur le PC. **8 novembre :** le GPX écrit reçoit ce même profil moyenné, sur 300 m (fenêtre resserrée au départ et à l'arrivée). Dénivelé compilé : Alpe d'Huez 1 112 m (1 265 avant), Grand Ballon 976 m (1 057), Norikura 1 267 m (1 368). Avant, la compilation plafonnait des pentes à ± 25 % dans les lacets (Alpe d'Huez 60 points, Zoncolan 78, Stelvio 41) ; après, aucune sur 14 cols, 5 sur l'Angliru. Irohazaka reste à part : le tunnel de la déviation d'Akechidaira écarte plus de 5 % des points de plus de 50 m du MNT, et le compilateur reprend alors l'altitude du MNT.

**Point du 8 novembre.** Fait : 16 recettes, construction, contrôle à ± 5 %, installation par **Réglages › Contenus** (O29, PR #656), recettes corrigées (PR #740). Première vraie construction sur le PC faite le 8 novembre (essai `rcols`, main 3fc651a1, mesures dans `/mnt/project-files/mesures/2026-11-08-cols-rcols/`) : les 16 cols sont construits, installés dans `~/OpenRide/GPX/` et compilés ; longueur, pente moyenne et dénivelé net de l'Alpe d'Huez, du Grand Ballon et de la Norikura Echo Line sont justes. Le dénivelé cumulé et les pentes courtes y sortaient trop forts (Alpe d'Huez 1 364 m bruts pour 1 071, 60 points plafonnés à ± 25 %) : c'est le bruit du MNT dans les lacets, corrigé par le GPX lissé sur 300 m (PR #798). Reste : reconstruire le pack sur le PC après #798, puis la fin du protocole J4 (`docs/archives/PROTOCOLE_TEST_2026-10-26.md`) : un col roulé ; Irohazaka garde des pentes plafonnées (tunnel, altitude du MNT reprise par le compilateur).

**Recette J4 du 15 novembre.** Pack installé dans le profil réel depuis le paquet PK1 (21 cols au menu, sans compilation). Alpe d'Huez roulée 11 min (2,2 km, journal `2026-11-15_11-11-45.jsonl`), note 5/5 du propriétaire. Pente moyenne par tranche de 250 m après le plat du départ : 10,6, 12,5 et 13,2 %, maximum affiché 14,1 % (pente envoyée au trainer 3,7 % au plus, difficulté 50 %) ; la trace lissée donne 11 à 13 % sur 500 m entre 1,75 et 2,25 km, un peu au-dessus des 10 à 11,5 % connus des premiers lacets (MNT à 30 m). Un décrochage du frein, repris seul. La liste des parcours ralentit depuis le pack (8 images/s, suivi dans un autre fil). Décision du propriétaire du 15 novembre : correction en 5.0, lot PK2 (`LOT_PK2_lissage_lacets.md`).
