# MR5 : une route de « Mes routes » entre dans un pack du jeu par une commande

- PR : à venir ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md, docs/skills/revue-captures/SKILL.md ; version : 6.0.1
- CHANGELOG (section « Ajouté ») :
  - `mes_routes.py livrer ID --pack P` : une route acceptée à la revue des captures est mesurée au relief du pack visé, recopiée dans le pack du dépôt avec ses références, et proposée par une PR en brouillon ; la copie du jeu ne change pas de branche.
- SUIVI :
  - [ ] MR5 : `mes_routes.py livrer` (états PRÊTE ou INSTALLÉE seulement, pré-contrôle au `pack.toml` du pack, arbre de travail jetable, `--essai`, `--entete`), section « Intégrer une route au jeu » du skill revue-captures ; tests `test_mes_routes.py` ; essai réel : Corniche d'Or de l'Estérel (29 500 m, 230 m au relief IGN).
