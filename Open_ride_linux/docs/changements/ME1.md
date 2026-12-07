# ME1 : compteurs d'objets de Godot pour la mémoire en Course

- PR : à venir ; analyse : statut/ANALYSE_EN1_COURT_MEMOIRE_SACCADES_2026-12-06.md (§3, point 4b) ; version : 6.0.1 ;
  outil de mesure seulement, rien ne change dans le jeu (sonde éteinte par défaut)
- CHANGELOG (section « Modifié ») :
  - Sonde de performance (`--perf-probe`) : colonnes `obj_total`, `resources`, `orphans` (objets, ressources et nœuds
    orphelins de Godot) ; essai d'endurance : `--manches N` arrête la saison après N manches.
- SUIVI :
  - [ ] ME1 : mesure de la mémoire statique de Godot en Course de 25 min (`essai_endurance.py --native --phase saison
    --manches 1`), sur le PC après la nuit du 6 au 7/12 ; cause à nommer d'après la dérive des compteurs.
