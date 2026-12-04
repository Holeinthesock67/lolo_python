# J9-R1, J9-R2, J9-R3 : réinstaller OpenRide après un crash, grosse sauvegarde sur disque externe

- PR : à venir ; cahier : docs/lots/LOT_J9_installeur_fichier_unique.md §5 (PR #1272) ; version : 6.0
- CHANGELOG (section « Ajouté ») :
  - Programme « Réinstaller OpenRide » (icône du bureau, racine du disque externe, pièce jointe des versions
    GitHub) : réinstalle le jeu depuis GitHub, depuis le disque externe ou depuis l'archive du PC, à la version
    choisie (retour en arrière possible), avec Python, les bibliothèques et Godot aux versions figées
    (`versions.toml`, `requirements-figees.txt`), remet les profils, fait une vérification courte et dit en mots
    « Tout est bon, vous pouvez rouler » ou quoi faire. Rien n'est effacé, `Cache/monde` n'est jamais touché.
  - Icône « Sauvegarder tout sur le disque externe » : copie complète datée de tout OpenRide (profils, jeu,
    parcours, thèmes, paquet, caches) sur un disque ext4, incrémentale, taille montrée avant, bilan en mots ;
    proposée avant chaque mise à jour quand le disque est branché.
  - Sauvegarde rapide des données du joueur à chaque lancement par l'icône, à chaque mise à jour et avant une
    réinstallation (10 gardées) ; copies de profils « avant la mise à jour » portées de 3 à 10.
  - LISEZMOI complet en 11 chapitres (`docs/INSTALLATION.md`, copié en `LISEZMOI.txt` sur le disque).
- SUIVI :
  - [ ] J9-R1 à R3 : « Réinstaller OpenRide », grosse sauvegarde sur disque externe, sauvegardes rapides au
    lancement, LISEZMOI ; répétition sur dossier vierge réussie dans le cloud ; reste au PC : icône, vrai disque
    ext4, séance courte (file des bancs).
