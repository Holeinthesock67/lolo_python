# MR9 : plus de moto qui touche un cycliste à l'écran

- PR : à venir ; document : docs/OUTILS_DE_TEST.md (rejeu des contacts) ; version : 6.0.1
- CHANGELOG (section « Corrigé ») :
  - Une moto pouvait toucher un cycliste du décor ou le cycliste à l'écran (banc de la Corniche d'Or de l'Estérel, 8 décembre : 19 images « moto / core ») : le registre de la chaussée garde maintenant une marge en travers entre un véhicule et un cycliste du décor, un petit écart derrière un véhicule devant le cycliste, et envoie à l'engine la vitesse corrigée d'un véhicule poussé devant le cycliste.
- SUIVI :
  - [ ] MR9 : `road_space.VEHICLE_MARGIN_WIDTH_M` (0,25 m, véhicule et usager non coureur), `VEHICLE_MARGIN_LEN_M` (0,3 m, coureur et véhicule) ; `session._road_space_step` écrit `step_mps` d'un véhicule corrigé ; tests `test_road_space.py`. Rejeu `contacts_replay` + `rejeu_contacts.gd` sur la Corniche d'Or (45 à 75 km/h, 0 et 4 bots) : 222 images de contact « moto / cycliste » à 70 km/h avant, 0 après pour les véhicules ; reste 5 images « core / core » à 75 km/h avec 4 bots (cyclistes du décor entre eux, hors banc).
