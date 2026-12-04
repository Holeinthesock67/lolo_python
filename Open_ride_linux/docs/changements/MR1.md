# MR1 : pack local « Mes routes », icône « Construire les routes » et fiche de procédure

- PR : #1271 ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md (et AGENTS.md) ; version : après 6.0
- CHANGELOG (section « Ajouté ») :
  - Icône « Construire les routes » sur le bureau : construit, contrôle et capture les nouvelles routes du pack local « Mes routes », une à une, puis prévient par une notification, un son et une fenêtre de bilan. Refuse de démarrer pendant le jeu, un banc ou le samedi de 9 h à 12 h.
  - Nettoyage du pack « Mes routes » à chaque clic et par `mes_routes.py nettoyer` : dossiers de travail, images des routes finies et des vieux passages, mondes des routes refusées ; pas de démarrage sous 20 Go libres.
- SUIVI :
  - [ ] MR1 : `scripts/mes_routes.py` (init, liste, garde, construire, installer), `scripts/install-icone-routes.sh`, fiche `docs/PROCEDURE_NOUVELLES_ROUTES.md` dont les commandes sont vérifiées par `core/tests/test_procedure_nouvelles_routes.py` ; premier passage réel sur le PC à faire après le plan C.
  - [ ] MR1 : catalogue des défauts de routes déjà rencontrés (`docs/CATALOGUE_DEFAUTS_ROUTES.md`), lu par le skill « revue-captures ».
  - [ ] MR1 : nettoyage du disque (demande du 4/12) : `mes_routes.py nettoyer [--essai] [--garder N]`, lancé au début et à la fin de chaque clic, contrôle des 20 Go libres.
