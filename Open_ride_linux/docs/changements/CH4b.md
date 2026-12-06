# CH4b : podium et trophée de fin de saison de la ligue d'hiver

- PR : à venir ; cahier : docs/lots/LOT_CH4_ecrans_ligue.md (partie CH4b) ; version : 6.0
- CHANGELOG (section « Ajouté ») :
  - À la fin d'une saison de la ligue d'hiver, l'écran de la ligue montre le podium des trois premiers (marches
    « Or », « Argent », « Bronze », « Toi » écrit sur la tienne) et le trophée gagné en titre ; « Classement complet »
    garde les 12 coureurs à côté. Sans trophée, la raison est écrite.
  - Le trophée (or, argent, bronze ou régularité) rejoint la Collection, famille « Ligue d'hiver », une édition par
    saison.
- SUIVI :
  - [ ] CH4b : `league_view_model.gd` (fiche `podium_sheet`, ligne « Classement complet », titre « saison N terminée »),
    `detail_card.gd` (clé `podium`), règle `ligue` de la collection (`collection.py`, `league.trophies`,
    `ipc_lists.collection_league`), 4 cartes et 4 visuels provisoires dessinés au code ; tests du core et de l'engine,
    scénario de banc des menus `ligue_podium.json` (captures `ch4b_*`).
