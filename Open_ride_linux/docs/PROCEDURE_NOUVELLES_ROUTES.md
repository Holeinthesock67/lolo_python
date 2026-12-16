# Procédure : créer de nouvelles routes

Fiche commune au propriétaire et à tout agent (Claude Code, Antigravity, Gemini ou autre), décidée le 3 décembre
2026 (lot MR1). Elle suit la même chaîne que les skills « nouvelle-route » et « revue-captures ». Les commandes
citées entre accents graves sont vérifiées par `core/tests/test_procedure_nouvelles_routes.py`.

## En bref : quatre gestes, avec n'importe quel agent

Chaque geste est une commande du dépôt (bibliothèque standard de Python, aucun agent requis) ou une fiche du dépôt.
Un agent (Claude, Gemini, Codex…) ou le propriétaire à la main suit les mêmes étapes ; les skills Claude
« nouvelle-route » et « revue-captures » ne font qu'appeler ces commandes et ces fiches.

1. **Créer** : choisir 2 à 8 lieux publics nommés dans l'ordre, puis
   `python3 scripts/mes_routes.py creer ID --nom N --lieu L --lieu L --region R --pays P` (options `--etiquettes`,
   `--description`, `--depart`, `--essai`). La commande trouve les points sur OpenStreetMap (Nominatim), écrit la
   recette, la pré-contrôle et la range dans « à construire ». Refusée : corriger un point (voir « Corriger une
   recette refusée ») et relancer avec `--correction "ce qui change et pourquoi"`, deux tours au plus.
2. **Construire** : icône « Construire les routes » du bureau, ou `python3 scripts/mes_routes.py construire`.
   Construit, contrôle et capture chaque route de la liste, une à une ; bilan dans `passages/<date>/bilan.md`.
3. **Relire les captures** : tout agent qui voit les images (ou le propriétaire) applique les critères V1 à V10 de
   `docs/skills/revue-captures/SKILL.md` (le tableau des critères, les seuils et les sorties y sont la seule
   source), met les routes bonnes à l'état PRÊTE dans `statut.json` et dans `a_installer.txt` ; le clic suivant les
   installe dans le jeu (pack « Mes routes »).
4. **Livrer dans un pack du jeu** (facultatif) : `python3 scripts/mes_routes.py livrer ID --pack routes_du_monde`
   ouvre une PR en brouillon ; la fusion attend le go écrit du propriétaire. Après la fusion : icône
   « OpenRide – Mettre à jour » (`scripts/update.sh`), qui amène la recette puis, à la fin, installe seule les
   routes livrées qui manquent (`openride-core routes-livrees`, lot MR6 ; réseau ; jamais d'écrasement d'une route
   déjà installée ; une panne ne fait pas échouer la mise à jour, la route attend la suivante). En secours, dans le
   jeu : **Contenus → pack (« Routes du monde »…) → Installer** fait la même chose. La même route reste jouable
   entre-temps dans « Mes routes ».

   **Relief : la version du pack passe avant la copie de « Mes routes »** (lot MR28, demande du 16/12). « Mes
   routes » construit au relief Copernicus GLO-30 (30 m) ; « Routes du monde » au relief du sol nu (`relief = "ign"` :
   IGN RGE ALTI au pas de 5 m en France, FABDEM ailleurs), plus juste. Les deux installent la route sous le même nom
   (`<id>.world`). Règles : la trace d'un pack du jeu passe avant celle de « Mes routes » au catalogue ; à
   l'installation d'un pack au relief IGN ou FABDEM, une copie de « Mes routes » au relief Copernicus compte comme
   absente et est remplacée par la version du pack (l'ancienne est rangée, jamais effacée, dans
   `~/.local/share/openride/routes/.mes-routes-remplacees/<date>/` : la remettre à sa place la rend au jeu) ;
   `mes_routes.py installer` n'écrase jamais la version d'un pack au relief IGN ou FABDEM (« version du pack gardée »).
   Les mesures de longueur et de dénivelé de `livrer` sont faites au relief du pack, comme le jeu les montrera.

Pas de minuteur ni de tâche programmée : rien ne part tout seul. Pas de notification sur le téléphone.

## Pack local « Mes routes »

Les nouvelles routes vivent hors du dépôt, dans `~/OpenRide/MesRoutes/` : créer, corriger ou retirer une route ne
passe ni par une PR ni par une fusion. Une PR ne sert que pour livrer une route dans un pack officiel
(`compiler/src/openride_compiler/route_packs/`) ou pour corriger un défaut du code du jeu, avec le go du
propriétaire.

| Fichier | Rôle | Écrit par |
| --- | --- | --- |
| `recettes/pack.toml` | nom du pack, couches compilées | `mes_routes.py init` |
| `recettes/<id>.toml` | une recette par route | skill « nouvelle-route », skill « revue-captures » (correction) |
| `a_construire.txt` | identifiants à construire au prochain clic, un par ligne | les deux skills ; le programme retire les routes passées |
| `a_installer.txt` | routes acceptées par la revue, installées au clic suivant | skill « revue-captures » |
| `statut.json` | état et nombre de tours de correction de chaque route | programme et skills |
| `passages/<date>/` | un dossier par clic : journaux, `bilan.md`, `bilan.json`, images | programme |
| `paquet/packs/mes_routes/` | dernière construction de chaque route | programme |

L'icône et le pack vide sont posés par `scripts/install.sh` (donc à chaque réinstallation, lot J9-R4). Pour la
remettre seule, depuis `~/Games/lolo_python/Open_ride_linux` : `scripts/install-icone-routes.sh` (`--uninstall` la
retire).

## Commandes

- `python3 scripts/mes_routes.py init` : crée le pack vide, sans rien écraser.
- `python3 scripts/mes_routes.py liste` : listes « à construire » et « à installer », état de chaque route.
- `python3 scripts/mes_routes.py garde` : dit si un passage peut démarrer maintenant, et sinon pourquoi.
- `python3 scripts/mes_routes.py construire --essai` : garde-fous et liste seulement, rien n'est lancé.
- `python3 scripts/mes_routes.py construire --sans-controle-reseau` : démarre même si Overpass ne répond pas.
- `python3 scripts/mes_routes.py construire` : ce que fait l'icône (installe les routes acceptées, puis pour
  chaque route : pré-contrôle si disponible, construction, `pack-check`, sol sous la chaussée, route à l'image
  tous les 2 km et aux ponts, captures medium à 25, 50 et 75 %).
- `python3 scripts/mes_routes.py installer` : installe seulement les routes de `a_installer.txt`.
- `python3 scripts/mes_routes.py creer ID --nom N --lieu L --lieu L --region R --pays P --essai` : lieux publics
  nommés (ou `lat,lon`) cherchés sur Nominatim (une requête par seconde, nom d'outil générique), recette écrite,
  pré-contrôle au relief de « Mes routes », montrée sans rien ranger ; sans `--essai`, recette écrite, état dans
  `statut.json` (À FAIRE, RÉSEAU, ENVIRONNEMENT, REFUSÉE, BLOQUÉE) et rangement dans `a_construire.txt` si elle
  n'est pas refusée. `--correction TEXTE` : tour de correction d'une recette existante (compté, noté en tête de la
  recette ; au-delà de deux, refus). Codes : 0 rangée, 1 refusée, 2 demande invalide. Lot MR12 : la recherche est
  limitée au pays annoncé (`--pays` en toutes lettres ; un lieu homonyme d'un autre pays n'est plus pris), les
  pannes de Nominatim sont réessayées (30 s puis 2 min), et la commande attend la fin d'un passage « Construire
  les routes » en cours (un pré-contrôle pendant les captures écrivait dans `~/OpenRide`).
  `--longueur-km N` écrit la longueur demandée (`longueur_visee_km`) : le pré-contrôle alerte au-delà de ± 20 %.
  `--aller-retour` écrit `aller_retour = true` quand la route doit refaire la même chaussée (cul-de-sac voulu) ;
  sinon un aller-retour de plus de 1 km est refusé. Un tour de correction garde ces deux réglages.
- `python3 scripts/mes_routes.py creer --lot FICHIER.toml [--essai]` (lot MR12) : plusieurs routes d'un coup, une
  table `[[route]]` par route (`id`, `nom`, `lieux` en liste, `region`, `pays` ; `depart`, `description`,
  `etiquettes`, `longueur_km`, `aller_retour` au choix), chacune passée à `creer` l'une après l'autre ; une route refusée n'arrête pas les autres ;
  compte rendu final, une ligne par route. Les corrections se font ensuite route par route (`creer ID --correction`).
- `python3 scripts/mes_routes.py recapturer ID [ID…]` (lot MR12) : refait contrôles et images (pack-check, sol,
  route à l'image, captures) de routes déjà construites, sans les reconstruire, dans un nouveau passage avec son
  bilan ; pour une capture ratée pour une raison extérieure à la route. La liste « à construire » ne change pas.
- `python3 scripts/mes_routes.py relancer [--recapturer ID…] [--fumee]` (lot MR24) : le passage lancé hors de
  l'icône (agent, relance après correction), d'un seul geste : attend que le PC soit libre (garde-fous du programme,
  puis la commande de `MES_ROUTES_PC_LIBRE` si elle est définie : code 0 = libre, réponse immédiate, sans
  attendre elle-même ni compter `mes_routes.py`, arrêtée au bout de 30 s), pose le fichier de
  `MES_ROUTES_DRAPEAU` qui retient les bancs des autres fils, construit la liste « à construire », refait contrôles
  et images des routes de `--recapturer`, puis retire le drapeau quoi qu'il arrive. À lancer détaché
  (`setsid nohup …`). Ne rien écrire dans `~/OpenRide` pendant le passage : le contrôle « HOME réel inchangé » le
  compte comme un échec. `--fumee` : à la place de la liste, essai de fumée de toute la chaîne sur une route courte
  du dépôt (La Planche des Belles Filles, 5,9 km) dans un pack jetable ; à jouer avant de fusionner une PR qui
  touche au compilateur, à la carte locale ou à `mes_routes.py`.
- `python3 scripts/mes_routes.py livrer ID --pack routes_du_monde --essai` : pour une route PRÊTE ou INSTALLÉE
  (captures acceptées), refait le pré-contrôle avec le `pack.toml` du pack visé (son relief), recopie la longueur et
  le dénivelé mesurés et montre la recette du pack ; sans `--essai`, l'écrit dans un arbre de travail jetable tiré de
  `origin/main` (la copie du jeu ne change pas de branche), pousse une branche `claude/livrer-…` et ouvre une PR en
  brouillon (`--entete FICHIER` : texte en tête de la PR). Refuse une route non acceptée, un pack inconnu, un nom
  déjà pris dans un pack, un refus ou une panne réseau au pré-contrôle. Reste au propriétaire : le go de fusion,
  après la construction du pack au banc PC.
- `python3 scripts/mes_routes.py nettoyer --essai` : dit ce que le nettoyage effacerait et la place libérée, sans
  rien effacer ; `python3 scripts/mes_routes.py nettoyer` l'efface (voir « Nettoyage du disque » ; `--garder N` :
  nombre de passages gardés en entier, 3 par défaut).
- `python3 -m openride_compiler route-precheck RECETTES --only ID --out DOSSIER --reprises-differees 0` :
  pré-contrôle géographique sans le jeu (chantier A1, #1273, cloud ou PC). Codes : 0 accepté (alertes possibles),
  1 refusé, 2 erreur interne, 3 réseau. `--reprises-differees 0` évite d'attendre 10, 30 puis 90 min en cas de panne
  (usage interactif et programme de l'icône). Résultat : `DOSSIER/<id>/precheck.json` et `precheck.md`.
  Carte : ces commandes directes prennent seules la carte locale (lot MR20, zone `auto-…`, conteneur
  `openride-osm-auto`) ; Docker absent = code 3 avec la raison, jamais de repli public.
  Mesure seule (longueur et dénivelé, sans les contrôles) : `python3 -m openride_compiler route-pack-build RECETTES
  --only ID --mesurer`. « Construire les routes » s'en sert seul au premier passage d'une route nouvelle (recette sans
  `ref_length_m` ni `ref_gain_m`) et recopie les références mesurées dans la recette (lot MR7).
- `python3 -m openride_compiler pack-check RECETTES PACK_CONSTRUIT --out DOSSIER --only ID` : contrôle sans Godot
  d'une route construite.

`RECETTES` vaut `~/OpenRide/MesRoutes/recettes` ; les commandes se lancent depuis `Open_ride_linux/`.

## Défauts déjà rencontrés

`docs/CATALOGUE_DEFAUTS_ROUTES.md` : pour chaque défaut connu, ce qu'on voit, la cause, une route d'exemple, le critère
de la revue (V1 à V10) et qui corrige (recette, jeu, outil, réseau), plus ce qui ressemble à un défaut mais est
normal. Un défaut nouveau ou manqué par l'IA s'y ajoute.

## Écrire une recette

Même format que les packs livrés (`compiler/src/openride_compiler/route_packs/routes_du_monde/*.toml`) :

```toml
name = "Crêtes de Nice à Menton"
description = "Une phrase pour le menu."
region = "Alpes-Maritimes"
country = "France"
side = "depuis Nice"
waypoints = [[43.7000, 7.2800], [43.7300, 7.4200], [43.7750, 7.5000]]
ref_length_m = 31000     # mesuré par la chaîne, recopié ensuite ; absent tant que la route n'est pas mesurée
ref_gain_m = 900
tags = ["cote", "montee"]     # a-z, chiffres et tiret seulement, sans accent
```

- **Points publics seulement :** chaque point est un lieu public nommé (place, col, pont, port, carrefour),
  trouvé par l'outil (`route-precheck`, Nominatim ou la carte OSM), jamais deviné ni tiré d'une trace personnelle.
- Coordonnées arrondies à **4 décimales**. Le premier point est le départ, le dernier l'arrivée (identiques pour
  une boucle).
- `id` = nom du fichier, en minuscules et `_` (`cretes_nice_menton.toml`).
- Une référence publique de longueur et de dénivelé (`ref_publique`) peut être notée en commentaire, pour contrôle.
- **Pas de cul-de-sac entre deux points :** un lieu au bout d'une route sans issue (port, plage, presqu'île) placé
  entre deux autres fait faire un aller-retour sur la même chaussée et allonge la route sans le dire (Camargue,
  10/12 : le Grau-du-Roi entre Aigues-Mortes et les Saintes-Maries, 41 km au lieu de 30). Le pré-contrôle le refuse
  au-delà de 100 m refaits (contrôle `aller_retour`, qui nomme le point du demi-tour) : retirer ce point, le poser
  sur la route traversée, ou le mettre en départ ou en arrivée. Un aller-retour voulu, même court (La Flotte sur
  l'île de Ré), s'écrit `aller_retour = true` : depuis le lot MR24 il n'y a plus d'alerte « détour gardé », elle a
  été ignorée deux fois le 14/12 (centres de village à Varèse, aéroport de Kona).
- Toujours donner la longueur demandée (`--longueur-km`, ou `longueur_km` dans un lot) : elle se contrôle alors
  au pré-contrôle au lieu d'être découverte aux images.
- **Le lieu nommé doit tomber sur la route** (leçons du lot du 12/12, 9 routes) : Nominatim rend le centre d'un
  village, d'un parc ou d'une plage, souvent à plus de 250 m de la route (Kahuku et Hauula à Oahu, Laugarvatn,
  Paia, Hollern-Twielenfleth). Préférer un lieu posé sur la route : parc de plage le long de la route (« Hauula Beach
  Park »), établissement au bord de la route (« Kahuku Sugar Mill »), port, pont, carrefour. Un village à l'écart de
  la route du lac fait un aller-retour (Cazzago Brabbia, Ternate, Bodio Lomnago au lac de Varèse) : le retirer.
- **Homonymes :** préciser l'île, la ville ou le comté (« Waikoloa Beach Resort, Hawaii County » ; « Waikoloa Beach,
  Hawaii » donnait Maui). `creer` refuse un point trouvé plus loin du précédent, à vol d'oiseau, que la longueur visée.
- **Piste cyclable seule :** une route dont le seul passage est une piste cyclable (Afsluitdijk : autoroute A7 et
  piste à côté) est refusée (« aucun chemin routier permis ») : le jeu ne roule que sur les routes permises.
- **Essais sans compter de tour :** `creer --essai` (ou `creer --lot FICHIER --essai`) ne range rien et ne compte
  aucun tour : on y corrige les lieux autant que nécessaire, puis on crée pour de bon.

## Corriger une recette refusée

- Lire la raison écrite (pré-contrôle, `bilan.md` du passage ou revue des captures).
- Déplacer **un seul point** à la fois vers un lieu public sur une route permise, ou en retirer un, puis rejouer le
  pré-contrôle. Noter le tour en commentaire en tête de la recette (« 1er tour de correction (date) : … »).
- **Deux tours au plus** (règle du 28/11). Au-delà, la route passe **BLOQUÉE** dans `statut.json` et le propriétaire
  choisit : réessayer autrement ou abandonner.
- Une panne réseau (téléchargement Geofabrik ou MNT indisponible, ou Overpass 429 à 504 avec des serveurs nommés)
  donne l'état **RÉSEAU** : ce n'est pas une faute de recette,
  elle ne compte pas dans les deux tours, la route reste dans la liste et repasse au clic suivant.
- Un échec de l'environnement (étape coupée par son délai, images manquantes faute de temps, outil absent, carte
  locale indisponible : Docker absent ou sans droits, image ou disque en panne, lot MR20) donne
  l'état **ENVIRONNEMENT** : pas une faute de recette non plus, la route reste dans la liste ; au deuxième de suite,
  elle passe ÉCHEC pour que quelqu'un regarde.
- Une **alerte** du pré-contrôle (lacets très serrés, tracé qui se croise, voie rapide qui est la vraie route) ne
  demande jamais de corriger la recette : c'est un point à regarder sur les images du passage. Seul un **refus**
  (code 1) ou un défaut vu aux images ouvre un tour de correction.
- Un défaut du code du jeu (route sous l'herbe partout, mer à îles, tunnel en virage, plantage d'un outil) est
  signalé à part ; la recette n'est pas touchée et les routes touchées ne sont pas reconstruites à chaque clic :
  elles attendent sa correction.

## Délais, dates et pannes : les règles (leçons des bancs du 3 au 5 décembre 2026)

- **Attendre un événement, pas un nombre de secondes.** Les captures finissent à la dernière image prise
  (`sim_bench.py --fin-apres-captures`) ; la durée donnée n'est qu'un plafond large (5 min de départ, préparation des
  graphismes et décor compris, 61 s mesurées le 5/12, puis deux fois le temps de rouler).
- **Délais fondés sur la mesure.** Chaque étape a un plancher ; le programme note la durée de chaque étape réussie
  dans `durees.json` du pack (au km après la compilation) et prend ensuite deux fois la plus longue des 10 dernières.
  Un délai dépassé dit « PC lent ou occupé ? » et donne l'état ENVIRONNEMENT, jamais un refus de la route.
- **Rien ne dépend de la date du jour.** Saison et soleil des captures fixés (`--seasons off --day-night off`) ;
  une recette ne contient ni date ni mois ; un contrôle qui changerait selon le jour de la semaine est un défaut de
  l'outil. Seul le garde-fou du samedi lit l'heure, et les tests lui passent une heure fixe.
- **Carte OpenStreetMap locale (MR18, 12/12).** overpass-api.de a banni nos requêtes le 12/12 (volume des lots de
  routes) : aucune requête ne part plus vers un serveur Overpass public. Pour chaque route, `creer` et `construire`
  préparent une zone locale (`scripts/osm_local/osm_local.py preparer ID`) : région Geofabrik la plus petite qui
  contient les points de passage plus 15 km, extrait vérifié (MD5), découpé, base Overpass de ce découpage
  (conteneur Docker `openride-osm-local`, osm-3s officiel, version figée), puis serveur local sur 127.0.0.1:8642
  le temps de la route. Zones dans `~/OpenRide/Cache/osm_local/zones/` (quelques dizaines de Mo chacune, avec
  zone.json : région, date de publication de l'extrait, MD5) ; extraits de région gardés deux jours (avec la somme
  MD5 et la date lues au téléchargement) puis effacés ; zones pas servies depuis deux mois effacées. Les réponses
  de la carte vont dans le cache de la zone (`zones/ID/osm_cache`), jamais dans le cache commun. Après la
  compilation, `couvre` vérifie que le parcours reste dans la zone ; sinon la zone est élargie au parcours construit
  et la route reconstruite une fois (ÉCHEC si elle en sort encore). Une panne de téléchargement donne RÉSEAU ;
  Docker absent, sans droits, image ou disque en panne donnent ENVIRONNEMENT (compté : ÉCHEC au deuxième de suite).
  Un seul `creer` ou `construire` à la fois sur le serveur (verrou). Image Docker figée (base par empreinte, archive
  osm-3s vérifiée par SHA-256), reconstruite quand le Dockerfile ou `serveur.py` changent. Mettre une carte à jour :
  `osm_local.py preparer ID --force`. `OPENRIDE_OSM_LOCAL=0` (miroirs publics, à éviter) ou `OPENRIDE_OVERPASS_URLS`
  reviennent aux serveurs nommés ; sans Docker, rien ne repart en silence vers un serveur public (lot MR20).
- **Réseau vérifié avant de démarrer** (serveurs publics seulement, sans carte locale). Si aucun serveur Overpass ne
  répond, le clic ne démarre pas et le dit (`construire --sans-controle-reseau` passe outre quand les cartes sont
  déjà en cache).
- **Le bilan dit la cause** de chaque route : recette (REFUSÉE), réseau (RÉSEAU), PC ou outil (ENVIRONNEMENT), route
  ou jeu (ÉCHEC, la revue des captures tranche).

## États d'une route

À FAIRE, EN COURS, RÉSEAU, ENVIRONNEMENT (délai ou outil, réessayée), REFUSÉE (pré-contrôle), ÉCHEC (un contrôle chiffré du passage), À RELIRE (passage complet,
images à relire), DOUTE (planche humaine), BLOQUÉE (deux tours atteints), PRÊTE (acceptée, dans « à installer »),
INSTALLÉE, RETIRÉE (retirée par le propriétaire, effacée au nettoyage).

## Quand ne rien lancer

- **Jeu ouvert**, banc en cours ou file des bancs (`scripts/file_bancs.py`) : le programme refuse de démarrer, et
  s'arrête entre deux routes si l'un d'eux arrive.
- **Samedi de 9 h à 12 h** (manche du championnat) : refus, et une route qui déborderait sur 9 h n'est pas commencée.
- Pendant un passage, ne pas toucher l'écran : les bancs ouvrent leurs fenêtres (`--native`).
- Le programme ne lit ni n'écrit jamais `~/OpenRide/Cache/monde`.

## Où lire les résultats

- `~/OpenRide/MesRoutes/passages/<date>/bilan.md` : routes faites, en échec, durée, raison par route (la fenêtre
  de fin l'affiche).
- `bilan.json` : la même chose pour les skills ; par route : `construction.log`, `controle/rapport.md`,
  `sol/resume.txt`, `presence/` (tour visuel), `captures/`.
- Les rapports et images sont archivés (`mes-routes-<date>.tar.gz`, sans recettes ni traces) et poussés dans les
  fichiers du projet par la commande `MES_ROUTES_POUSSE` ou `~/mesures-2026-11-01-auto/pousse_auto.sh`.

## Nettoyage du disque

Demandé le 4 décembre 2026 : les images et les constructions ne doivent pas saturer le disque. Le programme nettoie
seul, sans rien demander, à trois moments : après chaque route (dossier `travail/` effacé, la route utile est déjà
rangée dans `paquet/`), au début d'un clic et à la fin d'un clic. La revue des captures lance
`python3 scripts/mes_routes.py nettoyer` après ses verdicts.

| Effacé | Gardé |
| --- | --- |
| dossiers `travail/` des passages | `bilan.md`, `bilan.json`, journaux, rapports (`controle/`, `sol/`, verdicts) |
| images (captures, tour visuel) d'une route INSTALLÉE, REFUSÉE, BLOQUÉE ou RETIRÉE | images d'une route À RELIRE, DOUTE ou ÉCHEC dans son passage |
| images des passages plus anciens que les 3 derniers | images des 3 derniers passages |
| archive `.tar.gz` déjà poussée (« Résultats : poussé » au bilan) | archive pas encore poussée |
| monde et trace d'une route REFUSÉE, BLOQUÉE ou RETIRÉE dans `paquet/` | monde des routes prêtes ou installées |

- **Espace libre :** un clic ne démarre pas s'il reste moins de 20 Go libres après le nettoyage (réglable par la
  variable `MES_ROUTES_ESPACE_MIN_GO`), et le passage s'arrête entre deux routes si la place vient à manquer ; la
  raison est écrite dans la notification et le bilan.
- Le nettoyage ne sort jamais de `~/OpenRide/MesRoutes/` : ni `~/OpenRide/Cache/monde`, ni le jeu installé, ni les
  caches du relief, de WorldCover et d'Overpass. Il attend la fin d'un passage en cours.
- Une route retirée par le propriétaire passe à l'état RETIRÉE dans `statut.json` ; son monde est effacé au
  nettoyage suivant.

## Vie privée

- Jamais dans le dépôt, un rapport ou un message : position du domicile ou point proche, trace personnelle (FIT, GPX,
  TCX réels), nom réel, poids ou FTP réels, réseau Wi-Fi, adresses Bluetooth, nom ou numéro de série du trainer.
- Les zones privées sont une liste locale lue par `pack-check` (`PRIVACY_DENYLIST`), jamais écrite ailleurs ; une
  route qui y passe est refusée.
- Les rapports désignent un point par son numéro dans la recette, jamais par ses coordonnées.
