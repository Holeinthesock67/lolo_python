# BM5 : banc des menus, attente du décor du départ

- PR : à venir ; suite de BM4 (#1258) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Banc des menus : `sessions` attend le décor du départ jusqu'à 120 s (comme `end_session`) au lieu de 10 s ; à froid, caches de rendu vides, il tenait plus de 10 s sur le PC (passage --native du 3/12) et plus de 100 s en CI.
- SUIVI :
  - [ ] Banc des menus : attente du décor du départ de `sessions` alignée sur `end_session` (BM5).
