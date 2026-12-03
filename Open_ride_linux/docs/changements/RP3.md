# RP3 : caméra un peu plus marquée en pente (relief à 150 %)

- PR : à venir (après le banc de RP1-RP2) ; version : 6.0.0
- CHANGELOG (section « Modifié ») :
  - En montée, la route paraît un peu plus raide à l'écran : le regard suit moins la pente (la rampe monte davantage
    dans l'image) et le champ de vision se resserre dès 7 % environ, comme avec l'ancien relief à 250 %.
- SUIVI :
  - [ ] `camera_views.gd` : CAMERA_PITCH_FOLLOW 0,5 → 0,4, FOV_FULL_PITCH_DEG 10 → 6 ; test dans
    `test_visual_grade_scale.gd` ; captures `vitrine_pente.gd` à valider (lot RP3).
