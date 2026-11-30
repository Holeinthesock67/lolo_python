# MO1 : entrée « Monde ouvert » masquée, outils du monde ouvert retirés

- PR : #1226 ; cahier : aucun ; version : 6.0
- CHANGELOG (section « Modifié ») :
  - L'accueil ne propose plus « Monde ouvert » (mode abandonné le 27 novembre). Le core ne l'annonce plus dans
    `hello_ack.config.modes` ; son code reste, retrait à décider.
  - Outils de banc du monde ouvert retirés : scénario `monde_ouvert` du banc des menus, files `ow_multi_zones`,
    `gl2_biarritz` et `herbe_high`, script `controle_profil_altitude.py` ; `controle_sol_route.py` ne contrôle plus
    les balades du monde ouvert par défaut (`--dernieres 0`).
- SUIVI :
  - [ ] MO1 : entrée « Monde ouvert » masquée, outils de banc du monde ouvert retirés (code du mode gardé).
