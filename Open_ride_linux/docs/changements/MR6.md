# MR6 : « Mettre à jour » installe les routes livrées qui manquent

- PR : à venir ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md ; version : 6.0.1
- CHANGELOG (section « Ajouté ») :
  - À la fin de « Mettre à jour », les routes livrées avec le jeu qui manquent (pack jamais installé, route ajoutée à un pack) sont installées comme par Contenus → Installer ; une panne de carte ne fait pas échouer la mise à jour. Commande `openride-core routes-livrees [--essai]`.
- SUIVI :
  - [ ] MR6 : `contents.install_missing_packs`, `openride-core routes-livrees`, étape de `scripts/update.sh` (`OPENRIDE_NO_ROUTES`) ; tests `test_routes_livrees.py` ; essai `--essai` sur le PC le 8/12 : Routes du monde et Tours célèbres à compléter.
