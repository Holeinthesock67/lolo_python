# TS1 : talus prolongé jusqu'au sol (la route ne flotte plus)

- PR : à venir ; suite du banc des routes générées du 3 décembre ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Parcours sur relief réel : là où le sol est plus bas que le talus de 2,5 m (lacets de l'Alpe d'Huez, Ballon
    d'Alsace, Tour du lac d'Annecy), le talus de la route descend jusqu'au sol, en mur raide si l'écart est grand :
    la route ne flotte plus au-dessus du vide.
- SUIVI :
  - [ ] TS1 (3 décembre) : contrôle du sol du banc des routes générées (main comme pile #984 + #1120) : route posée
    sans appui jusqu'à 8,56 m au relief réel (21,4 m au relief ×2,5) à l'Alpe d'Huez (435 coupes), 1,93 m au Ballon,
    2,52 m à Annecy. `road_builder.gd` `build_skirt_arrays(…, ground_at)` : pied à 1,5 m du bord, descendu jusqu'à
    30 cm sous le sol affiché (`skirt_drop`, de 2,5 à 40 m), `world_streamer.gd` lui passe le sol proche ;
    `test_herbe_route.gd` demande l'appui au pied de ce talus (compte « sur un talus prolongé »). Contrôles :
    `test_road_skirt.gd` (talus jusqu'au sol, bornes), banc PC du sol et captures de l'Alpe.
