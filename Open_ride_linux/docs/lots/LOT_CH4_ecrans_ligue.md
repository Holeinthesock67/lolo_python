# Lot CH4 – Ligue d'hiver : écrans

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Série CH : ligne de l'accueil, écran de la ligue avec le classement, écran Prêt d'une manche, encart du bilan (CH4a), podium et trophée de fin de saison (CH4b) | GDScript | CH3 (contrat 1.30) | Moyenne | **Livré le 23 novembre** (PR #993) pour CH4a ; CH4b en PR le 4 décembre 2026 |

Plan : `docs/6.0/PLAN_SERIE_CH.md` §3.5. Maquettes CH0 validées le 21 novembre 2026 :
`/mnt/project-files/menus/ch0-ligue-hiver/` (01 accueil, 02 écran de la ligue, 03 bilan).

## 1. La règle

- **Accueil** : ligne « Ligue d'hiver » après « Séance conseillée », montrée dès que le core a répondu à
  `league_status` (demandé à chaque liste de l'accueil, au lancement et après une séance). Détail : `home_line` du
  core (« 9e · manche 1/8 : Course en tours, à courir cette semaine ») ; sans saison : « 8 semaines contre 11 rivaux ».
- **Écran de la ligue** (`league_view_model.gd`) : titre « Ligue d'hiver · saison N · semaine S sur 8 » ; à gauche
  « Courir la manche N : … » (grisée avec la raison écrite : faite, pas encore jouable, saison en pause) ou
  « Commencer la saison N » (`league_new`) ; à droite la fiche du classement général : tableau des 12 (place,
  pastille du maillot, nom, caractère et équipe écrits, points, manches courues), ligne du cycliste écrite « Toi »
  avec sa FTP et encadrée. Mots écrits avant la couleur.
- **Écran Prêt d'une manche** (`mode` « league » de `menu_model.gd`) : « Démarrer » avec le rappel de la manche,
  « Changer de parcours ». La manche prend une boucle : la dernière choisie si c'en est une, sinon la première boucle
  libre, sinon le premier circuit du Grand Prix (les parcours libres de départ sont en ligne) ; sur un parcours en
  ligne, « Démarrer » est grisé et dit de choisir une boucle. `start` : `{"mode": "race", "league": true}`, sans
  bots ni ERG (le core compose le plateau).
- **Bilan** : lignes « Ligue d'hiver », « Manche » (place et points), « Général » (place et mouvement écrit),
  « Intensité » (facile), puis cinq lignes du classement autour du cycliste (`summary.league`).
- `detail_card.gd` gagne la clé `table` (lignes du classement) pour toute fiche.

## 2. Vérification

- `engine/tests/unit/test_league_menu.gd` : modèle (sans saison, manche à courir, faite, pas jouable, saison finie),
  accueil, écran de la ligue et sa fiche, écran Prêt sur une boucle libre puis sur un circuit du Grand Prix, refus
  d'un parcours en ligne, `start`, `league_new` et refus du core, carte du tableau, lignes du bilan.
- Banc des menus : `engine/tests/menu_scenarios/ligue_hiver.json` (vrai core, profil neuf, FTP fictive 250 W) :
  accueil, saison commencée, classement, écran Prêt, course jusqu'à l'arrivée, bilan, manche faite. Captures
  `ch4_*` en low, medium et high pour la validation du propriétaire.

## 3. Partie CH4b : podium et trophée (4 décembre 2026, maquette CH0 04)

- **Écran de la ligue, saison close** : titre « Ligue d'hiver · saison N terminée » (ou « close » après une longue
  pause) ; à gauche « Commencer la saison N+1 », « Classement complet », « Palmarès » ; la fiche de droite est le
  podium (`podium_sheet`) sauf au focus de « Classement complet » (les 12, « Classement final ») et du palmarès.
- **Podium** (`detail_card.gd`, clé `podium`) : coupe quand un trophée est gagné, marches 2, 1, 3 ; sur chaque marche
  la place et le mot « Or », « Argent », « Bronze » écrits, au-dessus le nom (« Toi » pour le cycliste, cadre plus
  épais) et le caractère ou les points et victoires. Titre : « Trophée de bronze : 3e de la saison 1 », « Trophée
  de régularité : 8 manches courues dans la saison 1 », sinon « Saison 1 terminée : 7e sur 12 » et la raison écrite.
- **Collection** : règle `ligue` (`trophy` = or, argent, bronze, regularite), famille « Ligue d'hiver », 4 cartes ;
  une édition par saison close (numéro de la saison), datée du dernier jour de la saison, sans séance
  (`league.trophies`, lecture seule de `ligue.json` et `ligue_saison_<n>.json` ; `ipc_lists.collection_league`).
  Visuels `trophee_*.png` provisoires dessinés au code (consignes Nano Banana dans `docs/5.0/VISUELS_BC4.md`).
- Vérification : `test_league_menu.gd` (`_test_podium`), `test_collection_menu.gd` (`_test_league_trophy`),
  `test_collection.py`, `test_collection_ipc.py`, `test_league.py` ; banc des menus `ligue_podium.json`, captures
  `ch4b_*` en low, medium et high.

## 4. Limites connues (lots suivants)

- Classique : CH5.
- Manches des autres modes (Dernier survivant, Grand Prix, élimination) : CH3b, avant leur semaine.

## Livraison

Fusionné dans `main` le 23 novembre 2026 (PR #993), relevé par la passe de doc du 27 novembre 2026 (statut précédent : « En PR le 22 novembre 2026 ; podium, trophée et saison suivante au lot CH4b »).
