# PM1 : panneaux et portiques posés sans à-coup au chargement

- PR : #1233 ; cahier : docs/lots/LOT_PM1_panneaux_au_chargement.md ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Apparition du parcours : le panneau de pied de montée et les portiques ne sont plus construits tous dans la même
    image avant leur préchauffage (à-coup de 156 ms vu à l'Alpe d'Huez) ; ils sont préchauffés d'abord, puis posés
    un par image.
- SUIVI :
  - [ ] PM1 : marques de parcours posées après leur préchauffage, une par image (segment_markers.gd, mode `paced`).
