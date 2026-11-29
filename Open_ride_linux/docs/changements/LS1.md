# LS1 : sauvegarde de la ligue d'hiver jamais perdue entre deux fils

- PR : à venir ; sans cahier (correctif court, constat de statut/ANALYSE_MEMOIRE_CORE_ENDURANCE_2026-11-29.md) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Ligue d'hiver : la sauvegarde de `ligue.json` (et de `elo.json`) ne se perd plus quand l'écran de la ligue se met
    à jour au moment où une manche se termine (message « ligue.json.tmp introuvable » de l'endurance du 29 novembre).
- SUIVI :
  - [ ] LS1 : `ligue.json` et `elo.json` écrits par un temporaire au nom unique, vidé sur le disque ; fin de manche et
    plateau de la manche sous le verrou de la ligue, comme `league_status` et `league_new`.
