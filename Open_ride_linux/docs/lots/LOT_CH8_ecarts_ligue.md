# Lot CH8 – Ligue d'hiver : pause de la saison, calendrier, manche dans la séance conseillée

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Série CH : écarts au cahier relevés le 4 décembre (« Mettre la saison en pause », « Calendrier », manche de la semaine dans « Prochaine course ») | Python, GDScript | CH1, CH4a, CH5 | Petite | En revue (PR à venir) |

Demandé par le propriétaire le 4 décembre 2026 (« lance des lots pour les écarts », contrôle de la ligue du
plan `PLANNING_FIN_PROJET_2026-12-12.md`, écarts A, B et C). Plan : `docs/6.0/PLAN_SERIE_CH.md` §3.1 (pause),
§3.4 point 2 (maquette CH0 02 : actions « Calendrier » et « Mettre la saison en pause »), §3.5 (lien avec la
séance conseillée). Empilé sur CH5 (#1293) : mêmes fichiers. Rien sur le jeu installé avant la manche du
samedi 5 décembre.

**Quand le propriétaire s'en servira sur le vélo :** la pause pour un arrêt long (maladie, voyage) ; le
calendrier et « Lancer la manche » depuis la séance conseillée, chaque semaine de la saison 1, dès la fusion.

## 1. Ce que le lot fait

- **Core** (`league.py`, `session.py`) :
  - commande `league_pause` (`paused` vrai : `Season.pause`, faux : `Season.resume` ; au-delà de 4 semaines
    gelées en tout, la saison est close sans trophée) ; refusée sans saison, saison close, pendant une manche,
    déjà en pause ou pas en pause ; réponse `league` ; ligne `league_pause` du journal ;
  - champs `season.paused_weeks` et `season.calendar` du message `league` : résultat des 8 manches (place du
    cycliste, « s » simulée, « n » neutralisée, null à venir), très court pour tenir sous 4 096 octets avec le
    palmarès et la classique ; le lundi d'une manche se déduit de `start` et `paused_weeks`.
- **Engine** (`league_view_model.gd`, `menu_flow.gd`, `main.gd`, `ipc_client.gd`) :
  - écran de la ligue : « Calendrier » (fiche au focus : « Semaine 1 (30 nov.) · Course en tours : 2e, 20 pts »,
    « non courue, 0 pt (rivaux simulés) », « cette semaine », « à venir », puis la classique) et « Mettre la
    saison en pause » / « Reprendre la saison » (semaines gelées écrites, fiche qui explique la règle) ; manche
    grisée « saison en pause » ;
  - séance conseillée : « Lancer la manche N » (mode en détail) après « Lancer la course » quand la manche de la
    semaine reste à courir, ouvre l'écran Prêt de la manche ; « Prochaine course » écrit « ligue, manche N »
    quand aucune course n'est annoncée (une course annoncée garde sa date ; le conseil garde ses règles, rien
    n'est écrit dans `conseil.json`).
  - noms courts des manches et barème recopiés dans l'engine (`ROUND_SHORTS`, `POINTS`, comparés au core par
    `test_league_pause_calendar.py`) : le message n'a pas la place de les porter.

## 2. Recette

- Core : `test_league_pause_calendar.py` (calendrier, glissement après une pause, taille du message, pause et
  reprise par la séance, pause de plus de 4 semaines, refus pendant une manche, noms recopiés dans l'engine).
- Engine : `tests/unit/test_league_ecarts.gd`.
- Menus : scénario `menu_scenarios/ligue_ecarts.json`, captures `ch8_calendrier`, `ch8_pause`, `ch8_en_pause`,
  `ch8_conseil` (banc medium) à valider par le propriétaire.
- Sur le vélo : « Lancer la manche » depuis la séance conseillée, la semaine suivante.
