# HL1 : Historique du profil qui reste sur « Chargement… »

- PR : (à venir) ; pas de cahier (correctif signalé le 28/11) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - L'écran Historique ne relit plus toutes les séances quand la FTP change : IF et TSS sont recalculés depuis le
    cache (lire un FIT coûte environ 1 s), les tests de FTP ne sont plus cherchés en décodant chaque journal, et
    rouvrir l'écran pendant « Chargement… » attend le calcul en cours au lieu d'en lancer un second.
- SUIVI :
  - [ ] HL1 : Historique du menu rapide après un changement de FTP (cache de l'historique indépendant de la FTP,
    tri rapide des journaux pour les tests de FTP, un seul calcul à la fois).
