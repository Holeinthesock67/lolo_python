# HR1 : historique redemandé quand sa réponse se perd

- PR : à venir ; constat : banc des menus de la CI du 6/12 (`historique_ftp`, souris, écran Historique vide 107 s) ;
  version : 6.0.1
- CHANGELOG (section « Corrigé ») :
  - Historique : si la liste des séances n'arrive pas (réponse perdue pendant un gel de l'image), le jeu la redemande
    toutes les 10 s, 6 fois au plus, au lieu de rester sur « Chargement… ».
- SUIVI :
  - [ ] HR1 : `list_history` relancée sans réponse (comme `league_status`), test instable `historique_ftp` du banc des menus.
