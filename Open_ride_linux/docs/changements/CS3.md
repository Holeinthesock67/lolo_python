# CS3 : contours du style « dessin animé »

- PR : à venir (branche posée sur CS2, #1242) ; cahier : plans/EXPLORATION_CELL_SHADING_2026-11-22.md (dossier du projet, §3.2 briques B1 et B3, §8) ; version : 6.0
- CHANGELOG (section « Ajouté ») :
  - Style graphique « dessin animé » : contours sombres autour du décor, des véhicules et des cyclistes, fondus au loin (350 m). Les cyclistes et les bots proches ont un trait franc dans les trois qualités. En « moyenne » et « haute », les arêtes des toits et des murs sont tracées aussi, et l'anticrénelage du style passe en SMAA. Le style « réaliste » ne change pas, Cyber-Rogue non plus.
- SUIVI :
  - [ ] CS3 : contours en dessin animé (`style_outline.gd`, quad d'écran `style_outline.gdshader`, coques `style_hull.gdshader`), captures à valider, coût à mesurer sur le PC (`scripts/file_bancs/cs3_contours.toml`, variante `style_toon` de `cout_rendu.py`).
