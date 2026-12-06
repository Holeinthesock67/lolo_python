# EN1c : critères de l'essai d'endurance court (mémoire depuis la manche 5, saccades de transition à part)

- PR : à venir ; analyse : statut/ANALYSE_EN1_COURT_MEMOIRE_SACCADES_2026-12-06.md (dossier du projet) ; décision du
  propriétaire du 6/12 ; version : outil de banc seulement, aucun changement du jeu
- CHANGELOG (section « Modifié ») :
  - Essai d'endurance à blanc (`essai_endurance.py --court`) : pentes de mémoire de Godot et vidéo jugées depuis la
    manche 5, saccades des changements de manche listées à part ; seuils inchangés, essai complet inchangé.
- SUIVI :
  - [ ] EN1c : critères de l'essai court (mémoire depuis la manche 5, saccades de transition à part).
  - [ ] 6.0.1, mémoire en Course : la mémoire statique de Godot monte de ~2,5 Mo/min pendant une Course de 25 min
    (essai complet du 29/11, ~60 Mo par course, rendus à la fermeture du jeu) ; cause à mesurer (compteurs d'objets,
    de ressources et de nœuds orphelins de Godot pendant une Course longue).
  - [ ] 6.0.1, vélodrome : gel de 3,5 à 5,8 s à la première épreuve de piste (31 puis 10 pipelines de rendu
    compilés) ; préchauffer les pipelines de la salle pendant le chargement, comme les portiques du Grand Prix.
