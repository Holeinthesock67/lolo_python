# Procédure de finition des « Routes du monde » (plan C, lot PC5)

Décision du propriétaire du 27 novembre : la finition des routes réelles du pack « Routes du monde » est faite par
Claude dans les fils de construction, **jamais dans le jeu**. Ce qu'il propose est écrit dans la recette `.toml`,
relu comme un diff, puis repassé dans les contrôles automatiques, qui gardent le dernier mot. Le propriétaire choisit
les routes et valide les captures.

## Chaîne d'une route

| Étape | Qui | Outil | Sortie |
| --- | --- | --- | --- |
| 1. Recette provisoire | Claude (cloud) | `route_packs/routes_du_monde/<id>.toml`, sans `ref_length_m` ni `ref_gain_m` | PR |
| 2. Mesure | PC (file des bancs) | `openride-compiler route-pack-build routes_du_monde --mesurer` | journal + traces `.gpx` |
| 3. Lecture de la mesure | Claude | journal, traces | points déplacés ou références recopiées |
| 4. Construction du pack | PC | `scripts/build_pack_base.sh` (`PACKS=routes_du_monde`) | `paquet/packs/routes_du_monde/` |
| 5. Contrôle | PC | `openride-compiler pack-check routes_du_monde paquet/packs/routes_du_monde --out …` | `rapport.md` |
| 6. Sol, rendu, gels | PC | `scripts/controle_sol_route.py`, `sim_bench.py --probe` en low, medium, high | journaux |
| 7. Captures | PC puis Claude | captures medium : départ, ville, pont, point haut | planche relue par Claude |
| 8. Validation | propriétaire | planche | « ok captures » (ce n'est pas un go de fusion) |

Règle d'arrêt (28 novembre) : deux tours de correction au plus par route, puis la route est réduite ou sort du pack ;
le propriétaire tranche.

## Ce que Claude propose, et sous quelle forme

1. **Un point de passage refusé** (« hors de toute route permise », « aucun chemin », longueur hors référence) :
   déplacer le point vers le centre public le plus proche sur une route ouverte aux vélos (place, église, port,
   carrefour principal). Jamais un correctif de code propre à un lieu.
2. **Un tronçon à risque** vu dans la trace : rue de plus de 15 %, voie non revêtue, long tunnel, voie rapide :
   ajouter un point qui fait passer à côté.
3. **Une route refusée au contrôle final** : ajouter `hors_paquet = "raison"` à sa recette ; elle reste hors du paquet
   jusqu'à sa correction, puis la clé est retirée dans la même PR que la correction.
4. **Les références** après une mesure acceptée : recopier `ref_length_m` et `ref_gain_m` affichés par `--mesurer`
   (« mesure à recopier »), arrondis comme imprimés.
5. **La fiche** : nom, région, description courte, étiquettes (biome, ville, côte, pont, forme `ligne` ou `boucle`).
6. **La relecture des captures** avant le propriétaire : herbe ou rocher sur la chaussée, maison dans un virage,
   eau mal posée, arbre dans l'eau, pont ou tunnel faux. Signaler, ne pas corriger à la main.

Chaque proposition arrive dans une PR, avec une ligne par point changé :

```
<id> : point 3 (Bout-du-Lac) déplacé de ~180 m vers la D 1508 ; raison : « hors de toute route permise » à la mesure du <date>
```

Les coordonnées restent dans la recette (4 décimales) ; la ligne de PR nomme le lieu, pas les coordonnées.

## Ce que Claude ne fait pas

- Toucher à la géométrie, au profil ou au décor d'un `.world` construit.
- Décider seul qu'une route est bonne : `pack-check` et les captures validées décident.
- Copier une trace réelle (FIT, GPX, TCX du propriétaire ou d'un site) : seuls des points publics, reliés par le plus
  court chemin permis.
- Placer une route près de la zone privée du propriétaire, ni écrire ses coordonnées, même pour l'exclure : le
  contrôle passe par la liste privée locale (`pack-check`, `privacy_scan.py`).

## Archivage

Le journal de mesure, les réponses Overpass et le rapport de `pack-check` de chaque construction vont dans le dossier
du projet (`plan-c/`), pour refaire une route à l'identique.
