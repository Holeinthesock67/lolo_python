# DW1 : watts économisés à l'abri plausibles (audit du drafting du 12 décembre)

- PR : à venir ; rapport : /mnt/project-files/audits/AUDIT_DRAFTING_WATTS_2026-12-12.md ; version : 6.0.2
- CHANGELOG (section « Corrigé ») :
  - Les watts économisés à l'abri (« −X W » du HUD, kJ du bilan) ne dépassent plus la puissance qu'il faudrait
    pédaler seul (descente derrière un camion : « −865 W » devient « −562 W ») et sont donnés aux pédales.
  - Un seul seuil « à l'abri » pour le HUD, les watts et le bilan ; le temps dans la roue ne compte plus à l'arrêt ;
    le journal porte l'abri de la physique (aspiration d'un véhicule qui double comprise).
  - Ressenti « ftms » : l'abri ressenti tient compte du vent ; Grand Prix : le vent contraire entre dans les watts
    économisés.
- SUIVI :
  - [ ] DW1 : watts économisés bornés et aux pédales, seuil d'abri unique, journal = physique, tests de plausibilité
    (`core/tests/test_draft_plausibilite.py`).
