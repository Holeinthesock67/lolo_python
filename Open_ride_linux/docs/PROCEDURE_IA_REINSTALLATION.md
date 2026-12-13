# OpenRide – procédure pour une IA : sauvegarder, réinstaller, réparer

Fiche écrite pour un agent (Claude Code, Antigravity ou autre) qui sauvegarde, réinstalle ou répare OpenRide à la place du propriétaire, ou l'aide pas à pas (lot J9-R5, cahier `docs/lots/LOT_J9_installeur_fichier_unique.md` §5.9). Elle est copiée en `PROCEDURE_IA.md` dans le dossier `OpenRide/` de la racine du disque externe à chaque grosse sauvegarde. Le mode d'emploi pour un humain est `docs/INSTALLATION.md` (le LISEZMOI) : cette fiche y renvoie au lieu de le répéter.

## 0. Interdits (à relire avant chaque commande)

1. **Ne jamais modifier, déplacer, renommer ni effacer `~/OpenRide/Cache/monde`**, même pour « faire de la place », même en réinstallation complète. Il n'est remis que s'il est absent.
2. **Ne jamais effacer une sauvegarde** (`~/OpenRide/Sauvegardes/…`, `OpenRide/Donnees/…`, `OpenRide/Jeu/…` sur le disque) sans un accord écrit du propriétaire pour cette sauvegarde-là. Jamais la dernière copie datée.
7. **Sur le disque externe, ne rien lire, écrire ni effacer hors du dossier `OpenRide/`** de sa racine : le disque sert aussi à autre chose. Ne jamais le formater (c'est au propriétaire de le faire).
3. **Ne rien supprimer avant que la sauvegarde soit vérifiée** (bilan « Tout est sauvegardé » ou « Tout est bon »).
4. **Ne jamais envoyer de données du joueur en ligne ni dans le dépôt** : nom, lieu du domicile, Wi-Fi, adresses ou noms d'appareils Bluetooth, matériel réel, poids, FTP, fichiers FIT, GPX ou TCX réels. Pas de service en ligne (ni Drive, ni Strava…).
5. **Ne rien faire pendant une séance** ni pendant une manche de la ligue : demander d'abord si le jeu est fermé.
6. **En cas de doute, s'arrêter et demander.** Dire ce qui a été fait, ce qui ne l'a pas été, et pourquoi.

## 1. But et contexte

- Un seul PC Linux (Ubuntu), un seul joueur ; le jeu tourne avec Python 3.14 et Godot 4.7.2 (`versions.toml`).
- Le jeu est un clone du dépôt `Holeinthesock67/lolo_python` dans `~/Games/lolo_python/` ; le projet est le sous-dossier `Open_ride_linux/`.
- **Toutes les données sont dans `~/OpenRide/`** (dossier unique, lot J9-R4) : `Profils/`, `GPX/`, `Workouts/`, `Plans/`, `Themes/`, `Parcours/` (parcours compilés), `Paquet/` (packs livrés), `Cache/compilateur/` et `Cache/monde/`, `Outils/` (programme « Réinstaller OpenRide », LISEZMOI, skills), `Sauvegardes/`, `Logs/`, `Journaux/`. Détail : chapitre 1 du LISEZMOI.
- Les anciens emplacements `~/.local/share/openride/routes`, `~/.cache/openride` et `Open_ride_linux/paquet` ne sont plus que des **liens** vers `~/OpenRide` après le déménagement automatique du premier lancement (marque `~/OpenRide/.dossier_unique.json`). Ne pas les « réparer » en vrais dossiers.
- Un seul programme fait tout : **`Reinstaller-OpenRide`** (Python, bibliothèque standard), à trois endroits : `~/OpenRide/Outils/Reinstaller-OpenRide`, `OpenRide/Reinstaller-OpenRide` sur le disque externe, et en pièce jointe de chaque version sur GitHub.

Dans les commandes ci-dessous, `R` désigne le programme : `R=~/OpenRide/Outils/Reinstaller-OpenRide` (ou celui du disque externe si le PC a tout perdu). Sans écran graphique, ajouter `OPENRIDE_NO_GUI=1` : les questions passent dans le terminal. Le journal détaillé de chaque opération est dans `~/OpenRide/Journaux/`.

## 2. Tâches

### 2.1 Faire la grosse sauvegarde sur le disque externe

1. Vérifier que le disque est branché et monté : `findmnt -rno TARGET,FSTYPE | grep -E '^/(media|run/media|mnt)/'`. Attendu : une ligne en `ntfs3` (NTFS, pilote du noyau), `fuseblk` (NTFS par ntfs-3g : `lsblk -no FSTYPE <périphérique>` doit dire `ntfs`) ou `ext4`. S'il est en `exfat` ou `vfat` : s'arrêter, le dire au propriétaire (le reformater efface tout, c'est à lui de décider ; marche à suivre au chapitre 4 du LISEZMOI).
2. Vérifier que le jeu est fermé : `pgrep -af 'openride|Godot'`. Attendu : rien. Sinon demander au propriétaire de le fermer.
3. Lancer : `python3 "$R" --sauvegarder`. Le programme affiche la taille, ce qui est à recopier et la place libre, puis demande de lancer. S'il propose d'effacer d'anciennes copies : **répondre non** sans l'accord écrit du propriétaire.
4. Vérifier : `cat /media/*/*/OpenRide/derniere-sauvegarde.txt` (ou le point de montage trouvé à l'étape 1). Attendu : la date du jour et « Tout est sauvegardé » (une phrase sur des noms illisibles sous Windows n'est pas un échec). `cat OpenRide/Donnees/derniere.txt` donne la copie la plus récente ; `ls OpenRide/Donnees/<cette copie>/` montre `Profils/`, `Parcours/`, `Paquet/`, `Cache/`… et `manifeste.json` (liens symboliques et droits Linux, que NTFS ne garde pas), et `OpenRide/Outils/skills/` les skills.

### 2.2 Réinstaller le jeu de base depuis GitHub

1. Réseau : `curl -sI https://github.com | head -1`. Attendu : une réponse `HTTP`. Sinon passer au 2.3 (disque) ou au 2.4 (archive du PC).
2. Si `R` n'existe plus sur le PC : télécharger `Reinstaller-OpenRide` depuis la dernière version de <https://github.com/Holeinthesock67/lolo_python/releases>, le rendre exécutable (`chmod +x`).
3. Lancer `python3 "$R"`, choisir **Jeu de base depuis GitHub**, puis la version par défaut (dernière version validée).
4. Attendre le bilan : « Tout est bon, vous pouvez rouler ». Sinon noter l'étape en échec et la cause écrite, lire la fin du journal `ls -t ~/OpenRide/Journaux/reinstallation-*.log | head -1 | xargs tail -40`.
5. Vérifier : `cat ~/OpenRide/.version.json` (versions du jeu, de Godot et de Python égales à celles de `versions.toml`).

### 2.3 Tout réinstaller depuis le disque externe (sans réseau)

1. Brancher le disque, vérifier comme au 2.1 étape 1, puis `cat OpenRide/derniere-sauvegarde.txt` : dire au propriétaire la date de la dernière sauvegarde **avant** de remettre quoi que ce soit.
2. Lancer le programme du disque : `python3 /chemin/du/disque/OpenRide/Reinstaller-OpenRide` (toujours avec `python3` : sur NTFS le fichier n'est pas exécutable), choisir **Tout remettre depuis le disque externe**, la version voulue, puis **Oui, tout remettre**.
3. Ce qui était sur le PC est mis de côté dans `~/OpenRide/Sauvegardes/avant-reinstallation-<date>/` (rien n'est effacé) ; `Cache/` n'est complété que par les fichiers absents ; les anciens emplacements redeviennent des liens vers `~/OpenRide` ; les liens symboliques et les droits notés dans `manifeste.json` sont refaits. Ne jamais copier les données du disque à la main à la place : on perdrait ces liens et ces droits.
4. Attendu : « Tout est bon, vous pouvez rouler » et aucun écart signalé entre la copie et le PC.

### 2.4 Revenir à une version précédente

1. `python3 "$R"`, choisir la source (GitHub, disque externe ou **archive gardée sur ce PC**, sans réseau), puis une version plus ancienne dans la liste.
2. Les profils restent en place ; le dossier du jeu remplacé est gardé à côté (`~/Games/lolo_python.avant-reinstallation-<date>`).
3. Une version d'avant le dossier unique lit ses données par les liens des anciens emplacements : ne pas les supprimer.

### 2.5 Restaurer un seul profil

- Le plus sûr : dans le jeu, **Profil › Gérer › Restaurer une sauvegarde** (le profil actuel est copié avant).
- Sans le jeu : `openride-core profil sauvegardes` liste les copies du profil en cours ; `openride-core profil restaurer COPIE` en remet une (depuis `Open_ride_linux/core` avec son environnement Python). Pour une sauvegarde rapide ou du disque : chapitre 6 du LISEZMOI (renommer le profil actuel, jamais l'effacer, puis copier).

### 2.6 Remettre les outils de développement et les skills

1. Les outils (compilateur, recettes, bancs) sont dans le dossier du jeu, qui est le dépôt : rien à faire après une réinstallation. Pour l'historique complet (travail sur une branche) : `git -C ~/Games/lolo_python fetch --unshallow` (réseau).
2. Les skills `nouvelle-route` et `revue-captures` : copies dans le dépôt (`Open_ride_linux/docs/skills/`), dans `~/OpenRide/Outils/skills/` et sur le disque externe (`OpenRide/Outils/skills/`). Si le compte Claude du propriétaire les a perdues, lui dire de les réimporter (Claude, **Réglages › Capacités › Skills**, importer le dossier de la skill) ; une IA ne les importe pas seule dans son compte.
3. Carte OpenStreetMap locale (lots MR18 et MR20) : « Construire les routes » et les routes livrées absentes du paquet demandent Docker utilisable sans `sudo` ; ni la réinstallation ni `install.sh` ne l'installent (ils le disent). Vérifier : `openride-compiler carte-locale` répond « carte locale prête ». Sinon, voir le tableau du chapitre 4. Envoi des captures d'un passage : `~/mesures-2026-11-01-auto/pousse_auto.sh` (ou la commande `MES_ROUTES_POUSSE`), propre au PC, hors dépôt et hors sauvegarde ; s'il manque après une réinstallation, le bilan du passage dit « archive prête, pas de commande de poussage » : le signaler au propriétaire, ne pas l'inventer. Rappel de la ligue : remis par `install.sh` (ligne « Rappel de la ligue » du bilan) ; sinon `scripts/install-rappel-ligue.sh`. Jamais de repli vers un serveur Overpass public (bannissement du 12/12) : ne pas poser `OPENRIDE_OSM_LOCAL=0`.

## 3. Contrôle final

1. `python3 "$R" --verifier` : vérification courte (moins de 2 minutes : le core démarre, le compilateur lit une route de démo, l'engine s'ouvre, un profil se charge). Attendu : « Tout est bon, vous pouvez rouler ».
2. `Cache/monde` intact : comparer avant et après l'opération `find ~/OpenRide/Cache/monde -type f -printf '%P %s %T@\n' | sort | sha256sum` (relevé **avant** toute opération).
3. Dire au propriétaire, en phrases simples : ce qui a été fait ; la version installée (`~/OpenRide/.version.json`) ; la date de la sauvegarde utilisée ; ce qui a été mis de côté et où (il pourra l'effacer lui-même quand tout marche) ; ce qui n'a pas marché, s'il y en a.

## 4. Cas d'échec courants

| Situation | Ce que dit le programme | Quoi faire |
| --- | --- | --- |
| Disque du PC plein | « disque du PC plein ? » | `df -h ~` ; proposer au propriétaire quoi libérer (jamais `Cache/monde`, jamais une sauvegarde sans accord) |
| Disque externe absent ou non reconnu | aucune source « disque » proposée | vérifier le montage (`findmnt`), le format (NTFS ou ext4, pas FAT ni exFAT), le dossier `OpenRide/` à sa racine |
| Disque externe plein | propose d'effacer les plus anciennes copies | répondre non et demander l'accord écrit du propriétaire |
| Pas de réseau | « GitHub est injoignable » | source disque externe ou archive du PC |
| Mauvaise version de Python | message sur `python3.14` | `sudo apt install python3.14 python3.14-venv` (demander au propriétaire, mot de passe) |
| Mauvaise version de Godot | empreinte refusée | relancer : le programme retélécharge le binaire figé de `versions.toml` ou le prend dans l'archive |
| Docker absent ou refusé (routes à construire en attente) | « carte locale indisponible : Docker absent… » ou « Docker inutilisable » | demander au propriétaire `sudo apt install docker.io` puis `sudo usermod -aG docker $USER` et une nouvelle session (mot de passe) ; puis `openride-compiler carte-locale` |
| Bluetooth : trainer ou Click introuvable | (dans le jeu) | `openride-ble-diag scan` ; chapitre 8 du LISEZMOI ; ne jamais coller de nom ni d'adresse d'appareil dans le dépôt |
| Regroupement dans `~/OpenRide` incomplet au premier lancement | fenêtre « n'est pas complet. Rien n'a été effacé » | lire `~/OpenRide/Logs/` (lignes `openride :`) ; le jeu marche avec les anciens emplacements ; ne rien déplacer à la main, relancer le jeu une fois la cause levée |
