# MR7 : « Construire les routes » mesure une route nouvelle au lieu de la refuser

- PR : à venir ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md ; version : 6.0.1
- CHANGELOG (section « Corrigé ») :
  - Une route nouvelle de « Mes routes » (recette sans références, comme l'écrit le skill nouvelle-route) est construite en mode mesure au premier passage, et ses références mesurées sont recopiées dans la recette ; elle était refusée (« références à mesurer », Corniche d'Or de l'Estérel, 8 décembre).
- SUIVI :
  - [ ] MR7 : `mes_routes.py` passe `--mesurer` à `route-pack-build` quand la recette n'a pas de références, puis écrit `ref_length_m` et `ref_gain_m` lus au journal (« mesure à recopier ») ; tests `test_mes_routes.py` ; mesure réelle de la Corniche : 29 500 m, 240 m.
