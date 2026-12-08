# MR8 : plus d'arbres plantés dans la mer, contrôlé à chaque route

- PR : à venir ; document : docs/CATALOGUE_DEFAUTS_ROUTES.md ; version : 6.0.1
- CHANGELOG (section « Corrigé ») :
  - Arbres plantés dans la mer au large des routes côtières (Corniche d'Or de l'Estérel, 8 décembre) : une tuile reçoit maintenant toute l'eau du monde qui la touche, et plus seulement celle des tronçons de route proches ; le contrôle du sol de chaque route vérifie qu'aucun arbre ne reste dans l'eau.
- SUIVI :
  - [ ] MR8 : `OsmLayers.water_areas_in_rect` (index de l'eau du monde, sous verrou), `world_streamer._get_water_areas` ; contrôle « arbres hors de l'eau » dans `test_herbe_route.gd` (lancé par `controle_sol_route.py` et « Construire les routes ») ; test `test_osm_layers.gd` ; Corniche d'Or : 63 916 arbres dans l'eau avant, 0 après.
