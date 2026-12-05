# BD1 : banc des menus, attente du décor du départ non comptée

- PR : #1301 ; banc seul (engine/tests/menu_bench.py), aucun changement du jeu ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Banc des menus : l'attente du décor du départ n'est plus comptée dans le délai d'une étape du journal du core
    (voie souris des bancs menus-medium du PC : rCM1 du 5/12, rMENUS1224 du 30/11) ; le scénario `qualite` garde la
    qualité high de son en-tête malgré `--qualite`.
- SUIVI :
  - [ ] BD1 : banc des menus, décor du départ attendu jusqu'à 90 s hors délai des étapes, `qualite` en high sous `--qualite medium`.
