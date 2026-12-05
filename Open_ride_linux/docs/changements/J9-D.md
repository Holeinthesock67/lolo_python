# J9-D : désinstallation et préparation du dépôt privé

- PR : à venir ; audit : /mnt/project-files/audits/AUDIT_ECARTS_PRODUCTION_V6_2026-12-05.md (I2, I4, P5, T4, O2, § 4) ;
  procédure : docs/PASSAGE_EN_PRIVE.md ; version : 6.0.1
- CHANGELOG (section « Ajouté ») :
  - `scripts/desinstaller.sh` : désinstallation en une commande (`--essai` pour voir, `--jeu` pour mettre aussi le
    dossier du jeu à la corbeille après son archive datée) ; profils, séances, parcours, caches et `Cache/monde`
    ne sont jamais touchés. Chapitre 3 du LISEZMOI.
  - « Mettre à jour » et « Réinstaller OpenRide » marchent avec un dépôt GitHub privé grâce à un jeton en lecture
    seule posé sur le PC (`~/.config/openride/github-jeton`, ou `gh`), jamais écrit dans les journaux ; sans jeton,
    rien ne change, et un échec le dit en mots.
- SUIVI :
  - [ ] J9-D : désinstallation (`scripts/desinstaller.sh`) et dépôt privé préparé (jeton en lecture seule dans
    `Reinstaller-OpenRide` et `update.sh`, procédure `docs/PASSAGE_EN_PRIVE.md`) ; reste : jour J du passage en privé
    par le propriétaire, choix de la voie de CI.
