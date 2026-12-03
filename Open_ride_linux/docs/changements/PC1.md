# PC1 : contrôle d'un pack construit, un rapport par route (plan C)

- PR : #1248 ; cadrage : plans/CADRAGE_PLAN_C_ROUTES_PRECALCULEES_2026-11-27.md §4 (dossier du projet) ; version : 6.0
- CHANGELOG (section « Ajouté ») :
  - `openride-compiler pack-check PACK PAQUET --out DOSSIER` : contrôle les routes d'un pack construit (références, format, profil, vie privée, manifeste) et écrit `rapport.json` et `rapport.md`, route acceptée ou refusée avec la raison.
- SUIVI :
  - [ ] PC1 : `pack_check.py` (étapes 1 à 5 et 9 du cadrage, sans Godot ni réseau, plus la présence de la route : continuité, route jamais sous l’eau hors des ponts, tablier des ponts à l’altitude de la route ; sol, rendu, herbe et captures listés « à faire au banc PC »), tests sur un pack synthétique.
