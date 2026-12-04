# CI1b : niveau de la CI calculé sur les vrais changements de la PR

- PR : à venir ; cahier : aucun (suite de CI1, #1286) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Outillage seul : une PR ordinaire n'est plus testée au niveau complet parce que main a changé depuis son dernier envoi.
- SUIVI :
  - [ ] CI1b : changements de la PR lus face au premier parent du commit de fusion testé (`HEAD^1`, checkout en
    profondeur 2) et non face à `pull_request.base.sha`, qui reste la base du dernier envoi ; le 4/12, #1288 et #1040
    tournaient au niveau complet parce que #1286 avait changé le workflow sur main après leur dernier envoi.
