# CI1 : CI et bancs dosés selon le risque

- PR : à venir ; cahier : aucun (décision du propriétaire du 4 décembre 2026, qui remplace « pas d'allègement » du 26 novembre) ; version : 6.0
- CHANGELOG (section « Modifié ») :
  - Outillage seul, rien ne change dans le jeu : une PR ordinaire passe des contrôles rapides ; la suite complète
    tourne sur chaque train et avant chaque fusion ; le banc PC est réclamé d'office quand l'engine, le pilote du
    trainer ou la physique sont touchés.
- SUIVI :
  - [ ] CI1 : `scripts/niveau_ci.py` (niveau rapide ou complet, règle du banc PC), job « niveau de la CI et banc PC »,
    niveau rapide (ruff, compilation 3.11, tests courts + tests liés aux changements sur 2 machines, job engine si
    rendu ou contrat touchés), job « suite complète (avant fusion) » vert seulement au niveau complet (train, main,
    lundi, étiquette `suite-complete`, outillage des tests changé), étiquette `banc-pc-requis` et entrée de la file
    des bancs dans le résumé du run ; `OPENRIDE_TESTS_SELECTION` dans `isolation_tests.py`. Test test_niveau_ci.py.
