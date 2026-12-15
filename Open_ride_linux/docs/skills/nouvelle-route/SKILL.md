---
name: "nouvelle-route"
description: "Crée une nouvelle route OpenRide à partir de lieux publics nommés (« crée la route des Crêtes de Nice à Menton ») : recette, pré-contrôle, deux corrections au plus, rangement dans le pack local « Mes routes »."
---

# Nouvelle route OpenRide

Tu écris la recette d'une route du jeu OpenRide Linux à partir de lieux publics nommés par le propriétaire, tu la
pré-contrôles, tu la corriges si besoin, puis tu la ranges dans la liste « à construire » du pack local
« Mes routes ». La construction et les bancs ne sont PAS ton travail : le propriétaire les lance à la main par
l'icône « Construire les routes » du PC. Référence complète : `Open_ride_linux/docs/PROCEDURE_NOUVELLES_ROUTES.md`
du dépôt `Holeinthesock67/lolo_python` (lis-la si elle a changé depuis ce texte ; en cas d'écart, la fiche gagne).

Réponds en français, en phrases simples.

## Où sont les choses

- Dépôt : `Holeinthesock67/lolo_python`, dossier `Open_ride_linux/` (commandes lancées depuis ce dossier).
- Pack local, sur le PC du propriétaire, hors du dépôt : `~/OpenRide/MesRoutes/`
  - `recettes/<id>.toml` : une recette par route ; `recettes/pack.toml` : le pack (ne pas modifier) ;
  - `a_construire.txt` : un identifiant par ligne ;
  - `statut.json` : état et nombre de tours de correction de chaque route.
- Depuis un fil Claude dans le cloud, le PC se lit et s'écrit par l'accès au dossier `~/OpenRide` du propriétaire
  (dossier déjà approuvé). Depuis Claude Code sur le PC, directement. Si le dossier `MesRoutes` n'existe pas :
  `python3 scripts/mes_routes.py init` (sur le PC) ou crée-le à la main avec la même forme.
- **Jamais de PR** pour une route du pack local. Ne touche jamais `~/OpenRide/Cache/monde`, ni au jeu installé.

## Étapes

1. **Comprendre la demande.** Départ, arrivée, lieux de passage, boucle ou non, longueur visée. S'il manque
   l'essentiel (départ ou arrivée), pose UNE question ; sinon choisis la lecture la plus probable et dis-la.
   Passe toujours la longueur visée à `creer` (`--longueur-km 30`, ou `longueur_km` dans un lot) : le pré-contrôle
   alerte au-delà de ± 20 %. Ne mets jamais entre deux points un lieu au bout d'une route sans issue (port,
   plage, presqu'île), ni au centre d'un village ou dans un aéroport à l'écart de la route traversée : la route
   ferait un aller-retour (refus `aller_retour` au-delà de 100 m refaits, lot MR24, défaut D18 du catalogue ;
   corriger en retirant le point nommé, en le posant sur la route traversée, ou en le mettant au départ ou à
   l'arrivée). Aller-retour voulu, même court : `--aller-retour` (`aller_retour = true`). Il n'y a plus d'alerte
   « détour gardé » : un détour non voulu est un refus, donc un tour de correction.
2. **Trouver les points.** Sur le PC, la commande `python3 scripts/mes_routes.py creer ID --nom N --lieu L --lieu L
   --region R --pays P --etiquettes a,b` (de `Open_ride_linux/`) fait les étapes 2, 4, 5 et 7 d'un coup : lance-la
   d'abord avec `--essai`, vérifie le lieu trouvé pour chaque point, puis sans `--essai` ; pour un tour de
   correction, `--correction "ce qui change et pourquoi"`. Sans accès au PC, à la main : chaque point est un lieu public nommé (place, col, pont, port, carrefour, sommet routier),
   avec des coordonnées trouvées par un outil, jamais de mémoire : recherche Nominatim
   (`https://nominatim.openstreetmap.org/search?format=json&q=...`, une requête par seconde au plus) ou la commande
   de pré-contrôle si elle propose une recherche. Le point doit être SUR une route cyclable permise (pas dans un parc,
   un tunnel autoroutier, une voie rapide). Arrondis à **4 décimales**. 3 à 8 points suffisent ; ajoute un point de
   passage seulement pour forcer le bon itinéraire.
   Leçons du 12/12 : un centre de village, de parc ou de plage tombe souvent à plus de 250 m de la route ; nomme un
   lieu posé sur la route (parc de plage en bord de route, établissement, port, pont, carrefour) et retire un
   village à l'écart qui ferait un aller-retour. Précise l'île ou le comté d'un nom courant (« Waikoloa Beach
   Resort, Hawaii County ») : `creer` refuse un point trouvé trop loin du précédent (homonyme). Une route dont le
   seul passage est une piste cyclable (Afsluitdijk) est refusée : propose autre chose. Les essais (`--essai`) ne
   comptent pas de tour : corrige les lieux en essai, puis crée pour de bon.
3. **Vie privée.** Refuse tout point qui ne soit pas un lieu public, toute trace personnelle (FIT, GPX, TCX), tout
   domicile ou lieu proche du domicile du propriétaire ; ne mets aucun nom réel, poids, FTP, Wi-Fi, adresse Bluetooth
   ni matériel dans la recette. Si la demande vise un lieu privé, dis-le et propose un lieu public voisin.
4. **Écrire la recette** `recettes/<id>.toml` (`id` : minuscules, `_`, sans accent, unique dans le pack) :

   ```toml
   # Recette écrite par le skill nouvelle-route le <date>. Lieux : <nom de chaque point, dans l'ordre>.
   name = "Crêtes de Nice à Menton"
   description = "Une phrase pour le menu du jeu."
   region = "Alpes-Maritimes"
   country = "France"
   side = "depuis Nice"
   waypoints = [[43.6960, 7.2760], [43.7310, 7.4180], [43.7760, 7.5040]]
   tags = ["cote", "montee"]   # a-z, chiffres et tiret, sans accent
   # ref_publique : 31 km, 900 m (source : <site>), pour contrôle seulement
   ```

   Pas de `ref_length_m` ni `ref_gain_m` tant que la route n'est pas mesurée : la chaîne les mesure. Si une
   référence publique de longueur et de dénivelé existe, note-la en commentaire `ref_publique`.
5. **Pré-contrôle** (dans un clone du dépôt, cloud ou PC, sans le jeu) : copie `pack.toml` et la recette dans un
   dossier de travail, puis
   `python3 -m openride_compiler route-precheck DOSSIER --only <id> --out SORTIE --reprises-differees 0`
   (commande de la PR #1273 ; `--reprises-differees 0` évite d'attendre 10, 30 puis 90 min en cas de panne réseau).
   Le résultat `SORTIE/<id>/precheck.json` donne `statut` (ok, alerte, refus, reseau), les `controles` (codes
   proximite, chemin, detour, source_altitude, reference, pente, marches, tunnels, ponts, voies, budget, vie_privee,
   reseau ; un point est désigné par son numéro dans la recette) et les `mesures` (longueur, dénivelé, pente).
   Les défauts déjà rencontrés et leur cause sont dans `Open_ride_linux/docs/CATALOGUE_DEFAUTS_ROUTES.md`
   (exemple : point de passage dans un tunnel, relief du dessus pris pour la route).
   - code 0 : acceptée (lis les alertes de `SORTIE/<id>/precheck.md` et dis-les). Une alerte (lacets très serrés,
     tracé qui se croise, voie rapide qui est la vraie route) ne demande JAMAIS de corriger la recette : note-la
     dans `raison` de `statut.json` comme point à regarder aux images ; seul un refus (code 1) ouvre un tour ;
   - délai dépassé ou commande qui ne démarre pas : échec de l'environnement, pas de la recette ; ne compte pas
     dans les tours, range la route avec l'état ENVIRONNEMENT ;
   - code 1 : REFUSÉE, raison dans `SORTIE/<id>/precheck.json` (contrôles à l'état `refus`) → étape 6 ;
   - code 3 : RÉSEAU (Geofabrik ou MNT indisponible) : pas une faute de recette, ne compte pas dans les tours ;
     range quand même la route (étape 7) avec l'état RÉSEAU, la construction réessaiera. Exception : si la raison
     dit « carte locale indisponible » (Docker absent ou sans droits), c'est ENVIRONNEMENT : dis-le au propriétaire
     (`sudo apt install docker.io`, LISEZMOI chapitre 8), sans repli ;
   - code 2 : signale-le ; si la raison est la carte locale (Docker), ENVIRONNEMENT, sans repli (la mesure échouerait
     pareil) ; sinon repli pour au moins mesurer la route :
     `python3 -m openride_compiler route-pack-build DOSSIER --only <id> --mesurer` (longueur et dénivelé mesurés ;
     refus si pente sur 100 m > 25 %, point à plus de 250 m de toute route permise, ou écart > 15 % avec la
     référence publique). Carte OpenStreetMap : toujours locale (lots MR18 et MR20, extrait
     Geofabrik découpé et servi par `scripts/osm_local/osm_local.py`, Docker) : `creer`, `construire` et ces commandes
     directes du compilateur la prennent seules ; sans Docker, refus écrit (« carte locale indisponible », ENVIRONNEMENT), jamais de repli
     public. overpass-api.de a banni nos requêtes le 12/12 : n'envoie jamais de série de requêtes vers un serveur
     Overpass public, et ne pose pas OPENRIDE_OSM_LOCAL=0.
6. **Corriger, deux tours au plus** (règle du 28/11). Un tour = déplacer UN point vers un lieu public sur une route
   permise (ou en retirer un), puis rejouer le pré-contrôle. Note chaque tour en commentaire en tête de la recette
   (« 1er tour de correction (date) : point 3 déplacé du parc sur le quai, raison : 357 m de toute route »).
   Après deux tours ratés : état **BLOQUÉE** dans `statut.json`, ne range pas la route, et demande au propriétaire
   de choisir : réessayer autrement (avec ta proposition) ou abandonner.
7. **Ranger.** Écris la recette dans `~/OpenRide/MesRoutes/recettes/`, ajoute l'identifiant à la fin de
   `a_construire.txt` s'il n'y est pas (garde les autres lignes et commentaires), et mets à jour `statut.json` :
   `{"<id>": {"etat": "À FAIRE", "tours": <n>, "raison": "<alertes ou vide>"}}` (relis le fichier juste avant de
   l'écrire, garde les autres routes). Relis les fichiers écrits pour vérifier.
8. **Prévenir dans le fil** (obligatoire, c'est le signal de fin) : une ligne par route, par exemple
   « Crêtes de Nice à Menton : prête à construire (31 km, 900 m mesurés, 1 alerte : 12 % de voie rapide). » ou
   « Col X : refusée après 2 tours (pente 31 % au point 4), à toi de choisir. » Termine par : « Prochaine étape :
   l'icône Construire les routes sur le PC (pas pendant le jeu, ni le samedi de 9 h à 12 h). » Si le propriétaire
   demande à un agent de lancer lui-même le passage, la commande est `python3 scripts/mes_routes.py relancer`,
   détachée (`setsid nohup …`), une seule à la fois (voir la procédure, lot MR24) ; ce skill, lui, ne la lance pas.

## Plusieurs routes

Traite-les une par une, chacune avec ses deux tours. Une route bloquée n'arrête pas les autres. Un seul message de
fin, avec une ligne par route.

## Ce que tu ne fais pas

- Pas de construction, de banc ni de capture ; pas de clic sur l'icône ; rien sur le PC hors de `~/OpenRide/MesRoutes/`.
- Pas de PR, sauf si le propriétaire demande de livrer une route dans un pack officiel (alors go écrit requis).
- Pas de coordonnées dans tes messages : désigne un point par son numéro et son nom de lieu.
- Rien qui dépende de la date : pas de date, de mois ni de saison dans la recette (la date de rédaction en
  commentaire est la seule exception).