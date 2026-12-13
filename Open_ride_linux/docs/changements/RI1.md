# RI1 : réinstallation et carte locale (audit du 12/12)

- PR : à venir ; document : docs/INSTALLATION.md (§2, §5, §7) ; version : inchangée
- CHANGELOG (section « Corrigé ») :
  - « Réinstaller OpenRide » dit en fin de réinstallation si Docker est prêt pour la carte OpenStreetMap locale (« Construire les routes », routes à construire), sans jamais faire échouer la réinstallation.
  - Les copies des skills `nouvelle-route` et `revue-captures` (PC et disque externe) sont prises dans le dépôt, comme `install-desktop.sh` : une copie périmée du compte Claude ne passe plus avant.
  - Le workflow « Réinstaller OpenRide joint aux versions » peut joindre à une version déjà publiée un LISEZMOI pris sur une autre branche (`main`), pour rafraîchir celui de la v6.0.1 qui ne parle pas de Docker.
- SUIVI :
  - [ ] RI1 : `etat_carte_locale` et `sources_skills` (dépôt d'abord) dans scripts/Reinstaller-OpenRide (REVISION 8), entrée `lisezmoi_depuis` de .github/workflows/openride-reinstaller.yml ; tests dans core/tests/test_reinstaller.py. Après fusion : relancer le workflow avec `v6.0.1` et `main` (accord du user).
