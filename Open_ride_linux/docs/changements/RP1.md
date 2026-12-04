# RP1 : relief affiché à 150 % par défaut (relief perçu, version courte, lot 1)

- PR : à venir ; cadrage : statut/ANALYSE_IMPACT_OW_2026-11-28.md §1.3 et §3.5 (repli « 150 % fixe ») ; version : 6.0.0
- CHANGELOG (section « Modifié ») :
  - Le relief affiché par défaut passe de 250 % à 150 % (Options › Graphismes › Relief exagéré), valeur gardée par le
    propriétaire après l'essai du 2 décembre sur Alpe d'Huez. La physique, la résistance du trainer et la pente du HUD
    ne changent pas. Un réglage déjà choisi au menu est gardé.
- SUIVI :
  - [ ] Relief affiché ×1,5 par défaut dans le core (`config.py`) et l'engine (`engine_args.gd`), bancs, vitrines et
    contrôles du sol au même relief que la séance ; test de concordance core/engine dans `test_settings.py` (lot RP1).
