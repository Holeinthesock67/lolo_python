# OpenRide Linux – consignes pour les agents

Les consignes complètes du projet sont dans `CLAUDE.md` (même dossier) : elles valent pour tout agent (Claude Code, Antigravity ou autre). Réponds en français.

## Sauvegarder, réinstaller, réparer

Pour toute demande de sauvegarde, de réinstallation, de retour à une version précédente, de restauration d'un profil ou de remise des skills, suis **`docs/PROCEDURE_IA_REINSTALLATION.md`** pas à pas (lot J9-R5). Ses interdits passent avant tout le reste :

- ne jamais modifier, déplacer ni effacer `~/OpenRide/Cache/monde` ;
- ne jamais effacer une sauvegarde sans l'accord écrit du propriétaire ;
- ne rien supprimer avant que la sauvegarde soit vérifiée ;
- ne jamais mettre de données du joueur en ligne ni dans le dépôt (nom, domicile, Wi-Fi, matériel, poids, FTP, fichiers FIT ou GPX réels) ;
- en cas de doute, s'arrêter et demander.

Toutes les données du jeu sont dans `~/OpenRide` (dossier unique, lot J9-R4) ; le seul module qui dit où elles sont est `core/src/openride_core/install_paths.py`.
