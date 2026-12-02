# Lot PM3 : image lente au départ de la séance, nommée puis corrigée

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Image lente au départ de la séance : la sonde nomme ce qui apparaît, puis correctif | GDScript | PM2 | Petite | **En cours** (PR #1240, correctif en contrôle au banc) |

Statut : feu vert du propriétaire le 2/12 (choix « l'image après le préchauffage » du relevé PM2). Sonde livrée ;
deux essais de correctif sans effet au banc, retirés ; cause encore à nommer.

## Constat (relevé PM2, cause E)

- Sur toutes les sondes lues (Alpe d'Huez du 30/11, DB1 à froid et à chaud du 27/11), une image de **47 à 77 ms**
  (61 ms en medium à chaud) avec **un seul pipeline compilé**, de cause « shaders », sans étape qui la nomme.
- Elle tombe 1,3 à 1,7 s après la fin du préchauffage. Sonde Alpe : préchauffage fini à 15 491 ms, « Décor du départ
  prêt » à 15 641 ms, `scene_ready` reçu par le core à 13,021 s (heure du core), **séance READY → RUNNING à 14,022 s**,
  image lente environ 1,07 s après « Décor du départ prêt » : **au départ même de la séance**.
- Au passage en RUNNING, `main.gd` montre les feux verts (`start_screen.show_go`) et le rappel des commandes
  (`banner.show_message("controls", …)`) ; la caméra et le cycliste se mettent en route. Un de ces objets dessine
  pour la première fois avec un pipeline que rien n'a préchauffé.

## Partie 1 : nommer (livrée)

- `perf_probe.gd` : branchée sur `SceneTree.node_added`, la sonde note dans les étapes de l'image les objets
  dessinés (VisualInstance3D, CanvasItem) entrés dans la scène : les 3 premiers nommés (« ajout MeshInstance3D
  Panneau <Portiques 0.0 »), le reste compté (« ajouts +n 0.0 »). `PerfProbe.event(nom)` note un évènement sans durée.
- `main.gd` : « évènement séance <état> » à chaque changement d'état de la séance, « évènement feux verts » au départ.
- Sans sonde ouverte, rien ne change (un test de booléen).
- Banc : recette `scripts/file_bancs/sonde_depart.toml` (Alpe d'Huez, medium à chaud, environ 10 min).

## Banc de la sonde (PC, 2/12 22h, recette sonde_depart.toml, tête 426fe7d8)

Image du départ : t = 13,058 s, **50,1 ms, cause « shaders », 1 pipeline**, étapes « évènement feux verts » et
« évènement séance RUNNING », **aucun objet ajouté**. Le coupable est donc dans un dessin neuf d'un objet déjà en
scène : l'écran « GO ! » (`start_screen._draw_go` : éclair plein écran, feux verts et halos, seul texte à contour de
l'écran, police du titre en taille 132) et le cadre du bandeau du rappel des commandes (`banner.gd`, montré au départ).

## Partie 2 : correctif

Premier essai (tête 18ec814a, retiré) : doublure minuscule de l'écran « GO ! » et du cadre du bandeau pendant
l'attente. Banc de contrôle du 2/12 : l'image est restée (56,6 ms, 1 pipeline) ; ce n'était donc pas eux.

Deuxième essai (tête a0fac9fd, retiré) : HUD et courbes dessinés réduits pendant l'attente (le HUD est caché
pendant toute l'attente et ne s'affiche qu'au départ). Banc du 2/12 : image toujours là (51,0 ms, 1 pipeline), avec
« évènement HUD affiché » dans la même image ; ce n'était donc pas le HUD non plus.

Troisième pas : la sonde nomme la **sorte** du pipeline compilé (étape « pipelines canevas 1 »,
« … maillage », « surface », « dessin », « spécialisation », d'après les compteurs de Godot) : 2D (canevas) ou 3D.
L'évènement « HUD affiché » reste dans la sonde. Banc du 2/12 (tête f58ae2f0) : image du départ 59,2 ms,
**« pipelines canevas 1 »** : c'est un dessin 2D, alors que le HUD réduit pendant l'attente n'a rien changé.

Quatrième pas : après chaque évènement, la sonde compare les CanvasItem visibles à ceux d'avant et nomme les nouveaux
(étapes « visible <objet> »). Banc du 2/12 (tête ace4405a) : dans l'image des feux verts (43,1 ms cette fois,
« pipelines canevas 1 »), deviennent visibles le **bandeau des messages** (`Banner`, couche des menus, hors du HUD)
puis le HUD : FeedbackView, WorkoutChart, SegmentPanel, ProfilePanel et 31 autres. L'essai 2 réduisait le HUD
mais pas le bandeau, qui n'est pas dans le HUD.

Correctif (en contrôle) : pendant les 4 premières trames de chaque attente, le HUD, ses courbes **et le bandeau**
(doublure « Préparation » au style d'information, `banner.warm`, sans message ni signal) sont montrés réduits à
0,004, puis cachés jusqu'au départ.

## Partie 2 : choix d'origine

Selon ce que la sonde nomme : préchauffer l'objet sous l'écran d'attente (une étape de `_warmup_steps`), ou
l'ajouter au catalogue des graphismes (PG1). Le changement d'un objet déjà en scène (visibilité, `_draw` des feux
verts) n'est pas un ajout : si l'image ne nomme qu'un « évènement », le coupable est dans ce qu'il montre.

## Critère de réussite

Même sonde après le correctif : plus d'image de plus de 45 ms avec un pipeline compilé entre « Décor du départ
prêt » et les 300 premiers mètres, à chaud.
