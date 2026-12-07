# Recette PC du lot J9-R4 : déménagement des données dans `~/OpenRide`

But : faire **une fois, sur le vrai PC**, le déménagement que le jeu fera seul au premier lancement de la version J9-R4 (PR #1287), le contrôler, et savoir revenir en arrière. Outil : `scripts/recette_j9r4.py` (relevé, déplacement, contrôle, retour en arrière ; une ligne [OK] ou [ÉCHEC] par contrôle).

**Le jeu installé n'est pas mis à jour** : la recette tourne depuis un dossier de travail de la branche (`git worktree`) avec le Python du jeu. Après le déménagement, le jeu installé (main) lit ses données par les liens laissés aux anciens emplacements ; rien d'autre ne change pour lui.

## 0. Conditions (toutes nécessaires)

1. **Accord écrit du propriétaire**, dans le fil de fusion, pour toucher à `~/OpenRide` sur la tête de #1287 du moment.
2. **Créneau** : jamais pendant la mise à jour du vendredi 20 h ni la manche du samedi 9 h-12 h ; samedi après-midi ou dimanche.
3. **Disque externe NTFS branché** (formaté par le propriétaire ; il sert aussi à autre chose : la sauvegarde n'écrit que dans son dossier `OpenRide/`, créé s'il manque), et une **grosse sauvegarde réussie** juste avant (étape 2).
4. Jeu fermé, aucune séance ni banc en cours : `pgrep -af 'openride|Godot'` ne renvoie rien.
5. Personne ne touche le PC pendant la recette (environ 10 minutes, plus la durée de la grosse sauvegarde).

## 1. Dossier de travail de la branche (rien ne change dans le jeu installé)

```bash
cd ~/Games/lolo_python
git fetch origin claude/project-thread-p0dgcj
git worktree add /tmp/recette-j9r4 FETCH_HEAD
PY=~/Games/lolo_python/Open_ride_linux/core/.venv/bin/python
R=/tmp/recette-j9r4/Open_ride_linux/scripts/recette_j9r4.py
```

Attendu : `git worktree list` montre `/tmp/recette-j9r4` ; `git -C ~/Games/lolo_python status --short` ne montre aucun changement.

## 2. Grosse sauvegarde sur le disque externe

```bash
findmnt -rno SOURCE,TARGET,FSTYPE | grep -E ' /(media|run/media|mnt)/'   # une ligne en ntfs3 ou fuseblk
lsblk -no FSTYPE /dev/sdX1                                            # si fuseblk : « ntfs » (sdX1 = la SOURCE ci-dessus)
python3 /tmp/recette-j9r4/Open_ride_linux/scripts/Reinstaller-OpenRide --sauvegarder
D=$(findmnt -rno TARGET,FSTYPE | grep -E '^/(media|run/media|mnt)/' | grep -E 'ntfs3|fuseblk' | cut -d' ' -f1)
cat "$D/OpenRide/derniere-sauvegarde.txt"                             # date du jour et « Tout est sauvegardé »
ls "$D"                                                               # le dossier OpenRide et ce qui était déjà sur le disque, rien d'autre
cat "$D/OpenRide/Donnees/derniere.txt"; ls "$D/OpenRide/Donnees/$(cat "$D/OpenRide/Donnees/derniere.txt")/manifeste.json"
```

La sauvegarde est lancée depuis le dossier de travail de la branche (et non `~/OpenRide/Outils/`, encore à la version de main) : c'est elle qui sait écrire sur NTFS. Une ligne « N nom(s) de fichier ne seront pas lisibles sous Windows » n'est pas un échec (fichiers copiés, relus sans problème sous Linux).

Si le bilan n'est pas « Tout est sauvegardé » : **arrêter la recette**. Ne jamais accepter d'effacer d'anciennes copies sans l'accord du propriétaire.

## 3. Relevé avant (lecture seule)

```bash
"$PY" "$R" releve
```

Attendu : la taille des trois dossiers (parcours compilés, caches du compilateur, paquet), l'empreinte de `Cache/monde`, `[OK] déménagement à faire` et `RÉSULTAT : tout est bon`. Le relevé est écrit dans `~/OpenRide/Journaux/recette-j9r4-avant.json`. Noter aussi `df -h ~ ~/Games` (même disque attendu : déplacement instantané).

## 4. Déménagement (exactement celui du lanceur)

```bash
"$PY" "$R" deplacer
```

Attendu : « Les données d'OpenRide sont maintenant toutes dans le dossier ~/OpenRide », la ligne des profils sauvegardés et vérifiés, une ligne « Déplacé » par dossier, `RÉSULTAT : tout est bon`. Une ligne « Copié (l'ancien dossier est gardé…) » veut dire que le dossier était sur un autre disque : normal, rien n'est effacé.

## 5. Contrôles après

```bash
"$PY" "$R" verifier
ls -la ~/.local/share/openride/routes ~/.cache/openride ~/Games/lolo_python/Open_ride_linux/paquet   # trois liens
```

Attendu, tous en [OK] : `Cache/monde` inchangé (même empreinte), chaque dossier dans `~/OpenRide` avec **les mêmes fichiers et la même taille** qu'au relevé, les trois liens, la marque `~/OpenRide/.dossier_unique.json`, la copie des profils `…_dossier-unique` dans `~/OpenRide/Sauvegardes/profils/`.

Puis le jeu installé, sans matériel, depuis son icône ou :

```bash
openride --trainer mock --input keyboard
```

Attendu : le menu liste les mêmes parcours qu'avant (démos, pack Cols célèbres, Tours célèbres), une séance courte démarre sur un parcours du pack. Fermer le jeu.

## 6. Retour en arrière (seulement si un contrôle est en échec ou sur demande)

```bash
"$PY" "$R" annuler
"$PY" "$R" releve      # doit retrouver les tailles du relevé de l'étape 3 aux anciens emplacements
```

Chaque dossier revient à son ancien emplacement (le lien est retiré d'abord), la marque est renommée en `.annule`, `Cache/monde` n'est pas touché, rien n'est effacé. En dernier recours, la grosse sauvegarde de l'étape 2 se remet par « Réinstaller OpenRide » (LISEZMOI, chapitre 5). Pour qu'une version J9-R4 ne redéménage pas ensuite : lancer le jeu avec `OPENRIDE_DOSSIER_UNIQUE=0`.

## 7. Ménage

```bash
git -C ~/Games/lolo_python worktree remove /tmp/recette-j9r4
```

Garder `~/OpenRide/Journaux/recette-j9r4-avant.json` et coller dans le fil de fusion les sorties des étapes 3, 4 et 5 (elles ne contiennent que des chemins, des nombres de fichiers et des tailles).

## Résultat attendu

Étapes 2 à 5 toutes en [OK] ; ensuite, quand #1287 sera fusionnée et le jeu mis à jour, le lanceur ne refait rien (déménagement déjà fait, marque présente).
