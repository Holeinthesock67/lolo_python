# MP1c : maison simplifiée rangée dans le tronçon de son nouveau centre

- PR : à venir ; suite du lot MP1 (maisons des villages en pente) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Parcours compilés : une maison redessinée en rectangle n'est plus rangée dans le tronçon voisin ;
    `openride-compiler verify` accepte de nouveau le Tour du lac d'Annecy ; une maison dont le nouveau centre sort
    du couloir (bord de la bande de 400 m) est laissée de côté (Passo dello Stelvio).
- SUIVI :
  - [ ] MP1c (3 décembre) : banc des routes générées j30e, `verify` rejetait `tour-du-lac-d-annecy.world` sur main
    (4 maisons « tronçon N incohérent avec la position ») : une maison en L devenue rectangle (MP1) gardait le
    tronçon de son ancien centre ; `simplify_buildings` recalcule le tronçon des rectangles comme celui des paliers.
    Contrôle : `test_building_simplify.py::test_rectangle_goes_to_the_chunk_of_its_new_centre`.
  - [ ] MP1c bis (3 décembre) : banc rROUTES5, `verify` rejetait `passo-dello-stelvio.world` (main et pile) : une
    maison redessinée au bord de la bande avait son nouveau centre hors du couloir (« attendu None ») et restait
    dans son ancien tronçon ; elle est désormais laissée de côté et comptée dans `rapport_maisons.json`
    (`hors_couloir_apres_simplification`). Contrôle :
    `test_building_simplify.py::test_rectangle_whose_new_centre_leaves_the_corridor_is_dropped`.
