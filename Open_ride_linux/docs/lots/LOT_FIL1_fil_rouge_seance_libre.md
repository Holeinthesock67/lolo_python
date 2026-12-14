# Lot FIL1 : fil rouge de la séance libre

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Fil rouge en séance libre : une petite mission toutes les 2 à 3 minutes, jamais deux fois la même, réussie ou ratée la suivante arrive ; micro-défis du WTF sortis dans un module commun ; réglage pour le couper | Python, GDScript | WTF1, RT1, IM2 | Moyenne | En PR (brouillon) |

Idée choisie par le propriétaire le 14 décembre 2026 (« Ok fil rouge », fil « Trouver les fonctions qui manquent au
jeu »), avec sa précision : **optionnel**. En séance libre, une petite mission toutes les 2 à 3 minutes, par
exemple « rattrape un bot », « 95 tr/min sur 500 m », « reste sous 125 W dans la descente » ; réussie ou ratée, la
suivante arrive. Servira sur le vélo : pendant les sorties libres de tous les jours, pour avoir un but sans lancer
de course ni d'entraînement.

## Règles
- Réglage « Fil rouge en séance libre » (Réglages › Séance, `[ride] fil_rouge`, oui / non, **coupé par défaut**,
  suit le profil). Seulement en séance libre : ni mode de l'accueil (Course, Grand Prix, Dernier survivant, piste,
  WTF, Cyber-Rogue), ni entraînement.
- Rythme : première mission après 1 min, puis une toutes les 2 à 3 min d'un début au suivant, au moins 30 s de
  repos entre deux. Le temps du fil rouge ne court qu'en roulant (RUNNING), jamais pendant une coupure des mesures.
- Huit missions, en mots et en chiffres (jamais la couleur seule) : cadence pile à ± 5 tr/min sur 500 m (60 % du
  temps), moulinette à 110 tr/min 10 s, sprint à 130 % de la FTP 5 s, récupération sous 55 % de la FTP 1 min,
  puissance régulière ± 10 % 1 min, descente sous 50 % de la FTP jusqu'en bas (descente d'au moins 200 m à −2 %),
  montée à 80 % de la FTP de moyenne jusqu'en haut (montée d'au moins 200 m à 3 %), rattraper le bot le plus proche
  devant (20 à 200 m) en 2 min, nommé par son nom.
- Jamais deux fois la même de suite ; toutes les missions possibles passent avant qu'une revienne (sac) ; la
  cadence visée change d'une fois à l'autre. Montée, descente et bot devant passent d'abord quand l'occasion est là.
- Dosage « séance de tous les jours » (on ne se donne pas à fond à chaque fois) : sprint à 130 % au lieu des 150 %
  du WTF, montée à 80 %, cadence à ± 5 tr/min au lieu de ± 3 (variabilité réelle au home trainer).
- ERG (ERG libre choisi à la pause) et hyperespace d'un parcours enchaîné : la mission en cours est annulée sans
  compter, aucune ne part. La puissance mesurée, la pente envoyée et la physique ne changent jamais.
- Affichage : zone de consigne commune « FIL ROUGE · MISSION n » (quoi faire, ce qui reste, réussies sur jugées),
  rien entre deux missions ; bandeaux du moment « ▶ DÉPART » (nouvelle mission), « + BIEN Mission réussie »,
  « ! ATTENTION Mission ratée », sons des micro-défis du WTF.
- Contrat : objet facultatif `fil_rouge` de `state`, section `summary.fil_rouge`, lignes `fil_rouge` et
  `fil_rouge_summary` du journal de jeu (`revisions_ipc/a_numeroter/FIL1.txt`).

## Livraison
- 14/12 : `core/src/openride_core/micro_challenges.py` (micro-défis communs, sortis de `wtf/events.Micro`, même
  calcul : filet « à l'identique » inchangé), `fil_rouge.py` (module pur), adaptateur `game_modes/fil_rouge.py`
  (dernier de la table des modes), branchement dans `session.py`, réglage `ride.fil_rouge`, schéma `state`,
  `engine/scripts/fil_rouge_hud_model.gd` branché dans `main.gd` ; tests `core/tests/test_fil_rouge.py`,
  `core/tests/test_fil_rouge_session.py`, `engine/tests/unit/test_fil_rouge_hud.gd`.
- Reste : banc PC (une séance libre avec le réglage mis, low/medium/high) puis essai vélo ; seuils à revoir après
  l'essai (ressenti réel du propriétaire).
