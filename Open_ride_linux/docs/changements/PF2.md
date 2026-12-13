# PF2 : course à 11 bots moins lourde pour le core, banc des effets d'écran du dessin animé

- PR : à venir ; audit : `AUDIT_QUALITE_PERF_EN_JEU_2026-12-12` (fil du 12/12) ; version : 6.0.2
- CHANGELOG (section « Modifié ») :
  - Courses à beaucoup de coureurs : le calcul de chaque pas est plus court (placement des coureurs lointains non
    examiné, vitesse d'équilibre du Grand Prix calculée plus vite), sans aucun changement de comportement.
- SUIVI :
  - [ ] PF2 : `draft._near_runners` (tri par distance avant `lane_target`, `side_guard`, `blocked_by`), termes
    constants d'`equilibrium_speed` sortis de la dichotomie (mêmes flottants), test `test_draft_proches.py`
    (40 champs tirés au hasard, placement identique pas à pas) ; variantes `toon_*` de `cout_rendu.py` (un effet
    d'écran retiré ou allégé à la fois en dessin animé) ; banc PC `rPF2` à passer, puis course de contrôle :
    ligne `Perf` du core en Grand Prix à 11 bots (3,1 à 4,0 ms de pas médian le 12/12).
