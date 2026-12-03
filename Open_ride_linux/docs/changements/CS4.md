# CS4 : aplats du style « dessin animé », sous le budget GPU

- PR : #1247 (posée sur CS3, #1245) ; cahier : plans/EXPLORATION_CELL_SHADING_2026-11-22.md (dossier du projet, §3.3 brique C, §8) ; version : 6.0
- CHANGELOG (section « Modifié ») :
  - Style graphique « dessin animé » : sol et feuillages en aplats (brins d'herbe, petites touffes peintes et mouchetures des feuilles retirés, plaques des prés gardées), sans occlusion ambiante, ombres du soleil à bord net. Le style coûte moins au processeur graphique en « moyenne » et « haute ». Le style « réaliste » ne change pas.
- SUIVI :
  - [ ] CS4 : aplats en dessin animé (`style_outline.gd` `image()` : SSAO coupé, `shadow_filter = hard` ; `RenderQuality.apply_ao_shadows` ; `terrain_shade.gdshaderinc` et `tree_sway.gdshader` derrière `STYLE_TOON`), captures à valider, coût à mesurer sur le PC (`scripts/file_bancs/cs4_aplats.toml`, but : 13 ms en medium, 16 ms en high).
