# RS1 : rendu sur le processeur signalé

- PR : à venir ; cahier : docs/lots/LOT_RS1_rendu_logiciel_signale.md ; version : 2.0
- CHANGELOG (section « Ajouté ») :
  - Si la carte graphique ne répond pas et que l'image est dessinée par le processeur (jeu à une image par seconde), une fenêtre le dit et demande de redémarrer le PC. Le journal note aussi chaque minute la mémoire du PC et celle d'OpenRide, et la version du pilote NVIDIA.
- SUIVI :
  - [ ] Rendu logiciel signalé (lot RS1, lanceur seul, sans contrat) : `system_probe.py`, ligne « Using Device » de Godot lue par `launcher._pump`, fenêtre « redémarrez le PC » si llvmpipe hors banc ou CI ; lignes `[mémoire]` (60 s) et `[gpu]` (pilote NVIDIA, versions noyau et bibliothèques comparées). Origine : essai du 2/12, deux lancements sur llvmpipe. Recette PC : `RECETTE_RS1`.
