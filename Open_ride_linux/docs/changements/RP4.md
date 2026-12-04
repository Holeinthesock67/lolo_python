# RP4 : « Relief exagéré » retiré du menu (150 % pour tous)

- PR : à venir (après le banc de RP1-RP2) ; version : 6.0.0
- CHANGELOG (section « Modifié ») :
  - Le réglage « Relief exagéré » quitte Options › Graphismes : le relief affiché est à 150 % pour tous, comme choisi
    après l'essai du 2 décembre. Une valeur choisie avant est mise en commentaire dans `config.toml` au lancement
    (copie `.bak`), comme les autres réglages retirés.
- SUIVI :
  - [ ] `settings.py` sans la ligne, `migration_reglages.RETIRED`, clé gardée pour les bancs (`config.py`),
    scénario de menus `reglages.json` et tests du core à jour (lot RP4).
