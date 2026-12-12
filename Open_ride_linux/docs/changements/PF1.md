# PF1 : limiteurs de performance du moteur (audit du 12/12)

- PR : à venir ; demande du propriétaire du 12/12 (« corrige tout » après l'audit
  `AUDIT_MOTEUR_GRAPHIQUE_PERF_2026-12-12.md`) ; version : 6.0.2 ou suivante
- CHANGELOG (section « Corrigé ») :
  - Le halo lumineux (glow) ne clignote plus toutes les 20 à 40 s en high : un effet dont la coupe ne fait rien
    gagner n'est plus coupé de la séance ; sous forte charge, la brume volumétrique du high passe en brume légère.
  - Les menus, l'écran Prêt et le bilan ne sont plus redessinés 30 fois par seconde : seulement quand leur contenu
    change (pastilles des appareils 4 fois par seconde au plus). Le classement de la ligue n'est plus reconstruit.
  - Le HUD ne remet plus en forme ses valeurs inchangées ; l'encart des bots et le profil d'altitude ne sont
    redessinés que s'ils changent ; la fenêtre des tuiles est recalculée tous les 10 m au lieu de chaque image ;
    l'ombre des nuages et l'horizon ne reposent leurs paramètres qu'au changement.
  - Sous un menu plein écran (hors chargement), le décor du fond est dessiné à 30 images/s.
- SUIVI :
  - [ ] PF1 : `load_guard.gd` (USELESS_GAIN_MS, effet « brume »), `render_quality.gd` (`apply_volumetric`),
    `main.gd` (`_flush_menu` par empreinte, `_cap_menu_fps`), `detail_card.gd`, `hud_view.gd`, `banner.gd`,
    `menu_view.gd`, `world_streamer.gd` (WINDOW_STEP_M), `living_world.gd`, `horizon_view.gd` ; tests
    `test_load_guard.gd` ; banc PC low/medium/high en paire main/branche à passer (menus, bilan, course avec bots).

Correctif : après un changement, le menu est encore redessiné 4 fois, le temps que la mise à l'échelle du bilan (`SummaryView.fit`) converge (capture du bilan en 1280x720 low).
