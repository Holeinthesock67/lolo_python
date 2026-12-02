# Lot PM3 : image lente au départ de la séance, nommée puis corrigée

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Image lente au départ de la séance : la sonde nomme ce qui apparaît, puis correctif | GDScript | PM2 | Petite | **En cours** (sonde livrée, banc PC à passer, correctif ensuite) |

Statut : feu vert du propriétaire le 2/12 (choix « l'image après le préchauffage » du relevé PM2). Première partie
livrée : la sonde. Le correctif suit le banc.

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

## Partie 2 : corriger (après le banc)

Selon ce que la sonde nomme : préchauffer l'objet sous l'écran d'attente (une étape de `_warmup_steps`), ou
l'ajouter au catalogue des graphismes (PG1). Le changement d'un objet déjà en scène (visibilité, `_draw` des feux
verts) n'est pas un ajout : si l'image ne nomme qu'un « évènement », le coupable est dans ce qu'il montre.

## Critère de réussite

Même sonde après le correctif : plus d'image de plus de 45 ms avec un pipeline compilé entre « Décor du départ
prêt » et les 300 premiers mètres, à chaud.
