# RL4 : relief au sol pour les parcours d'un pack (plan C « Routes du monde »)

- PR : #1248 ; décision du propriétaire du 27/11 (IGN en France, FABDEM ailleurs) ; version : 6.0
- CHANGELOG (section « Ajouté ») :
  - Les routes du pack « Routes du monde » se compilent sur le relief au sol (IGN RGE ALTI en France, FABDEM ailleurs, Copernicus en repli) : plus de route qui « monte » sur les toits et les arbres en ville. L'horizon garde Copernicus. Cols célèbres et Tour du lac d'Annecy inchangés.
  - `openride-compiler build --relief copernicus|fabdem|ign` ; clé `relief` du `pack.toml` ; crédits IGN et FABDEM sur les fiches et le manifeste du pack.
- SUIVI :
  - [ ] RL4 : relief du pack (`pack_relief`, `make_relief_provider`), route et terrain proche sur IGN / FABDEM, horizon sur Copernicus (`build_terrain(horizon_provider=…)`), mesure `--mesurer` sur le même relief ; temps de construction à mesurer au banc PC2b.
