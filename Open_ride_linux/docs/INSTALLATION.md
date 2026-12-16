# OpenRide – LISEZMOI : installer, sauvegarder, réinstaller

Version du jeu décrite : 6.0.3

Ce mode d'emploi suffit seul pour installer OpenRide, le sauvegarder et le réinstaller après un crash. Il existe en trois copies identiques : `docs/INSTALLATION.md` dans le dépôt GitHub, `LISEZMOI.txt` à la racine du disque externe de sauvegarde, et la page « Aide » du jeu. Les commandes à taper dans un terminal sont écrites `comme ceci` ; elles ne servent qu'en secours, tout se fait d'abord par des icônes.

## 1. Ce qui est où

**Sur le PC, le jeu** est dans `~/Games/lolo_python/Open_ride_linux/` (le `~` veut dire votre dossier personnel). Godot, le programme qui dessine le jeu, est dans `~/Applications/godot/`.

**Sur le PC, vos données** sont dans `~/OpenRide/` :

| Dossier | Ce qu'il contient | Sauvegardé ? |
| --- | --- | --- |
| `Profils/` | un dossier par cycliste : réglages, FTP, séances, records, ligue, Garage | oui |
| `GPX/`, `Workouts/`, `Plans/` | traces des parcours et des packs, entraînements, plans | oui |
| `Themes/` | thèmes et biomes installés | oui |
| `Parcours/` | parcours compilés, démos comprises | oui |
| `Paquet/` | packs livrés construits sur le PC (Cols célèbres, Tours célèbres…) | oui |
| `MesRoutes/` | le pack local « Mes routes » : recettes des nouvelles routes, listes, passages de « Construire les routes » | oui |
| `config.toml` | réglages du PC (graphisme, son, trainer, Click) | oui |
| `Cache/` | cartes et monde généré (`Cache/monde`), caches du compilateur (`Cache/compilateur` : relief, couverture du sol, OpenStreetMap) | oui, en lecture seule |
| `Outils/` | le programme « Réinstaller OpenRide », ce LISEZMOI, la fiche pour une IA (`PROCEDURE_IA.md`) et les skills de création de parcours (`skills/`) | oui |
| `Sauvegardes/` | les sauvegardes elles-mêmes (rapides, copies des profils, archives des versions du jeu) | c'est la destination |
| `Logs/`, `Journaux/` | journaux du jeu, des mises à jour et des réinstallations | non |

**Tout est dans `~/OpenRide`.** Avant, trois dossiers vivaient ailleurs : les parcours compilés dans `~/.local/share/openride/routes/`, les caches du compilateur dans `~/.cache/openride/` et les packs livrés dans `~/Games/lolo_python/Open_ride_linux/paquet/`. Au premier lancement de la version qui les regroupe, le jeu les déplace seul dans `~/OpenRide/Parcours`, `~/OpenRide/Cache/compilateur` et `~/OpenRide/Paquet`, une seule fois : il sauvegarde d'abord les profils et vérifie la copie, compte les fichiers et leur taille avant et après, puis le dit dans une fenêtre. `Cache/monde` ne bouge jamais. Si quelque chose échoue, rien n'est effacé et le jeu marche comme avant ; il réessaie au lancement suivant. Aux anciens emplacements reste un simple lien vers le nouveau dossier, pour qu'une version plus ancienne du jeu retrouve ses fichiers : ne le supprimez pas.

**La règle de sauvegarde est unique :** tout `~/OpenRide` est copié, sauf `Sauvegardes/`, `Logs/` et `Journaux/`.

**Sur le disque externe**, un seul dossier lisible à l'œil, `OpenRide/`, à la racine du disque. Le disque peut servir à autre chose : le programme crée ce dossier s'il manque, et ne lit, n'écrit ni n'efface jamais rien en dehors.

| Élément | Ce qu'il contient |
| --- | --- |
| `Reinstaller-OpenRide` | le programme de réinstallation, à lancer d'un double-clic |
| `LISEZMOI.txt` | ce mode d'emploi |
| `PROCEDURE_IA.md` | la même chose écrite pour une IA (Claude ou un autre agent), qui peut faire la sauvegarde ou la réinstallation à votre place |
| `Outils/skills/` | copie des skills `nouvelle-route` et `revue-captures` |
| `derniere-sauvegarde.txt` | date, version du jeu, taille et résultat de la dernière sauvegarde |
| `Jeu/` | le jeu de chaque version (un dossier `<version>_<date>`), avec Godot et les bibliothèques Python, pour réinstaller sans réseau |
| `Donnees/` | une copie complète datée de vos données par sauvegarde (`2026-12-14_21h00/`…) et `derniere.txt`, qui donne le nom de la plus récente |

Dans chaque copie de `Donnees/`, on retrouve exactement les dossiers de `~/OpenRide` (`Profils/`, `GPX/`, `Themes/`, `Parcours/`, `Paquet/`, `Cache/`…). Ce sont des fichiers ordinaires, ouvrables sans le jeu. Une copie faite avant le regroupement se remet aussi : ses parcours, caches et packs vont directement dans `~/OpenRide`.

**Sur GitHub** (<https://github.com/Holeinthesock67/lolo_python>) : le code du jeu de chaque version, la liste des versions publiées (onglet « Releases ») et, joint à chaque version, le fichier « Réinstaller OpenRide ». Si le dépôt est privé, GitHub ne s'ouvre qu'avec un jeton en lecture seule posé sur le PC (chapitre 3, « Dépôt GitHub privé ») ; sans lui, réinstallez depuis le disque externe ou l'archive du PC.

**Rien ne part en ligne :** les sauvegardes restent sur le PC ou sur le disque externe.

## 2. Installer le jeu pour la première fois

1. Téléchargez le fichier `Reinstaller-OpenRide` joint à la dernière version sur GitHub (onglet « Releases », rubrique « Assets »). Il arrive dans Téléchargements.
2. Dans le gestionnaire de fichiers, clic droit sur le fichier, **Propriétés**, cochez **Autoriser l'exécution du fichier comme un programme**. Puis clic droit, **Exécuter comme un programme**.
3. Choisissez **Jeu de base depuis GitHub**, puis la version proposée par défaut (la dernière version validée).
4. Le programme dit chaque étape en mots : récupération du jeu, Python et ses bibliothèques, Godot, icônes, routes livrées avec le jeu qui manquent (une panne de réseau ne bloque rien : « Mettre à jour » les remettra), vérification courte (dont les icônes « Mettre à jour » et « Construire les routes »), et une ligne qui dit si Docker est prêt pour construire des routes (jamais bloquant). À la fin, il écrit « Tout est bon, vous pouvez rouler » ou l'étape qui a échoué et quoi faire.
5. Lancez OpenRide depuis son icône dans le menu des applications, puis appairez le trainer et le Click (guide d'utilisation, chapitre 3).

Il faut Python 3.14 sur le PC (paquets `python3.14` et `python3.14-venv`) : s'il manque, le programme le dit et vous indique quoi installer.

Pour construire des routes (nouvelles routes, ou routes livrées absentes du paquet du jeu), il faut aussi **Docker**, utilisable sans `sudo` : `sudo apt install docker.io`, puis `sudo usermod -aG docker $USER` et redémarrer la session. Le programme ne l'installe pas ; s'il manque, l'installation le dit et le jeu marche quand même : seules ces routes attendent (chapitre 7).

## 3. Mettre à jour, revenir en arrière

**Mettre à jour :** cliquez sur l'icône **OpenRide – Mettre à jour**. Fermez le jeu avant (sinon une fenêtre propose de le fermer proprement). Avant de changer quoi que ce soit :

- si le disque de sauvegarde est branché, la grosse sauvegarde vous est proposée (conseillé : « Sauvegarder d'abord ») ;
- une sauvegarde rapide de vos données et une copie de chaque profil sont faites sur le PC ;
- après la mise à jour, une archive datée de la nouvelle version est gardée sur le PC, pour pouvoir la réinstaller sans réseau ;
- à la fin, les routes livrées avec le jeu qui manquent encore (une route ajoutée à un pack, un pack jamais installé) sont installées comme par **Contenus → Installer**, avec le réseau ; une panne ne fait pas échouer la mise à jour, la route attend la suivante.

**Revenir à une version précédente :** lancez **OpenRide – Réinstaller**, choisissez la source (GitHub, disque externe ou archive du PC), puis une version plus ancienne dans la liste. Vos profils restent en place. Pour revenir ensuite à la dernière version, utilisez **Mettre à jour** ou réinstallez la version la plus récente.

**Désinstaller OpenRide.** Fermez le jeu, puis dans un terminal, depuis `~/Games/lolo_python/Open_ride_linux` : `scripts/desinstaller.sh --essai` affiche ce qui serait fait, sans rien changer ; `scripts/desinstaller.sh` le fait après un « oui ». Il retire le rappel de la ligue, les icônes du menu et du bureau, les commandes `openride` de `~/.local/bin` et le jeton GitHub s'il a été posé. Avec `--jeu`, il fait aussi l'archive datée de la version installée, puis met le dossier du jeu à la corbeille (refusé s'il a des modifications non poussées). **Vos données ne sont jamais touchées** : `~/OpenRide` (profils, séances FIT, parcours, thèmes, sauvegardes, `Cache/monde`), les parcours compilés, les caches et Godot restent en place, et le script dit combien ils pèsent. Pour remettre le jeu : `scripts/install.sh`, ou **Réinstaller OpenRide**. Effacer aussi les données est un geste à faire vous-même, et seulement après une grosse sauvegarde sur le disque externe (chapitre 4).

**Dépôt GitHub privé.** Une fois le dépôt passé en privé, « Mettre à jour » et « Réinstaller OpenRide » depuis GitHub ont besoin d'un jeton GitHub **en lecture seule**, posé une fois sur le PC :

1. Sur GitHub : **Settings**, **Developer settings**, **Personal access tokens**, **Fine-grained tokens**, **Generate new token**. Accès au seul dépôt `lolo_python`, permission **Contents : Read-only**, rien d'autre. Notez la date d'expiration.
2. Sur le PC, dans un terminal : `(umask 077; mkdir -p ~/.config/openride; read -rsp "Jeton : " J; printf '%s\n' "$J" > ~/.config/openride/github-jeton)` puis collez le jeton et Entrée (il ne s'affiche pas).
3. Vérifiez : `printf 'Authorization: Bearer %s\n' "$(cat ~/.config/openride/github-jeton)" | curl -sS -o /dev/null -w '%{http_code}\n' -H @- https://api.github.com/repos/Holeinthesock67/lolo_python` doit écrire `200`.

Le jeton n'est écrit ni dans le dépôt, ni dans les journaux, ni dans les sauvegardes. Après un crash complet du PC, refaites l'étape 2 (ou créez un nouveau jeton), ou réinstallez depuis le disque externe, qui n'a pas besoin de réseau. Si `gh` est installé et connecté, son jeton sert aussi. À l'expiration, « Mettre à jour » dit « impossible de joindre le dépôt distant » : créez un nouveau jeton et refaites l'étape 2.

## 4. Sauvegarder

**Sauvegardes rapides, automatiques, sur le PC.** À chaque lancement du jeu par son icône, à chaque mise à jour et avant chaque réinstallation, vos profils, traces, entraînements, plans et `config.toml` sont copiés dans `~/OpenRide/Sauvegardes/rapides/`. Les thèmes (`Themes/`, jusqu'à 5 Go) n'y sont pas : ils sont gardés par la grosse sauvegarde sur le disque externe. Les 10 dernières sont gardées ; la plus ancienne est effacée à la onzième. Les fichiers qui n'ont pas changé ne prennent pas de place en plus. Chaque profil a aussi ses propres copies (chaque semaine et avant chaque mise à jour) dans `~/OpenRide/Sauvegardes/profils/`, restaurables depuis le jeu.

**Grosse sauvegarde sur le disque externe.** Elle copie tout : profils, jeu, parcours, thèmes, paquet et caches.

1. Branchez le disque externe. Il doit être au format **NTFS** (lisible sous Linux et sous Windows) ou ext4 (voir plus bas).
2. Cliquez sur l'icône **OpenRide – Sauvegarder tout sur le disque externe** (aussi possible depuis « Réinstaller OpenRide »).
3. La première fois, choisissez le disque dans la liste : le programme y crée le dossier `OpenRide/` (s'il n'existe pas déjà) et le reconnaîtra seul les fois suivantes.
4. Le programme affiche la taille totale, ce qui est à recopier et la place libre, puis demande « Lancer la sauvegarde ».
5. À la fin, il écrit « Tout est sauvegardé » ou ce qui a échoué. Le même résultat est écrit dans `derniere-sauvegarde.txt` sur le disque. Éjectez le disque avant de le débrancher.

**Depuis le jeu.** Une fois le disque choisi par l'icône, la même sauvegarde se lance aussi depuis le menu : **Réglages**, **Sauvegarde et réinstallation**, **Sauvegarder tout sur le disque externe** (hors séance). Elle se fait sans fenêtre ; la ligne du bas de l'écran dit où elle en est, puis « Fini : Tout est sauvegardé » ou ce qui a échoué. Depuis le jeu, rien n'est jamais effacé sur le disque : pour faire de la place, lancez la sauvegarde par l'icône. Le même écran a une ligne **Aide : sauvegarder et réinstaller**, qui affiche ce LISEZMOI chapitre par chapitre.

**Place sur le disque.** Seuls les fichiers changés depuis la sauvegarde précédente sont recopiés ; les autres sont partagés entre les copies datées. Au-delà de 10 copies, le programme propose d'effacer les plus anciennes ; si le disque manque de place, il propose d'effacer les plus anciennes copies nécessaires. Rien n'est jamais effacé sans votre « oui », et jamais la dernière copie.

**Format du disque.** Le disque doit être en **NTFS** (conseillé : lisible sous Linux et sous Windows) ou en ext4 (Linux seul). Les formats FAT32 et exFAT (celui de beaucoup de disques neufs) sont refusés : ils ne gardent pas les liens durs, et chaque copie datée prendrait toute la place. Le programme l'explique et ne reformate jamais un disque seul. Pour le reformater, ce qui **efface tout ce qu'il contient**, y compris ce qui n'est pas à OpenRide : application **Disques**, choisissez le disque externe, menu ⋮ **Formater le disque**, puis **+** pour créer une partition, type **NTFS**. À chaque sauvegarde, le programme essaie vraiment un lien dur sur le disque ; s'il est refusé, la sauvegarde se fait quand même, mais la copie prend toute la place, et il le dit. Si le programme dit que le disque appartient à l'administrateur (disque ext4), acceptez sa proposition : il demande votre mot de passe une fois pour créer son dossier `OpenRide/`.

**Ce que NTFS ne garde pas.** Les droits Linux (fichier exécutable ou non) et les liens symboliques n'existent pas sous Windows : la copie n'en contient pas. Ils sont notés dans `manifeste.json`, dans chaque copie datée, et la remise par « Réinstaller OpenRide » les refait. Une copie de fichiers à la main depuis le disque donne donc des fichiers ordinaires sans lien. Sur le disque, `Reinstaller-OpenRide` n'est pas forcément exécutable : lancez-le avec `python3` (chapitre 5). Certains noms de fichiers valides sous Linux ne s'ouvrent pas sous Windows (caractères `< > : " \ | ? *`, noms réservés comme `CON` ou `NUL`, point ou espace final, deux noms qui ne diffèrent que par les majuscules, chemin de plus de 260 caractères). Ils sont copiés quand même et se remettent sans problème sous Linux ; leur nombre est dit à la fin de la sauvegarde et dans `derniere-sauvegarde.txt`, la liste est dans `manifeste.json`.

**Conseil :** deux disques en alternance, dont un rangé hors de la pièce du PC. Le programme reconnaît les deux.

## 5. Après un crash : réinstaller

Le programme **Réinstaller OpenRide** est rangé à trois endroits, pour rester utilisable même si le PC a tout perdu :

1. sur le PC : icône **OpenRide – Réinstaller** (fichier `~/OpenRide/Outils/Reinstaller-OpenRide`) ;
2. à la racine du disque externe : `OpenRide/Reinstaller-OpenRide`, recopié à chaque grosse sauvegarde ;
3. sur GitHub : joint à chaque version publiée (chapitre 2, étapes 1 et 2).

Le LISEZMOI joint à une version GitHub est celui du jour de sa publication. Pour le remplacer par un LISEZMOI corrigé après coup : onglet **Actions** du dépôt, « Réinstaller OpenRide joint aux versions », **Run workflow**, avec l'étiquette de la version (par exemple `v6.0.1`) et `main` dans « LISEZMOI depuis ».

**Pas à pas :**

1. Fermez le jeu. Lancez le programme (icône, ou clic droit puis **Exécuter comme un programme** sur le disque externe).
2. Choisissez la source :
   - **Tout remettre depuis le disque externe** : le jeu et toutes les données, sans réseau. C'est le bon choix après un vrai crash du PC.
   - **Jeu de base depuis GitHub** : la version choisie, avec ses démos et ses packs. Vos profils sont gardés s'ils sont encore sur le PC, sinon remis depuis les sauvegardes rapides du PC, sinon un profil neuf est créé.
   - **Une version déjà installée, depuis l'archive gardée sur ce PC** : sans réseau.
   - **Réparer sur place** : le jeu présent est gardé ; seuls les dépendances et la vérification sont refaites.
3. Choisissez la version : la plus récente par défaut, une plus ancienne pour revenir en arrière.
4. Depuis le disque externe, répondez **Oui, tout remettre** pour remettre aussi les données de la dernière sauvegarde.
5. Attendez le bilan. « Tout est bon, vous pouvez rouler » : lancez le jeu depuis son icône.

**Rien n'est effacé :** l'ancien dossier du jeu est gardé à côté (`~/Games/lolo_python.avant-reinstallation-<date>`) et les données remplacées sont rangées dans `~/OpenRide/Sauvegardes/avant-reinstallation-<date>/`. Quand tout marche, vous pouvez les supprimer vous-même. `~/OpenRide/Cache/monde` n'est jamais remplacé : il est remis seulement s'il manque.

Le bilan dit aussi si le **rappel de la ligue** (notification le samedi à 18 h et le dimanche à midi) est en place : l'installation le remet à chaque fois. S'il manque (PC sans systemd utilisateur), le jeu marche quand même ; pour le remettre : `scripts/install-rappel-ligue.sh`, depuis le dossier du jeu.

**Si le bilan signale un problème :** relancez le programme et choisissez **Réparer sur place** ; si cela ne suffit pas, réinstallez la version précédente. Le journal détaillé est dans `~/OpenRide/Journaux/reinstallation-<date>.log`.

**Si le programme lui-même ne démarre pas :** ouvrez un terminal et tapez `python3 ` suivi du chemin du fichier, par exemple `python3 /media/$USER/<nom du disque>/OpenRide/Reinstaller-OpenRide`. Les questions s'affichent alors dans le terminal. S'il dit que `python3` n'existe pas : `sudo apt install python3`. Si les fenêtres ne s'affichent pas : `sudo apt install zenity`.

## 6. Restaurer seulement un profil

**Depuis le jeu (le plus simple) :** **Profil**, **Gérer** sur le profil en cours, **Restaurer une sauvegarde**, puis choisissez la copie : copies du profil (de la semaine, avant une mise à jour…) et les 5 dernières sauvegardes rapides du PC (« Sauvegarde rapide »). Votre profil actuel est copié avant, rien n'est perdu.

**Depuis une sauvegarde rapide :** fermez le jeu. Dans `~/OpenRide/Sauvegardes/rapides/`, ouvrez le dossier à la bonne date, puis `Profils/`. Renommez votre profil actuel dans `~/OpenRide/Profils/` (par exemple `cycliste-1.ancien`), puis copiez le dossier du profil de la sauvegarde à sa place.

**Depuis le disque externe :** même chose avec `OpenRide/Donnees/<date>/Profils/<profil>/` sur le disque (`Donnees/derniere.txt` donne la date de la plus récente).

## 7. Outils de création de parcours

Les outils de création de parcours (compilateur, recettes, bancs, et l'icône « Construire les routes ») vivent dans le dossier du jeu, qui est une copie du dépôt GitHub : une réinstallation les remet avec le jeu, à la même version. Le pack local « Mes routes » est dans `~/OpenRide`, donc dans les sauvegardes.

**Carte OpenStreetMap locale (depuis la 6.0.1).** « Construire les routes » et `mes_routes.py creer` prennent la carte de chaque nouvelle route dans un extrait régional de Geofabrik, découpé autour de la route et servi sur le PC par un conteneur Docker le temps de la route (`scripts/osm_local/`) : Docker doit être installé et utilisable sans `sudo`. Les zones vont dans `~/OpenRide/Cache/osm_local/` (quelques dizaines de Mo chacune). Depuis le lot MR20, tout le compilateur fait de même : l'installation d'un pack (Contenus → Installer, fin de « Mettre à jour » et de « Réinstaller »), une route livrée dans un pack après la construction du paquet, la compilation d'une trace et les commandes directes (`route-precheck`, `route-pack-build`) prennent leur carte dans une zone locale servie par un second conteneur (`openride-osm-auto`, port 8643). Aucun serveur Overpass public n'est plus interrogé : overpass-api.de a banni nos requêtes le 12 décembre 2026. Sans Docker, la route reste à installer avec la raison écrite (« carte locale indisponible : Docker absent… »), sans faire échouer la mise à jour, et rien ne part vers un serveur public. État : `openride-compiler carte-locale`. Les zones pas servies depuis deux mois sont effacées. Une trace GPX importée ou compilée au lancement ne télécharge jamais d'extrait : sa couche biome prend une zone déjà prête, sinon se classe sans OpenStreetMap. Détail : `docs/PROCEDURE_NOUVELLES_ROUTES.md`.

**Envoi des captures de « Construire les routes ».** À la fin d'un passage, les rapports et les images sont archivés dans le passage (`~/OpenRide/MesRoutes/…/<passage>.tar.gz`), puis envoyés pour la revue des captures par la commande `MES_ROUTES_POUSSE` si elle est posée, sinon par `~/mesures-2026-11-01-auto/pousse_auto.sh`. Ce script est propre au PC : il n'est ni dans le dépôt ni dans la grosse sauvegarde, et aucune réinstallation ne le remet. Sans lui, le bilan du passage dit « archive prête, pas de commande de poussage » : les routes sont bien construites, seules les images n'arrivent pas à la revue. Il faut alors remettre ce script (ou poser `MES_ROUTES_POUSSE`), ou envoyer l'archive à la main.

Les skills `nouvelle-route` et `revue-captures` vivent dans votre compte Claude. Une copie de leurs fichiers est gardée à trois endroits : dans le dépôt GitHub (`Open_ride_linux/docs/skills/`), sur le PC (`~/OpenRide/Outils/skills/`) et sur le disque externe (`OpenRide/Outils/skills/`, refaite à chaque grosse sauvegarde). Ces deux copies sont prises dans le dépôt (la référence, mise à jour par les PR) ; après un changement d'une skill dans le dépôt, réimportez-la dans votre compte Claude. Si le compte les a perdus, réimportez-les dans Claude (**Réglages**, **Capacités**, **Skills**, puis importer le dossier de la skill).

**Faire faire le travail par une IA.** La fiche `docs/PROCEDURE_IA_REINSTALLATION.md` (copiée en `PROCEDURE_IA.md` sur le disque externe et dans `~/OpenRide/Outils/`) décrit pour un agent comme Claude Code chaque tâche de ce LISEZMOI, avec les commandes exactes, les vérifications et les interdits. Il suffit de lui dire : « Suis la fiche PROCEDURE_IA pour réinstaller OpenRide depuis le disque externe ».

## 8. Dépannage

**Le trainer ou le Click ne répondent pas.** Fermez les autres applications (Zwift, téléphone), puis icône **OpenRide – Libérer le trainer**. Vérifiez que le Bluetooth du PC est allumé. Diagnostic : `openride-ble-diag scan` (liste les appareils vus) ; plus de détails au chapitre 9 du guide d'utilisation.

**« carte locale indisponible : Docker absent » (routes à installer qui attendent).** Les routes à construire prennent leur carte OpenStreetMap dans un conteneur Docker (chapitre 7). Dans un terminal : `sudo apt install docker.io`, puis `sudo usermod -aG docker $USER`, puis fermez la session et rouvrez-la. `openride-compiler carte-locale` doit répondre « carte locale prête ». La première construction télécharge et compile l'image (quelques minutes, réseau nécessaire). Le désinstalleur ne retire pas cette image : `docker image ls openride-osm-local` la montre, `docker image rm` l'efface.

**Le jeu est lent ou saccade.** Passez la qualité graphique en basse (**Réglages › Graphisme**), puis redémarrez le PC. Le banc de performance des trois qualités se lance depuis le dossier du jeu : `python3 engine/tests/perf_reference.py run --qualite low,medium,high`.

**L'icône ne lance rien.** Relancez **OpenRide – Réinstaller** et choisissez **Réparer sur place**. En secours, dans un terminal : `~/.local/bin/openride`.

**Messages courants de « Réinstaller OpenRide » :**

| Message | Sens et quoi faire |
| --- | --- |
| « Python 3.14 n'est pas installé » | installez `python3.14` et `python3.14-venv`, puis relancez |
| « pas de réseau » | branchez le disque externe ou connectez le PC à Internet |
| « OpenRide est ouvert » | fermez le jeu, puis « Réessayer » |
| « Ce disque est formaté en … » | le disque est en FAT ou exFAT, pas en NTFS ni ext4 : chapitre 4 |
| « la copie du jeu manque » | vos données sont sauvegardées, mais pas le jeu lui-même (dépôt du PC incomplet, sans Internet) : connectez le PC à Internet et relancez la sauvegarde |
| « pas assez de place sur le disque » | libérez de la place ou prenez un disque plus grand |
| « le disque externe a refusé l'écriture » | disque plein, débranché ou abîmé : rien n'est perdu sur le PC, rebranchez et relancez |
| « l'empreinte attendue » | un fichier téléchargé est abîmé : relancez plus tard |
| « Si le dépôt GitHub est devenu privé » | posez ou renouvelez le jeton en lecture seule (chapitre 3), ou choisissez le disque externe |

## 9. Versions figées

Chaque version du jeu fixe la version de Godot et celle de Python, dans le fichier `versions.toml` du jeu, et les bibliothèques Python à la version exacte, dans `requirements-figees.txt`. Après une installation, `~/OpenRide/.version.json` dit ce qui est installé (version du jeu, Godot, Python, date et source).

| Version du jeu | Godot | Python |
| --- | --- | --- |
| 6.0.3 | 4.7.2-stable (empreinte vérifiée) | 3.14 |
| 6.0.2 | 4.7.2-stable (empreinte vérifiée) | 3.14 |
| 6.0.1 | 4.7.2-stable (empreinte vérifiée) | 3.14 |
| 6.0.0 | 4.7.2-stable (empreinte vérifiée) | 3.14 |

Une version ancienne publiée avant ce fichier (2.0.0 et avant) s'installe avec ces mêmes versions de Godot et de Python.

## 10. Ce qu'il ne faut jamais faire

- Supprimer, déplacer ou modifier `~/OpenRide/Cache/monde` : des heures de calcul y sont rangées.
- Débrancher le disque externe pendant une sauvegarde : attendez le bilan, puis éjectez-le.
- Effacer la dernière copie datée du disque externe, ou une sauvegarde, sans en avoir une plus récente qui marche.
- Mettre des données personnelles dans le dépôt GitHub (nom, lieu du domicile, Wi-Fi, matériel, poids, FTP, fichiers FIT ou GPX réels).
- Reformater le disque de sauvegarde sans avoir une autre copie.

## 11. Crédits

- **OpenStreetMap** : données routières et cartographiques © contributeurs OpenStreetMap, licence Open Database License (ODbL 1.0), <https://www.openstreetmap.org/copyright>.
- **Copernicus GLO-30** (relief) : © DLR e.V. 2010-2014 et © Airbus Defence and Space GmbH 2014-2018, fourni dans le cadre du programme Copernicus de l'Union européenne.
- **FABDEM V1-2** (relief au sol nu) : université de Bristol, licence CC BY-NC-SA 4.0 (usage non commercial).
- **IGN RGE ALTI** (relief en France) : © IGN, licence ouverte Etalab 2.0.
- **ESA WorldCover 2021** (couches de biome) : © ESA WorldCover project 2021, licence CC BY 4.0.
- **Godot Engine** : licence MIT, <https://godotengine.org/license>.
