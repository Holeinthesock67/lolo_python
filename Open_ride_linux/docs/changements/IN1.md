# IN1 : journal sans adresse Bluetooth complète, paquet contrôlé (lots A1 et A4 de l'audit de l'instrumentation)

- PR : à venir ; rapport : audit de l'instrumentation de développement du 5/12/2026 (fichiers du projet,
  `audits/INSTRUMENTATION_AVANT_V6_2026-12-05.md`) ; version : 6.0.0
- CHANGELOG (section « Modifié ») :
  - Le journal d'OpenRide n'écrit plus d'adresse Bluetooth complète (messages de bleak compris, comme
    « Device with address … was not found ») ni le nom annoncé par le trainer ou la ceinture : adresse courte
    `…:XX:XX:XX` et « nom masqué ». Pour garder une ceinture : `openride-core devices --save`.
  - L'export de l'engine passe le contrôle de confidentialité sur `openride.pck` (`scripts/privacy/scan_paquet.py`).
- SUIVI :
  - [ ] IN1 : filtre unique du journal (`log_privacy.py`, posé par `openride-core`) et contrôle de confidentialité du paquet exporté (job « Export de l'engine »).
