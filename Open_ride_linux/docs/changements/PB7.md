# PB7 : banc des menus, clic à la souris attendu selon la vitesse du rendu

- PR : à venir ; cahier : aucun (échecs de la CI du 28 novembre sur #1176, #1181, #1182) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Outils de test : le banc des menus attend l'accusé d'un clic à la souris aussi longtemps que les autres gestes
    sur un rendu lent (plus d'échec « choisir demo » alors que l'écran Prêt arrive).
- SUIVI :
  - [ ] PB7 : `menu_bench.CLICK_WAIT_S` × `slowdown()` pour les trois attentes de souris ; test
    `core/tests/test_menu_bench_clic_lent.py`.
