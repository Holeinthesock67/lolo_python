# PC2d : Irohazaka, Corniche basque et Tour de Madère est après le contrôle final (plan C, suite)

- PR : « Plan C suite » (après #1248, contrôle final rPLANC du 3/12) ; version : 6.0
- CHANGELOG : Irohazaka finit au plateau d'Akechidaira (7,6 km, 440 m), sans le tunnel vers le lac Chūzenji.
- SUIVI :
  - [ ] PC2d : Irohazaka refusée (715 m au lieu de 440 m, pente de 63 %) : le tunnel après Akechidaira écartait l'altitude du GPX du MNT de plus de 50 m sur 8 % des points, le compilateur prenait alors le MNT pour toute la route (relief au-dessus du tunnel, bruit des 48 lacets). Arrivée déplacée à Akechidaira : 7 591 m, 441 m, pente maximale 12,3 %, altitude du GPX gardée (mesuré dans le cloud avec la réponse OpenStreetMap du cache du PC).
  - [ ] PC2d : Corniche basque et Madère n'avaient pas de défaut de sol : le contrôle du sol des 24 routes tournait dans un seul Godot et a fini sur son délai de 30 min pendant la Corniche (Madère jamais contrôlée, « compte absent »). Le passage final contrôle maintenant le sol route par route (un délai chacune) ; le journal d'un délai dépassé reste lisible (plus de `b"…"`). `hors_paquet` retiré des deux recettes.
  - [ ] PC2d : Madère au km 30 : 5 tuiles en attente pendant 25 s (route et décor à l'image, chargées 1,4 km plus loin). Le tour visuel écrit désormais les clés des tuiles en attente (`pending_keys` dans `points.json`, verdict de `plan_c_tour.py`) pour trancher au passage ciblé `scripts/file_bancs/plan_c_suite.toml`.
