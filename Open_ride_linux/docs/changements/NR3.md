# NR3 : pré-contrôle complété après le bilan des échecs de création des routes

- PR : « Pré-contrôle des routes : repassage, relief lu, densité du décor (NR3) » ; cahier : docs/lots/LOT_NR3_retour_echecs_routes.md ; version : après 6.0 (outil, aucun changement du jeu)
- CHANGELOG (section « Ajouté ») :
  - `route-precheck` signale une route qui repasse sur elle-même à une autre altitude (hors ponts et tunnels) et dit quel relief a été lu (alerte si IGN ou FABDEM s'est replié).
  - `route-prefetch --layers` précharge les mêmes couches que la construction de nuit, et mesure la densité du décor (maisons et végétation par km, taille du monde par km) avec une alerte au-delà de seuils provisoires ; `--out` écrit les rapports.
- SUIVI :
  - [ ] NR3 : contrôles `repassage`, `relief`, `densite` et option `--layers` (module `compiler/src/openride_compiler/route_precheck.py`), issus du bilan des 16 échecs du 28/11 au 3/12. Seuils de densité à calibrer sur les routes du plan C.
