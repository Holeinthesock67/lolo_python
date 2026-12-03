# Lot RS1 : rendu sur le processeur signalé, sonde mémoire et pilote NVIDIA au journal du lanceur

<!-- Ligne de l'index des lots, lue par scripts/index_lots.py (lot X54) -->
| Titre | Langage | Dépend de | Taille | Statut |
| --- | --- | --- | --- | --- |
| Gels d'environ 1 s « mémoire presque pleine » (essai du 2/12) : le lanceur repère Godot rendu par le processeur (llvmpipe) et ouvre une fenêtre « redémarrez le PC » ; lignes `[mémoire]` chaque minute et `[gpu]` (pilote NVIDIA du noyau et des bibliothèques, versions différentes signalées) | Python | M8, N14, GL2 | Petite | En cours (codé le 3 décembre, recette PC à faire) |

## Constat (journaux de l'essai du 2 décembre 2026)
- Défaut noté par le propriétaire : gels d'environ une seconde du rendu, mémoire du PC presque pleine, disparus
  après un redémarrage du PC.
- Les deux premiers lancements (17:46 et 17:53) ont tourné sur **Vulkan logiciel de Mesa** :
  `Vulkan 1.4.335 - Forward+ - Using Device #0: Unknown - llvmpipe (LLVM 21.1.8, 256 bits)`. En roulant :
  `[perf-rendu]` à 1 image/s, temps d'image p50 750 à 950 ms ; 7 gels de 1 à 14 s par minute au début, tous à
  l'étape « rendu de l'image » (lignes `[gel]` du lot GL2) ; préparation des graphismes 116 s. lavapipe garde ses
  images, textures et tampons en mémoire vive, et ses fils de rendu prennent le processeur : d'où la mémoire chargée.
- Les deux lancements suivants (17:56 et 18:36) ont la **GTX 1060** (`Vulkan 1.4.312 … NVIDIA GeForce GTX 1060 6GB`) :
  gels seulement pendant les deux premières minutes (préparation des graphismes à froid, 63 s, « première fois
  seulement » car la clé de `prepare.json` contient le nom de la carte), puis 57 à 59 images/s, max 30 à 150 ms.
  18:36 (caches chauds) : aucun gel.
- Cause la plus probable : le pilote NVIDIA ne répondait pas (module du noyau et bibliothèques de versions
  différentes après une mise à jour du système, ou carte occupée) ; Vulkan ne voyait alors que llvmpipe et Godot l'a
  pris sans rien dire. Le redémarrage a rechargé le pilote. À confirmer sur le PC (recette ci-dessous).

## Livraison
- `core/src/openride_core/system_probe.py` (nouveau, sans effet de bord hors lecture de `/proc` et `/sys`) :
  ligne de Godot du périphérique de rendu reconnue (`software_device`), ligne `[mémoire]` (disponible, échange,
  mémoire du core et de l'engine, « MÉMOIRE PRESQUE PLEINE » sous 10 %), ligne `[gpu]` sur le pilote NVIDIA
  (`/sys/module/nvidia/version` ou `/proc/driver/nvidia/version` contre `libnvidia-glcore.so.X`).
- `launcher.py` : `_pump` lit la ligne « Using Device » ; rendu logiciel non voulu → `WARNING [openride] [gpu]
  RENDU LOGICIEL …` et une fenêtre (une par lancement, lancée à part : la lecture de l'engine ne s'arrête pas) qui
  dit en mots « redémarrez le PC ». Rendu logiciel voulu (`VK_DRIVER_FILES`, `VK_ICD_FILENAMES`,
  `LIBGL_ALWAYS_SOFTWARE`, `CI`) : une ligne d'information seulement. Ligne `[gpu]` au premier lancement de
  l'engine ; ligne `[mémoire]` toutes les 60 s (`Supervisor.memory_probe_s`).
- Tests : `core/tests/test_system_probe.py`, trois tests de `core/tests/test_launcher.py`.
- Rien ne change dans l'engine, le contrat IPC ni le rendu : aucun banc graphique à refaire.

## Recette PC (après le contrôle final, sans le vélo)
Voir `statut/RECETTE_RS1_2026-12-03.md` dans les fichiers du projet.
