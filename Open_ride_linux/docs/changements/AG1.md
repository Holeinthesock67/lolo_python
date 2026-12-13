# AG1 : corrections de l'audit général de cohérence du 12 décembre

- PR : à la fusion ; rapport : audit général de cohérence du 12/12 (fichiers du projet) ; version : inchangée
- CHANGELOG (section « Corrigé ») :
  - Le rappel de la ligue (samedi 18 h, dimanche midi) est remis à chaque installation et à chaque réinstallation ; le bilan de « Réinstaller OpenRide » dit en mots s'il est en place. Avant, un PC réinstallé le perdait sans le dire.
  - Les skills `nouvelle-route` et `revue-captures` copiées dans `~/OpenRide/Outils/skills` et sur le disque externe sont la copie la plus récente, entre le dépôt et le compte Claude synchronisé : une seule règle pour l'installation et la sauvegarde.
  - Contrat IPC : révisions 1.44 à 1.52 numérotées (registre en attente depuis le 29/11) ; commandes et messages du monde ouvert marqués retirés.
  - LISEZMOI, fiche IA et procédure du passage en privé : script d'envoi des captures propre au PC, rappel de la ligue, `mes_routes.py livrer` impossible avec le seul jeton en lecture seule.
- SUIVI :
  - [ ] AG1 : `scripts/install.sh` étape 8 (`install-rappel-ligue.sh`, non bloquant, `OPENRIDE_NO_RAPPEL=1`), `Reinstaller-OpenRide` REVISION 9 (`etat_rappel_ligue`, `sources_skills` = plus récente), `install-desktop.sh` (même règle), `numeroter_revisions.py --ecrire` (1.44 PE1 à 1.52 MO3), `ipc_v1.md` (monde ouvert retiré), docs. Tests : `core/tests/test_reinstaller.py` (3 tests AG1). À recetter sur le PC : `scripts/install.sh` puis `systemctl --user list-timers openride-rappel-ligue.timer`.
