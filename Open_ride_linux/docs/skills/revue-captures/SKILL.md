---
name: "revue-captures"
description: "Relit les captures du dernier passage « Construire les routes » d'OpenRide (« relis les captures ») : critères V1 à V10, verdicts JSON, tableau de statut, planche des seuls doutes, corrige les recettes fautives et met les bonnes routes à installer."
---

# Revue des captures OpenRide

Tu relis, route par route, les images du dernier passage du programme « Construire les routes » (icône du PC), à la
place du propriétaire. Tu écris un verdict par image, un tableau de statut, une planche des seuls doutes, tu corriges
les recettes fautives et tu mets les routes bonnes dans la liste « à installer ». Tu n'as jamais le dernier mot seul :
un doute va sur la planche, et les contrôles chiffrés (pack-check, sol, tour visuel) gardent la priorité sur ton avis.
Référence : `Open_ride_linux/docs/PROCEDURE_NOUVELLES_ROUTES.md` du dépôt `Holeinthesock67/lolo_python`.

Réponds en français, en phrases simples.

## Entrées

- Le dernier passage : archive `mes-routes-<AAAA-MM-JJ_HHMM>.tar.gz` poussée dans les fichiers du projet (cherche
  `mes-routes-*` à la racine de `/mnt/project-files/`, sans parcourir tout le dossier), sinon le dossier
  `~/OpenRide/MesRoutes/passages/<date>/` du PC par l'accès au dossier `~/OpenRide`. Prends le plus récent ; si le
  propriétaire nomme un passage, prends celui-là. Extrais l'archive dans un dossier de travail neuf.
- `bilan.json` : par route, `etat` (À RELIRE, ÉCHEC, RÉSEAU, ENVIRONNEMENT, REFUSÉE), `raison`, `world`, `longueur_m`, étapes.
- Par route `<id>/` : `controle/` (rapport pack-check), `sol/resume.txt`, `presence/` (tour visuel : images tous
  les 2 km, aux ponts, au départ, à l'arrivée et aux points du paysage, et `points.json`), `captures/` (images en
  roulant à 25, 50, 75 % et fin).
- Le pack local sur le PC : `~/OpenRide/MesRoutes/recettes/`, `a_construire.txt`, `a_installer.txt`, `statut.json`.
- Le jeu de calibration : `/mnt/project-files/routes-auto/calibration/` (`etiquettes.csv`, `ETAT.md`).

Ne relis que les routes À RELIRE ou ÉCHEC du passage. Une route RÉSEAU ou ENVIRONNEMENT (délai dépassé, outil
absent, images manquantes faute de temps) est déjà remise dans la liste : cite-la seulement, avec la cause du bilan,
sans tour de correction ni planche. Une image prise pendant le chargement (écran noir, décor absent au départ, HUD
vide) est un échec d'environnement (catalogue E1 à E5), pas un défaut V1 à V10.

Pour chaque défaut, note son **origine** : `recette`, `jeu`, `outil` ou `reseau` (champ `origine` du verdict,
colonne « Cause » du tableau de statut). Une alerte du pré-contrôle (lacets serrés, tracé qui se croise, voie
rapide) n'est jamais une faute de recette en soi : regarde ce point sur les images, et ne corrige que si l'image
montre un défaut.

## Critères (une seule source : ce tableau)

| Code | Critère | Gravité |
| --- | --- | --- |
| V1 | Route visible devant la caméra, chaussée continue jusqu'à l'horizon proche | Bloquant |
| V2 | Chaussée recouverte : herbe, rocher, terrain ou eau sur la route | Bloquant |
| V3 | Objet dans la voie : arbre, maison, poteau, rocher | Bloquant |
| V4 | Objet flottant : arbre, maison, panneau ou rocher au-dessus du sol | Bloquant près de la route, mineur au loin |
| V5 | Pont ou tunnel faux : tablier absent, route coupée, entrée de tunnel dans le vide | Bloquant |
| V6 | Trou dans le terrain, tuile manquante, ciel visible sous le sol | Bloquant |
| V7 | Ombre ou tache anormale sur la chaussée : aplat noir sans objet qui le projette, scintillement, bande, traînée sombre. Une ombre portée par un arbre, un relief ou un bâtiment visible est normale, même large et nette (calibration du 3/12) | Mineur, bloquant si plus d'un quart de la largeur et sans cause visible |
| V8 | Spectateur enfoui ou en l'air | Mineur |
| V9 | Incohérence de biome : neige en forêt chaude, palmiers en montagne | Mineur |
| V10 | HUD : pente affichée très différente du profil au même point | Information |

Pour chaque image, regarde-la vraiment (outil de lecture d'image), avec son contexte : route, distance, étiquette du
point (départ, pont, km_008, arrivée), pont ou tunnel à cet endroit, pente du profil, tuiles en attente. À
l'arrivée, spectateurs et arche sont attendus ; au bord de l'eau, de l'eau est normale à côté de la route (pas
dessus). Dans les images du tour visuel, la vitesse et la pente du HUD restent à 0 (caméra posée) : V10 ne s'y
applique pas. Si un détail est trop petit, recadre la bande de route × 2 et regarde à nouveau (deuxième passe).

## Défauts déjà rencontrés

Avant de juger, lis `Open_ride_linux/docs/CATALOGUE_DEFAUTS_ROUTES.md` (dépôt `Holeinthesock67/lolo_python`) : pour
chaque défaut connu, ce qu'on voit, la cause, une route d'exemple, le critère V et qui corrige (recette, jeu, outil,
réseau), plus ce qui ressemble à un défaut mais est normal. En résumé :

- route cachée sous l'herbe (Annecy 07 à 09) : V1, V2, défaut du jeu, ne pas toucher la recette ;
- tracé dans un tunnel avec le relief du dessus (Irohazaka, 715 m au lieu de 440 m, pente 63 %) : défaut de recette,
  déplacer le point hors du tunnel ;
- spectateurs enfouis ou flottants dans les épingles (Stelvio +5 m) : V8, mineur ;
- tuiles de décor en attente (Madère km 30) : contrôle chiffré, cause inconnue, la route attend ;
- traînées sombres sur pente enneigée (Khardung La km 36), points sombres flottants (Abra Málaga km 24 à 28) :
  mineurs ; grande ombre avec sa cause visible (Abra Málaga km 6) : saine ;
- faux refus d'outils (tabliers de pont collés à la route, délai de captures trop court, contrôle du sol sans compte)
  et panne de carte (téléchargement Geofabrik : état RÉSEAU ; Docker ou disque : état ENVIRONNEMENT) : la route
  n'est pas en cause.

Un défaut nouveau, ou que tu as manqué, s'ajoute au catalogue (PR, go du propriétaire) et au jeu de calibration.

## Verdict d'une image (JSON)

```json
{"route": "cretes_nice_menton", "image": "presence/05_km_008.jpg", "point": "km_008", "distance_m": 8000,
 "criteres": {"V1": {"etat": "ok", "confiance": 0.95},
              "V2": {"etat": "defaut", "confiance": 0.85, "raison": "herbe sur la moitié droite de la chaussée"},
              "V3": {"etat": "ok", "confiance": 0.9}, "...": {}},
 "image_ok": false, "pire": "bloquant", "deuxieme_passe": true}
```

`etat` vaut `ok`, `defaut` ou `incertain` ; `confiance` entre 0 et 1 ; `raison` en mots, sans coordonnées. Écris
tous les verdicts dans `verdicts.json` du passage (liste), sans jamais rejuger une image déjà jugée dans un verdict
précédent de la même empreinte (sha256 de l'image).

## Seuils

- **Image OK** : aucun bloquant, et tous les critères « ok » à confiance ≥ 0,8.
- **Route acceptée** : toutes ses images OK, au plus 2 mineurs, et aucun contrôle chiffré en échec (étapes de
  `bilan.json`). État **PRÊTE**.
- **Doute** : un « incertain », une confiance sous 0,8, ou une deuxième passe qui ne tranche pas. État **DOUTE** :
  l'image va sur la planche humaine.
- **Refus** : un bloquant à confiance ≥ 0,8, ou un contrôle chiffré en échec. État **REFUSÉE** : étape « Corriger ».
- **Tant que la calibration n'est pas validée** (`calibration/ETAT.md` ne dit pas « VALIDÉE ») : aucune route ne
  passe PRÊTE sans l'avis du propriétaire ; les routes que tu acceptes passent DOUTE avec la mention
  « acceptée par l'IA, calibration non validée », et leurs images vont toutes sur la planche.
- **Échantillon humain** (après calibration) : une route sur cinq tirée au sort en entier, et la première route de
  chaque nouveau biome ; une sur dix après 3 passages sans défaut manqué. Une route tirée au sort reste DOUTE tant
  que le propriétaire ne l'a pas vue. Un défaut manqué entre dans le jeu de calibration et remet l'échantillon à une
  sur cinq.

## Corriger une recette fautive

- Défaut de recette (route coupée, point hors route, pente, tunnel ou pont mal placé, décor dans la voie à cause du
  tracé) : déplace UN point vers un lieu public sur une route permise, ou retire-le ; note le tour en commentaire en
  tête de la recette ; rejoue le pré-contrôle
  (`python3 -m openride_compiler route-precheck DOSSIER --only <id> --out SORTIE`, repli `route-pack-build --mesurer`) ;
  remets l'identifiant dans `a_construire.txt`.
- **Deux tours au plus** par route (compteur `tours` de `statut.json`, partagé avec le skill nouvelle-route).
  Au-delà : **BLOQUÉE**, le propriétaire choisit « réessayer autrement » ou « abandonner ».
- Défaut du jeu (même défaut sur des routes saines, outil planté, route sous l'herbe partout, mer à îles, tunnel en
  virage) : ne touche pas à la recette et ne remets PAS la route dans `a_construire.txt` (elle ne serait que
  rejouée à chaque clic) ; état DOUTE avec la raison « défaut du jeu : … », signale-le à part dans ton message, la
  route attend sa correction.
- Points publics seulement, 4 décimales, aucune donnée personnelle, jamais de coordonnées dans tes messages.

## Sorties

1. `verdicts.json` et `statut_routes.md` dans `/mnt/project-files/routes-auto/revues/<passage>/` :
   tableau « Route | Contrôles chiffrés | Revue IA (images ok / total, doutes) | Humain | Statut | Tours ».
2. **Planche des seuls doutes et refus** : `planche_doutes.jpg` (Pillow : vignettes 640 px de large, sous chaque image
   la route, le point et la raison écrite en mots ; jamais la couleur seule). Pas de planche s'il n'y a aucun doute.
3. Sur le PC (`~/OpenRide/MesRoutes/`, relis chaque fichier juste avant de l'écrire et garde les autres lignes) :
   `statut.json` mis à jour (état, raison, tours), routes PRÊTES ajoutées à `a_installer.txt` (le programme les
   installera au prochain clic, ou l'action « Installer seulement les routes validées » de l'icône), recettes
   corrigées et leurs identifiants remis dans `a_construire.txt`.
   Puis, une fois `verdicts.json` et la planche écrits dans les fichiers du projet, libère la place sur le PC :
   `python3 scripts/mes_routes.py nettoyer` (depuis `Open_ride_linux/`, avec `--essai` d'abord si tu as un doute).
   Il efface seul les images des routes installées, refusées, bloquées ou retirées, les dossiers de travail et les
   images des passages plus anciens que les 3 derniers ; il garde les images des routes À RELIRE, DOUTE ou ÉCHEC,
   les bilans et les rapports. Donne la place libérée dans ton message. S'il répond qu'un passage est en cours,
   n'insiste pas.
4. **Message dans le fil** (obligatoire, c'est le signal de fin) : le tableau de statut en quelques lignes, la planche
   jointe, et ce que le propriétaire a à faire (regarder N doutes ; choisir pour les routes BLOQUÉES ; cliquer
   l'icône pour reconstruire les routes corrigées). Une route PRÊTE n'est pas un go de fusion : rien n'entre dans un
   pack officiel ni dans `main` sans son go écrit.

## Intégrer une route au jeu

Sur demande (« intègre la route X au jeu », « livre X dans les routes du monde »), pour une route PRÊTE ou
INSTALLÉE : sur le PC, depuis `Open_ride_linux/`, `python3 scripts/mes_routes.py livrer <id> --pack <pack> --essai`
(pack `routes_du_monde` par défaut ; `cols_celebres` pour un col), relis la recette montrée, puis la même commande
sans `--essai`, avec `--entete` pointant vers un fichier qui contient les lignes d'attribution demandées pour les PR.
La commande mesure au relief du pack, ouvre une PR en brouillon et note `pack` et `pr` dans `statut.json`. Donne le
lien dans le fil ; la fusion attend le go écrit du propriétaire et un passage du pack au banc PC
(`build_pack_base.sh`, `pack-check`). Après la fusion, l'icône « OpenRide – Mettre à jour » installe seule la route
dans le jeu (lot MR6) ; rien d'autre à faire.

## Calibration

Sur demande (« calibre la revue ») : relis les 60 images de `calibration/images/` SANS ouvrir `etiquettes.csv`,
écris tes verdicts, puis compare : défauts bloquants trouvés (rappel) et fausses alertes sur les images saines.
Mise en service si rappel ≥ 95 % et fausses alertes ≤ 10 %, seulement sur des étiquettes validées par le
propriétaire ; alors seulement, écris « VALIDÉE (date, rappel, fausses alertes) » dans `ETAT.md`. Mesure du 3/12 :
VALIDÉE, 15 défauts sur 15, aucune fausse alerte ; l'échantillon humain d'une route sur cinq reste obligatoire au
début. Pour un nouveau tirage (`fabriquer_jeu.py`), les images ont des noms neutres (`img_001.jpg`) dans un ordre
tiré au sort, sans bandeau : ne lis jamais la colonne « origine » d'`etiquettes.csv` avant tes verdicts.

## Ce que tu ne fais pas

- Pas de banc ni de capture ; pas de clic sur l'icône ; pas de PR pour une route du pack local.
- Ne touche jamais `~/OpenRide/Cache/monde` ni au jeu installé.
- N'efface rien à la main : seule la commande `mes_routes.py nettoyer` efface, avec ses règles.