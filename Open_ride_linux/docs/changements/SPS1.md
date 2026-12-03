# SPS1 : spectateurs posés sur le sol dans les lacets des sommets

- PR : à venir ; cahier : aucun (correction du contrôle final plan C du 3 décembre 2026) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Les spectateurs des derniers lacets des cols ne flottent plus en l'air et ne sont plus enfouis (jusqu'à 5 m en l'air
    au sommet du Stelvio). Il n'y en a plus au creux des épingles les plus serrées, où deux portions de la route passent
    au même endroit à des hauteurs différentes.
- SUIVI :
  - [ ] SPS1 : spectateur posé sur le sol de la coupe de route qui passe sous lui (`RoadsideGround.on_ground_coupe`,
    même règle que le contrôle du sol test_herbe_route.gd), et plus celle de son propre échantillon : les deux
    diffèrent dans les virages serrés (traces à 10 m, cap lissé sur 3 points). Contrôle final rPLANC du 3/12 :
    spectateurs en défaut sur 6 cols (Angliru, Galibier, Tourmalet, Irohazaka, Zoncolan +1,41 m, Stelvio +5,15 m au
    relief ×1,5). Test test_crowd_epingles.gd (lacets de 4 à 14 m de rayon, reliefs ×1,0 et ×1,5). À recetter au banc
    PC : contrôle du sol des 6 cols.
