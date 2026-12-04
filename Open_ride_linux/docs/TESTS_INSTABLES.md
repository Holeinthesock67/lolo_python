# Tests instables : tri selon l'usage (lot TI2, 4 décembre 2026)

Décision du propriétaire du 4/12 : **réparer** les tests instables qui protègent ce qui sert sur le vélo (trainer,
séance, ERG, export FIT, profils, ligue) ; **retirer** les autres, avec une trace écrite ; mettre en **quarantaine**
visible (liste, ticket, date limite) ce qui ne se répare pas vite, jamais désactivé en douce. Un test qui échoue à
chaque fois est un vrai défaut, pas un test instable.

Liste lue par les outils : `engine/tests/tests_instables.toml` (module `engine/tests/tests_instables.py`). Une
vérification de la liste qui échoue s'imprime `[INSTABLE]` avec son statut, reste dans le rapport et ne fait pas
échouer la suite. Une quarantaine échue fait échouer `core/tests/test_tests_instables.py`.

## Méthode

- Relevé : les 53 runs rouges de la CI du 26/11 au 4/12 (main, trains, PR), message d'échec de chaque job.
- Relance : chaque test suspect rejoué jusqu'à 20 fois dans le cloud (Xvfb, Vulkan logiciel, 4 cœurs, comme la CI),
  sur le même commit, avant et après correctif.
- Cause classée : attente au temps, seuil de performance, hasard non fixé, état partagé, ou perte d'un message
  (datagramme UDP unique perdu pendant un gel de l'engine : le tampon du noyau déborde de trames `state`).

## Réparés (ils protègent l'usage)

| Test | Échecs relevés | Cause | Correctif | Relances |
| --- | --- | --- | --- | --- |
| Bout en bout, « fichier FIT » (export FIT) | main 4/12 02h21 | attente au temps : le FIT s'écrit dans un fil à part après FINISHED (revue S1-02), l'essai regardait le fichier 42 ms après | l'essai attend la ligne du core « FIT écrit » (ou « Export FIT impossible »), 30 s au plus | 20/20 |
| Banc des menus `appareils` (recherche Bluetooth simulée) | main 3/12, train 3/12 8h45, #1278 4/12 | perte d'un message : le `scan_results` final, envoyé une fois, perdu pendant un gel de 12,8 s de l'engine ; l'écran restait « Recherche en cours… » (défaut du jeu aussi possible sur le PC) | l'engine relance la recherche sans réponse finale 6 s après sa durée, 2 fois, puis affiche l'erreur | avant : échec au 1er passage ; après : 16/16, la relance a servi dans 7 passages sur 14 |
| Banc des menus `ligue_hiver` (« faite » absent) | main 29/11 | perte d'un message : réponse unique à `league_status` | `league_status` relancé toutes les 3 s, 3 fois, puis message d'échec sur l'écran de la ligue | 6/6 (aucune relance nécessaire en local) |
| Banc des menus, gestes simulés (souris `wheel_down` « sans réponse », A_LONG à la souris…) | main 2/12 et 3/12 (`souris_appuis`), PR 27/11 | perte d'un message : le datagramme du geste, envoyé par le banc | chaque touche et geste porte un identifiant accusé par l'engine ; le banc renvoie sans accusé, l'engine ignore les copies (pas de double appui, cause du retrait du renvoi au lot GF8) | `souris_appuis` 14/14 ; `wheel_down` renvoyé une fois dans 5 passages, sans double appui |
| Banc des menus `profils` (souris) | main 27/11, PR 29/11 | non reproduit ; « choisir : écran None » = état du menu perdu pendant un gel, redemandé depuis #1258 (3/12) | diagnostic de #1212 gardé (ce qui a suivi le choix est écrit dans l'échec) | 21/21 |

## Retirés (ils ne protègent pas l'usage)

| Vérification | Échecs relevés | Cause | Trace |
| --- | --- | --- | --- |
| Tests graphiques, `decor_vivant` · « véhicule croisé en vue » | 12 (29/11 au 2/12, main, trains, PR) | aucun véhicule dessiné même avec 120 s d'attente (#1212) : intermittent du décor vivant, pas du test | `tests_instables.toml`, statut `retiré` |

## Gardés, avec un petit correctif ou sous surveillance

- Garde-fou de qualité en high (2 échecs les 28 et 29/11, aucun depuis) : correctif de #1212 repris (démarrage et
  chargement attendus × ralentissement du rendu), pas retiré.
- Un seul échec chacun, non reproduits, rien changé : `test_rogue_trames` (Python 3.11, main 30/11 ; 20/20 en
  local), `unit/test_traffic_model` et `render/test_style_toon_render` (délai dépassé une fois sur un train),
  `unit/test_hello_log` (une PR, 27/11). À entrer dans la liste au prochain échec.

## Pas des tests instables (vrais défauts, ou déjà corrigés)

- Vrais défauts, échec à chaque passage : `test_route_pins` (épingle de demo-lagune, corrigé par #1270),
  `records_profil` à la souris sur #1255 (reproductible), écarts SSIM `pente_0pct`/`pente_4pct` et
  `test_chemins_export` sur leurs PR, `test_modes_identique` (rogue) sur un train, `visual_grade_scale` sur sa PR.
- Déjà corrigés : « choisir demo » et Ma puissance (27-28/11, PB7 et GF8 du 28/11), « Départ : étape decor » (#1278).
