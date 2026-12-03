# MP1c : maison simplifiée rangée dans le tronçon de son nouveau centre

- PR : à venir ; suite du lot MP1 (maisons des villages en pente) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Parcours compilés : une maison redessinée en rectangle n'est plus rangée dans le tronçon voisin ;
    `openride-compiler verify` accepte de nouveau le Tour du lac d'Annecy.
- SUIVI :
  - [ ] MP1c (3 décembre) : banc des routes générées j30e, `verify` rejetait `tour-du-lac-d-annecy.world` sur main
    (4 maisons « tronçon N incohérent avec la position ») : une maison en L devenue rectangle (MP1) gardait le
    tronçon de son ancien centre ; `simplify_buildings` recalcule le tronçon des rectangles comme celui des paliers.
    Contrôle : `test_building_simplify.py::test_rectangle_goes_to_the_chunk_of_its_new_centre`.
