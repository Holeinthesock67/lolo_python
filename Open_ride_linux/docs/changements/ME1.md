# ME1 : liste des parcours redemandée après un échec

- PR : à venir ; cahier : aucun (défaut relevé à la répétition de l'essai du 28 novembre) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - L'écran Parcours (et la liste des entraînements) redemande la liste au core toutes les 5 s après un échec au
    démarrage : « Liste des parcours indisponible — core sans réponse » disparaît dès que le core répond de nouveau,
    sans relancer le jeu.
- SUIVI :
  - [ ] ME1 : liste des parcours ou des entraînements restée sans réponse redemandée seule (`menu_flow.LIST_RETRY_S`,
    action `relist` de main.gd), test `engine/tests/unit/test_relance_listes.gd`.
