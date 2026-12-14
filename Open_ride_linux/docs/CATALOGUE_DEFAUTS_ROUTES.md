# Catalogue des défauts de routes déjà rencontrés

Référence de la revue des captures (skill « revue-captures ») et de la fiche `docs/PROCEDURE_NOUVELLES_ROUTES.md`
(lot MR1, demande du propriétaire du 3 décembre 2026). Pour chaque défaut : ce qu'on voit, la cause connue, une route
d'exemple, le critère de la revue (V1 à V10) et ce qu'il faut faire. Le **type** dit qui corrige :

- **recette** : le tracé est en cause, la revue corrige la recette (deux tours au plus) ;
- **jeu** : défaut du code (compilateur, engine), signalé à part, les routes touchées attendent sa correction ;
- **outil** : défaut d'un contrôle ou d'un banc (faux refus), la route n'est pas en cause ;
- **réseau** : panne d'un service, état RÉSEAU, la route repasse au clic suivant ;
- **sain** : ressemble à un défaut, mais c'est normal : ne pas refuser.

Un défaut nouveau, ou manqué par l'IA, s'ajoute ici et entre dans le jeu de calibration
(`/mnt/project-files/routes-auto/calibration/`).

## Défauts vus pendant le plan C (3 décembre 2026)

| N° | Ce qu'on voit | Cause connue | Exemple | Critère | Type | Quoi faire |
| --- | --- | --- | --- | --- | --- | --- |
| D1 | Route cachée sous l'herbe : prairie continue devant la caméra, plus de chaussée ni de lignes | Tronçons de route jamais chargés, ou terrain posé au-dessus de la chaussée | Tour du lac d'Annecy, points 07 (village), 08 (montée) et 09 (arrivée), pile #984 + #1120 | V1, V2 | jeu | Refus bloquant ; signaler, ne pas toucher la recette |
| D2 | Pente absurde et marches dans le profil (63 % sur 100 m, 29 marches de plus de 40 %), dénivelé gonflé | Le tracé passe dans un tunnel et le relief du dessus est pris pour la route (le compilateur bascule sur le MNT pour toute la route) | Irohazaka : 715 m au lieu de 440 m, tunnel km 7,6 à 8,5 | contrôle chiffré (profil, référence) ; V10 au HUD en roulant | recette | Déplacer le point de passage hors du tunnel ; refus vu au pré-contrôle |
| D3 | Spectateurs enfouis jusqu'à la taille ou flottant au-dessus du sol | Spectateurs posés au sol du profil, pas au sol réel, dans les épingles serrées des sommets | Passo dello Stelvio (+5 m), 6 cols ; corrigé par #1269 | V8 | jeu | Mineur ; signaler, la route reste acceptable |
| D4 | Tuiles de décor « en attente » au tour visuel : décor ou route manquants à un point | Wachau : très grande zone de végétation (forêt de 13 000 sommets) entière dans un tronçon, la tuile met des minutes à se construire et bloque la file (corrigé par MR13, 11/12) ; Madère : à revoir avec MR13 | Tour de Madère est, km 30 ; Wachau, km 5,5 à 22 (11/12) | V6 si l'image montre un trou ; sinon contrôle chiffré (tour visuel) | jeu (à confirmer) | Refus du contrôle chiffré ; signaler, la route attend |
| D5 | Traînées sombres sur une pente enneigée | À l'étude (ombre ou texture du sol) | Khardung La, km 36 | V7 | jeu | Mineur sauf si sur plus d'un quart de la chaussée |
| D6 | Grande ombre nette sur la chaussée | Ombre portée d'un relief ou d'un objet proche | Abra Málaga, km 6 | V7 | sain si l'objet qui la projette est visible ; sinon jeu | Ne refuser que si l'ombre n'a pas de cause visible (aplat sans objet) |
| D7 | Points sombres flottant dans le ciel ou au-dessus du terrain | À l'étude (objets lointains mal posés) | Abra Málaga, km 24 à 28 | V4 (mineur au loin) | jeu | Mineur ; signaler |
| D8 | Tabliers de pont « collés » à la route (0 à 5 cm d'écart) refusés par le contrôle | Seuil du contrôle des ponts trop strict ; pas un défaut visible | Corniche basque | V5 ne s'applique pas | outil (corrigé dans le contrôle) | Rien sur la route ; un refus de ce type est un faux refus |
| D9 | Captures arrêtées avant la fin, « captures en échec » | Délai de captures trop court pour une route longue | Routes de plus de 30 km du plan C | aucun | outil | Le délai suit la longueur (90 s + 1,3 × distance / vitesse) ; rejouer |
| D10 | « échec de la requête Overpass après 3 reprises : HTTP Error 502 » | Panne d'overpass-api.de | Balcons de Grenoble, Quais de Lyon, Fjords de Tromsø, Route du Cabo de Gata | aucun | réseau | État RÉSEAU, pas une faute de recette ; ne compte pas dans les tours. Depuis le 12/12 (bannissement, lot MR18) : carte locale, une panne de la carte locale donne aussi RÉSEAU |
| D11 | Contrôle du sol « compte absent (plantage ?) », route jamais contrôlée | Un seul délai de 30 min pour tout le pack ; corrigé par route dans #1267 | Tour de Madère est | aucun | outil | Rejouer ; le programme MR1 contrôle chaque route avec son propre délai |
| D12 | « pentes bornées : à voir (86 points) » | Le compilateur a borné des pentes impossibles | Irohazaka (avec D2) | contrôle chiffré | recette | Signe d'un tracé faux (souvent D2) ; vérifier le profil |
| D13 | « Vie privée : aucune zone privée chargée, contrôle à refaire sur le PC » | Liste locale des zones privées absente dans le cloud | Tous les packs contrôlés hors du PC | aucun | outil | Normal hors du PC ; le contrôle sur le PC fait foi |
| D14 | Route bien plus longue que demandé, même route roulée dans les deux sens | Un point au bout d'un cul-de-sac placé entre deux autres : aller-retour | Camargue, 10/12 : Grau-du-Roi, 4,7 km refaits, 41 km au lieu de 30 ; île de Ré, 11/12 : 2,5 km vers La Flotte, voulu (alerte depuis MR14) | contrôle chiffré (`aller_retour`, `budget`) | recette | Retirer le point du demi-tour (nommé par le refus) ou le mettre au départ ou à l'arrivée ; refus vu au pré-contrôle |
| D15 | Route plate refusée « dénivelé 113 m au lieu de 120 m ± 5 % » | Marge de 5 % plus petite que l'arrondi à 10 m de la référence ; corrigé dans MR12 (marge d'au moins 10 m) | Loire d'Amboise, Saumur-Chinon, Camargue, 10/12 | contrôle chiffré | outil | Faux refus : refaire les contrôles (`recapturer`) avec un compilateur à jour |
| D16 | « water/chunk_1.json (…) : tronçon 1 incohérent avec la position (attendu 10) » | Contrôle d'une ligne d'eau par son centre, plus près du retour que du passage qui l'a rangée ; corrigé dans MR12 | Camargue, 10/12 | contrôle chiffré (format) | outil | Faux refus : refaire les contrôles avec un compilateur à jour |
| D17 | Bande noire à l'écran, chaussée ou tunnel en double à 1 ou 2 m de hauteur | La route repasse au même endroit (aller-retour court, boucle dans un bourg) et le lissage donnait aux deux passages des altitudes différentes ; corrigé dans MR16 (altitude moyenne des deux passages) | Lac de Garde, Sirmione, km 10,3, 11/12 (alerte `repassage` du pré-contrôle) | V6 (image) ; alerte `repassage` | jeu (compilateur) | Reconstruire la route avec un compilateur à jour |
| D18 | Bande noire à un embranchement, ou image d'un demi-tour sans route devant ; route plus longue que prévu | Point de passage posé au centre d'un village ou dans un aéroport, hors de la route traversée : petit aller-retour | Lac de Varèse (trois centres de village, 300 à 500 m chacun, km 22) et Kona (aéroport, 2,2 km, km 14), 14/12 | Pré-contrôle `aller_retour` : refus au-delà de 100 m refaits, qui nomme le point ; `pack-check` : deux passages de la même chaussée à plus de 1,5 m d'écart (lot MR24) | recette | Retirer le point ou le poser sur la route traversée (nom de la rue principale) ; aller-retour voulu : `aller_retour = true` |

## Échecs de l'environnement, pas de la route (bancs du 3 au 5 décembre 2026)

| N° | Ce qu'on voit | Cause | Exemple | Type | Quoi faire |
| --- | --- | --- | --- | --- | --- |
| E1 | Banc coupé avant la fin, « délai dépassé » | Délai fixe trop court pour ce PC (20 min) | banc j33d du 5/12 | outil | État ENVIRONNEMENT ; le délai suit désormais les durées mesurées |
| E2 | Images manquantes ou prises au chargement, premiers km sans capture | Décor du départ plus long qu'attendu (~61 s) avec une durée de séance fixe | banc menus à la souris du 5/12 | outil | État ENVIRONNEMENT ; captures sur événement (`--fin-apres-captures`) |
| E3 | Contrôle qui passe un jour et échoue un autre sans changement de code | Scénario dépendant du jour de la semaine ou de la date | `ligue_classique`, #1315 | outil | Jamais de date du jour dans un contrôle ; saison et soleil fixés |
| E4 | Aucun départ la nuit, ou toutes les routes en RÉSEAU | Overpass en panne (3 serveurs) | nuit du 4 au 5/12, MR1 non lancé | réseau | Vérifié avant le départ ; réessayer plus tard. Depuis le 12/12 : carte locale (MR18), plus de dépendance aux serveurs publics |
| E5 | Alerte du pré-contrôle prise pour une faute (lacets × 6,3, tracé qui se croise, voie rapide) | Route réellement tortueuse ou seule route possible | Irohazaka | aucun | Ne pas corriger la recette ; regarder ce point sur les images |

Une route en échec d'environnement ne compte pas dans les deux tours de correction et ne va pas sur la planche des
doutes : la revue des captures la cite seulement.

## Ressemble à un défaut, mais c'est normal

| N° | Ce qu'on voit | Pourquoi c'est normal | Critère |
| --- | --- | --- | --- |
| S1 | Ombres d'arbres sur la chaussée, même larges et nettes | Ombre portée réelle ; passées de justesse à la calibration du 3/12 | V7 : sain si l'arbre est visible |
| S2 | Vitesse 0,0 et pente 0,0 % au HUD des images du tour visuel | Caméra posée, pas de séance en cours | V10 ne s'applique pas au tour visuel |
| S3 | Paroi claire sans détail, falaise lointaine, brume | Relief lointain et brouillard de distance | V6 seulement si le ciel se voit à travers le sol |
| S4 | Bande sombre en haut de l'image, au-dessus d'une route en lacets | Probablement le lacet supérieur de la même route (calibration n° 4, laissé en doute le 3/12). **Pas normal** si la route repasse au même endroit dans l'autre sens (aller-retour) : voir « grande masse noire » plus bas | doute : planche humaine |
| S5 | Tracteur ou voiture devant, dans la voie | Circulation du décor (lot AS6) | V3 ne s'applique pas aux véhicules qui roulent |
| S7 | Traits verticaux ondulés (poteaux, façades) sur une photo de l'écran | Déchirement de l'écran pendant la photo (synchronisation verticale), pas l'image du jeu : les captures n'en ont pas | aucun |
| S6 | Pas d'arche au point « arrivée » mais une arche au point « fin » (Tour de Madère est, Corniche basque) | Le point « arrivée » du tour visuel est un peu avant l'arche (cause exacte à confirmer) | aucun, si l'arche est au point « fin » |

## Défauts plus anciens, corrigés (pour reconnaître une régression)

| Ce qu'on voyait | Correction | Critère |
| --- | --- | --- |
| La route lévite au-dessus du terrain (démonstration sans terrain) | Terrain synthétique et contrôle route/sol dans les deux sens (#708) | V6 |
| Herbe ou terrain 1 cm au-dessus de la route au changement de pente | Règle unique sol / route (#761) | V2 |
| Herbe en damier, tuiles non jointives, touffes au-dessus de la route | #537 | V2, V6 |
| Route nouvelle refusée « références à mesurer » au premier passage de « Construire les routes » (Corniche d'Or de l'Estérel, 8/12) | Mesure automatique au premier passage, références recopiées dans la recette (MR7, #1365) | aucun |
| Moto ou voiture qui touche un cycliste du décor ou le cycliste à l'écran, contact « moto / core » aux images (Corniche d'Or, 8/12) | Marges véhicule du registre de la chaussée (MR9, #1368) | V3 |
| Bornes kilométriques et objets du bord qui lévitent | Objets posés au sol (#869) | V4 |
| Fenêtres de bâtiments enfoncées dans le sol sur une pente | Rez-de-chaussée relevé (#859) | V4 |
| Arbres plantés dans la mer, au large ou le long de la côte | Eau d'une tuile prise seulement dans les tronçons de route proches (corrigé au lot MR8, 8/12) ; contrôle « arbres hors de l'eau » du contrôle du sol | V4 ; jeu, pas la recette |
| Points sombres sur la mer au loin, vers l'horizon (Corniche d'Or km 16, 9/12) | Forêts lointaines en imposteurs posées sans regarder l'eau du monde : seuls les grands lacs les écartaient (corrigé au lot MR11) ; contrôle « forêts lointaines hors de l'eau » du contrôle du sol | V4 mineur au loin ; jeu, pas la recette |
| Grande masse noire qui couvre l'écran, ou bande de terrain qui enjambe la route (lac de Varèse km 7,8 et km 22, 12/12) | Aller-retour sur la même route : les deux passages gardaient jusqu'à 4,6 m d'écart d'altitude, la chaussée du dessus et ses talus étaient vus par en dessous. Deux passages parallèles à moins de 12 m d'écart prennent une seule altitude (MR21) | V6 ; jeu, pas la recette |
| Baobabs, acacias et termitières à Hawaï ou dans les Keys (Oahu, Maui, Kona, 12/12) | Petites îles absentes de la carte de Köppen : la bande de latitude « aride » donnait la savane. Biome régional jungle pour Hawaï et le sud de la Floride (MR21) | V8 ; jeu, pas la recette |
| Route ÉCHEC « erreurs de Godot : index_array_len==NO_INDEX_ARRAY, Invalid array format for surface » (Keys, 12/12) | Tronçon tout entier sur un pont long : talus sans triangle refusé par Godot (corrigé au lot MR21) | jeu, pas la recette |
| Route ÉCHEC ou ENVIRONNEMENT « sol : délai de 30 min dépassé » ou « compte absent » (Kona 46 km, Islande 55 km, 12/12) | Contrôle du sol plus long que son délai fixe sur une route longue et très plantée : délai d'une minute par km au moins (MR21) | aucun : environnement |
| Troncs d'arbres dessinés devant le feuillage | Faces des cônes et troncs retournées (#762) | V9 |
| Route qui commence ou finit nulle part | Chaussée prolongée avant le départ et après l'arrivée (#691) | V1 |

Pas reproduit : « cratères bizarres le long de la route » du Circuit des Prés (essai du 16/11).
