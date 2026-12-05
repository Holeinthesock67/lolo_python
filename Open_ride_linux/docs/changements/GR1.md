# GR1 : plus de grillons ni de cigales en hiver ni en haute montagne (5 décembre)

- PR : à venir ; cahier : aucun (retour de l'essai du 5/12) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Ambiance sonore : les grillons et les cigales se taisent l'hiver (jeu de saisons), au-dessus de 1 500 m
    (atténués dès 1 200 m) et dans les biomes froids (alpin, polaire, toundra, hauts plateaux). Les autres sons
    d'ambiance ne changent pas.
- SUIVI :
  - [ ] GR1 : `ambience_model.gd` `insect_cut` (altitude 1 200 à 1 500 m, `COLD_BIOMES`) appliqué aux fonds
    `field_insects` et `cicadas` ; cigales aussi pondérées par le facteur `insects` de la saison en cours
    (avant : seulement par la saison du thème, toujours « summer »). Test `_test_insects_winter_altitude`.
