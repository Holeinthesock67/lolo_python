# OpenRide Linux

[![Tests OpenRide](https://github.com/Holeinthesock67/lolo_python/actions/workflows/openride.yml/badge.svg)](https://github.com/Holeinthesock67/lolo_python/actions/workflows/openride.yml)

Simulateur de cyclisme indoor 3D à usage personnel, natif Linux, plus léger que Zwift.
Matériel de référence : home trainer HomeTrainer (FTMS), Zwift Cog, Zwift Click, PC Ubuntu.

**Pour rouler :** le [guide d'utilisation](docs/GUIDE_UTILISATION.md) explique l'installation, l'appairage, les parcours, l'ERG et le dépannage, sans terminal. Le reste de ce fichier s'adresse au développement.

## État (16 décembre 2026)

Version `6.0.3` publiée le 16 décembre 2026 (fichier `VERSION`), après la `6.0.2` du 15 décembre, la `6.0.1` du 12 décembre et la `6.0.0` du 8 décembre, elle-même juste après la `2.0.0` du 4 novembre : les numéros 3.0 à 5.0 nommaient des étapes du plan et n'ont jamais été publiés seuls, leur contenu est dans la 6.0.0 (issue #1312). Les notes de chaque version sont dans [CHANGELOG.md](CHANGELOG.md) (6.0.3 : 63 routes livrées avec le jeu, 1 516 km ; 6.0.2 : fil rouge, watts à l'abri, limiteurs de performance, carte locale partout) ; ce qui entre sur `main` après une version est noté sous « Non publié ». OpenRide s'installe en une commande et s'utilise ensuite depuis son icône, au Click ou au clavier, sans terminal : [docs/GUIDE_UTILISATION.md](docs/GUIDE_UTILISATION.md). Le détail des lots est dans [docs/SUIVI_AVANCEMENT.md](docs/SUIVI_AVANCEMENT.md) et dans le tableau calculé par `python3 scripts/index_lots.py`.

- **Sur `main` (16 décembre) :** séance SIM et ERG sur le HomeTrainer, Zwift Click V2, menus au Click et au clavier ; modes Session libre, ERG et plans, test de FTP, Course, Cyber-Rogue, Dernier survivant, Grand Prix des objets, Vélodrome, mode WTF, Ligue d'hiver ; « Ma puissance » ; bots à profil et peloton de 11 bots, demi-tour, biomes, saisons, jour et nuit ; une seule règle de la chaussée pour tous les usagers ; style graphique « réaliste » ou « dessin animé » (lots CS1 à CS4) ; globe en sélecteur de parcours (lot SP1) ; contrat IPC révision 1.52 (registre du lot CF2, `revisions_ipc`) ; programme « Réinstaller OpenRide », grosse sauvegarde sur disque externe et données toutes dans `~/OpenRide` (lots J9-R1 à R7) ; création de nouvelles routes sans le jeu (icône « Construire les routes », `scripts/mes_routes.py`, lots MR1 à MR24, `mes_routes.py relancer` et essai de fumée `--fumee`), avec une carte OpenStreetMap locale (extrait Geofabrik servi par Docker, `scripts/osm_local/`, lot MR18) prise aussi par Contenus → Installer, « Mettre à jour », « Réinstaller » et le compilateur (lot MR20) : plus aucune requête vers un Overpass public ; tunnels à thème (lot TU1) ; fil rouge en séance libre, coupé par défaut (lot FIL1) ; watts économisés à l'abri bornés (lot DW1) ; limiteurs de performance du moteur et du core (lots PF1, PF2) ; rappel de la ligue remis à chaque installation (lot AG1) ; fiches pour essayer la procédure des routes avec Gemini (`GEMINI.md`, lot MR23) ; 34 routes de « Mes routes » versées dans les packs du dépôt, version du pack prioritaire sur la copie « Mes routes » (lots MR27 à MR29 : 63 routes livrées avec le jeu, 1 516 km).
- **Jeu de base (lot NT1) :** Col du lacet, Tour des nouveaux paysages, Route des Érables, Récif des tortues, Volcan en flammes, Route du Sud, Route du Grand Nord, Route des Trois Forêts, Avenue de la Lagune (ville néon, lot NV6) et les vingt routes d'un seul biome (Alpages, Littoral, Jungle, Savane, Landes, Canyons, Dunes, Delta, Taïga, Bush, Grands Cèdres, Nuages, Chênes, Banquise, Altiplano, Steppes, Toundra, lot DPB1 ; Prairies, Oliviers, Moissons, lot DPB1c) dans « Parcours » ; Circuit des Prés, Boucle de la Corniche et Route des Vignes au Grand Prix (lot GP13b) ; Vélodrome 250 m ; packs « Cols célèbres » (lot PK1) et « Tours célèbres » (Tour du lac d'Annecy, lot AN1) livrés dans le paquet (`scripts/build_pack_base.sh`, `PACKS=tours_celebres` pour un seul pack).
- **Monde ouvert abandonné (27 novembre, confirmé le 30 novembre) :** la route créée en roulant est retirée du jeu (entrée de l'accueil, MO1 ; séance du core, MO2a ; carrefours et mini-carte de l'engine, MO2b, 30 novembre au 2 décembre). Le générateur `worldgen` et le format « monde vivant » ont ensuite été retirés (lot MO3, 4 décembre). Gardés : globe et recherche de lieux, sélecteur de parcours du globe, et pour les parcours compilés le compilateur, le relief, les biomes, l'eau, les ponts et les tunnels. La 6.0.0 vise le pack « Routes du monde » (parcours compilés à l'avance, plan C).
- **Reste :** les nouvelles routes en construction (« Mes routes », [docs/PROCEDURE_NOUVELLES_ROUTES.md](docs/PROCEDURE_NOUVELLES_ROUTES.md)), puis le passage du dépôt en privé à la fin du projet ([docs/PASSAGE_EN_PRIVE.md](docs/PASSAGE_EN_PRIVE.md)). L'installeur AppImage prévu au départ a été remplacé par `scripts/install.sh` et « Réinstaller OpenRide » (lot J9). Détail : [séries en cours](docs/lots/00_INDEX.md#6-séries-en-cours-16-décembre).

## Installation (PC Ubuntu)

En une commande (lot N14), depuis `Open_ride_linux/` après `sudo apt install python3-venv bluez` et le téléchargement de Godot 4.7 :

```bash
scripts/install.sh
```

Le script crée l'environnement Python `core/.venv`, y installe le core et le compilateur, relie `openride` et `openride-core` dans `~/.local/bin`, crée `~/OpenRide/config.toml` depuis `scripts/config.example.toml`, demande une fois le chemin de Godot 4.7 (gardé dans `[engine] godot`) et installe cinq entrées de menu : **OpenRide** (sauvegarde rapide des profils, puis le jeu), **OpenRide – Libérer le trainer**, **OpenRide – Réinstaller**, **OpenRide – Sauvegarder tout sur le disque externe** et **OpenRide – Mettre à jour** (`scripts/update.sh` : `git pull --ff-only` puis réinstallation, refusée s'il y a des modifications locales). Il peut être relancé sans dommage. Ensuite, tout se fait depuis l'icône : au premier lancement, OpenRide crée `~/OpenRide/GPX/` et `~/OpenRide/Workouts/` et rappelle de configurer les appareils ; une erreur au lancement (Godot introuvable, configuration invalide, port occupé, trainer réservé par une autre application, plantages répétés) s'affiche dans une fenêtre avec le chemin du journal.

**Réinstaller après un crash, sauvegarder sur disque externe (lots J9-R1 à R3) :** le programme unique `scripts/Reinstaller-OpenRide` (copié dans `~/OpenRide/Outils/`, icônes **OpenRide – Réinstaller** et **OpenRide – Sauvegarder tout sur le disque externe**) réinstalle le jeu depuis GitHub, le disque externe ou l'archive du PC aux versions figées de `versions.toml` et `requirements-figees.txt`, et fait la grosse sauvegarde complète sur un disque ext4. Mode d'emploi complet : [LISEZMOI](docs/INSTALLATION.md). Répétition sur dossier vierge : `scripts/repetition_reinstallation.py`. Désinstallation sans toucher aux données : `scripts/desinstaller.sh --essai`, puis `scripts/desinstaller.sh` (`--jeu` : dossier du jeu à la corbeille). Dépôt passé en privé : jeton en lecture seule dans `~/.config/openride/github-jeton` (LISEZMOI, chapitre 3 ; procédure du jour J : `docs/PASSAGE_EN_PRIVE.md`).

Tout le reste (appairage, parcours, entraînements, commandes, dépannage) est dans le [guide d'utilisation](docs/GUIDE_UTILISATION.md).

## Développement

Cette partie s'adresse à qui modifie le code ; les sections « Version », « Lancer une séance » et « Diagnostic matériel » plus bas en font aussi partie.

### Documents de référence (à fournir à l'IA au début de chaque session)

Avec Claude Code, lancer `claude` depuis `Open_ride_linux/` : le fichier `CLAUDE.md` est lu automatiquement, et les commandes `/tests`, `/seance` et `/lot` sont disponibles.

- `docs/SRS_v1.1.md` : spécification logicielle
- `docs/contracts/ipc_v1.md` : contrat de messages core ↔ engine
- `docs/contracts/world_format_v1.md` : format des parcours compilés `.world`
- `docs/SUIVI_AVANCEMENT.md` : état d'avancement, tests effectués et tests restants
- `docs/archives/AUDIT_2026-10-23.md` : audit du projet (constats et recommandations, complété le soir : §8 et §9)
- `docs/archives/VERIFICATION_2026-10-24.md`, `docs/archives/AUDIT_FTMS_2026-10-24.md` et `docs/archives/REVUE_CODE_2026-10-24.md` : vérification, audit FTMS et revue de code du 24 octobre
- `docs/lots/` : cahiers des charges des lots confiables à une autre IA (commencer par `00_INDEX.md`)
- `docs/spikes.md` : faits mesurés sur le matériel (sprint 0)

### Structure

```text
Open_ride_linux/
  docs/        spécifications, contrats, audit, lots
  core/        openride-core (Python) : BLE, physique, braquets, journal, FIT, IPC
  engine/      openride-engine (Godot 4.7) : rendu, HUD
  scripts/     outils de lancement (openride-dev.sh)
  compiler/    openride-compiler (Python) : GPX vers .world, couches route et terrain (lots B1 et B2)
```

### Tests

- **Tests :** tests automatiques côté core (dont conformité FTMS, cohérence documentation/code, robustesse IPC, validation de `config.toml`, catalogue des parcours, recherche BLE sans matériel, Bluetooth simulé (trainer, Click, ceinture), rejeu JSONL/FIT, endurance de 3 h, validation FIT par `garmin-fit-sdk`, analyseur de journal, historique des séances, raccourci de bureau `.desktop`, rampe de pente du trainer et outils d'entraînements `.zwo`, `.erg` et `.mrc`) et côté compilateur (dont contrat des biomes (lot U1), traces FIT et TCX, mesures du monde ouvert et décodeur de tuiles vectorielles (lot W0), bibliothèque de parcours (fiches, tri, filtres, packs, lot O15), recettes de cols construites sur un graphe routier synthétique (lot O16), `list`, `build-all` avec ou sans core installé, couches OpenStreetMap `buildings`/`vegetation`/`poi`/`water` et validation et gestion des thèmes (`theme-check`, `theme-list`, `theme-install`, lot N10)) ; côté Godot, sans écran, des fichiers de tests unitaires lancés par découverte, des tests de rendu, les couches OSM, l'ERG, le rendu par tronçons et 8 scénarios IPC, plus le bout en bout, les tests graphiques et le banc simulé ([docs/OUTILS_DE_TEST.md](docs/OUTILS_DE_TEST.md)). Ils se lancent sur le PC cible (`python3 scripts/recette_pc.py`) ; la configuration GitHub Actions (Python 3.14 sur les PR, 3.11 et 3.14 sur `main`, et Godot 4.7) reste dans le dépôt. Leur nombre n'est pas écrit ici, il changeait à chaque fusion : `python3 scripts/recompte_tests.py` le donne, et chaque run de la CI l'affiche dans son résumé.

## Version

Le numéro de version unique est dans le fichier `VERSION` (lot O2) ; les notes de chaque version sont dans `CHANGELOG.md`. Pour le lire : `openride --version`, `openride-core --version` ou `openride-compiler --version`, ou la première ligne du journal du lanceur (`[openride] OpenRide 6.0.3`). Pour le changer : `scripts/bump-version.sh X.Y.Z` (met à jour `VERSION`, les deux `pyproject.toml`, `engine/project.godot`, `versions.toml`, la ligne « Version du jeu décrite » de `docs/INSTALLATION.md` et le titre de la première section du `CHANGELOG.md`, sans commit ni étiquette ; le numéro de ce README et le tableau du §9 de `docs/INSTALLATION.md` restent à la main), puis réinstaller les paquets ; `core/tests/test_version.py` vérifie que tout concorde.

Installation manuelle, pour le développement :

```bash
sudo apt install python3-venv python3-pip bluez
cd Open_ride_linux/core
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

Les versions de référence validées en Python 3.14 sont figées dans `constraints.txt` (`pip install -c ../constraints.txt -e ".[dev]"` ; mettre ce fichier à jour après une montée de version testée).

Compilateur de parcours (GPX vers `.world`, couches route, terrain, biome, bâtiments, végétation (dont prés et champs, lot P22), points d'intérêt, eau, côte et routes voisines) : `cd Open_ride_linux/compiler && pip install -e ".[dev]" -e ../core && pytest -q`, puis `openride-compiler build trace.gpx` (ou directement l'export Garmin Connect : `build sortie.fit`, `build sortie.tcx`, lot M7, ou l'archive telle que Garmin la livre, `.fit.gz`, `.tcx.gz` ou `.zip`, lot O5 ; `verify`, `info`, `list` et `build-all` pour contrôler ou compiler tout `~/OpenRide/GPX/`, `compare-garmin PARCOURS.world --pente-max P --dplus D` pour comparer pente maximale et D+ à Garmin Connect, lot X31 ; `--layers route,terrain,buildings,vegetation,poi,water,roads,segments` pour inclure les couches OpenStreetMap ; la couche `segments`, montées et sprints de la série T, est produite par défaut quand le core est installé, avec le fichier facultatif `<trace>.segments.toml` posé à côté de la trace, lot T3 ; avec les couches OpenStreetMap, la surface de chaque point de la route, `paved`, `compacted`, `gravel` ou `dirt`, est tirée des voies OSM à moins de 15 m de cap concordant et écrite dans la colonne `surface` de `route.json` quand une portion n'est pas revêtue, lot U20 ; `--no-surface` garde l'ancien comportement ; la couche `biome`, version 3.0, lot U2, est produite par défaut : part de chaque biome en tout point du terrain, tirée de l'occupation du sol ESA WorldCover 2021, des polygones OSM de vignes, cultures, vergers, sable, zones humides, glaciers, broussailles et landes, de l'altitude et du climat (carte de Köppen-Geiger embarquée, pixels de 3 km, sans réseau, lot U24 ; sol nu des volcans connus en `volcanic`), avec la part de chaque biome sur le parcours affichée à la compilation ; `--biome ID`, par exemple `--biome savanna`, impose un biome à tout le parcours sans rien télécharger ; chaque tuile de biome reçoit aussi sa variante régionale, roches et terres, toits, tirée d'une table à grosse maille au degré près, lot U4, plus un paysage célèbre posé sur les biomes existants, canyons rouges, fjords, îles volcaniques ou rizières, lot U25, et `--variant GROUND,ROOFS[,LANDSCAPE]`, par exemple `--variant basalte,ardoise` ou `--variant gres_rose,,canyon`, l'impose partout). Le premier `build` télécharge les tuiles d'altitude Copernicus dans `~/.cache/openride/dem/`, les réponses de la carte OpenStreetMap (zone locale Docker depuis le lot MR20) dans `~/.cache/openride/osm/` et l'emprise WorldCover du parcours, lue par fenêtres, dans `~/.cache/openride/landcover/` (carrés de 0,1°, moins d'un mégaoctet pour un col de 10 km ; sans réseau, la couche biome se rabat sur OSM et l'altitude avec un avertissement) ; ensuite `--offline` suffit, et `add-layer <dossier.world> terrain|biome|buildings|vegetation|poi|water|roads|segments` régénère une couche seule. Occupation du sol : © ESA WorldCover project 2021, CC BY 4.0 (attribution écrite dans le manifeste). Climats : F. Rubel et al., carte de Köppen-Geiger 1986–2010, copie du paquet `kgcpy` (BSD), provenance dans `compiler/src/openride_compiler/data/koppen_LISEZMOI.md`.

**Déposer une sortie Garmin (lot O5) :** il suffit de copier le fichier exporté de Garmin Connect, tel quel, dans `~/OpenRide/GPX/` : `.gpx`, `.fit`, `.tcx`, `.fit.gz`, `.tcx.gz` ou `.zip` (la première trace `.fit`, `.tcx` ou `.gpx` de l'archive, par ordre alphabétique, est lue). Au lancement suivant, OpenRide la compile et elle apparaît dans la liste des parcours. Deux fichiers qui donnent le même nom de parcours (`col.gpx` et `col.fit`) : seul le premier dans l'ordre `.gpx`, `.fit`, `.fit.gz`, `.tcx`, `.tcx.gz`, `.zip` est pris, l'autre est signalé par `list` et `build-all`. Une archive vide, abîmée ou de plus de 50 Mo une fois décompressée est refusée avec un message, sans empêcher la compilation des autres traces.

**Bibliothèque de parcours (lot O15) :** chaque parcours a une fiche calculée à la compilation (distance, dénivelé positif et négatif, pente maximale sur 100 m, montée principale et sa catégorie de 4 à HC, durée estimée, difficulté de 1 à 5), recalculée à la lecture pour un `.world` plus ancien. Une fiche saisie facultative se pose à côté de la trace, sous le même nom : `col.toml` à côté de `col.gpx`, avec `name`, `description`, `region` (texte libre, jamais de coordonnées), `tags` (`["col", "classique"]`) et `credits`. `openride-compiler list --tag col --sort deniv --reverse --min-km 10 --max-km 40` trie et filtre (aussi `--region`, `--status`, `--max-difficulty`, `--ftp` pour la durée estimée, défaut la FTP de `config.toml`, et `--json` pour les fiches complètes). `openride-compiler route-pack-install pack.zip` installe un pack de parcours (dossier ou `.zip` de traces, de leurs fiches `.toml` et d'un `pack.toml` facultatif : `name`, `description`, `license`, `credits`) dans `~/OpenRide/GPX/<pack>/` après contrôle (chemins sûrs, pas de lien, 200 Mo au plus, fiches valides, aucun autre fichier) ; `build-all` le compile ensuite et `route-pack-list` liste les packs installés.

**Pack de départ « Cols célèbres » (lot O16) :** le dépôt ne contient aucune trace, seulement 18 recettes (`compiler/src/openride_compiler/route_packs/cols_celebres/`) : Alpe d'Huez, Mont Ventoux, Galibier, Tourmalet, Teide, Stelvio, Zoncolan, Angliru, Grand Colombier, Madeleine, Grand Ballon, Planche des Belles Filles, Ballon d'Alsace, Fuji Subaru Line, Norikura Echo Line, Irohazaka, puis Hakone (route 1 de l'Ekiden) et Fuji Azami Line (lot JP6). `openride-compiler route-pack-build cols_celebres --install` télécharge une fois les routes OpenStreetMap autour de chaque col (cache `~/.cache/openride/osm/`, ensuite `--offline` suffit), relie départ et sommet par la plus courte route ouverte aux vélos (sens uniques respectés, chemins non revêtus exclus), prend l'altitude Copernicus, interpole l'altitude dans les tunnels et sur les ponts, refuse un col dont la longueur ou le dénivelé (profil moyenné sur 300 m, sans le bruit du MNT dans les lacets) s'écarte de plus de 5 % de la référence, puis installe le pack ; `build-all` le compile. `--only alpe_d_huez,grand_ballon` limite la construction. Crédits : © contributeurs OpenStreetMap, ODbL ; altitude Copernicus GLO-30.

**Pré-contrôle et préchargement des routes (lots NR1 et NR2) :** `openride-compiler route-precheck cols_celebres --only irohazaka --out ~/precheck` juge une recette sans le jeu, en quelques minutes : point hors route, altitude qui basculerait sur le MNT (tunnel), longueur et dénivelé hors des références, pente sur 100 m, marches, tunnels, voies rapides, détour, zone privée ; raisons en mots, rapports `precheck.json` et `precheck.md` sans coordonnées ; code 0 acceptée, 1 refusée, 3 panne de réseau (route rejouée après 10, 30 et 90 min, `--reprises-differees 0` pour ne pas attendre). `openride-compiler route-prefetch PACK [--archive DOSSIER]` remplit en journée le cache d'une route (routes, MNT, couches) pour une construction de nuit en `--offline`. `--layers` y reprend les couches de la nuit ; il mesure aussi la densité du décor par km (lot NR3). Le pré-contrôle signale encore une route qui repasse sur elle-même à une autre altitude et le relief réellement lu. La carte OpenStreetMap vient par défaut d'une zone locale servie par Docker (lot MR20, `openride-compiler carte-locale` pour l'état) ; sans Docker, la commande s'arrête avec la raison, sans repli vers un serveur public. `OPENRIDE_OVERPASS_URLS` donne un autre serveur (celui d'une zone de `scripts/osm_local/`, par exemple) ; ne jamais y mettre un Overpass public (bannissement du 12 décembre 2026).

**Pack « Tours célèbres » (lot AN1) :** même chaîne pour des boucles (`route_packs/tours_celebres/`, aujourd'hui le Tour du lac d'Annecy depuis Sevrier) ; son `pack.toml` porte `layers` (eau, maisons, végétation, routes, ponts), couches que `build` et `build-all` compilent pour toutes ses traces au lieu des couches par défaut.

Raccourcis de bureau et icône utilisateur (sans `sudo`, depuis `Open_ride_linux/`, appelé par `install.sh`) : `scripts/install-desktop.sh` installe `~/.local/share/applications/openride.desktop`, `openride-release.desktop` (`openride --release-trainer`), `openride-update.desktop`, `openride-reinstaller.desktop`, `openride-sauvegarde.desktop` et l'icône `scripts/desktop/openride.svg` (`scripts/install-desktop.sh --uninstall` pour les retirer).

Godot 4.7 (version standard, pas .NET) :

```bash
mkdir -p ~/Applications/godot && cd ~/Applications/godot
wget https://github.com/godotengine/godot/releases/download/4.7.2-stable/Godot_v4.7.2-stable_linux.x86_64.zip
unzip Godot_v4.7.2-stable_linux.x86_64.zip && chmod +x Godot_v4.7.2-stable_linux.x86_64
```

Tests côté Godot, sans écran (depuis `Open_ride_linux/`) :

```bash
GODOT=~/Applications/godot/Godot_v4.7.2-stable_linux.x86_64 engine/tests/run_engine_tests.sh
GODOT=~/Applications/godot/Godot_v4.7.2-stable_linux.x86_64 engine/tests/run_e2e.sh
GODOT=~/Applications/godot/Godot_v4.7.2-stable_linux.x86_64 engine/tests/run_visual_tests.sh --open
```

Le premier script lance les tests unitaires de `engine/tests/unit/` (vecteurs de route, thèmes…), le rendu par tronçons, l'ERG, puis joue 8 scénarios IPC face à un faux core (`engine/tests/README.md`). Le second fait un essai de bout en bout avec le vrai core (trainer simulé) et le vrai engine, dans un dossier personnel temporaire, en une dizaine de secondes. Le troisième fait les tests graphiques de la scène principale, sans rien à faire (deux minutes environ) : l'engine est rendu sous Xvfb en 1280×720, 1920×1080 et 1024×600, ses captures d'écran sont analysées (textes et mise en page du HUD, bandeau, ciel et sol, caméra qui avance puis se fige) et comparées aux images de référence, et `--open` ouvre le rapport (`~/OpenRide/visual_tests/<date>/rapport.html`) ; paquets : `xvfb`, `xauth`, `libgl1-mesa-dri` (détail : `engine/tests/README.md`).

**Arguments de l'engine** (après `--`, hors contrat IPC) :

| Argument | Défaut | Rôle |
| --- | --- | --- |
| `--ipc-state-port=N` | 5005 | Port d'écoute des trames du core ; s'il est occupé, l'engine quitte avec le code 1 |
| `--ipc-cmd-port=N` | 5006 | Port de commandes du core |
| `--routes-dir=CHEMIN` | `~/.local/share/openride/routes` | Dossier des parcours `<route_id>.world` (repli sur la démo embarquée pour `demo`) |
| `--visual-grade=K` | 2.5 | Facteur d'exagération visuelle du relief (borné entre 1.0 et 3.0, lots Q2 et Y15) |
| `--test-mode` | absent | Journal `[test]` pour les tests sans écran |

Exemple : `godot --path engine -- --ipc-state-port=5005 --ipc-cmd-port=5006`. `scripts/openride-dev.sh` passe les ports de `config.toml`.

## Lancer une séance

Depuis `Open_ride_linux/`, un seul terminal suffit :

```bash
scripts/openride-dev.sh                                          # HomeTrainer + Click, démarrage immédiat
scripts/openride-dev.sh --trainer ftms --input click --gear 6 --autostart
scripts/openride-dev.sh --trainer mock --input keyboard --autostart   # sans vélo
scripts/openride-dev.sh --trainer sim --input sim --hr sim --autostart   # sans matériel, Bluetooth simulé
scripts/openride-dev.sh --trainer ftms --input click --autostart --workout sweet_spot_3x10   # entraînement ERG
scripts/openride-dev.sh --trainer ftms --input click --autostart --route <parcours>          # parcours compilé
```

- Le script lance le core en arrière-plan, puis la fenêtre Godot.
- **Sans matériel :** `--trainer sim`, `--input sim` et `--hr sim` font tourner les vrais pilotes contre un HomeTrainer, une paire de Zwift Click et une ceinture cardio simulés ; `--sim-scenario` rejoue les pannes vues aux essais (réveil tardif, erreur 0x80, connexions lentes, coupures). Voir [docs/SIMULATION_BLE.md](docs/SIMULATION_BLE.md).
- Avec `--autostart`, `--route ID` choisit le parcours `~/.local/share/openride/routes/<ID>.world` (défaut : `demo`) et `--workout ID` l'entraînement ERG `~/OpenRide/Workouts/<ID>.zwo` (ou `.erg`, `.mrc`) (sans lui : mode SIM). Un parcours ou un entraînement refusé arrête le core aussitôt, avec un message dans le journal (code 1) ; sans `--autostart`, ces deux options sont refusées.
- Séance verrouillée (lot EP1, essais physiques) : `--autostart --seance FICHIER.json` joue au lancement la liste de commandes du menu écrite dans le fichier (`{"commandes": [{"cmd": "select_route", "args": {"route_id": "…"}}, {"cmd": "start", "args": {"bots": []}}]}` ; aussi `start_run` pour le Cyber-Rogue, `start` avec `mode` et `track` pour le vélodrome). Une commande refusée arrête le core (code 1) ; `--seance` exclut `--route`, `--workout` et `--mode`.
- Nouveau lanceur équivalent, installé avec le core (lot K6) : `openride [options de openride-core run] [--no-compile] [--compile-only] [--compile-timeout SECONDES]`, par exemple `openride --trainer mock --input keyboard --autostart`. Sans option, il démarre sans `--autostart` (lot N6) et ouvre d'abord l'écran « Connexion des appareils » (lot N13) : il passe seul au menu quand tout est relié, ou « Passer » (par exemple avec un seul boîtier du Click) ; Réglages → « Appareils » recherche et enregistre le matériel dans `~/OpenRide/config.toml`, puis « Relancer OpenRide » redémarre tout avec les nouveaux appareils. Le menu principal (lot N15) propose « Parcours : … », « Session libre », « Session ERG » (sous-menu du lot N16 : choisir un entraînement, en créer un par intervalles ou importer un fichier `.zwo`, `.erg` ou `.mrc` des Téléchargements, du Bureau ou de `~/OpenRide/Import`), « Session simulée » (OpenRide redémarre sur le HomeTrainer, le Click et la ceinture simulés, puis « Revenir au matériel réel »), « Réglages » (lots O3 et O4 : FTP, poids, difficulté en curseur, braquet de départ, qualité et thème, écrits dans `~/OpenRide/config.toml` ; le même curseur de difficulté est sur l'écran de pause ; aussi `openride-core settings [set CLÉ VALEUR]`) et « Quitter ». Ensuite parcours, entraînement, pause, fin et bilan se choisissent dans les menus de Godot, au Click (+ / − pour choisir, appui long + pour valider, appui long − pour revenir, bouton Y du boîtier droit pour la pause) ou au clavier (flèches, Entrée, Échap ; P, Espace ou Échap pendant la séance pour la pause). Il compile au démarrage les nouvelles traces GPX de `~/OpenRide/GPX/` avec notification de bureau (lot N11) et, en plus, relance Godot s'il plante (3 fois en 2 minutes au plus, la séance passe en pause si Godot reste absent plus de 2 s). Si le core plante pendant une séance, il relâche le trainer et relance le core avec `--resume` sans fermer Godot : la séance reprend en pause au même endroit, dans le même journal (lot N8, 3 relances en 10 minutes au plus, puis `openride-core recover`).
- Fermer la fenêtre, Ctrl+C ou fermer le terminal arrête le core proprement : la consigne (pente ou ERG) est annulée, le contrôle FTMS est rendu au trainer (Reset), le Bluetooth est déconnecté et le FIT écrit. Une autre application peut alors utiliser le HomeTrainer.
- Si le HomeTrainer reste réservé après un arrêt brutal (processus tué, PC éteint en pleine séance) : `openride-core release-trainer` annule la consigne, rend le contrôle et déconnecte le trainer. À défaut : `bluetoothctl disconnect <adresse>`.
- **Journal :** `~/run_trainer.log` (trace détaillée des commandes FTMS et accusés activable par `[trainer] trace_ftms = true` ou `--trace-ftms`, lot Q3 ; avec `openride`, lien vers le dernier journal du lanceur, `~/OpenRide/Logs/openride_AAAA-MM-JJ_HH-MM-SS.log` : sortie du core, de Godot préfixée `[engine]` et messages du lanceur `[openride]` ; 20 derniers lancements et 200 Mo gardés ; `OPENRIDE_LOG=fichier` remplace ce journal tournant) ; **FIT :** `~/OpenRide/Activities/`.
- **Si Godot est installé ailleurs :** `GODOT=/chemin/vers/godot scripts/openride-dev.sh …`.

**Commandes pendant la séance :**

| Action | Click |
| --- | --- |
| Braquet + 1 / − 1 | Appui court + / − (ou B) |
| Braquet + 10 / − 10 (bornés de 1 à 24) | Appui long (≥ 0,9 s) + / − (ou B) |
| Pause et reprise de la séance | Y (boîtier droit) |
| ERG : intensité ± 2 % ; ± 10 % | Appui court + / − (ou B) ; appui long |
| ERG : bloc suivant | Z |

Chaque type d'appui a son bip. Les menus suivent le même plan de boutons (+ / − pour choisir, A long pour valider, Y pour revenir ; [spécification générale](docs/SPECIFICATION_GENERALE.md) §7.1). Le clavier double le Click touche pour touche, avec les mêmes durées d'appui (lot O17) : `+` (ou `=`), `-`, `A`, `Y`, `Z` et les flèches ; `Page haut`, `Page bas`, `Maj+A`, `Entrée` et `Maj+Z` font l'appui long d'un coup, `Échap` vaut Y ([guide](docs/GUIDE_UTILISATION.md) §6).

**Difficulté du trainer :**
Le paramètre `[trainer] difficulty_pct` (de 0 à 100 %, défaut 50 %) réduit proportionnellement la pente envoyée au trainer, à l'image du réglage de difficulté de Zwift, sans altérer la vitesse virtuelle calculée par la physique. La difficulté est modifiable pendant la séance par la commande IPC `set_difficulty` (`{"pct": nombre}`) et son pourcentage se lit dans le menu Réglages et sur l'écran de pause ; il n'est pas affiché en permanence dans le HUD (décision du 27 octobre).

### Sons du parcours et sons personnalisés (Lot E4)

L'engine synthétise ses sons procéduraux au démarrage (vent qui suit la vitesse, roue libre en coupant l'effort, cloches d'église, rivières, bétail, village). Un fichier audio OGG déposé dans `~/OpenRide/Sounds/<nom>.ogg` (par exemple `wind.ogg`, `freewheel.ogg`, `church_bell.ogg`, `river.ogg`, `livestock.ogg`, `village.ogg`) remplace automatiquement le son généré correspondant, y compris les jingles du mode classique (sommet, sprint, arche, fin de séance, lot T17 : `jingle_summit.ogg`, `jingle_arch.ogg`, etc.).

**Commandes utiles du core :**

```bash
openride-core run --trainer ftms|mock|sim --input click|keyboard|none|sim [--hr none|ble|sim] [--sim-scenario NOM] [--gear N] [--replay CHEMIN] [--trace-ftms] [--autostart [--route ID] [--workout ID]] [--resume JOURNAL]
openride-core recover            # transforme le dernier journal en FIT après un plantage
openride-core release-trainer    # libère le HomeTrainer resté réservé (consigne annulée, contrôle FTMS rendu, déconnexion)
openride-core summary [CHEMIN] [--ftp W] [--json]   # bilan : NP, IF, TSS, zones, meilleures puissances
openride-core fit-check FICHIER.fit [--journal JOURNAL.jsonl] [--json]   # contrôle local d'un FIT réel avant import (SDK Garmin, extra dev) : messages, pauses, trous, FC figée, totaux, compatibilité Garmin Connect et GoldenCheetah (X56)
openride-core history [--dir DOSSIER] [--weeks N] [--ftp W] [--json]   # historique et cumul par semaine ISO
openride-core xp [--dir DOSSIER] [--json]   # progression (série V) : niveau, expérience, défis, depuis le journal
openride-core demo-biomes [--out DOSSIER] [--json] [--recette]   # « Tour des nouveaux paysages » (42 km, biomes et paysages de la 6.0, lot DB1), « Route des Érables » (42 km dans le biome Japon, lot DJ1), le circuit en boucle « Circuit des Prés » (15 km, lot O38), le « Récif des tortues » (16 km sous la mer, lot SM1), la boucle « Volcan en flammes » (16 km, paysage volcan actif, lot DB2), la « Route du Sud » (48 km, du méditerranéen au delta) et la boucle « Route du Grand Nord » (20 km, taïga, toundra, banquise, lot DB3), la « Route des Trois Forêts » (42 km, bush à eucalyptus, forêt pluviale tempérée, forêt de nuages, lot V6-r4), l'« Avenue de la Lagune » (boucle plate de 15 km en ville néon, 5 km avec `--recette` pour les bancs, lot NV6), la « Boucle de la Corniche » (15 km au-dessus de la mer) et la « Route des Vignes » (boucle sinueuse de 15 km dans les vignes, parcours du Grand Prix, lot GP13b) et vingt routes de 42 km d'un seul biome (lots DPB1 et DPB1c) dans le dossier des parcours (lots U19 et O37, compilateur requis) ; --recette : noms techniques et longueurs d'avant les lots DL1 et DL2 (boucles de 2,5 à 10 km) des bancs, avec en plus le tour des six paysages, la côte, l'alpin et le tour gravel
python -m openride_core.tools.log_report [~/run_trainer.log] [--json] [--all]   # analyse le journal de séance (connexions, Click, commandes FTMS et délais)
python -m openride_core.tools.estimate_cp [--dir DOSSIER] [--days N] [--ftp W] [--json]   # estime CP et W' depuis les séances passées (série R, lot R16) ; n'écrit rien dans la configuration
python -m openride_core.tools.power_curve [--dir DOSSIER] [--sources live,simulated] [--json]   # courbe de puissance du profil en cours, 13 durées de 5 s à 60 min, 6 mois et 6 semaines, effort libre ou ERG (série PP, lot PP1)
python -m openride_core.tools.ftp_estimate [--json] [--accept W]   # FTP estimée du profil (rampe récente, puissance critique ou 95 % du 20 min libre), proposée sans rien écrire ; --accept W l'enregistre (série PP, lot PP2)
python -m openride_core.tools.rogue_sim [--objective threshold] [--duration 45] [--runs 200] [--all-objectives] [--sensitivity] [--json FICHIER]   # runs Cyber-Rogue simulées avec des cyclistes types : rapport d'équilibrage (série R, lot R7)
python -m openride_core.tools.workouts install                   # copie les 7 entraînements de référence (5 .zwo, un .erg, un .mrc)
python -m openride_core.tools.workouts install --erg-relative    # idem, .erg convertis en .mrc (% de la FTP de leur en-tête)
python -m openride_core.tools.workouts list                      # liste les entraînements de ~/OpenRide/Workouts/
python -m openride_core.tools.workouts check FICHIER.zwo --ftp 250   # vérifie un fichier .zwo, .erg, .mrc ou .qwk et estime NP/IF/TSS
```

### Plans d'entraînement (lot O11)

Un plan range des entraînements de la bibliothèque `~/OpenRide/Workouts/` par semaine et par jour, dans `~/OpenRide/Plans/<id>.toml` (format : [docs/contracts/plan_format_v1.md](docs/contracts/plan_format_v1.md)). `openride-core plan install` (ou **Réglages › Contenus** dans le menu, lot O25) copie les deux plans de référence (« Reprise 4 semaines » et « FTP 6 semaines ») et les entraînements qu'ils utilisent, sans rien écraser ; `plan list` les montre (un plan invalide apparaît avec son erreur), `plan show ID` donne la durée et le TSS de chaque semaine, `plan start ID [--date AAAA-MM-JJ]` le démarre et `plan stop` l'arrête. `plan today` dit quelle séance faire aujourd'hui, celles en retard (rattrapables pendant 3 jours) et le pourcentage fait : une séance compte si une séance enregistrée porte le même entraînement et a duré au moins 80 % du temps prévu. `plan import DOSSIER --name NOM --days mardi,jeudi,samedi` transforme un dossier d'entraînements numérotés (`w1d1`, `w1d2`, …) en plan. Dans le menu, « Plans d'entraînement » choisit, démarre et arrête un plan (lot O12) ; « Créer un plan » y compose un plan maison à partir des entraînements de la bibliothèque (lot O30).

### Test de FTP (lot O10)

Le test se roule comme un entraînement ERG, de préférence sur une boucle (un parcours avec arrivée termine la séance) : `openride-core run --autostart --route ID --ftp-test ramp` (paliers d'une minute, +20 W à partir de 100 W, jusqu'à ne plus tenir ; FTP = 75 % de la meilleure minute). La rampe s'arrête d'elle-même quand la cadence reste sous 50 tr/min pendant 5 s ou la puissance sous 80 % de la cible pendant 10 s, ou sur Z, le geste du bloc suivant (abandon) : la séance passe alors au retour au calme, 5 min à 100 W. Le résultat est écrit à la fin du journal et affiché par `openride-core summary`. Dans un plan, les journées `ftp_test:ramp` lancent ce test. Le test de 20 minutes à fond a été retiré (lot O19) : un entraînement ERG n'a jamais de roue libre.

```bash
openride-core ftp-test             # dernier test : FTP proposée, FTP actuelle, écart et avertissements
openride-core ftp-test --accept    # écrit la nouvelle FTP dans ~/OpenRide/config.toml (copie config.toml.bak)
openride-core ftp-test --history   # tous les tests trouvés dans les journaux
```

Un résultat douteux (test trop court, pause ou coupure du trainer pendant l'effort) n'est enregistré qu'avec `--accept --force`. Le choix du test et l'acceptation depuis le menu viendront au lot O12.

## Diagnostic matériel

HomeTrainer et Click doivent être déconnectés de Zwift et du téléphone.

Le Zwift Click récent est une paire de boîtiers (« + » et « − ») de même nom : OpenRide se connecte aux deux, et ignore les appuis du « + » que le « − » relaie en double. Avec un seul boîtier, le second est simplement cherché en arrière-plan. Le boîtier gauche porte « − » et les flèches (choix précédent et suivant, vues de caméra) ; sans passage récent par l'appli Zwift (moins de 24 h), Zwift le verrouille environ une minute après la connexion et OpenRide le redémarre tout seul (environ 4 s sans boutons). Le bouton B du boîtier droit double « − » pendant ces quelques secondes.

Pour remplir `trainer_address`, `click_address` et `hr_address` de `config.toml`, `openride-core devices` recherche les appareils (8 s), les classe (trainer, boîtiers du Click, ceinture ou montre), signale ceux que BlueZ garde connectés et affiche le bloc `[drivers]` à recopier, avec les différences par rapport à la configuration (`--json`, `--all`, `--sim-scenario demo` pour un essai sans matériel). Avec `--save` (lot N12), il demande un appui sur le bouton « + » du Click pour reconnaître ce boîtier, montre les changements, demande confirmation (sauf `--yes`) et écrit le nom et l'adresse du trainer, les deux boîtiers (`click_address` pour le « + », `click_minus_address` pour le « − ») et la ceinture dans `~/OpenRide/config.toml` (ou `--config`), en gardant les commentaires et les autres réglages, avec une copie `config.toml.bak`. Ces valeurs réelles restent sur le PC, jamais dans le dépôt.

```bash
openride-core devices
openride-ble-diag scan
openride-ble-diag trainer --name "HomeTrainer" --duration 30
openride-ble-diag trainer --name "HomeTrainer" --control --sim-grade 4 --erg 150
openride-ble-diag click --duration 60
openride-ble-diag trace ~/run_trainer.log   # analyse d'une trace brute du Click
```

Bouton maintenu : le Click V2 envoie une rafale d'appuis courts ; `[drivers] click_repeat_gap_s` (0 par défaut, par exemple 0.35) les regroupe en un seul appui (long dès 0,9 s ; SRS §4.2). Diagnostic du Zwift Click V2 : `[drivers] click_trace_raw = true` (trace brute par notification), `click_mute_after_s = 60` (détection de boîtier muet) et `click_rehandshake_s = 30` (tentatives de reprise échelonnées : renvoi de RideOn, réabonnement, reconnexion). `click_reset_locked` (`"reset"` par défaut : redémarre le boîtier gauche quand Zwift le verrouille, environ 4 s de coupure par minute ; `"keep"` : essai D du lot K9, maintien du déverrouillage par `ff 04 00` et redémarrage seulement s'il échoue, sans effet sous le firmware 1.2.0 (essai du 8 novembre) ; `"off"` : rien ; `true` et `false` d'avant restent lus comme `"reset"` et `"off"` ; voir `docs/RECHERCHE_CLICK_GAUCHE.md` §9 et §10). Voir `docs/DIAG_CLICK_GAUCHE.md` et la recherche publique `docs/RECHERCHE_CLICK_GAUCHE.md` (verrou du boîtier gauche par Zwift).

Les rapports sont écrits dans `~/OpenRide/rapports/diag/` (droits du seul propriétaire) ; `scan` ne liste que les appareils reconnus (FTMS, cardio, Zwift), `scan --all` tous ceux à portée.

**Si le Click ne répond plus :** `bluetoothctl disconnect <adresse du Click>`, puis appuyer sur un bouton.
