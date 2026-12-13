# Passage du dépôt GitHub en privé (fin de projet)

Procédure du jour J, préparée le 5/12/2026 (audit des écarts de production v6, points I4, P5, T4, O2 et § 4).
**C'est le propriétaire qui passe le dépôt en privé, à la fin du projet.** Rien dans ce document ne le fait à sa
place, et aucun jeton ni secret n'est posé dans le dépôt.

Pourquoi : tant que le dépôt est public, les anciens commits d'avant la réécriture du 24/10 restent lisibles par leur
identifiant (décision du 4/12 : pas de relance du support GitHub, dépôt privé à la fin).

## Ce qui casse si on clique sans préparer

| Outil | Ce qu'il fait aujourd'hui | Après le passage en privé, sans jeton |
| --- | --- | --- |
| « Réinstaller OpenRide », source GitHub | lit la liste des versions par l'API GitHub, puis récupère le jeu par `git fetch` en https, sans identifiant | liste vide (seul « main » proposé), puis « le téléchargement du jeu depuis GitHub a échoué » |
| « OpenRide – Mettre à jour » (`scripts/update.sh`) | `git fetch` et `git pull` en https | « impossible de joindre le dépôt distant » (sauf si le PC a déjà un identifiant git, voir étape 2) |
| Fichier « Réinstaller OpenRide » joint aux versions | téléchargeable par tous | téléchargeable seulement connecté à GitHub (navigateur) |
| Disque externe et archive datée du PC | sans réseau | **inchangés** : c'est la voie de secours |
| CI (GitHub Actions) | gratuite (dépôt public) | minutes comptées (voir étape 5) |
| `mes_routes.py livrer` (route acceptée → PR) | `git push` d'une branche et `gh pr create` depuis le PC | refusé avec le seul jeton **en lecture seule** : livrer depuis un fil Claude (accès GitHub du compte), ou avec les identifiants git en écriture que le PC a déjà (étape 2) ; ne jamais donner l'écriture au jeton de `~/.config/openride/github-jeton` |
| « Construire les routes » | captures envoyées par `~/mesures-2026-11-01-auto/pousse_auto.sh` vers les fichiers du projet | à vérifier le jour J : script propre au PC, hors dépôt ; inchangé s'il ne passe pas par GitHub |

En place depuis la 6.0.0 (PR « Désinstallation et dépôt privé », #1331) : `Reinstaller-OpenRide` et `update.sh` lisent un
jeton en lecture seule (`OPENRIDE_GITHUB_JETON`, sinon `~/.config/openride/github-jeton`, sinon `gh auth token`) et
le donnent à git par l'environnement des seules commandes réseau, jamais dans la ligne de commande, le journal ou
`.git/config` ; sans jeton, rien ne change pour un dépôt public. Un échec sans jeton ajoute la phrase « Si le dépôt
GitHub est devenu privé, posez le jeton en lecture seule (LISEZMOI, chapitre 3) ».

## Le jour J, dans l'ordre

1. **Version installée à jour et archivée.** Dernière version publiée : **6.0.1** (12/12/2026, étiquette `v6.0.1`).
   Faire la dernière mise à jour du jeu (accord écrit du propriétaire, comme
   toujours), puis l'archive datée de la version installée, qui permet de réinstaller sans réseau :
   `python3 ~/OpenRide/Outils/Reinstaller-OpenRide --archiver` (écrit « Archive datée : … » ou « Cette version est
   déjà archivée »). Puis une **grosse sauvegarde sur le disque externe** (icône « Sauvegarder tout sur le disque
   externe »), qui copie aussi le jeu dans `OpenRide/Jeu/` du disque externe.
2. **Identifiants du PC.** Regarder d'abord ce que le PC utilise déjà pour git (lecture seule, rien ne change) :
   `git -C ~/Games/lolo_python remote get-url origin` et `git config --global --get credential.helper`. Si le PC pousse
   déjà sur GitHub avec un identifiant enregistré, `update.sh` continuera de marcher ; « Réinstaller OpenRide » a
   quand même besoin du jeton pour la liste des versions. Dans tous les cas, poser le **jeton en lecture seule**
   (LISEZMOI, chapitre 3, « Dépôt GitHub privé », étapes 1 à 3) : jeton « fine-grained », dépôt `lolo_python`
   seulement, permission Contents en lecture seule, rien d'autre. La vérification doit écrire `200` **avant** le
   passage en privé aussi (un dépôt public répond 200 même sans jeton : c'est l'étape 6 qui prouve le jeton).
3. **Phrase du LISEZMOI.** Déjà écrite dans le LISEZMOI (chapitre 1 « Sur GitHub » et chapitre 3) par cette PR :
   rien à faire si elle est fusionnée. Vérifier que `~/OpenRide/Outils/LISEZMOI.txt` est la copie à jour (recopiée par
   `scripts/install-desktop.sh` à chaque mise à jour).
4. **Passer le dépôt en privé** (propriétaire) : GitHub, dépôt `lolo_python`, **Settings**, **General**, tout en bas
   **Danger Zone**, **Change repository visibility**, **Make private**.
5. **CI.** Le jour même, avant toute nouvelle poussée, choisir une des voies ci-dessous (décision du propriétaire).
6. **Contrôles, dans les minutes qui suivent :**
   - la vérification de l'étape 2 écrit encore `200` (avec le jeton) ; sans le jeton,
     `curl -sS -o /dev/null -w '%{http_code}\n' https://api.github.com/repos/Holeinthesock67/lolo_python` écrit `404` ;
   - icône « OpenRide – Mettre à jour » : « OpenRide est déjà à jour » ;
   - « Réinstaller OpenRide » en terminal, jusqu'à la liste des versions seulement, puis **Annuler** (rien n'est changé
     avant le choix de la version) : les versions publiées doivent apparaître ;
   - **taille du dépôt** (point O2, prévu le 12/12) : `gh api repos/Holeinthesock67/lolo_python --jq .size` (en Ko ;
     57 Mo vérifiés le 12/12) et, sur la page **Settings** du dépôt, la taille affichée.

## Minutes de CI (point T4)

Un dépôt privé n'a qu'un quota mensuel de minutes de CI gratuites : 2 000 minutes par mois avec le plan gratuit,
3 000 avec Pro, d'après la documentation GitHub (à revérifier sur la page de facturation du compte le jour J). Au-delà,
la CI s'arrête, ou elle est facturée si une limite de dépense a été posée.

**Mesure du 4/12/2026** (API GitHub, 220 exécutions, durée de chaque job arrondie à la minute comme le fait GitHub) :
**environ 13 100 minutes en une seule journée**, dont 12 900 pour « Tests OpenRide » (79 exécutions), 140 pour
« Confidentialité » et 70 pour « Export de l'engine ». Le quota gratuit d'un mois serait donc épuisé en quelques
heures d'une journée de fusions comme celles du 4/12.

Voies possibles, au choix du propriétaire :

- **A. Projet fini, CI coupée** (conseillé si le dépôt ne bouge presque plus) : GitHub, **Settings**, **Actions**,
  **General**, « Disable actions ». Les mises à jour et la réinstallation n'en dépendent pas ; seul le fichier
  « Réinstaller OpenRide » n'est plus joint automatiquement aux nouvelles versions (le joindre à la main).
- **B. CI à la demande** : une PR qui remplace les déclencheurs `push` et `pull_request` de
  `.github/workflows/openride.yml` par `workflow_dispatch` (lancement à la main), en gardant « Confidentialité »
  (2 min environ par exécution). Une suite complète consomme de l'ordre de 160 minutes.
- **C. Garder la CI telle quelle** avec une limite de dépense posée dans la facturation du compte.

Dans tous les cas, surveiller la consommation : GitHub, photo du compte, **Settings**, **Billing and plans**, rubrique
Actions (minutes utilisées ce mois-ci).

## Revenir en arrière

Repasser le dépôt en public (**Change repository visibility**, **Make public**) remet tout comme avant ; le jeton
posé sur le PC ne gêne pas. Un jeton inutile se révoque sur GitHub (**Fine-grained tokens**, **Delete**) et s'efface
du PC : `rm ~/.config/openride/github-jeton` (fait aussi par `scripts/desinstaller.sh`).
