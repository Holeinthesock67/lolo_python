# BM4 : banc des menus, garde du bilan, écrans sur trois voies et rotation stable

- PR : à venir ; suite de l'audit du banc des menus (30/11/2026, PR #1224 et #1227) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Banc des menus : le clic de souris direct sur « Fin de séance » tombait dans la garde de 1,5 s du bilan (appui ignoré, écran resté sur le bilan : `sessions` à la souris, 3/12). L'engine écrit « Bilan : appui … ignoré » ; le banc le note (INFO), attend la fin de la garde et rejoue le geste une fois.
- CHANGELOG (section « Ajouté ») :
  - Banc des menus : `ligue_palmares`, `objectif_semaine` (écran de la Ligue, jusque-là au Click seul) et `parcours_import` (import de trace, jamais à la souris) joués sur les trois voies ; les 58 écrans vérifiés le sont au Click, au clavier et à la souris le lundi (test `test_chaque_ecran_du_banc_sur_les_trois_voies`).
  - Banc des menus : `--rotation` tire la voie d'un scénario de son nom (CRC-32) : ajouter un scénario ne change plus la voie des autres ; `--couverture` affiche la table écran × voie sans rien lancer.
- SUIVI :
  - [ ] Banc des menus : garde du bilan rejouée, tous les écrans sur les trois voies, rotation stable (BM4).
