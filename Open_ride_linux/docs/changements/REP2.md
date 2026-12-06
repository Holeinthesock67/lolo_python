# REP2 : répétition fiable et trous du banc des menus

- PR : à venir ; version : 6.0.0 (outils de test ; dans le jeu, seule la lecture de la surcharge de l'équilibrage du Cyber-Rogue)
- CHANGELOG (section « Corrigé ») :
  - Banc des menus : la répétition de l'essai (`essai_dimanche`) remet l'échauffement de 10 min du vrai profil,
    passe l'écran de première ouverture de la Collection s'il vient (nouvelle étape `si_ecran`), lit la Ligue
    quel que soit le jour (saison en cours, manche faite ou à courir) et teste le relief à 150 % sur l'Alpe d'Huez
    par Parcours (monde ouvert retiré) ; la répétition du samedi passe l'échauffement par Z court.
  - Nouvelle recette `rogue_tunnels` (nommée par `--scenario`, hors CI) : salle Diesel forcée par une surcharge de
    l'équilibrage dans le HOME du banc, tunnels de cadence capturés ; `fichier` + `motif` lit le journal de séance ;
    en-tête `recette`. Ligue d'hiver jouée au Click, au clavier et à la souris.
  - Cyber-Rogue : la run du jeu lit enfin la surcharge facultative `~/OpenRide/rogue_balance.toml` (lot R7), comme
    `rogue_sim` ; sans ce fichier (cas normal), rien ne change ; fichier illisible : table embarquée et avertissement.
- SUIVI :
  - [ ] Répétition et recettes du banc des menus à jour (lot REP2) : `si_ecran`, `fichier` + `motif`, `recette`,
    `rogue_tunnels`, `ligue_hiver` sur trois voies.
