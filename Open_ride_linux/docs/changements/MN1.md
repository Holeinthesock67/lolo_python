# MN1 : menu de la 6.0.1 (réglages du monde ouvert cachés, attribution OpenStreetMap, équipe écrite)

- PR : à venir ; audit des écarts vers la production du 5/12 (D2, L2, A1) ; version : 6.0.1
- CHANGELOG (section « Modifié ») :
  - Réglages › Avancé : « Télécharger les cartes » et « Cache du monde » ne sont plus au menu (sans effet depuis le
    retrait du monde ouvert). Les clés `open_world.network` et `open_world.cache_max_gb` restent lues dans
    `config.toml` (réglages fins) ; `~/OpenRide/Cache/monde` n'est pas touché.
  - Écran du départ : ligne « Routes et décor : © contributeurs OpenStreetMap, licence ODbL » en bas, dès qu'un
    parcours est affiché (les crédits à l'écran étaient partis avec le monde ouvert, W12b).
  - Ligue d'hiver, classement : l'équipe de chaque rival est écrite (« Brume », « Granit »…) à côté de sa pastille
    de couleur, à la place du caractère (choix du propriétaire du 5/12) ; le caractère reste écrit sur le podium.
- SUIVI :
  - [ ] MN1 : réglages du monde ouvert cachés, attribution OSM au départ, équipe écrite au classement ; banc des menus et captures validées.
