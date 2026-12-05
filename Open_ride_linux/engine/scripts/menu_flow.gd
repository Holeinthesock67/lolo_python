extends RefCounted

## Déroulé des menus au-dessus de la vue 3D (Lot N6), sans nœud : relie la navigation (menu_model.gd,
## K5), le catalogue (catalog_model.gd, N3), le bilan (summary_view_model.gd, N4) et l'état de séance
## reçu du core (contrat IPC v1.1).
##
## Règles :
## - menu visible dès qu'une trame `state` est reçue, sauf en RUNNING (contrat §4 : les événements
##   `input` ne servent alors qu'aux bips) ;
## - PAUSED ouvre l'écran de pause (focus sur « Terminer et enregistrer » quand `state.workout_done` dit
##   l'entraînement fini), FINISHED le bilan ; une séance terminée sans bilan (IDLE ou READY
##   après RUNNING ou PAUSED) ramène à l'accueil ;
## - les listes sont demandées au premier état reçu, même en RUNNING (`--autostart` : la liste des
##   entraînements donne au bandeau ERG les durées réelles de tous les blocs), puis à chaque « Nouvelle séance ».
##
## `on_state()` et `handle()` renvoient des actions à exécuter par main.gd : commandes du contrat
## (select_route, select_workout, start, resume, end_session), « list » (demander les deux listes) et
## « quit ». Pas de class_name : charger par preload("res://scripts/menu_flow.gd").
##
## Départ au pédalage (lot O36) : pendant l'attente du départ (`start_wait` de la trame en READY), le menu
## est masqué ; il revient sur l'écran Prêt si le départ est annulé (Y).
##
## Connexion au démarrage (lot N13) : au premier état hors séance, l'écran « Connexion des appareils »
## s'ouvre avant l'accueil. Il passe seul à l'accueil quand tout est relié depuis CONNECT_HOLD_S
## (trainer, boîtiers du Click, ceinture si configurée) ; « Passer » y va tout de suite, même avec un
## seul boîtier du Click (unilatéral) ou sans trainer. « Rechercher et appairer » ouvre l'écran
## « Appareils » (pairing_view_model.gd), aussi accessible depuis Réglages. Actions en plus pour main.gd :
## scan_devices, identify_click_plus, pair_devices (+ args) et relaunch (relancer OpenRide).
##
## Sous-menu ERG (lot N16, contrat v1.3, décision D4 : le core écrit les fichiers) : « Créer un
## entraînement » ouvre les paramètres d'intervalles (workout_builder.gd, modifiés sur l'écran de
## réglage) puis renvoie create_workout {args} ; l'import de fichiers (list_imports, import_workout) est
## retiré en révision 1.15 du contrat : un fichier se dépose dans ~/OpenRide/Workouts/.
## Réponse `workout_saved` : on_workout_saved(), retour à la liste, focus sur le nouvel entraînement à
## son arrivée ; erreur du core (bad_args, busy, workout_invalid, workout_write_failed) sur la ligne d'état.
## « Comment ça marche ? » ouvre l'écran « Aide ERG » (workout_help.gd) : un sujet par ligne, son
## explication dans la carte ; « Créer » et « Importer » de la liste montrent aussi la leur.
##
## Plans, test de FTP et bibliothèque (lot O12, contrat 1.3) :
## - accueil : « Séance du jour » (nom, durée, TSS) quand le plan actif en a une, sinon « Plan : … » ou
##   « Choisir un plan » ; la séance du jour démarre par `start` avec plan_day ; l'écran « Plans »
##   (action list_plans à l'ouverture) montre le suivi du plan actif et la liste, l'écran d'un plan
##   le démarre (start_plan, remplacement confirmé) ou l'arrête (stop_plan, confirmé) ; réponse `plans`
##   par on_plans(), erreur plan_invalid sur la ligne d'état ; « Créer un plan », en fin de liste, compose
##   un plan maison (plan_builder.gd, lot O30 : jours, entraînements, durée) envoyé par create_plan, puis
##   ouvre l'écran du plan créé ;
## - « Test de FTP » : la rampe (seul test depuis le lot O19), puis écran Prêt, `start` avec ftp_test ; au bilan,
##   « Accepter » (accept_ftp ; résultat douteux : confirmation puis accept_ftp avec force) ou « Garder » ;
## - parcours : tri et filtre par étiquette en cycle en fin de liste, fiche du parcours sur l'écran Prêt ;
##   puis « Ajouter un parcours » et « Comment ça marche ? » (lot O22) : leur carte et l'écran « Aide
##   parcours » (route_help.gd) expliquent l'ajout d'une trace et le monde ouvert ;
## - « Ajouter un parcours » (lot O23, contrat 1.5) ouvre « Importer une trace » : action
##   list_route_imports, réponse `route_imports` par set_route_import_candidates() ; un choix renvoie
##   import_route {path}, le core copie la trace dans ~/OpenRide/GPX/ et la compile sans relancer.
##   Avancement `route_import_status` par on_route_import_status() sur la ligne d'état ; parcours prêt :
##   retour à la liste, redemandée par main.gd, focus sur le nouveau parcours à son arrivée ; trace
##   refusée (route_invalid, busy) : raison sur la ligne d'état ;
## - bots (lots O7 et O35) : « Bot 1 : … » à « Bot 4 : … » et « Fantôme … » sur l'écran Prêt, `start` avec `bots` ; refus du
##   core (bot_invalid) sur la ligne d'état de l'écran Prêt ;
## - entraînements en watts (.erg, .mrc) : « watts fixes » et la puissance maximale.
##
## Mode « What the fuck » (série WTF, lot WTF3, contrat 1.5) : « Mode WTF » à l'accueil (quand le core
## l'annonce) ouvre l'écran des treize règles (action list_wtf_rules, réponse par on_wtf_rules()) ; une
## règle validée bascule (action set_wtf_rules : une commande set_wtf_rule par règle) ; « Lancer une
## séance WTF » prépare l'écran Prêt (select_workout null, puis `start` avec `mode` « wtf »).
## Dernier survivant (série DS, lot DS7, contrat 1.5) : « Dernier survivant » à l'accueil (quand le core
## l'annonce) ouvre l'écran Prêt du mode (parcours, puis réglages `survivor.*` et « Niveau des bots » modifiés
## en place par set_setting, puis « Lancer » avec la longueur de course, désactivé sur un parcours trop court) ;
## `start` part avec `mode` « survivor » et sans `bots` ; un refus du core (`bad_args`) s'affiche sur la
## ligne d'état.
## Grand Prix des objets (série GP, lot GP9, contrat 1.7) : « Grand Prix des objets » à l'accueil (quand le core
## l'annonce) ouvre l'écran Prêt du mode comme le Dernier survivant : parcours, réglages `grandprix.*` et
## « Niveau des bots » (tours sur un circuit, distance sur un parcours en ligne), « Objets » (une case par objet,
## list_mode_options et set_mode_option, grandprix/gp_items_menu_model.gd), « Lancer » avec la longueur de la
## course, désactivé sur un parcours en ligne trop court ; `start` part avec `mode` « grandprix » sans `bots`.
## Course (lot CR1, contrat 1.23) : « Course » à l'accueil ouvre l'écran Prêt du mode comme le Dernier survivant,
## sur les parcours libres : réglages `race.*` et « Niveau des bots » (tours sur une boucle ; en ligne, jusqu'à
## l'arrivée), « Lancer » avec la longueur ; `start` part avec `mode` « race » sans `bots`.
## Aide du Grand Prix (lot GPH1) : « Comment ça marche ? », dernière ligne de son écran Prêt, met le résumé du mode
## dans la carte et ouvre l'écran « Aide Grand Prix » (grandprix/gp_help.gd), un sujet par ligne.

const MenuModel := preload("res://scripts/menu_model.gd")
const RefusalModel := preload("res://scripts/refusal_model.gd")
const CatalogModel := preload("res://scripts/catalog_model.gd")
const RiddenDistance := preload("res://scripts/ridden_distance.gd")
const SummaryViewModel := preload("res://scripts/summary_view_model.gd")
const DevicesViewModel := preload("res://scripts/devices_view_model.gd")
const PairingViewModel := preload("res://scripts/pairing_view_model.gd")
const SettingsViewModel := preload("res://scripts/settings_view_model.gd")
const WorkoutBuilder := preload("res://scripts/workout_builder.gd")
const PlanBuilder := preload("res://scripts/plan_builder.gd")
const WorkoutHelp := preload("res://scripts/workout_help.gd")
const RouteHelp := preload("res://scripts/route_help.gd")
const RecordsViewModel := preload("res://scripts/records_view_model.gd")
const RogueMenuModel := preload("res://scripts/rogue/rogue_menu_model.gd")
const GarageViewModel := preload("res://scripts/garage_view_model.gd")
const ProgressViewModel := preload("res://scripts/progress_view_model.gd")
const WtfRulesModel := preload("res://scripts/wtf/wtf_rules_model.gd")
const GpItemsMenuModel := preload("res://scripts/grandprix/gp_items_menu_model.gd")
const GpHelp := preload("res://scripts/grandprix/gp_help.gd")
## Dernier survivant (lot DS7) : réglages de l'écran Prêt du mode, dans l'ordre du plan (§4).
const SURVIVOR_OPPONENTS := [2, 11]     # bornes de survivor.opponents et survivor.spacing_km (config.py)
const SURVIVOR_SPACING_KM := [1, 3]
## Aide des touches sur une ligne de réglage de l'écran Prêt d'un mode (essai du 4 novembre).
const MODE_EDIT_HELP := "Changer une ligne : A maintenu, puis − / + pour la valeur, A maintenu pour enregistrer, Y pour annuler."
## Lot NI3 : plus de « Niveau des bots » ; la force se choisit sur la ligne « Intensité du jour » seule.
const SURVIVOR_KEYS := ["survivor.opponents", "survivor.spacing_km", "survivor.spread", "survivor.after_out"]
const SURVIVOR_PREFIX := "Survivant : "
## Grand Prix des objets (lot GP9) : réglages de l'écran Prêt dans l'ordre du plan (§4.4), tours du circuit
## seulement (lot GPL1 : le Grand Prix se court sur une boucle), et préfixe des libellés du core.
## Objectif des bots : ligne « Intensité » (lot R1) ; lot NI3 : plus de « Niveau des bots », la force se choisit
## sur la ligne « Intensité du jour » seule.
const GRANDPRIX_KEYS := ["grandprix.opponents", "grandprix.laps", "grandprix.chaos", "grandprix.box_every_m"]
## Course (lot CR1) en ligne la plus courte (`grandprix.boxes.MIN_COURSE_M` du core) ; le Grand Prix des objets
## se court sur une boucle (lot GPL1).
const GP_MIN_COURSE_M := 1000.0
const GP_PREFIX := "Grand Prix : "
## Course (lot CR1) : préfixe des libellés du core.
const RACE_PREFIX := "Course : "
const ProfilesViewModel := preload("res://scripts/profiles_view_model.gd")
const HistoryViewModel := preload("res://scripts/history_view_model.gd")
const PowerViewModel := preload("res://scripts/power_view_model.gd")
const CollectionViewModel := preload("res://scripts/collection_view_model.gd")
const CoachViewModel := preload("res://scripts/coach_view_model.gd")
const LeagueViewModel := preload("res://scripts/league_view_model.gd")
const ContentsViewModel := preload("res://scripts/contents_view_model.gd")
const DiagnosticViewModel := preload("res://scripts/diagnostic_view_model.gd")   # lot DG1
const SauvegardeViewModel := preload("res://scripts/sauvegarde_view_model.gd")   # lot J9-R6
const LisezmoiHelp := preload("res://scripts/lisezmoi_help.gd")   # lot J9-R6

const OW_PREFIX := "ow:"   # balade du monde ouvert : pas un parcours du catalogue
const SUMMARY := "summary"
const CONNECT := "connect"
const PAIRING := PairingViewModel.SCREEN
const SETTING_EDIT := SettingsViewModel.EDIT_SCREEN
## Sous-écran de « Réglages » (Cycliste, Séance, Graphisme, Son, Vent) ; titre et éléments du groupe ouvert.
const SETTINGS_GROUP := "settings_group"
const WORKOUT_CREATE := WorkoutBuilder.SCREEN
const ROUTE_IMPORT := "route_import"
## Ligne d'état pendant la compilation d'une trace importée (lot O23) : secondes écoulées.
const ROUTE_COMPILING := "Compilation de %s… %d s (la 1re fois dans une région, l'altitude se télécharge)"
const WORKOUT_HELP := WorkoutHelp.SCREEN
const ROUTE_HELP := RouteHelp.SCREEN
## Lignes de la liste des parcours dont la carte est un sujet de l'aide des parcours (lot O22).
const ROUTE_HELP_TOPICS := {MenuModel.ADD_ROUTE_ID: "add", MenuModel.HELP_ROUTES_ID: "choose"}
## Carte de l'écran « Importer une trace » (lot O23).
const ROUTE_IMPORT_CARD := ["Les traces des dossiers Téléchargements, Bureau et ~/OpenRide/Import, les plus récentes d'abord.",
	"Formats : .gpx, et l'export de Garmin Connect tel quel (.fit, .tcx, .fit.gz, .tcx.gz, .zip).",
	"A maintenu (Entrée au clavier) copie la trace dans ~/OpenRide/GPX/ et la compile : pas besoin de relancer OpenRide.",
	"Compter une à quelques minutes ; le parcours apparaît ensuite dans la liste, sous le focus."]
const PLANS := "plans"
const PLAN := "plan"
const FTP_TEST := "ftp_test"
## Séance interrompue d'un lancement précédent (lot O34) : ligne en tête de l'accueil, écran « Enregistrer » ou
## « Ne pas l'enregistrer » (confirmé), commande recover_session ; liste dans hello_ack.config.interrupted.
const INTERRUPTED := "interrupted"
## Records du parcours (série T, lot T10) : liste des segments, puis table d'un segment.
const RECORDS := "records"
const RECORD_TABLE := "record_table"
## Tests de FTP proposés (lot O10) : id, libellé, explication courte, nom de la séance (écran Prêt).
const FTP_TESTS := [
	["ramp", "Rampe", "≈ 25 min : +20 W par minute jusqu'à ne plus tenir ; FTP = 75 % de la meilleure minute",
		"test de FTP (rampe)"]]
const FTP_HINT := "Sur une boucle : l'arrivée d'un parcours arrête le test"
const SUMMARY_BASE_IDS := ["replay", "new_session", "details", "quit"]
## Ligne d'état de l'écran de pause selon `state.pause_reason` (contrat IPC) : le HUD est caché pendant
## un menu, la raison de la pause s'affiche donc sous le titre. Pause demandée (`user`) : rien.
const PAUSE_REASONS := {"user": "", "trainer_lost": "Trainer perdu : reconnexion en cours…",
	"engine_lost": "Affichage relancé : reprends quand tu veux", "core_restarted": "OpenRide a redémarré : séance retrouvée",
	"recording_failed": "Enregistrement impossible : la séance reste en mémoire",
	"world_data": "Route devant toi en cours de chargement : reprise automatique"}
## Lot RC3 : pause d'une course reprise après un plantage (même raison `core_restarted`, course en cours).
const PAUSE_RACE_RESTORED := "OpenRide a redémarré : course retrouvée, tout le monde repart arrêté"
## Noms des courses reprises (`race.mode` d'une séance interrompue, lot RC3).
const RACE_MODE_NAMES := {"race": "Course", "grandprix": "Grand Prix", "survivor": "Dernier survivant"}
## Ligne d'état de la pause quand l'entraînement est fini (`state.workout_done`, invite de fin de séance du
## 1er novembre) : le focus est déjà sur « Terminer et enregistrer ».
const PAUSE_WORKOUT_DONE := "Entraînement terminé : A maintenu pour terminer et enregistrer"
## Même ligne après une arrivée (`state.arrival`, lot RT2 : parcours en ligne, Grand Prix, Course).
const PAUSE_ARRIVAL := "Arrivée passée : A maintenu pour terminer et enregistrer"
## Lignes de la liste des entraînements dont la carte est un sujet de l'aide ERG.
const WORKOUT_HELP_TOPICS := {MenuModel.CREATE_WORKOUT_ID: "create",
	MenuModel.HELP_WORKOUT_ID: "choose"}
## Tout relié depuis ce temps (s) : passage seul à l'accueil, le temps de voir les appareils connectés.
const CONNECT_HOLD_S := 2.0

var menu = MenuModel.new()
var catalog = CatalogModel.new()
var summary_model = SummaryViewModel.new()
var session_state: String = ""
## Chiffres de la séance en cours pour la carte de la pause : durée (t), distance parcourue (ridden_distance.gd,
## croissante après un demi-tour, lot N17) et moyenne de la puissance mesurée en roulant (le core n'envoie pas de
## moyenne dans la trame d'état).
var _run_t := NAN
var _run_s := NAN
var _ridden = RiddenDistance.new()
var _power_sum := 0.0
var _power_n := 0
## Dernier bilan reçu (objet `summary` de la trame en FINISHED).
var summary: Dictionary = {}
## « Voir le bilan détaillé » : blocs ERG en plus des lignes.
var show_details := false
var _lists_requested := false
## Listes restées sans réponse (« routes », « workouts ») : redemandées toutes les LIST_RETRY_S secondes tant que
## le core envoie ses trames (core occupé au démarrage, puis de nouveau joignable : sans cela l'écran Parcours
## gardait « Liste des parcours indisponible » jusqu'à la relance du jeu, répétition du 28 novembre).
const LIST_RETRY_S := 5.0
var _lists_unavailable: Dictionary = {}
## Heure (s, horloge de on_state) de la prochaine relance ; -1 : aucune prévue (demande en cours).
var _list_retry_at := -1.0
var _now_s := -1.0
var devices_model = DevicesViewModel.new()
var pairing = PairingViewModel.new()
var settings = SettingsViewModel.new()
## Groupe du sous-écran de « Réglages » ouvert en dernier ("" : aucun).
var settings_group := ""
## Versions de l'engine et du core pour la ligne « OpenRide X.Y.Z » des réglages (lots O2 et O4).
var engine_version := str(ProjectSettings.get_setting("application/config/version", "0.0.0"))
var core_version := ""
## Difficulté de la séance (trame d'état, lot Q1), pour le curseur de la pause.
var difficulty_pct := 50
## Mode d'une session libre (lot O18, ride_mode_of()) : "sim", "erg", "cadence" ; "" hors session libre
## (entraînement, run) : la pause n'a alors pas les lignes du mode. Cibles en cours pour ses lignes.
var ride_mode := ""
## ERG en cours (`state.erg` présent : entraînement, ERG libre, ERG cadence) : la Difficulté de la pause est alors
## sans effet et cachée (lot NI2, R4, même règle que les lignes sans effet des Réglages).
var erg_active := false
var erg_target_w := 0
var cadence_target_rpm := 0
## Dernier objet `devices` reçu (une trame sur 30 le porte, contrat §3) : gardé jusqu'au suivant.
var devices: Dictionary = {}
## Écran de connexion déjà quitté (ou séance déjà en cours au premier état : --autostart, reprise).
var connect_done := false
var _all_ok_since := -1.0
## Noms des parcours de la dernière liste, par id (monde affiché à l'accueil).
var route_names := {}
var builder = WorkoutBuilder.new()
## Plan maison en cours de composition (lot O30).
var plan_builder = PlanBuilder.new()
## Ligne d'état de la liste des entraînements (créé, erreur).
var workout_message := ""
var _focus_workout := ""
## Traces proposées à l'import (message `route_imports`, lot O23) : [{path, file, source, imported}].
var route_import_candidates: Array = []
## Ligne d'état de la liste des parcours et de l'écran d'import (compilation, ajouté, erreur).
var route_message := ""
var route_message_error := false
## Compilation annoncée (la ligne d'état la suit), dernière réponse finale traitée (request_cmd_id : le core
## répond à chaque copie de la commande) et parcours à mettre sous le focus.
var _route_compiling := false
var _route_import_done := -1
var _focus_route := ""
## Dernier request_cmd_id traité : le core répond à chaque copie renvoyée d'une commande, une seule
## réponse compte.
var _last_saved_cmd_id := -1
## Séances interrompues proposées (`hello_ack.config.interrupted`, puis réponse `interrupted`) et ligne d'état.
var interrupted: Array = []
var interrupted_message := ""
## Dernière réponse `plans` du core ({} avant la première) ; plan affiché sur l'écran d'un plan.
var plans: Dictionary = {}
var _plan_shown := ""
## Ligne d'état des écrans des plans, et demande en cours (« start », « stop » ou "").
var plan_message := ""
var _plan_request := ""
## Liste brute des parcours (fiche de l'écran Prêt) ; tri et étiquette choisis dans la liste.
var routes_raw: Array = []
## Liste des parcours affichée pour ce mode (MenuModel.routes_mode, lot GP13) : refaite quand il change.
var _routes_mode_shown := ""
var route_sort := 0
var route_tag := ""
var _workouts_raw: Array = []
## Résultat du test de FTP du bilan (summary.ftp_test) tant qu'il reste à accepter ou garder ({} sinon).
var ftp_offer: Dictionary = {}
var summary_message := ""
## Commande qui a lancé la dernière séance (20 novembre) : « start » (écran Prêt), « start_run » (Cyber-Rogue)
## ou « start_open_world » (monde ouvert, note_launch depuis main.gd). Seule source de « Rejouer » : la fin de
## séance rouvre l'écran par lequel ce lancement était passé, avec les mêmes choix, quel que soit le mode.
var last_launch := ""
## Ligne d'état de l'écran Prêt (départ refusé par le core : lots O7 et RT4, refusal_model.gd).
var ready_message := ""
## Codes d'erreur d'un `start` refusé, affichés sur l'écran Prêt avec leur raison et quoi faire (lot RT4).
## Les erreurs de parcours (`route_*`) et du trainer (`trainer_control_refused`, séance en ERROR) gardent leur bandeau.
## Pas `busy` (lot ME2) : le core ne refuse jamais `start` par `busy` ; un `busy` arrivé sur l'écran Prêt répond à une
## autre commande (list_garage d'un hello_ack, séance déjà partie) et affichait à tort « Départ impossible : une
## autre action est en cours » au Cyber-Rogue, alors que la run démarrait (répétition de l'essai du 28 novembre).
const READY_REFUSALS := ["bot_invalid", "bad_args", "workout_invalid", "plan_invalid"]
var _ftp_pending := false
## Records (lot T10) : fichier relu à chaque ouverture ; segment et table affichés.
var records = RecordsViewModel.new()
var rogue = RogueMenuModel.new()
## Règles du mode WTF (lot WTF3), telles que le core les a renvoyées.
var wtf = WtfRulesModel.new()
var gp_items = GpItemsMenuModel.new()
## `start_run` accusé par le core depuis le dernier lancement : l'écran d'attente peut céder la place à Prêt.
var _rogue_acked := false
## Vrai entre l'envoi de `start_run` et le départ : le core a peut-être une run préparée, donc plus de parcours.
var _run_prepared := false
## Vrai tant que le bilan affiché est celui d'une séance arrêtée par une erreur (état ERROR du core).
var _error_summary := false
## Garage (lot V8) : catalogue, progression et brouillon de l'avatar.
var garage = GarageViewModel.new()
## Bilan de progression de la séance (lot V9) : dernier message `xp_result` ({} sans), et qu'il a déjà été annoncé.
var progress = ProgressViewModel.new()
var xp_result: Dictionary = {}
var _xp_announced := false
## Fichier des records imposé (tests visuels, `OPENRIDE_RECORDS_FILE`) ; vide : celui du profil en cours
## (`records_file()`, lot EC9).
var records_path := ""
var _record_segment := ""
var _record_bonus := false
## Raison de la dernière pause (`state.pause_reason`), "" hors pause.
var pause_reason := ""
## Lot RC3 : course en cours (objet `gp` ou `survivor` de la trame), pour la ligne d'état d'une pause `core_restarted`.
var race_active := false
## Entraînement fini, séance pas encore terminée (`state.workout_done`, contrat IPC 1.5).
var workout_done := false
## Issue de la séance connue (`state.arrival`, révision 1.34, lot RT2) : sorte, "" sans arrivée.
var arrival_kind := ""
## Départ au pédalage en attente (lot O36) : objet `start_wait` de la dernière trame, {} sinon ; le menu
## est masqué pendant l'attente, le bandeau dit l'étape (start_wait_model.gd).
var start_wait: Dictionary = {}
## Profils de joueurs (série MJ, lot MJ8) : « Qui roule ? », nom du profil, gestion.
var profiles = ProfilesViewModel.new()
## Historique (lot O28) : séances, cumul par semaine, tests de FTP et bilan d'une séance passée.
var history = HistoryViewModel.new()
## Ma puissance (série PP, lot PP3) : courbe de puissance et FTP estimée du profil en cours.
var power = PowerViewModel.new()
## FTP acceptée dans « Ma puissance » : en attente de la réponse `settings`, puis courbe redemandée.
var _power_pending := false
## Collection de cartes (série BC, lot BC5) : album par familles, carte agrandie, première ouverture.
var collection = CollectionViewModel.new()
## Séance conseillée (série CO, lot CO5) : conseil du jour, détail du calcul, autre besoin, saisies.
var coach = CoachViewModel.new()
## Ligue d'hiver (série CH, lot CH4a) : saison du core, ligne de l'accueil, écran de la ligue, écran Prêt.
var league = LeagueViewModel.new()
## Effort des bots en watts sur l'écran Prêt (lot GP-niv, contrat 1.22) : clé de la dernière demande `bots_preview`
## (mode, parcours, réglages), texte de sa réponse, et une seule nouvelle demande quand le core n'avait pas encore
## le parcours (réponse sans watts).
var _preview_key := ""
var _preview_row := {}
var _preview_retried := ""
var _preview_objective := ""   # objectif de la dernière réponse `bots_preview` (vélodrome : celui de l'épreuve)
## Contenus installables (lot O25) : écran « Réglages › Contenus ».
var contents = ContentsViewModel.new()
var diagnostic = DiagnosticViewModel.new()   # « Réglages › Diagnostic » (lot DG1)
var sauvegarde = SauvegardeViewModel.new()   # « Réglages › Sauvegarde et réinstallation » (lot J9-R6)
var lisezmoi = LisezmoiHelp.new()   # aide : le LISEZMOI dans le jeu (lot J9-R6)


func _init() -> void:
	summary_model.attach_to_menu(menu)
	menu.add_screen({"id": CONNECT, "title": "Connexion des appareils", "on_back": "", "items": []})
	menu.add_screen({"id": PAIRING, "title": "Appareils", "on_back": MenuModel.SETTINGS, "items": []})
	menu.add_screen({"id": SETTINGS_GROUP, "title": "Réglages", "on_back": MenuModel.SETTINGS, "items": []})
	menu.add_screen({"id": SETTING_EDIT, "title": "Réglage", "on_back": MenuModel.SETTINGS, "items": []})
	menu.add_screen({"id": ContentsViewModel.SCREEN, "title": "Contenus", "on_back": MenuModel.SETTINGS, "items": []})
	menu.add_screen({"id": DiagnosticViewModel.SCREEN, "title": "Diagnostic", "on_back": MenuModel.SETTINGS,
		"items": diagnostic.menu_items()})
	menu.add_screen({"id": SauvegardeViewModel.SCREEN, "title": SauvegardeViewModel.TITLE,
		"on_back": MenuModel.SETTINGS, "items": sauvegarde.menu_items()})
	menu.add_screen({"id": LisezmoiHelp.SCREEN, "title": LisezmoiHelp.TITLE, "on_back": SauvegardeViewModel.SCREEN,
		"items": []})
	menu.add_screen({"id": WORKOUT_CREATE, "title": "Créer un entraînement", "on_back": MenuModel.WORKOUTS,
		"items": []})
	menu.add_screen({"id": ROUTE_IMPORT, "title": "Importer une trace", "on_back": MenuModel.ROUTES, "items": []})
	menu.add_screen({"id": WORKOUT_HELP, "title": WorkoutHelp.TITLE, "on_back": MenuModel.WORKOUTS,
		"items": WorkoutHelp.items()})
	menu.add_screen({"id": ROUTE_HELP, "title": RouteHelp.TITLE, "on_back": MenuModel.ROUTES,
		"items": RouteHelp.items()})
	menu.add_screen({"id": PLANS, "title": "Plans d'entraînement", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": PLAN, "title": "Plan", "on_back": PLANS, "items": []})
	menu.add_screen({"id": PlanBuilder.SCREEN, "title": "Créer un plan", "on_back": PLANS, "items": []})
	for screen in [[PlanBuilder.DAYS_SCREEN, "Jours du plan"], [PlanBuilder.WORKOUTS_SCREEN, "Entraînements du plan"],
			[PlanBuilder.WEEKS_SCREEN, "Durée du plan"]]:
		menu.add_screen({"id": screen[0], "title": screen[1], "on_back": PlanBuilder.SCREEN, "items": []})
	menu.add_screen({"id": FTP_TEST, "title": "Test de FTP", "on_back": MenuModel.HOME, "items": []})
	_refresh_ftp_test()
	menu.add_screen({"id": INTERRUPTED, "title": "Séance interrompue", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": HistoryViewModel.SCREEN, "title": "Historique", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": PowerViewModel.SCREEN, "title": "Ma puissance", "on_back": ProfilesViewModel.SCREEN, "items": []})
	menu.add_screen({"id": PowerViewModel.MONTHS, "title": "Évolution mois par mois", "on_back": PowerViewModel.SCREEN,
		"items": []})
	menu.add_screen({"id": HistoryViewModel.WEEKS, "title": "Cumul par semaine", "on_back": HistoryViewModel.SCREEN,
		"items": []})
	menu.add_screen({"id": HistoryViewModel.FTP, "title": "Tests de FTP", "on_back": HistoryViewModel.SCREEN,
		"items": []})
	menu.add_screen({"id": HistoryViewModel.SESSION, "title": "Séance", "on_back": HistoryViewModel.SCREEN,
		"items": HistoryViewModel.session_items()})
	menu.add_screen({"id": CollectionViewModel.SCREEN, "title": "Collection", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": CollectionViewModel.CARD, "title": "Carte", "on_back": CollectionViewModel.SCREEN,
		"items": []})
	menu.add_screen({"id": CollectionViewModel.FIRST, "title": "Collection", "on_back": CollectionViewModel.SCREEN,
		"items": CollectionViewModel.first_items()})
	_refresh_collection()
	for screen in [[CoachViewModel.SCREEN, "Séance conseillée", MenuModel.HOME],
			[CoachViewModel.DETAIL, "Détail du calcul", CoachViewModel.SCREEN],
			[CoachViewModel.NEED, "Choisir un autre besoin", CoachViewModel.SCREEN],
			[CoachViewModel.RACE, "Ma prochaine course", CoachViewModel.SCREEN],
			[CoachViewModel.WATCH, "Suggestion de ma montre", CoachViewModel.SCREEN],
			[CoachViewModel.OTHER, "Autre séance", CoachViewModel.SCREEN]]:
		menu.add_screen({"id": screen[0], "title": screen[1], "on_back": screen[2], "items": []})
	_refresh_coach()
	menu.add_screen({"id": LeagueViewModel.SCREEN, "title": "Ligue d'hiver", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": LeagueViewModel.CLASSIC_SCREEN, "title": LeagueViewModel.classic_date_title(),
		"on_back": LeagueViewModel.SCREEN, "items": []})   # lot CH5 : date de la classique
	_refresh_league()
	menu.add_screen({"id": RECORDS, "title": "Records", "on_back": MenuModel.READY, "items": []})
	menu.add_screen({"id": RECORD_TABLE, "title": "Records", "on_back": RECORDS, "items": []})
	menu.add_screen({"id": RogueMenuModel.SCREEN, "title": "Départ Cyber-Rogue", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": RogueMenuModel.LOADING, "title": "Composition de la run…", "on_back": RogueMenuModel.SCREEN, "items": []})
	menu.set_screen_items(RogueMenuModel.LOADING, [{"id": "wait", "label": "Composition de la run…", "enabled": false}])
	menu.add_screen({"id": WtfRulesModel.SCREEN, "title": "Mode WTF", "on_back": MenuModel.HOME, "items": []})
	_refresh_wtf()
	menu.add_screen({"id": GpItemsMenuModel.SCREEN, "title": "Grand Prix : objets", "on_back": MenuModel.READY, "items": []})
	menu.add_screen({"id": GpHelp.SCREEN, "title": GpHelp.TITLE, "on_back": MenuModel.READY, "items": GpHelp.items()})
	_refresh_gp_items()
	menu.add_screen({"id": GarageViewModel.SCREEN, "title": "Garage", "on_back": MenuModel.HOME, "items": []})
	for screen in [GarageViewModel.BIKE, GarageViewModel.OUTFIT, GarageViewModel.AVATAR]:
		menu.add_screen({"id": screen, "title": "Garage", "on_back": GarageViewModel.SCREEN, "items": []})
	menu.add_screen({"id": ProfilesViewModel.SCREEN, "title": "Qui roule ?", "on_back": MenuModel.HOME, "items": []})
	menu.add_screen({"id": ProfilesViewModel.NAME, "title": "Nom du profil", "on_back": ProfilesViewModel.SCREEN,
		"items": []})
	menu.add_screen({"id": ProfilesViewModel.MANAGE_LIST, "title": "Gérer un profil",
		"on_back": ProfilesViewModel.SCREEN, "items": []})
	menu.add_screen({"id": ProfilesViewModel.MANAGE, "title": "Gérer", "on_back": ProfilesViewModel.MANAGE_LIST,
		"items": []})
	menu.add_screen({"id": ProfilesViewModel.RESTORE, "title": "Restaurer un profil supprimé",
		"on_back": ProfilesViewModel.MANAGE_LIST, "items": []})
	menu.add_screen({"id": ProfilesViewModel.BACKUPS, "title": "Restaurer une sauvegarde",
		"on_back": ProfilesViewModel.MANAGE, "items": []})   # lot SV1
	_refresh_plans()
	_refresh_builder()
	_refresh_pairing()
	_refresh_settings()
	_refresh_pause_rows()


func is_visible() -> bool:
	return session_state != "" and session_state != "RUNNING" and start_wait.is_empty()


## Trame `state` reçue ; renvoie les actions à exécuter (liste, éventuellement vide). `now_s` : horloge
## en secondes pour l'attente de l'écran de connexion (négatif : passage à l'accueil sans attente).
func _track_run(st: String, state: Dictionary) -> void:
	if st in ["IDLE", "READY"]:
		_run_t = NAN
		_run_s = NAN
		_ridden.reset()
		_power_sum = 0.0
		_power_n = 0
		return
	var t = state.get("t", null)
	var s = state.get("s", null)
	if (t is int or t is float) and not is_nan(_run_t) and float(t) + 1.0 < _run_t:   # nouvelle séance : le temps repart de zéro
		_power_sum = 0.0
		_power_n = 0
	if t is int or t is float:
		_run_t = float(t)
	if s is int or s is float:
		var length = state.get("route_length_m", null)
		_run_s = _ridden.push(float(s), float(t) if (t is int or t is float) else NAN,
			float(length) if (length is int or length is float) else 0.0)
	var p = state.get("power", null)
	if st == "RUNNING" and (p is int or p is float) and float(p) >= 0.0 and float(p) < 3000.0:
		_power_sum += float(p)
		_power_n += 1


func on_state(state: Dictionary, now_s := -1.0) -> Array:
	var out: Array = []
	_now_s = now_s
	var st := str(state.get("session_state", ""))
	pause_reason = "" if state.get("pause_reason") == null else str(state["pause_reason"])
	race_active = state.get("gp") is Dictionary or state.get("survivor") is Dictionary
	if race_active and str(state.get("session_state", "")) in ["PAUSED", "RUNNING"] \
			and not menu.mode in MenuModel.SETTINGS_MODES and menu.mode != "league":
		# Lot RC3 : course reprise depuis l'accueil (séance interrompue) : la pause est celle d'une course à plateau
		# composé par le core (pas de lignes de bots modifiables, `set_bots` refusé)
		menu.mode = "survivor" if state.get("survivor") is Dictionary \
			else ("race" if str(state["gp"].get("mode", "")) == "race" else "grandprix")
	workout_done = state.get("workout_done", null) is Dictionary or state.get("arrival", null) is Dictionary
	arrival_kind = str(state["arrival"].get("kind", "")) if state.get("arrival", null) is Dictionary else ""
	start_wait = state["start_wait"] if st == "READY" and state.get("start_wait") is Dictionary else {}
	_track_run(st, state)
	if state.get("devices") is Dictionary:
		devices = state["devices"]
	var diff = state.get("difficulty_pct", null)
	var pause_changed := false
	if (diff is int or diff is float) and int(diff) != difficulty_pct:
		difficulty_pct = int(diff)
		pause_changed = true
	var erg = state.get("erg", null)
	var rm: String = ride_mode_of(state)
	var tw: int = int(round(float(erg.get("target_w", 0)))) if erg is Dictionary else 0
	var cad: int = int(erg.get("cadence_target_rpm", 0)) if erg is Dictionary else 0
	var u_turn_ok := u_turn_allowed_of(state)
	if u_turn_ok != menu.u_turn_shown:   # entrée « Faire demi-tour » de la pause (lot N17)
		menu.u_turn_shown = u_turn_ok
		pause_changed = true
	if rm != ride_mode or tw != erg_target_w or cad != cadence_target_rpm or (erg is Dictionary) != erg_active:
		ride_mode = rm
		erg_active = erg is Dictionary
		erg_target_w = tw
		cadence_target_rpm = cad
		pause_changed = true
	if pause_changed:
		_refresh_pause_rows()
	if session_state == "" and st != "" and not connect_done:
		if st in ["IDLE", "READY"]:
			menu.open_screen(CONNECT)
		else:
			connect_done = true
	if not connect_done and menu.current_screen() == CONNECT:
		_update_connect(with_devices(state), now_s)
	var rid = state.get("route_id", null)
	# Balade du monde ouvert (`ow:<id>`) : ce n'est pas un parcours du catalogue, le menu garde le sien
	# (revue de code E2-01 : « Menu principal » demandait ensuite au core un parcours introuvable).
	if rid != null and str(rid) != "" and str(rid) != menu.world_id and not str(rid).begins_with(OW_PREFIX):
		menu.set_world(str(rid), str(route_names.get(str(rid), rid)))
	# Séance finie par une erreur (contrôle du trainer refusé) : le core l'a enregistrée, son bilan est dans la trame.
	var failed_ride: bool = st == "ERROR" and (session_state in ["RUNNING", "PAUSED"] or _error_summary)
	if (st == "FINISHED" or failed_ride) and state.get("summary") is Dictionary:
		# Courbe du bilan (lot N20) retirée d'une trame trop lourde par le core (allègement) : la dernière reçue reste.
		var kept = summary.get("power_profile", null) if session_state == "FINISHED" else null
		summary = state["summary"]
		if kept != null and not summary.has("power_profile"):
			summary = summary.merged({"power_profile": kept})
	if st != session_state:
		var prev := session_state
		session_state = st
		match st:
			"PAUSED":
				menu.open_pause()
				if workout_done:   # entraînement fini : Y puis A maintenu termine et enregistre
					menu.focus_item("end_save")
			"FINISHED":
				_open_summary()
			"ERROR":
				# Revue de code E2-05 : sans cela le menu réaffichait « Pause » ou « Prêt » aux actions sans effet.
				if prev in ["RUNNING", "PAUSED"]:
					if state.get("summary") is Dictionary:
						_error_summary = true
						_open_summary()
					else:
						menu.reset()
			"IDLE", "READY":
				if prev in ["RUNNING", "PAUSED"]:
					menu.reset()
		if st != "ERROR":
			_error_summary = false
		if st == "RUNNING":
			_run_prepared = false
			ready_message = ""   # séance partie : aucun refus du départ à garder pour un prochain écran Prêt (lot ME2)
		if st != "FINISHED":
			xp_result = {}
			_xp_announced = false
	# Run composée (lot R13) : `start_run` accusé par la trame qui suit son traitement. Le core passe de
	# READY à LOADING puis READY dans la même commande : l'état seul ne dit pas qu'une nouvelle run est prête.
	if _rogue_acked and st == "READY" and menu.current_screen() == RogueMenuModel.LOADING:
		_rogue_acked = false
		menu.set_rogue_ready(rogue.ready_text())
		menu.open_screen(MenuModel.READY)
	if st != "" and not _lists_requested:
		_lists_requested = true
		_list_retry_at = -1.0   # toutes les listes repartent : la relance attend leur nouvel échec
		out.append({"action": "list"})
	elif st != "" and not _lists_unavailable.is_empty() and _list_retry_at >= 0.0 and now_s >= _list_retry_at:
		_list_retry_at = -1.0
		var names: Array = _lists_unavailable.keys()
		names.sort()
		out.append({"action": "relist", "lists": names})
	return out


## Bilan de fin de séance ouvert (séance finie, ou arrêtée par une erreur avec son bilan).
func _open_summary() -> void:
	show_details = false
	ftp_offer = summary["ftp_test"] if summary.get("ftp_test") is Dictionary else {}
	summary_message = ""   # résultat du test au bandeau du bilan (summary_view.gd, lot N20)
	_refresh_summary()
	menu.open_screen(SUMMARY)


## Trame complétée du dernier objet `devices` reçu (affichage des appareils à chaque image).
func with_devices(state: Dictionary) -> Dictionary:
	if state.has("devices") or devices.is_empty():
		return state
	var out := state.duplicate()
	out["devices"] = devices
	return out


func _update_connect(state: Dictionary, now_s: float) -> void:
	var c: Dictionary = devices_model.connection(state)
	# Départ seul seulement sur un objet `devices` reçu : avant le premier (une trame sur 30), trainer_status
	# et input_status seuls disent « tout relié » sans voir les boîtiers du Click (banc des menus, scénario
	# `appareils` : accueil sans écran de connexion quand l'engine démarrait lentement).
	if c["all_ok"] and state.has("devices"):
		if _all_ok_since < 0.0:
			_all_ok_since = now_s
		if now_s < 0.0 or now_s - _all_ok_since >= CONNECT_HOLD_S:
			_leave_connect()
			return
	else:
		_all_ok_since = -1.0
	var label := "Continuer"
	var detail := ""
	if not c["all_ok"]:
		label = "Passer"
		if c["unilateral"] and c["trainer_ok"] and c["missing"].size() == 1:
			detail = "un seul boîtier du Click"
		else:
			detail = "sans " + ", ".join(c["missing"])
	menu.set_screen_items(CONNECT, [
		{"id": "continue", "label": label, "detail": detail},
		{"id": "pairing", "label": "Rechercher et appairer"},
		{"id": "quit", "label": "Quitter"}])


func _leave_connect() -> void:
	connect_done = true
	menu.reset()
	if profiles.should_ask():   # au moins deux profils joueur : « Qui roule ? » d'abord (plan MJ §3.1)
		profiles.asked = true
		_refresh_profiles()
		menu.push_screen(ProfilesViewModel.SCREEN)


func _refresh_pairing() -> void:
	pairing.sim_session = menu.sim_session
	menu.set_screen_items(PAIRING, pairing.menu_items())


## Écran « Réglages » : Appareils (lot N13), puis un sous-écran par groupe des réglages reçus du core
## (lot O4) ; le sous-écran ouvert est mis à jour avec la liste.
func _refresh_settings() -> void:
	var items: Array = [{"id": "devices", "label": "Appareils : rechercher et appairer"},
		{"id": "contents", "label": "Contenus : entraînements, plans, parcours"}]
	items.append_array(settings.group_items())
	items.append({"id": "sauvegarde", "label": "Sauvegarde et réinstallation : disque externe, aide"})
	items.append({"id": "diagnostic", "label": "Diagnostic : créer un fichier pour signaler un problème"})
	if settings.items.is_empty():
		items.append({"id": "none", "label": "Réglages : en attente du core", "enabled": false})
	items.append(SettingsViewModel.version_item(engine_version, core_version))
	menu.set_screen_items(MenuModel.SETTINGS, items)
	_refresh_ftp_test()   # la rampe suit la FTP
	if settings_group != "":
		menu.set_screen_items(SETTINGS_GROUP, settings.menu_items(settings_group),
			SettingsViewModel.crumb(settings_group))


## Versions affichées en bas des réglages : engine (project.godot) et core (hello_ack.core_version).
func set_versions(engine_v: String, core_v: String) -> void:
	engine_version = engine_v
	core_version = core_v
	_refresh_settings()


## Message `settings` du core (liste, ou réponse à set_setting et à accept_ftp).
func on_settings(msg: Dictionary) -> void:
	settings.on_settings(msg)
	_refresh_settings()
	_refresh_mode_ready()
	_refresh_coach()   # objectif et temps disponible de l'écran du conseil
	if _ftp_pending:
		_ftp_pending = false
		summary_message = "FTP enregistrée : %s W" % str(settings.item("rider.ftp_w").get("value", ftp_offer.get("ftp_w")))
		ftp_offer = {}
		_refresh_summary()
	_refresh_workouts()


## Message `scan_results` du core.
func on_scan_results(msg: Dictionary) -> void:
	var was_busy: bool = pairing.scanning or pairing.identifying
	pairing.on_scan_results(msg)
	_refresh_pairing()
	# Fin de recherche ou d'identification : le focus va à « Enregistrer » s'il y a quelque chose à écrire.
	if was_busy and not pairing.scanning and not pairing.identifying and menu.current_screen() == PAIRING:
		menu.focus_item("save")


## Vrai quand l'écran Prêt explique ce refus du core en mots (lot RT4) : le bandeau technique « Erreur du core »
## n'est alors pas montré par-dessus.
func explains_error(code: String) -> bool:
	return is_visible() and menu.current_screen() == MenuModel.READY and code in READY_REFUSALS


## Erreur du core : écran Créer un entraînement (bad_args, busy, workout_invalid,
## workout_write_failed), sinon écran Appareils (busy, scan_failed, pairing_failed).
func on_error(code: String, text: String) -> void:
	if _ftp_pending and code in ["ftp_result_missing", "ftp_result_doubtful", "setting_invalid", "busy"]:
		_ftp_pending = false
		if code == "ftp_result_doubtful":
			menu.confirm("Résultat douteux : enregistrer %s W quand même ?" % str(ftp_offer.get("ftp_w")),
				{"action": "accept_ftp", "force": true})
		else:
			summary_message = "Échec : " + text
		return
	if code in ["not_enough_coins", "item_locked", "busy"] and menu.current_screen() == RogueMenuModel.SCREEN:
		rogue.message = "Échec : " + text   # achat d'une vie refusé (lot R21)
		_refresh_rogue()
		return
	if code in ["run_invalid", "item_locked", "busy"] and menu.current_screen() == RogueMenuModel.LOADING:
		rogue.message = "Échec : " + text
		_refresh_rogue()
		menu.open_screen(RogueMenuModel.SCREEN)
		return
	if menu.current_screen() in GarageViewModel.SCREENS and garage.on_error(code, text):
		_refresh_garage()
		return
	if menu.current_screen() == INTERRUPTED and code in ["bad_args", "busy", "recording_failed"]:
		interrupted_message = "Échec : " + text
		return
	if menu.current_screen() in ProfilesViewModel.SCREENS and profiles.on_error(code, text):
		_refresh_profiles()
		return
	if menu.current_screen() in PowerViewModel.SCREENS and code in ["busy", "setting_invalid"]:
		_power_pending = false
		power.message = "Échec : " + text
		_refresh_power()
		return
	if menu.current_screen() in HistoryViewModel.SCREENS and code == "bad_args":
		history.message = "Échec : " + text
		return
	if menu.current_screen() in CollectionViewModel.SCREENS and code == "bad_args":
		collection.message = "Échec : " + text
		return
	if menu.current_screen() in CoachViewModel.SCREENS and code == "bad_args":
		coach.message = "Échec : " + text
		return
	if menu.current_screen() == LeagueViewModel.SCREEN and code == "bad_args":
		league.message = "Échec : " + text
		return
	if diagnostic.on_error(code, text):
		_refresh_diagnostic()
		return
	if code in ["content_invalid", "content_failed"] or (code == "busy" and menu.current_screen() == ContentsViewModel.SCREEN):
		contents.on_error(code, text)
		_refresh_contents()
		return
	if explains_error(code):   # écran Prêt affiché seulement (lot ME2) : pas pendant l'attente du départ ni en route
		# Départ refusé (lot RT4) : pourquoi et quoi faire, sur tous les écrans Prêt (séance libre comprise :
		# un entraînement ou un plan refusés ne laissaient aucune trace)
		ready_message = RefusalModel.launch_text(code, text)
		return
	if _plan_request != "" and code in ["plan_invalid", "busy"]:
		_plan_request = ""
		plan_message = "Échec : " + text
		return
	if menu.current_screen() in [ROUTE_IMPORT, MenuModel.ROUTES] and code in ["route_invalid", "busy"]:
		_route_compiling = false
		route_message = "Échec : " + text
		route_message_error = true
		return
	if menu.current_screen() == WORKOUT_CREATE \
			and code in ["bad_args", "busy", "workout_invalid", "workout_write_failed"]:
		workout_failed("Échec : " + text)
		return
	if code in ["busy", "scan_failed", "pairing_failed"]:
		pairing.on_error(code, text)
		_refresh_pairing()


## Commande abandonnée sans accusé du core (3 s). Revue de code E2-04 : l'attente de la run n'avait pas de sortie.
func on_command_failed(cmd_name: String) -> void:
	if cmd_name == "start_run" and menu.current_screen() == RogueMenuModel.LOADING:
		rogue.message = "Échec : le core n'a pas répondu. Relance la run."
		_refresh_rogue()
		menu.open_screen(RogueMenuModel.SCREEN)


func on_command_acked(cmd_name: String) -> void:
	if cmd_name == "start_run":
		_rogue_acked = true
	if cmd_name == "pair_devices":
		pairing.on_pair_acked()
		_refresh_pairing()


## Core relancé ou de nouveau joignable : listes redemandées au prochain état visible.
func lists_needed() -> void:
	_lists_requested = false


func set_routes(raw: Array) -> void:
	routes_raw = raw
	_lists_unavailable.erase("routes")
	for r in raw:
		if r is Dictionary and str(r.get("id", "")) != "":
			route_names[str(r["id"])] = str(r.get("name", r["id"]))
	# Parcours propres aux modes (lot GP13) : la liste montre ceux du mode de l'écran Prêt, ou les parcours libres
	var by_mode: Dictionary = CatalogModel.mode_route_ids(raw, menu.mode_routes)
	# Parcours de mode restés libres (étiquette `free_route_tag`, lot GPL1) : aussi dans la liste générale
	var shared: Array = CatalogModel.tagged_route_ids(raw, menu.free_route_tag) if menu.free_route_tag != "" else []
	menu.set_mode_route_ids(by_mode, route_names, shared)   # dont les pistes, écran Prêt du vélodrome (lot VD10)
	_routes_mode_shown = menu.routes_mode
	raw = CatalogModel.routes_of_mode(raw, by_mode, menu.routes_mode, menu.free_route_tag)
	var tags: Array = CatalogModel.route_tags(raw)
	if route_tag != "" and not route_tag in tags:
		route_tag = ""
	var items: Array = catalog.route_items(raw, CatalogModel.ROUTE_SORTS[route_sort][0], route_tag)
	if items.is_empty() and route_tag != "":
		items.append({"id": "empty", "label": "Aucun parcours « %s »" % CatalogModel.tag_label(route_tag), "enabled": false})
	elif items.is_empty() and menu.routes_mode != "":
		items.append({"id": "empty", "label": "Aucun parcours pour ce mode", "enabled": false,
			"detail": "Réglages › Contenus › contenus de départ"})
	if raw.any(func(r): return r is Dictionary and r.get("pin") is Dictionary):
		items.append({"id": MenuModel.GLOBE_ROUTES_ID, "label": "Choisir sur le globe",
			"detail": "une épingle par parcours, son nom écrit"})
	if not raw.is_empty():
		items.append({"id": MenuModel.SORT_ROUTES_ID, "label": "Trier par : " + CatalogModel.ROUTE_SORTS[route_sort][1]})
		if not tags.is_empty():
			items.append({"id": MenuModel.FILTER_ROUTES_ID,
				"label": "Étiquette : " + (CatalogModel.tag_label(route_tag) if route_tag != "" else "toutes")})
	menu.set_items(MenuModel.ROUTES, items)
	if menu.world_id != "" and route_names.has(menu.world_id):
		menu.set_world(menu.world_id, route_names[menu.world_id])
	_refresh_interrupted()   # nom du parcours de la séance interrompue
	_refresh_history()   # noms des parcours des séances de l'historique
	if _focus_route != "" and menu.current_screen() == MenuModel.ROUTES and route_names.has(_focus_route):
		menu.focus_item(_focus_route)
		_focus_route = ""


func set_workouts(raw: Array) -> void:
	_workouts_raw = raw
	_lists_unavailable.erase("workouts")
	menu.set_items(MenuModel.WORKOUTS, catalog.workout_items(raw, _ftp_w()))
	_refresh_plan_builder()
	if _focus_workout != "" and menu.current_screen() == MenuModel.WORKOUTS:
		menu.focus_item(_focus_workout)
		_focus_workout = ""


## Liste des entraînements reconstruite (FTP du core changée : watts maximaux des fichiers en watts).
func _refresh_workouts() -> void:
	if not _workouts_raw.is_empty():
		menu.set_items(MenuModel.WORKOUTS, catalog.workout_items(_workouts_raw, _ftp_w()))


## FTP du core d'après les réglages (lot O4) ; 0 tant qu'ils ne sont pas reçus.
func _ftp_w() -> float:
	var ftp = settings.item("rider.ftp_w").get("value", null)
	return float(ftp) if ftp is int or ftp is float else 0.0


## Parcours du sélecteur du globe (lot SP1) : ceux de la liste affichée (mode de l'écran Prêt, ou liste générale),
## éléments de `routes` tels que reçus ; le sélecteur garde ceux qui ont une épingle.
func globe_routes() -> Array:
	var by_mode: Dictionary = CatalogModel.mode_route_ids(routes_raw, menu.mode_routes)
	return CatalogModel.routes_of_mode(routes_raw, by_mode, menu.routes_mode, menu.free_route_tag)


## Parcours choisi sur le globe (« Lancer ce parcours », lot SP1) : même suite que son choix dans la liste des
## parcours (écran Prêt ou retour à l'écran d'où la liste a été ouverte, `select_route` envoyé au core).
func pick_route(route_id: String) -> Dictionary:
	if menu.current_screen() != MenuModel.ROUTES or not route_names.has(route_id):
		return {}
	if not menu.focus_item(route_id) and route_tag != "":
		route_tag = ""   # parcours caché par le filtre d'étiquette de la liste : filtre levé
		set_routes(routes_raw)
	if not menu.focus_item(route_id):
		return {}
	return handle("A_LONG")


## Tri ou étiquette suivants de la liste des parcours (cycle au Click) ; le focus reste sur l'élément.
func _cycle_routes(item_id: String) -> void:
	if item_id == MenuModel.SORT_ROUTES_ID:
		route_sort = (route_sort + 1) % CatalogModel.ROUTE_SORTS.size()
	else:
		# Étiquettes de la liste affichée (revue de code E2-03) : celles d'un parcours d'un autre mode remettaient
		# le filtre à « toutes », et les étiquettes classées après elles restaient hors d'atteinte.
		var by_mode: Dictionary = CatalogModel.mode_route_ids(routes_raw, menu.mode_routes)
		var shown: Array = CatalogModel.routes_of_mode(routes_raw, by_mode, menu.routes_mode, menu.free_route_tag)
		var tags: Array = [""] + CatalogModel.route_tags(shown)
		route_tag = tags[(tags.find(route_tag) + 1) % tags.size()]
	set_routes(routes_raw)
	menu.focus_item(item_id)


## Terrain (`terrain` de `routes`, contrat 1.4) du parcours choisi, null sans parcours ou sans terrain.
func _route_terrain():
	for r in routes_raw:
		if r is Dictionary and menu.world_id != "" and str(r.get("id", "")) == menu.world_id:
			return r.get("terrain")
	return null


## Carte de détail de l'écran (lot « présentation des menus », étape 2), {} sans carte : fiche du
## parcours choisi (Prêt), du parcours ou de l'entraînement sous le focus (listes), aperçu de
## l'entraînement en création, en-tête du bilan (le bilan lui-même vient de `summary`). Fiches de
## catalog_model.gd (route_sheet, workout_sheet).
func card(st: Dictionary) -> Dictionary:
	var focus := int(st.get("focus", -1))
	var focused := str(st["items"][focus]["id"]) if focus >= 0 and focus < st["items"].size() else ""
	var screen := str(st["screen"])
	if screen == MenuModel.READY:
		if focused == MenuModel.GP_HELP_ID:   # Grand Prix (lot GPH1) : résumé du mode à la place de la fiche
			return GpHelp.sheet(GpHelp.SUMMARY)
		return _sheet(routes_raw, menu.world_id, func(r): return CatalogModel.route_sheet(r))
	if screen == MenuModel.ROUTES:
		if focused in ROUTE_HELP_TOPICS:
			return RouteHelp.sheet(ROUTE_HELP_TOPICS[focused])
		return _sheet(routes_raw, focused, func(r): return CatalogModel.route_sheet(r))
	if screen == ROUTE_HELP:
		return RouteHelp.sheet(focused.substr(5)) if focused.begins_with("help:") else {}
	if screen == GpHelp.SCREEN:
		return GpHelp.sheet(focused.substr(5)) if focused.begins_with("help:") else {}
	if screen == ROUTE_IMPORT:
		return _route_import_card(focused)
	if screen == MenuModel.WORKOUTS:
		if focused in WORKOUT_HELP_TOPICS:
			return WorkoutHelp.sheet(WORKOUT_HELP_TOPICS[focused])
		return _sheet(_workouts_raw, focused, func(w): return CatalogModel.workout_sheet(w, _ftp_w()))
	if screen == WORKOUT_HELP:
		return WorkoutHelp.sheet(focused.substr(5)) if focused.begins_with("help:") else {}
	if screen == PLANS:
		return _plan_card(focused)
	if screen == PLAN:
		return _plan_card("plan:" + _plan_shown)
	if screen in PlanBuilder.SCREENS:
		return plan_builder.sheet(PlanBuilder.names_of(_workouts_raw), PlanBuilder.plan_name(_plan_ids()))
	if screen == PowerViewModel.SCREEN:
		return power.card(focused, route_names)
	if screen == FTP_TEST:
		for t in FTP_TESTS:
			if t[0] == focused:
				return CatalogModel.ftp_test_sheet(t[0], t[1], t[2], _ftp_w())
		return {}
	if screen == PAIRING:
		return pairing.sheet(focused)
	if screen == ContentsViewModel.SCREEN:
		return contents.sheet(focused)
	if screen == DiagnosticViewModel.SCREEN:
		return diagnostic.sheet(focused)
	if screen == SauvegardeViewModel.SCREEN:
		return sauvegarde.sheet(focused)
	if screen == LisezmoiHelp.SCREEN:
		return lisezmoi.sheet(focused)
	if screen == SETTINGS_GROUP:
		return settings.sheet(focused.substr(4)) if focused.begins_with("set:") else {}
	if screen == WORKOUT_CREATE:
		var blocks: Array = builder.profile()
		return CatalogModel.workout_sheet({"id": builder.workout_id(), "name": builder.workout_name(),
			"duration_s": builder.duration_s(), "block_count": blocks.size(), "profile": blocks}).merged({"title": "Aperçu"}, true)
	if screen == MenuModel.PAUSE:
		return CatalogModel.pause_sheet(_run_t, _run_s, _power_sum / _power_n if _power_n > 0 else -1.0)
	if screen == SUMMARY:   # nom du parcours sous l'en-tête (lot N20) ; une run du Cyber-Rogue n'a pas de parcours
		return {"title": "Bilan de la séance", "name": "" if summary.get("rogue") is Dictionary else menu.world_name}
	if screen == HistoryViewModel.SESSION:   # parcours et date dans le titre de l'écran
		return {"title": "Bilan de la séance"}
	if screen in CoachViewModel.SCREENS:
		return _coach_card(screen, focused)
	if screen == LeagueViewModel.SCREEN:
		return league.sheet(_ftp_w(), focused)   # lot CH6 : palmarès au focus
	if screen == RECORDS:
		return records.sheet_segment(menu.world_id, focused.substr(4)) if focused.begins_with("seg:") else {}
	if screen == RECORD_TABLE:
		if focused.begins_with("row:"):
			return records.sheet_row(menu.world_id, _record_segment, _record_bonus, int(focused.substr(4)))
		return records.sheet_segment(menu.world_id, _record_segment)
	if screen == SETTING_EDIT and str(settings.editing.get("key", "")).begins_with(GarageViewModel.KEY_PREFIX):
		return garage.sheet(GarageViewModel.AVATAR, "")
	if screen in GarageViewModel.SCREENS:
		return garage.sheet(screen, focused)
	return {}


func _sheet(raw: Array, id: String, make: Callable) -> Dictionary:
	for r in raw:
		if r is Dictionary and id != "" and str(r.get("id", "")) == id:
			return make.call(r)
	return {}


# --- plans et test de FTP (lot O12) -----------------------------------------------------------

## Réponse `plans` du core (list_plans, start_plan, stop_plan, create_plan) ; un plan créé (lot O30)
## s'ouvre sur sa page, prêt à démarrer.
func on_plans(msg: Dictionary) -> void:
	plans = msg
	var active = msg.get("active", null)
	var created = msg.get("created", null)
	match _plan_request:
		"start":
			if active is Dictionary:
				plan_message = "Plan démarré : " + str(active.get("name", ""))
		"stop":
			if active == null:
				plan_message = "Plan arrêté"
		"create":
			if created is Dictionary:
				plan_message = "Plan créé : " + str(created.get("name", ""))
	_plan_request = ""
	_refresh_plans()
	if created is Dictionary and menu.current_screen() in PlanBuilder.SCREENS:
		for i in range(PlanBuilder.SCREENS.size()):
			if menu.current_screen() == PLANS:
				break
			menu.handle("Y_SHORT")
		_plan_shown = str(created.get("id", ""))
		_refresh_plan_screen()
		menu.push_screen(PLAN)


## Séance que lance `start` avec plan_day ({} sans plan actif ou sans séance à faire).
func plan_day_session() -> Dictionary:
	var active = plans.get("active", null)
	if not (active is Dictionary) or active.get("plan_day", null) == null:
		return {}
	for key in ["today", "late"]:
		for d in active.get(key, []):
			if d is Dictionary and not d.get("done", false) and str(d.get("workout", "")) == str(active["plan_day"]):
				var out: Dictionary = d.duplicate()
				out["late"] = key == "late"
				return out
	return {}


static func _session_detail(d: Dictionary) -> String:
	var parts: Array[String] = ["%d min" % int(round(float(d.get("duration_s", 0.0)) / 60.0))]
	if d.get("tss", null) != null:
		parts.append("TSS %d" % int(round(float(d["tss"]))))
	if d.get("late", false):
		parts.append("en retard")
	return ", ".join(parts)


## Écran « Test de FTP » : une entrée par test, durée à droite (elle suit la FTP pour la rampe),
## explication dans la carte de détail.
func _refresh_ftp_test() -> void:
	var tests: Array = []
	for t in FTP_TESTS:
		tests.append({"id": t[0], "label": t[1],
			"detail": "≈ " + CatalogModel._format_fr_duration(CatalogModel.blocks_duration(CatalogModel.ftp_test_blocks(t[0], _ftp_w())))})
	menu.set_screen_items(FTP_TEST, tests)


## Profil [durée, début, fin] d'une séance de plan : test de FTP (blocs du core) ou entraînement de la liste.
func _session_blocks(workout_id: String) -> Array:
	if workout_id.begins_with("ftp_test:"):
		return CatalogModel.ftp_test_blocks(workout_id.substr(9), _ftp_w())
	for w in _workouts_raw:
		if w is Dictionary and str(w.get("id", "")) == workout_id and w.get("profile") is Array:
			return w["profile"]
	return []


func _plan_card(id: String) -> Dictionary:
	var active = plans.get("active", null)
	if id == "today" and not plan_day_session().is_empty():
		var day := plan_day_session()
		return CatalogModel.plan_day_sheet(day, _session_blocks(str(day.get("workout", ""))))
	if id == "stop" and active is Dictionary:
		return CatalogModel.active_plan_sheet(active)
	if id.begins_with("plan:"):
		var p := _plan_entry(id.substr(5))
		return CatalogModel.plan_sheet(p, active) if not p.is_empty() else {}
	return {}


func _refresh_plans() -> void:
	var active = plans.get("active", null)
	var day := plan_day_session()
	if not day.is_empty():
		menu.set_plan_home("Séance du jour : " + str(day.get("name", "")), _session_detail(day))
	elif active is Dictionary:
		menu.set_plan_home("Plan : " + str(active.get("name", "")), _plan_progress(active))
	else:
		menu.set_plan_home("Choisir un plan")
	var items: Array = []
	if active is Dictionary:
		if not day.is_empty():
			items.append({"id": "today", "label": "Séance du jour : " + str(day.get("name", "")),
				"detail": _session_detail(day)})
		items.append({"id": "progress", "label": str(active.get("name", "")), "enabled": false,
			"detail": _plan_progress(active)})
		var nxt = active.get("next", null)
		if nxt is Dictionary:
			items.append({"id": "next", "label": "Prochaine : " + str(nxt.get("name", "")), "enabled": false,
				"detail": str(nxt.get("date", "")) + ", " + _session_detail(nxt)})
		items.append({"id": "stop", "label": "Arrêter le plan"})
	for p in plans.get("items", []):
		if not (p is Dictionary):
			continue
		var err = p.get("error", null)
		var detail := "%d semaines, %d séances" % [int(p.get("weeks", 0)), int(p.get("sessions", 0))]
		if p.get("active", false):
			detail += ", en cours"
		items.append({"id": "plan:" + str(p.get("id", "")), "label": str(p.get("name", p.get("id", ""))),
			"enabled": err == null, "detail": str(err) if err != null else detail})
	if plans.is_empty():
		items.append({"id": "none", "label": "Recherche des plans…", "enabled": false})
	elif plans.get("items", []).is_empty():
		items.append({"id": "none", "label": "Aucun plan", "enabled": false,
			"detail": "fichiers .toml dans ~/OpenRide/Plans"})
	if not plans.is_empty():
		items.append({"id": "create", "label": "Créer un plan", "detail": "jours et entraînements au choix"})
	menu.set_screen_items(PLANS, items)
	if _plan_shown != "":
		_refresh_plan_screen()


static func _plan_progress(active: Dictionary) -> String:
	return CatalogModel.active_progress(active)


func _plan_entry(plan_id: String) -> Dictionary:
	for p in plans.get("items", []):
		if p is Dictionary and str(p.get("id", "")) == plan_id:
			return p
	return {}


func _refresh_plan_screen() -> void:
	var p := _plan_entry(_plan_shown)
	var active = plans.get("active", null)
	var is_active: bool = active is Dictionary and str(active.get("id", "")) == _plan_shown
	var items: Array = [{"id": "info", "label": "%d semaines, %d séances" % [int(p.get("weeks", 0)),
		int(p.get("sessions", 0))], "enabled": false}]
	if is_active:
		items.append({"id": "info_active", "label": "En cours", "enabled": false, "detail": _plan_progress(active)})
		items.append({"id": "stop", "label": "Arrêter ce plan"})
	else:
		items.append({"id": "start", "label": "Démarrer ce plan aujourd'hui"})
	menu.set_screen_items(PLAN, items, str(p.get("name", _plan_shown)))


## Texte du bilan d'un test de FTP : nouvelle FTP, ancienne, avertissements ; "" sans test.
## Message `xp_result` (répété par le core) : gardé pour le bloc « Progression » ; renvoie le texte du bandeau
## « Niveau N ! » la première fois qu'un passage de niveau est annoncé, sinon "".
func on_xp_result(msg: Dictionary) -> String:
	if session_state != "FINISHED" or (_xp_announced and xp_result.is_empty()):
		return ""
	xp_result = msg
	_refresh_summary()
	if _xp_announced:
		return ""
	_xp_announced = true
	return str(progress_view().get("level_up", ""))


## Bloc « Progression » du bilan ({} sans `xp_result`).
func progress_view() -> Dictionary:
	var names := {}
	for it in garage.items:
		names[str(it["id"])] = {"name": it.get("name", it["id"]), "slot": it.get("slot", "")}
	return progress.view(xp_result, summary, names)


## Bilan : « Accepter » et « Garder » en tête tant qu'une FTP calculée reste à décider.
func _refresh_summary() -> void:
	var items: Array = []
	if ftp_offer.get("ftp_w", null) != null:
		items.append({"id": "accept_ftp", "label": "Accepter %d W" % int(ftp_offer["ftp_w"])})
		var prev = ftp_offer.get("previous_ftp_w", null)
		items.append({"id": "keep_ftp", "label": ("Garder %d W" % int(prev)) if prev != null else "Garder l'ancienne FTP"})
	for it in summary_model.menu_screen()["items"]:
		items.append(it)
		if it["id"] == "details" and garage.enabled and bool(progress_view().get("garage", false)):
			items.append({"id": "garage", "label": "Garage", "detail": "nouveau"})
	menu.set_screen_items(SUMMARY, items)


## Choix sur l'écran d'un plan, des plans ou du test de FTP ; renvoie l'action pour main.gd.
func _handle_plan_item(screen: String, item_id: String) -> Dictionary:
	if item_id == "today":
		var day := plan_day_session()
		menu.prepare_start("séance du jour (%s)" % str(day.get("name", "")), {"plan_day": true})
		return {}
	if item_id == "stop":
		var active = plans.get("active", null)
		var name := str(active.get("name", "")) if active is Dictionary else ""
		menu.confirm("Arrêter le plan %s ?" % name, {"action": "stop_plan"})
		return {}
	if screen == PLANS and item_id == "create":
		plan_builder.reset()
		plan_message = ""
		_refresh_plan_builder()
		menu.push_screen(PlanBuilder.SCREEN)
		return {}
	if screen == PLANS and item_id.begins_with("plan:"):
		_plan_shown = item_id.substr(5)
		_refresh_plan_screen()
		menu.push_screen(PLAN)
		return {}
	if screen == PLAN and item_id == "start":
		var active = plans.get("active", null)
		var act := {"action": "start_plan", "id": _plan_shown, "start_date": null}
		if active is Dictionary:
			menu.confirm("Remplacer le plan %s ?" % str(active.get("name", "")), act)
			return {}
		return _send_plan_request(act)
	return {}


## Choix sur un écran de « Créer un plan » (lot O30) ; renvoie `create_plan` pour main.gd.
func _handle_plan_builder(screen: String, item_id: String) -> Dictionary:
	var act: Dictionary = plan_builder.handle(screen, item_id)
	if act.has("push"):
		_refresh_plan_builder()
		menu.push_screen(str(act["push"]))
		return {}
	if act.get("back", false):
		menu.handle("Y_SHORT")
	_refresh_plan_builder()
	if act.get("action", "") == "create_plan":
		_plan_request = "create"
		plan_message = "Création du plan…"
		return act
	return {}


func _refresh_plan_builder() -> void:
	menu.set_screen_items(PlanBuilder.SCREEN, plan_builder.menu_items())
	menu.set_screen_items(PlanBuilder.DAYS_SCREEN, plan_builder.day_items())
	menu.set_screen_items(PlanBuilder.WORKOUTS_SCREEN, plan_builder.workout_items(_workouts_raw))
	menu.set_screen_items(PlanBuilder.WEEKS_SCREEN, plan_builder.week_items())


func _plan_ids() -> Array:
	var ids: Array = []
	for p in plans.get("items", []):
		if p is Dictionary:
			ids.append(str(p.get("id", "")))
	return ids


## Commande start_plan ou stop_plan (après confirmation éventuelle) : retour à la liste des plans.
func _send_plan_request(act: Dictionary) -> Dictionary:
	_plan_request = "start" if act["action"] == "start_plan" else "stop"
	plan_message = "Démarrage du plan…" if _plan_request == "start" else "Arrêt du plan…"
	if menu.current_screen() == PLAN:
		menu.handle("Y_SHORT")
	return act


func _refresh_builder() -> void:
	menu.set_screen_items(WORKOUT_CREATE, builder.menu_items())


## « Ajouter un parcours » (lot O23) : écran « Importer une trace », liste demandée au core.
func _open_route_import() -> Dictionary:
	if not _route_compiling:
		route_message = ""
		route_message_error = false
	route_import_candidates = []
	menu.set_screen_items(ROUTE_IMPORT, [{"id": "none", "label": "Recherche des traces…", "enabled": false}])
	menu.push_screen(ROUTE_IMPORT)
	return {"action": "list_route_imports"}


## Trace choisie : import_route. Une seule compilation à la fois (O23-4) : le core refuse la suivante (busy).
func _choose_route_import(item_id: String) -> Dictionary:
	var idx := int(item_id.substr(5))
	if not item_id.begins_with("file:") or idx >= route_import_candidates.size():
		return {}
	var c: Dictionary = route_import_candidates[idx]
	if not _route_compiling:
		route_message = ROUTE_COMPILING % [str(c["file"]), 0]
		route_message_error = false
	_route_compiling = true
	return {"action": "import_route", "path": c["path"]}


## Traces importables (message `route_imports` du core, réponse à list_route_imports).
func set_route_import_candidates(found: Array) -> void:
	route_import_candidates = found
	var items: Array = []
	for i in range(found.size()):
		var c: Dictionary = found[i]
		items.append({"id": "file:%d" % i, "label": str(c["file"]),
			"detail": str(c["source"]) + (", déjà importée" if c.get("imported", false) else "")})
	if items.is_empty():
		items.append({"id": "none", "label": "Aucune trace .gpx, .fit ou .tcx", "enabled": false,
			"detail": "dans Téléchargements, Bureau ou ~/OpenRide/Import"})
	menu.set_screen_items(ROUTE_IMPORT, items)


## Carte de l'écran d'import : la trace sous le focus (dossier, déjà importée) puis le mode d'emploi.
func _route_import_card(focused: String) -> Dictionary:
	var lines: Array = []
	var idx := int(focused.substr(5)) if focused.begins_with("file:") else -1
	var name := "Importer une trace"
	if idx >= 0 and idx < route_import_candidates.size():
		var c: Dictionary = route_import_candidates[idx]
		name = str(c["file"])
		lines.append("Dossier : " + str(c["source"]))
		if c.get("imported", false):
			lines.append("Déjà dans ~/OpenRide/GPX/ : la choisir de nouveau la recompile si besoin, sans copie.")
	lines.append_array(ROUTE_IMPORT_CARD)
	return {"title": "Ajouter un parcours", "name": name, "lines": lines}


## Avancement de l'import (`route_import_status`, lot O23) ; vrai quand le parcours vient d'être prêt
## (main.gd redemande alors la liste des parcours). Retour à la liste, focus sur le parcours à son arrivée.
func on_route_import_status(msg: Dictionary) -> bool:
	var rid := int(msg.get("request_cmd_id", -1))
	var file := str(msg.get("file", ""))
	match str(msg.get("state", "")):
		"compiling":
			if rid == _route_import_done:
				return false
			_route_compiling = true
			route_message = ROUTE_COMPILING % [file, int(msg.get("elapsed_s", 0))]
			route_message_error = false
		"done":
			if rid == _route_import_done:
				return false
			_route_import_done = rid
			_route_compiling = false
			var name := str(msg.get("name", msg.get("route_id", file)))
			route_message = ("Parcours ajouté : " if msg.get("created", true) else "Parcours déjà présent : ") + name
			route_message_error = false
			_focus_route = str(msg.get("route_id", ""))
			if menu.current_screen() == ROUTE_IMPORT:
				menu.handle("Y_SHORT")
			return true
		"failed":
			if rid == _route_import_done:
				return false
			_route_import_done = rid
			_route_compiling = false
			route_message = "Échec : " + str(msg.get("message", file))
			route_message_error = true
	return false


## Réponse `workout_saved` du core {request_cmd_id, workout_id, name, created} (`created` faux : fichier
## identique déjà présent) ; vrai si c'est une nouvelle réponse (main.gd redemande alors la liste).
func on_workout_saved(msg: Dictionary) -> bool:
	var rid := int(msg.get("request_cmd_id", -1))
	if rid >= 0 and rid == _last_saved_cmd_id:
		return false
	_last_saved_cmd_id = rid
	var name := str(msg.get("name", msg.get("workout_id", "")))
	var text := "Créé : " + name
	if not msg.get("created", true):
		text += " (déjà présent)"
	workout_added(str(msg.get("workout_id", "")), text)
	return true


## Entraînement écrit dans le dossier (créé ou importé) : retour à la liste, focus dessus quand la
## nouvelle liste arrive.
func workout_added(workout_id: String, message: String) -> void:
	for i in range(4):
		if menu.current_screen() in [MenuModel.WORKOUTS, MenuModel.HOME]:
			break
		menu.handle("Y_SHORT")
	workout_message = message
	_focus_workout = workout_id


func workout_failed(message: String) -> void:
	workout_message = message


## Liste indisponible (trois demandes sans réponse) : un élément désactivé qui le dit ; pour le conseil,
## la ligne d'état en rouge.
func list_failed(list_name: String) -> void:
	if list_name == "coach":
		coach.message = "Échec : conseil sans réponse du core"
		_refresh_coach()
		return
	if list_name == "league":   # lot TI2 : league_status renvoyé 3 fois sans réponse
		league.message = "Échec : ligue d'hiver sans réponse du core"
		_refresh_league()
		return
	if list_name == "route_imports":
		menu.set_screen_items(ROUTE_IMPORT, [{"id": "none", "label": "Traces à importer indisponibles",
			"enabled": false, "detail": "core sans réponse"}])
		return
	if list_name in ["routes", "workouts"]:
		_lists_unavailable[list_name] = true
		if _now_s >= 0.0:   # horloge connue (main.gd) : nouvelle demande dans LIST_RETRY_S secondes
			_list_retry_at = _now_s + LIST_RETRY_S
	var screen := MenuModel.ROUTES if list_name == "routes" else MenuModel.WORKOUTS
	var label := "Liste des parcours indisponible" if list_name == "routes" else "Liste des entraînements indisponible"
	menu.set_items(screen, [{"id": "unavailable", "label": label, "enabled": false, "detail": "core sans réponse"}])


## Événement du Click ou du clavier (PLUS_SHORT…) ; renvoie l'action à exécuter ({} sinon).
## Bilan protégé (retours du 28 novembre, Cyber-Rogue) : « Terminer et enregistrer » validé par A maintenu, le
## Click renvoie parfois un second A maintenu 0,8 s plus tard (bouton encore tenu, ou appui répété faute de
## réponse visible) ; il tombait sur le bilan à peine ouvert et validait « Menu principal » : bilan jamais vu,
## séance pourtant enregistrée. Les appuis de validation arrivés moins de SUMMARY_GUARD_S après cette commande
## sont ignorés sur le bilan. `now_ms` : horloge en millisecondes (remplaçable par les essais).
const SUMMARY_GUARD_S := 1.5   # le second appui est arrivé 0,79 s après la commande (journal du 28/11)
const SUMMARY_GUARD_EVENTS := ["A_LONG", "A_SHORT", "Y_SHORT", "Y_LONG", "Z_SHORT", "Z_LONG"]
var now_ms: Callable = func() -> int: return Time.get_ticks_msec()
var _end_sent_ms := -1


func handle(event: String) -> Dictionary:
	if menu.current_screen() == SUMMARY and event in SUMMARY_GUARD_EVENTS and _end_sent_ms >= 0 \
			and int(now_ms.call()) - _end_sent_ms < int(SUMMARY_GUARD_S * 1000.0):
		# appui de la fin de séance qui déborde sur le bilan ; la ligne dit au banc des menus que son geste,
		# arrivé trop tôt (clic de souris direct), est à rejouer après la garde (fil du 3 décembre)
		print("Bilan : appui %s ignoré (garde de %.1f s après la fin de séance)" % [event, SUMMARY_GUARD_S])
		return {}
	var act := _handle_event(event)
	if act.get("action", "") == "end_session":   # enregistrée : le bilan suit ; abandon : l'accueil, sans garde
		_end_sent_ms = int(now_ms.call()) if bool(act.get("save", true)) else -1
	if menu.routes_mode != _routes_mode_shown and not routes_raw.is_empty():
		set_routes(routes_raw)   # liste d'un mode, ou liste générale (lot GP13)
	var pick := menu.take_pending_route()
	if pick != "":   # parcours du mode, ou retour au parcours libre (lot GP13) : envoyé au core
		var route_act := {"action": "select_route", "route_id": pick}
		act = route_act if act.is_empty() else {"action": "sequence", "list": [act, route_act]}
	act = _restore_route_after_run(act)
	if menu.mode in MenuModel.SETTINGS_MODES or menu.mode == "league":
		_refresh_mode_ready()   # parcours choisi, réglage modifié : longueur de course et rangées à jour
	_note_launch_of(act)
	return act


## Run Cyber-Rogue préparée puis quittée pour un autre mode (revue de code E2-02) : le core a retiré son parcours
## en composant la run, le menu lui renvoie le sien ; sans cela la séance partait sans parcours côté core.
func _restore_route_after_run(act: Dictionary) -> Dictionary:
	if not _run_prepared:
		return act
	var parts: Array = [act] if act.get("action", "") != "sequence" else act.get("list", [])
	for a in parts:
		if a is Dictionary and str(a.get("action", "")) in ["select_route", "start_run"]:
			_run_prepared = str(a["action"]) == "start_run"
			return act
	if menu.mode == "rogue" or menu.current_screen() in [RogueMenuModel.SCREEN, RogueMenuModel.LOADING, MenuModel.CONFIRM]:
		return act   # la run est encore celle que le joueur prépare
	if menu.world_id == "" or menu.world_id.begins_with(OW_PREFIX):
		return act
	_run_prepared = false
	var route_act := {"action": "select_route", "route_id": menu.world_id}
	if act.is_empty():
		return route_act
	return {"action": "sequence", "list": parts + [route_act]}


## Lancement envoyé par le menu (seul ou dans une séquence) : retenu pour « Rejouer ». Le « Démarrer » du
## Cyber-Rogue suit son `start_run` : la run reste le lancement à rejouer.
func _note_launch_of(act: Dictionary) -> void:
	for a in ([act] if act.get("action", "") != "sequence" else act.get("list", [])):
		match str(a.get("action", "")) if a is Dictionary else "":
			"start_run":
				last_launch = "start_run"
			"start":
				if menu.mode != "rogue":
					last_launch = "start"


## Lancement fait hors de ce menu (monde ouvert : menu du globe, main.gd).
func note_launch(command: String) -> void:
	last_launch = command


func _handle_event(event: String) -> Dictionary:
	if not is_visible():
		return {}
	ready_message = ""
	if menu.current_screen() == MenuModel.HOME:
		interrupted_message = ""   # résultat de recover_session : affiché jusqu'à l'appui suivant
	if not settings.editing.is_empty():
		if menu.current_screen() in [SETTING_EDIT, MenuModel.PAUSE, SETTINGS_GROUP, WORKOUT_CREATE, MenuModel.READY] \
				or menu.current_screen() in CoachViewModel.SCREENS:
			return _handle_edit(event)
		settings.cancel()   # menu quitté pendant un réglage (séance lancée, perte du core…)
	if menu.current_screen() == ProfilesViewModel.NAME:
		return _handle_name(event)
	if menu.current_screen() == RECORD_TABLE and event == "A_SHORT":   # A court : bascule de table (T10)
		_handle_records(RECORD_TABLE, "toggle")
		return {}
	var act: Dictionary = menu.handle(event)["action"]
	if act.get("action", "") == "item" and act.get("screen", "") == CONNECT:
		match str(act["id"]):
			"continue":
				_leave_connect()
			"pairing":
				return _open_pairing()
			"quit":
				menu.confirm("Quitter OpenRide ?", {"action": "quit"})
		return {}
	match act.get("action", ""):
		"power_accept":   # FTP proposée confirmée dans « Ma puissance » (lot PP3) : réglage du joueur, comme partout
			_power_pending = true
			power.message = "Enregistrement…"
			_refresh_power()
			return {"action": "set_setting", "key": "rider.ftp_w", "value": int(act.get("value", 0))}
		"reset_profile_stats":   # confirmation acceptée (lot RZ1)
			profiles.message = "Sauvegarde puis remise à zéro…"
			profiles.done_message = "Statistiques remises à zéro (sauvegarde faite)"
			_refresh_profiles()
			return act
		"restore_profile_backup":   # confirmation acceptée (lot SV1)
			profiles.message = "Copie du profil actuel puis restauration…"
			profiles.done_message = "Sauvegarde restaurée (profil d'avant copié)"
			profiles.restoring = true
			_refresh_profiles()
			return act
		"undo_profile_reset":   # lot RZ1
			profiles.message = "Annulation de la remise à zéro…"
			profiles.done_message = "Statistiques d'avant remises en place"
			_refresh_profiles()
			return act
		"clear_trial_profile":   # confirmation acceptée (lot O33)
			profiles.message = "Vidage du profil d'essai…"
			profiles.done_message = "Profil d'essai vidé"
			_refresh_profiles()
			return act
		"start_run":   # confirmation du premier lancement acceptée (lot R13) : l'avertissement n'est plus redemandé
			rogue.mark_warned()
			return _launch_rogue(act)
		"buy_life":   # achat d'une vie confirmé (lot R21) : réponse `progression`
			rogue.message = "Achat d'une vie…"
			_refresh_rogue()
			return act
		"start_plan", "stop_plan":
			return _send_plan_request(act)
		"accept_ftp":
			_ftp_pending = true
			summary_message = "Enregistrement de la FTP…"
			return act
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.HOME and str(act["id"]) == "rogue":
		_refresh_rogue()
		menu.push_screen(RogueMenuModel.SCREEN)
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.HOME and str(act["id"]) == "wtf":
		_refresh_wtf()
		menu.push_screen(WtfRulesModel.SCREEN)
		return {"action": "list_wtf_rules"}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.HOME and str(act["id"]) in ["survivor", "race"]:
		ready_message = ""
		menu.prepare_settings_mode(str(act["id"]))   # Course (lot CR1) : même écran Prêt, réglages `race.*`
		_refresh_mode_ready()
		return {"action": "select_workout", "workout_id": null}   # SIM seulement : le core refuse un entraînement ERG
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.HOME and str(act["id"]) == "track":
		ready_message = ""
		menu.prepare_track()   # Vélodrome à l'accueil (lot GP13) : session libre sur la piste
		return {"action": "select_workout", "workout_id": null}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.HOME and str(act["id"]) == "grandprix":
		ready_message = ""
		menu.prepare_settings_mode("grandprix")
		_refresh_mode_ready()
		# SIM seulement (le core refuse un entraînement ERG) ; objets demandés pour la ligne « Objets »
		return {"action": "sequence", "list": [{"action": "select_workout", "workout_id": null},
			{"action": "list_mode_options", "mode": GpItemsMenuModel.MODE}]}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.READY and str(act["id"]) == MenuModel.GP_ITEMS_ID:
		_refresh_gp_items()
		menu.push_screen(GpItemsMenuModel.SCREEN)
		return {"action": "list_mode_options", "mode": GpItemsMenuModel.MODE}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.READY and str(act["id"]) == MenuModel.GP_HELP_ID:
		menu.push_screen(GpHelp.SCREEN)
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == GpHelp.SCREEN:
		return {}   # un sujet d'aide ne fait rien : son explication est dans la carte
	if act.get("action", "") == "item" and act.get("screen", "") == GpItemsMenuModel.SCREEN:
		var gp_act: Dictionary = gp_items.handle(str(act["id"]))
		_refresh_gp_items()
		return gp_act
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.READY and str(act["id"]) == MenuModel.INTENSITY_ID:
		return _cycle_intensity()
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.READY and str(act["id"]).begins_with("set:"):
		if settings.begin(str(act["id"]).substr(4)):
			_refresh_edit()
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.READY and str(act["id"]) == "wtf_rules":
		_refresh_wtf()
		menu.push_screen(WtfRulesModel.SCREEN)
		return {"action": "list_wtf_rules"}
	if act.get("action", "") == "item" and act.get("screen", "") == WtfRulesModel.SCREEN:
		return _handle_wtf(str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") == RogueMenuModel.SCREEN:
		return _handle_rogue(str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.READY and str(act["id"]) == "rogue_change":
		_refresh_rogue()
		menu.open_screen(RogueMenuModel.SCREEN)
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") in ProfilesViewModel.SCREENS:
		return _handle_profiles(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") == INTERRUPTED:
		return _handle_interrupted(str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.HOME:
		if str(act["id"]) == "interrupted":
			interrupted_message = ""
			_refresh_interrupted()
			menu.push_screen(INTERRUPTED)
			return {}
		if str(act["id"]) == "profile":
			profiles.message = ""
			_refresh_profiles()
			menu.push_screen(ProfilesViewModel.SCREEN)
			return {"action": "list_profiles"}
		if str(act["id"]) == "garage":
			garage.message = ""
			_refresh_garage()
			menu.push_screen(GarageViewModel.SCREEN)
			return {"action": "list_garage"}
		if str(act["id"]) == "ftp":
			menu.push_screen(FTP_TEST)
			return {}
		if str(act["id"]) in ["history", "week"]:   # « Semaine : … » (lot OS1) ouvre aussi l'Historique
			history.begin()
			_refresh_history()
			menu.push_screen(HistoryViewModel.SCREEN)
			return {"action": "list_history"}
		if str(act["id"]) == "collection":
			collection.begin()
			_refresh_collection()
			menu.push_screen(CollectionViewModel.SCREEN)
			return {"action": "list_collection"}
		if str(act["id"]) == "league":   # classement relu à chaque ouverture (une manche vient peut-être de finir)
			league.message = ""
			_refresh_league()
			menu.push_screen(LeagueViewModel.SCREEN)
			return {"action": "league_status"}
		if str(act["id"]) == "coach":   # conseil recalculé à chaque ouverture (une séance vient peut-être de finir)
			var request: Dictionary = coach.request()
			_refresh_coach()
			menu.push_screen(CoachViewModel.SCREEN)
			return request
		if not plan_day_session().is_empty():
			return _handle_plan_item(PLANS, "today")
		plan_message = ""
		menu.push_screen(PLANS)
		return {"action": "list_plans"}
	if act.get("action", "") == "item" and act.get("screen", "") in GarageViewModel.SCREENS:
		return _handle_garage(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in PowerViewModel.SCREENS:
		return _handle_power(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in HistoryViewModel.SCREENS:
		return _handle_history(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in CollectionViewModel.SCREENS:
		return _handle_collection(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in CoachViewModel.SCREENS:
		return _handle_coach(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in LeagueViewModel.SCREENS:
		return _handle_league(str(act["id"]), str(act["screen"]))
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.ROUTES:
		if str(act["id"]) == MenuModel.ADD_ROUTE_ID:
			return _open_route_import()
		if str(act["id"]) == MenuModel.GLOBE_ROUTES_ID:
			return {"action": "open_globe"}
		if str(act["id"]) in ROUTE_HELP_TOPICS:
			menu.push_screen(ROUTE_HELP)
			menu.focus_item("help:" + str(ROUTE_HELP_TOPICS[act["id"]]))
			return {}
		_cycle_routes(str(act["id"]))
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == ROUTE_HELP:
		return {}   # un sujet d'aide ne fait rien : son explication est dans la carte
	if act.get("action", "") == "item" and act.get("screen", "") == ROUTE_IMPORT:
		return _choose_route_import(str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in [PLANS, PLAN]:
		return _handle_plan_item(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") in PlanBuilder.SCREENS:
		return _handle_plan_builder(str(act["screen"]), str(act["id"]))
	if act.get("action", "") == "item" and act.get("screen", "") == FTP_TEST:
		for t in FTP_TESTS:
			if t[0] == str(act["id"]):
				menu.prepare_start(t[3], {"ftp_test": t[0]})
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.SETTINGS:
		var item_id := str(act["id"])
		if item_id == "devices":
			return _open_pairing()
		if item_id == "contents":
			_refresh_contents()
			menu.push_screen(ContentsViewModel.SCREEN)
			return {"action": "list_contents"}
		if item_id == "diagnostic":
			_refresh_diagnostic()
			menu.push_screen(DiagnosticViewModel.SCREEN)
			return {}
		if item_id == "sauvegarde":
			_refresh_sauvegarde()
			menu.push_screen(SauvegardeViewModel.SCREEN)
			return {}
		if item_id.begins_with("group:"):
			settings_group = item_id.substr(6)
			_refresh_settings()
			menu.push_screen(SETTINGS_GROUP)
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == SauvegardeViewModel.SCREEN:
		var choice: Dictionary = sauvegarde.handle(str(act["id"]))
		_refresh_sauvegarde()
		if choice.get("open", "") == SauvegardeViewModel.HELP:
			lisezmoi.reload()
			menu.set_screen_items(LisezmoiHelp.SCREEN, lisezmoi.items())
			menu.push_screen(LisezmoiHelp.SCREEN)
			return {}
		return choice
	if act.get("action", "") == "item" and act.get("screen", "") == DiagnosticViewModel.SCREEN:
		var choice: Dictionary = diagnostic.handle(str(act["id"]))
		_refresh_diagnostic()
		if not choice.is_empty():
			choice["engine_version"] = engine_version
		return choice
	if act.get("action", "") == "item" and act.get("screen", "") == ContentsViewModel.SCREEN:
		var choice: Dictionary = contents.handle(str(act["id"]))
		_refresh_contents()
		if choice.has("confirm"):
			menu.confirm(str(choice["confirm"]), choice["action"])
			return {}
		return choice
	if act.get("action", "") == "item" and act.get("screen", "") == SETTINGS_GROUP:
		var item_id := str(act["id"])
		if item_id.begins_with("set:") and settings.begin(item_id.substr(4)):
			_refresh_edit()
		if item_id == SettingsViewModel.RELAUNCH:
			return {"action": "relaunch"}   # lot O26 : décor vivant ou relief changés
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.WORKOUTS:
		workout_message = ""
		if str(act["id"]) == MenuModel.CREATE_WORKOUT_ID:
			_refresh_builder()
			menu.push_screen(WORKOUT_CREATE)
			return {}
		if str(act["id"]) == MenuModel.HELP_WORKOUT_ID:
			menu.push_screen(WORKOUT_HELP)
			return {}
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == WORKOUT_HELP:
		return {}   # un sujet d'aide ne fait rien : son explication est dans la carte
	if act.get("action", "") == "item" and act.get("screen", "") == WORKOUT_CREATE:
		var item_id := str(act["id"])
		if item_id == "save":
			return {"action": "create_workout", "args": builder.args()}
		if item_id.begins_with("param:"):
			settings.begin_with(builder.edit_item(item_id.substr(6)))
			_refresh_edit()
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") in [MenuModel.READY, RECORDS, RECORD_TABLE]:
		_handle_records(str(act["screen"]), str(act["id"]))
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == MenuModel.PAUSE:
		var key: String = SettingsViewModel.PAUSE_PREFIX + str(act["id"])
		settings.begin_pause(key, _pause_value(key))
		_refresh_pause_rows()
		return {}
	if act.get("action", "") == "item" and act.get("screen", "") == PAIRING:
		act = pairing.handle(str(act["id"]))
		match act.get("action", ""):
			"back":
				menu.handle("Y_SHORT")
				act = {}
			"confirm_pair":
				menu.confirm(str(act["title"]), {"action": "pair_devices", "args": act["args"]})
				act = {}
			"confirm_sim":   # lot NI4 : session simulée rangée dans Appareils
				menu.confirm(str(act["title"]), act["then"])
				act = {}
		_refresh_pairing()
		return act
	if act.get("action", "") == "item" and act.get("screen", "") == SUMMARY:
		match str(act["id"]):
			"accept_ftp":
				_ftp_pending = true
				summary_message = "Enregistrement de la FTP…"
				return {"action": "accept_ftp", "force": false}
			"keep_ftp":
				var prev = ftp_offer.get("previous_ftp_w", null)
				summary_message = ("FTP gardée : %d W" % int(prev)) if prev != null else "FTP gardée"
				ftp_offer = {}
				_refresh_summary()
				return {}
		if str(act["id"]) == "garage":
			garage.message = ""
			_refresh_garage()
			menu.push_screen(GarageViewModel.SCREEN)
			return {"action": "list_garage"}
		var item_id := str(act["id"])
		if item_id == "replay" and last_launch in ["start_run", "start_open_world"]:
			menu.reset()   # l'accueil derrière l'écran de départ du mode, comme pour un lancement depuis l'accueil
			_leave_summary()
			if last_launch == "start_run":   # écran de départ du Cyber-Rogue, mêmes choix ; « Lancer » refait la run
				_refresh_rogue()
				menu.push_screen(RogueMenuModel.SCREEN)
				return _reload_world()
			# route du monde ouvert générée à la volée : pas de select_route, le globe en relance une
			return {"action": "sequence", "list": [{"action": "list"}, {"action": "open_world_menu"}]}
		act = summary_model.handle_action(item_id, menu)
		match act.get("action", ""):
			"new_session":
				_leave_summary()
				if item_id == "replay":
					return _reload_world()
				# « Menu principal » : même accueil après tous les modes, sans entraînement gardé par le core
				# (sinon un parcours choisi ensuite partirait en ERG sous un écran « session libre »).
				return {"action": "sequence", "list": [{"action": "select_workout", "workout_id": null},
					_reload_world()]}
			"details":
				show_details = not show_details
				return {}
	return act


## Fin de séance quittée (Rejouer ou Menu principal) : bilan, expérience et FTP proposée oubliés.
func _leave_summary() -> void:
	show_details = false
	xp_result = {}
	_xp_announced = true   # les copies du bilan encore envoyées par le core ne rouvrent rien
	summary = {}
	ftp_offer = {}
	summary_message = ""
	_refresh_summary()


## Le core reste en FINISHED jusqu'au prochain select_route : listes redemandées, monde choisi rechargé.
func _reload_world() -> Dictionary:
	if menu.world_id != "" and not menu.world_id.begins_with(OW_PREFIX):
		return {"action": "list", "route_id": menu.world_id}
	return {"action": "list"}


# --- Écran Prêt des modes à réglages : Dernier survivant (lot DS7), Grand Prix des objets (lot GP9) ---------

## Écran Prêt du mode en cours (MenuModel.SETTINGS_MODES) : réglages du mode modifiés en place (set_setting,
## repris à la séance suivante), puis « Lancer » avec la longueur de course, désactivé sur un parcours trop
## court (le core le refuse aussi : `bad_args`) ; rien hors de ces modes.
func _refresh_mode_ready() -> void:
	var route := _route_entry(menu.world_id)
	if menu.mode == "survivor":
		menu.set_mode_ready(_mode_rows(SURVIVOR_KEYS, SURVIVOR_PREFIX),
			survivor_launch(int(settings.item("survivor.opponents").get("value", 4)),
			int(settings.item("survivor.spacing_km").get("value", 2)), route))
	elif menu.mode == "grandprix":
		menu.set_mode_ready(_mode_rows(GRANDPRIX_KEYS, GP_PREFIX),
			grandprix_launch(int(settings.item("grandprix.laps").get("value", 3)), route), gp_items.ready_label())
	elif menu.mode == "race":
		menu.set_mode_ready(_mode_rows(race_keys(route), RACE_PREFIX),
			race_launch(int(settings.item("race.laps").get("value", 3)), route))
	elif menu.mode == "league":
		menu.set_league_ready(league.ready(route, menu.route_mode_of(str(route.get("id", "")))))


## Rangées des réglages `keys` (absents du message `settings` : sautés), libellés sans le préfixe du mode.
func _mode_rows(keys: Array, prefix: String) -> Array:
	var rows: Array = []
	for key in keys:
		var it: Dictionary = settings.item(key)
		if it.is_empty():
			continue
		var editing: Dictionary = settings.editing if str(settings.editing.get("key", "")) == key else {}
		var row: Dictionary = SettingsViewModel.row("set:" + key, it, editing)
		row["label"] = mode_label(str(row["label"]), prefix)
		rows.append(row)
	return rows


## Ligne d'état de l'écran Prêt du mode : pourquoi « Lancer » est grisé et quoi changer, sinon l'aide des touches
## quand le focus est sur une ligne de réglage.
func _mode_status(st: Dictionary) -> void:
	var advice := str(menu.mode_launch.get("advice", ""))
	var items: Array = st.get("items", [])
	var focus := int(st.get("focus", -1))
	var on_setting := focus >= 0 and focus < items.size() and str(items[focus].get("id", "")).begins_with("set:")
	if advice != "":
		st["status"] = advice + ("\n" + MODE_EDIT_HELP if on_setting and settings.editing.is_empty() else "")
		st["status_error"] = true
	elif on_setting and settings.editing.is_empty():
		st["status"] = MODE_EDIT_HELP


## Libellé d'un réglage sur l'écran du mode : « Survivant : adversaires » devient « Adversaires ».
static func survivor_label(label: String) -> String:
	return mode_label(label, SURVIVOR_PREFIX)


## Libellé sans le préfixe du mode, majuscule en tête : « Grand Prix : chaos » devient « Chaos ».
static func mode_label(label: String, prefix: String) -> String:
	var short := label.trim_prefix(prefix)
	return short.left(1).to_upper() + short.substr(1) if short != "" else label


# --- effort des bots en watts sur l'écran Prêt (lot GP-niv) et cote Elo (lot BOT-elo) ----------------------

const PREVIEW_KEYS := ["bots.objective", "bots.elo", "rider.ftp_w", "survivor.opponents",
	"survivor.spacing_km", "grandprix.opponents", "grandprix.laps",
	"race.opponents", "race.laps"]   # race.* : Course (lot CR1), la durée suit les tours et le plateau


## Arguments de `bots_preview` pour l'écran Prêt affiché (Dernier survivant, Grand Prix, épreuve du vélodrome,
## et, lot R1, session libre, ERG et mode WTF avec un peloton) ; {} ailleurs (pas de ligne « Intensité du jour »).
func bots_preview_args() -> Dictionary:
	if not is_visible() or menu.current_screen() != MenuModel.READY:
		return {}
	if menu.mode in MenuModel.SETTINGS_MODES:
		return menu._start_args()
	if menu.is_track():
		return menu._start_args()
	if menu.mode in ["free", "erg", "wtf"] and menu.peloton_size() > 0:   # peloton : bots calibrés sur l'effort
		return {"mode": "wtf" if menu.mode == "wtf" else "ride"}
	return {}


## Demande `bots_preview` à envoyer (main.gd), {} si rien n'a changé depuis la dernière : mode, parcours et
## réglages de la course. Remet aussi le texte connu quand l'écran l'a perdu (nouvel écran Prêt, même course), et
## tient à jour la ligne « Intensité du jour » (lot R1).
func wanted_bots_preview() -> Dictionary:
	var args := bots_preview_args()
	_sync_intensity(not args.is_empty())
	if args.is_empty():
		return {}
	var vals: Array = []
	for k in PREVIEW_KEYS:
		vals.append(settings.item(k).get("value", null))
	var key := JSON.stringify([args, menu.world_id, vals])
	if key == _preview_key:
		if menu.bots_info.is_empty() and not _preview_row.is_empty():
			menu.bots_info = _preview_row
			menu.refresh()
		return {}
	_preview_key = key
	_preview_row = {}
	return args


## Réponse `bots_preview` du core : watts de la ligne « Intensité du jour » ; sans watts (parcours pas encore
## chargé par le core), une seule nouvelle demande pour cette course.
func on_bots_preview(msg: Dictionary) -> void:
	_preview_row = bots_info_row(msg)
	_preview_objective = str(msg.get("objective", ""))
	if _preview_row.is_empty() and _preview_retried != _preview_key:
		_preview_retried = _preview_key
		_preview_key = ""   # redemandé au prochain rafraîchissement
	if bots_preview_args().is_empty():
		return
	_sync_intensity(true)
	if _preview_row.is_empty():
		return   # sans watts : les watts déjà affichés restent
	menu.bots_info = _preview_row
	menu.refresh()


## Watts de la ligne « Intensité du jour » : {watts « ≈ 225 W », cote « 1540 » ("" sans cote), duration « ≈ 9 min »
## ("" sans durée)} (règle du 14/11 : des watts, pas des %) ; cote et durée vont dans la ligne d'état ; {} sans watts.
static func bots_info_row(msg: Dictionary) -> Dictionary:
	if msg.get("power_w") == null:
		return {}
	return {"watts": "≈ %d W" % int(msg["power_w"]),
		"cote": ("%d" % int(msg["elo"].get("rating", 1500))) if msg.get("elo") is Dictionary else "",
		"duration": ("≈ " + duration_text(float(msg["duration_s"]))) if msg.get("duration_s") != null else "",
		"hold": hold_text(msg), "mine": ("environ " + duration_text(float(msg["my_time_s"])))
			if msg.get("my_time_s") != null else ""}


## Lot PP6b (contrat 1.37) : durée que tu tiens à l'allure des bots, en mots (« environ 12 min », « jusqu'au
## bout » quand elle dépasse la durée estimée) ; "" sans le champ (core plus ancien).
static func hold_text(msg: Dictionary) -> String:
	if msg.get("hold_s") == null:
		return ""
	var hold := float(msg["hold_s"])
	if msg.get("duration_s") != null and hold >= float(msg["duration_s"]):
		return "jusqu'au bout"
	return ("environ %d s" % int(round(hold))) if hold < 60.0 else "environ " + duration_text(hold)


# --- intensité du jour (lot R1) : la dose en mots, réglage commun `bots.objective` ---------------------------

## Mots de l'intensité du jour (`bot_effort.OBJECTIVES`) : trois mots au choix sur l'écran Prêt ; récupération et
## seuil restent dans « Réglages › Bots » et s'affichent tels quels.
const INTENSITY_WORDS := {"recovery": "récupération", "endurance": "facile", "tempo": "moyen",
	"threshold": "seuil", "max": "dur"}
const INTENSITY_ORDER := ["recovery", "endurance", "tempo", "threshold", "max"]
const INTENSITY_CYCLE := ["endurance", "tempo", "max"]
const INTENSITY_HELP := "Intensité du jour : A pour facile, moyen ou dur. Les bots roulent à ces watts ; la course reste serrée."


## Ligne d'état sur « Intensité du jour » : l'aide, puis la durée estimée de la course et ta cote quand le core
## les a données (« Course estimée à ≈ 9 min. Ta cote : 1540. ») ; avec la courbe (lot PP6b, contrat 1.37), la
## durée que tu tiens à l'allure des bots et ton temps à fond, en une ligne qui tient sur l'écran (« Course ≈ 13 min :
## allure tenue jusqu'au bout, toi à fond ≈ 11 min. Cote : 1500. »).
func intensity_help() -> String:
	var parts: Array = []
	var d := str(menu.bots_info.get("duration", ""))
	var c := str(menu.bots_info.get("cote", ""))
	var h := str(menu.bots_info.get("hold", ""))
	var m := str(menu.bots_info.get("mine", ""))
	if d != "" and (h != "" or m != ""):   # lot PP6b : une ligne courte, la cote reste visible
		var bits: Array = []
		if h != "":
			bits.append("allure tenue " + h)
		if m != "":
			bits.append("toi à fond " + m.replace("environ ", "≈ "))
		parts.append("Course " + d + " : " + ", ".join(bits) + ".")
	elif d != "":
		parts.append("Course estimée à " + d + ".")
	if c != "":
		parts.append(("Cote : " if h != "" or m != "" else "Ta cote : ") + c + ".")
	return INTENSITY_HELP + ("" if parts.is_empty() else "\n" + " ".join(parts))


## Objectif suivant au cycle facile → moyen → dur → facile ; depuis récupération ou seuil, le mot suivant au-dessus.
static func next_intensity(objective: String) -> String:
	var at := INTENSITY_ORDER.find(objective)
	for o in INTENSITY_CYCLE:
		if INTENSITY_ORDER.find(o) > at:
			return o
	return INTENSITY_CYCLE[0]


## Objectif des bots de l'écran Prêt : épreuve du vélodrome (réponse du core), course conseillée, sinon réglage commun.
func _current_objective() -> String:
	if menu.is_track():
		return _preview_objective
	if menu.coach_objective != "":
		return menu.coach_objective
	return str(settings.item("bots.objective").get("value", "tempo"))


## Ligne « Intensité du jour » tenue à jour (mot, grisée au vélodrome) ; les watts d'une autre dose s'effacent
## jusqu'à la réponse `bots_preview` suivante.
func _sync_intensity(shown: bool) -> void:
	var obj := _current_objective() if shown else ""
	var word := str(INTENSITY_WORDS.get(obj, ""))
	var fixed := shown and menu.is_track()
	if word == menu.intensity_word and fixed == menu.intensity_fixed:
		return
	if menu.intensity_word != "" and word != "" and not fixed:
		menu.bots_info = {}
	menu.intensity_word = word
	menu.intensity_fixed = fixed
	menu.refresh()


## A sur « Intensité du jour » : dose suivante, gardée dans le réglage commun (`set_setting bots.objective`) ; pour la
## course conseillée, seulement pour cette course (`start.objective`).
func _cycle_intensity() -> Dictionary:
	var next := next_intensity(_current_objective())
	if menu.coach_objective != "":
		menu.coach_objective = next
		_sync_intensity(true)
		return {}
	var it := settings.item("bots.objective")
	if it.is_empty():
		return {}
	it["value"] = next   # affiché tout de suite, le core confirme ensuite
	_sync_intensity(true)
	return {"action": "set_setting", "key": "bots.objective", "value": next}


## « 9 min », « 1 h 05 » (durée estimée de la course).
static func duration_text(seconds: float) -> String:
	var m := int(round(seconds / 60.0))
	if m < 60:
		return "%d min" % maxi(m, 1)
	return "%d h %02d" % [m / 60, m % 60]


## Ligne « Lancer » du Grand Prix : {enabled, detail, advice}. Tours et longueur de la course ; désactivé sur un
## parcours en ligne (lot GPL1 : le Grand Prix se court sur une boucle, le core refuse aussi le départ, `bad_args`).
static func grandprix_launch(laps: int, route: Dictionary) -> Dictionary:
	var length = route.get("length_m", null)
	if route.is_empty() or length == null:
		return {"enabled": true, "detail": "", "advice": ""}
	if str(route.get("route_type", "")) != "loop":
		return {"enabled": false, "detail": "parcours en ligne",
			"advice": "Lancer grisé : le Grand Prix se court sur une boucle.\nChoisis un parcours du Grand Prix."}
	return {"enabled": true, "detail": "%d tour%s, %s" % [laps, "s" if laps > 1 else "",
		CatalogModel._format_fr_km(laps * float(length))], "advice": ""}


## Réglages de l'écran Prêt de la Course (lot CR1) : tours sur une boucle ; en ligne, la course va jusqu'à l'arrivée.
static func race_keys(route: Dictionary) -> Array:
	var line := not route.is_empty() and str(route.get("route_type", "")) != "loop"
	return ["race.opponents"] + ([] if line else ["race.laps"])   # force des bots : ligne « Intensité » seule (R1, NI3)


## Ligne « Lancer » de la Course (lot CR1) : {enabled, detail, advice}. Boucle : tours et longueur ; en ligne :
## jusqu'à l'arrivée du parcours ; désactivé sous GP_MIN_COURSE_M (le core refuse aussi, `bad_args`).
static func race_launch(laps: int, route: Dictionary) -> Dictionary:
	var length = route.get("length_m", null)
	if route.is_empty() or length == null:
		return {"enabled": true, "detail": "", "advice": ""}
	if str(route.get("route_type", "")) == "loop":
		return {"enabled": true, "detail": "%d tour%s, %s" % [laps, "s" if laps > 1 else "",
			CatalogModel._format_fr_km(laps * float(length))], "advice": ""}
	if float(length) < GP_MIN_COURSE_M:
		return {"enabled": false, "detail": "parcours trop court",
			"advice": RefusalModel.TAG + " · Lancer grisé : parcours de %s, %d km au moins.\nÀ faire : choisis un autre parcours." % [
				CatalogModel._format_fr_km(float(length)), int(GP_MIN_COURSE_M / 1000.0)]}
	return {"enabled": true, "detail": "%s en ligne" % CatalogModel._format_fr_km(float(length)),
		"advice": ""}


## Ligne « Lancer » : {enabled, detail}. `route` : élément de la liste des parcours ({} : inconnu).
static func survivor_launch(opponents: int, spacing_km: int, route: Dictionary) -> Dictionary:
	var course_km := opponents * spacing_km
	var detail := "%d arches sur %d km" % [opponents, course_km]
	var length = route.get("length_m", null)
	if route.is_empty() or str(route.get("route_type", "")) == "loop" or length == null:
		return {"enabled": true, "detail": detail, "advice": ""}
	if float(length) < course_km * 1000.0:
		# Détail court (2.0.1) : la colonne de droite de « Lancer » coupait « parcours trop court : 5,0 km
		# pour 4 arches sur 8 km » ; la ligne d'état donne l'explication entière.
		return {"enabled": false, "detail": "trop court (%d km)" % course_km,
			"advice": survivor_advice(opponents, spacing_km, float(length))}
	return {"enabled": true, "detail": detail, "advice": ""}


## Explication entière de « Lancer » grisé (ligne d'état de l'écran Prêt, essai du 4 novembre : le libellé
## tronqué ne disait ni pourquoi ni quoi changer) : longueur de course, longueur du parcours, réglages qui
## tiennent, nommés en clair (2.0.1 : « 4 à 1 km, 2 à 2 km » ne disait pas ce que comptaient les nombres) :
## « Possible : 4 adversaires à 1 km d'écart ou 2 à 2 km, sinon change de parcours. »
static func survivor_advice(opponents: int, spacing_km: int, length_m: float) -> String:
	var fits: Array = []
	for sp in range(SURVIVOR_SPACING_KM[0], SURVIVOR_SPACING_KM[1] + 1):
		var n := mini(int(floor(length_m / (sp * 1000.0) + 1e-9)), SURVIVOR_OPPONENTS[1])
		if n >= SURVIVOR_OPPONENTS[0]:
			fits.append(("%d adversaires à %d km d'écart" if fits.is_empty() else "%d à %d km") % [n, sp])
	var text := RefusalModel.TAG + " · Lancer grisé : %d arches × %d km = %d km, parcours de %s.\n" % [
		opponents, spacing_km, opponents * spacing_km, CatalogModel._format_fr_km(length_m)]
	if fits.is_empty():
		return text + "À faire : choisis un parcours plus long ou une boucle."
	var listed := str(fits[0]) if fits.size() == 1 else ", ".join(fits.slice(0, fits.size() - 1)) + " ou " + str(fits[-1])
	return text + "À faire : règle " + listed + ", ou change de parcours."


func _route_entry(route_id: String) -> Dictionary:
	for r in routes_raw:
		if r is Dictionary and str(r.get("id", "")) == route_id:
			return r
	return {}


# --- séance interrompue d'un lancement précédent (lot O34) ---------------------------------------

## Liste `hello_ack.config.interrupted` (absente : aucune séance à rattraper).
func on_hello_interrupted(list) -> void:
	interrupted = list.duplicate() if list is Array else []
	_refresh_interrupted()


## Réponse `interrupted` à recover_session : séance traitée, séances restantes ; plus aucune : retour à l'accueil.
func on_interrupted(msg: Dictionary) -> void:
	var rest = msg.get("items", [])
	interrupted = rest.duplicate() if rest is Array else []
	interrupted_message = "Séance enregistrée dans tes séances" if bool(msg.get("saved", false)) \
		else "Séance non enregistrée"
	if bool(msg.get("resumed", false)):   # lot RC3 : la séance repart en pause, l'écran de pause suit la trame
		interrupted_message = "Séance reprise"
	_refresh_interrupted()
	if interrupted.is_empty() and menu.current_screen() in [INTERRUPTED, MenuModel.CONFIRM]:
		menu.open_screen(MenuModel.HOME)


## Ligne de l'accueil et écran de la plus récente : date, parcours, distance, durée.
func _refresh_interrupted() -> void:
	if interrupted.is_empty() or not interrupted[0] is Dictionary:
		menu.set_interrupted("", "")
		menu.set_screen_items(INTERRUPTED, [{"id": "none", "label": "Aucune séance à rattraper", "enabled": false}])
		return
	var item: Dictionary = interrupted[0]
	var detail := interrupted_detail(item, route_names)
	var more := interrupted.size() - 1
	var race = item.get("race", null)
	var is_race: bool = race is Dictionary
	var resumable := bool(item.get("resumable", false))
	var title := "Séance interrompue à enregistrer"
	if resumable:   # lot RC3 : moins de 2 h après l'arrêt, même version du jeu
		title = "Course interrompue à reprendre" if is_race else "Séance interrompue à reprendre"
	menu.set_interrupted(title + ("" if more == 0 else " (+%d)" % more),
		interrupted_race_detail(race) if is_race else detail)
	var rows: Array = []
	if resumable:
		rows.append({"id": "resume", "label": "Reprendre la course" if is_race else "Reprendre la séance",
			"detail": interrupted_race_detail(race) if is_race else detail})
	rows.append({"id": "save", "label": "Enregistrer sans finir" if is_race else "Enregistrer la séance",
		"detail": detail})
	rows.append({"id": "discard", "label": "Ne pas l'enregistrer"})
	menu.set_screen_items(INTERRUPTED, rows)


## « Course · tour 3 sur 6 · tu étais 4e sur 12 » de `race` {mode, place, of, lap, alive, league} (lot RC3).
static func interrupted_race_detail(race: Dictionary) -> String:
	var mode := str(race.get("mode", ""))
	var name := str(RACE_MODE_NAMES.get(mode, "Course"))
	if bool(race.get("league", false)):
		name += " de la ligue"
	var parts: Array = [name]
	var lap = race.get("lap", null)
	if lap is Array and lap.size() == 2:
		parts.append("tour %d sur %d" % [int(lap[0]), int(lap[1])])
	var place = race.get("place", null)
	var of = race.get("of", null)
	if (place is int or place is float) and (of is int or of is float):
		var p := int(place)
		parts.append("tu étais %s sur %d" % ["1er" if p == 1 else "%de" % p, int(of)])
	elif mode == "survivor" and (race.get("alive", null) is int or race.get("alive", null) is float):
		parts.append("%d coureurs encore en course" % int(race["alive"]))
	return " · ".join(parts)


## « 30/10 à 18:05 · Vosges · 12,3 km · 32 min » d'un élément {start, route_id, distance_m, duration_s}.
static func interrupted_detail(item: Dictionary, names: Dictionary) -> String:
	var start := str(item.get("start", ""))
	var parts: Array = []
	if start.length() >= 16:
		parts.append("%s/%s à %s" % [start.substr(8, 2), start.substr(5, 2), start.substr(11, 5)])
	var rid = item.get("route_id")
	if rid != null and str(rid) != "":
		parts.append(str(names.get(str(rid), rid)))
	parts.append(("%.1f km" % (float(item.get("distance_m", 0.0)) / 1000.0)).replace(".", ","))
	parts.append("%d min" % int(round(float(item.get("duration_s", 0.0)) / 60.0)))
	return " · ".join(parts)


func _handle_interrupted(item_id: String) -> Dictionary:
	if interrupted.is_empty():
		return {}
	var sid := str(interrupted[0].get("id", ""))
	interrupted_message = ""
	if item_id == "resume":   # lot RC3
		interrupted_message = "Reprise…"
		return {"action": "recover_session", "id": sid, "resume": true}
	if item_id == "save":
		interrupted_message = "Enregistrement…"
		return {"action": "recover_session", "id": sid, "save": true}
	if item_id == "discard":
		menu.confirm("Ne pas enregistrer cette séance ? Elle ne sera plus proposée",
			{"action": "recover_session", "id": sid, "save": false})
	return {}


## Écran de départ du Cyber-Rogue (lot R13) : les trois premiers éléments font défiler leur valeur, « Lancer »
## demande confirmation au premier lancement (efforts au-delà de 140 % de la FTP possibles) puis envoie `start_run`.
func _refresh_rogue() -> void:
	menu.set_screen_items(RogueMenuModel.SCREEN, rogue.items())


func _handle_rogue(item_id: String) -> Dictionary:
	if item_id == "life":
		if rogue.can_buy_life():
			menu.confirm(rogue.lives_detail(), {"action": "buy_life"})
		return {}
	if item_id != "launch":
		rogue.cycle(item_id)
		_refresh_rogue()
		return {}
	var act := {"action": "start_run", "args": rogue.start_args()}
	if rogue.needs_warning():
		menu.confirm(RogueMenuModel.WARNING, act)
		return {}
	return _launch_rogue(act)


func _launch_rogue(act: Dictionary) -> Dictionary:
	_rogue_acked = false
	_run_prepared = true
	menu.open_screen(RogueMenuModel.LOADING)
	return act


## Écran des règles du mode WTF (lot WTF3).
func _refresh_wtf() -> void:
	menu.set_screen_items(WtfRulesModel.SCREEN, wtf.items(), wtf.title())


## Écran des objets du Grand Prix (lot GP9) et ligne « Objets » de son écran Prêt.
func _refresh_gp_items() -> void:
	menu.set_screen_items(GpItemsMenuModel.SCREEN, gp_items.items(), gp_items.title())
	_refresh_mode_ready()


## Message `mode_options` du core (liste, ou réponse à set_mode_option) ; les règles WTF passent encore par
## l'alias `wtf_rules` (contrat 1.7).
func on_mode_options(msg: Dictionary) -> void:
	if str(msg.get("mode", "")) == GpItemsMenuModel.MODE:
		gp_items.on_options(msg)
		_refresh_gp_items()


## Message `wtf_rules` du core (liste, ou réponse à set_wtf_rule).
func on_wtf_rules(msg: Dictionary) -> void:
	wtf.on_rules(msg)
	_refresh_wtf()


func _handle_wtf(item_id: String) -> Dictionary:
	var act: Dictionary = wtf.handle(item_id)
	if act.get("action", "") == "launch":
		menu.prepare_wtf()
		return {"action": "select_workout", "workout_id": null}
	_refresh_wtf()
	return act


## Garage (lot V8) : écrans reconstruits d'après le brouillon et le catalogue.
func _refresh_garage() -> void:
	for screen in GarageViewModel.SCREENS:
		menu.set_screen_items(screen, garage.screen_items(screen), garage.title(screen))


func _handle_garage(screen: String, item_id: String) -> Dictionary:
	var act := {}
	if screen == GarageViewModel.SCREEN:
		garage.message = ""
		match item_id:
			"bike":
				menu.push_screen(GarageViewModel.BIKE)
			"outfit":
				menu.push_screen(GarageViewModel.OUTFIT)
			"avatar":
				menu.push_screen(GarageViewModel.AVATAR)
	elif screen == GarageViewModel.AVATAR:
		if item_id.begins_with("field:"):
			settings.begin_with(garage.edit_item(item_id.substr(6)))
			menu.set_screen_items(SETTING_EDIT, settings.edit_items(), str(settings.editing.get("label", "Réglage")))
			menu.push_screen(SETTING_EDIT)
		elif item_id == "save":
			act = garage.save()
			if not act.is_empty():
				garage.message = "Enregistrement…"
		elif item_id == "cancel":
			garage.cancel()
	else:
		var todo: Dictionary = garage.activate(item_id)
		match todo.get("action", ""):
			"equip":
				act = todo
			"confirm_buy":
				menu.confirm(str(todo["title"]), {"action": "buy", "item_id": todo["item_id"]})
	_refresh_garage()
	return act


# --- fichier de diagnostic (lot DG1) ------------------------------------------------------------

func _refresh_diagnostic() -> void:
	menu.set_screen_items(DiagnosticViewModel.SCREEN, diagnostic.menu_items())


## Message `diagnostic` du core (révision 1.37) : chemin du fichier écrit ou cause de l'échec sur la ligne d'état.
func on_diagnostic(msg: Dictionary) -> void:
	diagnostic.on_diagnostic(msg)
	_refresh_diagnostic()


# --- sauvegarde sur le disque externe et aide (lot J9-R6) --------------------------------------

func _refresh_sauvegarde() -> void:
	menu.set_screen_items(SauvegardeViewModel.SCREEN, sauvegarde.menu_items())


## Message `external_backup` du core (lot J9-R6) : étape en cours ou bilan sur la ligne d'état.
func on_external_backup(msg: Dictionary) -> void:
	sauvegarde.on_external_backup(msg)
	_refresh_sauvegarde()


# --- contenus installables (lot O25) -----------------------------------------------------------

func _refresh_contents() -> void:
	menu.set_screen_items(ContentsViewModel.SCREEN, contents.menu_items())


## Message `contents` du core ; renvoie l'action « list » (parcours, entraînements, réglages, plans) quand
## une installation vient de se terminer, sinon {}.
func on_contents(msg: Dictionary) -> Dictionary:
	var finished: bool = contents.on_contents(msg)
	_refresh_contents()
	if finished:
		return {"action": "list", "route_id": menu.world_id} if menu.world_id != "" else {"action": "list"}
	return {}


# --- profils de joueurs (série MJ, lot MJ8) ----------------------------------------------------

func _refresh_profiles() -> void:
	menu.set_profile(profiles.home_label(), profiles.home_title())
	# « Qui roule ? » s'ouvre dès `hello_ack` (nombre de profils), avant la liste `profiles` : à l'arrivée
	# de la liste, focus sur le profil en cours, pas sur « Nouveau profil » gardé par son id (banc des
	# menus, scénario `profils`, échecs intermittents du 20 novembre).
	var first_list := menu.current_screen() == ProfilesViewModel.SCREEN and not _has_profile_rows()
	menu.set_screen_items(ProfilesViewModel.SCREEN, profiles.who_items(), "Qui roule ?")
	if first_list and profiles.current_id() != "":
		menu.focus_item("p:" + profiles.current_id())
	menu.set_screen_items(ProfilesViewModel.MANAGE_LIST, profiles.manage_list_items(), "Gérer un profil")
	menu.set_screen_items(ProfilesViewModel.MANAGE, profiles.manage_items(), profiles.manage_title())
	menu.set_screen_items(ProfilesViewModel.RESTORE, profiles.restore_items())
	menu.set_screen_items(ProfilesViewModel.BACKUPS, profiles.backup_items())
	menu.set_screen_items(ProfilesViewModel.NAME, profiles.grid_items(), profiles.name_title())


func _has_profile_rows() -> bool:
	for it in menu.state().get("items", []):
		if str(it.get("id", "")).begins_with("p:"):
			return true
	return false


func _handle_profiles(screen: String, item_id: String) -> Dictionary:
	var act := {}
	match screen:
		ProfilesViewModel.SCREEN:
			if item_id == "new":
				profiles.begin_create()
				_open_name()
			elif item_id == "manage":
				menu.push_screen(ProfilesViewModel.MANAGE_LIST)
			elif item_id == ProfilesViewModel.POWER_ID:   # « Ma puissance » du profil en cours (lot PP3)
				return _open_power()
			elif item_id.begins_with("p:"):
				var id := item_id.substr(2)
				if id == profiles.current_id():
					menu.reset()   # profil déjà en cours : retour à l'accueil
				else:
					profiles.message = "Changement de profil…"
					act = {"action": "select_profile", "id": id}
		ProfilesViewModel.MANAGE_LIST:
			if item_id == ProfilesViewModel.CLEAR_TRIAL_ID:   # lot O33
				profiles.message = ""
				menu.confirm("Vider le profil d'essai ? (séances, pièces et records d'essai effacés)",
					{"action": "clear_trial_profile"})
			elif item_id == ProfilesViewModel.RESTORE_ID:
				profiles.message = ""
				_refresh_profiles()
				menu.push_screen(ProfilesViewModel.RESTORE)
			else:
				profiles.manage_id = item_id.substr(2)
				_refresh_profiles()
				menu.push_screen(ProfilesViewModel.MANAGE)
		ProfilesViewModel.RESTORE:
			if item_id.begins_with("t:"):
				profiles.message = "Restauration…"
				profiles.done_message = "Profil restauré : " + profiles.trash_name(item_id.substr(2))
				act = {"action": "restore_profile", "id": item_id.substr(2)}
		ProfilesViewModel.MANAGE:
			if item_id == "rename":
				profiles.begin_rename(profiles.manage_id)
				_open_name()
			elif item_id == "delete":
				menu.confirm(profiles.delete_question(), {"action": "delete_profile", "id": profiles.manage_id})
			elif item_id == ProfilesViewModel.RESET_ID:   # lot RZ1
				profiles.message = ""
				var c := profiles.reset_confirm()
				menu.confirm(c["title"], {"action": "reset_profile_stats"}, c["yes"], c["no"], c["yes_detail"],
					c["no_detail"])
			elif item_id == ProfilesViewModel.UNDO_RESET_ID:
				profiles.message = ""
				var u := profiles.undo_confirm()
				menu.confirm(u["title"], {"action": "undo_profile_reset", "id": u["id"]}, u["yes"], u["no"],
					u["yes_detail"], u["no_detail"])
			elif item_id == ProfilesViewModel.BACKUPS_ID:   # lot SV1 : liste demandée au core
				profiles.message = ""
				profiles.backups_loaded = false
				profiles.backups = []
				_refresh_profiles()
				menu.push_screen(ProfilesViewModel.BACKUPS)
				act = {"action": "list_profile_backups"}
		ProfilesViewModel.BACKUPS:
			if item_id.begins_with("b:"):
				profiles.message = ""
				var b := profiles.backup_confirm(item_id.substr(2))
				menu.confirm(b["title"], {"action": "restore_profile_backup", "id": b["id"]}, b["yes"], b["no"],
					b["yes_detail"], b["no_detail"])
	_refresh_profiles()
	return act


func _open_name() -> void:
	_refresh_profiles()
	menu.push_screen(ProfilesViewModel.NAME)
	menu.focus_item("c:0")


## Saisie du nom (maquette E) : Z écrit la lettre, Y efface (nom vide : retour), A maintenu valide,
## + et − maintenus sautent d'une ligne de la grille.
func _handle_name(event: String) -> Dictionary:
	var act := {}
	match event:
		"Z_SHORT":
			act = profiles.press_cell(_focused_id())
		"A_LONG":
			act = profiles.validate()
		"Y_SHORT":
			if not profiles.backspace():
				menu.handle("Y_SHORT")
		"PLUS_LONG", "MINUS_LONG":
			_move_grid(ProfilesViewModel.GRID_COLUMNS * (1 if event == "PLUS_LONG" else -1))
		_:
			menu.handle(event)
	_refresh_profiles()
	return act


func _focused_id() -> String:
	var st: Dictionary = menu.state()
	var i := int(st["focus"])
	return str(st["items"][i]["id"]) if i >= 0 and i < st["items"].size() else ""


func _move_grid(step: int) -> void:
	var st: Dictionary = menu.state()
	var n: int = st["items"].size()
	menu.focus_item(str(st["items"][clampi(int(st["focus"]) + step, 0, n - 1)]["id"]))


## Événement d'un clic sur un élément : écrire la lettre sur la grille du nom, valider ailleurs.
func click_event() -> String:
	return "Z_SHORT" if menu.current_screen() == ProfilesViewModel.NAME else "A_LONG"


## Saisie du nom au clavier : vrai si la touche a servi (lettre, chiffre, espace, tiret, Entrée, Retour arrière).
func name_key(ch: String, enter: bool, backspace: bool) -> Dictionary:
	if menu.current_screen() != ProfilesViewModel.NAME:
		return {"used": false}
	var act := {}
	var used := true
	if enter:
		act = profiles.validate()
	elif backspace:
		profiles.backspace()
	else:
		used = profiles.type_text(ch)
	_refresh_profiles()
	return {"used": used, "action": act}


func on_profiles(msg: Dictionary) -> void:
	var waiting: bool = profiles.message == "Enregistrement…"
	profiles.on_profiles(msg)
	if waiting and menu.current_screen() == ProfilesViewModel.NAME and profiles.name_mode == "rename":
		menu.open_screen(ProfilesViewModel.SCREEN)   # renommé : retour à la liste
	elif menu.current_screen() == ProfilesViewModel.MANAGE and profiles._find(profiles.manage_id).is_empty():
		menu.open_screen(ProfilesViewModel.SCREEN)   # supprimé
	elif menu.current_screen() == ProfilesViewModel.RESTORE and profiles.message.begins_with("Profil restauré"):
		menu.handle("Y_SHORT")   # restauré : retour à « Gérer un profil », message gardé
	_refresh_profiles()


## `profile_backups` (lot SV1) : liste des copies ; après une restauration, retour à « Gérer », message gardé.
func on_profile_backups(msg: Dictionary) -> void:
	var restored: bool = profiles.take_restored()
	profiles.on_backups(msg)
	if restored and menu.current_screen() == ProfilesViewModel.BACKUPS:
		menu.handle("Y_SHORT")
	_refresh_profiles()


## `hello_ack.config.profile` (démarrage ou changement de profil) : accueil du nouveau profil.
func on_hello_profile(block) -> void:
	var changed: bool = profiles.on_hello(block)
	if changed and menu.current_screen() in ProfilesViewModel.SCREENS:
		menu.reset()
	_refresh_profiles()


## Garage : `garage` du core (liste complète), `progression` (après chaque réussite) et hello_ack.
func on_garage(list: Array) -> void:
	garage_auto_pending = false
	garage.on_garage(list)
	_refresh_garage()


## Catalogue du Garage demandable au core (lot GB1) : le core le refuse en séance (`busy`, chargement compris) ;
## après la séance (`FINISHED`, `ERROR`), il l'accepte. Sert au catalogue redemandé sans geste du joueur à la
## poignée de main : un refus y affichait « Erreur du core [busy] garage ».
func garage_listable() -> bool:
	return not session_state in ["LOADING", "RUNNING", "PAUSED"]


## Catalogue du Garage redemandé sans geste du joueur (poignée de main, `progression`) : demandé ou pas (lot GA1).
var garage_auto_pending := false


## Vrai quand le catalogue peut être redemandé sans geste du joueur ; la demande est alors notée en attente, pour
## que le refus `busy` du core, si la séance est partie entre-temps, soit tu (lot GA1). Essai du 5 décembre : au
## départ automatique, `progression` arrivait au chargement de la partie, le catalogue était redemandé et le
## bandeau « Erreur du core [busy] : Garage impossible pendant une séance » s'affichait.
func want_auto_garage() -> bool:
	if not garage_listable():
		return false
	garage_auto_pending = true
	return true


## Catalogue redemandé sans geste du joueur quel que soit l'état (après `progression`, pour l'apparence des pièces) :
## noté en attente, pour que le refus `busy` du core en séance soit tu (lot GA1).
func mark_auto_garage() -> void:
	garage_auto_pending = true


## Vrai quand ce refus répond au catalogue redemandé sans geste du joueur (lot GA1) : rien à montrer, le Garage le
## redemande à son ouverture. Seul le refus qui nomme le Garage est tu ; ouvert par le joueur, le Garage garde son message en mots.
func swallows_auto_garage_error(code: String, text: String) -> bool:
	if code != "busy" or not garage_auto_pending or text.find("Garage") < 0:
		return false
	garage_auto_pending = false
	return not (is_visible() and menu.current_screen() in GarageViewModel.SCREENS)


func on_progression(msg: Dictionary) -> void:
	garage.on_progression(msg)
	if garage.message == "Enregistrement…":
		garage.message = "Enregistré"
	_refresh_garage()
	rogue.on_progression(msg)   # vies et pièces du départ du Cyber-Rogue (lot R21)
	if rogue.message == "Achat d'une vie…":
		rogue.message = "Vie achetée"
	_refresh_rogue()


func on_hello_progression(progression) -> void:
	garage.on_hello(progression)
	rogue.on_progression(progression)
	menu.set_garage(garage.enabled)
	_refresh_garage()


## Aperçu 3D du Garage pour l'état de menu `st` ({} hors Garage) : réglages de l'avatar et `look` choisis.
func garage_preview(st: Dictionary) -> Dictionary:
	var screen := str(st["screen"])
	var focus := int(st.get("focus", -1))
	var focused := str(st["items"][focus]["id"]) if focus >= 0 and focus < st["items"].size() else ""
	if screen == SETTING_EDIT and str(settings.editing.get("key", "")).begins_with(GarageViewModel.KEY_PREFIX):
		return garage.preview(GarageViewModel.AVATAR, "", settings.editing)
	if screen in GarageViewModel.SCREENS:
		return garage.preview(screen, focused)
	return {}


## Ma puissance (lot PP3) : réponse `power_curve` à `list_power_curve`.
func on_power_curve(msg: Dictionary) -> void:
	power.on_power_curve(msg)
	_refresh_power()


func _refresh_power() -> void:
	var name := profiles.current_name()
	menu.set_screen_items(PowerViewModel.SCREEN, power.items(route_names),
		"Ma puissance — " + name if name != "" else "Ma puissance")
	menu.set_screen_items(PowerViewModel.MONTHS, power.month_items())


## Action à lancer après une réponse `settings` : la courbe redemandée si la FTP vient d'être acceptée ici.
func take_power_refresh() -> Dictionary:
	if not _power_pending:
		return {}
	_power_pending = false
	var saved = settings.item("rider.ftp_w").get("value", power.proposal_w())
	power.message = "FTP enregistrée : %d W" % int(round(float(saved))) if typeof(saved) in [TYPE_INT, TYPE_FLOAT] \
		else "FTP enregistrée"
	return {"action": "list_power_curve"}


func _open_power() -> Dictionary:
	_power_pending = false
	power.begin()
	_refresh_power()
	menu.push_screen(PowerViewModel.SCREEN)
	return {"action": "list_power_curve"}


func _handle_power(screen: String, item_id: String) -> Dictionary:
	if screen != PowerViewModel.SCREEN:
		return {}
	match item_id:
		"window":
			power.toggle_window()
			_refresh_power()
		"months":
			menu.push_screen(PowerViewModel.MONTHS)
		"ramp":
			menu.push_screen(FTP_TEST)
		"accept":
			if power.proposal_w() > 0:
				power.message = ""
				menu.confirm(power.accept_question(), power.accept_action())
		PowerViewModel.CHALLENGE_ID:
			return _launch_power_challenge()
	return {}


## « Rouler ce défi » (lot PP7) : parcours proposé (ou celui de l'écran Prêt pour un sprint), session libre, et un
## bot à puissance constante à la cible, le fantôme de ton record ; écran Prêt avec le défi en mots.
func _launch_power_challenge() -> Dictionary:
	var c: Dictionary = power.challenge()
	if c.is_empty():
		return {}
	var list: Array = []
	if c.get("route_id") is String:
		var rid: String = str(c["route_id"])
		var entry := _route_entry(rid)
		menu.set_world(rid, str(entry.get("name", c.get("route_name", rid))) if not entry.is_empty() else str(c.get("route_name", rid)))
		list.append({"action": "select_route", "route_id": rid})
	list.append({"action": "select_workout", "workout_id": null})
	menu.prepare_coach_race("défi : " + PowerViewModel.duration_label(int(c["s"])),
		{"bots": [{"kind": "constant", "power_w": int(c["target_w"])}]}, power.challenge_ready_text())
	if menu._needs_route():   # sprint, ou aucun parcours qui convienne : la liste des parcours d'abord
		menu._routes_return = MenuModel.READY
		menu._open_routes(true)
	return {"action": "sequence", "list": list}


## Historique (lot O28) : réponse `history` à `list_history` ; noms des parcours de la dernière liste.
func on_history(msg: Dictionary) -> void:
	history.on_history(msg)
	_refresh_history()


## Bilan d'une séance passée (`history_session`) : ouvert dans le panneau du bilan de fin de séance.
func on_history_session(msg: Dictionary) -> void:
	# Séance d'une carte de la collection (« Voir la séance », lot BC5) : même bilan, retour à la carte.
	if menu.current_screen() not in [HistoryViewModel.SCREEN, CollectionViewModel.CARD] or not history.on_session(msg):
		return
	collection.message = ""
	show_details = false
	_refresh_history()
	menu.push_screen(HistoryViewModel.SESSION)


func _refresh_history() -> void:
	menu.set_screen_items(HistoryViewModel.SCREEN, history.items(route_names))
	menu.set_screen_items(HistoryViewModel.WEEKS, history.week_items())
	menu.set_screen_items(HistoryViewModel.FTP, history.ftp_items())
	menu.set_screen_items(HistoryViewModel.SESSION, HistoryViewModel.session_items(), history.session_title(route_names))


func _handle_history(screen: String, item_id: String) -> Dictionary:
	if screen == HistoryViewModel.SCREEN:
		if item_id == "weeks":
			menu.push_screen(HistoryViewModel.WEEKS)
		elif item_id == "ftp":
			menu.push_screen(HistoryViewModel.FTP)
		else:
			var sid: String = history.request(item_id)
			if sid != "":
				return {"action": "history_session", "id": sid}
	elif screen == HistoryViewModel.SESSION:
		if item_id == "details":
			show_details = not show_details
		elif item_id == "back":
			menu.handle("Y_SHORT")
	return {}


## Collection (lot BC5) : réponse `collection` à `list_collection`. Première ouverture (`first_time`) sur
## l'album : l'écran « n cartes déjà gagnées » s'ouvre une fois, et les cartes déjà gagnées sont notées vues
## (action `collection_seen` renvoyée à main.gd) ; sinon, la ligne de l'accueil et l'album sont mis à jour.
func on_collection(msg: Dictionary) -> Dictionary:
	collection.on_collection(msg)
	var act := {}
	if collection.first_time and menu.current_screen() == CollectionViewModel.SCREEN:
		act = {"action": "collection_seen", "keys": collection.open_first()}
		_refresh_collection()
		menu.push_screen(CollectionViewModel.FIRST)
	_refresh_collection()
	return act


func _refresh_collection() -> void:
	menu.set_collection_home(collection.home_detail())
	menu.set_screen_items(CollectionViewModel.SCREEN, collection.items())
	menu.set_screen_items(CollectionViewModel.CARD, collection.card_items(), collection.card_title())


func _handle_collection(screen: String, item_id: String) -> Dictionary:
	if screen == CollectionViewModel.SCREEN:
		if not item_id.begins_with(CollectionViewModel.CARD_PREFIX):
			return {}
		var keys: Array = collection.open_card(item_id)
		collection.message = ""
		_refresh_collection()
		menu.push_screen(CollectionViewModel.CARD)
		return {"action": "collection_seen", "keys": keys} if not keys.is_empty() else {}
	if screen == CollectionViewModel.FIRST and item_id == "open":
		menu.handle("Y_SHORT")   # retour à l'album, sous l'écran de la première ouverture
	elif screen == CollectionViewModel.CARD and item_id == "session":
		var sid: String = history.request(HistoryViewModel.SESSION_PREFIX + collection.card_journal())
		history.message = ""
		if sid != "":
			collection.message = "Chargement de la séance…"
			return {"action": "history_session", "id": sid}
	return {}


## Fiche dessinée par collection_view.gd sur les écrans de la collection ({} ailleurs).
func collection_view(st: Dictionary) -> Dictionary:
	var screen := str(st["screen"])
	if screen == CollectionViewModel.SCREEN and collection.loaded and not collection.cards.is_empty():
		var focus := int(st.get("focus", -1))
		var focused := str(st["items"][focus]["id"]) if focus >= 0 and focus < st["items"].size() else ""
		return collection.album(focused)
	if screen == CollectionViewModel.CARD:
		return collection.card_view()
	if screen == CollectionViewModel.FIRST:
		return collection.first_view()
	if screen == SUMMARY:   # carte gagnée par la séance qui vient de finir (lot BC6), pas sur un bilan de l'historique
		return CollectionViewModel.announce_view(summary)
	return {}


## Bilan affiché par le panneau du bilan : celui de la séance qui vient de finir, ou d'une séance de l'historique.
func shown_summary() -> Dictionary:
	return history.detail if menu.current_screen() == HistoryViewModel.SESSION else summary


## Fichier des records lu par l'écran (lot EC9, constat E12-01) : `records_path` s'il est imposé, sinon
## celui du profil en cours (`profiles.current_id()` : dernier annoncé par le hello ou `profiles`), où le core écrit depuis
## les profils ; sans profil : l'ancien `~/OpenRide/records.json`.
func records_file() -> String:
	if records_path != "":
		return records_path
	return RecordsViewModel.default_path(profiles.current_id())


## Segments du parcours chargé (main.gd, étape « segments » du chargement). Si l'écran des records est déjà
## ouvert, il est reconstruit : ouvert juste après « Prêt », avant la fin du chargement, il restait vide (banc
## des menus du train #1266, passage records_profil à la souris, 3 décembre). Le focus est gardé.
func set_record_segments(segments: Array, seg_profiles: Dictionary = {}) -> void:
	records.set_segments(segments, seg_profiles)
	if menu.current_screen() == RECORDS:
		menu.set_screen_items(RECORDS, records.segment_items(menu.world_id))
	elif menu.current_screen() == RECORD_TABLE:
		_refresh_record_table()


## Écrans des records (lot T10) : « Records du parcours » (écran Prêt) relit le fichier et liste les
## segments ; un segment ouvre sa table « sans bonus » ; « A : voir les temps avec bonus » bascule.
func _handle_records(screen: String, item_id: String) -> void:
	if screen == MenuModel.READY and item_id == "records":
		records.load_file(records_file())
		var title: String = "Records : " + (menu.world_name if menu.world_name != "" else menu.world_id)
		menu.set_screen_items(RECORDS, records.segment_items(menu.world_id), title)
		menu.push_screen(RECORDS)
	elif screen == RECORDS and item_id.begins_with("seg:"):
		_record_segment = item_id.substr(4)
		_record_bonus = false
		_refresh_record_table()
		menu.push_screen(RECORD_TABLE)
	elif screen == RECORD_TABLE and item_id == "toggle":
		_record_bonus = not _record_bonus
		_refresh_record_table()
		menu.focus_item("toggle")


func _refresh_record_table() -> void:
	menu.set_screen_items(RECORD_TABLE, records.table_items(menu.world_id, _record_segment, _record_bonus),
		records.table_title(_record_segment, _record_bonus))


## Réglage en cours de modification : la rangée de la liste ouverte (Réglages, Créer un entraînement)
## passe en mode édition ; la difficulté de la pause se règle de même dans sa rangée. Seuls les champs
## de l'avatar du Garage gardent leur écran.
## Mode d'une session libre d'après une trame `state` (lot O18) : "sim" sans objet `erg`, "erg" ou
## "cadence" selon `erg.kind` ; "" pendant un entraînement (`kind` absent ou `workout`) ou une run.
static func ride_mode_of(state: Dictionary) -> String:
	if str(state.get("mode", "")) == "ROGUE":
		return ""
	var erg = state.get("erg", null)
	if not erg is Dictionary:
		return "sim"
	match str(erg.get("kind", "workout")):
		"free":
			return "erg"
		"cadence":
			return "cadence"
	return ""


## Demi-tour possible depuis la pause (lot N17, commande u_turn de la révision 1.9) : séance sur un parcours, hors
## run Cyber-Rogue, monde ouvert (`ow:…`), Dernier survivant et Grand Prix des objets, mêmes refus que le core.
static func u_turn_allowed_of(state: Dictionary) -> bool:
	var rid = state.get("route_id", null)
	if rid == null or str(rid) == "" or str(rid).begins_with("ow:"):
		return false
	if str(state.get("mode", "")) == "ROGUE" or state.get("open_world") is Dictionary:
		return false
	return not (state.get("survivor") is Dictionary or state.get("gp") is Dictionary)


## Valeur en cours d'une ligne de la pause (clé « pause.… »).
func _pause_value(key: String):
	if key == SettingsViewModel.PAUSE_RIDE_MODE:
		return ride_mode
	if key == SettingsViewModel.PAUSE_TARGET_W:
		return erg_target_w
	if key == SettingsViewModel.PAUSE_CADENCE:
		return cadence_target_rpm
	return difficulty_pct


## Lignes modifiables de la pause : difficulté (hors ERG seulement, lot NI2) ; en session libre, mode, puis
## puissance cible (ERG) ou cadence cible (ERG cadence). La ligne en cours de modification passe en mode édition.
func _refresh_pause_rows() -> void:
	var keys := [] if erg_active else [SettingsViewModel.PAUSE_DIFFICULTY]
	if ride_mode != "":
		keys.append(SettingsViewModel.PAUSE_RIDE_MODE)
	if ride_mode == "erg":
		keys.append(SettingsViewModel.PAUSE_TARGET_W)
	elif ride_mode == "cadence":
		keys.append(SettingsViewModel.PAUSE_CADENCE)
	var rows: Array = []
	for key in keys:
		var it: Dictionary = SettingsViewModel.pause_item(key, _pause_value(key))
		var ed: Dictionary = settings.editing if str(settings.editing.get("key", "")) == key else {}
		rows.append(SettingsViewModel.row(key.substr(SettingsViewModel.PAUSE_PREFIX.length()), it, ed))
	menu.set_pause_rows(rows)


func _refresh_edit() -> void:
	match menu.current_screen():
		SETTING_EDIT:
			menu.set_screen_items(SETTING_EDIT, settings.edit_items())
		MenuModel.PAUSE:
			_refresh_pause_rows()
		WORKOUT_CREATE:
			menu.set_screen_items(WORKOUT_CREATE, builder.menu_items(str(settings.editing.get("key", "")),
				settings.editing.get("value", 0)))
		MenuModel.READY:
			_refresh_mode_ready()
		CoachViewModel.SCREEN, CoachViewModel.RACE, CoachViewModel.WATCH:
			_refresh_coach()
		_:
			_refresh_settings()


## Modification d'un réglage (plan des boutons, spécification générale §7.1) : + / B court, A court et
## flèches gauche, droite changent la valeur d'un pas, + / B long de cinq pas ; A maintenu enregistre,
## Y annule et rend la valeur d'avant.
func _handle_edit(event: String) -> Dictionary:
	match event:
		"PLUS_SHORT", "MINUS_SHORT", "A_SHORT", "LEFT_SHORT", "RIGHT_SHORT", "PLUS_LONG", "MINUS_LONG":
			var dir := -1 if event in ["MINUS_SHORT", "LEFT_SHORT", "MINUS_LONG"] else 1
			for i in range(MenuModel.LONG_STEP if event.ends_with("_LONG") else 1):
				settings.step(dir)
			_refresh_edit()
		"A_LONG":
			var act: Dictionary = settings.commit()
			if menu.current_screen() == SETTING_EDIT:
				menu.handle("Y_SHORT")
			if act.get("action", "") == "set_difficulty":
				difficulty_pct = int(act["pct"])
			if act.get("action", "") == "set_ride_mode":   # affiché tout de suite, la trame suivante confirme
				ride_mode = str(act["args"]["mode"])
				erg_active = ride_mode != "sim"
			if act.get("action", "") == "garage_set":
				garage.set_field(str(act["key"]), int(act["value"]))
				_refresh_garage()
				return {}
			if act.get("action", "") == "builder_set":
				builder.set_value(str(act["key"]), act["value"])
				_refresh_builder()
				return {}
			if act.get("action", "") == "coach_set":
				coach.set_field(str(act["key"]), act["value"])
				_refresh_coach()
				return {}
			if act.get("action", "") == "set_setting" and str(act["key"]) in CoachViewModel.SETTING_KEYS:
				var request: Dictionary = coach.request()   # objectif ou temps changé : conseil recalculé
				_refresh_coach()
				return {"action": "sequence", "list": [act, request]}
			_refresh_edit()
			return act
		"Y_SHORT":
			settings.cancel()
			if menu.current_screen() == SETTING_EDIT:
				menu.handle("Y_SHORT")
			else:
				_refresh_edit()
	return {}


## Écran « Appareils » par-dessus l'écran courant, recherche lancée tout de suite.
func _open_pairing() -> Dictionary:
	pairing.reset()
	var act: Dictionary = pairing.handle("scan")
	_refresh_pairing()
	menu.push_screen(PAIRING)
	return act


## État du menu ; `status` : ligne d'état sous le titre (écran Appareils : recherche, + reconnu, enregistré).
func state() -> Dictionary:
	var st: Dictionary = menu.state()
	st["status"] = ""
	st["status_error"] = false
	if st["screen"] == PAIRING:
		st["status"] = pairing.message
		st["status_error"] = pairing.message_error
	elif st["screen"] in [MenuModel.ROUTES, ROUTE_IMPORT]:
		st["status"] = route_message
		st["status_error"] = route_message_error
	elif st["screen"] in [MenuModel.WORKOUTS, WORKOUT_CREATE]:
		st["status"] = workout_message
	elif st["screen"] in [PLANS, PLAN] or st["screen"] in PlanBuilder.SCREENS:
		st["status"] = plan_message
	elif st["screen"] == FTP_TEST:
		st["status"] = FTP_HINT
	elif st["screen"] == SUMMARY:
		st["status"] = summary_message
	elif st["screen"] == MenuModel.READY:
		st["status"] = ready_message if ready_message != "" else garage.route_advice(_route_terrain())
		st["status_error"] = ready_message != ""
		if menu.mode in MenuModel.SETTINGS_MODES and ready_message == "":
			_mode_status(st)
		var ready_items: Array = st.get("items", [])
		var ready_focus := int(st.get("focus", -1))
		if ready_message == "" and not bool(st.get("status_error", false)) and ready_focus >= 0 \
				and ready_focus < ready_items.size() and str(ready_items[ready_focus].get("id", "")) == MenuModel.INTENSITY_ID:
			st["status"] = intensity_help()   # lot R1 : quoi faire sur la ligne, en mots
	elif st["screen"] in GarageViewModel.SCREENS:
		st["status"] = garage.message
	elif st["screen"] in [INTERRUPTED, MenuModel.HOME]:
		st["status"] = interrupted_message
	elif st["screen"] in PowerViewModel.SCREENS:
		st["status"] = power.message
		st["status_error"] = power.message.begins_with("Échec")
	elif st["screen"] in HistoryViewModel.SCREENS:
		st["status"] = history.message
		st["status_error"] = history.message.begins_with("Échec")
	elif st["screen"] in CollectionViewModel.SCREENS:
		var on_album: bool = st["screen"] == CollectionViewModel.SCREEN   # l'album : total et nouvelles
		st["status"] = collection.album_status() if on_album else collection.message
		st["status_error"] = not on_album and collection.message.begins_with("Échec")
	elif st["screen"] == LeagueViewModel.SCREEN:
		st["status"] = league.message
		st["status_error"] = league.message.begins_with("Échec")
	elif st["screen"] in CoachViewModel.SCREENS:
		st["status"] = coach.status(str(st["screen"]))
		st["status_error"] = coach.message.begins_with("Échec")
	elif st["screen"] == DiagnosticViewModel.SCREEN:
		st["status"] = diagnostic.message
		st["status_error"] = diagnostic.message.begins_with("Échec")
	elif st["screen"] == SauvegardeViewModel.SCREEN:
		st["status"] = sauvegarde.message
		st["status_error"] = sauvegarde.message.begins_with("Échec")
	elif st["screen"] == ContentsViewModel.SCREEN:
		st["status"] = contents.message
		st["status_error"] = contents.message.begins_with("Échec")
	elif st["screen"] in ProfilesViewModel.SCREENS:
		st["status"] = profiles.message
		st["status_error"] = profiles.message.begins_with("Nom refusé") or profiles.message.begins_with("Nom vide")
	if st["screen"] in [SUMMARY, HistoryViewModel.SESSION]:   # bilan en tuiles (lot N20) : noms des records, FTP
		st["segment_names"] = records.segment_names()
		st["ftp_w"] = _ftp_w()
	if st["screen"] == ProfilesViewModel.NAME:
		st["grid"] = {"columns": ProfilesViewModel.GRID_COLUMNS, "text": profiles.name_text}
	elif st["screen"] == MenuModel.PAUSE:
		st["status"] = str(PAUSE_REASONS.get(pause_reason, pause_reason))
		if pause_reason == "core_restarted" and race_active:
			st["status"] = PAUSE_RACE_RESTORED
		if st["status"] == "" and workout_done:
			st["status"] = PAUSE_WORKOUT_DONE if arrival_kind in ["", "workout"] else PAUSE_ARRIVAL
	st["card"] = card(st)
	st["preview"] = garage_preview(st)
	st["collection"] = collection_view(st)
	st["progress"] = progress_view() if st["screen"] == SUMMARY else {}
	st["editing"] = not settings.editing.is_empty()
	return st


# --- séance conseillée (série CO, lot CO5) ----------------------------------------------------------

## Message `coach` du core (réponse à get_coach et aux saisies) ; une saisie enregistrée ramène au conseil.
func on_coach(msg: Dictionary) -> void:
	var saved: bool = coach.message in ["Enregistrement…", "Effacement…"]
	coach.on_coach(msg)
	if saved and menu.current_screen() in [CoachViewModel.RACE, CoachViewModel.WATCH]:
		menu.handle("Y_SHORT")
	_refresh_coach()


func _refresh_coach() -> void:
	menu.set_coach_home(coach.home_detail())
	menu.set_week_home(coach.week_label(), coach.week_detail())   # lot OS1
	var rows: Array = []
	for key in CoachViewModel.SETTING_KEYS:
		var it: Dictionary = settings.item(key)
		if not it.is_empty():
			rows.append(SettingsViewModel.row("set:" + key, it,
				settings.editing if str(settings.editing.get("key", "")) == key else {}))
	menu.set_screen_items(CoachViewModel.SCREEN, LeagueViewModel.merge_coach(coach.items(rows), league.coach_item(),
		league.race_detail()), coach.title())   # lot CH8 : manche de la semaine (plan CH §3.5)
	menu.set_screen_items(CoachViewModel.DETAIL, coach.detail_items())
	menu.set_screen_items(CoachViewModel.NEED, coach.need_items())
	menu.set_screen_items(CoachViewModel.RACE, coach.race_items(settings.editing))
	menu.set_screen_items(CoachViewModel.WATCH, coach.watch_items(settings.editing))
	menu.set_screen_items(CoachViewModel.OTHER, coach.other_items())


func _coach_card(screen: String, focused: String) -> Dictionary:
	if focused.begins_with("set:coach."):
		return settings.sheet(focused.substr(4))
	match screen:
		CoachViewModel.SCREEN:
			if focused == LeagueViewModel.COACH_RUN_ID:   # lot CH8 : fiche de la manche de la semaine
				return league.coach_sheet(_ftp_w())
			return coach.sheet(focused)
		CoachViewModel.DETAIL:
			return coach.detail_sheet(focused)
		CoachViewModel.NEED:
			return coach.need_sheet(focused)
		CoachViewModel.RACE:
			return coach.race_sheet()
		CoachViewModel.WATCH:
			return coach.watch_sheet()
		CoachViewModel.OTHER:
			return coach.other_sheet(focused)
	return {}


## Choix sur un écran du conseil ; renvoie l'action pour main.gd.
func _handle_coach(screen: String, item_id: String) -> Dictionary:
	if item_id.begins_with("set:" + CoachViewModel.KEY_PREFIX):
		settings.begin_with(coach.field(item_id.substr(4 + CoachViewModel.KEY_PREFIX.length())))
		_refresh_coach()
		return {}
	if item_id.begins_with("set:"):
		if settings.begin(item_id.substr(4)):
			_refresh_coach()
		return {}
	match item_id:
		"coach_workout":
			return _launch_coach_workout()
		"coach_race":
			return _launch_coach_race()
		LeagueViewModel.COACH_RUN_ID:   # lot CH8 : écran Prêt de la manche de la semaine
			return _handle_league(LeagueViewModel.RUN_ID)
		"coach_other":
			menu.push_screen(CoachViewModel.OTHER)
		"coach_need":
			menu.push_screen(CoachViewModel.NEED)
			menu.focus_item(CoachViewModel.NEED_PREFIX + (coach.chosen_need if coach.chosen_need != "" else coach.advised_need()))
		"coach_watch":
			menu.push_screen(CoachViewModel.WATCH)
		"coach_race_date":
			menu.push_screen(CoachViewModel.RACE)
		"coach_detail":
			menu.push_screen(CoachViewModel.DETAIL)
		"race_save":
			return coach.save_race()
		"race_clear":
			return coach.clear("clear_next_race")
		"watch_save":
			return coach.save_watch()
		"watch_clear":
			return coach.clear("clear_watch_advice")
		_:
			if screen == CoachViewModel.NEED:
				var act: Dictionary = coach.choose_need(item_id)
				menu.handle("Y_SHORT")
				_refresh_coach()
				return act
			if screen == CoachViewModel.OTHER and item_id.begins_with(CoachViewModel.OTHER_PREFIX):
				return menu.choose_workout(item_id.substr(CoachViewModel.OTHER_PREFIX.length()))
	return {}


## « Lancer l'entraînement » : l'entraînement conseillé en ERG (écran Prêt, parcours d'abord sans monde choisi),
## la séance du jour du plan actif, ou l'écran du test de FTP.
func _launch_coach_workout() -> Dictionary:
	match coach.need():
		"plan":
			if not plan_day_session().is_empty():
				return _handle_plan_item(PLANS, "today")
			plan_message = ""
			menu.push_screen(PLANS)
			return {"action": "list_plans"}
		"ftp_test":
			menu.push_screen(FTP_TEST)
			return {}
	var w: Dictionary = coach.workout()
	return menu.choose_workout(str(w["id"])) if not w.is_empty() else {}


## « Lancer la course » : parcours du conseil, puis course contre les bots du format (écran Prêt de la course
## conseillée) ou Dernier survivant réglé au format (adversaires, écart des arches : réglages du mode, visibles
## sur son écran Prêt). La difficulté de la pente reste celle du joueur.
func _launch_coach_race() -> Dictionary:
	var r: Dictionary = coach.route()
	if r.is_empty():
		return {}
	var rid := str(r.get("route_id", ""))
	var entry := _route_entry(rid)
	menu.set_world(rid, str(entry.get("name", r.get("route_name", rid))) if not entry.is_empty() else str(r.get("route_name", rid)))
	var list: Array = [{"action": "select_route", "route_id": rid}, {"action": "select_workout", "workout_id": null}]
	if str(r.get("mode", "")) == "survivor" and r.get("survivor") is Dictionary:
		ready_message = ""
		for pair in [["survivor.opponents", int(r["survivor"]["opponents"])], ["survivor.spacing_km", int(r["survivor"]["spacing_km"])]]:
			if not settings.item(pair[0]).is_empty():
				settings.item(pair[0])["value"] = pair[1]   # affiché tout de suite, le core confirme ensuite
			list.append({"action": "set_setting", "key": pair[0], "value": pair[1]})
		menu.prepare_settings_mode("survivor")
		menu.coach_objective = str(r.get("objective", ""))   # lot GP-niv : objectif des bots selon le besoin
		_refresh_mode_ready()
	else:
		var args := {"bots": coach.race_bots(MenuModel.PELOTON_PROFILES)} \
			if not coach.race_bots(MenuModel.PELOTON_PROFILES).is_empty() else {}
		if str(r.get("objective", "")) != "" and args.has("bots"):
			args["objective"] = str(r["objective"])   # lot GP-niv : objectif des bots selon le besoin du jour
		menu.prepare_coach_race("course conseillée", args, coach.race_ready_text())
	return {"action": "sequence", "list": list}


# --- Ligue d'hiver (série CH, lot CH4a) -------------------------------------------------------------------------

## Message `league` du core (réponse à league_status et league_new) : accueil, écran de la ligue et écran Prêt.
func on_league(msg: Dictionary) -> void:
	league.on_league(msg)
	_refresh_league()
	_refresh_coach()   # lot CH8 : manche de la semaine sur la séance conseillée
	if menu.mode == "league":
		_refresh_mode_ready()


func _refresh_league() -> void:
	menu.set_league_home(league.loaded, league.home_detail())
	menu.set_screen_items(LeagueViewModel.SCREEN, league.items(), league.title())
	menu.set_screen_items(LeagueViewModel.CLASSIC_SCREEN, league.classic_date_items(), LeagueViewModel.classic_date_title())


## Écran de la ligue : « Courir la manche » ouvre l'écran Prêt sur un parcours qui va au terrain de la manche
## (league.pick_route, lot CH4c : boucle, parcours en ligne, route ou vélodrome ; liste du mode du parcours derrière
## « Changer de parcours ») ; « Commencer la saison » demande `league_new`.
func _handle_league(id: String, screen := LeagueViewModel.SCREEN) -> Dictionary:
	if screen == LeagueViewModel.CLASSIC_SCREEN:   # lot CH5 : date choisie, retour à l'écran de la ligue
		var day = LeagueViewModel.classic_day_of(id)
		if day is String and day == "":
			return {}
		menu.handle("Y_SHORT")   # retour à l'écran de la ligue
		league.message = "Classique : date enregistrée…" if day != null else "Classique : date retirée…"
		return {"action": "league_classic", "day": day}
	if id == LeagueViewModel.PAUSE_ID:   # lot CH8 : mettre la saison en pause ou la reprendre
		var act: Dictionary = league.pause_action()
		_refresh_league()
		return act
	if id == LeagueViewModel.NEW_ID:
		league.message = "Création de la saison…"
		return {"action": "league_new"}
	if id == LeagueViewModel.CLASSIC_DATE_ID:
		_refresh_league()
		menu.push_screen(LeagueViewModel.CLASSIC_SCREEN)
		return {}
	if id != LeagueViewModel.RUN_ID and id != LeagueViewModel.CLASSIC_RUN_ID:
		return {}
	league.classic_selected = id == LeagueViewModel.CLASSIC_RUN_ID   # lot CH5 : écran Prêt de la classique
	var rid: String = league.pick_route(routes_raw, menu.world_id, menu.route_mode_of)   # terrain de la manche (CH4c)
	ready_message = ""
	var list: Array = [{"action": "select_workout", "workout_id": null}]
	if rid != "" and rid != menu.world_id:
		menu.set_world(rid, str(_route_entry(rid).get("name", rid)))
		list.push_front({"action": "select_route", "route_id": rid})
	menu.prepare_league(league.ready(_route_entry(menu.world_id), menu.route_mode_of(menu.world_id)),
		menu.route_mode_of(menu.world_id), league.round_mode(), league.classic_selected)
	return {"action": "sequence", "list": list}
