# Cahier des charges : le globe devient sélecteur de parcours (lot SP1)

> Feu vert du propriétaire le 3 décembre 2026 (« lance sélecteur parcours »). Brouillon d'origine : PR #1232
> (cahier seul) ; ce lot le réalise.

## Contexte

Le monde ouvert libre est abandonné. Son retrait est passé par les PR #1226 (outils, doc, accueil), #1229 (core)
et #1231 (engine), fusionnées. Décision du propriétaire du 30/11 : **garder le globe et la liste des lieux** et les
transformer en sélecteur de parcours pour le pack « Routes du monde » (v6.0.0).

## Ce qui reste tel quel

- Le globe (texture, côtes, frontières).
- La recherche de lieux, au Click (grille) et au clavier ; réponses dans le désordre ignorées.
- Le retour arrière (Y, Échap).

## Ce qui change (réalisé)

1. La carte des routes autour du point choisi, l'écran du cap et le préchargement sont retirés de l'engine
   (`world_menu_model.gd`, `world_menu_view.gd`). Le globe montre une **épingle par parcours installé** de la
   liste ouverte (liste générale depuis l'accueil, parcours du mode depuis l'écran Prêt d'un mode).
2. « Choisir le cap » devient **« Lancer ce parcours »** (A, Entrée) : même suite qu'un choix dans la liste des
   parcours (`select_route`, puis écran Prêt ou retour à l'écran d'origine).
3. Épingles **sans réseau** : champ facultatif `pin` des éléments de `routes` (contrat IPC, révision en attente
   `SP1`), calculé par le core (`openride_core.route_pins`) :
   - vraie trace (`compiler.name` = `openride-compiler` : packs « Cols célèbres », « Tours célèbres », traces
     importées) : origine du manifeste **arrondie au dixième de degré**, jamais le point de départ exact ; lieu
     écrit : la région de la fiche ;
   - démonstration (paysage inventé, origine fictive commune) : région que son paysage évoque (`DEMO_PINS`,
     les 30 démonstrations du jeu de base, dont une route par biome) ;
   - les autres (vélodrome, démonstrations de recette) n'ont pas d'épingle et restent dans la liste.
4. Chaque épingle porte son **nom écrit** (jamais la couleur seule) : le parcours choisi porte « ▶ », son nom en
   plus grand et encadré, et sa fiche à gauche (nom, lieu, distance, montée, « Parcours n sur N »,
   « A : Lancer ce parcours »). Les noms voisins sont écrits sans se chevaucher (12 au plus).
5. Navigation : − et + passent au parcours précédent, suivant (d'ouest en est) et tournent le globe vers lui ;
   les flèches tournent le globe (l'épingle la plus proche du centre, à 20° près, est choisie ; sinon « Aucun
   parcours au centre du globe » écrit) ; + et − maintenus l'inclinent.
6. La recherche trouve d'abord les **parcours** par leur nom ou leur région (sans accents), marqués
   « (parcours) », puis les lieux ; un lieu tourne le globe vers lui et choisit le parcours le plus proche.
7. Entrée : ligne **« Choisir sur le globe »** de la liste des parcours, présente dès qu'un parcours de la liste a
   une épingle. Sujet « Choisir sur le globe » dans l'aide des parcours.

## Hors périmètre

- Aucun retour du monde ouvert libre ni de la génération de routes autour d'un point quelconque.
- Pas de nouveau parcours dans ce lot.
- Les commandes `world_map`, `world_regions` et `world_pin` du core ne sont plus envoyées par l'engine ; leur
  retrait du core est laissé au ménage du monde ouvert.

## Recette

- Tests : `core/tests/test_route_pins.py`, `engine/tests/unit/test_world_menu_model.gd`,
  `test_world_menu_view.gd`, `test_menu_flow.gd` (`_test_globe_picker`), `test_revue_code_ec6.gd`.
- Captures du globe avec épingles, à valider par le propriétaire.
- Banc des menus sur le PC (ouvrir le globe, chercher, choisir une épingle, « Lancer ce parcours », retour), par
  la file des bancs, jamais en parallèle d'un autre banc.
