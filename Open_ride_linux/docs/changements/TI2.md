# TI2 : tests instables triés selon l'usage (4 décembre)

- PR : à venir ; cahier : aucun (outillage de test et deux relances de l'engine) ; reprend la PR brouillon #1212 (TI1) ;
  relevé : docs/TESTS_INSTABLES.md ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Écran Appareils : la recherche ne reste plus bloquée sur « Recherche en cours… » quand sa réponse se perd
    pendant un ralentissement du jeu ; elle est relancée, puis un message dit de la relancer.
  - Écran de la ligue d'hiver : le classement est redemandé s'il ne revient pas (manche faite affichée après la
    course).
- SUIVI :
  - [ ] TI2 : tests instables triés selon l'usage (décision du 4/12) : export FIT du bout en bout attendu par son
    événement, recherche Bluetooth et ligue relancées par l'engine, gestes simulés du banc des menus accusés et
    renvoyés, véhicule croisé du décor vivant retiré (liste écrite engine/tests/tests_instables.toml).
