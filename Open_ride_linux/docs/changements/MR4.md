# MR4 : « Construire les routes » compte les captures rangées par scénario

- PR : à venir ; document : docs/PROCEDURE_NOUVELLES_ROUTES.md ; version : 6.0.1
- CHANGELOG (section « Corrigé ») :
  - « Construire les routes » trouve les images du banc de captures dans le dossier du scénario (captures/nominal) : le deuxième essai réel (8 décembre) avait 4 images prises mais un bilan « 0 image(s) sur 3 », route laissée en ENVIRONNEMENT.
- SUIVI :
  - [ ] MR4 : `mes_routes.py` compte les images de `captures/` en profondeur (`rglob`) ; le faux runner du test écrit dans `captures/nominal`, comme `sim_bench.py` ; essai MR du 8/12 (Planche des Belles Filles) : banc OK, 4 images.
