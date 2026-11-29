# MC1 : plus de pic mémoire du core en fin de séance

- PR : à venir ; cahier : aucun (analyse `statut/ANALYSE_MEMOIRE_CORE_ENDURANCE_2026-11-29.md` du projet) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Fin de séance : le core ne relit plus en entier le FIT de la séance précédente quand son journal est là
    (records du bilan et trophées de la Collection le lisaient tous les deux en même temps : +570 Mo pour une
    séance de 2 h). Un seul de ces calculs à la fois, et la mémoire est rendue au système après.
- SUIVI :
  - [ ] MC1 : `power_curve.session_entries` n'ouvre plus le FIT d'une séance qui a son journal (nom à la minute
    du premier relevé), un seul calcul à la fois (verrou), `release_heap` après un calcul ; tests
    `test_power_curve_memoire.py`.
