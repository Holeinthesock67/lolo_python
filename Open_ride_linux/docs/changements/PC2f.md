# PC2f : Tromsø, Cabo de Gata et Lyon après la non-régression rPLANC6 (plan C)

- PR : à numéroter ; version : 6.0
- CHANGELOG : rien pour le joueur tant que les routes du monde ne sont pas livrées.
- SUIVI :
  - [ ] PC2f : routes voisines (couche `roads`) découpées par tronçon sur les points arrondis au centimètre, tels qu'écrits (`osm_layers.road_pieces`) : un bout de ligne à 0,2 mm du milieu de deux échantillons ne change plus de tronçon entre la construction et `verify` (Fjords de Tromsø, refus « format » de rPLANC6).
  - [ ] PC2f : `pack-check`, contrôle « eau » : rivière en surface (format 1.10) jugée sur sa surface locale (`outer_y`, 4 sommets les plus proches) et non sur la médiane `level_y` (Route du Cabo de Gata, route 2,7 m au-dessus de l'eau mais « dessous » pour la médiane).
  - [ ] PC2f : sol aux tunnels de Lyon (+1,02 m) et de Tromsø (+0,24 m) dans rPLANC6 : cause #1277 (découpe des tunnels aux jointures en virage), absente de la tête jouée ; contrôle du sol rejoué sur les mêmes mondes avec main 7a60cf72 : 18 vérifications, 0 échec.
  - [ ] PC2f : passage ciblé `scripts/file_bancs/plan_c_pc2f.toml` (rPLANC7) : Tromsø, Cabo de Gata, Lyon, plus le rejeu de la Corniche et de Madère avec #1277.
