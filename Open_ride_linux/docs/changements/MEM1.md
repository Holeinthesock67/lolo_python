# MEM1 : un seul instantané de course en mémoire

- PR : à numéroter ; relecture du core du 29 novembre (mémoire du core à surveiller) ; version : 6.0
- CHANGELOG (section « Corrigé ») :
  - Course, Grand Prix et Dernier survivant : le core ne garde plus en mémoire tous les instantanés de reprise
    (un toutes les 5 s), seulement le dernier ; le journal les garde tous et la reprise après plantage est
    inchangée. Gain estimé de plusieurs dizaines de Mo sur une course de 2 h.
- SUIVI :
  - [ ] MEM1 : un seul instantané `race_snapshot` dans les lignes en mémoire du journal de séance.
