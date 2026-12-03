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
- Il demande d'abord **quelle version** installer : par défaut la **dernière version validée** ; au choix, une **version plus ancienne** de la liste (retour en arrière).
- Il enchaîne, en affichant chaque étape en mots :
  1. récupération de la version choisie ;
  2. installation des dépendances (Python, Godot, bibliothèques Python, droits Bluetooth) ;
  3. remise en place des profils depuis la dernière sauvegarde (§5.3) ;
  4. **vérification courte** (moins de 2 minutes) : le core démarre, l'engine s'ouvre, un profil se charge, le compilateur lit une route de démo ;
  5. **bilan écrit en mots** : « Tout est bon, vous pouvez rouler » ou, sinon, l'étape qui a échoué et quoi faire (jamais une couleur seule, jamais un code d'erreur seul).
- Un journal détaillé est gardé dans `~/OpenRide/Journaux/reinstallation-<date>.log` pour le dépannage.

### 5.2 Sources de la réinstallation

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
- **Plus une copie hors du PC, sur Google Drive, faite à la demande** (voir aussi les deux niveaux et la règle des données privées au §5.7) (décision du propriétaire du 3 décembre 2026) : un bouton « Copier mes profils sur Google Drive » dans le jeu (et une case dans « Réinstaller OpenRide » pour récupérer la dernière copie Drive si le PC n'a plus de sauvegarde locale). Aucune copie automatique vers Drive. La copie envoie la dernière sauvegarde locale sous forme d'un fichier daté, dans un dossier Drive dédié (par exemple `OpenRide/Sauvegardes profils`) ; le jeu dit en mots si l'envoi a réussi ou échoué.
- L'accès à Google Drive passe par le compte du propriétaire, autorisé une seule fois ; **aucun identifiant ni jeton dans le dépôt**.
- **Rien de privé dans le dépôt** : les sauvegardes restent sur le PC ou sur Google Drive, jamais dans Git, jamais dans une archive publiée (contrôle `scripts/privacy`).

### 5.4 Versions figées

- Chaque version installable fixe **la version du jeu** (étiquette git), **la version de Godot** (binaire précis, empreinte vérifiée) et **la version de Python** (ainsi que les bibliothèques Python, avec un fichier de versions verrouillées).
- Ces versions sont écrites dans un fichier de la version (par exemple `versions.toml`) et dans `~/OpenRide/.version.json` après installation, pour qu'une réinstallation de la même version donne **le même résultat** qu'à la première installation.

### 5.5 Répétition avant de déclarer J9 fini

Avant de déclarer J9 terminé, une **répétition de réinstallation sur un dossier vierge** (nouvel utilisateur Linux ou dossier vide, sans le dépôt ni `~/OpenRide`, sauf les profils sauvegardés).

**Critère d'acceptation de la répétition :**

1. lancée depuis l'icône, sans terminal, et terminée sans aide ;
2. le bilan écrit dit « Tout est bon » ;
3. les profils remis sont identiques à la sauvegarde (même bilan de séances, même saison de ligue) ;
4. les versions du jeu, de Godot et de Python installées sont celles du fichier de versions ;
5. `~/OpenRide/Cache/monde` n'a pas été modifié (même empreinte avant et après) ;
6. une séance courte se lance ensuite depuis l'icône du jeu ;
7. une copie de profils envoyée sur Google Drive à la demande est retrouvée et remise par « Réinstaller OpenRide » ;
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

- **Règle de sauvegarde unique :** copier **tout** `~/OpenRide`, sauf `Sauvegardes/`, `Logs/` et `Journaux/`. La liste d'exclusion est écrite à un seul endroit du code et affichée dans la notice.
- **Sauvegarde incrémentale** : chaque version ne recopie que les fichiers changés ; les autres sont des liens durs vers la version précédente (comme SV1). Dix versions ne coûtent donc guère plus qu'une.
- **Deux niveaux de sauvegarde :**
  1. **Sauvegarde complète locale** : tout `~/OpenRide` (règle ci-dessus), sur un **disque externe ou un second disque** choisi une fois par le propriétaire, pour les gros volumes ; incrémentale, 10 versions. Une copie sur le même disque que le jeu reste possible pour les 10 versions rapides, mais elle ne protège pas d'une panne du disque.
  2. **Copie Google Drive, à la demande** : les éléments qui tiennent dans la place libre du Drive (15 Go en compte gratuit), en commençant par les données du joueur, les thèmes, « Mes routes » et le paquet. Seul ce qui a changé est renvoyé ; **la taille est affichée avant l'envoi**, et le jeu dit en mots ce qui ne tient pas (cela reste sur la sauvegarde complète locale).
- **Données privées et Drive :** `Cache/monde` (zone autour du domicile) et les profils (poids, FTP, séances, fichiers FIT) ne partent **jamais** sur Drive sans un **accord explicite du propriétaire, demandé à chaque envoi** qui les contient (case non cochée par défaut, liste écrite des éléments privés). Sans accord, ils restent sur la sauvegarde complète locale. `Cache/monde` est copié **en lecture seule** : jamais modifié, jamais déplacé.
- Inventaire des tailles réelles sur le PC (lecture seule) au début de J9, montré au propriétaire avec la répartition « disque externe / Drive ».
- Les recettes de parcours, de thèmes et de biomes qui sont dans le dépôt sont déjà gardées par GitHub.
- **Déménagement automatique, une seule fois**, au premier lancement de la version J9 : sauvegarde des profils d'abord (§5.3), puis déplacement (même disque, donc rapide), contrôle « même nombre de fichiers et même taille avant et après », message en mots. Si quelque chose échoue, rien n'est supprimé de l'ancien emplacement et le jeu le dit.
- Tous les chemins passent par un seul module (`install_paths.py`, prévu par J9a) ; un test vérifie qu'aucun autre fichier du code n'écrit hors de `~/OpenRide`.
- Ajout au critère d'acceptation (§5.5) : après la répétition, plus rien du jeu dans `~/.local/share/openride` ni `~/.cache/openride`, et une sauvegarde faite par la règle unique remet tout, parcours compilés, paquet, thèmes et caches compris, sans rien reconstruire.

## 6. Fichiers touchés

`scripts/`, fichier d'export de l'engine, `docs/INSTALLATION.md`, `docs/GUIDE_UTILISATION.md`, `README.md`.
