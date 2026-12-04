# Style graphique « dessin animé » : guide et références

Lot CS6 (3 décembre 2026). Ce guide rassemble ce que les lots CS1 à CS4 ont livré : comment choisir le style,
ce qu'il change à l'écran, ce qu'il coûte au processeur graphique, et les règles à suivre pour qu'un nouvel objet
du jeu suive le style. Le cahier d'origine est `plans/EXPLORATION_CELL_SHADING_2026-11-22.md` (dossier partagé du
projet) ; les notes de chaque lot (CS1 à CS6) sont dans `CHANGELOG.md` une fois rassemblées par la passe de doc.

## 1. Pour le joueur

**Choisir le style.** Dans **Réglages**, **Graphisme**, la ligne **Style graphique** propose :

- **réaliste** (par défaut) : l'image habituelle du jeu, inchangée ;
- **dessin animé** : couleurs vives, ombres en aplats, contours sombres.

Le choix s'applique tout de suite, sans relancer le jeu ni la séance. Il ne dépend pas de la **Qualité
graphique** : la qualité règle la distance de vue et la quantité de végétation, le style règle le look. On
peut donc rouler en « dessin animé » en basse, moyenne ou haute qualité.

**Ce que le dessin animé change** :

| Élément | Réaliste | Dessin animé |
| --- | --- | --- |
| Couleurs | étalonnage du jeu | plus vives (saturation × 1,5, réglage « vif » choisi le 23 novembre) |
| Ombrage du décor, des véhicules, de la foule, des cyclistes | dégradé continu | trois tons nets : ombre, demi-ton, lumière |
| Ombres portées du soleil | bord doux | bord net |
| Contours | aucun | trait sombre autour du décor, des véhicules et des cyclistes, qui s'efface au loin (350 m) |
| Cyclistes et bots proches | aucun trait | trait franc dans les trois qualités, pour bien lire la course |
| Arêtes des toits et des murs | aucun trait | tracées en moyenne et haute qualité (pas en basse) |
| Sol et feuillage | brins d'herbe, petites touffes peintes, mouchetures des feuilles | aplats : ces détails sont retirés, les plaques de couleur des prés restent |
| Occlusion ambiante (ombre dans les recoins) | en moyenne et haute | coupée |
| Anticrénelage | MSAA en moyenne et haute | SMAA (le trait coûtait 1 ms sous MSAA, presque rien sous SMAA) |

**Ce qui ne change pas** : le ciel garde son dégradé ; les menus, le tableau de bord et les textes ne changent
pas ; **Cyber-Rogue garde son propre style** dans les deux réglages ; les sons, la physique et les résultats
des séances ne dépendent pas du style.

**Modes particuliers** (nuit, vélodrome, sous-marin, volcan) : traités au lot CS5 (#1255). Avant sa fusion, ils prennent le
style comme le reste du décor, sans réglage propre.

**Si l'image saccade en dessin animé** : le style coûte moins que le réaliste en moyenne et haute (§3). Si ça
saccade quand même, baisser la **Qualité graphique** d'un cran, comme en réaliste.

## 2. Références du style

### 2.1 Décisions du propriétaire (23 novembre, 3 h)

- Dessin animé **complet** : ombrage à paliers, contours et aplats (pas les contours seuls).
- Look cible : la variante « toon + contours + aplats » du premier prototype, plaques de couleur sur les prés
  comprises ; le second prototype (aplats dans les matériaux) est écarté.
- Vivacité « **vif** » : saturation × 1,5.
- **Cyber-Rogue hors du style.**
- Le style **réaliste reste le défaut** et n'est jamais changé par le dessin animé.
- Le ciel reste en dégradé.

### 2.2 Planches validées (dossier partagé du projet)

Chaque lot a eu ses captures validées par le propriétaire avant toute demande de fusion. Ces planches sont la
référence visuelle du style : une modification qui touche au rendu se compare à elles.

| Lot | Planche | Ce qu'elle montre | Validation |
| --- | --- | --- | --- |
| prototype | `captures/cell-shading-exploration/v3_*.jpg` | look cible « vif » | 23/11 |
| CS0 | `cell-shading/rCS0/planche_rCS0_medium.jpg` | réaliste, contours seuls, dessin animé visé (prés et forêt), GTX 1060 | « Ok captures » |
| CS2 | `cell-shading/cs2/planche_cs2_medium.jpg` | ombrage à paliers | 2/12 22h21 |
| CS3 | `cell-shading/cs3/planche_cs3_jeu.jpg`, `planche_cs3_cyclistes.jpg` | contours du décor, coques des cyclistes | 3/12 |
| CS4 | `cell-shading/cs4/planche_cs4_cultures.jpg`, `planche_cs4_foret_montagne.jpg` | aplats du sol et des feuillages | 3/12 7h21 |
| banc rCS4 | `rCS4_resultats.tgz` (`<qualité>/rapport/cout/medium/style_toon/demo/*.jpg`) | le style du jeu sur la GTX 1060, tronçon cultures, forêt, montagne | — |

### 2.3 Valeurs de référence (dans le code)

| Valeur | Où | Rôle |
| --- | --- | --- |
| `TOON_SATURATION = 1.5` | `engine/scripts/graphic_style.gd` | « vif » |
| `TOON_DEMI_TON = 0.55`, `TOON_SEUIL_LUMIERE = 0.5`, `TOON_BORD = 0.03` | `engine/shaders/style_toon.gdshaderinc` | part du demi-ton, seuil de la lumière, largeur du bord entre deux tons |
| `THICKNESS_PX = 1.25`, `FADE_M = 350` | `engine/scripts/style_outline.gd` | épaisseur du trait d'écran, distance où il s'efface |
| `TOON_SSAO = "off"`, `TOON_SHADOW_FILTER = "hard"` | `engine/scripts/style_outline.gd` | occlusion coupée, ombres nettes |

Changer une de ces valeurs change le look validé : nouvelle planche à faire valider avant fusion.

## 3. Coût mesuré sur la GTX 1060 (trois qualités)

GPU médian en ms, tronçon cultures → forêt → montagne à 60 km/h (`engine/tests/cout_rendu.py`, variante
`style_toon`), budgets 8 / 13 / 16 ms (`perf_targets.json`).

| Banc | Code mesuré | low (8) | medium (13) | high (16) |
| --- | --- | --- | --- | --- |
| rCS0 (29/11) | prototype `cs_complet` | 8,16 → 10,28 | 13,28 → 12,62 | 16,18 → 14,80 |
| rCS3 (3/12) | CS2 + CS3 (#1245) | 8,18 → 7,82 | 13,52 → **14,58** | 16,12 → **17,52** |
| rCS4 (3/12, tête 97b39f26) | CS2 + CS3 + CS4 (#1247), style complet | **8,16 → 7,28** | **13,50 → 13,20** | **16,37 → 15,22** |

Lecture : chaque case donne réaliste → dessin animé. Au banc rCS4, le dessin animé coûte **moins que le
réaliste dans les trois qualités** (−0,9, −0,3 et −1,2 ms). Il est sous le budget en low et en high ; en
medium il reste 0,2 ms au-dessus des 13 ms, comme le réaliste (13,50).

Par biome au banc rCS4 :

| Qualité | Cultures | Forêt | Montagne |
| --- | --- | --- | --- |
| low | 8,55 → 7,05 | 8,00 → 7,21 | 9,06 → 7,79 |
| medium | 13,79 → 10,83 | 13,38 → **13,66** | 13,86 → (non relevé) |
| high | 16,61 → 13,03 | 16,24 → **16,30** | 16,40 → 13,14 |

**À surveiller** : la forêt est le seul biome où le dessin animé ne gagne rien (légèrement plus cher en medium
et high) ; le p99 du temps d'image en medium monte à 30,2 ms contre 22,8 en réaliste (à-coups possibles, non
reliés pour l'instant à un objet précis).

D'où viennent les gains (rCS0) : occlusion ambiante coupée −2,1 à −2,8 ms, SMAA à la place du MSAA −0,8 à
−1,5 ms, ombres nettes −0,2 à −0,5 ms. En low, le trait d'écran ne lit que la profondeur : le tampon des
normales y coûtait 2 à 3 ms.

**Banc de contrôle des trois qualités** : `scripts/file_bancs/cs6_style_final.toml` (entrée `rCS6`, environ
35 min) rejoue la mesure de rCS4 sur `main` une fois la série CS fusionnée, **CS5 (#1255) comprise** : CS5
change le rendu de jour (chaussée en aplat sans grain, croûte de lave à paliers, contours effacés dans le
brouillard), donc rCS4 ne suffit plus comme référence. À lancer après la fusion de #1255.

## 4. Pour développer : garder le style cohérent

Le principe : **sans le réglage, rien ne change**. En réaliste, aucun shader n'est recompilé, aucun quad ni
aucune coque n'est créé, et le code compilé est celui du fichier une fois le préprocesseur passé.

| Cas | Règle |
| --- | --- |
| Nouveau shader éclairé (`shaders/*.gdshader`) | Inclure `#include "res://shaders/style_toon.gdshaderinc"` **à la fin** du fichier. Ne pas écrire de `light()` dans le shader. Le test `tests/render/test_style_toon_render.gd` vérifie que chaque shader qui l'inclut compile en dessin animé. |
| Shader non éclairé (`unshaded` : ciel, mer, lave, halos) | Ne rien inclure : il ne passe pas par l'éclairage. |
| Détail à retirer en dessin animé (bruit, brins, mouchetures) | L'entourer de `#ifndef STYLE_TOON` … `#endif` ; un calcul propre au style va sous `#ifdef STYLE_TOON` (voir `terrain_shade.gdshaderinc`, `tree_sway.gdshader`). Pas de dérivée (`texture()`, `fwidth`, `dFdx`) dans une branche non uniforme (points sombres sur NVIDIA). |
| Matériau créé par un script | Passer par `ShaderMaterial` d'un shader partagé, ou par `StandardMaterial3D` : `main.gd` pose le style sur chaque objet 3D qui entre en scène (`GraphicStyle.restyle_node`). Jamais un `Shader.new()` par matériau : `GraphicStyle.variant()` garde une seule variante par fichier. |
| Pièce de cycliste ou de bot à cerner d'un trait franc | Poser la méta `StyleOutline.HULL_META` sur le maillage (comme `avatar_view.gd`, niveaux de détail 0 et 1 ; pas sur le fantôme). |
| Scène qui garde son style (Cyber-Rogue) | Poser `GraphicStyle.SKIP_META` sur sa racine et ne pas inclure `style_toon.gdshaderinc` dans ses shaders. |
| Effet d'image (brume, halo, anticrénelage, occlusion) | Passer par `StyleOutline.image()` : il part de la qualité d'image du préréglage et n'y change que ce que le style demande. |

## 5. Vérifier

| Quoi | Commande ou fichier | Où |
| --- | --- | --- |
| Réglage, libellés en mots, défaut réaliste | `core/tests/test_settings.py` (`test_graphic_style_lot_cs1`) | CI |
| Variantes des shaders, bascule dans les deux sens | `UNIT=test_graphic_style bash engine/tests/run_engine_tests.sh` | CI, cloud |
| Contours et qualité d'image du style | `UNIT=test_style_outline bash engine/tests/run_engine_tests.sh` | CI, cloud |
| Paliers réellement dessinés | `engine/tests/render/test_style_toon_render.gd` | CI (Vulkan logiciel) |
| Planche des biomes en dessin animé | `engine/tests/vitrine_biomes.gd … --style toon` (environ 3 min par image au cloud) | cloud |
| Cyclistes et bots en dessin animé | `engine/tests/vitrine_bots.gd … --style toon` | cloud |
| Jeu lancé en dessin animé sans toucher au réglage | `OPENRIDE_RENDER_DIAG=style=toon` | PC (bancs) |
| Coût sur la GTX 1060 | `cout_rendu.py … --variantes base,style_toon` ; recettes `scripts/file_bancs/cs3_contours.toml`, `cs4_aplats.toml`, `cs6_style_final.toml` | PC, un banc à la fois, écran non touché |

Au cloud, le Vulkan logiciel ne dit rien du coût sur la GTX 1060 : un changement qui touche au rendu du style
se mesure au banc du PC avant fusion, et ses captures sont validées par le propriétaire.

## 6. Encore ouvert

- **CS5** (#1255, captures validées, pas encore fusionnée) : nuit, vélodrome, sous-marin, volcan ; chaussée en aplat
  sans grain, croûte de lave à paliers, contours effacés dans le brouillard. Ce guide sera à compléter après sa fusion.
- **Banc rCS6** sur main après #1255 (§3).
- Forêt sans gain et p99 en medium (§3) : à relire au prochain banc qui touche au décor.
- Le style est prévu dans l'installateur (J9), en fin de route vers la 6.0.
