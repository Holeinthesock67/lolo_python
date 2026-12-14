# OpenRide Linux : consignes pour Gemini

Ce fichier est lu par Gemini CLI et Antigravity au démarrage. Les règles sont celles de tous les agents :

@AGENTS.md

Si l'import ci-dessus n'est pas suivi par ton outil, ouvre `AGENTS.md`, puis `CLAUDE.md`, avant toute action.

## Pour créer une route

1. Lis `docs/PROCEDURE_NOUVELLES_ROUTES.md` en entier (elle remplace les skills de Claude).
2. Lis `docs/CATALOGUE_DEFAUTS_ROUTES.md` avant de choisir les lieux, et `docs/skills/revue-captures/SKILL.md` avant
   de relire des images.
3. Toutes les commandes se lancent depuis `Open_ride_linux/`, avec `python3 scripts/mes_routes.py …`. N'écris ni
   script de remplacement, ni requête directe vers Nominatim, Overpass ou Geofabrik : les commandes le font.
4. Réponds au propriétaire en français, en phrases simples, sans coordonnées (un point se désigne par son numéro et
   son nom de lieu).

Pour l'essai de la procédure avec un agent autre que Claude : `docs/ESSAI_AGENT_GEMINI.md`.
