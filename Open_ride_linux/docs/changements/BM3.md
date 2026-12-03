# BM3 : banc des menus, écrans jamais ouverts et souris tenue

- PR : à venir ; suite de l'audit du banc des menus du 30/11/2026 (PR #1224) ; version : 6.0
- CHANGELOG (section « Ajouté ») :
  - Banc des menus : scénarios `historique_ftp` (écran « Tests de FTP » de l'Historique) et `conseil_autre_seance` (écran « Autre séance » de la Séance conseillée), jamais ouverts jusque-là ; scénario `souris_appuis` : boutons de la souris tenus 1,1 s (une seule validation, un seul retour) et survols sur trois écrans.
  - Banc des menus : geste `souris` + `duree_ms` (bouton tenu, message de test `mouse` + `hold_ms` de l'engine), vérification `journal` + `nombre` (nombre exact de lignes de l'engine depuis le dernier geste de souris), repli clavier de la voie souris compté par événement au rapport.
- SUIVI :
  - [ ] Banc des menus : « Tests de FTP », « Autre séance » et souris tenue couverts (BM3).
