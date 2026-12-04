# Lot CH5 – Ligue d'hiver : la classique de 1 h 30

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Série CH : classique de 1 h 30 à la date choisie (samedi ou dimanche de la saison), course contre les 11 rivaux, points × 1,5 en plus des 6 meilleures manches, « Prochaine course » de la séance conseillée | Python, GDScript | CH1, CH3, CH4a, CH6 | Moyenne | En revue (PR à venir) |

Demandé par le propriétaire le 4 décembre 2026 (fil « Coder la classique de la ligue »). Plan :
`docs/6.0/PLAN_SERIE_CH.md` §2, §3.2 et §3.4 (maquette CH0 05). Échéance : projet fini le samedi 12 décembre
(consigne du 4 décembre) ; rien sur le jeu installé avant la manche du samedi 5 décembre.

**Quand le propriétaire s'en servira sur le vélo :** un samedi ou un dimanche de la saison 1 qu'il choisit, pour
sa séance longue de 1 h 30 du week-end, dès la fusion (après la manche du samedi 5 décembre).

## 1. Ce que le lot fait

- **Core** (`league.py`, `session.py`) :
  - commande `league_classic` (`day` = « AAAA-MM-JJ » ou null) : date choisie parmi les samedis et dimanches de
    la saison, pas dans le passé ; changeable tant que la classique n'est pas courue ; null la retire (elle n'est
    alors plus simulée en fin de saison) ; réponse `league` ;
  - la date s'écrit dans « Prochaine course » de la séance conseillée (type `championnat`, plan §3.4), sauf si
    une autre course est annoncée avant elle ; effacée si la date est retirée ;
  - objet `season.classic` du message `league` : `day`, `from` (premier jour proposable ; l'engine calcule les
    samedis et dimanches jusqu'à `end`, pour tenir sous 4 096 octets avec le palmarès), `open`, `done`, `place`,
    `points` (barème × 1,5) ;
  - `start` avec `league`, `classic` et `mode` = `race` : la classique, de la date choisie à la fin de la saison,
    une seule tentative, contre les 11 rivaux (cotes de manche au terrain `classique`, 10 % de chances de
    victoire) ; sur une boucle, tours pour environ 1 h 30 (`CLASSIC_TARGET_S`, 1 à 40 tours) ; en ligne, un
    parcours de 35 km au moins, couru jusqu'à l'arrivée ; échauffement des courses comme ailleurs ;
  - à l'arrivée : `Season.record_classic`, cote tenue (`rider_update`), encart `summary.league` avec `classic` et
    `classic_points` (`round` = semaine où elle est courue) ; journal `league_start` et `league_round` marqués
    `classic` ; reprise après plantage (instantané `league.classic`).
- **Engine** (`league_view_model.gd`, `menu_flow.gd`, `menu_model.gd`, `ipc_client.gd`, `main.gd`) :
  - écran de la ligue : « Classique : date » (« choisir la date », puis la date écrite en mots : « samedi
    12 déc. »), « Courir la classique » le jour venu, « Classique courue » ensuite (place et points) ;
  - écran « Classique : choisir la date » : un élément par samedi et dimanche, « choisie » sur la date en cours,
    « Sans date » ;
  - écran Prêt de la classique : boucle ou parcours en ligne de 35 km au moins, sinon « Démarrer » grisé et
    expliqué ; `start` porte `classic` ;
  - bilan : « Ligue d'hiver : classique de 1 h 30 », « Classique : 1er sur 12 · +37,5 pts (barème × 1,5) ».

## 2. Recette

- Core : `test_league_classic.py` (date retirée, points × 1,5 et une seule tentative, tours pour 1 h 30, taille
  du message avec palmarès, départ et arrivée dans la séance, refus, « Prochaine course »).
- Engine : `test_league_menu.gd` (`_test_classic`).
- Menus : scénario `menu_scenarios/ligue_classique.json` (Click, clavier et souris), captures `ch5_ligue`, `ch5_dates`, `ch5_ligue_datee`
  (banc medium) à valider par le propriétaire.
- Sur le vélo : la classique elle-même, le jour choisi.
