# ME2 : plus de faux « Départ impossible » sur l'écran Prêt du Cyber-Rogue

- PR : à venir ; cahier : aucun (défaut relevé à la répétition de l'essai du 28 novembre) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - L'écran Prêt (Cyber-Rogue compris) n'affiche plus « × REFUSÉ · Départ impossible : une autre action est en
    cours » quand la séance démarre bien : ce message répondait à une autre commande que le départ.
- SUIVI :
  - [ ] ME2 : `busy` retiré des refus du départ (`menu_flow.READY_REFUSALS`, le core ne refuse jamais `start` par
    `busy`), refus noté seulement écran Prêt affiché et effacé au départ, `list_garage` d'un `hello_ack` plus envoyé
    en séance ; test `engine/tests/unit/test_refus_pret_busy.gd`.
