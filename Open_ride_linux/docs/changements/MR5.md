# MR5 : créer et livrer une route par des commandes, avec n'importe quel agent

- PR : #1361 ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md, AGENTS.md, docs/skills/*/SKILL.md ; version : 6.0.1
- CHANGELOG (section « Ajouté ») :
  - `mes_routes.py creer ID --nom N --lieu L …` : recette d'une nouvelle route depuis des lieux publics nommés (OpenStreetMap), pré-contrôlée et rangée, sans agent ; `--correction` pour un tour de correction, deux au plus.
  - `mes_routes.py livrer ID --pack P` : une route acceptée à la revue des captures est mesurée au relief du pack visé, recopiée dans le pack du dépôt avec ses références, et proposée par une PR en brouillon ; la copie du jeu ne change pas de branche.
  - Fiche des nouvelles routes en quatre gestes (créer, construire, relire, livrer) pour tout agent (Claude, Gemini…), reprise dans AGENTS.md.
- SUIVI :
  - [ ] MR5 : `mes_routes.py creer` (Nominatim, pré-contrôle, états, tours) et `livrer` (PRÊTE ou INSTALLÉE seulement, pré-contrôle au `pack.toml` du pack, arbre de travail jetable, `--essai`, `--entete`), fiche et AGENTS.md en quatre gestes, skills réduits à ces commandes ; tests `test_mes_routes.py` ; essais réels en `--essai` : Corniche d'Or de l'Estérel créée (29,7 km) et livrée (29 500 m, 230 m au relief IGN).
