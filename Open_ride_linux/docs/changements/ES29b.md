# ES29b : répétition sur un vrai profil sans recalcul de 5 minutes

- PR : à venir ; répétition du 28 novembre ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Banc des menus, `--profils-source` : les caches du profil (`.cache`, courbe de puissance et historique) sont copiés avec lui et remis sur le dossier copié. Sans eux, le core redécodait les 120 FIT au premier accueil et saturait 5 minutes, ce qu'un joueur ne voit jamais. Les fiches `.json` des parcours de `--parcours` sont copiées aussi. Scénario `essai_dimanche` : Course sur le Récif des tortues (le Circuit des Prés est réservé au Grand Prix), Cyber-Rogue suivi par des captures toutes les 5 minutes.
- SUIVI :
  - [ ] ES29b : `remap_profile_caches`, fiches `.json` des parcours, scénario `essai_dimanche` corrigé.
