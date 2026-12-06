# Lot BR6 – Attaque avant l'arche du Dernier survivant (essai du 5 décembre)

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Dernier survivant : chaque bot peut attaquer avant chaque arche (toujours s'il est menacé) et dépense sa part de réserve | Python | DS3, BR5, BA1 | Petite | En revue (PR brouillon) |

## 1. Constat (essai du 5 décembre 2026, jeu 580c298d, partie B)

Retour du propriétaire : « les bots attaquent pas, réserve à fond ». Le journal de la course le confirme : 0 attaque,
0 réponse, réserve W′ presque intacte (le grimpeur garde toute sa réserve du départ à l'arrêt). Deux causes :

- les attaques du lot BR5 ne partaient qu'en montée ou au dernier kilomètre d'un sprint (lot Y10) : les arches ne
  tombent pas toujours sur un sprint ou un sommet, et ce jour-là aucune attaque n'était possible ;
- un bot à plus de 5 s du dernier est « à l'abri » (lot DS3) : économie à 0,95 × CP, et le mode le tenait (`mode_speaks`),
  donc aucun geste de base. Le cycliste étant loin devant, presque tous les bots étaient à l'abri tout du long.

## 2. La règle

- **Occasion d'attaque à chaque arche**, pour chaque bot : point de départ tiré (graine, bot, arche) entre 1 200 et
  600 m de l'arche, une seule occasion par arche, jamais dans les 30 premières secondes (mise en route).
- **Chance** : toujours pour un bot menacé (parmi les deux derniers ou à moins de 2 s du dernier) ; sinon selon le
  tempérament du rival (lot VD7/BR4) : attaquant 85 %, opportuniste 60 %, suiveur 35 %. Pas d'attaque sous 30 % de
  réserve.
- **Dose** : l'attaque dépense la part de réserve de cette arche, ce qui dépasse 10 % partagé entre les arches qui
  restent (toute la réserve à la dernière). Puissance = CP + part / temps jusqu'au sprint de survie, entre 1,15 et
  1,40 × CP ; elle s'arrête à sa part, au début du sprint de survie, ou après 3 min.
- **Ordre** : le sprint de survie du bot menacé (DS3) garde la priorité. Un bot à l'abri reste à l'économie loin des
  arches, mais le mode le laisse parler à l'approche de l'arche (`Tactics.arch_window`) : il peut attaquer, et répondre
  aux départs de son groupe.
- **Écrit à l'écran** : une attaque d'arche est une attaque (`move` = « attack ») : le bandeau du lot BA1 dit « X
  attaque » avec son son, et le trait de réserve (lot RW) baisse.
- **Vélodrome** : les consignes de l'élimination de la piste n'ont pas d'index d'arche et ses lignes de tactique
  n'ont pas d'attaques : inchangé.

`SurvivorRace.survival_hints` donne en plus l'index de l'arche visée et le nombre d'arches qui restent. Aucune
donnée nouvelle dans le contrat IPC.

## 3. Vérification en simulation

Course de la séance (vrai core, cycliste à 250 W, 4 bots en endurance, arches à 1 km), 20 min, graines 1 à 3 :

| | Avant | Après |
| --- | --- | --- |
| Attaques des bots | 0 à 1 | 9 |
| Réserve moyenne des bots à la fin | 50 à 85 % | 10 à 53 % |
| Vainqueur | le cycliste | le cycliste |

Avec des bots au niveau du cycliste (BR5, 260 W, niveau 100 %), les bots attaquent 9 à 11 fois et le cycliste sort
plus tôt (2e éliminé au lieu de 3e) : la force de base (intensité du jour) ne change pas, mais les bots se servent
enfin de leur réserve.

Effets voulus sur des tests existants : empreintes « à l'identique » (lot IM0) des deux séances du Dernier
survivant recalculées (les autres séances sont inchangées) ; scénario des captures `captures_ds` passé au niveau 75
en écart large (Grimpeur toujours à 90 %, Rouleur à 60 %) : au niveau 82 en écart normal, le Rouleur menacé attaquait
avant l'arche 1 et sortait le cycliste à sa place ; « Devant : X » peut désigner l'un ou l'autre bot.

Tests : `core/tests/test_survivor_attaque_arche.py` ; `test_bot_gestes_br5.py` (course complète : une attaque par
arche au moins).

## Livraison

5 décembre 2026, branche `claude/project-thread-pcqc2y`. Reste : banc PC (catégorie logique, scénario
`dernier_survivant`), puis un Dernier survivant sur le vélo.
