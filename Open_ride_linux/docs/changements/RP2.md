# RP2 : maisons jugées au relief roulé (×1,5) à la compilation

- PR : #1250 (avec RP1) ; cadrage : statut/ANALYSE_IMPACT_OW_2026-11-28.md §1.3 ; version : 6.0.0
- CHANGELOG (section « Modifié ») :
  - Les maisons des parcours réels sont jugées au relief affiché de 150 % (et non plus 250 %) : moins de maisons
    retirées dans les villages en pente, seules celles dont le socle dépasse 1,5 m à l'écran disparaissent.
    Les couches des parcours compilés (Cols célèbres, Tour du lac d'Annecy) sont à recompiler.
- SUIVI :
  - [ ] `building_simplify.py` `DISPLAY_RELIEF_K` 2,5 → 1,5, test de concordance avec le défaut du core (lot RP2).
