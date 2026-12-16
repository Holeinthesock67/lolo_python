# Notes de version d'OpenRide Linux

Toutes les évolutions notables, version par version, au format [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Le numéro unique se trouve dans le fichier `VERSION` ; `scripts/bump-version.sh X.Y.Z` le change partout (lot O2).
Depuis le 22 novembre 2026, les PR n'écrivent plus ici : chaque lot laisse ses lignes dans `docs/changements/<LOT>.md`, recopiées par la passe de doc (`docs/changements/README.md`).

## 6.0.3 – 2026-12-16

> Passe de doc du 16 décembre (`main` df3c19c) : notes MR27, MR28 et MR29 de `docs/changements/` recopiées ici et dans `docs/SUIVI_AVANCEMENT.md`, puis retirées.

### Ajouté
- 27 routes construites avec « Construire les routes » rejoignent les packs livrés avec le jeu (26 dans « Routes du monde », le Col d'Izoard dans « Cols célèbres ») : une réinstallation depuis GitHub les remet sans la sauvegarde. Le jeu passe de 29 à 56 routes livrées, de 615 à 1 343 km (MR27, #1439).
- Les 7 routes refusées au premier versement (MR27) par le contrôle aller-retour, corrigées puis relues, rejoignent le pack « Routes du monde » : Altes Land, Baie de Somme, Route des Crêtes de Cassis, Rive sud du lac de Garde, Marais poitevin, Seine de Giverny aux Andelys, Strandvejen. Le jeu passe de 56 à 63 routes livrées, de 1 343 à 1 516 km (MR29, #1444).

### Modifié
- Une route construite dans « Mes routes » puis livrée dans un pack du jeu prend la version du pack, à son relief (IGN en France et FABDEM ailleurs pour « Routes du monde »), quand le pack s'installe (Contenus → Installer, fin de « Mettre à jour ») ; l'ancienne version est mise de côté dans `~/.local/share/openride/routes-remplacees/`, jamais effacée, et remise si le pack ne peut pas l'installer. Elle restait avant pour toujours en relief Copernicus (MR28, #1440).

## 6.0.2 – 2026-12-15

> Version préparée le 15 décembre (date à corriger au jour de la publication si elle change). Passe de doc du 15 décembre (`main` 10f96d09) : notes AG1, DW1, FIL1, MR19 à MR26, PF1, PF2 et RI1 de `docs/changements/` recopiées ici et dans `docs/SUIVI_AVANCEMENT.md`, puis retirées (MR23 et MR25 : documentation pour les agents seulement, aucune ligne ici).

### Ajouté
- Fil rouge en séance libre (Réglages › Séance, coupé par défaut) : une petite mission toutes les 2 à 3 minutes (cadence, sprint, récupération, régularité, montée, descente, rattraper un bot), jamais deux fois la même ; réussie ou ratée, la suivante arrive (FIL1, #1429).

### Modifié
- « Mes routes » : un lieu homonyme trouvé loin des autres points (autre île, autre ville) est refusé à la création, avec le conseil de préciser le nom (MR19, #1403).
- Courses à beaucoup de coureurs : le calcul de chaque pas est plus court (placement des coureurs lointains non examiné, vitesse d'équilibre du Grand Prix calculée plus vite), sans aucun changement de comportement (PF2, #1415).

### Corrigé
- Contenus → Installer, la fin de « Mettre à jour » et de « Réinstaller », la compilation d'une trace et les commandes du compilateur prennent la carte OpenStreetMap dans une zone locale (Docker), comme « Construire les routes » : plus aucune requête vers un serveur Overpass public (overpass-api.de nous a bannis le 12/12). Sans Docker, plus de repli silencieux vers les serveurs publics : la route attend, avec la raison écrite et l'aide (`openride-compiler carte-locale`, LISEZMOI chapitre 8) ; l'installation le signale (MR20, #1407).
- Une route livrée dans un pack après la construction du paquet du jeu s'installe (elle restait absente) (MR20, #1407).
- « Construire les routes » : route sortie de la zone de carte reconstruite une fois sur une zone élargie ; réponses de la carte rangées dans le cache de la zone ; extrait Geofabrik vérifié contre la somme MD5 de son jour ; panne de Docker ou de disque comptée en ENVIRONNEMENT au lieu de RÉSEAU sans fin ; un seul « creer » ou « construire » à la fois ; zones pas servies depuis deux mois effacées ; image Docker de la carte locale figée et reconstruite quand ses fichiers changent (MR20, #1407).
- « Construire les routes » : après une mise à jour qui change l'image de la carte locale, les routes dont la zone était déjà prête ne tombent plus en panne d'environnement ; plus d'attente de 30 min puis RÉSEAU à l'étape réseau de chaque route (MR22, #1420).
- Plus de grande masse noire sur une route qui repasse par le même chemin dans l'autre sens ; Hawaï et le sud de la Floride ont une végétation tropicale, plus la savane africaine ; plus d'erreur Godot sur un tronçon posé tout entier sur un long pont ; le contrôle du sol d'une longue route n'est plus coupé au bout de 30 min (MR21, #1414).
- Mes routes : plus de petit aller-retour caché vers un centre de village ou un aéroport (bande noire à l'embranchement, image d'un demi-tour) ; la côte sèche de Hawaï n'a plus de baobabs ni de termitières ; le contrôle du sol d'une longue route en diagonale ne dépasse plus son délai (Kona, Islande) (MR24, #1431).
- Les watts économisés à l'abri (« −X W » du HUD, kJ du bilan) ne dépassent plus la puissance qu'il faudrait pédaler seul (descente derrière un camion : « −865 W » devient « −562 W ») et sont donnés aux pédales ; un seul seuil « à l'abri » pour le HUD, les watts et le bilan ; le temps dans la roue ne compte plus à l'arrêt ; le journal porte l'abri de la physique ; ressenti « ftms » : l'abri ressenti tient compte du vent ; Grand Prix : le vent contraire entre dans les watts économisés (DW1, #1408).
- Le halo lumineux (glow) ne clignote plus toutes les 20 à 40 s en high ; sous forte charge, la brume volumétrique du high passe en brume légère. Menus, écran Prêt et bilan ne sont plus redessinés 30 fois par seconde mais seulement quand leur contenu change ; HUD, encart des bots, profil d'altitude, fenêtre des tuiles, ombre des nuages et horizon ne sont plus refaits à chaque image ; sous un menu plein écran, le décor du fond est dessiné à 30 images/s (PF1, #1409).
- Le rappel de la ligue (samedi 18 h, dimanche midi) est remis à chaque installation et à chaque réinstallation ; le bilan de « Réinstaller OpenRide » dit en mots s'il est en place (AG1, #1413).
- « Réinstaller OpenRide » dit en fin de réinstallation si Docker est prêt pour la carte OpenStreetMap locale, sans jamais faire échouer la réinstallation ; les copies des skills `nouvelle-route` et `revue-captures` sont prises dans le dépôt (RI1, #1412).
- Le workflow « Réinstaller OpenRide joint aux versions » peut joindre à une version déjà publiée un LISEZMOI pris sur une autre branche (rafraîchi le 13 décembre sur la v6.0.1) (RI1, #1412).
- Carte OpenStreetMap locale : l'archive du serveur Overpass est vérifiée contre une empreinte figée dans le dépôt, la même sur tous les PC (au lieu de la confiance au premier téléchargement) (MR26, #1434).
- Contrat IPC : commandes et messages du monde ouvert marqués retirés ; LISEZMOI, fiche IA et procédure du passage en privé : script d'envoi des captures propre au PC, rappel de la ligue, `mes_routes.py livrer` impossible avec le seul jeton en lecture seule (AG1, #1413).

## 6.0.1 – 2026-12-12

> Passes de doc du 9 et du 12 décembre : notes MR4 à MR18, J9-R8 et TU1 de `docs/changements/` recopiées ici et dans `docs/SUIVI_AVANCEMENT.md`, puis retirées. MR18 (#1401) est entré sur `main` juste avant l'étiquette `v6.0.1` (05ef8ec9) : il fait partie de la version.

### Créer et livrer de nouvelles routes (lots MR4 à MR7, MR18)
- `mes_routes.py creer ID --nom N --lieu L …` : recette d'une nouvelle route depuis des lieux publics nommés (OpenStreetMap), pré-contrôlée et rangée, sans agent ; `--correction` pour un tour de correction, deux au plus (lot MR5, #1361).
- `mes_routes.py livrer ID --pack P` : une route acceptée à la revue des captures est mesurée au relief du pack visé, recopiée dans le pack du dépôt avec ses références, et proposée par une PR en brouillon ; la copie du jeu ne change pas de branche (lot MR5, #1361).
- Fiche des nouvelles routes en quatre gestes (créer, construire, relire, livrer) pour tout agent (Claude, Gemini…), reprise dans AGENTS.md (lot MR5, #1361).
- À la fin de « Mettre à jour », les routes livrées avec le jeu qui manquent (pack jamais installé, route ajoutée à un pack) sont installées comme par Contenus → Installer ; une panne de carte ne fait pas échouer la mise à jour. Commande `openride-core routes-livrees [--essai]` (lot MR6, #1362).
- Une route nouvelle de « Mes routes » (recette sans références, comme l'écrit le skill nouvelle-route) est construite en mode mesure au premier passage, et ses références mesurées sont recopiées dans la recette ; elle était refusée (« références à mesurer », Corniche d'Or de l'Estérel, 8 décembre) (lot MR7, #1365).
- « Construire les routes » trouve les images du banc de captures dans le dossier du scénario (captures/nominal) : le deuxième essai réel (8 décembre) avait 4 images prises mais un bilan « 0 image(s) sur 3 », route laissée en ENVIRONNEMENT (lot MR4, #1360).
- « Mes routes » : la carte OpenStreetMap de chaque nouvelle route vient d'un extrait Geofabrik découpé autour de la route et servi en local (conteneur Docker, le temps de la route) ; plus aucune requête vers les serveurs Overpass publics, qui nous ont bannis le 12 décembre (MR18, #1401).

### Décor
- Une moto pouvait toucher un cycliste du décor ou le cycliste à l'écran (banc de la Corniche d'Or de l'Estérel, 8 décembre : 19 images « moto / core ») : le registre de la chaussée garde maintenant une marge en travers entre un véhicule et un cycliste du décor, un petit écart derrière un véhicule devant le cycliste, et envoie à l'engine la vitesse corrigée d'un véhicule poussé devant le cycliste (lot MR9, #1368).

### Ajouté
- Les tunnels ne sont plus des tubes gris : chacun prend un thème fantaisie, néon années 80, aquarium avec poissons et bulles, hyperespace aux étoiles qui filent ou grotte de cristaux qui brillent. Le thème d'un tunnel change chaque jour ; l'entrée s'entoure d'un cadre lumineux à la couleur du thème. (TU1).

### Amélioré
- « Construire les routes » : une capture n'échoue plus parce que le cache de relief ou la liste du scanner de confidentialité a changé pendant le banc ; nouvelle commande `mes_routes.py recapturer` pour refaire contrôles et images d'une route déjà construite sans la reconstruire. (MR12, #1385).
- `mes_routes.py creer` : recherche des lieux limitée au pays annoncé, réessais quand Nominatim ne répond pas, attente de la fin d'un passage en cours, et `--lot FICHIER` pour créer plusieurs routes d'un coup. (MR12, #1385).
- Routes plates : la longueur et le dénivelé mesurés gardent une marge d'au moins 10 m (100 m au-delà de 1 km), le pas d'arrondi de la référence ; 5 % de 20 à 120 m de dénivelé refusait à tort (Loire, Camargue). (MR12, #1385).
- Nouvelles routes : le pré-contrôle refuse une route qui refait plus de 1 km sur la même chaussée (point au bout d'un cul-de-sac, nommé dans le refus ; `aller_retour = true` si c'est voulu) et alerte quand la longueur s'écarte de plus de 20 % de la longueur demandée (`creer --longueur-km`, `longueur_km` d'un lot). (MR12, #1385).
- Contrôle des packs : une ligne d'eau longée deux fois par la route (aller-retour) n'est plus déclarée dans le mauvais tronçon. (MR12, #1385).
- Construction et pré-contrôle : à l'abord d'un tunnel creusé sous une falaise, le relief de la falaise n'est plus pris pour la route (cap de Formentor : fausse pente de 33 %, route refusée). (MR12, #1385).
- Nouvelles routes : un détour court en aller-retour vers un lieu nommé (au plus 3 km et 20 % de la route) donne une alerte au lieu d'un refus ; les longs aller-retours restent refusés. (MR14, #1390).
- « Construire les routes » : une capture n'échoue plus parce qu'une recette ou la liste des routes à construire ou à installer a changé pendant le banc, ni pour un seul contact de la circulation (noté pour la relecture). (MR15, #1391).

### Corrigé
- Arbres plantés dans la mer au large des routes côtières (Corniche d'Or de l'Estérel, 8 décembre) : une tuile reçoit maintenant toute l'eau du monde qui la touche, et plus seulement celle des tronçons de route proches ; le contrôle du sol de chaque route vérifie qu'aucun arbre ne reste dans l'eau. (MR8, #1367).
- Fin de séance : véhicules et cyclistes du décor restent figés derrière l'écran de bilan, comme le core qui ne les fait plus avancer. Avant, l'affichage les faisait encore rouler à leur dernière vitesse, et une moto qui suivait le cycliste le traversait (banc de la Corniche d'Or de l'Estérel du 9 décembre, « moto / cycliste à 0 m »). (MR10, #1377).
- Des points sombres (forêts lointaines) flottaient sur la mer vers l'horizon des routes côtières (Corniche d'Or de l'Estérel, 9 décembre) : les forêts lointaines évitent maintenant toute l'eau du monde (mer, lacs, rivières), comme les arbres proches depuis MR8 ; le contrôle du sol de chaque route vérifie qu'aucune ne reste sur l'eau. (MR11, #1380).
- Routes du monde et « Mes routes » : le long d'une très grande forêt, le décor et la route ne restaient plus en attente pendant des kilomètres (Wachau : 14 km sans tuile chargée). Les grandes zones de végétation sont découpées par carré de 1 km, comme les grands lacs. (MR13, #1389).
- Routes du monde et « Mes routes » : quand le parcours repasse sur la même route (aller-retour court, boucle dans un village), les deux passages ont la même altitude ; plus de chaussée ni de tunnel en double à 1 ou 2 m de hauteur (bande noire à l'écran au lac de Garde). (MR16, #1392).
- Circulation et cyclistes du décor : après une image lente (capture d'écran, chargement), ils avancent du même temps que le cycliste affiché. Avant, Godot ne comptait que 0,124 s pour une image de 0,5 s : une moto qui roulait 6,5 m devant le cycliste se retrouvait sous ses roues le temps d'une image (captures de la Baie de Somme du 11 décembre, « moto / cycliste à 0 m »). (MR17, #1393).
- « Réinstaller OpenRide » installe à la fin les routes livrées avec le jeu qui manquent (comme « Mettre à jour », lot MR6) ; une panne de réseau ne fait pas échouer la réinstallation. (J9-R8).
- La vérification courte contrôle aussi les icônes « Mettre à jour » et « Construire les routes ». (J9-R8).
- L'archive datée du jeu garde le contenu des packs livrés (Paquet), plus seulement le lien laissé par le dossier unique. (J9-R8).

## 6.0.0 – 2026-12-08

> **Pourquoi 6.0.0 après 2.0.0.** Les numéros 3.0, 4.0 et 5.0 nommaient des étapes du plan (cahiers `docs/3.0/` à `docs/5.0/`) et n'ont jamais été publiés seuls ; seule une préversion `v2.1.0-beta.1` est sortie entre-temps. Tout ce qui est entré sur `main` depuis la 2.0.0 du 4 novembre est publié d'un coup sous le numéro 6.0.0, celui de la dernière étape du plan (issue #1312). Il n'y aura pas de 5.0.
>
> Passe de doc du 5 décembre, complétée le 6 décembre (lots fusionnés du 3 au 6 décembre, `main` 97b98e8d ; le 6 décembre : #1301, #1325 à #1328, #1330, #1331, #1332, #1339) : les 37 notes de `docs/changements/` recopiées ici et dans `docs/SUIVI_AVANCEMENT.md` puis retirées (`CS4.md` retiré sans recopie : ses lignes étaient déjà là depuis le 3 décembre), et les lots fusionnés sans note (#1310, #1315, #1319, #1320) relevés d'après leurs PR. Passes précédentes : 3 décembre (lots du 27 novembre au 3 décembre) et 27 novembre (lots du 22 au 27 novembre), plus bas dans cette section.

### Complément : lots fusionnés du 6 au 7 décembre, dans la 6.0.0 (notes recopiées le 9 décembre)

- Toutes les données du jeu sont dans `~/OpenRide` : parcours compilés (`Parcours/`), packs livrés (`Paquet/`) et caches du compilateur (`Cache/compilateur/`) y sont déplacés seuls au premier lancement, une fois, après une sauvegarde vérifiée des profils ; contrôle « même nombre de fichiers et même taille » avant et après, bilan en mots ; rien n'est effacé si une étape échoue ; un lien reste aux anciens emplacements pour revenir à une version plus ancienne ; `Cache/monde` n'est jamais touché (lot J9-R4, #1287).
- Fiche `docs/PROCEDURE_IA_REINSTALLATION.md` pour qu'une IA sauvegarde, réinstalle ou répare OpenRide (citée par `AGENTS.md` et `CLAUDE.md`, copiée sur le disque externe et dans `~/OpenRide/Outils/`) (lot J9-R4, #1287).
- Copie des skills `nouvelle-route` et `revue-captures` dans le dépôt (`docs/skills/`), dans `~/OpenRide/Outils/skills/` et sur le disque externe à chaque grosse sauvegarde (lot J9-R4, #1287).
- L'icône « Construire les routes » est remise par `scripts/install.sh`, donc à chaque installation, réinstallation et réparation (avant : script à part, à relancer à la main) (lot J9-R4, #1287).
- Grosse sauvegarde sur un disque externe **NTFS** (lisible sous Linux et sous Windows, monté par ntfs3 ou ntfs-3g), ext4 toujours accepté, FAT et exFAT refusés avec l'explication ; liens durs essayés pour de vrai sur le disque ; liens symboliques et droits Linux gardés dans `manifeste.json` de chaque copie et refaits à la remise ; noms illisibles sous Windows copiés quand même et dits ; dates arrondies par NTFS tolérées (lot J9-R4, #1287).
- Le disque peut servir à autre chose : tout est dans le dossier `OpenRide/` de sa racine (ex-`OpenRide-Sauvegarde/`), créé s'il manque ; rien n'est lu, écrit ni effacé en dehors ; `Donnees/derniere.txt` remplace le lien `derniere` (lot J9-R4, #1287).
- Grosse sauvegarde : quand le dépôt du PC est incomplet (clone partiel), la copie datée du jeu est reprise depuis GitHub au lieu d'être sautée ; si elle manque quand même et qu'aucune version du jeu n'est sur le disque, le bilan dit « Données sauvegardées, mais la copie du jeu manque » au lieu de « Tout est sauvegardé » (lot J9-R7, #1358).
- Historique : si la liste des séances n'arrive pas (réponse perdue pendant un gel de l'image), le jeu la redemande toutes les 10 s, 6 fois au plus, au lieu de rester sur « Chargement… » (lot HR1, #1348).
- Diagnostic : la ligne « [bande] » du journal (sonde du lot BG1, #1237) est retirée ; le clignotement de la bande des écarts n'a plus été revu et le fil est fermé (6 décembre). Rien ne change à l'écran (lot B1, #1346).
- Journal : la ligne « Échauffement » donne toutes les 5 s la puissance et la cadence moyennes des 5 dernières secondes (avant : la puissance de l'instant, sans cadence). Rien ne change à l'écran ni sur le vélo (lot B3, #1345).
- Documentation : 20 vieux audits, revues, recettes et études d'octobre à mi-novembre rangés dans `docs/archives/` (liens mis à jour) ; mentions périmées du monde ouvert corrigées dans le README et les crédits du guide ; contrat `worldgen_v1.md` et § 13 de `world_format_v1.md` marqués « retiré » (lot MO3) ; `SUIVI_AVANCEMENT.md` allégé de 277 à 166 Ko : les 289 lignes déjà cochées jusqu'au 3 décembre rangées dans `docs/archives/`, toutes les cases ouvertes gardées (lot MD1, #1347).
- Le banc de captures ne compte plus comme une écriture du jeu le journal que « Construire les routes » écrit dans ~/OpenRide/MesRoutes/passages (faux échec du premier essai réel, 7 décembre) (lot MR3, #1355).
- Banc : l'essai d'endurance relance l'engine s'il meurt (2 fois au plus), reprend la séance ou la manche et compte l'incident à part (« engine relancé ») ; rien ne change dans le jeu (lot EN1d, #1352).
- Sonde de performance (`--perf-probe`) : colonnes `obj_total`, `resources`, `orphans` (objets, ressources et nœuds orphelins de Godot) ; essai d'endurance : `--manches N` arrête la saison après N manches (lot ME1, #1349).

### Retours de l'essai du 5 décembre et confidentialité (lots BR6, GA1, GR1, IN1, MN1, #1325)
- Dernier survivant : les bots attaquent avant les arches (toujours s'ils sont menacés) et vident leur réserve au fil de la course, au lieu de rouler à l'économie jusqu'au bout ; le bandeau écrit « X attaque » (lot BR6, #1332).
- Dernier survivant : le bandeau « À FAIRE · Ne sois pas dernier à l'arche » ne s'affiche plus toute la course, seulement sur les 500 premiers mètres, puis quand tu es dernier à 500 m de l'arche ou moins (« Passe X avant l'arche : N s ») (#1325).
- Plus de bandeau « Erreur du core [busy] : Garage impossible pendant une séance » au départ automatique d'une partie ; le Garage ouvert par le joueur ne change pas (lot GA1, #1326).
- Ambiance sonore : les grillons et les cigales se taisent l'hiver, au-dessus de 1 500 m (atténués dès 1 200 m) et dans les biomes froids (alpin, polaire, toundra, hauts plateaux) (lot GR1, #1327).
- Le journal n'écrit plus d'adresse Bluetooth complète (messages de bleak compris) ni le nom annoncé par le trainer ou la ceinture : adresse courte `…:XX:XX:XX` et « nom masqué » ; pour garder une ceinture : `openride-core devices --save`. L'export de l'engine passe le contrôle de confidentialité sur `openride.pck` (lot IN1, #1328).
- Réglages › Avancé : « Télécharger les cartes » et « Cache du monde » ne sont plus au menu (sans effet depuis le retrait du monde ouvert ; clés gardées dans `config.toml`, `~/OpenRide/Cache/monde` pas touché). Écran du départ : « Routes et décor : © contributeurs OpenStreetMap, licence ODbL ». Classement de la ligue : l'équipe de chaque rival est écrite à côté de sa pastille (lot MN1, #1330).

### Monde ouvert et code mort retirés (lots CM1, CM2, CM3, MO3, BD1 ; #1301)
- Monde ouvert retiré du code (décision du 4 décembre) : générateur `openride_compiler.worldgen` et ses commandes (`world-measure`, `world-prefetch`, `openride-worldgen*`), lecture du format « monde vivant », commandes IPC `world_map`, `world_regions`, `world_pin`, champ `open_world` de `state` et `world_status` ; clés du générateur dans `[open_world]` ignorées si présentes. Gardés : globe et sélecteur de parcours, recherche de lieux, réglages `[open_world] cache_dir`, `network`, `cache_max_gb`, et toute la chaîne des parcours compilés (MO3, CM3).
- Code mort retiré : 17 fonctions Python et 14 fonctions GDScript jamais appelées, restes du lot IM1 dans `session.py` (CM2) ; 18 scénarios du banc des menus et recettes de la file des bancs du monde ouvert ou d'un seul lot déjà passé (CM1).
- Banc des menus : le scénario `qualite` garde la qualité haute de son en-tête malgré `--qualite` (BD1).

### Ligue d'hiver : podium, classique, pause et calendrier (lots CH4b, CH5, CH8)
- À la fin d'une saison, l'écran de la ligue montre le podium des trois premiers (marches « Or », « Argent », « Bronze », « Toi » écrit sur la tienne) et le trophée gagné en titre ; « Classement complet » garde les 12 coureurs à côté. Sans trophée, la raison est écrite. Le trophée (or, argent, bronze ou régularité) rejoint la Collection, famille « Ligue d'hiver », une édition par saison (lot CH4b, #1298).
- La **classique** de 1 h 30, à la date que tu choisis (un samedi ou un dimanche de la saison), contre tes 11 rivaux : points × 1,5 en plus de tes 6 meilleures manches ; la date s'inscrit dans « Prochaine course » de la séance conseillée (lot CH5, #1293).
- « Mettre la saison en pause » (maladie, voyage : le calendrier gèle, 4 semaines au plus) et « Reprendre la saison » ; « Calendrier » des 8 manches avec leur date et ton résultat écrit (lot CH8, #1299).
- Séance conseillée : « Lancer la manche N » quand la manche de la semaine reste à courir, et « Prochaine course » la nomme quand aucune course n'est annoncée (lot CH8, #1299).
- Écran de la ligue : le classement est redemandé s'il ne revient pas (manche faite affichée après la course) (lot TI2, #1288).

### Trainer, échauffement et HUD (#1320, #1310, TI2)
- Échauffement avant une course : l'écran écrit « Cible 202 W » en grand et « Ta puissance : X W » dessous (« — W » sans mesure) ; le journal note toutes les 5 s le temps, la cible et la puissance (#1320).
- Trainer : à la fin de l'échauffement en ERG, OpenRide reprend le contrôle du trainer avant la première pente ; si le frein ne répond pas (consigne ferme, cadence de 60 tr/min ou plus et moins de 50 W pendant 5 s), il reprend le contrôle et renvoie la consigne, au plus toutes les 10 s. Corrige les 31 s sans résistance au départ de la manche du 5 décembre ; validé sur le vélo le jour même (#1320).
- Classement du Grand Prix et de la Course dans le thème sombre des panneaux du HUD au lieu du fond crème ; la ligne « Toi » reste écrite, sur fond or (#1310).
- Écran Appareils : la recherche ne reste plus bloquée sur « Recherche en cours… » quand sa réponse se perd pendant un ralentissement du jeu ; elle est relancée, puis un message dit de la relancer (lot TI2, #1288).

### Relief affiché à 150 % pour tous (lots RP1 à RP4, #1250)
- Le relief affiché passe de 250 % à 150 %, valeur gardée après l'essai du 2 décembre sur l'Alpe d'Huez ; la physique, la résistance du trainer et la pente du HUD ne changent pas (RP1).
- Le réglage « Relief exagéré » quitte Options › Graphismes : une valeur choisie avant est mise en commentaire dans `config.toml` au lancement (copie `.bak`), comme les autres réglages retirés (RP4).
- En montée, la route paraît un peu plus raide : le regard suit moins la pente et le champ de vision se resserre dès 7 % environ (RP3).
- Maisons des parcours réels jugées au relief de 150 % : moins de maisons retirées dans les villages en pente, seules celles dont le socle dépasse 1,5 m à l'écran disparaissent (RP2).

### Style « dessin animé », fin de la série (lots CS5 à CS7)
- La chaussée passe en aplat (grain de l'enrobé et du gravier retiré, marquage inchangé), la croûte de la lave prend l'ombrage à paliers, les contours s'effacent dans le brouillard (fond marin du récif, brume). Cyber-Rogue garde entièrement son image pendant une run (lot CS5, #1255).
- Qualités moyenne et haute : le feuillage des arbres, l'herbe et les forêts lointaines ne sont plus hachurés de traits ; silhouettes et troncs gardent leur trait, qui s'efface plus tôt sur le feuillage (150 m). Image plus calme en forêt et moins de travail pour la carte graphique (lot CS7, #1261).
- Guide du style (`docs/STYLE_DESSIN_ANIME.md`) : comment le choisir, ce qu'il change, son coût dans les trois qualités, les planches de référence et les règles pour un nouvel objet ; texte d'aide du réglage « Style graphique » mis à jour (lot CS6, #1253).
- Écran des records : la liste des montées et des sprints se remplit quand le parcours finit de charger, même si l'écran est déjà ouvert (avec CS5).

### Parcours réels et « Routes du monde » (lots PC1 à PC5, RL4, SPS1, SP1b ; #1248, #1267, #1277, #1302)
- Les cols célèbres, le Tour du lac d'Annecy et les routes du monde portent l'étiquette « monde » dans la liste des parcours : un filtre les rassemble ; dossiers installés, records et ligue inchangés (lot PC3).
- Les routes du pack « Routes du monde » se compilent sur le relief au sol (IGN RGE ALTI en France, FABDEM ailleurs, Copernicus en repli) : plus de route qui « monte » sur les toits et les arbres en ville ; l'horizon garde Copernicus ; crédits IGN et FABDEM sur les fiches et le manifeste du pack ; `openride-compiler build --relief copernicus|fabdem|ign` (lot RL4).
- Irohazaka finit au plateau d'Akechidaira (7,6 km, 440 m), sans le tunnel vers le lac Chūzenji (lot PC2d).
- La mer découpée d'îles se construit 15 fois plus vite (tuiles du terrain plus jamais bloquées derrière elle) ; le terrain ne traverse plus le tube d'un tunnel en virage (lot PC2e, #1277).
- Les spectateurs des derniers lacets des cols ne flottent plus en l'air et ne sont plus enfouis (jusqu'à 5 m en l'air au sommet du Stelvio) ; plus de spectateurs au creux des épingles les plus serrées (lot SPS1, #1269).
- L'Avenue de la Lagune a son épingle sur le globe (ville néon inventée) (lot SP1b, #1270).
- Outils du compilateur : `pack-check` (contrôle d'un pack construit, un rapport par route, clé `hors_paquet`), `route-pack-build --mesurer`, procédure de finition des routes du monde (`docs/6.0/PROCEDURE_FINITION_ROUTES_DU_MONDE.md`) (lots PC1, PC2a, PC5).

### Créer de nouvelles routes (lots NR1 à NR3, MR1, MR2 ; outils, rien ne change dans le jeu)
- `openride-compiler route-precheck` : en 1 à 3 minutes et sans Godot, dit si une recette de route est acceptée, acceptée avec alertes ou refusée, avec les raisons en mots (point hors route, altitude, longueur ou dénivelé, pente, marches, tunnels, voies rapides, détour, zone privée, route qui repasse sur elle-même, relief lu) (lots NR1, NR3, #1273).
- OpenStreetMap demandé à trois serveurs Overpass à tour de rôle (`OPENRIDE_OVERPASS_URLS` pour une autre liste) : une erreur 502 d'un serveur ne fait plus perdre une route ; état RÉSEAU distinct d'un refus ; `route-prefetch` précharge la nuit en `--offline` et mesure la densité du décor (lots NR2, NR3).
- Icône « Construire les routes » : construit, contrôle et capture les nouvelles routes du pack local « Mes routes », puis prévient par une notification, un son et une fenêtre de bilan ; refuse de démarrer pendant le jeu, un banc ou le samedi de 9 h à 12 h ; nettoyage du pack à chaque clic, pas de démarrage sous 20 Go libres (lot MR1, #1271).
- « Construire les routes » distingue un échec du PC, d'un outil ou du réseau d'un défaut de la route (colonne « Cause » du bilan), attend la dernière image au lieu d'une durée fixe, règle ses délais sur les durées mesurées et ne démarre pas si OpenStreetMap est injoignable (lot MR2, #1318).

### Sauvegarder et réinstaller (lots J9-R1 à J9-R3, J9-R6 ; #1276, #1279)
- Programme « Réinstaller OpenRide » (icône du bureau, racine du disque externe, pièce jointe des versions GitHub) : réinstalle le jeu depuis GitHub, le disque externe ou l'archive du PC, à la version choisie (retour en arrière possible), avec Python, les bibliothèques et Godot aux versions figées (`versions.toml`, `requirements-figees.txt`), remet les profils, fait une vérification courte et dit en mots « Tout est bon, vous pouvez rouler » ou quoi faire. Rien n'est effacé, `Cache/monde` n'est jamais touché.
- « Sauvegarder tout sur le disque externe » (icône, et Réglages › Sauvegarde et réinstallation) : copie complète datée de tout OpenRide sur un disque ext4, incrémentale, taille montrée avant, bilan en mots ; proposée avant chaque mise à jour quand le disque est branché.
- Sauvegarde rapide des données du joueur à chaque lancement par l'icône, à chaque mise à jour et avant une réinstallation (10 gardées, les 5 dernières restaurables depuis le menu) ; copies de profils « avant la mise à jour » portées de 3 à 10.
- LISEZMOI complet en 11 chapitres (`docs/INSTALLATION.md`, copié en `LISEZMOI.txt` sur le disque) ; « Aide : sauvegarder et réinstaller » l'affiche dans le jeu, chapitre par chapitre.
- Désinstallation en une commande : `scripts/desinstaller.sh` (`--essai` pour voir, `--jeu` pour mettre aussi le dossier du jeu à la corbeille après son archive datée) ; profils, séances, parcours, caches et `Cache/monde` ne sont jamais touchés. Chapitre 3 du LISEZMOI (lot J9-D, #1331).
- « Mettre à jour » et « Réinstaller OpenRide » marchent avec un dépôt GitHub privé grâce à un jeton en lecture seule posé sur le PC (`~/.config/openride/github-jeton`, ou `gh`), jamais écrit dans les journaux ; sans jeton, rien ne change, et un échec le dit en mots (lot J9-D, #1331).
- `scripts/bump-version.sh` met aussi à jour `versions.toml` et la ligne « Version du jeu décrite » du LISEZMOI (audit des écarts du 5 décembre).

### Outils de test, CI et bancs (lots CI1, CI1b, TI2, BM5, REP2, BG1, RC18, #1315, #1319)
- CI dosée selon le risque : une PR ordinaire passe des contrôles rapides ; la suite complète tourne sur chaque train et avant chaque fusion ; le banc PC est réclamé d'office quand l'engine, le pilote du trainer ou la physique sont touchés (lot CI1, #1286) ; niveau calculé sur les vrais changements de la PR (lot CI1b, #1300).
- Tests instables triés selon l'usage, relevé dans `docs/TESTS_INSTABLES.md` (lot TI2, #1288).
- Banc des menus : attente du décor du départ alignée sur `end_session` (120 s) (BM5) ; répétition de l'essai fiable (échauffement du vrai profil, Collection, Ligue quel que soit le jour, relief à 150 % sur l'Alpe d'Huez), recette `rogue_tunnels`, Ligue jouée sur les trois voies (lot REP2, #1297) ; classique choisie au dernier jour de la saison, le banc ne dépend plus du jour (#1315).
- Essai d'endurance à blanc (`essai_endurance.py --court`) : pentes de mémoire de Godot et vidéo jugées depuis la manche 5, saccades des changements de manche listées à part ; seuils et essai complet inchangés (lot EN1c, #1339).
- Délais des bancs fondés sur les durées mesurées : un départ attend la fin du décor (120 s au plus), un banc des menus jamais joué reçoit au moins 1,5 fois la somme de ses passages mesurés (#1319).
- Cyber-Rogue : la run lit enfin la surcharge facultative `~/OpenRide/rogue_balance.toml` (lot R7), comme `rogue_sim` ; sans ce fichier, rien ne change (REP2).
- Diagnostic : ligne « [bande] » au journal quand la bande de course perd des lignes en pleine course (lot BG1, #1237).
- Scanner de confidentialité plus strict : commits de fusion contrôlés, coordonnées vues sur deux lignes et dans l'ordre GeoJSON, adresses Bluetooth à tirets, plus aucune valeur dans les constats, liste des mots interdits obligatoire en CI et au PC (lot RC18, #1309).

> Passe de doc du 3 décembre (lots fusionnés du 27 novembre au 3 décembre, `main` 5939704d) : notes recopiées de `docs/changements/` et lots fusionnés sans note, relevés d'après leurs PR.

### Style graphique « dessin animé » (série CS, lots CS0 à CS4)
- Nouveau réglage **Style graphique** dans Réglages › Graphisme : « réaliste » (par défaut, l'image ne change pas) ou « dessin animé », appliqué sans relancer ; Cyber-Rogue garde son propre style (lot CS1, #1023 ; outillage de mesure CS0).
- Dessin animé : éclairage à paliers du décor, des arbres, des bêtes, des véhicules, de la foule et des cyclistes, ombres portées nettes (lot CS2, #1242).
- Dessin animé : contours sombres autour du décor, des véhicules et des cyclistes, fondus au loin (350 m) ; trait franc des cyclistes et bots proches dans les trois qualités ; arêtes des toits et des murs en « moyenne » et « haute », anticrénelage SMAA (lot CS3, #1245).
- Dessin animé : sol et feuillages en aplats (plaques des prés gardées), sans occlusion ambiante, ombres du soleil à bord net ; le style coûte moins au processeur graphique en « moyenne » et « haute » (lot CS4, #1247).

### Parcours et démonstrations (lots NV2 à NV6, DL1, DL2, DPB1, DPB1c, AN1, SP1)
- Nouveau parcours de démonstration **« Avenue de la Lagune »** : boucle plate de 15 km dans une ville de bord de mer au coucher du soleil puis de nuit (ciel rose et orange, nuit violette étoilée après une dizaine de minutes, brume rose, néons des façades, palmiers, lampadaires, enseignes à noms inventés, guirlandes, voitures garées, trottoirs animés) ; le paysage impose sa lumière quelle que soit l'heure choisie (lots NV2 à NV6, #1089).
- Vingt nouvelles démonstrations de 42 km, chacune dans un seul biome (Route des Alpages, du Littoral, de la Jungle, de la Savane, des Landes, des Canyons, des Dunes, du Delta, de la Taïga, du Bush, des Grands Cèdres, des Nuages, des Chênes, de la Banquise, de l'Altiplano, des Steppes, de la Toundra, puis des Prairies, des Oliviers et des Moissons) (lots DPB1, #1143 ; DPB1c, #1236).
- Les parcours en ligne du jeu de base font au moins 40 km (Col du lacet 40 km) et les boucles au moins 15 km ; les bancs gardent les versions courtes (`--recette`) (lots DL1, #945 ; DL2, #1144). Un groupe de cyclistes du décor qui en rattrape un autre ne rentre plus dans sa queue.
- Pack « Tours célèbres » livré avec le jeu : **Tour du lac d'Annecy** (38 km), un pack de base par ligne dans Réglages › Contenus, couches choisies par le `layers` du `pack.toml` (lot AN1, #943).
- **Choisir sur le globe** : dans la liste des parcours, le globe montre une épingle nommée par parcours installé ; − et + passent de l'un à l'autre, A lance le parcours, Z cherche un parcours, une région ou un lieu ; aucun réseau (lot SP1, #1251).

### Courses, bots et HUD (lots AG1, PB1 à PB6, TT-BONUS, PP6b, PP8b)
- Course et manches « Course » de la ligue : un bot distancé par le premier le chasse en puisant dans sa réserve (le bandeau écrit « suit ») ; dans le final (5 derniers km), les bots jouent le tout pour le tout (lot AG1, #1174).
- Bonus Plume, Casque aéro et Puissance : 30 s et plus forts (masse × 0,8, traînée × 0,6, puissance × 1,20), 4 à 5 s gagnées sur leur terrain ; à la fin d'un bonus, le HUD dit le temps gagné pendant 6 s (lot TT-BONUS, #1093, révision 1.41).
- Le grand chiffre de la puissance est lissé sur environ 8 s, comme en Cyber-Rogue (PB3) ; l'échauffement en ERG précède aussi la Course (PB4) ; pendant 1,5 s après « Terminer et enregistrer », A, Y et Z sont ignorés sur le bilan, qui ne saute plus (PB6) ; conseil « Passe dans une boîte » seulement au Grand Prix et quand une boîte est en vue (PB1) ; écart entre les deux premiers écrit une seule fois (PB2) (lots PB1 à PB6, #1176 à #1182).
- Cyber-Rogue : tunnels de cadence du Diesel à 90 ± 8 rpm, boss avec 5 cibles Z en phase 1 et une cible entre deux ondes de choc en phase 2 (PB5) ; route moins éblouissante (lot R30, #1133).
- Écran Prêt d'une course : « Course ≈ 13 min : allure tenue jusqu'au bout, toi à fond ≈ 11 min », lus sur ta courbe (PP6b, #1100, révision 1.42) ; « Créer un entraînement » calé sur ta FTP, ton 1 min ou ton 5 min, et courbe avant et pendant un plan (PP8b, #1101, révision 1.43).

### Image fluide et premier lancement (lots AC1 à AC6, PG1, PM1 à PM3, MC1, MEM1, FM1, S1-02, HL1)
- Premier lancement, ou après une mise à jour du jeu ou du pilote : « Préparation des graphismes : première fois seulement » sous le menu, avec une barre ; le départ attend la fin de la préparation (jusqu'à 5 min) (lot PG1, #1097).
- Premier départ à froid : plus d'écran figé 5 à 6 s ; tronçons OSM, foule et décor du départ préchauffés une sorte à la fois ; cyclistes du décor moins chers à poser (lots AC1 à AC6, #953, #964, #985, #1066) ; panneaux et portiques posés un par image (PM1, #1233) ; relevé et sonde de l'image du départ (PM2, #1234 ; PM3, #1240, correctif non trouvé).
- Fin de séance : le FIT s'écrit dans un fil à part et par blocs (environ 3,6 Mo au lieu de 260 Mo pour 2 h, mêmes octets), le core ne relit plus le FIT de la séance précédente et ne garde qu'un instantané de course (lots S1-02, #1139 ; FM1, #1214 ; MC1, #1213 ; MEM1, #1206).
- L'écran Historique ne reste plus sur « Chargement… » après un changement de FTP (lot HL1, #1207).

### Décor, sol et parcours compilés (lots CD1, TS1, MP1, MP1c, SR1, AM1, RC25 à RC27, EC10, EC12, RL1, RL2, #984, #1026)
- Une seule chaussée dessinée pour tout le décor : plus de maison sur la route ni sur une amorce, plus de rivière en travers, plus de candélabre ni de spectateur sur la portion d'en face d'une épingle (lot CD1, #1179).
- Sur relief réel, le talus descend jusqu'au sol : la route ne flotte plus (Alpe d'Huez, Ballon d'Alsace, Annecy) (lot TS1, #1249) ; pas de talus sous le tablier d'un pont au relief × 2,5 (#984) ; bornes posées sur la coupe de route de chaque appui (#1026).
- Maisons des villages en pente retirées ou simplifiées à la compilation, rapport par village (lot MP1, #1183) ; maison simplifiée rangée dans le bon tronçon, `verify` accepte de nouveau Annecy et Stelvio (lot MP1c, #1244).
- Couches OSM : grand lac découpé par carré de 1 km (Annecy), lacs, rivières et forêts longés gardés, contrôle des contours bien plus rapide (lot RC27, #1120) ; niveau des rivières borné, carré sur une île sans eau (lot RC26, #1119, `WORLDGEN_VERSION` 12) ; compilations coupées sans temporaires oubliés ni route vide (lot RC25, #1116).
- Vent du décor stable sur toute la durée de la séance (EC10, #1127) ; même décor à chaque tour d'une boucle, forêts qui reviennent, plus d'arbres sur l'eau (EC12, #1134).
- Route qui repasse au même endroit posée sur le sol, pas d'herbe ni de rochers sur les amorces du départ et de l'arrivée (lots SR1, #1106 ; AM1, #1104).
- Relief au sol nu FABDEM, IGN RGE ALTI (pas de 5 m) en France, Copernicus en dernier repli ; écrit pour le monde ouvert, repris pour les routes du monde par RL4 (lots RL1, RL2, #1073).

### Menus, son et retours au menu (lots EC1, EC3 à EC9, EC11, CN1, GB1, ME1, ME2, PA1, RC28, LS1, PE1b)
- Retour au menu après une séance sans bandeau d'erreur, Cyber-Rogue sur les vraies trames du core, piste, Grand Prix et WTF corrigés, prochaine montée gardée d'une trame à l'autre, décor vivant (voitures retenues, bots en pause, cyclistes proches), records du parcours lus dans le profil, plus de photo d'arrivée prise depuis la pause (lots EC1, #1123 ; EC3, #1126 ; EC4, #1125 ; EC5, #1124 ; EC6, #1128 ; EC7, #1130 ; EC8, #1132 ; EC9, #1131).
- Son coupé en fondu hors séance, décor muet en pause, jingles qui ne se coupent plus (EC11, #1129).
- Plus de « Core non joignable » après une action du menu Profil (CN1, #1173) ; plus de « Erreur du core [busy] garage » au bilan (GB1, #1235) ; liste des parcours redemandée seule après un échec (ME1, #1195) ; plus de faux « Départ impossible » (ME2, #1196).
- Profils abîmés repris de leur copie, profil illisible jamais remplacé, réparation proposée (PA1, #1141) ; « Relancer OpenRide maintenant » applique les réglages du menu, fenêtre après des plantages répétés (RC28, #1136) ; sauvegarde de la ligue d'hiver jamais perdue (LS1, #1217).
- Core : enchaîner un autre parcours en session libre à l'arrivée (une séance, un FIT, un tour par parcours) ; bouton et animation à venir avec l'engine (PE1b, #1220).

### Monde ouvert retiré (lots MO0, MO1, MO2a, MO2b, W24, W12b, GL2)
- Le monde ouvert (route créée en roulant) est abandonné depuis le 27 novembre : entrée de l'accueil masquée et outils de banc retirés (MO1, #1226), séance en monde ouvert retirée du core (MO2a, #1229), carrefours et mini-carte retirés de l'engine (MO2b, #1231), documentation alignée (MO0, #1225). Gardés pour de futurs parcours : globe, liste des lieux, compilateur, relief, biomes, eau, ponts, décor vivant. La mini-carte (W24, #1055) et les crédits au départ seulement (W12b, #1152), fusionnés juste avant, sont partis avec lui ; le détecteur de gel du fil principal (`[gel]` au journal de l'engine, GL2, #1054) reste.

### Outils de test, CI et bancs (lots GF1 à GF8, BM2 à BM4, PB7, BF2, ES29, ES29b, CF2, SHA1, IM2, #995, #1224)
- Bancs fiabilisés : monde vide refusé, vitesse imposée sur la pente du parcours, témoin sur main et auto-contrôle de l'outil avant la file, rapport « Joué sur », sonde bornée au roulage, `hello_ack` manquant diagnostiqué, touche perdue par le banc dite comme telle, test de la circulation coupé en trois (GF1 à GF8, #1156 à #1166).
- Banc des menus : gestes sur un menu posé (BM2, #1110), écrans « Tests de FTP » et « Autre séance », souris tenue (BM3, #1227), garde du bilan rejouée, les 58 écrans sur les trois voies le lundi, `--rotation` stable et `--couverture` (BM4, #1258) ; clic attendu selon la vitesse du rendu (PB7, #1192) ; passage sans cache noté « froid » (BF2, #1109) ; répétition sur une copie du vrai profil (`--profils-source`, `--parcours`, scénario `essai_dimanche`) (ES29, #1184 ; ES29b, #1194) ; trois voies en CI le lundi et sur run manuel (#1224).
- Révision IPC calculée depuis un registre (`revisions_ipc/`, `scripts/numeroter_revisions.py`) : deux PR de protocole ne se gênent plus (CF2, #1108) ; actions GitHub épinglées par SHA (SHA1, #1138) ; analyse statique `ruff` en CI (#995) ; fin de séance des modes par leurs adaptateurs, comportement identique (IM2, #1142).
- Contrôle du sol à jour des tunnels (SOL-TUNNELS, avec #984).


> Passe de doc du 27 novembre (lots fusionnés du 22 au 27 novembre) : notes recopiées de `docs/changements/` (fichiers retirés) et lots fusionnés sans note détaillée, relevés d'après les PR fusionnées et leurs cahiers.

### Ligue d'hiver (série CH, lots CH1 à CH7, BR4)
- Nouveau : la **Ligue d'hiver** à l'accueil, une saison de 8 manches (une par semaine) contre les mêmes 11 rivaux, 6 meilleurs résultats comptés, une seule tentative par manche (lots CH1, CH2 : rivaux réglés pour environ 10 % de victoires par manche).
- Chaque manche part dans son mode (Course, Dernier survivant, Grand Prix ou élimination) sur un parcours de son terrain, compte au bilan après l'arrivée (Y puis A maintenu) ; écran de la ligue avec le classement et écran Prêt de la manche (lots CH3a #989, CH3b #1034, CH3c #1020, CH4a #993, CH4c #1035, contrat IPC révision 1.30).
- **Palmarès** des saisons closes : place, points, vainqueur, trophée (lot CH6, #1047, révision 1.40).
- Rappel de la manche par notification de bureau le samedi à 18 h et le dimanche à midi si elle n'est pas courue (`scripts/install-rappel-ligue.sh`, lot CH7, #1046).
- Rivaux reconnaissables : mêmes noms, équipes et caractères d'une course à l'autre, dans tous les modes (lot BR4, #986).

### « Ma puissance » (série PP, lots PP1 à PP9, FO1, PP7v)
- Courbe de puissance du profil (13 durées, 6 mois et 6 semaines, libre ou ERG) et FTP estimée proposée sans jamais l'écrire seule (PP1 #971, PP2 #973) ; écran « Ma puissance » dans le profil (PP3 #975).
- Records de puissance au bilan et signal « FTP à revoir » (PP4 #976) ; « Se connaître » (PP5 #977) ; « Ma forme » : condition et fatigue en mots (FO1 #1002).
- Bots calés sur la courbe du cycliste (PP6 #1021) ; défi « bats ton record » et fantôme du record (PP7 #978) ; trophées de puissance par palier en watts (PP7b #980) et leurs 11 visuels dans la Collection (PP7v #1099) ; le coach lit la courbe (PP8 #979) ; la courbe repart de la remise à zéro des statistiques (PP9 #1039).

### Reprise, fin de séance et retours communs (lots RC1, RC3, FB1, RT1, RT2, RT4, EL1, CR1, RW)
- Une course (Course, Grand Prix, Dernier survivant) est reprise entière après un plantage du core, et une séance ou une course coupée par un arrêt brutal se reprend depuis l'accueil moins de 2 h après (« Reprendre la course », lots RC1 et RC3, #1036).
- Une erreur d'un mode de jeu termine la séance avec son bilan au lieu de la perdre (lot FB1, #1022).
- Même fin dans tous les modes : l'arrivée ne coupe plus la séance, même résultat écrit en séance et en tête du bilan (lot RT2, #1000) ; retours et consignes communs (RT1, #959) ; chaque refus dit pourquoi et quoi faire (RT4, #990).
- Élimination plus longue, écarts aux voisins, victoire marquée et échauffement sur place en ERG avant les courses (lot EL1, #958 ; EL1b, #1043 : éliminés rangés en haut de la piste).
- Mode « Course » à l'accueil : le Grand Prix sans objet, sur tous les parcours libres (lot CR1, #939, révision 1.23) ; réserve des bots sur les listes des modes compétitifs (lot RW, #967).

### Grand Prix des objets (lots GPO1, GPH1, GPL1)
- Objets plus forts et plus longs, boîtes de famille par voie, gestes des bots visibles (lot GPO1, #957).
- « Comment ça marche ? » sur l'écran Prêt et ligne d'aide des voies (lot GPH1, #952).
- Le Grand Prix se court sur une boucle seulement ; Récif, Volcan et Grand Nord ajoutés au mode en restant libres (lot GPL1, #942).

### Accueil, réglages et diagnostic (lots OS1, QG1, DG1, ET1, PZ1)
- Objectif de la semaine à l'accueil (« Semaine : 1 séance sur 2 », lot OS1, #1038).
- Réglages › Graphisme : la qualité graphique s'écrit basse, moyenne ou haute (au lieu de low, medium, high) et sa carte explique chaque niveau en mots (portée, végétation, brume, ombres ; basse si l'image saccade). Le fichier `config.toml` garde `low` / `medium` / `high` : réglages et profils existants inchangés (lot QG1, #1048).
- **Réglages › Diagnostic** : un fichier `.zip` à joindre à un signalement, sans donnée privée, rien n'est envoyé ; aussi `openride-core diagnostic` (lot DG1, #1004, révision 1.37).
- `openride-ble-diag spindown` : sonde d'étalonnage FTMS (lot ET1, #1009).
- Zone privée au départ : aucune position à moins de 500 m du départ dans les FIT et le GPX du monde ouvert, réglage coupé par défaut (lot PZ1, #1015).

### Rendu, paysages et parcours (lots EA5, NV1, PE1)
- Les tunnels sont dessinés : la colline reste au-dessus, la route entre dans un tube éclairé (parois, voûte, trottoirs, têtes de portail, lampes tous les 12 m), sans herbe en travers de l'entrée ni ciel à l'intérieur ; parcours compilés et monde ouvert (lot EA5, #940).
- Nouveau paysage « ville néon » du thème (ville de bord de mer au coucher du soleil et de nuit), préparé pour le futur parcours « Avenue de la Lagune ». Rien ne change encore à l'écran (lot NV1, #1085).
- Core : règle de l'enchaînement de parcours en session libre (module `chain.py`) et un tour du FIT par parcours enchaîné ; rien ne change encore en jeu (lot PE1, #1016).

### Monde ouvert (lots OW-RECH1, OW-CARTE1, RC22, RC24)
- En tapant un nom (« sevrier »), la liste montrait parfois les lieux d'une saisie plus courte arrivés en dernier et Entrée partait du mauvais endroit : seule la réponse à la dernière recherche envoyée remplace la liste. Nominatim n'est plus interrogé à chaque lettre : une requête à la fois, et seulement pour la saisie la plus récente (lot OW-RECH1, #1072).
- La carte du point de départ ne montrait que le curseur dans un lieu jamais roulé : les tuiles vectorielles absentes à moins de 3 km du lieu sont téléchargées à l'ouverture de la carte (réseau permis) et gardées pour le départ ; hors ligne, la carte lit celles déjà sur le PC, et dit en mots qu'elle reste sans route (lot OW-CARTE1, #1076).
- Téléchargements sûrs : relief Copernicus coupé ou page d'erreur refusés et repris (plus de tuiles prises pour de la mer) ; réponses Overpass « runtime error » ou « timed out » plus mises en cache ; TileJSON invalide et tuile vectorielle coupée redemandés (lot RC22, #1061).
- Contenus et packs : le ménage des thèmes ne retire plus que les packs installés par `theme-install` ; la génération des démonstrations ne coupe plus le réseau des autres fils du core ; une trace en erreur ne fait plus afficher « Installation impossible » ; une réinstallation forcée garde les fichiers ajoutés à la main (lot RC24, #1074).

### Outils de test, CI et bancs du PC (lots AP1, BM1, CF1, DM1, BF1, IM0, REP1, OW-ZONES, RC17, RC20, RC21, X28b, X35b, EN1b)
- `scripts/avant_poussee.py` : avant chaque poussée, en 1 à 3 minutes, les fautes qui faisaient le plus souvent rougir la CI (`.uid` oublié, numéro IPC ou WORLDGEN déjà pris, conflit avec main, lot en double, test qui écrit hors de son dossier temporaire) ; `--corriger` écrit les `.uid` manquants (AP1, #1088). `--avant-fusion` refuse de fusionner un train si main a changé un fichier qu'il touche aussi ou un fichier partagé (BM1, #1096).
- `scripts/conflits_ouverts.py` : juste après une fusion dans main, liste en quelques secondes les PR ouvertes en conflit ou dont la révision IPC, `WORLDGEN_VERSION` ou `SCHEMA_VERSION` est désormais prise (CF1, #1103).
- File des bancs du PC : délai d'une étape tiré des 5 derniers passages (au moins 1,5 fois le plus long), départ du monde ouvert attendu sur l'événement « Monde ouvert prêt » (DM1, #1095) ; cache du monde ouvert séparé par défaut, le vrai seulement avec `cache = "reel"` (RC17, #1042).
- Bancs d'à-coups jugés à froid (départ à 1 s, premier lancement) et à chaud (150 ms), une image entre 100 et 200 ms tolérée (BF1, #1094) ; un banc sans mesure ne passe plus (RC20, #1041) ; vitesse imposée du banc simulé jugée hors descentes, abri et élan (X35b, #1090).
- Banc multi-zones du monde ouvert sur 7 zones et 6 biomes, contrôle sol / route sur la balade seule (OW-ZONES, #1057 ; AP1) ; filet « à l'identique » des modes de jeu, rien ne change dans le jeu (IM0, #1092) ; répétition du samedi 28/11 au banc des menus (REP1, #1075) ; saison de l'essai d'endurance courue jusqu'au bout (EN1b, #1067) ; essai réseau dégradé stabilisé en CI (X28b, #1078).
- Constats de confort de la revue de code vague 5 : `bump-version.sh`, audit des dépendances, isolation des tests, portail du PC, empreinte SHA-512 de Godot en CI, arrêt propre des bancs de l'engine, comparateurs (RC21, #1049).

### Consignes du Cyber-Rogue (lot R28)
- Moins de voile et de halo en medium et high : l'éclair d'une frappe n'assombrit plus tout l'écran (15 % au lieu de 45 %), et le halo des néons est plus court, sans bloom (retour du 23 novembre).
- La consigne écrite est la vraie : la puissance qui bat l'ennemi à temps (au boss du seuil, 11,8 % de plus qu'avant), et l'adrénaline monte dès qu'on l'atteint (« affiche une vraie consigne », choix du propriétaire). La marge de 10 % ne sert plus qu'à rester dans la plage, et elle est écrite : « ✔ marge : remonte de 8 W ».
- La puissance n'est plus écrite qu'une fois, en haut à gauche ; sous la plage : « ✔ dans la plage », « il manque 14 W » ou « 12 W de trop ».
- L'adrénaline monte de 1 par seconde dans la plage, quelle que soit la cadence (plus de malus caché en ROC) : une frappe Z toutes les 50 s (choix du propriétaire, contrat IPC révision 1.39 provisoire).

### Gestes des bots écrits et entendus (lot BA1)
- Quand un bot proche attaque, suit une attaque ou lance son sprint, le bandeau l'écrit (« Grimpeur attaque, 40 m devant ») et un son court part : dans la Course, le Grand Prix, le Dernier survivant et la session libre avec un peloton.
- Contrat IPC : champ facultatif `move` des bots (révision 1.38, numéro provisoire).

### Copies automatiques du profil (lot SV1)
- Chaque profil de joueur est copié chaque semaine (au lancement, si la dernière copie a 7 jours), avant chaque mise à jour (« Mettre à jour » refuse de continuer si la copie échoue) et avant une remise à zéro, dans `~/OpenRide/Sauvegardes/profils/<profil>/`.
- Les fichiers qui n'ont pas changé ne sont pas recopiés (liens durs) : une saison de 8 semaines tient dans un seul dossier. Gardées : 8 copies de la semaine, 3 avant mise à jour, 3 avant remise à zéro, 3 avant restauration.
- « Gérer : <profil en cours> › Restaurer une sauvegarde » : liste des copies en mots, confirmation aux boutons écrits (« Non, garder mon profil » par défaut), profil actuel copié avant ; en ligne de commande : `openride-core profil sauvegarde | sauvegardes | restaurer`.
- Contrat IPC (révision 1.36) : `list_profile_backups`, `restore_profile_backup`, message `profile_backups`.
### Un seul réglage de difficulté des bots (lot NI3)
- La ligne « Intensité » des écrans Prêt (facile, moyen, dur, avec les watts des bots) est la seule à régler leur force ; la cote Elo fait le reste.
- « Niveau des bots » est retiré des Réglages et des écrans Prêt du Dernier survivant, du Grand Prix et de la Course ; une valeur déjà choisie est mise en commentaire au lancement (niveau remis à 100 %).
- « Objectif des bots » n’est plus dans Réglages › Séance : il se choisit sur la ligne « Intensité ». « Niveau automatique (Elo) » devient « Bots selon ta cote » (le libellé était coupé).
- Les lignes « Bot 1 » à « Bot 4 » (19 choix) quittent l'écran Prêt et la pause ; « Peloton » et « Fantôme » restent.
### Bluetooth et pilotes : constats de confort de la revue de code du 22 novembre (lot RC2, S6-05 à S6-13)
- Après une reconnexion, le trainer n'est « connecté » qu'à sa première trame de mesures, et l'ancienne puissance n'est plus resservie (S6-05).
- Une consigne de pente ou de puissance non finie (NaN) est ignorée au lieu de mettre le pilote en boucle de reconnexion (S6-06) ; une caractéristique de capacités ou de plage trop courte garde les valeurs par défaut (S6-07).
- Trainer sans mode SIM : la pause et la fin ramènent la cible ERG au plus bas annoncé au lieu de la laisser appliquée (S6-08).
- Click : trames de boutons tronquées ou incohérentes ignorées (S6-09) ; un même appui classé différemment par les deux boîtiers ne compte qu'une fois (S6-10).
- Journal : adresses Bluetooth tronquées aux trois derniers octets, liste des appareils cardio à portée écrite une fois par lancement (S6-11).
- `openride-ble-diag` : rapports dans `~/OpenRide/rapports/diag/` (droits du seul propriétaire), `scan` limité aux appareils reconnus sauf `--all` (S6-12) ; `--erg` et `--sim-grade` bornés, Reset tenté même si la pente 0 % échoue (S6-13).

### Trainer et FIT : constats forts de la revue de code du 22 novembre (lot RC2)
- Vent « ressenti par le trainer » (`[wind] feel = "ftms"`) : le vent n'est plus renvoyé au trainer en pause, au bilan, au menu, ni dans la séance suivante sans vent (vélodrome, Cyber-Rogue) ; remis à zéro aussi à l'arrêt (S2-02).
- Pilotage « résistance calculée » : une consigne de niveau acceptée lève le bandeau « trainer occupé » et remet le compteur de refus à zéro ; trois pertes de contrôle espacées ne mettent plus la séance en erreur (S6-01).
- Après un changement de profil, « Pilotage du trainer » et les réglages du trainer et des braquets du nouveau joueur prennent effet sans relancer (S1-05b).
- Mesures invraisemblables ignorées, valeur précédente gardée, une ligne de journal par sorte toutes les 10 s au plus : puissance au-delà de 1,5 fois la plage annoncée (3 000 W au moins), cadence au-dessus de 250 tr/min, FC hors de 25 à 250 bpm, du trainer comme de la ceinture (S6-03).
- Export FIT : une valeur hors des plages du format ne fait plus échouer tout le fichier (ni `recover`) : la mesure fautive est retirée de ce relevé, vitesse et distance bornées, le journal garde les valeurs brutes (S7-01).
- Tours du FIT : la distance d'un tour part du dernier relevé du tour précédent (les tours s'additionnent à la séance) et le temps chronométré d'un tour ne compte plus ses pauses (S7-04).

### Démonstrations en ligne d'au moins 40 km (lot DL1)
- Le Col du lacet monte sur 40 km (environ 950 m), le Tour des nouveaux paysages, la Route des Érables et la Route des Trois Forêts font 42 km, la Route du Sud 48 km : chaque paysage s'étend sur 6 à 8 km. Les boucles ne changent pas.
- Les bancs gardent les versions courtes d'avant (variante `--recette`).
### Remettre à zéro les statistiques d'un profil (lot RZ1)
- « Gérer : <profil en cours> › Remettre à zéro mes statistiques » : niveau, expérience, pièces, défis, cartes, records, équipement acheté et cotes des bots repartent de zéro (avant une saison de la ligue, par exemple). Séances et FIT (historique du coach), cote Elo du cycliste, nom, FTP, poids, FC max, réglages, derniers choix et plan gardés.
- Rien n'est effacé : sauvegarde datée faite avant, dans `~/OpenRide/Profils/.remises_a_zero/` ; « Annuler la remise à zéro » remet les statistiques d'avant. Confirmation aux boutons écrits (« Non, garder mes statistiques » par défaut), exigée aussi par le core ; en ligne de commande : `openride-core profil remise-a-zero | remises | annuler-remise`.
- Contrat IPC révision 1.31 : `reset_profile_stats`, `undo_profile_reset`, `profiles.resets`.
### Gels du monde ouvert : mesure des trames perdues (lot GL1)
- Le journal dit maintenant, chaque minute, combien de trames de position le core a envoyées et combien le jeu en a reçues, avec les erreurs d'envoi ; un gel de plus de 2 s est noté avec la cause probable (`log_report --gigue`).
### À-coups de main (lot AC4)
- Plus d'image figée d'une demi-seconde à une seconde au chargement d'un parcours (départ du Cyber-Rogue, Grand Prix) : les cyclistes du décor se préparent sans bloquer l'affichage (lot AC4).
### Photos automatiques de la séance
- Une photo de l'écran à l'arrivée et à chaque record de montée ou de sprint, six au plus par séance, rangées dans `~/OpenRide/Captures/<date>_<heure>/` (JPEG, écrites hors de l'image) ; elles restent sur le PC. Le bilan dit combien de photos ont été prises et dans quel dossier. Réglages › Graphisme › « Photos automatiques » (oui par défaut). Jamais en Cyber-Rogue ni pendant les bancs.

### Moins de brouillard et de halo en medium et high (lot BH1)
- En qualité medium et high, le voile bleu-gris au loin et le ciel laiteux sont allégés dans tous les modes (Grand Prix compris) : brume de près deux fois moins dense, halo lumineux plus discret (« encore un peu trop de brouillard/halo », 22 novembre). Le low ne change pas, le coût non plus.
### Paysages, partie 2 : canyons, rizières, fjords (lot U25-p2)
- Canyons : strates de grès rouge, orange, ocre et brun sur les parois ; brume chaude, rivières boueuses.
- Rizières : gradins inondés qui reflètent le ciel, diguettes de terre, marches en eau ou en riz ; air chaud et humide.
- Fjords : cascades d'écume qui coulent sur les parois raides ; eau verte et profonde, lumière froide.
- Le ciel et la mer suivent le paysage de la tuile, avec un passage en douceur ; nouveaux membres facultatifs du thème `ground.strata`, `ground.terraces` et `water.falls`.

### Cyber-Rogue sans voile en high (lot R27)
- En qualité high, le ciel et l'horizon du Cyber-Rogue ne sont plus voilés de gris (« une sorte de brouillard », 21 novembre) : la brume est linéaire dans les trois qualités, comme en low et en medium, et le halo lumineux du high reprend celui du medium.

### HUD sans éléments inutiles (lot NI1)
- Plus de ligne « ÉTAT: RUNNING | TRAINER… | ENTRÉE… » en haut de l'écran : le bandeau central ne parle que de la prochaine montée, ou d'un problème (core attendu, trainer perdu) ; sinon il disparaît.
- La cible ERG n'est plus qu'au bandeau ERG (case « CIBLE ERG » retirée) ; la pente n'est plus affichée au vélodrome (toujours 0 %).
- Le vent tient en une flèche et deux lignes : « 26 km/h » et « de face » (plus de barres, de niveau ni de pastille).
- Cyber-Rogue : la vitesse engagée n'est plus qu'au pavé VITESSE.
- La jauge d'abri au-dessus des bots et son réglage sont retirés : la pastille « Abri 30 % » du HUD dit la même chose.
### Début de run et adrénaline du Cyber-Rogue (lot R26)
- L'échauffement charge l'adrénaline à sa consigne, comme une salle : on arrive à la première porte de quoi frapper (essai du 21 novembre : « on commence sans adrénaline, il y a tout de suite une porte à frapper » ; choix du propriétaire).
- Consignes jugées sur la puissance moyenne des 8 dernières secondes, affichée pendant la run, à 10 % de la consigne près (au moins 5 W), avec une marge de sortie (15 % sous la consigne) : sur 3 s et à 5 W près, le bruit du trainer faisait sortir de la plage sans cesse.
- Plage en watts et écart en direct à l'écran, son d'entrée et de sortie de la plage (événements `target_in` et `target_out`, contrat IPC révision 1.28).

### À-coups de main (lot AC4)
- Plus d'image figée d'une demi-seconde à une seconde au chargement d'un parcours (départ du Cyber-Rogue, Grand Prix) : les cyclistes du décor se préparent sans bloquer l'affichage (lot AC4).

### Jauge « Réserve W' » retirée du Cyber-Rogue (lot R25)
- La 4e jauge du HUD, « Réserve W' », disparaît : elle n'agissait sur rien dans le jeu et nuisait à la lisibilité (essai du 21 novembre). Restent Ennemi, Bouclier et Adrénaline.
- L'écran de départ du mode ne propose plus le choix « W' », qui ne réglait que cette jauge.

### Monde classique gelé pendant une run Cyber-Rogue (lot R24)
- La pause d'une run ne recharge plus le parcours de démo sous la scène du mode : en mode Cyber-Rogue la trame n'a pas de parcours, et l'écran de pause, qui est un menu, demandait la démo des menus, construite en entier (tuiles, arbres, bâtiments, horizon) pendant la run (images de 140 ms vers 104 s, passes PC du 12 novembre).
- Un thème ou un biome changés pendant la run ne reconstruisent plus le décor vidé ; il est rechargé au retour.
- Banc du Cyber-Rogue : nouvelle vérification « monde classique gelé pendant la run (pause comprise) ».

### À-coups du rechargement d'un parcours (lot AC5)
- Changer de parcours au menu, ou revenir au monde classique après une run Cyber-Rogue, ne fige plus une image de 180 à 220 ms : le chargement se fait en trois étapes, une par image, et jamais dans l'image qui affiche déjà un écran lourd (bilan de fin de run).
- Les spectateurs et les passants se préparent un groupe à la fois, au lieu de tous dans la même image (133 ms en medium).

### Trois nouveaux biomes : forêt de nuages, bush à eucalyptus, forêt pluviale tempérée (lot V6-r4)
- Forêt de nuages des Andes, d'Amérique centrale et d'Afrique de l'Est : fougères arborescentes, palmiers à cire, brouillard épais, perroquets et singes.
- Bush à eucalyptus d'Australie : eucalyptus clairsemés, terre rouge, herbes sèches, kangourous, maisons à toit de tôle.
- Forêt pluviale tempérée de la côte Pacifique, du Chili, de Nouvelle-Zélande et de Tasmanie : douglas et thuyas géants, mousses, brume.
- Posés tout seuls sur les vraies routes de ces régions (parcours compilés et monde ouvert), et au choix dans « Biome du décor ».
- Nouveau parcours de démonstration « Route des Trois Forêts » (6 km, du bush à la forêt de nuages).

### Monde ouvert : arrivée, montées, portiques et départ direct (lots W18 à W22)
- En Destination et en Boucle, la séance se termine d'elle-même à l'arrivée (cible atteinte, ou retour au départ) : bilan et balade enregistrée comme avec « Terminer et enregistrer » ; en Balade, pas d'arrivée (lot W19).
- Montées et sprints repérés en roulant, environ 2 km à l'avance : annoncés et chronométrés au HUD comme sur un parcours, records gardés d'une balade à l'autre sous le même nom (`segments_monde_ouvert.json` du profil, lot W20).
- Portiques et lignes au départ et à l'arrivée de ces montées et sprints ; arches de bonus tous les 5 km pendant toute la balade, et plus seulement sur les 3 premiers kilomètres (lot W21).
- Dès que le monde est préchargé, la balade part au pédalage, sans repasser par l'accueil ni l'écran Prêt (lot W18).
- Plus d'à-coups des arbres à l'entrée d'une tuile proche (lot W22).
- Cyclistes du décor moins coûteux à afficher, à l'identique : le haut du corps des avatars n'est replacé qu'en passant assis ou en danseuse, un cycliste hors du champ et sans ombre n'est pas reposé, un seul niveau de détail construit par image (lot AC3b).
- Plus de gel au premier ruisseau, pont, plage ou bout de mer d'un parcours : leurs matériaux sont préparés au chargement avec le reste (lot AC2).
- Sonde des bancs : l'image lente qui suit une capture d'écran est comptée avec la capture (elle passait à tort en « scripts » et gonflait les images lentes par minute) (lot AC1).
- Banc des menus : la touche simulée ne fige plus l'engine pendant l'appui ; options `--caches-rendu` (départ à chaud, comme le jeu) et `--sonde`, scénario `liste_parcours` (lot ML2).
- Au bout d'une impasse, la route fait une boucle de retournement d'environ 130 m au lieu de revenir sur place (lot N26).

### Demi-tour complet (lots N22 à N26)
- Après un demi-tour, le décor se charge dans le sens de la marche : portiques, herbe, détails du sol et gags du mode WTF (lot N22).
- Voitures, camions, tracteurs et cyclistes du décor circulent aussi à rebours (lot N23) ; les montées du retour ont leurs panneaux d'approche, chiffres peints, spectateurs et parapentes (lot N24) ; les arches de bonus se comptent à rebours, une fois chacune par tour (lot N25).
- Pendant un entraînement ERG ou un test de FTP, le bout d'un parcours en ligne fait demi-tour tout seul, sans arrêt (bandeau « Bout du parcours : demi-tour, l'entraînement continue ») ; une fois l'entraînement fini, le bout suivant termine la séance (lot N26).

### Menus sans éléments inutiles (lot NI4)
- « Session simulée » quitte l'accueil : elle se trouve en bas de Réglages › Appareils (« Revenir au matériel réel » en session simulée).
- « Saisir du QWKcode (clavier) » est retiré de la liste des entraînements : « Créer un entraînement » couvre le besoin, et un fichier `.qwk` posé dans `~/OpenRide/Workouts/` est toujours lu.
- « Décor vivant » est retiré de Réglages › Graphisme : le décor vivant est toujours actif, la Qualité graphique règle son coût ; un « non » choisi avant est remis par défaut au lancement (copie `config.toml.bak`).
- Nouveau réglage « Son : oui / non » en tête de Réglages › Son : coupe tout le son d'un seul choix, les volumes sont gardés.
- Cyber-Rogue : « Perfect Shifts » devient « Changements parfaits ».

### Réglages sans lignes inutiles (lot NI2)
- Une seule place par réglage : les réglages du Dernier survivant, du Grand Prix, de la Course et de la séance conseillée ne se règlent plus que sur leur propre écran, plus dans Réglages › Séance.
- Une ligne sans effet est cachée tant que le choix dont elle dépend la rend inutile (force, direction et rafales du vent, ressenti du vent, mois, cadence de départ, abri derrière les véhicules) ; la Difficulté n'apparaît plus à la pause d'une séance ERG ; le Thème n'apparaît qu'avec un pack de thème installé.
- « Textures du décor » retiré : la taille des textures suit la Qualité graphique ; une valeur choisie avant est remise par défaut au lancement (copie `config.toml.bak`).
- « Pilotage du trainer », « Ressenti du vent » et « Pente ajoutée max » (ancien « Plafond du vent », il borne aussi l'abri et le gravel) passent dans Réglages › Avancé.

### Grand Prix des objets : voiture d'équipe, Furtif, recette et parcours (lots GP4, GP11, GP13b)
- Deux nouveaux parcours du Grand Prix, installés avec les contenus de départ : la « Boucle de la Corniche », 2,5 km au-dessus de la mer entre maquis, pins et falaises, et la « Route des Vignes », une boucle sinueuse et vallonnée de 5 km dans les vignes, entre villages et domaines. Comme le Circuit des Prés, ils se choisissent par « Changer de parcours » dans l'écran Prêt du Grand Prix, sont revêtus de bout en bout et sans épingle (lot GP13b).
- Objets « Voiture d'équipe » (remorquage dans l'abri d'un véhicule) et « Furtif » (échappée et vol d'objet) (lot GP4) ; la voiture ne passe plus sous un coureur plus lent et ne touche plus les usagers de la route (correctifs du 16 et du 17 novembre).
- Recette du Grand Prix en étapes de 10 min et outil de bilan des courses : `python -m openride_core.tools.gp_recette [--dernieres N] [--json]` (lot GP11).

### Bots, braquets et contacts
- Échelle unique des bots, réglée sur le rouleur : une seule échelle par niveau pour tous les profils (lot T13).
- Têtes et casques ronds des bots à tous les niveaux de détail ; jusqu'à 11 bots détaillés à tous les préréglages (`BOT_DETAIL_MAX`).
- Vélodrome : la tactique des bots de l'épreuve est donnée une seule fois, avec une graine commune.
- Braquets : étagement élargi (0,455 à 2,60, gamme × 1,25 sur la piste), puis pas fixe de 0,5 point de pente par clic, braquet 12 neutre.
- Cyclistes du décor : rattrapés par un groupe du core, ils s'écartent ou roulent à sa vitesse (lot AS8) ; plus de contact à vitesse élevée, 50 à 75 km/h (lot AS9) ; contacts corrigés par une règle commune aux parcours, au demi-tour et au monde ouvert, liste `riders` de 10 cyclistes (lot AS10, contrat IPC révision 1.18).

### Fin de séance et modes
- Fin de séance : « Rejouer » (même parcours, même mode, mêmes choix), « Menu principal », et Y ramène au menu ; la 2e partie enchaînée ne reste plus figée ; les feux verts « GO ! » disparaissent dès l'arrêt de la séance.
- Cyber-Rogue : chaque Z répond (son, animation, raison d'un refus), surchauffe et baisse d'adrénaline expliquées, vitesse et vue sur le vélo (lot R23, contrat IPC révision 1.17) ; le boss reste à l'écran après une phase gagnée.
- Mode WTF : œufs visibles sur le porte-bagages, boule du Katamari qui roule dans le bon sens.

### Essais physiques guidés (lots EP1 à EP3)
- `run --autostart --seance FICHIER` joue au lancement une liste de commandes du menu (parcours, bots, mode, épreuve de piste…) : l'essai part sur le terrain voulu (lot EP1).
- `python -m openride_core.tools.essai_physique` : une fiche par essai (`data/essais/*.toml`), étapes déclenchées par le journal de séance (lot EP2) ; la consigne s'affiche dans le bandeau du jeu, plein écran compris (lot EP3).

### Outils de test et file des bancs du PC
- Banc simulé : options `--seasons`, `--day-night` et `--month` ; les bancs tournent en été par défaut.
- Banc des menus : un seul départ du monde ouvert, l'étape gabarit `depart_monde_ouvert`, que tous les scénarios du monde ouvert utilisent ; un départ recopié est refusé.
- `scripts/file_bancs.py` : file des bancs du PC écrite en TOML, en étapes courtes avec reprise (une étape réussie n'est pas rejouée sur la même tête), fumées d'abord, cache séparé pour une PR qui change le format du cache.
- e2e : le + attend le départ (braquet 12 → 12 intermittent) ; captures de test avec le menu à jour.
- File des bancs : environnement des étapes comme `job.sh`, verdict À-COUPS non bloquant, bancs groupés par paquets avec une matrice rendu/logique, étapes cloud jamais scindées, cache séparé sans les balades ni les carrés du joueur.
- Banc simulé : plus de faux échec « fin de séance » quand le parcours finit avant la durée ; sonde de la pire image qui mesure le vrai temps de l'image (lot PI1).

### Contrat IPC
- Révisions 1.17 (retours du Cyber-Rogue, R23), 1.18 (liste `riders`, AS10), 1.19 (parcours propres à un mode et boîtes prises, GP13 et GP14), 1.20 (une seule règle de la chaussée pour tous les usagers, `road_part`, AS11) et 1.21 (sorte `team_car` de la voiture d'équipe, GP15) ; le core annonce `rev` « 1.21 ».

### Eau, mer et sol du monde ouvert (lots EA1 à EA4, W23, HERBE1)
- Un lac a le même niveau sur toute sa surface et le sol est abaissé sous l'eau (lot EA1) ; les grands lacs se voient de loin en monde ouvert (lot EA2) ; les grandes rivières sont dessinées en surface avec un niveau qui descend le long du cours (lot EA3) ; les ponts ont un tablier, des garde-corps et des piles (lot EA4).
- Mer, côte et plages en monde ouvert, comme sur les parcours compilés (lot W23).
- Plus d'à-coups de l'herbe près de la mer et des villes (lot HERBE1) ; bornes, panneaux et décor du bord de route posés sur le sol, et décor qui suit la route prolongée ; sol jamais au-dessus de la route en monde ouvert (garde-fou borné, contrôle `scripts/controle_sol_route.py`).

### Grand Prix, départ et menus (lots GP15, PI2)
- Voiture d'équipe refaite en un seul modèle : un break blanc, galerie et trois vélos sur le toit (lot GP15, contrat IPC révision 1.21).
- Sas de départ : 1 s de pédalage suffit, à la cadence ou aux watts.
- Décor préchauffé une seule fois dès le menu, au lieu d'un gel en fin de chargement (lot PI2).
- « Qui roule ? » : le profil en cours a le focus à l'arrivée de la liste.

### Aussi sur `main` depuis la 2.0.0, sans note détaillée ici
Voir les cahiers de `docs/lots/` (ligne de statut et section « Livraison ») : jour et nuit, saisons, saisons par biome et mois au menu (P7, P18, P19, U13, U13b) ; lumières de nuit (P35) ; biomes au compilateur, variantes régionales, climat de Köppen, sons d'ambiance, constructions et faune par biome (U2, U4, U24, U11, U23) ; biomes Japon, Atlantique et hauts plateaux, cols Khardung La et Abra Málaga, glissières japonaises (JP1 à JP8, AT1, AT2, HP2) ; bonus tactiques (TT1 à TT8, contrat 1.13) ; Grand Prix des objets au menu, objets, HUD et bilan (GP2, GP3, GP5, GP7, GP8, GP9) ; vélodrome couvert (VD1 à VD7, VD9, VD10) ; peloton de 11 bots (PL1) ; tactique des bots à profil (Y10) ; séance conseillée (CO1, CO3 à CO6, CO8, CO9) ; collection de cartes (BC1 à BC6) ; fin et lisibilité du Cyber-Rogue (R21, R22) ; demi-tour depuis la pause et Y maintenu, bots changés en pause, bilan en tuiles (N17, N18, N20, N21, contrat 1.9 à 1.11) ; paquets installables hors du dépôt (J4) ; vent de la météo du jour et roue lenticulaire (P33, P34) ; fermeture de Godot (X58).

### Plus de faux « frein lâché » quand on arrête de pédaler (lot FR1)
- Un arrêt net de pédalage (fin de salle du Cyber-Rogue, fin d'épreuve au vélodrome) n'est plus pris pour un frein lâché par le trainer : la cadence annoncée garde son ancienne valeur environ une seconde après l'arrêt, et le jeu attend maintenant 2 s de pédales qui tournent vraiment avant de reprendre le contrôle du trainer. Même règle dans tous les modes.
- Le rapport des décrochages applique la même règle : un arrêt suivi d'une reprise n'est plus compté comme une faute du trainer.

### Parcours de démonstration prêts pour la version finale (lot NT1)
- Chaque parcours de démonstration a sa description sur la carte du parcours, au menu (comme le vélodrome et les cols célèbres) : par exemple « Montée de 5 km de la forêt aux alpages, avec un lacet de deux épingles serrées » pour le Col du lacet.
- Les démonstrations déjà installées sont réécrites une fois pour recevoir leur description : « Contenus de départ » les propose (« en partie installé ») ; le Col du lacet se met à jour seul au lancement d'une séance. Les parcours du joueur ne sont jamais touchés.
- Liste finale du jeu de base vérifiée : Col du lacet, Tour des nouveaux paysages, Route des Érables, Récif des tortues, Volcan en flammes, Route du Sud et Route du Grand Nord dans « Parcours », le Circuit des Prés dans le Grand Prix et le Vélodrome 250 m dans le mode Vélodrome, plus le pack Cols célèbres ; aucun nom de test.

### Une démonstration pour chaque biome (lot DB3)
- Deux nouveaux parcours de démonstration, pour que chaque biome du jeu ait le sien. La « Route du Sud » fait 12 km des oliviers au delta : maquis méditerranéen, steppe et campement de yourtes, dunes et oasis, savane et village de cases, jungle, puis zones humides et village sur pilotis (2 km chacun). La « Route du Grand Nord » est une boucle de 10 km : taïga et lac, toundra et refuge, banquise et station polaire au point le plus haut, puis retour par la toundra et la taïga.
- Trace, relief et décor entièrement inventés (aucune donnée réelle). Les deux parcours sont ajoutés à la prochaine installation des contenus de départ ; aucun autre parcours n'est réécrit.
- Cyclistes du décor : dans une descente, un cycliste plus rapide qu'une voiture qui roule dans son sens reste derrière elle au lieu de la doubler par le bord de la route (contacts vus sur la boucle du Grand Nord et le volcan).
- Plus d'herbe verte dans la neige : aucune touffe sur la banquise, et une herbe rase et rousse, clairsemée, dans la toundra.

### Une démonstration du Japon : la « Route des Érables » (lot DJ1)
- Nouveau parcours de démonstration livré avec le jeu : 6 km de montée douce (1 à 5 %, 200 m) dans le biome Japon, entre forêts de cèdres et d'érables, trois villages aux toits de tuiles kawara, torii et lanternes, jusqu'au belvédère du « Col des Cèdres ». Trace, relief et décor sont entièrement inventés.
- Il s'ajoute à la prochaine installation des contenus de départ, sans rien réécrire ; Hakone et le Fuji restent dans le pack Cols célèbres.

### Bots réglés sur la durée de la course et l'objectif (lot BT1)
- Les bots visent ce qu'un cycliste tient sur la durée de la course : 120 % de la FTP sur 5 min, 100 % sur 1 h, 88 % sur 2 h, puis une part selon l'objectif.
- Nouveau réglage « Objectif des bots » (récupération 55 %, endurance 65 %, tempo 80 % par défaut, seuil 92 %, à fond 100 %), commun à tous les modes et gardé d'une séance à l'autre ; aussi sur les écrans Prêt du Dernier survivant et du Grand Prix. « Niveau des bots » reste un réglage fin.
- Au vélodrome, l'objectif suit l'épreuve : à fond pour les contre-la-montre, tempo pour les courses en groupe et la séance libre.

### Un parcours de démonstration pour les nouveaux paysages (lot DB1)
- Nouveau parcours « Tour des nouveaux paysages » : 14 km du bord d'un fjord jusqu'au sommet des hauts plateaux, par les landes atlantiques, les rizières, un village japonais, une île volcanique et un canyon rouge (2 km chacun, 285 m de montée, 6,5 % au plus). Trace, relief et décor sont entièrement inventés.
- Il remplace au jeu de base le « Tour des six paysages », la « Route de la côte » et la « Montée alpine » : une installation neuve ne les ajoute plus, mais ils restent installés chez ceux qui les ont déjà. Le « Col du lacet », le « Circuit des Prés », le « Récif des tortues », le « Volcan en flammes » et le vélodrome ne changent pas.
- Ciel des parcours de démonstration : le relief lointain s'arrête en montagnes de quelques centaines de mètres au lieu de monter à des kilomètres vers l'horizon (plus de grandes bandes grises en éventail dans le ciel).

### Vélodrome et Grand Prix à l'accueil, avec leurs propres parcours (lot GP13)
- « Vélodrome » à l'accueil : l'écran Prêt du vélodrome s'ouvre directement sur la piste.
- Le Grand Prix des objets s'ouvre sur ses propres parcours (le Circuit des Prés pour commencer) et non plus sur le dernier parcours roulé ; « Changer de parcours » ne montre que ses parcours.
- La liste « Parcours » de l'accueil ne montre plus la piste ni les parcours du Grand Prix ; après un de ces modes, la session libre repart sur votre dernier parcours libre.
- Chaque mode retient son dernier parcours. Une trace entre dans un mode par l'étiquette de sa fiche (`tags = ["grandprix"]`).

### Grand Prix plus lisible (lot GP14, essai du 15 novembre)
- Une rangée de boîtes tous les 500 m par défaut (au lieu de 1 km). Une boîte prise disparaît de la route et réapparaît 2 s plus tard.
- Distance par défaut : tout le parcours quand il est plus court que la distance réglée (« course de 5 km (tout le parcours) ») ; « Lancer » n'est grisé que sous 1 km.
- Coup reçu : bandeau « Touché ! Bidon glissant 2 s » et contour de l'écran à la couleur de l'objet tant que l'effet dure, en plus du son et de l'onomatopée (pas de flash plein écran).
- Panneaux de segment (« Sommet dans 500 m », « Sprint dans 1 km ») : plaque blanche cadrée de noir sur poteaux, comme les panneaux d'approche des cols, au lieu d'une caisse blanche.

### Liste des parcours fluide (lot ML1)
- Le menu n'est plus redessiné à chaque trame du core (30 par seconde) ni à chaque événement : une seule mise à jour par image, avec l'état le plus récent. Une image lente en recevait plusieurs, et la liste des parcours (pack des cols installé) tombait à 8 images par seconde (essai du 15 novembre).
- Rangées et carte de détail inchangées ne sont plus reposées : reposer couleurs et styles faisait remettre en forme tous les libellés de la liste.
- Cyber-Rogue : au départ d'une run, le décor du parcours d'avant (tuiles, arbres, forêts, bâtiments, horizon) est vidé au lieu d'être seulement caché ; le parcours du menu est rechargé en entier au retour (arbres de l'Alpe d'Huez encore chargés pendant la run, essai du 15 novembre).
- Nouvelle ligne `[perf-menu]` du journal de l'engine, toutes les 30 s quand un menu est affiché : nombre de mises à jour, temps moyen et maximal, écran.

### Une épave et une piste de sable au Récif des tortues (lot SM2)
- Un vieux caboteur rouillé, couché sur le flanc dans le sable, attend à 120 m de l'arrivée du « Récif des tortues » : coque couverte d'algues, hublots, brèche dans le flanc, timonerie, cheminée penchée et mât cassé tombé sur le pont.
- Les parcours peuvent porter des épaves (point d'intérêt `wreck`, d'après la balise OSM `historic=wreck`).
- Sous la mer, la route devient une piste de sable sans marquage, fondue dans le fond ; le vélo et l'entraînement ne changent pas. Un thème peut donner ainsi à chaque biome l'aspect de sa chaussée (`biomes.<id>.road`).
- Plus de promeneur debout au bord de la route sous l'eau.

### Un volcan en flammes (lot DB2)
- Nouveau parcours de démonstration « Volcan en flammes » : une boucle de 8 km dans un volcan en éruption, de la plaine de cendres à la crête du cratère (220 m de montée, 9,6 % au plus) et retour. On roule entre des coulées et des lacs de lave, dans les braises et la fumée, et le cratère crache des gerbes de lave. Trace, relief et décor sont inventés.
- Nouveau paysage « volcan actif » du thème : coulées et lacs de lave qui rougeoient de jour comme de nuit, braises autour du cycliste, panaches de fumée, gerbes de lave, lueur orange sur la brume. La lave reste toujours à 14 m au moins de la route. En qualité basse, ni gerbes ni lumières, et moins de braises.
- Jamais de neige dans un paysage en feu, quels que soient la date et la météo choisies : ni neige qui tombe, ni sol enneigé l'hiver.

### Un récif sous la mer livré avec le jeu (lot SM1)
- Nouveau parcours de démonstration « Récif des tortues » : une boucle de 8 km au fond de la mer, de 11 à 26 m sous la surface. On passe par le Lagon des Tortues, la Forêt des Laminaires, le Jardin de Corail et le Tombant Bleu.
- Nouveau biome « fond marin » (`reef`) : sable corallien et roche du récif, laminaires de 9 m qui ondulent, coraux et gorgones de toutes les couleurs, bancs de poissons jaunes et bleus, tortues et raies, son sourd de la mer et bulles.
- Ambiance sous l'eau : brouillard bleu proche (à 230 m environ, quel que soit le préréglage), ciel noyé dans l'eau, surface ondulante vue d'en dessous, reflets mouvants sur le sable, bulles qui montent, lumière qui tombe d'en haut. Ni voitures, ni cyclistes du décor, ni spectateurs sous l'eau. Le vélo et l'entraînement ne changent pas.
- Choix « fond marin » dans « Biome du décor ». Le compilateur ne le pose jamais sur un parcours réel.

### Pack « Cols célèbres » livré avec le jeu (lot PK1)
- Le pack des cols célèbres fait partie du jeu de base : construit une fois (`scripts/build_pack_base.sh`), livré déjà compilé dans le paquet, il s'installe au premier démarrage avec les contenus de départ, sans réseau et sans rien écraser.
- Écran « Réglages › Contenus » : sans réseau ni confirmation quand le paquet porte le pack ; crédits OpenStreetMap (ODbL), Copernicus et WorldCover sur la ligne du pack et au §10 du guide d'utilisation.
- Liste des parcours : un parcours dont la fiche (`<trace>.toml`) porte un nom s'affiche sous ce nom (« Abra Málaga », « Alpe d'Huez ») au lieu de son identifiant (« abra-malaga ») ; l'identifiant ne change pas.
### Nettoyage après l'import de fichiers (lot NT2)
- `_on_command_failed` (main.gd) ne cite plus `list_imports`, retirée en révision 1.15 : les listes sans bandeau « sans réponse du core » sont celles que le client IPC relance (`IpcClient.LIST_COMMANDS`), testées par `test_list_commands.gd`.

### Grand Prix : plus de frôlements entre coureurs (lot GP12)
- Un coureur sur une voie imposée (esquive, flèches) double et s'écarte comme les autres au lieu de rouler dans la roue d'un plus lent de sa voie.
- Un objet (coup de fouet, super-forme, glissade du coureur de devant) ne pousse plus personne dans la roue devant : on freine roue contre roue, cycliste compris (vitesse virtuelle seulement, la pente envoyée ne change pas).
### Un circuit en boucle livré avec le jeu (lot O38)
- Nouveau parcours de démonstration « Circuit des Prés » : une boucle de 3 km dans les prés, départ au hameau, montées et descentes jusqu'à 5 %, une courbe en S serrée, étang et verger au milieu. Le Grand Prix des objets et toute course en tours s'y jouent sans trace personnelle.
- Ajouté à la prochaine installation des contenus de départ ; aucun autre parcours n'est réécrit. Trace, relief et décor sont entièrement inventés (aucune donnée réelle).
### Biomes sur le « Col du lacet » (lot W17 bis)
- Le parcours de démonstration « Col du lacet » reçoit une couche biome synthétique : de grandes taches de forêt tempérée (hêtres, chênes, quelques épicéas) à plus de 60 m de la route, entre des alpages au look habituel du col (biome `alpine` : sapins, herbe et roche d'avant la couche biome). La route passe toujours en alpage : vue dégagée et ciel visible comme avant.
- Générateur `openride-fake-world` 0.4.0 : une démonstration déjà installée est remplacée au prochain lancement, couche biome comprise.
### Nouveau biome : hauts plateaux (lot HP1, 6.0)
- Biome « hauts plateaux » (Altiplano, Tibet, Ladakh) : herbe jaune d'ichu en touffes, sol ocre, roche brun-rouge, air sec et très clair, lacs bleu profond ; lamas, vigognes et yacks ; maisons basses d'adobe à toit de paille.
- Le compilateur le pose seul sur le terrain ouvert au-dessus de 3 300 à 3 800 m sous 40° de latitude, sur les parcours comme dans le monde ouvert ; neige et glaciers restent alpins, les Alpes ne changent pas.
- Pack « Cols célèbres » : Ticlio (Pérou, 4 818 m).
- Construction des cols : une route en lacets qui sort de la zone chargée autour des points est cherchée dans une zone plus large ; un refus dit quel tronçon manque et si une route non revêtue passerait.
- Choix « hauts plateaux » dans « Biome du décor ».

### Canyons, fjords, îles volcaniques et rizières (lot U25, 6.0, partie 1)
- Quatre paysages célèbres s'ajoutent comme variantes des biomes existants, pas comme biomes : canyons rouges du plateau du Colorado, fjords de Norvège (côte ouest, Nordland, Lofoten), îles volcaniques de l'Atlantique (Canaries, Madère, Açores) et rizières d'Asie du Sud-Est. Le compilateur et le monde ouvert les posent avec la même table à grosse maille que les variantes régionales.
- Arbres du paysage : bouleaux et épicéas des fjords (sans palmiers ni pins parasols sur la côte, limite des arbres à 700–900 m), pinède canarienne et laurisylve sur les îles volcaniques, palmiers dans les rizières (sans vignes), pins et genévriers épars dans les canyons. Les fjords ont des maisons de bois peint (toit `bois_peint`).
- Sol du paysage : herbe verte et gneiss sombre au bord des fjords (au lieu du sable jaune de la côte), sable et grès rouges des canyons, cendres et basalte des îles, rizières vert vif.
- Un parcours compilé avant ce lot reste valide ; il faut le recompiler (`add-layer <parcours>.world biome`) pour voir les paysages. Strates des canyons, terrasses en eau des rizières et cascades des fjords viendront avec la partie 2.
- Format `.world` : membre facultatif `landscape` de la variante, toit `bois_peint` ; thème 2.0 : section `landscapes`. `--variant GROUND,ROOFS[,LANDSCAPE]` impose un paysage.
### Mode WTF lisible et objets reconnaissables (lot WTF9)
- Sous le nom de chaque gag, une ligne « À toi : … » dit quoi faire (puissance à tenir, Z court pour refuser le plat du chef, rien à faire pour les caméras). Le bandeau grossit un instant à chaque nouveau gag.
- Au premier passage de chaque gag et de chaque règle permanente (Katamari, cadence, peloton), une légende s'affiche 7 s à droite : ce qui se passe, ce que tu fais. Elle revient à la séance suivante.
- La carte du Katamari annonce le prochain objet, sa distance et s'il sera ramassé ou fera « boing ».
- Objets redessinés : la boule du Katamari est couverte d'objets collés (plus de boule rose unie) ; pomme, panneau, voiture, maison et église ont leur forme (plus de cubes de couleur) et sont posés sur la ligne de la boule ; la route qui s'effondre montre une lèvre de bitume déchiquetée, des fissures et des plaques qui basculent ; les plats du chef sont reconnaissables (spaghetti, gelée, accordéon, soufflé, piment).
- Le rose venait des couleurs choisies, pas d'un shader manquant : aucun matériau ni shader n'est chargé depuis un fichier dans la scène WTF.

### Import d'entraînements retiré du menu ERG
- La ligne « Importer un fichier » du sous-menu ERG est retirée (décision du propriétaire du 12 novembre). Un `.zwo`, `.erg`, `.mrc` ou `.qwk` se dépose directement dans `~/OpenRide/Workouts/` ; les entraînements livrés, « Créer un entraînement » et la saisie QWKcode ne changent pas.
- Contrat IPC, révision 1.15 : `list_imports` et `import_workout` répondent `error` `workout_invalid` (un engine plus ancien reste conforme) ; le message `imports` n'est plus envoyé.

### Parcours de démonstration nommés (lot O37)
- Les quatre parcours de démonstration livrés portent un vrai nom au menu : « Col du lacet » (ex-`demo`), « Tour des six paysages », « Route de la côte » et « Montée alpine ». Le tour en partie non revêtu (`demo-biomes-gravel`) quitte le jeu de base : le gravel étant coupé par défaut, il ressemblait au tour asphalté ; il reste pour les recettes. Les villages, belvédères et étangs ont des noms de lieux inventés au lieu de « Port Fictif » ou « Col Fictif » (panneau du sommet).
- Les démonstrations déjà installées sont remplacées au prochain lancement (l'ancien tour gravel est enlevé) ; un parcours du joueur n'est jamais touché.
- Le générateur des parcours des biomes est passé des tests de l'engine au compilateur : un jeu installé sans les tests les produit. Les bancs et les recettes gardent les noms techniques avec `--recette`.

### Le cycliste prend mieux les virages (lot CY1)
- Le vélo du joueur et des bots regarde où il va : il ne tourne plus 20 m avant un virage serré et ne roule plus en crabe (jusqu'à 29° dans un angle droit dessiné avec peu de points).
- Il se penche dans les virages selon sa vitesse (au plus 30°), et se redresse en ligne droite ou à l'arrêt. Sur la piste du vélodrome, il reste perpendiculaire à la piste dans les virages relevés.
- Sa trajectoire est lissée : il coupe légèrement les angles droits au lieu de faire un écart.
- La caméra suit le cap du vélo (lissé) au lieu de tourner 20 m avant le virage.

### Boîtier gauche du Click sans redémarrage, à l'essai (lot K9)
- `[drivers] click_reset_locked` devient un choix : `"reset"` (défaut, comme avant), `"keep"` ou `"off"` ; les anciens `true` et `false` sont toujours lus.
- `"keep"` essaie de garder le boîtier gauche déverrouillé (activation complète et réponse `ff 04 00`) et ne le redémarre que si Zwift le verrouille quand même. Essai sur le vélo du 8 novembre : sans effet sous le firmware 1.2.0 (verrou toujours vers 50 s), `"reset"` reste donc le défaut.
- Journal : durée de chaque fenêtre de boutons du boîtier gauche ; `click_recette --verrou keep --attente-rappel 8` compte les appuis perdus par tranche de 10 min.

### Mer animée, écume et plages (lot U9)
- La mer des parcours côtiers n'est plus un plan d'eau immobile : vagues animées, reflets plus clairs vers l'horizon, couleur de l'eau du biome (littoral turquoise par défaut). Elle se prolonge jusqu'au-delà du brouillard.
- Écume qui va et vient le long du rivage, plus large au pied des falaises ; plages de sable ou de galets posées sur le terrain.
- Parcours sans mer : rien ne change, aucun coût.

### Mer, côte et plages dans les parcours compilés (lot U3)
- Un parcours compilé avec la couche eau reçoit la mer, tirée des lignes de côte d'OpenStreetMap et refermée sur le bord du terrain, îles comprises.
- Nouvelle couche `coast` (`--layers …,coast` ou `add-layer coast`) : le rivage (falaise, sable, galets ou roche) et les plages qui touchent la côte, pour la mer animée de la 3.0 (U9).
- Un parcours loin de la mer ne change pas.
- Tracteurs des champs loin de la route : leur sol est lu sur le terrain lointain, et la recherche de la route la plus proche ne parcourt plus des milliers de cases vides. Les tronçons de la Côte d'Opale bordés de grands champs se préparaient en 20 s, ce qui retardait le terrain proche et les arbres (à-coups au premier essai).
- Rangs des tracteurs dans les grands champs (plusieurs km, milliers de points) calculés sans relire tous les côtés du champ.
- La pleine mer est écrite en grands rectangles et non plus carré de 1 km par carré (214 aires deviennent une cinquantaine).

### Rendu plus léger (étude du 5 et 6 novembre)
- Medium et high : MSAA 2× et ombres du soleil en 2048 ; high sans lumière indirecte d'écran (SSIL) et filtrage anisotrope 8×. Tour des six biomes sur la GTX 1060 : environ −2,4 ms par image en medium et −4 ms en high.
- Feuillage et herbe éclairés plus simplement (sans reflet spéculaire), arbres lointains sans vent, halo à trois niveaux.
- Montagnes du fond qui ne sont plus noires en medium et high : la brume volumétrique prend la lumière du ciel.
- Ciel : nuages calculés en demi-résolution et retirés du calcul de la lumière ambiante, carte de rayonnement mise à jour par morceaux (−0,4 à −0,5 ms).
- Le globe du menu « Monde ouvert » n'est plus dessiné pendant la sortie.
- Image moins claire et plus contrastée : brume éclairée à moitié par le ciel et étalonnage en S (ombres plus denses), au même coût.
- Route qui disparaissait sous l'herbe dans les longues montées (forêt, montagne) : le terrain lointain est de nouveau creusé sous la chaussée avec le relief exagéré.
- Parcours demo : le sol ne recouvre plus la chaussée au km 1,74, là où la pente passe de 1 % à 3,5 %. Le terrain de démonstration reçoit le même garde-fou que les parcours compilés et la démo du dossier des parcours est remplacée au prochain lancement.

### Grand Prix des objets à 11 adversaires (lot GP10)
- Le Grand Prix des objets accepte jusqu'à 11 adversaires (au lieu de 4) grâce au peloton (réglage « Adversaires » de l'écran Prêt du mode).
- Au bout d'un parcours en ligne, les bots arrivés s'arrêtent en file au lieu de s'empiler au même endroit ; au Grand Prix, la ligne est posée 30 m avant le bout du parcours.
- La trame qui porte l'état des appareils garde ses bots à 11 adversaires : seuls leurs objets et effets en partent pour cette trame-là, l'écran garde les derniers reçus.

### Dernier survivant à 11 adversaires (lot DS8)
- Jusqu'à 11 adversaires (au lieu de 4) grâce au peloton : une arche par adversaire, donc un parcours d'au moins 11 km à 1 km d'écart, ou une boucle, ou le monde ouvert. Sur un parcours trop court, l'écran Prêt propose les réglages qui tiennent.
- Un bot éliminé laisse passer le coureur à sa hauteur avant de se ranger sur le bas-côté (au lieu de lui couper la route).
- Liste des coureurs du HUD : nom et écart en secondes de chaque bot, même des plus loin (la trame du peloton ne les envoie pas à chaque fois).

### Séances dans Garmin Connect et GoldenCheetah (lot X56)
- Le FIT de chaque séance donne les calories, le travail, le dénivelé positif et négatif, la puissance normalisée et la cadence maximale, pour la séance et pour chaque tour ; l'appareil s'appelle « OpenRide » avec la version du jeu.
- `openride-core fit-check` contrôle en plus ce que Garmin Connect et GoldenCheetah exigent à l'import (en-tête, tours et séance datés, heure locale).

### Outils de test
- Bancs de fluidité : la périodicité des à-coups se compte en passages distincts et non plus en images. Deux paquets d'images lentes éloignés (bots, décor, arrêt à l'arrivée) ne forment plus une fausse période ; la saccade de 40 m du 4 novembre reste détectée (lot X57).

### Bots et abri (série AS)
- Cyclistes du décor dessinés comme les bots (même cycliste, mêmes niveaux de détail), avec leurs propres maillots, unis ou de club, de couleurs qu'aucun bot ne porte, sans dossard (lot AS7, retour d'essai du 4 novembre).

## 2.0.0 – 2026-11-04

Un nouveau mode de course, le Dernier survivant, des bots qui roulent en groupe de façon plus réaliste, le gravier et le désert, et un rendu des essais identique à celui du jeu.

### Nouveau mode : Dernier survivant (série DS)
- Une arche d'élimination tous les 1, 2 ou 3 km : le dernier à la passer est éliminé, jusqu'au vainqueur.
- Réglages sur l'écran Prêt : adversaires, écart des arches, niveau des bots, écart de niveau, et ce qui se passe une fois éliminé (continuer à rouler ou terminer). Quand « Lancer » est grisé, l'écran dit pourquoi et quoi changer.
- Bloc SURVIVANT du HUD : prochaine arche, rang, écart au dernier, et le coureur de devant avec son écart en secondes et les watts qu'il faut pour le rejoindre avant l'arche.
- Portiques d'élimination, bots éliminés rangés sur le bas-côté, bandeaux, jingles et lignes du bilan.

### Bots et abri (série AS)
- Abri de groupe, vent de travers, abri derrière les véhicules et les cyclistes du décor.
- Placement dans la roue, dépassement toujours par la gauche du paquet.
- Va-et-vient des bots 4 fois moindres. La caméra suit le cycliste sans retard quand les images ralentissent, et les bots sont placés avant le décor de l'image : à-coups entre bots et cycliste 2 à 3 fois plus faibles en low, medium et high.

### Monde et rendu
- Gravier et désert (lot U16) : routes en gravier gris-brun et biome du décor au choix dans le menu, désert sec avec touffes et cailloux.
- Couleurs : le jeu affiche les couleurs du thème telles qu'elles sont écrites (sRGB), plus sombre et plus saturé là où il était délavé.
- Démo intégrée : elle a maintenant son terrain, et la route ne flotte plus au-dessus du sol. Un talus sous les bords de la route la porte là où le terrain est raide.
- Plus d'à-coup tous les 40 m sur un parcours sans terrain : la recherche du point de route le plus proche passe par une grille, et la pose de l'herbe est limitée à 1,5 ms par image.

### Entraînement
- Test de FTP : FTP provisoire au bandeau ERG pendant la rampe (75 % de la meilleure minute roulée), rappel « Z = passer l'échauffement » au départ, et message qui cite le bon fichier (profil.toml) quand la FTP est acceptée.

### Outils de test
- Les essais rendent en Forward+, comme le jeu.
- Garde-fou « à-coups » aux bancs de fluidité : images lentes par minute, périodicité en distance, et départ (bloc `hitches` de `perf_targets.json`).
- Contrôle route/sol dans les deux sens (route enfoncée ou route qui flotte), sur la démo intégrée, les parcours compilés et le monde ouvert simulé.
- La difficulté ne change que la pente envoyée au trainer, jamais la vitesse (test ajouté).
- Banc des menus : deux courses corrigées (focus des profils, écran de connexion des appareils).
- Test graphique de l'avatar : avance du pédalier lue dans l'engine.

### Connu, pour plus tard
- La bannière « Montée 1 · 4e catégorie » se voit en transparence derrière le titre de certains menus.
- Le boîtier gauche du Click se relance toutes les 52 s environ (verrou Zwift), avec environ 4 s d'absence ; le boîtier droit n'est pas touché.
- Une image lente au départ et deux dans les premières tuiles d'arbres (lot Y20).
- Sur la démo compilée, le GPU dépasse de peu son budget en medium (12,0 ms pour 12) et en high (14,2 ms pour 14).

## 1.0.2 – 2026-11-02

Le SIM du trainer redevient le pilotage par défaut. Cette version contient aussi les premiers morceaux de la 2.0 fusionnés depuis la 1.0.1.

### Séance
- **Pilotage du trainer : « SIM du trainer » par défaut** (choix du propriétaire du 2 novembre). En « résistance calculée », le défaut de la 1.0.0 et de la 1.0.1, le pédalage tournait dans le vide au départ et à basse vitesse sur le plat (21 à 31 W à 80 tr/min, essai vélo du 2 novembre). La résistance calculée reste dans Réglages › Séance, à l'essai, en attendant sa correction.
- Test de FTP : + et − sont bloqués pendant les paliers de la rampe, avec un rappel à l'écran (Z arrête le test).
- Départ d'une run Cyber-Rogue : la scène du mode se prépare sous l'écran « START YOUR ENGINES », et le pédalage ne compte qu'ensuite. Il n'y a plus de gel de 3 s juste après le départ. Les ennemis et le HUD du mode y sont aussi préparés, contre la dernière image lente (150 à 190 ms) au départ.

### Décor et son
- Oiseaux par phrases : un chant de 1,5 à 3,5 s toutes les 9 s environ, au lieu d'un gazouillis continu.
- Portiques et panneaux du parcours préparés au chargement : plus d'à-coup au premier passage d'une arche.
- Sons et musique du Cyber-Rogue fabriqués hors du fil principal.

### Nouveautés de la 2.0 déjà incluses
- Historique dans le menu : séances, bilan, cumul par semaine, tests de FTP (lot O28).
- Mode WTF : gags en 3D (tornade de vaches, fromage, cuisine géante, Lune…), préparés sous l'écran de départ (lots WTF5, WTF6, Y20).

### Outils de test
- Endurance : un essai de moins d'une heure a droit au seuil d'une heure de saccades (lot Y19).

## 1.0.1 – 2026-11-01

Corrections, et trois petites options de menu mises de côté pendant le gel de la 1.0.

### Séance
- Départ au pédalage (lot O36) : après « Démarrer », l'écran « START YOUR ENGINES » attend le décor du départ, le trainer puis 3 secondes de pédalage à 30 tr/min avant de lancer chrono, distance, ERG et bots ; Y annule. Réglages › Séance : **Départ** (au pédalage ou immédiat) et **Cadence de départ**. Une run Cyber-Rogue n'attend pas de décor.
- Quatre bots et le fantôme ensemble (lot O35) : l'écran Prêt propose « Bot 1 » à « Bot 4 », chaque ligne apparaissant dès que la précédente est choisie ; les derniers choix reprennent jusqu'à quatre bots.

### Menus
- QWKcode saisi au clavier (lot O21) : « Saisir du QWKcode (clavier) » dans la liste des entraînements ERG.
- Texte des bots lisible sur ciel clair : orange, bleu du fantôme et gris éclaircis, contraste d'au moins 3:1.

### Ménage
- Fichiers `.uid` des vitrines `vitrine_amorces` et `vitrine_vehicules_pente` ajoutés.

## 1.0.0 – 2026-11-01

Première version publiée : tout ce que contient `main` au 1er novembre 2026. État de la recette : `docs/lots/LOT_O8_recette_1_0.md` §7.

### Séance sur le home trainer
- Pilote FTMS du HomeTrainer : mode SIM (pente) et ERG (puissance), reconnexion, renvoi des erreurs ATT, relâche du trainer à la fermeture et `openride-core release-trainer`.
- Physique à 50 Hz, 24 braquets virtuels, pente anticipée et lissée, difficulté réglable pendant la séance (50 % par défaut).
- Entraînements ERG `.zwo`, `.erg` et `.mrc` (GoldenCheetah), biais ± 2 % (appui court) et ± 10 % (appui long), bloc suivant par Z et pause par Y au Click, bip avant chaque bloc (lot O17 : même plan de boutons que les autres modes).
- ERG dans une session libre, choisi sur l'écran de pause : ERG à puissance cible, ou ERG à cadence verrouillée (± 10 % autour de la cadence cible, puissance adaptée progressivement, puissance gardée à la reprise après une pause), et retour en SIM (lot O18).
- Pilotage du trainer en « résistance calculée » par défaut : OpenRide calcule la force de la route et règle le frein du trainer, sans trou de résistance après un sprint ; le mode SIM du trainer reste au choix dans Réglages › Séance (lot RC).
- Aucune roue libre en ERG : consigne jamais sous 50 W, bloc FreeRide d'un `.zwo` roulé à 50 W ; test de FTP par la rampe seule, le test de 20 minutes est retiré (lot O19).
- Fin d'un entraînement ERG ou de la séance du jour d'un plan : le bandeau du haut invite à « Y puis A maintenu pour terminer et enregistrer », et la pause s'ouvre directement sur « Terminer et enregistrer » (champ `workout_done` de `state`, constat du vélo du 1er novembre).
- Bots à puissance constante et fantôme d'une séance passée ; reprise d'une séance après un plantage du core.
- Ceinture cardio Bluetooth facultative.

### Zwift Click et appareils
- Zwift Click V2 (paire de boîtiers) et Zwift Cog, appuis courts et longs ; le clavier double le Click touche pour touche, mêmes durées d'appui (lot O17).
- Inventaire des appareils (`openride-core devices`), appairage depuis la ligne de commande et depuis le menu.
- Monde ouvert : la recherche d'un lieu se fait aussi au Click, avec la grille de lettres du nom d'un profil (Z sur le globe), sans clavier (lot O31).
- Réglages : sous-écran **Avancé** (monde ouvert sans téléchargement, plafonds du cache et des thèmes installés, progression et Garage) ; tout interrupteur s'affiche oui / non ; la liste des réglages part en plusieurs datagrammes si besoin (lot O27).
- Réglages : décor vivant et relief exagéré dans Graphisme (pris au lancement suivant, avec « Relancer OpenRide maintenant »), ressenti du vent dans Vent ; mode du vent et thème par défaut affichés en français (lot O26).
- Écran Appareils : la ceinture choisie est vraiment utilisée (avant, elle était enregistrée sans être activée) ; « aucun » oublie le trainer ou la ceinture, « Oublier le Click » retire les deux boîtiers (lot O24).
- Recherche de l'écran Appareils : plus d'échec « org.bluez.Error.InProgress » quand le trainer ou le Click se reconnectent ; message lisible si le Bluetooth est occupé ou éteint.

### Parcours
- Compilateur `openride-compiler` : traces GPX, FIT et TCX vers `.world`, relief Copernicus GLO-30, couches OpenStreetMap (bâtiments, végétation, points d'intérêt, eau).
- Compilation des nouvelles traces au lancement, packs de thèmes (`theme-list`, `theme-install`).

### Affichage (Godot 4.7)
- Route et terrain par tronçons, shader triplanaire, ciel, arbres, bâtiments, eau et sons.
- La chaussée ne commence plus au milieu de l'herbe : sur un parcours ouvert, elle continue 100 m avant le départ et 200 m après l'arrivée, posée sur le terrain, sans arbre dessus ; distance et fiches du parcours inchangées.
- HUD, bandeau et histogramme ERG, menus au Click (parcours, entraînements, pause, fin de séance, appareils).

### Lancement et outils
- Lanceur unique `openride`, raccourcis de bureau, installation en une commande, erreurs dans une fenêtre.
- Journal de séance JSONL, export FIT, `summary`, `history`, analyse du journal (`log_report`).
- Bluetooth simulé, rejeu de séances, banc d'essai simulé, tests graphiques et intégration continue.
- Tests isolés du dossier personnel : HOME temporaire, aucune fenêtre, échec d'un test qui écrit hors de son dossier temporaire, une seule suite à la fois.
