# MR2 : « Construire les routes » robuste aux délais, aux dates et aux pannes

- PR : à venir ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md (§ « Délais, dates et pannes ») et docs/CATALOGUE_DEFAUTS_ROUTES.md (E1 à E5) ; version : après 6.0
- CHANGELOG (section « Modifié ») :
  - « Construire les routes » distingue un échec du PC, d'un outil ou du réseau d'un défaut de la route (état ENVIRONNEMENT, colonne « Cause » du bilan), attend la dernière image au lieu d'une durée fixe, règle ses délais sur les durées mesurées et ne démarre pas si la carte OpenStreetMap est injoignable.
- SUIVI :
  - [ ] MR2 : leçons des bancs du 3 au 5/12 (demande du 5/12) : `mes_routes.py` (Timing `durees.json`, état ENVIRONNEMENT, contrôle Overpass, `--sans-controle-reseau`, saison et soleil fixés), `sim_bench.py --fin-apres-captures`.
