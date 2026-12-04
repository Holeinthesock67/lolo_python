# Lot PM1 : panneaux et portiques posés sans à-coup au chargement

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Panneaux et portiques posés sans à-coup au chargement | GDScript | AC6, PG1 | Petite | Livré le 2 décembre 2026 (PR #1233, train #1239) |

Statut : feu vert du propriétaire le 2/12 ; code livré (points 1 et 2), banc PC de la sonde Alpe à passer.

## Constat (sonde Alpe d'Huez du 30/11, main, medium à chaud, archive `sonde_alpe_30.tgz`)

- Le propriétaire a vu un petit à-coup sur le panneau blanc « Montée hors catégorie », à gauche de la route,
  15 m après la ligne de départ (`segment_markers_model.FOOT_PANEL_AFTER_M`).
- À l'apparition du parcours (0 m, avant le départ), une image de **156 ms** : cause « arches », **65 ms** pour
  construire d'un coup le panneau de pied de montée, le portique « Montée » et le portique du départ
  (`segment_markers.update` → `build_mark`, Label3D compris), plus **10 shaders** compilés à leur premier dessin.
- Leur préchauffage (`segment_markers.warm_up`, étape « préchauffage portiques » du plan de `main.gd`) ne passe
  que 3 s plus tard : trop tard pour ces marques déjà en scène.
- En roulant devant le panneau : rien (pire image 34 ms sur les 300 premiers mètres).

## Correctif visé

1. Préchauffer les portiques et panneaux **avant** d'afficher les marques du parcours (le premier `update` attend la
   fin de `warm_up`, ou `warm_up` passe en tête du plan).
2. Au chargement, poser les marques de la fenêtre **une par image** (au lieu de toutes dans la même image) ; en
   roulant, rien ne change (une marque entre à 400 m, déjà une par image en pratique).
3. Monde ouvert : les montées trouvées en roulant (`refresh`) font préchauffer leurs sortes de marques nouvelles.
   **Sans objet** : le monde ouvert libre est abandonné (décision du propriétaire du 30/11), point non fait.

## Critère de réussite

Même sonde (recette `sonde_alpe.toml` de la branche `claude/project-thread-gn65yi-sonde-alpe`), sur la
branche du lot : plus aucune image de cause « arches » au-dessus de 50 ms au chargement, aucune image de plus de
100 ms entre l'apparition du parcours et le départ, rien de changé en roulant (pire image des 300 premiers mètres
sous 50 ms).

## Ce qui est fait (2/12)

- `segment_markers.gd` : nouveau mode `paced` (activé par `main.gd`). Après `set_route`, aucune marque n'est posée
  tant que `warm_up` n'est pas passé (filet : 600 images au plus). Ensuite une marque par image ; une sorte de marque
  jamais vue (sorte/style) reçoit d'abord sa doublure minuscule sous la caméra, puis la vraie marque une fois la
  doublure retirée (3 images).
- Sans `paced` (outils, tests anciens), le comportement d'avant est gardé.
- Test : `test_segment_markers_model.gd` (`_paced`) vérifie l'attente, une marque par image, la doublure d'une sorte
  nouvelle et le filet.

## Livraison

Livré le 2 décembre 2026 (PR #1233, train #1239). Note de changement recopiée dans `CHANGELOG.md` et `docs/SUIVI_AVANCEMENT.md` par la passe de doc du 3 décembre 2026.
