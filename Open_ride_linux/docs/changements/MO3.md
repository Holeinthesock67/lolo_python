# MO3 : monde ouvert retiré (générateur, format « monde vivant », IPC)

- PR : à venir (nettoyage du code mort du 4/12, lots CM3 et MO3) ; version : 6.0
- CHANGELOG (section « Retiré ») :
  - Monde ouvert retiré (décision du 4/12, qui remplace celle du 30/11 de garder le générateur) : générateur `openride_compiler.worldgen` (graphe, carrés, tuiles vectorielles, garde-fou d'altitude, sol de la balade, sonde réseau, mesures ; commandes `world-measure`, `world-prefetch`, `openride-worldgen*`), lecture du format « monde vivant » (`live_route.py`, `live_world.gd`, parties de route, tuiles réécrites, amorces de carrefours, décor prolongé), commandes `world_map`, `world_regions` et `world_pin`, `hello_ack.config.open_world_dir`, `last_choices.open_world`, clés du générateur dans `[open_world]` (ignorées si présentes : `horizon_m`, `offer_m`, `lock_m`, `preview_m`, `recenter_m`, `prefetch_history`, `prefetch_radius_km`).
  - Gardés : globe et sélecteur de parcours (lot SP1), recherche de lieux (`world_search`, bases locales `region-add`, `region-list`, `cache-info`), réglages `[open_world] cache_dir`, `network`, `cache_max_gb`, et toute la chaîne des parcours compilés (relief, biomes, eau, ponts, tunnels, packs de routes).
  - CM3 : restes IPC et de configuration du monde ouvert (`PENDING_MODES` vide, champ `open_world` de `state` et `world_status` retirés du serveur et de l'engine).
- SUIVI :
  - [x] Monde ouvert retiré, globe et recherche de lieux gardés (CM3, MO3).
