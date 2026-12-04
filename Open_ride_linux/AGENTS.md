# OpenRide Linux : consignes pour les agents (Antigravity, Gemini, Codex ou autre)

Les règles du projet sont dans `CLAUDE.md` (langue française, architecture, tests, Git, vie privée) : elles valent
pour tout agent, pas seulement pour Claude Code. Lire `CLAUDE.md` avant de coder.

## Créer de nouvelles routes

Suivre `docs/PROCEDURE_NOUVELLES_ROUTES.md` (lot MR1) : recettes dans le pack local `~/OpenRide/MesRoutes/`, hors du
dépôt, sans PR. Commandes principales, depuis `Open_ride_linux/` :

- `python3 scripts/mes_routes.py liste` : ce qui est à construire, à installer, et l'état de chaque route ;
- `python3 scripts/mes_routes.py construire --essai` : vérifie que le PC est libre, sans rien lancer ;
- `python3 scripts/mes_routes.py construire` : ce que fait l'icône « Construire les routes ».

Règles qui ne se discutent pas : points publics seulement, deux tours de correction au plus, rien le samedi de 9 h
à 12 h ni pendant que le jeu ou un banc tourne, jamais `~/OpenRide/Cache/monde`, aucune donnée personnelle dans le
dépôt (domicile, traces réelles, noms, poids, FTP, Wi-Fi, adresses Bluetooth, trainer). Aucune fusion sans le go
écrit du propriétaire.
