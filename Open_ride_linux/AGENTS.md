# OpenRide Linux : consignes pour les agents (Antigravity, Gemini, Codex ou autre)

Les règles du projet sont dans `CLAUDE.md` (langue française, architecture, tests, Git, vie privée) : elles valent
pour tout agent, pas seulement pour Claude Code. Lire `CLAUDE.md` avant de coder.

## Créer de nouvelles routes

Suivre `docs/PROCEDURE_NOUVELLES_ROUTES.md` (lot MR1) : recettes dans le pack local `~/OpenRide/MesRoutes/`, hors du
dépôt, sans PR. Commandes principales, depuis `Open_ride_linux/` :

- `python3 scripts/mes_routes.py creer ID --nom N --lieu L --lieu L --region R --pays P` : recette depuis des lieux
  publics nommés, pré-contrôle et rangement (`--essai` pour voir sans ranger, `--correction` pour un tour) ;
- `python3 scripts/mes_routes.py liste` : ce qui est à construire, à installer, et l'état de chaque route ;
- `python3 scripts/mes_routes.py construire --essai` : vérifie que le PC est libre, sans rien lancer ;
- `python3 scripts/mes_routes.py construire` : ce que fait l'icône « Construire les routes » ;
- `python3 scripts/mes_routes.py relancer [--recapturer ID…]` (lot MR24) : le passage lancé par un agent, d'un seul
  geste (attend le PC libre, retient les bancs, construit, recapture) ; à lancer détaché (`setsid nohup …`), un seul
  à la fois, et rien écrit dans `~/OpenRide` pendant qu'il tourne. `relancer --fumee` : essai de la chaîne entière sur
  une route courte du dépôt, à jouer avant de fusionner une PR qui touche au compilateur, à la carte locale ou à
  `mes_routes.py` ;
- relecture des captures : critères V1 à V10 de `docs/skills/revue-captures/SKILL.md` (tout agent qui voit les
  images), routes bonnes mises PRÊTE dans `statut.json` et dans `a_installer.txt` ;
- `python3 scripts/mes_routes.py livrer ID --pack routes_du_monde` : route PRÊTE ou INSTALLÉE vers un pack du jeu,
  par une PR en brouillon.

Carte OpenStreetMap : locale seulement (lots MR18 et MR20), extrait Geofabrik servi par Docker (`scripts/osm_local/osm_local.py`,
prérequis : Docker utilisable sans `sudo`, voir `docs/INSTALLATION.md`). Le compilateur s'en sert seul, commandes
directes comprises (`openride-compiler carte-locale` dit si elle est prête) ; sans Docker, refus écrit. N'envoie
jamais de série de requêtes vers un serveur Overpass public. Autres commandes : `mes_routes.py recapturer ID`
(contrôles et images d'une route déjà construite) et `mes_routes.py nettoyer --essai` puis `nettoyer` (place disque).

Règles qui ne se discutent pas : points publics seulement, deux tours de correction au plus, rien le samedi de 9 h
à 12 h ni pendant que le jeu ou un banc tourne, jamais `~/OpenRide/Cache/monde`, aucune donnée personnelle dans le
dépôt (domicile, traces réelles, noms, poids, FTP, Wi-Fi, adresses Bluetooth, trainer). Aucune fusion sans le go
écrit du propriétaire.

## Sauvegarder, réinstaller, réparer

Pour toute demande de sauvegarde, de réinstallation, de retour à une version précédente, de restauration d'un profil ou de remise des skills, suis **`docs/PROCEDURE_IA_REINSTALLATION.md`** pas à pas (lot J9-R5). Ses interdits passent avant tout le reste :

- ne jamais modifier, déplacer ni effacer `~/OpenRide/Cache/monde` ;
- ne jamais effacer une sauvegarde sans l'accord écrit du propriétaire ;
- ne rien supprimer avant que la sauvegarde soit vérifiée ;
- ne jamais mettre de données du joueur en ligne ni dans le dépôt (nom, domicile, Wi-Fi, matériel, poids, FTP, fichiers FIT ou GPX réels) ;
- en cas de doute, s'arrêter et demander.

Toutes les données du jeu sont dans `~/OpenRide` (dossier unique, lot J9-R4) ; le seul module qui dit où elles sont est `core/src/openride_core/install_paths.py`.
