# CM2 : fonctions jamais appelées retirées

- PR : à venir (nettoyage du code mort du 4/12) ; version : 6.0
- CHANGELOG (section « Retiré ») :
  - Code mort (relevé du 4/12, vulture et recherche de références) : 17 fonctions Python (`terrain._triangles`, `_sync_edges` du compilateur et du core, `osm_layers.compute_contour_min_y`, `draft.wheel_ahead`, `gpx.read_gpx`, `contents.install_cols`, `ftms.cmd_stop`, `ftms.cmd_pause`, `physics.kinetic_energy`, `powerups.effect_spec`, `progression.level_count`, `audit_dependances.fetch_latest`, `file_bancs.par_risque`) et 14 fonctions GDScript jamais appelées ; restes du lot IM1 dans `session.py` (`_fill_wtf_frame`, `_fill_track_frame`, `_fill_survivor_frame`, `_fill_grandprix_frame`), les tests passent par `game_modes.BY_ID[mode].fill_frame`.
- SUIVI :
  - [x] Nettoyage du code mort, fonctions jamais appelées (CM2).
