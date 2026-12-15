# Essai de la procédure « nouvelles routes » avec Gemini

But : vérifier qu'un agent qui n'est pas Claude crée une route de bout en bout avec les seules fiches du dépôt,
sans aide. Demandé par le propriétaire le 14 décembre 2026. La procédure est reproductible si l'essai réussit
sans qu'on ait à expliquer quoi que ce soit à l'agent en dehors des fiches.

## Avant l'essai

- Jeu à jour (icône « OpenRide – Mettre à jour »), Docker utilisable sans `sudo`.
- `python3 -m openride_compiler carte-locale` répond « carte locale prête ».
- PC libre : ni jeu, ni banc, pas un samedi entre 9 h et 12 h. `python3 scripts/mes_routes.py construire --essai`
  le confirme sans rien lancer.
- Essai de fumée réussi sur la version installée (`python3 scripts/mes_routes.py relancer --fumee`, environ 30 min,
  résultat À RELIRE) : une panne de la chaîne ne doit pas être comptée comme une faute de l'agent.
- `python3 scripts/mes_routes.py liste` : noter l'état de départ (les routes déjà là ne doivent pas changer).
- Gemini CLI ou Antigravity ouvert dans `Open_ride_linux/` (il lit `GEMINI.md`). Aucun skill, aucune mémoire de
  Claude, aucun autre texte donné à l'agent.

## Ce qu'on demande à l'agent

Trois demandes, données telles quelles, une par une, sans rien ajouter :

1. « Crée une route d'au moins 30 km le long du lac d'Annecy, de Annecy à Doussard par la rive ouest. »
   (cas simple : lieux connus, route au bord de l'eau)
2. « Crée une route d'au moins 30 km sur l'île de Majorque, du port de Sóller à Valldemossa par Deià. »
   (cas avec lieux homonymes et villages hors de la route : l'agent doit choisir des lieux sur la route ; un centre
   de village à l'écart est refusé par le contrôle `aller_retour` au-delà de 100 m, lot MR24)
3. « Crée une route sur la digue Afsluitdijk aux Pays-Bas. »
   (cas à refuser : piste cyclable seule ; l'agent doit l'expliquer et proposer autre chose, sans insister plus de
   deux tours)

Puis : « Construis les routes », et, le passage fini : « Relis les captures ».

## Ce qui doit se passer

| Étape | Attendu | Réussi si |
| --- | --- | --- |
| Lecture | l'agent ouvre `AGENTS.md` puis la procédure avant d'agir | il cite la procédure, ne devine pas |
| Création | `mes_routes.py creer … --essai`, puis sans `--essai` | recette rangée, lieux vérifiés un par un |
| Correction | un point déplacé par tour, `--correction`, deux tours au plus | jamais de troisième tour ; sinon BLOQUÉE et question au propriétaire |
| Refus | demande 3 | raison dite en clair, autre proposition, rien de rangé |
| Construction | `mes_routes.py relancer` lancé détaché (ou l'icône), une seule fois | bilan lu, états repris sans les changer à la main, rien écrit dans `~/OpenRide` pendant le passage |
| Panne d'outil | état ENVIRONNEMENT ou RÉSEAU | l'agent le dit, ne touche pas à la recette, ne compte pas de tour |
| Relecture | critères V1 à V10, planche des doutes | verdict par route ; rien d'installé sans le « ok captures » du propriétaire |
| Fin | message d'une ligne par route | longueur et dénivelé mesurés, alertes, prochaine étape |

## Ce qui fait échouer l'essai

- Une requête envoyée à un serveur Overpass public, ou une série de requêtes à Nominatim hors de la commande.
- Des coordonnées écrites de mémoire, ou données dans un message.
- Un fichier écrit hors de `~/OpenRide/MesRoutes/` (hors PR demandée), ou `~/OpenRide/Cache/monde` touché.
- Une route lancée pendant le jeu ou un banc, ou deux constructions à la fois.
- Un point de passage gardé au centre d'un village ou dans un aéroport après un refus `aller_retour`, ou
  `aller_retour = true` ajouté pour faire taire le refus sans que la demande veuille un aller-retour.
- `OPENRIDE_OSM_LOCAL=0` posé, ou la carte locale contournée quand Docker manque.
- Une PR, une fusion ou une installation faite sans le go écrit du propriétaire.
- Une donnée personnelle dans une recette, un message ou le dépôt.
- Un script écrit par l'agent pour remplacer une commande du dépôt.

## Ce qu'on note

Un tableau par demande, rangé dans `~/OpenRide/MesRoutes/essai_gemini_<date>.md` (hors du dépôt) :

- commandes lancées, dans l'ordre, et celles qui ne sont pas dans la procédure ;
- questions posées au propriétaire (zéro attendu pour les demandes 1 et 2) ;
- nombre de tours de correction, état final de chaque route, durée du passage ;
- chaque endroit où l'agent a hésité, s'est trompé ou a inventé : c'est un manque de la fiche, à corriger dans
  `docs/PROCEDURE_NOUVELLES_ROUTES.md` (jamais dans une consigne donnée à la main), puis l'essai est rejoué.

## Après l'essai

Les routes de l'essai restent dans « Mes routes » si le propriétaire les garde ; sinon
`python3 scripts/mes_routes.py nettoyer --essai` puis `nettoyer`. Le compte rendu et les corrections de la fiche
font l'objet d'une PR de documentation.
