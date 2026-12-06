# Lot J9 – Installeur en un seul fichier

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Installation simple sur Linux : un seul fichier exécutable si possible, sinon une archive et une notice courte ; en tout dernier | Bash + Python | J4, O37 | Moyenne | Prêt (version 5.0, dernier lot du projet) |

Demande du propriétaire du 31 octobre 2026 : en fin de projet, prévoir un moyen simple d'installer le jeu sur Linux, idéalement un seul exécutable, et une notice si ce n'est pas un fichier unique. Le 5 novembre : les mondes demo (O37) passent avant. Cahier rédigé le 8 novembre (aucun n'existait).

## 1. Objectif

Installer OpenRide sur un PC Linux neuf sans cloner le dépôt ni taper plus d'une commande.

## 2. À lire

`scripts/install.sh` (lot N14 : venv, liens `openride` et `openride-core`, `config.toml`, Godot 4.7, entrées de bureau) ; `scripts/install-desktop.sh`, `scripts/update.sh`, `scripts/recette_install.py` ; `docs/lots/LOT_J4_paquetage_autonome.md` (ressources embarquées, prérequis) ; `docs/GUIDE_UTILISATION.md`.

## 3. Travail demandé

- **Étude courte** (une page, choix du propriétaire avant le code) : AppImage contenant Python, le core, le compilateur, l'engine exporté et Godot, contre archive `.tar.gz` plus `install.sh`. Critères : taille, mise à jour, droits Bluetooth (BlueZ, groupe), dépendances système.
- **Engine exporté** (modèle d'export Godot Linux) au lieu de Godot installé à part.
- **Paquet :** core et compilateur avec leurs ressources embarquées (J4) ; mondes demo d'O37 ; aucun fichier personnel (règle de confidentialité, invariant A8).
- **Premier lancement :** création de `~/OpenRide/` et des contenus de départ (O25), message d'aide si le Bluetooth manque.
- **Mise à jour** par le même fichier ; désinstallation documentée.
- **Notice** `docs/INSTALLATION.md` si le choix n'est pas un fichier unique.

## 4. Critères d'acceptation

1. `recette_install.py` vert sur une machine propre (conteneur ou utilisateur neuf).
2. Installation, appairage et une séance de 10 min sur le PC cible, lancées depuis l'icône, sans terminal.
3. Aucune donnée personnelle dans le paquet (`scripts/privacy`).
4. Répétition de réinstallation sur un dossier vierge réussie (§5.5).

## 5. Complément du 3 décembre 2026 : réinstaller le jeu après un crash

Demande du propriétaire du 3 décembre 2026 : pouvoir réinstaller OpenRide proprement si le jeu ou le PC plante, sans rien de compliqué à la main. Ce complément s'ajoute aux §3 et §4 ; il ne change pas l'ordre : J9 démarre après la fusion du plan C et la validation des routes (décision du 3 décembre), version 6.0.0 visée vers le 12-14 décembre. Rien n'est codé à ce stade.

### 5.1 Un seul programme « Réinstaller OpenRide »

- Un programme unique, **« Réinstaller OpenRide »**, lancé par une icône du bureau (et une entrée du menu des applications), **sans terminal**.
- **Où il se trouve** (validé par le propriétaire le 3 décembre 2026) : en **trois endroits**, pour rester utilisable même si le PC a tout perdu :
  1. sur le PC, avec l'icône du bureau et l'entrée du menu (`~/OpenRide/Outils/Reinstaller-OpenRide`) ;
  2. **à la racine du disque externe**, recopié à chaque grosse sauvegarde (double-clic depuis le gestionnaire de fichiers) ;
  3. **sur GitHub**, en téléchargement avec chaque version publiée (un seul fichier).
- Il demande d'abord **quelle version** installer : par défaut la **dernière version validée** ; au choix, une **version plus ancienne** de la liste (retour en arrière).
- Il enchaîne, en affichant chaque étape en mots :
  1. récupération de la version choisie ;
  2. installation des dépendances (Python, Godot, bibliothèques Python, droits Bluetooth) ;
  3. remise en place des profils depuis la dernière sauvegarde (§5.3) ;
  4. **vérification courte** (moins de 2 minutes) : le core démarre, l'engine s'ouvre, un profil se charge, le compilateur lit une route de démo ;
  5. **bilan écrit en mots** : « Tout est bon, vous pouvez rouler » ou, sinon, l'étape qui a échoué et quoi faire (jamais une couleur seule, jamais un code d'erreur seul).
- Un journal détaillé est gardé dans `~/OpenRide/Journaux/reinstallation-<date>.log` pour le dépannage.

### 5.2 Sources de la réinstallation

- **Deux façons de réinstaller** (formulées par le propriétaire le 3 décembre 2026) :
  - **jeu de base depuis GitHub** : la version choisie, avec les démos et les packs livrés (publiés avec la version), un profil neuf ou les sauvegardes rapides du PC ;
  - **l'ensemble depuis le disque externe** : le jeu et toutes les données (profils, routes, parcours, thèmes, biomes, paquet, caches), sans réseau.
- **Trois sources**, essayées dans cet ordre selon ce qui est disponible :
  1. le **dépôt GitHub** (étiquette de la version choisie) ;
  2. une **archive datée de chaque version installée**, gardée sur le PC (comme la copie de `main` 5dbd1b11 gardée pour revenir en arrière lors de la mise à jour du 30 novembre) : ce qui permet de réinstaller **sans réseau** ;
  3. le **dossier du jeu** déjà présent, s'il est intact (réparation sur place).
- Les **gros fichiers sont à part** de l'archive de code : cache du monde, routes générées, audio. Ils ont leur propre copie et ne sont retéléchargés ou recopiés que s'ils manquent ou sont abîmés (contrôle par empreinte).
- **Où sont les parcours aujourd'hui** (relevé du 3 décembre, `core/.../config.py` et `pack_bundle.py`) :
  - parcours compilés, démos comprises : `~/.local/share/openride/routes/<id>.world/`, **hors de `~/OpenRide`** ;
  - traces et fiches des packs (Cols célèbres, Tours célèbres, Routes du monde) : `~/OpenRide/GPX/<dossier du pack>/` ;
  - packs livrés construits sur le PC : `Open_ride_linux/paquet/packs/<pack>/`, **hors git** (un nouveau clonage ne les ramène pas) ;
  - recettes des packs : dans le dépôt (`route_packs/`) ; les démos sont regénérées par le compilateur au premier lancement.
- En conséquence : le dossier `paquet/` est copié dans l'archive datée de chaque version (§5.2), car il ne vient pas de GitHub ; `~/.local/share/openride/routes/` fait partie des gros fichiers à part (reconstructible depuis le paquet et les démos, donc non sauvegardé à chaque lancement) ; `~/OpenRide/GPX/` est sauvegardé avec les profils.
- **Ne jamais toucher `~/OpenRide/Cache/monde`** : ni suppression, ni écriture, ni recopie par-dessus, même en réinstallation complète.

### 5.3 Sauvegarde des profils

- **Automatique à chaque lancement du jeu** et **à chaque mise à jour** (avant de remplacer quoi que ce soit).
- Les **10 dernières sauvegardes** sont gardées ; la plus ancienne est effacée à la onzième.
- **Plus une grosse sauvegarde complète sur disque externe** (§5.7). **Pas de Google Drive** (décision du propriétaire du 3 décembre 2026, 21 h 40, qui remplace celle de 21 h 25).
- **Rien de privé dans le dépôt** : les sauvegardes restent sur le PC ou sur le disque externe, jamais dans Git, jamais dans une archive publiée, jamais dans un service en ligne (contrôle `scripts/privacy`).

### 5.4 Versions figées

- Chaque version installable fixe **la version du jeu** (étiquette git), **la version de Godot** (binaire précis, empreinte vérifiée) et **la version de Python** (ainsi que les bibliothèques Python, avec un fichier de versions verrouillées).
- Ces versions sont écrites dans un fichier de la version (par exemple `versions.toml`) et dans `~/OpenRide/.version.json` après installation, pour qu'une réinstallation de la même version donne **le même résultat** qu'à la première installation.

### 5.5 Répétition avant de déclarer J9 fini

Avant de déclarer J9 terminé, une **répétition de réinstallation sur un dossier vierge** (nouvel utilisateur Linux ou dossier vide, sans le dépôt ni `~/OpenRide`, sauf les profils sauvegardés).

**Critère d'acceptation de la répétition :**

1. lancée depuis l'icône, sans terminal, et terminée sans autre aide que le LISEZMOI (§5.8) ;
2. le bilan écrit dit « Tout est bon » ;
3. les profils remis sont identiques à la sauvegarde (même bilan de séances, même saison de ligue) ;
4. les versions du jeu, de Godot et de Python installées sont celles du fichier de versions ;
5. `~/OpenRide/Cache/monde` n'a pas été modifié (même empreinte avant et après) ;
6. une séance courte se lance ensuite depuis l'icône du jeu ;
7. une sauvegarde complète faite sur le disque externe est retrouvée et remise entièrement par « Réinstaller OpenRide » (profils, jeu, parcours, thèmes, paquet, caches) ;
8. la même répétition réussit aussi avec la version précédente (retour en arrière) et sans réseau depuis l'archive datée.

### 5.6 Outils de test, outils de création de routes et mise à jour (validé par le propriétaire le 3 décembre 2026)

- **Outils de test** (tests, scripts de recette, bancs de la CI) : hors du jeu installé, ils restent dans le dépôt GitHub (décision du 19 novembre). Seuls le **diagnostic Bluetooth** et le **banc perf low / medium / high** sont livrés avec le jeu, comme outils de dépannage.
- **Outils de création de routes** (icône « Construire les routes », skills `nouvelle-route` et `revue-captures`, prévus après la 6.0.0) : ils ont besoin du compilateur, de Godot et des bancs, donc du dépôt. « Réinstaller OpenRide » propose une case **« Remettre aussi les outils de développement »** qui reclone le dépôt à la même étiquette que le jeu et remet les icônes de ces outils. Le pack local « Mes routes » (`~/OpenRide/`) est sauvegardé avec les profils (§5.3) et remis à la réinstallation.
- **Mise à jour** : la mise à jour dans le jeu (J9c) remplace `scripts/update.sh` pour le jeu installé ; `update.sh` reste pour le dossier du dépôt (outils). La mise à jour sauvegarde d'abord les profils (§5.3) et garde l'archive datée de la version précédente (§5.2) pour revenir en arrière. Si une mise à jour échoue, « Réinstaller OpenRide » sert de secours.

### 5.7 Un seul dossier de données : `~/OpenRide` (décision du propriétaire du 3 décembre 2026)

Constat du 3 décembre : les données du jeu sont éparpillées (`~/OpenRide`, `~/.local/share/openride/routes`, `~/.cache/openride`, `paquet/` dans le dépôt), donc difficiles à sauvegarder. Décision : **tout regrouper sous `~/OpenRide`**, pendant J9.

**Décision du propriétaire du 3 décembre 2026, 21 h 39 : TOUT est sauvegardé**, pour ne jamais perdre les heures de construction (parcours, thèmes, biomes, routes, packs, caches).

| Dossier | Contenu | Sauvegardé ? |
| --- | --- | --- |
| `Profils/`, `GPX/`, `Workouts/`, `Plans/`, `Themes/`, `config.toml`, « Mes routes » | données du joueur, traces des packs, thèmes et biomes | **Oui** |
| `Parcours/` | parcours compilés, démos comprises (aujourd'hui `~/.local/share/openride/routes`) | **Oui** |
| `Paquet/` | packs livrés construits sur le PC (aujourd'hui `Open_ride_linux/paquet/`, hors git) | **Oui** |
| `Cache/` | caches du compilateur (aujourd'hui `~/.cache/openride`) et `Cache/monde` | **Oui**, en lecture seule : `Cache/monde` reste à sa place, n'est jamais modifié, et n'est remis à la réinstallation que s'il est absent (jamais d'écrasement) |
| `Sauvegardes/` | les sauvegardes elles-mêmes (lot SV1, déjà dans `main`), portées à 10 versions (§5.3) | — (c'est la destination) |
| `Logs/`, `Journaux/` | journaux | Non |

- **Dossier `Themes/` (jusqu'à 5 Go), décision du propriétaire du 4 décembre 2026 :** sauvegardé seulement par la grosse sauvegarde sur disque externe, jamais dans les 10 sauvegardes rapides du PC (place et durée du lancement).
- **Règle de sauvegarde unique :** copier **tout** `~/OpenRide`, sauf `Sauvegardes/`, `Logs/` et `Journaux/`. La liste d'exclusion est écrite à un seul endroit du code et affichée dans la notice.
- **Sauvegarde incrémentale** : chaque version ne recopie que les fichiers changés ; les autres sont des liens durs vers la version précédente (comme SV1). Dix versions ne coûtent donc guère plus qu'une.
- **Deux niveaux, aucun service en ligne** (décision du propriétaire du 3 décembre 2026, 21 h 40 : « une grosse sauvegarde sur disque externe, on oublie Google Drive ») :
  1. **Sauvegardes rapides sur le PC** : à chaque lancement et à chaque mise à jour, 10 versions, incrémentales (§5.3).
  2. **Grosse sauvegarde complète sur disque externe** : **profils + jeu + routes + tout le reste**, c'est-à-dire tout `~/OpenRide` (règle ci-dessus), plus le jeu installé et les archives datées de ses versions (§5.2). Lancée par un bouton « Sauvegarder tout sur le disque externe » (dans le jeu et dans « Réinstaller OpenRide »), et proposée avant chaque mise à jour quand le disque est branché. Le disque est choisi une fois ; incrémentale (seuls les fichiers changés sont recopiés) ; taille affichée avant ; bilan en mots à la fin (« Tout est sauvegardé » ou ce qui a échoué). Plusieurs versions datées gardées tant que le disque a de la place.
- **Contenu du disque externe** (proposé le 3 décembre 2026) : un seul dossier lisible à l'œil, sans format propriétaire (les fichiers restent des fichiers ordinaires, ouvrables sans le jeu) :

```
OpenRide/                          seul dossier du programme, à la racine du disque (créé s'il manque)
├── Reinstaller-OpenRide          le programme, à double-cliquer
├── LISEZMOI.txt                  le mode d'emploi complet (§5.8)
├── PROCEDURE_IA.md               la même tâche, écrite pour une IA (§5.9)
├── derniere-sauvegarde.txt       date, version du jeu, taille, « Tout est sauvegardé » ou ce qui a échoué
├── Outils/                       outils de création de parcours (§5.6)
│   ├── depot/                    copie du dépôt à l'étiquette du jeu : compilateur, recettes, bancs, icône « Construire les routes »
│   └── skills/                   copie des skills nouvelle-route et revue-captures (SKILL.md et fichiers joints)
├── Jeu/
│   ├── 6.0.0_2026-12-14/          le jeu de cette version (archive datée, §5.2) et ses versions figées (§5.4)
│   └── 6.0.1_2026-12-20/
└── Donnees/
    ├── 2026-12-14_21h00/          copie complète de ~/OpenRide à cette date
    ├── 2026-12-20_08h30/          les fichiers inchangés ne prennent pas de place en plus (liens durs)
    ├── 2026-12-20_08h30/manifeste.json   liens symboliques et droits Linux (NTFS ne les garde pas)
    └── derniere.txt               « 2026-12-20_08h30 »
```

  **Skills et outils de parcours :** les skills `nouvelle-route` et `revue-captures` vivent dans le compte Claude du propriétaire, pas dans le dépôt. Pour ne pas les perdre : (a) une copie de leurs fichiers est versée dans le dépôt (`docs/skills/`, avec la fiche de procédure prévue au chantier A8 des routes automatiques), donc gardée par GitHub ; (b) une copie va dans `Outils/skills/` à chaque grosse sauvegarde. Le pack local « Mes routes » est dans `~/OpenRide`, donc dans `Donnees/`. « Réinstaller OpenRide » remet `Outils/depot/` quand la case « Remettre aussi les outils de développement » est cochée (§5.6), et rappelle en mots comment réimporter les skills dans Claude si le compte les a perdus.

  Dans chaque copie de `Donnees/` on retrouve exactement les dossiers de `~/OpenRide` (`Profils/`, `GPX/`, `Parcours/`, `Themes/`, `Paquet/`, `Cache/`…). Les plus anciennes copies datées sont effacées seulement quand le disque manque de place, jamais la dernière ; le programme le dit avant.
- **Format du disque externe** : ~~ext4~~ **NTFS** (décision du propriétaire du 6 décembre 2026 : lisible sous Linux et sous Windows ; il le formate lui-même), ext4 toujours accepté. Liens durs essayés pour de vrai sur le disque à chaque sauvegarde ; droits Linux et liens symboliques gardés dans `manifeste.json` de chaque copie et refaits à la remise ; noms illisibles sous Windows (caractères interdits, noms réservés, casse, longueur) copiés quand même et dits. FAT et exFAT refusés, avec l'explication en mots (sans jamais reformater). **Le disque sert aussi à autre chose** (même jour) : tout est dans le dossier `OpenRide/` de sa racine, créé s'il manque ; rien n'est lu, écrit ni effacé en dehors. Conseillé : deux disques en alternance, dont un rangé hors de la pièce du PC.
- `Cache/monde` est copié **en lecture seule** : jamais modifié, jamais déplacé ; remis seulement s'il est absent.
- « Réinstaller OpenRide » sait tout remettre depuis le disque externe, **sans réseau** (le jeu, ses dépendances figées et toutes les données).
- Inventaire des tailles réelles sur le PC (lecture seule) au début de J9, montré au propriétaire, pour choisir un disque assez grand.
- Les recettes de parcours, de thèmes et de biomes qui sont dans le dépôt sont déjà gardées par GitHub.
- **Déménagement automatique, une seule fois**, au premier lancement de la version J9 : sauvegarde des profils d'abord (§5.3), puis déplacement (même disque, donc rapide), contrôle « même nombre de fichiers et même taille avant et après », message en mots. Si quelque chose échoue, rien n'est supprimé de l'ancien emplacement et le jeu le dit.
- Tous les chemins passent par un seul module (`install_paths.py`, prévu par J9a) ; un test vérifie qu'aucun autre fichier du code n'écrit hors de `~/OpenRide`.
- Ajout au critère d'acceptation (§5.5) : après la répétition, plus rien du jeu dans `~/.local/share/openride` ni `~/.cache/openride`, et une sauvegarde faite par la règle unique remet tout, parcours compilés, paquet, thèmes et caches compris, sans rien reconstruire.

### 5.8 Un LISEZMOI complet (demande du propriétaire du 3 décembre 2026)

Un seul mode d'emploi **complet**, en français, en phrases simples, qui explique tout sans avoir besoin d'autre document. Il existe en trois copies identiques : `docs/INSTALLATION.md` dans le dépôt (donc sur GitHub), `LISEZMOI.txt` à la racine du disque externe, et la page « Aide » du jeu. Il est mis à jour à chaque version (contrôle dans la CI : la version écrite dans le LISEZMOI est celle du jeu).

Chapitres obligatoires :

1. **Ce qui est où** : le dossier `~/OpenRide` et chacun de ses sous-dossiers, le disque externe (`OpenRide/` et chacun de ses dossiers), GitHub ; ce qui est sauvegardé et ce qui ne l'est pas (journaux).
2. **Installer le jeu pour la première fois.**
3. **Mettre à jour** : dans le jeu ; revenir à une version précédente.
4. **Sauvegarder** : sauvegardes rapides automatiques sur le PC ; grosse sauvegarde sur disque externe (choisir le disque, lancer, lire le bilan, place disque).
5. **Après un crash : réinstaller** pas à pas, avec les deux façons (jeu de base depuis GitHub, ensemble depuis le disque externe), où trouver « Réinstaller OpenRide » (PC, disque externe, GitHub) et quoi faire si le programme lui-même ne démarre pas.
6. **Restaurer seulement un profil** depuis une sauvegarde rapide ou depuis le disque externe.
7. **Outils de création de parcours** : remettre les outils de développement, réimporter les skills `nouvelle-route` et `revue-captures` dans Claude, retrouver le pack « Mes routes ».
8. **Dépannage** : Bluetooth et trainer, banc perf, secours si l'icône ne marche pas, messages d'erreur courants et leur sens.
9. **Versions figées** : quelle version du jeu, de Godot et de Python va avec quoi.
10. **Ce qu'il ne faut jamais faire** : supprimer ou modifier `~/OpenRide/Cache/monde`, débrancher le disque pendant une sauvegarde, mettre des données personnelles dans le dépôt.
11. **Crédits** (OSM, Copernicus, WorldCover…).

Critère d'acceptation ajouté au §5.5 : la répétition de réinstallation se fait **en suivant seulement le LISEZMOI**, sans autre aide.

### 5.9 Une fiche pour faire la tâche avec une IA (demande du propriétaire du 3 décembre 2026)

Un fichier `docs/PROCEDURE_IA_REINSTALLATION.md` (copié aussi en `PROCEDURE_IA.md` à la racine du disque externe), écrit pour qu'une IA (Claude Code, Antigravity ou autre agent) puisse **sauvegarder, réinstaller ou réparer** OpenRide à la place du propriétaire, ou l'aider pas à pas. Il est cité dans `AGENTS.md` et `CLAUDE.md` du dépôt pour que l'agent le trouve seul.

Contenu obligatoire :

- **But et contexte** en 5 lignes : un seul PC Linux, un seul joueur, ce qui est où (renvoi au chapitre 1 du LISEZMOI).
- **Tâches**, chacune avec ses étapes numérotées, les commandes exactes, le résultat attendu de chaque étape et comment le vérifier : faire la grosse sauvegarde ; réinstaller le jeu de base depuis GitHub ; tout réinstaller depuis le disque externe ; revenir à une version précédente ; restaurer un seul profil ; remettre les outils de développement et les skills.
- **Contrôle final** : la vérification courte de « Réinstaller OpenRide » et son bilan en mots ; ce que l'IA doit dire au propriétaire à la fin.
- **Interdits, écrits en tête du fichier** : ne jamais modifier, déplacer ni effacer `~/OpenRide/Cache/monde` ; ne jamais effacer une sauvegarde sans accord écrit du propriétaire ; ne jamais envoyer de données du joueur en ligne ni dans le dépôt (nom, lieu du domicile, Wi-Fi, matériel, poids, FTP, fichiers FIT/GPX réels) ; ne rien supprimer avant que la sauvegarde soit vérifiée ; s'arrêter et demander en cas de doute.
- **Cas d'échec** courants et quoi faire (disque plein, disque absent, pas de réseau, Godot ou Python à la mauvaise version, Bluetooth).

Critère d'acceptation ajouté : une IA à qui on ne donne **que ce fichier** réussit la répétition du §5.5 sur un dossier vierge (essai en cloud pour la partie GitHub, sur le PC pour la partie disque externe).

### 5.10 Découpage en lots (validé par le propriétaire le 3 décembre 2026, 21 h 49, « lance les lots »)

Chaque lot = une PR à part, sans fusion sans go du propriétaire ; aucun banc PC hors de la file.

**Temps 1, pour la 6.0.0 (visée 12-14 décembre)**

| Lot | Contenu | Dépend de |
| --- | --- | --- |
| **J9-R1** | Programme « Réinstaller OpenRide » (§5.1, §5.2) : choix de la source (GitHub ou disque externe) et de la version, dépendances, vérification courte, bilan en mots, journal ; fichier de versions figées `versions.toml` (§5.4) ; icône et entrée de menu | — |
| **J9-R2** | Sauvegardes (§5.3, §5.7) : sauvegardes rapides portées à 10 versions (extension de SV1) ; grosse sauvegarde sur disque externe (`OpenRide/`, incrémentale, contrôle ext4, taille avant, bilan, `LISEZMOI.txt` et programme recopiés) ; bouton dans le jeu ; proposition avant mise à jour. Lit les emplacements actuels (pas de déménagement) | — |
| **J9-R3** | LISEZMOI complet (§5.8) en trois copies ; recette de la répétition sur dossier vierge (§5.5) : partie GitHub en cloud, partie disque externe sur le PC (file des bancs) | R1, R2 |

**Temps 2, juste après la 6.0.0**

| Lot | Contenu | Dépend de |
| --- | --- | --- |
| **J9-R4** | Dossier unique `~/OpenRide` (§5.7) : module de chemins unique, déménagement automatique une fois, contrôle avant = après ; jamais `Cache/monde` | R2, et une grosse sauvegarde vérifiée sur le PC ; pas une semaine de manche |
| **J9-R5** | Fiche IA (§5.9), copie des skills dans `docs/skills/`, dossier `Outils/` sur le disque externe, case « outils de développement » (§5.6) | R1, R2 |

## 6. Fichiers touchés

`scripts/`, fichier d'export de l'engine, `docs/INSTALLATION.md`, `docs/GUIDE_UTILISATION.md`, `README.md`.
