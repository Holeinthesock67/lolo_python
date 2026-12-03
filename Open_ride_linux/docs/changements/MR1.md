# MR1 : pack local « Mes routes », icône « Construire les routes » et fiche de procédure

- PR : #1271 ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md (et AGENTS.md) ; version : après 6.0
- CHANGELOG (section « Ajouté ») :
  - Icône « Construire les routes » sur le bureau : construit, contrôle et capture les nouvelles routes du pack local « Mes routes », une à une, puis prévient par une notification, un son et une fenêtre de bilan. Refuse de démarrer pendant le jeu, un banc ou le samedi de 9 h à 12 h.
- SUIVI :
  - [ ] MR1 : `scripts/mes_routes.py` (init, liste, garde, construire, installer), `scripts/install-icone-routes.sh`, fiche `docs/PROCEDURE_NOUVELLES_ROUTES.md` dont les commandes sont vérifiées par `core/tests/test_procedure_nouvelles_routes.py` ; premier passage réel sur le PC à faire après le plan C.
  - [ ] MR1 : catalogue des défauts de routes déjà rencontrés (`docs/CATALOGUE_DEFAUTS_ROUTES.md`), lu par le skill « revue-captures ».
