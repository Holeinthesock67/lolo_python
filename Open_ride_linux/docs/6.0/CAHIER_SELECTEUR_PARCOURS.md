# Cahier des charges : le globe devient sélecteur de parcours

> **NE PAS TRAITER avant feu vert du user.** Document seul, aucun code.
> Personne ne travaille sur ce sujet tant que le user ne l'a pas écrit lui-même.

## Contexte

Le monde ouvert libre est abandonné. Son retrait passe par les PR #1226
(outils, doc, accueil), #1229 (core) et #1231 (engine). Décision du user
du 30/11 : **garder le globe et la liste des lieux** et les transformer en
sélecteur de parcours pour le pack « Routes du monde » (v6.0.0).

## Ce qui reste tel quel

- Le globe dans le menu.
- La recherche de lieux, au Click et au clavier (et à la souris).
- Le zoom et le retour arrière.

## Ce qui change

1. La carte des routes autour du point choisi est remplacée par des
   **épingles de parcours** posées sur le globe : packs « Cols célèbres »,
   « Tours célèbres », puis les futures zones de « Routes du monde ».
2. Le bouton « Choisir le cap » devient **« Lancer ce parcours »**.
3. Les épingles fonctionnent **sans réseau** : elles viennent des parcours
   déjà installés, aucun téléchargement OSM.
4. Chaque épingle porte son nom écrit (jamais la couleur seule).

## Hors périmètre

- Aucun retour du monde ouvert libre ni de la génération de routes autour
  d'un point quelconque.
- Pas de nouveau parcours dans ce lot.

## Dépendances

- Fusion de #1226, puis #1229, puis #1231 (après l'essai du user du 30/11 à 20h).

## Estimation

1 à 2 jours, banc des menus compris.

## Recette prévue

- Banc des menus : ouvrir le globe, chercher un lieu, choisir une épingle,
  « Lancer ce parcours », retour arrière, sur les trois voies.
- Captures du globe avec épingles, validées par le user.
