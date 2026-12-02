extends Node3D

## Scène principale du moteur Godot : ruban de route et terrain par tronçons, caméra subjective et HUD.

# Chargement explicite : sans passer par l'éditeur, Godot ne connaît pas encore les class_name.
const IpcClientScript := preload("res://scripts/ipc_client.gd")
const RouteDataScript := preload("res://scripts/route_data.gd")
const WarmupPlan := preload("res://scripts/warmup_plan.gd")
const CameraFollowScript := preload("res://scripts/camera_follow.gd")
const CameraViews := preload("res://scripts/camera_views.gd")
const RoadBuilder := preload("res://scripts/road_builder.gd")
const RiderPose := preload("res://scripts/rider_pose.gd")
const EngineArgs := preload("res://scripts/engine_args.gd")
const DevicesViewModel := preload("res://scripts/devices_view_model.gd")
const AnimClock := preload("res://scripts/anim_clock.gd")
const RenderQuality := preload("res://scripts/render_quality.gd")
const GraphicStyle := preload("res://scripts/graphic_style.gd")
const ToonEssai := preload("res://scripts/toon_essai.gd")
const DisplayMode := preload("res://scripts/display_mode.gd")
const HudViewModel := preload("res://scripts/hud_view_model.gd")
const HudView := preload("res://scripts/hud_view.gd")
const ErgViewModel := preload("res://scripts/erg_view_model.gd")
const ThemeLoader := preload("res://scripts/theme_loader.gd")
const ThemeRenderParams := preload("res://scripts/theme_render_params.gd")
const TreeRenderer := preload("res://scripts/tree_renderer.gd")
const ForestImpostors := preload("res://scripts/forest_impostors.gd")
const OsmStreamer := preload("res://scripts/osm_streamer.gd")
const HorizonView := preload("res://scripts/horizon_view.gd")
const RoadSurface := preload("res://scripts/road_surface.gd")
const BiomeIds := preload("res://scripts/biome_ids.gd")
const SoundPlayer := preload("res://scripts/sound_player.gd")
const AudioMix := preload("res://scripts/audio_mix.gd")
const FpsCounter := preload("res://scripts/fps_counter.gd")
const WtfView := preload("res://scripts/wtf/wtf_view.gd")
const WtfHudModel := preload("res://scripts/wtf/wtf_hud_model.gd")
const WtfScene := preload("res://scripts/wtf/wtf_scene.gd")
const WtfSceneModel := preload("res://scripts/wtf/wtf_scene_model.gd")
const SurvivorHudModel := preload("res://scripts/survivor/survivor_hud_model.gd")
const SurvivorView := preload("res://scripts/survivor/survivor_view.gd")
const GpHudModel := preload("res://scripts/grandprix/gp_hud_model.gd")
const GpView := preload("res://scripts/grandprix/gp_view.gd")
const TrackHudModel := preload("res://scripts/track/track_hud_model.gd")
const TrackView := preload("res://scripts/track/track_view.gd")
## Retours et consignes communs à tous les modes (lot RT1).
const FeedbackModel := preload("res://scripts/feedback_model.gd")
const FeedbackView := preload("res://scripts/feedback_view.gd")
const RefusalModel := preload("res://scripts/refusal_model.gd")
const GpScene := preload("res://scripts/grandprix/gp_scene.gd")
const GpSoundModel := preload("res://scripts/grandprix/gp_sound_model.gd")
const GpItems := preload("res://scripts/grandprix/gp_items.gd")
const ErgView := preload("res://scripts/erg_view.gd")
const CueModel := preload("res://scripts/cue_model.gd")
const LiveCue := preload("res://scripts/live_cue.gd")
const MenuFlow := preload("res://scripts/menu_flow.gd")
const BotsViewModel := preload("res://scripts/bots_view_model.gd")
const BotsView := preload("res://scripts/bots_view.gd")
const StartWaitModel := preload("res://scripts/start_wait_model.gd")
const StartScreen := preload("res://scripts/start_screen.gd")
const AvatarModel := preload("res://scripts/avatar_model.gd")
const AvatarView := preload("res://scripts/avatar_view.gd")
const BikeLights := preload("res://scripts/bike_lights.gd")
const MoonView := preload("res://scripts/moon_view.gd")
const Fireflies := preload("res://scripts/fireflies.gd")
const EquipmentMeshes := preload("res://scripts/equipment_meshes.gd")
const WorkoutChartModel := preload("res://scripts/workout_chart_model.gd")
const WorkoutChartView := preload("res://scripts/workout_chart_view.gd")
const MenuModel := preload("res://scripts/menu_model.gd")
const KeyMap := preload("res://scripts/key_map.gd")
const MenuView := preload("res://scripts/menu_view.gd")
const PerfProbe := preload("res://scripts/perf_probe.gd")
const StallWatch := preload("res://scripts/stall_watch.gd")
const LoadGuard := preload("res://scripts/load_guard.gd")
const QualityPresets := preload("res://scripts/quality_presets.gd")
const LivingWorld := preload("res://scripts/living_world.gd")
const LivingDecor := preload("res://scripts/living_decor.gd")
const AtmosphereView := preload("res://scripts/atmosphere_view.gd")
const SkyCycle := preload("res://scripts/sky_cycle.gd")
const NightLights := preload("res://scripts/night_lights.gd")
const SeasonModel := preload("res://scripts/season_model.gd")
const VelodromeHall := preload("res://scripts/velodrome_hall.gd")
const SegmentMarkers := preload("res://scripts/segment_markers.gd")
const SegmentMarkersModel := preload("res://scripts/segment_markers_model.gd")
const SegmentHudModel := preload("res://scripts/segment_hud_model.gd")
const RogueHost := preload("res://scripts/rogue/rogue_host.gd")
const EventSoundsModel := preload("res://scripts/event_sounds_model.gd")
const BotMovesModel := preload("res://scripts/bot_moves_model.gd")
const PhotoMomentsModel := preload("res://scripts/photo_moments_model.gd")
const WtfSoundModel := preload("res://scripts/wtf/wtf_sound_model.gd")
const LiveWorld := preload("res://scripts/live_world.gd")
const JunctionView := preload("res://scripts/junction_view.gd")
const MinimapView := preload("res://scripts/minimap_view.gd")
const MinimapModel := preload("res://scripts/minimap_model.gd")
const WorldMenuView := preload("res://scripts/world_menu_view.gd")
const BgTasks := preload("res://scripts/bg_tasks.gd")
const ShaderWarm := preload("res://scripts/shader_warm.gd")
const GraphicsCatalog := preload("res://scripts/graphics_catalog.gd")
const GraphicsPrep := preload("res://scripts/graphics_prep.gd")

const DEMO_ROUTE_ID := "demo"
const OW_PREFIX := "ow:"
## Colonnes du profil d'altitude de la carte de détail des menus (parcours entier).
const ROUTE_PROFILE_COLUMNS := 120
## Points du profil d'un segment dans la carte des records (lot N20).
const SEGMENT_PROFILE_COLUMNS := 60
const DEMO_WORLD := "res://demo/demo.world"
const ERROR_MIN_S := 5.0
const TEST_CAM_PERIOD_US := 50_000   # journal de la caméra à 20 Hz en mode test
## Décor en fond des menus (lot N6) : caméra lente le long du parcours choisi (ou de la démo).
const MENU_CAMERA_MPS := 4.0
## Code de sortie de l'engine qui demande au lanceur `openride` de tout relancer (nouveaux appareils
## enregistrés, lot N13) ; voir core/src/openride_core/launcher.py.
const EXIT_RELAUNCH := 64
## Code de sortie « relancer en session simulée » (menu « Session simulée »).
const EXIT_SIM := 65
const QUIT_TASKS_MAX_S := 8.0   # attente des tâches de fond à la fermeture (bg_tasks.gd, lot X58)

@onready var ipc: Node = $IpcClient
@onready var camera: Camera3D = $Camera3D
@onready var streamer: Node3D = $WorldStreamer
@onready var world_env: WorldEnvironment = $WorldEnvironment
@onready var sun: DirectionalLight3D = $DirectionalLight3D
@onready var banner: Label = $HUD/Banner
@onready var hud: CanvasLayer = $HUD

var route
var routes_dir: String = ""
var follow = CameraFollowScript.new()
var session_state: String = ""
## Préparation des graphismes en cours (lot PG1, graphics_prep.gd) : la scène du parcours attend sa fin.
var _graphics_prep = null
var _first_state_logged := false
var _route_id_requested = null
## Profil d'altitude du dernier parcours chargé, pour la carte de détail des menus : {id, profile}.
var _route_profile := {}
var _menu_dirty := false   # contenu du menu à redessiner à la prochaine image (_flush_menu)
## Mises à jour du menu depuis la dernière ligne [perf-menu] (toutes les 30 s, avec [perf-rendu]).
var _menu_perf := {"n": 0, "total_ms": 0.0, "max_ms": 0.0, "screen": ""}
## Monde ouvert (lot W10) : suit les révisions du monde que le générateur prolonge ; inactif hors monde ouvert.
var live_world = LiveWorld.new()
## Panneau du carrefour et attributions (lot W12) ; null avant _ready.
var junction_view = null
var minimap_view = null          # mini-carte du monde ouvert (lot W24)
var _ow_start_args = null         # arguments du dernier start_open_world envoyé (but de la mini-carte)
var _minimap_goal := {}           # but de la mini-carte dans le repère du monde, recalculé à chaque route
var _minimap_goal_route: Array = []
var _minimap_zoom := -1           # indice de MinimapModel.ZOOM_TEXTS ; -1 : pas encore lu (user://mini_carte.json)
const MINIMAP_FILE := "user://mini_carte.json"
## Menu « Monde ouvert » (lot W11) : globe, carte, préchargement ; caché hors de ce menu.
var world_menu_view = null
## Chargement de parcours en tâche de fond : {id, route, path, ok, task}.
var _route_job: Dictionary = {}
## Préchauffage unique (lot PI2) : une étape par image, dès le chargement du parcours.
var _warmup = WarmupPlan.new()
## Chargement d'un parcours en étapes (lot AC5) : une par image, comme le préchauffage, au lieu d'une seule image
## de 180 à 220 ms (banc PC de la PR #981 : vidage du monde, streamer, ciel, décor, portiques, menu).
var _load_plan = WarmupPlan.new()
var _load_job: Dictionary = {}       # chargement dont les étapes sont en cours
var _load_phases: Dictionary = {}    # durées des étapes pour la ligne « Phases du chargement »
var _load_world_pending := false     # étapes en cours, monde du nouveau parcours pas encore posé (streamer)
var _menu_frame_ms := 0.0             # affichage du menu dans l'image (_flush_menu) : image déjà chargée (lot AC5)
var _wtf_warm_queued := false
var _quit_ms := -1   # heure de la demande de fermeture (_quit), pour les étapes de la fermeture dans le journal
var _quit_code := 0
var _test_cam_last_us := 0
## Instant (µs) auquel la caméra de l'image a été placée : heure de la pose capturée (`camera_clock_s` des
## captures de test). `ticks_ms`, pris après l'écriture du PNG, s'en écarte d'une à deux images en Vulkan logiciel.
var _camera_clock_us := 0
var _test_cam_last_s := NAN
## Scène figée des tests graphiques (message `_test` « freeze », lot X20) : instant imposé au décor, NAN sinon.
var _freeze_t := NAN

var erg_view = ErgViewModel.new()
## Bandeau et histogramme ERG (lot N7), dans le HUD.
var erg_panel = null
## Compteur d'images/s du HUD (réglage `render.fps`, caché par défaut).
var fps_counter = null
## Habillage du mode « What the fuck » (lot WTF7) : bandeau, cartes, Katamari, horloge.
var wtf_view = null
## Gags en 3D du mode « What the fuck » (lots WTF5 et WTF6) : objets sur la route, voile, caméras, soleil.
var wtf_scene = null
## Dernier survivant (lots DS5 et DS6) : modèle du HUD (bloc, liste, bandeaux, arches à dessiner) et sa vue.
var survivor_hud = SurvivorHudModel.new()
var survivor_view = null
## Grand Prix des objets (lot GP8) : modèle du HUD (case d'objet, place, bande de course, voies, avertissements) et sa vue.
var gp_hud = GpHudModel.new()
var gp_view = null
var track_hud = TrackHudModel.new()
var track_view = null
var feedback = FeedbackModel.new()
var refusals = RefusalModel.new()   # refus expliqués (lot RT4) : appui sans effet, bonus refusé, trainer perdu
var feedback_view = null
## Grand Prix des objets en 3D (lot GP7) : boîtes, objets, effets sur les coureurs, onomatopées ; et ses sons.
var gp_scene = null
var gp_sounds = GpSoundModel.new()
## Garde-fou de charge (lot Y6) : coupe les effets les plus chers quand la carte graphique sature.
var load_guard = LoadGuard.new({}, false)
var overlay_layer: CanvasLayer = null   # compteur d'images/s, hors du HUD classique
var _beep_player: AudioStreamPlayer
var sound_player = null
var _quality_name: String = "low"
## Style graphique (lot CS1, réglage `render.style`) : `realistic` tant que le core n'a rien envoyé.
var _style_name: String = GraphicStyle.DEFAULT_STYLE
var _visual_grade_scale: float = 1.0   # exagération visuelle du relief (--visual-grade, lots Q2 et Y15)
var _base_fov := 65.0                  # champ de vision de la scène, avant la respiration selon la pente (lot Y15)
var _theme_name: String = "default"
var _display_name: String = DisplayMode.DEFAULT   # mode d'affichage en place (--display, puis le menu)
## Vues de caméra (lot V12) : modèle (camera_views.gd) et dernière valeur de render.camera reçue du core.
var camera_views = CameraViews.new()
var _camera_setting := ""
var _gravel_setting := ""    # dernières valeurs de gravel.mode et render.biome reçues du core (lot U16)
var _biome_setting := ""
## Jour et nuit, saisons (lot P19) : réglages `render.day_night` et `render.seasons` reçus du core (coupés par
## défaut), état recalculé au plus une fois par CYCLE_PERIOD_S.
const CYCLE_PERIOD_S := 1.0
var _day_mode := "off"
var _season_mode := "off"
var _month_setting := "pc"   # render.month (lot U13b) : date du PC ou mois choisi
var _random_season := ""     # saison tirée du mode `random` (lot U13b) ; vide : à tirer (parcours chargé)
var _cycle_at := -INF
var _season_applied := {}
var _cycle_test := {}   # message de test « sky_cycle » : heure fixe (`hour`) et date (`date`) imposées
var _display_setting := ""   # dernière valeur de render.display reçue du core (vide avant la première liste)
var _frame_times: Array[float] = []
var _last_perf_log_us: int = 0
## Sonde de performance (lot X13), active avec --perf-probe=FICHIER.csv.
var _probe = PerfProbe.new()
var _stall_watch = StallWatch.new()   # gels du fil principal nommés dans le journal (lot GL2)
var _perf_prev_us := 0                # image précédente, temps réel de [perf-rendu] (lot GL2)
## Départ au pédalage (lot O36) : décor du départ prêt, commande `scene_ready`, bandeau de l'attente.
var _start_wait = StartWaitModel.new()
const ROGUE_SCENE_ID := "rogue"   # `scene_ready.route_id` de la scène du Cyber-Rogue (lot Y20)
var start_screen: Control = null   # écran d'attente « Start your engines » (start_screen.gd)
var _was_start_waiting := false
var _dir := 1                  # sens de la dernière trame (lot N26 : demi-tour automatique au bout du parcours)
var _bias_locked := false     # test de FTP : + et − bloqués pendant la rampe (rappel à l'entrée)
var _route_loaded_id := ""   # parcours affiché (chargé par _poll_route_job), "" avant le premier

const BEEPS := {
	"PLUS_SHORT": [[880.0, 0.08]],
	"MINUS_SHORT": [[440.0, 0.08]],
	"PLUS_LONG": [[660.0, 0.10], [990.0, 0.14]],
	"MINUS_LONG": [[550.0, 0.10], [330.0, 0.14]],
	"A_SHORT": [[880.0, 0.08]],
	"A_LONG": [[660.0, 0.10], [990.0, 0.14]],
	"Y_SHORT": [[550.0, 0.10], [330.0, 0.14]],
	"Y_LONG": [[660.0, 0.10], [440.0, 0.10], [660.0, 0.14]],
	"LEFT_SHORT": [[440.0, 0.08]],
	"RIGHT_SHORT": [[880.0, 0.08]],
	"UP_SHORT": [[880.0, 0.08]],
	"DOWN_SHORT": [[440.0, 0.08]],
	"Z_SHORT": [[880.0, 0.08]],
	"Z_LONG": [[660.0, 0.10], [990.0, 0.14]],
}
const BEEP_LEVEL := 0.3
## Durées d'affichage du rappel des commandes en séance et de l'explication d'un appui ambigu.
const CONTROLS_HINT_S := 10.0
const PRESS_HINT_S := 4.0
const LATENCY_WAIT_MS := 2000   # appui suivi (lot X7) : changement du HUD attendu au plus 2 s
## Bip de changement de bloc ERG à T − 3 s (lot N7) : une seule note, plus aiguë, plus longue et plus
## forte que les bips d'appui, pour passer au-dessus du vent et de la roue libre (SoundPlayer).
const ERG_BEEP := [[1320.0, 0.30]]
const ERG_BEEP_LEVEL := 0.6
## Consignes d'essai (cue_model.gd) : deux notes montantes, aussi fortes que le bip ERG.
const CUE_BEEP := [[880.0, 0.15], [1320.0, 0.25]]

var _cues = CueModel.new()
## Consigne en direct du guide des essais physiques (live_cue.gd, lot EP3) : bandeau seul, la voix et les sons
## viennent du guide.
var _live_cue = LiveCue.new()
## Menus (lot N6) : déroulé (menu_flow.gd) et affichage (menu_view.gd), plein écran sur une couche
## au-dessus du HUD, qui est caché pendant un menu (lot « présentation des menus »).
var menu_flow = MenuFlow.new()
## Touche simulée tenue (_test_key, lot ML2) : messages de test en attente de son relâchement, durée demandée par touche.
var _test_key_held := false
var _test_queue: Array = []
var _test_hold_s := {}
## Clavier = Click (lot O17) : touche et durée d'appui vers événement du Click.
var key_map = KeyMap.new()
## Bots à l'écran (lot O7) : modèle (écarts, visibilité) et silhouettes sur la route.
var bots_model = BotsViewModel.new()
var bots_view: Node3D
var _bots_frame := -10             # dernière image où _process a placé les bots (s lissé de la caméra)
## Avatar du cycliste (lot V6) : modèle sans nœud (pédalier, danseuse) et vue ; caché en vue subjective, la
## seule caméra du jeu avant le lot V12. `_avatar_cam` : caméra de contrôle du banc visuel (« follow »,
## « side » ou « » sans), qui montre l'avatar sans changer la caméra du jeu.
var avatar_model = AvatarModel.new()
var avatar_view: Node3D
var bike_lights: Node3D = null   # lot P35 : phare et feu arrière du joueur, la nuit
var moon_view: MeshInstance3D = null   # lot P35 : lune avec sa phase, la nuit
var fireflies: GPUParticles3D = null   # lot P35 : lucioles des nuits douces
var _avatar_cam := ""
## Courbes de la séance (lot O14) : un modèle, deux vues (bandeau ERG, panneau SIM), taille par réglage.
var chart_model = WorkoutChartModel.new()
var chart_sim = null
var chart_mode := "hidden"   # jusqu'au hello_ack (core sans le champ : histogramme ERG de N7)
var _chart_workout := ""
var _chart_points := 0
var menu_view = null
var menu_layer: CanvasLayer = null
var _last_state: Dictionary = {}
var _latency_waiting: Array = []   # [identifiant, signature du HUD à la réception, heure ms] (lot X7)
var _menu_s := 0.0
## Décor vivant, première vague (lot P16) : vent, arbres et herbe, nuages, fonds sonores.
var living_world = null
var _theme_dict: Dictionary = {}   # thème courant, pour le décor vivant
var _living_enabled := true
## Décor vivant, deuxième vague (lot P17) : météo, animaux, éoliennes, véhicules, bord de route, foule.
var living_decor = null
## Salle couverte du vélodrome (lot VD5), posée sur une piste seulement.
var velodrome_hall = null
var _cfg_crowd_all_climbs := false   # --crowd=all : spectateurs sur toutes les montées (bancs, lot Y21)
## Ciel, brouillard et soleil, atmosphère du biome sous la caméra (atmosphere_view.gd, lots U10 et U17).
var atmosphere_view = AtmosphereView.new()
## Série T (lot T8) : lignes, portiques et panneaux des segments, arches de bonus.
var segment_markers = null
## Série T (lot T9) : blocs segment et bonus du HUD.
var segment_hud = SegmentHudModel.new()
## Jingles des événements du parcours (lot T17) : sommet, sprint, arche, fin de séance.
var event_sounds = EventSoundsModel.new()
var bot_moves = BotMovesModel.new()   # lot BA1 : gestes des bots voisins, en mots et en son
## Photos automatiques à l'arrivée et aux records (photo_moments_model.gd, réglage `render.auto_photos`).
var photo_moments = PhotoMomentsModel.new()
var wtf_sounds = WtfSoundModel.new()   # sons des gags du mode WTF (lot WTF7)
var _beep_until_s := -INF
## Série R (lot R10) : scène du mode Cyber-Rogue, instanciée quand `state.mode` vaut « ROGUE ».
var rogue_host = RogueHost.new()


func _ready() -> void:
	# Revue E1-03 : la fermeture de la fenêtre (Alt+F4, bouton du gestionnaire de fenêtres) passe par _quit, comme
	# le menu : tâches de fond attendues, ligne ENGINE_DONE pour le lanceur, puis OS.kill (lot X58).
	get_tree().set_auto_accept_quit(false)
	if ipc.bind_failed:
		ipc.quit_handled = true
		_quit(1)   # port des trames pris (contrat §2) : même séquence d'arrêt
		return
	var cfg := EngineArgs.current()
	routes_dir = cfg["routes_dir"]
	if cfg.get("sim_session", false):
		menu_flow.menu.set_sim_session(true)
	if cfg["test_mode"]:
		Engine.max_fps = 60   # sans écran, le rendu n'est pas limité par la synchronisation verticale
	_quality_name = str(cfg.get("quality", RenderQuality.DEFAULT_PRESET))
	camera_views.set_view(str(cfg.get("camera", CameraViews.DEFAULT_VIEW)), -1.0, "--camera")
	camera_views.far_height_m = float(cfg.get("camera_height", CameraViews.FAR_HEIGHT_M))
	_display_name = str(cfg.get("display", DisplayMode.DEFAULT))
	DisplayMode.apply(_display_name)
	print("Mode d'affichage : ", _display_name)
	_visual_grade_scale = float(cfg.get("visual_grade", EngineArgs.DEFAULT_VISUAL_GRADE))
	_base_fov = camera.fov
	if str(cfg.get("perf_probe", "")) != "":
		_probe.open(str(cfg["perf_probe"]), get_viewport(), _quality_name)
	# Lot GL2 : un fil surveille le battement de chaque image ; le rendu nomme ses deux moments.
	RenderingServer.frame_pre_draw.connect(func(): StallWatch.step("rendu de l'image"))
	RenderingServer.frame_post_draw.connect(func(): StallWatch.step("après le rendu"))
	_stall_watch.start()
	_living_enabled = bool(cfg.get("living", true))
	streamer.culling = bool(cfg.get("culling", false))
	_cfg_crowd_all_climbs = bool(cfg.get("crowd_all_climbs", false))
	streamer.test_log = bool(cfg["test_mode"])
	streamer.forced_biome = str(cfg.get("biome", "auto"))
	streamer.texture_level = str(cfg.get("texture_level", "auto"))
	if streamer.tree_renderer == null:
		var tree_rend = TreeRenderer.new()
		tree_rend.name = "TreeRenderer"
		streamer.add_child(tree_rend)
		streamer.tree_renderer = tree_rend
	if streamer.forest_impostors == null:
		var forest = ForestImpostors.new()
		forest.name = "ForestImpostors"
		forest.enabled = bool(cfg.get("forest", true))
		streamer.add_child(forest)
		streamer.forest_impostors = forest
	print("Forêts lointaines : ", "actives" if streamer.forest_impostors.enabled else "coupées")
	if streamer.horizon_view == null:
		var horizon = HorizonView.new()
		horizon.name = "HorizonView"
		horizon.enabled = bool(cfg.get("horizon", true))
		streamer.add_child(horizon)
		streamer.horizon_view = horizon
		horizon.setup(world_env.environment, sun)
	if streamer.shader_warm == null and bool(cfg.get("shader_warm", true)):
		var warm = ShaderWarm.new()   # premier affichage à froid (lot AC6) : une doublure de shader par image
		warm.name = "ShaderWarm"
		warm.active = session_state != "RUNNING"   # séance déjà partie (reprise, tour visuel) : rien de retenu
		streamer.add_child(warm)
		streamer.shader_warm = warm
		var catalog = GraphicsCatalog.new()   # lot PG1 : recette de chaque objet vu, pour la préparation suivante
		if str(cfg.get("graphics_catalog_dir", "")) != "":
			catalog.dir = str(cfg["graphics_catalog_dir"])
		catalog.load_index()
		warm.catalog = catalog
		if bool(cfg.get("graphics_prep", true)) and GraphicsPrep.needed():
			var prep = GraphicsPrep.new()   # premier lancement (lot PG1) : tout le catalogue, une doublure par image
			prep.name = "GraphicsPrep"
			prep.warm = warm
			add_child(prep)
			prep.start(GraphicsCatalog.list_paths())   # chargées une par image (banc r1097)
			_graphics_prep = prep
	if streamer.osm_streamer == null:
		var osm_st = OsmStreamer.new()
		osm_st.name = "OsmStreamer"
		streamer.add_child(osm_st)
		streamer.osm_streamer = osm_st
		osm_st.shader_warm = streamer.shader_warm   # lot AC6 : tronçons OSM comme les tuiles
	if sound_player == null:
		sound_player = SoundPlayer.new()
		sound_player.name = "SoundPlayer"
		add_child(sound_player)
		if streamer.osm_streamer != null:
			streamer.osm_streamer.sound_player = sound_player
	RenderQuality.apply_preset(_quality_name, camera, sun, world_env.environment, get_viewport(), streamer)
	_apply_style()
	if ToonEssai.attach(camera) != null:   # essais de rendu du dessin animé (lot CS0), jamais sans OPENRIDE_RENDER_DIAG
		print("Essai de rendu : dessin animé ", ToonEssai.wanted())
	load_guard = LoadGuard.new(QualityPresets.image(_quality_name), bool(cfg["load_guard"]), _forward_plus())
	if load_guard.enabled:   # temps GPU de la vue lu à chaque image
		RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	print("Garde-fou de charge : ", "actif" if load_guard.enabled else "coupé")
	streamer.osm_streamer.set_preset(_quality_name)
	atmosphere_view.name = "AtmosphereView"
	add_child(atmosphere_view)
	atmosphere_view.quality = _quality_name
	atmosphere_view.setup(world_env.environment, sun)
	atmosphere_view.set_world(_theme_dict, null, null, false)
	_report_quality(_quality_name, "cli" if _quality_from_cli() else "defaut")
	# Le moteur Compatibility (OpenGL, GPU modestes, tests sous Xvfb) dessine le PhysicalSkyMaterial
	# presque noir : ciel procédural aux couleurs du ciel d'E1 à la place.
	if RenderingServer.get_rendering_device() == null:   # Compatibility : pas de RenderingDevice
		var sky_mat := ProceduralSkyMaterial.new()
		sky_mat.sky_top_color = Color(0.38, 0.65, 0.98)
		sky_mat.sky_horizon_color = Color(0.65, 0.75, 0.85)
		world_env.environment.sky.sky_material = sky_mat
	_apply_theme(str(cfg.get("theme", "default")))
	living_world = LivingWorld.new()
	living_world.name = "LivingWorld"
	add_child(living_world)
	living_world.configure(_quality_name, _living_enabled, _theme_dict, world_env.environment, sound_player,
		streamer.osm_streamer, streamer.tree_renderer)
	living_world.terrain_material = streamer.get("_terrain_material")
	living_decor = LivingDecor.new()
	living_decor.name = "LivingDecor"
	add_child(living_decor)
	living_decor.living_world = living_world
	living_decor.crowd_all_climbs = bool(_cfg_crowd_all_climbs)
	living_decor.configure(_quality_name, _living_enabled, _theme_dict, world_env.environment, sound_player, streamer)
	atmosphere_view.living_decor = living_decor
	living_decor.set_fog_base(world_env.environment)
	velodrome_hall = VelodromeHall.new()
	velodrome_hall.name = "VelodromeHall"
	add_child(velodrome_hall)
	bots_view = BotsView.new()
	bots_view.set_quality(_quality_name)
	add_child(bots_view)
	avatar_view = AvatarView.new()
	add_child(avatar_view)
	bike_lights = BikeLights.new()
	add_child(bike_lights)
	moon_view = MoonView.new()
	add_child(moon_view)
	fireflies = Fireflies.new()
	add_child(fireflies)
	fireflies.set_preset(QualityPresets.applied_name(_quality_name))
	_configure_avatar()
	segment_markers = SegmentMarkers.new()
	segment_markers.name = "SegmentMarkers"
	add_child(segment_markers)
	gp_scene = GpScene.new()
	gp_scene.set_quality(_quality_name)
	add_child(gp_scene)
	print("Décor vivant : %s (préréglage %s)" % ["actif" if _living_enabled else "coupé (rendu 1.0)", _quality_name])
	ipc.state_received.connect(_on_state_received)
	ipc.room_received.connect(rogue_host.on_room)
	ipc.loot_received.connect(rogue_host.on_loot)
	ipc.input_event_received.connect(_on_input_event)
	ipc.latency_input_received.connect(_on_latency_input)
	ipc.hello_ack_received.connect(_on_hello_ack)
	ipc.garage_received.connect(_on_garage)
	ipc.xp_result_received.connect(_on_xp_result)
	ipc.progression_received.connect(_on_progression)
	ipc.profiles_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_profiles(msg)
		_refresh_menu())
	ipc.profile_backups_received.connect(func(msg: Dictionary) -> void:   # lot SV1
		menu_flow.on_profile_backups(msg)
		_refresh_menu())
	ipc.interrupted_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_interrupted(msg)
		_refresh_menu())
	ipc.contents_received.connect(func(msg: Dictionary) -> void:
		_run_menu_action(menu_flow.on_contents(msg))
		_refresh_menu())
	ipc.diagnostic_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_diagnostic(msg)
		_refresh_menu())
	ipc.error_received.connect(_on_core_error)
	ipc.shutdown_received.connect(_on_core_shutdown)
	ipc.core_lost.connect(_on_core_lost)
	ipc.core_returned.connect(_on_core_returned)
	ipc.command_failed.connect(_on_command_failed)
	ipc.test_message_received.connect(_on_test_message)
	ipc.segment_result_received.connect(func(msg: Dictionary) -> void:
		if segment_hud.on_result(msg, Time.get_ticks_msec() / 1000.0):
			print("Segment terminé : %s en %s s" % [msg.get("segment_id", "?"), msg.get("time_s", "?")])
			ipc.test_log("segment_result id=%s" % msg.get("segment_id", "?"))
			_play_event(event_sounds.on_segment_result(msg))
			photo_moments.on_segment_result(msg, Time.get_ticks_msec() / 1000.0))
	ipc.gp_hit_received.connect(func(msg: Dictionary) -> void:
		if gp_scene != null and gp_scene.on_hit(msg, Time.get_ticks_msec() / 1000.0):
			ipc.test_log("gp_hit item=%s target=%s" % [msg.get("item", "?"), msg.get("target", "?")])
			_play_event(GpSoundModel.on_hit(msg))
			_play_gp_bot_sound(GpSoundModel.bot_hit(msg), str(msg.get("target", ""))))
	ipc.gp_event_received.connect(func(msg: Dictionary) -> void:   # révision 1.32 (lot GPO1) : tous les coureurs
		if gp_scene != null and gp_scene.on_event(msg, Time.get_ticks_msec() / 1000.0):
			ipc.test_log("gp_event kind=%s item=%s rider=%s" % [msg.get("kind", "?"), msg.get("item", "?"), msg.get("rider", "?")])
			_play_gp_bot_sound(GpSoundModel.on_event(msg), str(msg.get("rider", ""))))
	ipc.elimination_received.connect(func(msg: Dictionary) -> void:
		var now_s := Time.get_ticks_msec() / 1000.0
		var jingles: Array = feedback.push_all(survivor_hud.on_elimination(msg, now_s), now_s)   # lot RT1
		if not jingles.is_empty():
			print("Élimination : arche %s, %s" % [msg.get("arch", "?"), msg.get("rider", "?")])
			ipc.test_log("elimination arch=%s rider=%s" % [msg.get("arch", "?"), msg.get("rider", "?")])
		for j in jingles:
			_play_event(j))
	banner.changed.connect(func(text: String) -> void:
		ipc.test_log("banner text=" + text.replace("\n", " | ")))
	var gen := AudioStreamGenerator.new()
	gen.mix_rate = 44100.0
	gen.buffer_length = 0.6
	_beep_player = AudioStreamPlayer.new()
	_beep_player.stream = gen
	_beep_player.bus = AudioMix.bus(AudioMix.EVENTS)
	add_child(_beep_player)
	_beep_player.play()
	# Le bandeau passe sous le panneau central du HUD (montée, problème signalé) pour ne jamais le recouvrir.
	var center: Control = hud.panel_center
	var place_banner := func() -> void: banner.offset_top = center.get_global_rect().end.y + banner.MARGIN / 2.0
	center.resized.connect(place_banner)
	get_viewport().size_changed.connect(place_banner)
	place_banner.call()
	erg_panel = ErgView.new()
	hud.add_child(erg_panel)
	var chart_erg = WorkoutChartView.new()
	chart_erg.model = chart_model
	erg_panel.set_chart(chart_erg, chart_mode)
	chart_sim = WorkoutChartView.new()
	chart_sim.model = chart_model
	chart_sim.anchor_top = 1.0
	chart_sim.anchor_bottom = 1.0
	chart_sim.anchor_right = 1.0
	# Entre les colonnes du HUD, en bas de l'écran (le profil d'altitude est sous la colonne de droite).
	var chart_x := HudView.TOP_MARGIN + HudView.COLUMN_W + HudView.TOP_MARGIN
	chart_sim.offset_left = chart_x
	chart_sim.offset_right = -chart_x
	chart_sim.offset_bottom = -HudView.SCREEN_BOTTOM
	chart_sim.offset_top = chart_sim.offset_bottom - 120.0
	chart_sim.visible = false
	hud.add_child(chart_sim)
	junction_view = JunctionView.new()
	hud.add_child(junction_view)
	minimap_view = MinimapView.new()
	hud.add_child(minimap_view)
	world_menu_view = WorldMenuView.new()
	hud.add_child(world_menu_view)
	# Compteur d'images/s sur sa propre couche, au niveau du HUD : il reste affiché pendant une run Cyber-Rogue,
	# où le HUD classique est caché, et se cache avec lui sous un menu plein écran.
	overlay_layer = CanvasLayer.new()
	overlay_layer.name = "OverlayLayer"
	overlay_layer.layer = hud.layer
	add_child(overlay_layer)
	fps_counter = FpsCounter.new()
	overlay_layer.add_child(fps_counter)
	wtf_view = WtfView.new()
	hud.add_child(wtf_view)
	survivor_view = SurvivorView.new()
	hud.add_child(survivor_view)
	gp_view = GpView.new()
	hud.add_child(gp_view)
	track_view = TrackView.new()
	hud.add_child(track_view)
	feedback_view = FeedbackView.new()   # au-dessus des vues des modes (lot RT1)
	hud.add_child(feedback_view)
	wtf_scene = WtfScene.new()
	add_child(wtf_scene)
	ipc.world_menu_received.connect(_on_world_menu_received)
	ipc.world_status_received.connect(func(msg: Dictionary) -> void: _world_menu_status(msg))
	menu_layer = CanvasLayer.new()
	menu_layer.name = "MenuLayer"
	menu_layer.layer = hud.layer + 1
	add_child(menu_layer)
	menu_view = MenuView.new()
	menu_layer.add_child(menu_view)
	start_screen = StartScreen.new()
	start_screen.name = "StartScreen"
	menu_layer.add_child(start_screen)
	banner.reparent(menu_layer)   # le bandeau reste lisible au-dessus du menu, HUD caché ou non
	world_menu_view.reparent(menu_layer)   # menu du globe plein écran, HUD caché derrière lui (lot O22)
	menu_view.item_clicked.connect(func(item_id: String) -> void:
		# Clic sur un élément : focus dessus puis validation, comme un appui long sur A.
		print("Souris : clic sur ", item_id)
		if menu_flow.is_visible() and menu_flow.menu.focus_item(item_id):
			var ev: String = menu_flow.click_event()   # grille du nom du profil : le clic écrit la lettre (MJ8)
			_play_tones(BEEPS[ev], BEEP_LEVEL)
			_menu_event(ev))
	menu_view.mouse_event.connect(func(ev: String) -> void:
		print("Souris : ", ev)
		if menu_flow.is_visible():
			_play_tones(BEEPS[ev], BEEP_LEVEL)
			_menu_event(ev))
	ipc.routes_received.connect(func(items: Array, _msg: Dictionary) -> void:
		menu_flow.set_routes(items)
		_refresh_menu())
	ipc.workouts_received.connect(func(items: Array, _msg: Dictionary) -> void:
		menu_flow.set_workouts(items)
		if erg_panel != null and erg_panel.has_method("set_profiles"):
			erg_panel.set_profiles(items)
		_refresh_menu())
	ipc.list_failed.connect(func(list_name: String, _message: String) -> void:
		menu_flow.list_failed(list_name)
		_refresh_menu())
	ipc.scan_results_received.connect(func(msg: Dictionary) -> void:
		ipc.test_log("scan_results done=%s items=%d plus=%s" % [str(msg.get("done", false)),
				(msg.get("items", []) as Array).size() if msg.get("items") is Array else 0, str(msg.get("plus_address"))])
		menu_flow.on_scan_results(msg)
		_refresh_menu())
	ipc.settings_received.connect(_on_settings)
	ipc.route_imports_received.connect(func(items: Array, _msg: Dictionary) -> void:
		menu_flow.set_route_import_candidates(items)
		_refresh_menu())
	ipc.route_import_status_received.connect(func(msg: Dictionary) -> void:
		ipc.test_log("route_import_status state=%s route=%s" % [str(msg.get("state", "")), str(msg.get("route_id", ""))])
		if menu_flow.on_route_import_status(msg):
			ipc.list_routes()   # parcours prêt : nouvelle liste, focus dessus à son arrivée
		_refresh_menu())
	ipc.workout_saved_received.connect(func(msg: Dictionary) -> void:
		ipc.test_log("workout_saved id=%s" % str(msg.get("workout_id", "")))
		if menu_flow.on_workout_saved(msg):
			ipc.list_workouts()
		_refresh_menu())
	ipc.plans_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_plans(msg)
		_refresh_menu())
	ipc.history_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_history(msg)
		_refresh_menu())
	ipc.history_session_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_history_session(msg)
		_refresh_menu())
	ipc.power_curve_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_power_curve(msg)
		_refresh_menu())
	ipc.collection_received.connect(func(msg: Dictionary) -> void:
		_run_menu_action(menu_flow.on_collection(msg)))
	ipc.league_received.connect(func(msg: Dictionary) -> void:   # ligue d'hiver (lot CH4a)
		menu_flow.on_league(msg)
		_refresh_menu())
	ipc.coach_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_coach(msg)
		_refresh_menu())
	ipc.bots_preview_received.connect(func(msg: Dictionary) -> void:   # lot GP-niv : ligne « Bots » de l'écran Prêt
		menu_flow.on_bots_preview(msg)
		_refresh_menu())
	ipc.wtf_rules_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_wtf_rules(msg)
		_refresh_menu())
	ipc.mode_options_received.connect(func(msg: Dictionary) -> void:
		menu_flow.on_mode_options(msg)
		_refresh_menu())
	ipc.command_acked.connect(func(cmd_name: String, _cmd_id: int) -> void:
		menu_flow.on_command_acked(cmd_name)
		_refresh_menu())


## Qualité réellement appliquée (lot X32) : ligne toujours écrite, ligne de test pour les bancs
## (engine/tests/quality_guard.py) et préréglage noté dans la sonde de performance (lot X13).
func _report_quality(requested: String, source: String) -> void:
	print("Qualité appliquée : %s (demandée %s, source %s)" % [_quality_name, requested, source])
	ipc.test_log("quality applied=%s requested=%s source=%s" % [_quality_name, requested, source])
	_probe.preset = _quality_name


## Vrai si --quality figure dans les arguments de l'engine (sinon, valeur par défaut d'engine_args.gd).
static func _quality_from_cli() -> bool:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--quality="):
			return true
	return false


## Réglages reçus du core (lot O4) : menu mis à jour ; qualité, niveau des textures, thème et mode d'affichage
## appliqués tout de suite, volumes aux bus audio (audio_mix.gd), compteur d'images/s et jauge d'abri montrés ou cachés.
## Style graphique (lot CS1) par-dessus le préréglage : la saturation que RenderQuality vient de poser (essais
## de rendu compris) est gardée en réaliste et remplacée en dessin animé. À rappeler après chaque apply_preset.
func _apply_style() -> void:
	GraphicStyle.apply(_style_name, world_env.environment, RenderQuality.look_saturation())


func _on_settings(msg: Dictionary) -> void:
	menu_flow.on_settings(msg)
	_run_menu_action(menu_flow.take_power_refresh())   # FTP acceptée dans « Ma puissance » : courbe redemandée (lot PP3)
	AudioMix.apply_settings(menu_flow.settings.items)
	fps_counter.measure_kept = _probe.is_open() or load_guard.enabled
	fps_counter.set_mode(str(menu_flow.settings.item(FpsCounter.SETTING_KEY).get("value", "off")))
	photo_moments.enabled = str(menu_flow.settings.item(PhotoMomentsModel.SETTING_KEY).get("value", "on")) != "off"
	var style := str(menu_flow.settings.item(GraphicStyle.SETTING_KEY).get("value", _style_name))
	var style_changed := style != _style_name and GraphicStyle.is_valid(style)
	if style_changed:
		_style_name = style
		print("Style graphique : ", _style_name)
		ipc.test_log("style applied=%s" % _style_name)
		_apply_style()
	var q := str(menu_flow.settings.item("render.quality").get("value", _quality_name))
	if q != _quality_name and q in EngineArgs.VALID_QUALITIES:
		_quality_name = q
		RenderQuality.apply_preset(_quality_name, camera, sun, world_env.environment, get_viewport(), streamer)
		_apply_style()
		load_guard.reset(QualityPresets.image(_quality_name), _forward_plus())
		fps_counter.shed = ""
		atmosphere_view.set_quality(_quality_name)
		if fireflies != null:
			fireflies.set_preset(QualityPresets.applied_name(_quality_name))
		if velodrome_hall != null:
			velodrome_hall.set_quality(_quality_name)
		_apply_indoor()
		bots_view.set_quality(_quality_name)
		if gp_scene != null:
			gp_scene.set_quality(_quality_name)
		if living_decor != null and living_decor.cyclists_view != null:
			living_decor.cyclists_view.set_quality(_quality_name)
		if streamer.tree_renderer != null:
			streamer.tree_renderer.set_preset(_quality_name)
		if streamer.osm_streamer != null:
			streamer.osm_streamer.set_preset(_quality_name)
		_report_quality(q, "reglage")
	elif q != _quality_name:
		_report_quality(q, "reglage")   # valeur inconnue : la qualité appliquée ne change pas, et le journal le dit
	var tl := str(menu_flow.settings.item("render.texture_level").get("value", streamer.texture_level))
	if tl in EngineArgs.VALID_TEXTURE_LEVELS:
		streamer.texture_level = tl   # niveau des textures imposé (lot P20) ; rien n'est rechargé s'il ne change pas
	var th := str(menu_flow.settings.item("render.theme").get("value", _theme_name))
	if th != _theme_name:
		_apply_theme(th)
	var ch := str(menu_flow.settings.item("render.chart").get("value", chart_mode))
	if ch != chart_mode and ch in WorkoutChartView.MODES:
		chart_mode = ch
		_apply_chart_mode()
	# Au lancement, --display décide (le lanceur y met [render] display, ou OPENRIDE_DISPLAY) ; seule une
	# valeur changée ensuite au menu change la fenêtre, pour que les bancs gardent leur fenêtre forcée.
	var disp := str(menu_flow.settings.item("render.display").get("value", ""))
	if DisplayMode.is_valid(disp):
		if _display_setting != "" and disp != _display_setting and disp != _display_name:
			_display_name = disp
			DisplayMode.apply(_display_name)
			print("Mode d'affichage : ", _display_name)
		_display_setting = disp
	# Vue de caméra choisie au menu (lot V12) : appliquée si elle change après la première réception.
	var cam := str(menu_flow.settings.item("render.camera").get("value", ""))
	if CameraViews.is_valid(cam):
		if _camera_setting != "" and cam != _camera_setting and cam != camera_views.current:
			camera_views.set_view(cam, -1.0, "réglage render.camera")
		_camera_setting = cam
	_apply_gravel(str(menu_flow.settings.item("gravel.mode").get("value", "")))
	_apply_biome(str(menu_flow.settings.item("render.biome").get("value", "")))
	_apply_cycle_modes(str(menu_flow.settings.item("render.day_night").get("value", "off")),
		str(menu_flow.settings.item("render.seasons").get("value", "off")), false,
		str(menu_flow.settings.item("render.month").get("value", "pc")))
	var ftp = menu_flow.settings.item("rider.ftp_w").get("value", null)
	if ftp != null:
		ipc.core_config["ftp_w"] = ftp
	var hr_max = menu_flow.settings.item("rider.hr_max_bpm").get("value", null)
	if hr_max != null:
		ipc.core_config["hr_max_bpm"] = hr_max
	_refresh_menu()


func _apply_theme(name: String) -> void:
	_theme_name = name
	var theme_res := ThemeLoader.load_named(name)
	var theme_dict: Dictionary = theme_res.get("theme", {})
	_theme_dict = theme_dict
	streamer.set_theme(theme_dict, theme_res.get("theme_dir", ""))
	_apply_sky_params(theme_dict)
	if _route_loaded_id != "" and _route_job.is_empty() and not _load_world_pending:   # monde vidé (run Cyber-Rogue) : rechargé au retour
		streamer.set_world(route, _route_path(str(_route_id_requested)))   # décor reconstruit avec le thème
	print("Thème : ", name)


## Ciel, brouillard et soleil du thème ; avec un modèle de biome actif (série U), atmosphère du biome
## sous la caméra, en commençant par celle du départ (atmosphere_view.gd, lots U10 et U17).
func _apply_sky_params(theme_dict: Dictionary) -> void:
	atmosphere_view.set_world(theme_dict, streamer.biome_model, route, streamer.has_terrain)
	_apply_indoor()


## Salle couverte (lot VD5) : son ambiance l'emporte sur le ciel, le brouillard et le soleil, reposés par le
## thème, le préréglage ou l'atmosphère.
func _apply_indoor() -> void:
	if velodrome_hall != null and route != null and route.is_track():
		velodrome_hall.apply_indoor(world_env.environment, sun)


## Latence des appuis (lot X7, core lancé avec --latence) : étage « recu » à la réception de l'événement,
## « affiche » à la première image dessinée après le changement du HUD qu'il provoque (braquet, cible ou
## biais ERG). Heure murale du système, la même que celle du core sur la même machine.
func _on_latency_input(press_id: int) -> void:
	print("[latence] id=%d etage=recu t=%.6f" % [press_id, Time.get_unix_time_from_system()])
	_latency_waiting.append([press_id, _hud_signature(_last_state), Time.get_ticks_msec()])


static func _hud_signature(state: Dictionary) -> String:
	var erg = state.get("erg", null)
	var erg_part := [erg.get("target_w", null), erg.get("bias_pct", null)] if erg is Dictionary else []
	return JSON.stringify([state.get("gear", null), erg_part])


func _check_latency(state: Dictionary) -> void:
	if _latency_waiting.is_empty():
		return
	var sig := _hud_signature(state)
	var now := Time.get_ticks_msec()
	var shown: Array = []
	var still: Array = []
	for w in _latency_waiting:
		if w[1] != sig:
			shown.append(w[0])
		elif now - int(w[2]) < LATENCY_WAIT_MS:
			still.append(w)
	_latency_waiting = still
	if shown.is_empty():
		return
	await RenderingServer.frame_post_draw
	var t := Time.get_unix_time_from_system()
	for press_id in shown:
		print("[latence] id=%d etage=affiche t=%.6f" % [press_id, t])


func _on_input_event(event_name: String) -> void:
	if event_name in ["PLUS_UNCLEAR", "MINUS_UNCLEAR"]:
		print("Appui ambigu : ", event_name)
		banner.show_message("press", HudViewModel.unclear_press_text(event_name, menu_flow.is_visible()), PRESS_HINT_S)
		return
	# Bips distincts : court + aigu, court − grave, long + montant, long − descendant.
	if not BEEPS.has(event_name):
		return
	print("Bip : ", event_name)
	var t_beep := Time.get_ticks_usec()
	_play_tones(BEEPS[event_name], BEEP_LEVEL)
	PerfProbe.mark_since("bip", event_name, t_beep)
	var mark := HudViewModel.dropout_mark_text(event_name, session_state, rogue_host.is_active(), menu_flow.is_visible())
	if mark == "":
		mark = HudViewModel.u_turn_press_text(event_name, session_state, menu_flow.is_visible())
	if mark != "":
		banner.show_message("press", mark, PRESS_HINT_S)
		return
	_explain_press(event_name)
	if _camera_event(event_name):
		return
	_menu_event(event_name)


## Vues de caméra au Click (lot V12, spécification générale §7.1) : A court et flèche haut, vue suivante ; flèche
## bas, vue précédente ; A long, vue par défaut. Seulement quand rien n'est affiché à choisir (menu, carrefour du
## monde ouvert) : A agit alors sur le choix. Renvoie vrai quand l'événement a servi à changer de vue.
func _camera_event(event_name: String) -> bool:
	if event_name not in ["A_SHORT", "A_LONG", "UP_SHORT", "DOWN_SHORT"]:
		return false
	if menu_flow.is_visible() or (world_menu_view != null and world_menu_view.visible):
		return false
	if event_name.begins_with("A_") and junction_view != null and junction_view.vm.is_visible():
		return false
	# Cyber-Rogue (lot R22) : 3 vues propres au mode sur les flèches ; A reste au core (cartes et portes).
	if rogue_host.is_active():
		if event_name.begins_with("A_"):
			return false
		print("vue Cyber-Rogue : ", rogue_host.scene.cycle_view(1 if event_name == "UP_SHORT" else -1))
		return true
	var now_s := Time.get_ticks_usec() / 1000000.0
	match event_name:
		"A_SHORT", "UP_SHORT":
			camera_views.next_view(now_s, event_name)
		"DOWN_SHORT":
			camera_views.previous_view(now_s, event_name)
		"A_LONG":
			camera_views.reset_default(now_s, event_name)
	return true


## Écrit la vue choisie dans `[render] camera` quelques secondes après le dernier changement.
func _remember_camera_view(now_s: float) -> void:
	if camera_views.remember_due(now_s):
		_camera_setting = camera_views.current
		ipc.set_setting("render.camera", camera_views.current)


# --- menus (lot N6) ----------------------------------------------------------------------

## Événement du Click (relayé par le core) ou du clavier, menu affiché : navigation et action.
func _menu_event(event_name: String) -> void:
	if event_name == "Y_LONG":
		event_name = "Y_SHORT"   # Y maintenu (révision 1.11) : demi-tour en roulant seulement ; en menu, comme Y court
	if world_menu_view != null and world_menu_view.visible:
		_world_menu_event(event_name)
		return
	if not menu_flow.is_visible():
		return
	var t0 := Time.get_ticks_usec()
	_run_menu_action(menu_flow.handle(event_name))
	PerfProbe.mark_since("menu", "appui " + event_name, t0)
	_refresh_menu()


func _run_menu_action(act: Dictionary) -> void:
	var name := str(act.get("action", ""))
	if name == "":
		return
	ipc.test_log("menu_action " + JSON.stringify(act))
	match name:
		"list":
			ipc.list_routes()
			ipc.list_workouts()
			ipc.list_settings()
			ipc.list_plans()
			ipc.list_collection()   # ligne « Collection » de l'accueil (lot BC5)
			ipc.league_status()   # ligne « Ligue d'hiver » de l'accueil (lot CH4a)
			ipc.coach_command("get_coach", menu_flow.coach.request_args())   # ligne « Séance conseillée » de l'accueil
			if act.get("route_id") != null:
				ipc.send_command("select_route", {"route_id": act["route_id"]})
		"relist":   # liste restée sans réponse, redemandée seule (menu_flow.LIST_RETRY_S)
			for list_name in act.get("lists", []):
				if list_name == "routes":
					ipc.list_routes()
				elif list_name == "workouts":
					ipc.list_workouts()
		"quit":
			print("Quitter demandé depuis le menu.")
			_quit(0)
		"relaunch", "relaunch_sim":
			var code := EXIT_SIM if name == "relaunch_sim" else EXIT_RELAUNCH
			print("Relance d'OpenRide demandée depuis le menu (code %d)." % code)
			_quit(code)
		"scan_devices":
			ipc.scan_devices()
		"identify_click_plus":
			menu_flow.pairing.identify_cmd_id = ipc.identify_click_plus()
		"pair_devices":
			ipc.pair_devices(act.get("args", {}))
		"set_setting":
			ipc.set_setting(str(act["key"]), act["value"])
		"list_route_imports":
			ipc.list_route_imports()
		"import_route":
			ipc.import_route(str(act["path"]))
		"list_plans":
			ipc.list_plans()
		"list_history":
			ipc.list_history()
		"list_power_curve":
			ipc.list_power_curve()
		"coach_command":   # séance conseillée (lot CO5) : get_coach et saisies du conseil, réponse `coach`
			ipc.coach_command(str(act["name"]), act.get("args", {}))
		"sequence":   # plusieurs actions d'un même choix, dans l'ordre (course conseillée, réglage du conseil)
			for a in act.get("list", []):
				_run_menu_action(a)
		"history_session":
			ipc.history_session(str(act["id"]))
		"list_collection":
			ipc.list_collection()
		"league_status":
			ipc.league_status()
		"league_new":
			ipc.league_new()
		"collection_seen":
			ipc.collection_seen(act.get("keys", []))
		"list_wtf_rules":
			ipc.send_command("list_wtf_rules", {})
		"set_wtf_rules":   # une commande set_wtf_rule par règle basculée (lot WTF3)
			for r in act.get("list", []):
				ipc.send_command("set_wtf_rule", {"id": str(r["id"]), "on": bool(r["on"])})
		"list_mode_options":   # options d'un mode (objets du Grand Prix, lot GP9), réponse `mode_options`
			ipc.send_command("list_mode_options", {"mode": str(act["mode"])})
		"set_mode_options":   # une commande set_mode_option par option basculée (lot GP9)
			for o in act.get("list", []):
				ipc.send_command("set_mode_option", {"mode": str(act["mode"]), "id": str(o["id"]), "on": bool(o["on"])})
		"start_plan":
			ipc.start_plan(str(act["id"]), act.get("start_date", null))
		"stop_plan":
			ipc.stop_plan()
		"create_plan":
			ipc.create_plan(act["workouts"], act["days"], act.get("weeks", null))
		"accept_ftp":
			ipc.accept_ftp(bool(act.get("force", false)))
		"create_workout":
			ipc.create_workout(act["args"])
		"set_difficulty":
			ipc.send_set_difficulty(int(act["pct"]))
		"set_ride_mode":   # session libre : SIM, ERG ou ERG cadence depuis la pause (lot O18)
			ipc.send_command("set_ride_mode", act["args"])
		"select_route":
			ipc.send_command("select_route", {"route_id": act["route_id"]})
		"select_workout":
			ipc.send_command("select_workout", {"workout_id": act["workout_id"]})
		"end_session":
			ipc.send_command("end_session", {"save": bool(act.get("save", true))})
		"start", "resume":
			if name == "resume" and act.has("bots"):   # bots changés sur l'écran de pause (lot N18, révision 1.9)
				ipc.send_set_bots(act["bots"])
			ipc.send_command(name, act.get("args", {}))
		"u_turn":   # demi-tour depuis la pause (lot N17, révision 1.9)
			ipc.send_command("u_turn", {})
		"start_run":
			ipc.start_run(act.get("args", {}))
		"open_world_menu":
			world_menu_view.open()
			world_menu_view.vm.biome = streamer.forced_biome   # ligne « Biome » de l'écran du cap (lot W17)
			ipc.send_command("world_regions")
		"list_garage":
			ipc.request_garage()
		"equip":
			ipc.send_command("equip", {"slot": str(act["slot"]), "item_id": str(act["item_id"])})
		"buy":
			ipc.send_command("buy", {"item_id": str(act["item_id"])})
		"buy_life":   # vie du Cyber-Rogue (lot R21, révision 1.14)
			ipc.send_command("buy_life", {})
		"set_avatar":
			ipc.send_command("set_avatar", {"avatar": act["avatar"]})
		"list_contents":   # contenus installables (lot O25, contrat 1.5)
			ipc.send_command("list_contents", {})
		"install_content":
			ipc.send_command("install_content", {"id": str(act["id"])})
		"create_diagnostic":   # fichier de diagnostic (lot DG1, contrat 1.37) : carte graphique en plus
			ipc.send_command("create_diagnostic", {"dest": str(act["dest"]),
				"engine_version": str(act.get("engine_version", "")),
				"gpu": RenderingServer.get_video_adapter_name()})
		"list_profiles":   # profils de joueurs (lot MJ8, contrat 1.5)
			ipc.send_command("list_profiles", {})
		"list_profile_backups":   # copies du profil en cours (lot SV1)
			ipc.send_command("list_profile_backups", {})
		"select_profile", "delete_profile", "restore_profile":
			ipc.send_command(name, {"id": str(act["id"])})
		"undo_profile_reset", "restore_profile_backup":   # lots RZ1 et SV1 : confirmation exigée aussi par le core
			ipc.send_command(name, {"id": str(act["id"]), "confirmed": true})
		"reset_profile_stats":
			ipc.send_command(name, {"confirmed": true})
		"clear_trial_profile":   # lot O33
			ipc.send_command(name, {})
		"create_profile":
			ipc.send_command("create_profile", {"name": str(act["name"])})
		"recover_session":   # séance interrompue d'un lancement précédent (lot O34)
			if bool(act.get("resume", false)):   # lot RC3 : reprendre la séance ou la course
				ipc.send_command("recover_session", {"id": str(act["id"]), "resume": true})
			else:
				ipc.send_command("recover_session", {"id": str(act["id"]), "save": bool(act["save"])})
		"rename_profile":
			ipc.send_command("rename_profile", {"id": str(act["id"]), "name": str(act["name"])})


# --- menu « Monde ouvert » (lot W11) -----------------------------------------------------

## Événement du menu pendant que le globe est ouvert : le modèle répond par une action à envoyer au core.
func _world_menu_event(event_name: String) -> void:
	_run_world_action(world_menu_view.vm.handle(event_name))
	world_menu_view.update_display()


func _run_world_action(act: Dictionary) -> void:
	match str(act.get("action", "")):
		"close":
			world_menu_view.close()
			_refresh_menu()
		"cancel_loading":
			ipc.send_command("end_session", {"save": false})
			world_menu_view.vm.reset()
		"world_search":
			world_menu_view.vm.search_request = ipc.send_command("world_search", {"query": act["query"]})
		"world_map":
			world_menu_view.vm.map_request = ipc.send_command("world_map", {"lat": act["lat"], "lon": act["lon"], "radius_m": act["radius_m"]})
		"world_pin":
			ipc.send_command("world_pin", {"region_id": act["region_id"], "pinned": act["pinned"]})
		"start_open_world":
			_ow_start_args = act["args"]
			ipc.send_command("start_open_world", act["args"])
			menu_flow.note_launch("start_open_world")   # « Rejouer » de la fin de séance rouvre le globe
		"set_setting":   # ligne « Biome » de l'écran du cap (lot W17) : même réglage que le menu des réglages
			ipc.set_setting(str(act["key"]), act["value"])


func _on_world_menu_received(kind: String, msg: Dictionary) -> void:
	var vm = world_menu_view.vm
	match kind:
		"places":
			vm.on_places(msg.get("items", []), int(msg.get("request_cmd_id", -1)))
		"world_map":
			vm.on_map(msg, int(msg.get("request_cmd_id", -1)))
		"world_regions":
			vm.on_regions(msg.get("items", []))
	world_menu_view.update_display()


func _world_menu_status(msg: Dictionary) -> void:
	if world_menu_view != null:
		world_menu_view.vm.on_status(msg)
		world_menu_view.update_display()


## Touches du clavier pendant le menu : lettres et chiffres pour la recherche, Retour arrière efface.
func _world_menu_key(event: InputEventKey) -> bool:
	var vm = world_menu_view.vm
	if event.keycode == KEY_BACKSPACE and vm.state == "search" and vm.query != "":
		_run_world_action(vm.backspace())
		world_menu_view.update_display()
		return true
	var ch := char(event.unicode) if event.unicode > 31 else ""
	if ch != "" and (ch.to_lower() != ch.to_upper() or ch.is_valid_int() or ch == " " or ch == "'") \
			and vm.state in ["globe", "search"]:
		_run_world_action(vm.type_text(ch))
		world_menu_view.update_display()
		return true
	return false


## Nom d'un profil au clavier (lot MJ8) : la touche écrit au lieu d'agir comme un bouton du Click.
func _profile_name_key(event: InputEventKey) -> bool:
	var ch := char(event.unicode) if event.unicode > 31 else ""
	var enter := event.keycode in [KEY_ENTER, KEY_KP_ENTER]
	var res: Dictionary = menu_flow.name_key(ch, enter, event.keycode == KEY_BACKSPACE)
	if not res.get("used", false):
		return false
	_run_menu_action(res.get("action", {}))
	_refresh_menu()
	return true


## Profil en cours (`hello_ack.config.profile`, lot MJ8) : accueil, titre de la fenêtre, bandeau ESSAI ; la
## liste des profils est demandée pour « Qui roule ? ».
func _apply_profile() -> void:
	var block = ipc.core_config.get("profile", {})
	menu_flow.on_hello_profile(block)
	DisplayServer.window_set_title(menu_flow.profiles.home_title())
	_set_trial_badge(menu_flow.profiles.is_trial())
	if menu_flow.profiles.enabled():
		ipc.send_command("list_profiles", {})


## Bandeau « ESSAI » en haut du HUD sur le profil d'essai (maquette D, lot MJ8) : dessiné par le HUD.
func _set_trial_badge(on: bool) -> void:
	hud.set_trial_badge(on)


## Menu plein écran : rien du HUD de séance derrière lui, ni les portiques et panneaux des segments (2.0.1 :
## le sous-titre « Montée 1 · 4e catégorie » de l'arche de départ, juste au-dessus de la caméra, se lisait à
## travers les menus translucides). Le préchauffage des marques (warm_up) est rangé sous la caméra, il reste
## dessiné. Run Cyber-Rogue : la scène du mode a son HUD diégétique (lot R11), le HUD classique (panneaux,
## profil, courbes) est caché ; le compteur d'images/s reste. Attente du départ (écran « Start your engines »
## de la 3.0) : HUD caché aussi, l'écran montre lui-même la cadence (ses panneaux passaient sous le titre).
func _sync_hud(menu_shown: bool) -> void:
	hud.visible = not menu_shown and not rogue_host.is_active() and menu_flow.start_wait.is_empty()
	if overlay_layer != null:
		overlay_layer.visible = not menu_shown
	if segment_markers != null:
		segment_markers.visible = not menu_shown and not rogue_host.is_active() \
			and not (route != null and route.is_track())   # la run les cache aussi ; pas de portique sur une piste (VD4)


## Départ au pédalage (lot O36) : décor du départ prêt, puis `scene_ready` au core (start_wait_model.gd).
func _step_start_wait(delta: float) -> void:
	# Cyber-Rogue : la scène du mode, préchauffée pendant l'attente (lot Y20), tient lieu de décor du départ.
	var rogue_scene: bool = rogue_host.is_active()
	if _start_wait.frame(ROGUE_SCENE_ID if rogue_scene else _route_loaded_id,
			_warmup.pending() + (0 if rogue_scene else streamer.pending_count() + _load_plan.pending()), delta * 1000.0):
		print("Décor du départ prêt : %s (à %d ms)" % [_start_wait.route_id, Time.get_ticks_msec()])
		ipc.test_log("scene_ready id=%s" % _start_wait.route_id)
	if _start_wait.should_send(Time.get_ticks_msec() / 1000.0, str(menu_flow.start_wait.get("phase", ""))):
		ipc.send_command("scene_ready", {"route_id": _start_wait.route_id})


## Un menu plein écran est affiché : liste des menus ou globe du monde ouvert (lot O22).
func _full_screen_menu() -> bool:
	return menu_view.visible or (world_menu_view != null and world_menu_view.visible)


## Visibilité du menu et du HUD tout de suite ; contenu du menu redessiné une fois par image (_flush_menu) :
## chaque trame `state` (30 Hz) et chaque événement demandent un rafraîchissement, et une image lente en
## recevait plusieurs, chacune refaisant toute la liste (liste des parcours à 8 i/s, essai du 15 novembre).
func _refresh_menu() -> void:
	if menu_view == null:
		return
	var shown: bool = menu_flow.is_visible() and not (world_menu_view != null and world_menu_view.visible)
	menu_view.visible = shown
	if shown:   # lot GP-niv : effort des bots de la course demandé au core quand la course change
		var preview := menu_flow.wanted_bots_preview()
		if not preview.is_empty():
			ipc.send_command("bots_preview", preview)
	_sync_hud(_full_screen_menu())
	_menu_dirty = _menu_dirty or shown


## Contenu du menu demandé depuis la dernière image : une seule mise à jour, avec l'état le plus récent.
func _flush_menu() -> void:
	if not _menu_dirty or menu_view == null:
		return
	_menu_dirty = false
	if not menu_view.visible:
		return
	var st: Dictionary = menu_flow.state()
	if st["card"].has("id") and st["card"]["id"] == _route_profile.get("id"):
		st["card"]["profile"] = _route_profile["profile"]
	var t0 := Time.get_ticks_usec()
	# Photos de la séance qui vient de finir (photo_moments_model.gd) dans l'encart du résultat ; pas dans le
	# bilan d'une séance de l'Historique. Une autre source de lignes (ligue, CH4) s'ajoute à la suite.
	menu_view.summary.result_lines = PhotoMomentsModel.photo_lines(photo_moments.photos, photo_moments.folder) \
		if str(st["screen"]) == "summary" else []
	menu_view.update_display(st, _last_state, menu_flow.shown_summary(), menu_flow.show_details)
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	_menu_frame_ms = ms
	PerfProbe.mark("menu", "affichage " + str(st["screen"]), ms)
	_menu_perf["n"] += 1
	_menu_perf["total_ms"] += ms
	_menu_perf["max_ms"] = maxf(_menu_perf["max_ms"], ms)
	_menu_perf["screen"] = str(st["screen"])


## Jingle d'événement (lot T17), joué par SoundPlayer sur le bus « Events » ; nom vide : rien.
func _play_event(jingle: String) -> void:
	if jingle.is_empty():
		return
	if sound_player != null:
		sound_player.play_event(jingle)
	print("Jingle : ", jingle)
	ipc.test_log("event_sound kind=" + jingle)


## Son d'un bot du Grand Prix (lot GPO1) : le même que celui du cycliste, plus bas, seulement s'il est proche.
func _play_gp_bot_sound(jingle: String, rider: String) -> void:
	if jingle.is_empty() or sound_player == null:
		return
	if rider == GpSoundModel.ME:   # parade du cycliste : son plein
		_play_event(jingle)
		gp_sounds.me_played(Time.get_ticks_msec() / 1000.0)
		return
	var at = bots_view.anchor_of(rider)
	if not at is Vector3:
		return
	if gp_sounds.bot_sound(jingle, (at as Vector3).distance_to(avatar_view.global_position), Time.get_ticks_msec() / 1000.0):
		sound_player.play_event(jingle, GpSoundModel.BOT_DB)
		ipc.test_log("event_sound kind=%s rider=%s" % [jingle, rider])


func _play_tones(notes: Array, level: float) -> void:
	var pb := _beep_player.get_stream_playback() as AudioStreamGeneratorPlayback
	if pb == null:
		return
	var rate := 44100.0
	var total_s := 0.0
	for note in notes:
		total_s += float(note[1])
	_beep_until_s = Time.get_ticks_msec() / 1000.0 + total_s
	for note in notes:
		var n := int(rate * float(note[1]))
		for i in range(n):
			var env := minf(1.0, minf(float(i), float(n - i)) / 200.0)  # évite les claquements
			var v := sin(TAU * float(note[0]) * float(i) / rate) * level * env
			pb.push_frame(Vector2(v, v))


func _unhandled_input(event: InputEvent) -> void:
	# Clavier = Click, touche pour touche (lot O17, key_map.gd) : l'événement part au relâchement, puis suit le
	# chemin d'un appui du Click. Menu affiché : traité ici (bip, menu), sans passer par le core ; en séance :
	# envoyé au core (input_event), qui le traite et le relaie à l'engine comme un appui du Click.
	var key := event as InputEventKey
	if key == null or key.echo:
		return
	var now_s := Time.get_ticks_usec() / 1000000.0
	if key.pressed:
		if world_menu_view != null and world_menu_view.visible and _world_menu_key(key):
			return   # saisie de la recherche du monde ouvert : la touche est une lettre, pas un bouton
		if menu_flow.is_visible() and _profile_name_key(key):
			return   # saisie du nom d'un profil (lot MJ8) : lettres, Entrée valide, Retour arrière efface
		key_map.press(key.keycode, key.shift_pressed, now_s)
		return
	if _test_hold_s.has(key.keycode):   # touche simulée (_test_key) : durée demandée, pas celle des images
		now_s = key_map.pressed_at(key.keycode) + float(_test_hold_s[key.keycode])
	var ev: String = key_map.release(key.keycode, now_s)
	if ev == "":
		return
	if menu_flow.is_visible() or (world_menu_view != null and world_menu_view.visible):
		_on_input_event(ev)
	else:
		ipc.send_command("input_event", {"event": ev})


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		key_map.reset()   # le relâchement des touches enfoncées ne viendra pas
	elif what == NOTIFICATION_WM_CLOSE_REQUEST:
		print("Fenêtre fermée par le bureau : fermeture comme depuis le menu.")
		_quit(0)
	elif what == NOTIFICATION_PREDELETE:
		# Ligne lue par le lanceur et le banc (ENGINE_DONE de launcher.py) : elle donne le code de sortie.
		_quit_step("scène libérée, arrêt des serveurs de Godot (code %d)" % _quit_code)
		if _quit_ms >= 0:
			# Lot X58 : l'arrêt de Godot 4.7 qui suit peut attendre à jamais ses fils de travail (godotengine/godot
			# #125097, Main::cleanup → WorkerThreadPool::exit_languages_threads ; r805d : 50 fois sur 50 sur le PC).
			# Tout le travail du jeu est fait (séance, `bye`, fichiers fermés, tâches de fond attendues) : le processus
			# s'arrête donc ici. Le lanceur et le banc lisent le code dans la ligne ci-dessus (sortie par SIGKILL).
			OS.kill(OS.get_process_id())


func _process(delta: float) -> void:
	StallWatch.beat("début d'image : menus")
	_process_frame(delta)
	# Lot GL2 : après le script principal, Godot passe aux autres nœuds (tuiles, OSM, sons…), puis au rendu.
	StallWatch.step("autres nœuds de la scène (tuiles, OSM, sons…)")


func _process_frame(delta: float) -> void:
	_menu_frame_ms = 0.0
	_flush_menu()
	var menu_shown: bool = menu_flow.is_visible() or (world_menu_view != null and world_menu_view.visible)
	var mouse := DisplayMode.mouse_mode(menu_shown)
	if Input.mouse_mode != mouse:
		Input.mouse_mode = mouse
	StallWatch.step("parcours chargé en tâche de fond")
	_poll_route_job()
	StallWatch.step("chargement et préchauffage")
	_step_loading()
	StallWatch.step("monde ouvert : révision de la route")
	_poll_live_world()
	StallWatch.step("mesures de l'image")
	_record_frame_perf(delta)
	fps_counter.add_frame(delta)
	if living_world != null:
		_probe.wind = living_world.last_wind
	_probe.frame(delta, streamer)
	StallWatch.step("caméra, avatar et scène")
	_step_start_wait(delta)
	_step_load_guard(delta)
	var now := Time.get_ticks_usec()
	_remember_camera_view(now / 1000000.0)
	var camera_log: String = camera_views.log_line()   # tout changement de la vue affichée, quelle qu'en soit l'origine
	if camera_log != "":
		print(camera_log)
	# Personnages et animaux (anim_clock.gd) : figés avec le décor quand le core ne répond plus.
	if not banner.has_message("core_lost"):
		AnimClock.advance(delta)
	if rogue_host.is_active():
		_step_rogue_avatar(now)
		# Lot R22 : les fonds d'ambiance du parcours (grillons, oiseaux) se taisent pendant la run ; sans cet
		# appel, les lecteurs gardaient le volume de la dernière image du menu (essai du 11 novembre).
		if living_world != null:
			living_world.mute_ambience(now / 1000000.0)
		return      # la scène du Cyber-Rogue a sa propre caméra et son propre décor
	if _menu_camera(delta):
		camera_views.snap()
		return
	if not follow.has_frame():
		return
	# Interpolation et extrapolation de s à la cadence de rendu (camera_follow.gd), figée 1,1 s après la
	# dernière trame ; journalisée en mode test même core muet (scénario 4 de fake_core.py).
	var s_disp: float = follow.update(now)
	_camera_clock_us = now
	_test_log_camera(now, s_disp)
	# Core non joignable : la scène se fige entière (caméra et son lissage, avatar, tuiles, décor vivant), comme
	# l'horloge des personnages et des animaux ci-dessus.
	if banner.has_message("core_lost"):
		return
	if route:
		var s_route: float = route.wrap_s(s_disp)
		# Cap et pente de la route (lot Q2) ; dans Godot, -Z est le nord et la rotation Y suit le cap horaire.
		# À rebours (lot N17), cap retourné : la caméra et l'avatar regardent vers le départ du parcours.
		var dir: int = follow.direction
		_set_direction(dir)   # décor chargé et affiché devant, dans le sens de la marche (lots N17, N22)
		var heading: float = deg_to_rad(route.sample_heading_deg(s_route)) + (PI if dir < 0 else 0.0)
		# Écart à l'axe (lot AS2) : l'avatar suit `lane_m` du core, la caméra le suit avec 0,5 s de lissage.
		# `lane_m` est dans le repère de la route ; avec le cap retourné, l'écart se compte à droite du cycliste.
		var lane = _last_state.get("lane_m", null)
		follow.update_lane(dir * float(lane) if (lane is float or lane is int) else RoadBuilder.RIDER_LATERAL_M, -1.0, now)
		# Pose du vélo (lot CY1) : trajectoire lissée dans la voie, cap de cette trajectoire, penché dans les virages.
		# À rebours (lot N17) : écart repassé dans le repère de la route, cap retourné, virages pris dans l'autre sens.
		var pose: Dictionary = RiderPose.pose(route, s_route, dir * follow.lane_m, float(follow.last_frame["v"]))
		if dir < 0:
			pose["yaw"] = float(pose["yaw"]) + PI
			pose["roll"] = -float(pose["roll"])
		var pos: Vector3 = pose["pos"]
		var pitch_deg: float = follow.pitch_deg(route, s_route, float(follow.last_frame["v"]))
		_bank_roll = deg_to_rad(route.bank_at(s_route))   # piste relevée (lot VD4) : avatar perpendiculaire à la piste
		# Vue de caméra courante (lot V12) : subjective à 1,4 m (hauteur des yeux), suivi proche ou éloigné, latérale.
		# Cap des caméras (lot CY1) : celui du vélo, lissé en CAMERA_YAW_TAU_S ; avec le cap moyenné de la route, la
		# caméra tournait 20 m avant un virage serré et voyait le vélo de travers.
		# Saut de position (reprise, choix d'un point, tests graphiques) : cap repris tel quel, sans pivot visible.
		if absf(s_route - _camera_yaw_s) > CAMERA_YAW_JUMP_M:
			_camera_yaw = NAN
		_camera_yaw_s = s_route
		_camera_yaw = RiderPose.follow_yaw(_camera_yaw, float(pose["yaw"]), delta, CAMERA_YAW_TAU_S)
		camera.global_transform = camera_views.step(delta, camera_views.goal(_rider_point(s_route, heading, follow.camera_lane_m),
			_camera_yaw, pitch_deg, _bank_roll))
		camera.fov = CameraViews.fov_deg(_base_fov, pitch_deg)   # respire avec la pente (lot Y15)
		if _bank_roll != 0.0 and camera_views.effective() != "side":   # caméra penchée de la moitié du relèvement au plus (plan VD §7.2) : horizon lisible
			camera.global_transform.basis = camera.global_transform.basis.rotated(
				camera.global_transform.basis.z, _bank_roll * CAMERA_BANK_SHARE)
		# Mode WTF (lots WTF5 et WTF6) : gags posés sur la route, puis roulis et vues imposées de la caméra.
		wtf_scene.step(WtfSceneModel.view(_last_state.get("wtf", null), now / 1000000.0, _quality_name), route, s_route,
			bots_view.anchor_of, sun)
		wtf_scene.apply_camera(camera, pos, _camera_yaw, delta)
		# Grand Prix des objets (lot GP7) : boîtes, objets et effets sur les coureurs, à la place affichée.
		gp_scene.step(_last_state.get("gp", null), _gp_riders(pos, heading), now / 1000000.0, camera)
		pos += Vector3.UP * wtf_scene.hop_m()   # bonds du vélo sur la Lune
		# Vue imposée par un gag WTF : le cycliste reste visible, même depuis la vue subjective.
		avatar_view.set_visible_for_view("follow_near" if wtf_scene.forced_camera() else _avatar_view_name())
		# Fenêtre de tronçons et de tuiles autour de la position affichée (world_streamer.gd).
		_step_avatar(pos, float(pose["yaw"]), float(pose["roll"]), now, pitch_deg)
		avatar_view.scale = Vector3.ONE * wtf_scene.rider_scale()   # vélo minuscule dans la cuisine géante
		# Objets portés par le vélo (œufs sur le porte-bagages), dans le repère du vélo affiché, même caché.
		wtf_scene.follow_rider(Transform3D(Basis.from_euler(Vector3(deg_to_rad(pitch_deg), -float(pose["yaw"]),
			float(pose["roll"]))).scaled(Vector3.ONE * wtf_scene.rider_scale()), pos))
		_probe.distance_m = s_route
		var t_step := Time.get_ticks_usec()
		StallWatch.step("fenêtre des tuiles et tronçons")
		streamer.update_window(s_route, float(follow.last_frame["v"]), camera.global_position)
		PerfProbe.mark_since("fenetre", "", t_step)
		# Bots placés avant le décor vivant : ses cyclistes, ses véhicules et son compte des contacts lisent les
		# places des bots de cette image. Après une image bloquée, des places de l'image d'avant, face à la
		# caméra déjà avancée, comptaient un contact qui n'existait pas (rejeu #707, 490 ms bloquées à t = 132 s).
		# Bots extrapolés au même instant `now` que le cycliste : lus plus tard dans l'image (après la fenêtre de
		# tuiles, 3 à 25 ms), ils avançaient de v × ce délai, et un bot à 1,78 m derrière le cycliste dans le core
		# s'affichait à moins de 1,7 m (contacts du banc course_bots, 6 novembre).
		StallWatch.step("bots")
		if bots_model.count() > 0:
			t_step = Time.get_ticks_usec()
			_show_bots(s_route, float(follow.last_frame["v"]), now)
			_bots_frame = Engine.get_process_frames()
			PerfProbe.mark_since("bots", "", t_step)
		StallWatch.step("décor vivant")
		_step_living(delta, s_route, float(follow.last_frame["v"]))
		# Arches de bonus seulement quand le core en donne (champ `powerup` : SIM, option « Bonus »).
		t_step = Time.get_ticks_usec()
		StallWatch.step("arches et portiques")
		segment_markers.update(s_route, _last_state.has("powerup"))
		PerfProbe.mark_since("arches", "", t_step)
	_update_minimap(s_disp)   # mini-carte (lot W24), figée elle aussi quand le core ne répond pas


## Décor vivant (lot P16), une fois par image : vent, herbe, nuages, ambiance sonore.
## Core non joignable : pas appelé (_process fige toute la scène), donc ni nuages ni herbe qui bougent.
## Sens de la marche (1, ou -1 à rebours après un demi-tour) donné à tout ce qui charge ou pose le décor devant
## la caméra : tronçons et tuiles (N17), portiques, herbe, détails du sol et gags WTF (N22).
func _set_direction(dir: int) -> void:
	streamer.direction = dir
	if segment_markers != null:
		segment_markers.direction = dir
	if wtf_scene != null:
		wtf_scene.direction = dir
	if living_world != null:
		living_world.direction = dir


func _step_living(delta: float, s_route: float, v: float) -> void:
	if living_world == null or route == null or route.is_track():   # salle couverte : ni météo ni décor vivant
		return
	var smp: Dictionary = route.sample(s_route)
	var now_s := Time.get_ticks_msec() / 1000.0
	if not is_nan(_freeze_t):   # scène figée : même instant et pas nul à chaque image
		now_s = _freeze_t
		delta = 0.0
		if living_world.frozen_at != _freeze_t:
			living_world.freeze(_freeze_t)
	var paused := session_state == "PAUSED"
	var rider_heading_deg: float = float(smp["heading_deg"]) + (180.0 if follow.direction < 0 else 0.0)   # lot N17
	living_world.step(now_s, delta, camera.global_position, s_route, v, rider_heading_deg,
		float(smp["alt_m"]), paused)   # marque elle-même « herbe » et « sol »
	var t_step := Time.get_ticks_usec()
	if living_decor != null:
		living_decor.step(now_s, delta, camera.global_position, s_route, v, float(smp["alt_m"]), paused,
			living_world.last_wind, _last_state, now_s < _beep_until_s)
		PerfProbe.mark_since("decor", "", t_step)
		t_step = Time.get_ticks_usec()
	_step_cycle(now_s)
	if living_world != null and living_world.volcano != null:
		atmosphere_view.set_fire(living_world.volcano.fire_level, living_world.volcano.glow_color)
	atmosphere_view.step(now_s, s_route, camera, living_decor.weather_eval if living_decor != null else {})
	if moon_view != null:
		moon_view.update(camera.global_position, atmosphere_view.cycle)
	if fireflies != null and living_world != null:
		fireflies.update(camera.global_position, str(living_world.season), float(living_world.rain),
			_dominant_biome(living_world.neigh.get("biomes", {})))
	PerfProbe.mark_since("atmosphere", "", t_step)


## Décor en fond des menus hors séance (accueil, choix, bilan) : la caméra avance lentement sur le
## parcours chargé. En pause, la vue reste où la séance s'est arrêtée. Pas en mode test : les captures
## de référence des tests graphiques restent reproductibles.
func _menu_camera(delta: float) -> bool:
	if ipc.test_mode or route == null or not session_state in ["IDLE", "READY", "FINISHED"]:
		return false
	_menu_s = route.wrap_s(_menu_s + MENU_CAMERA_MPS * delta)
	var heading: float = deg_to_rad(route.sample_heading_deg(_menu_s))
	camera.global_position = _rider_point(_menu_s, heading) + Vector3(0.0, 1.4, 0.0)
	camera.fov = _base_fov
	camera.rotation.y = -heading
	camera.rotation.x = deg_to_rad(CameraViews.camera_pitch_deg(follow.pitch_deg(route, _menu_s, MENU_CAMERA_MPS)))
	_set_direction(1)   # le décor des menus avance dans le sens du parcours (lots N17, N22)
	streamer.update_window(_menu_s, MENU_CAMERA_MPS, camera.global_position)
	_step_living(delta, _menu_s, MENU_CAMERA_MPS)
	return true


## Mesure des images par seconde et statistiques toutes les 30 s (Lot E3 §4.6)
func _record_frame_perf(delta: float) -> void:
	var now := Time.get_ticks_usec()
	# Lot GL2 : temps réel de l'image, pas seulement le `delta` de Godot, borné à 133-150 ms quand il prend du
	# retard (un gel de 9 s de l'essai du 22/11 restait « max 146,8 ms »).
	_frame_times.append(PerfProbe.frame_time_ms(delta, _perf_prev_us, now))
	_perf_prev_us = now
	if _last_perf_log_us == 0:
		_last_perf_log_us = now
		return
	if now - _last_perf_log_us >= 30_000_000:
		var n := _frame_times.size()
		if n > 0:
			var total_ms := 0.0
			for t in _frame_times:
				total_ms += t
			var avg_fps := float(n) / (total_ms / 1000.0) if total_ms > 0.0 else 0.0
			var sorted := _frame_times.duplicate()
			sorted.sort()
			var p50: float = sorted[int(floor(float(n) * 0.50))]
			var p99: float = sorted[mini(int(floor(float(n) * 0.99)), n - 1)]
			var max_ms: float = sorted[n - 1]
			var trees: int = streamer.tree_renderer.get_active_tree_count() if streamer.tree_renderer != null else 0
			var draw_calls := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
			# Mémoire vidéo estimée des textures du sol des biomes (biome_textures.gd, lot U17) ; 0 sans biome.
			var ground_mb: float = streamer.biome_textures.estimated_bytes / 1048576.0 if streamer.biome_textures != null else 0.0
			print("[perf-rendu] images/s moy %.1f ; temps d'image p50 %.1f / p99 %.1f / max %.1f ms ; arbres %d ; appels de dessin %d ; préréglage %s ; textures du sol %.0f Mo" % [
				avg_fps, p50, p99, max_ms, trees, draw_calls, _quality_name, ground_mb])
			if _menu_perf["n"] > 0:   # coût du menu affiché (lag de la liste des parcours, essai du 15 novembre)
				print("[perf-menu] %d mises à jour du menu ; moy %.2f / max %.2f ms ; dernier écran %s" % [_menu_perf["n"],
					_menu_perf["total_ms"] / _menu_perf["n"], _menu_perf["max_ms"], _menu_perf["screen"]])
				_menu_perf = {"n": 0, "total_ms": 0.0, "max_ms": 0.0, "screen": ""}
		_frame_times.clear()
		_last_perf_log_us = now


func _test_log_camera(now: int, s_disp: float) -> void:
	if not ipc.test_mode or now - _test_cam_last_us < TEST_CAM_PERIOD_US:
		return
	_test_cam_last_us = now
	var age_ms := int((now - int(follow.last_frame["t_us"])) / 1000)
	ipc.test_log("cam s=%.4f age_ms=%d frozen=%d moved=%d" % [s_disp, age_ms, int(follow.is_frozen(now)),
			int(is_nan(_test_cam_last_s) or s_disp != _test_cam_last_s)])
	_test_cam_last_s = s_disp


# --- parcours ----------------------------------------------------------------------------

## Monde ouvert : applique la dernière révision lue (route prolongée, carrefours) et tient les amorces
## des branches à jour. Les tronçons de ruban touchés sont reconstruits, les autres gardés.
func _poll_live_world() -> void:
	if live_world.route == null:
		return
	var upd: Dictionary = live_world.poll()
	if upd.has("route"):
		route = upd["route"]
		StallWatch.step("monde ouvert : nouvelle route dans les tuiles et l'OSM")
		streamer.swap_route(route, int(upd["from_part"]))
		StallWatch.step("monde ouvert : nouvelle route dans le monde vivant")
		if living_world != null:
			living_world.set_route(route, float(streamer.get("_road_width_m")))
		StallWatch.step("monde ouvert : décor du bord de route prolongé")
		if living_decor != null:   # bornes, panneaux, spectateurs, véhicules… sur toute la route connue
			living_decor.extend_route(route)
		StallWatch.step("monde ouvert : portiques et segments")
		_refresh_live_markers(float(int(upd["from_part"])) * 1000.0)
		StallWatch.step("monde ouvert : révision de la route")
		ipc.test_log("world_revision rev=%d length_m=%.1f from_part=%d" % [upd["revision"], route.length_m, upd["from_part"]])
	elif upd.has("segments"):
		_refresh_live_markers()
	elif upd.has("error"):
		print("Monde ouvert : révision %d illisible : %s" % [upd["revision"], upd["error"]])
		ipc.test_log("world_revision_error rev=%d" % upd["revision"])
	if follow.has_frame():
		streamer.set_previews(live_world.previews(float(follow.last_frame["s"])))

## Mini-carte du monde ouvert (lot W24) : visible en séance de monde ouvert (champ `open_world` reçu), en bas à
## gauche sous la colonne gauche du HUD (vent et abri compris), au-dessus du bandeau ERG s'il est là.
func _update_minimap(s_disp: float) -> void:
	if minimap_view == null:
		return
	_sync_minimap_zoom()
	var shown: bool = not ipc.open_world.is_empty() and route != null and hud.visible \
		and session_state in ["READY", "RUNNING", "PAUSED"]
	if not shown:
		minimap_view.visible = false
		return
	var q: Dictionary = MinimapModel.quality(_quality_name)
	minimap_view.redraw_ms = int(q["redraw_ms"])
	var nxt = ipc.open_world.get("next")
	var goal := _minimap_goal_for(route)
	var lines := 0
	if typeof(nxt) == TYPE_DICTIONARY and float(nxt.get("d_m", INF)) <= MinimapModel.JUNCTION_MAX_M:
		lines += 1
	if not goal.is_empty():
		lines += 1
	var viewport := get_viewport().get_visible_rect().size
	var erg_on: bool = _last_state.get("erg", null) is Dictionary
	var bottom: float = viewport.y - (HudView.ERG_RESERVE if erg_on else HudView.SCREEN_BOTTOM)
	var top_limit: float = hud.panel_left.get_global_rect().end.y
	for c in [hud.panel_wind, hud.draft_label, hud.draft_w_label]:
		if c != null and c.is_visible_in_tree():
			top_limit = maxf(top_limit, c.get_global_rect().end.y)
	var was_visible: bool = minimap_view.visible
	var old_rect: Rect2 = minimap_view.get_rect()
	if not minimap_view.place(HudView.TOP_MARGIN, top_limit + HudView.BLOCK_GAP, bottom, lines):
		minimap_view.visible = false
		return
	minimap_view.visible = true
	if not was_visible:
		ipc.test_log("minimap shown goal=%s lines=%d quality=%s" % [str(goal.get("label", "aucun")), lines, _quality_name])
	var aspect: float = minimap_view.map.size.y / maxf(minimap_view.map.size.x, 1.0)
	var radius := MinimapModel.zoom_radius_m(_minimap_zoom)
	var opts := {"radius_m": radius, "stride": MinimapModel.stride_for(int(q["stride"]), radius), "previews": live_world.previews(s_disp) if live_world.route != null else [],
		"next": nxt, "goal": goal, "aspect": aspect}
	var force: bool = not was_visible or old_rect != minimap_view.get_rect()
	minimap_view.show_view(MinimapModel.build(route, s_disp, follow.direction, opts), force)


## Zoom de la mini-carte (lot W24) : lu une fois dans `user://mini_carte.json` (pas en mode test), proposé à la
## ligne « Zoom de la carte » de la pause en monde ouvert (menu_flow.minimap_zoom), enregistré quand il change.
func _sync_minimap_zoom() -> void:
	if _minimap_zoom < 0:
		_minimap_zoom = MinimapModel.DEFAULT_ZOOM
		if not ipc.test_mode and FileAccess.file_exists(MINIMAP_FILE):
			var doc = JSON.parse_string(FileAccess.get_file_as_string(MINIMAP_FILE))
			if doc is Dictionary:
				_minimap_zoom = MinimapModel.zoom_index(str(doc.get("zoom", "")))
	var shown_text: String = MinimapModel.ZOOM_TEXTS[_minimap_zoom] if not ipc.open_world.is_empty() else ""
	if menu_flow.minimap_zoom != "" and menu_flow.minimap_zoom != MinimapModel.ZOOM_TEXTS[_minimap_zoom]:
		_set_minimap_zoom(MinimapModel.zoom_index(menu_flow.minimap_zoom))   # choisi à la pause
		shown_text = MinimapModel.ZOOM_TEXTS[_minimap_zoom]
	if menu_flow.minimap_zoom != shown_text:
		menu_flow.minimap_zoom = shown_text


func _set_minimap_zoom(i: int) -> void:
	_minimap_zoom = clampi(i, 0, MinimapModel.ZOOM_TEXTS.size() - 1)
	var text: String = MinimapModel.ZOOM_TEXTS[_minimap_zoom]
	print("Mini-carte : zoom %s de large" % text)
	ipc.test_log("minimap zoom=%s" % text)
	if minimap_view != null:
		minimap_view.show_view(minimap_view.view, true)   # redessinée au prochain appel avec la nouvelle échelle
	if ipc.test_mode:
		return
	var f := FileAccess.open(MINIMAP_FILE, FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify({"zoom": text}))


## But de la mini-carte (destination ou retour au départ de la boucle) dans le repère de `r`, d'après le dernier
## départ envoyé, sinon le dernier départ du profil (`last_choices.open_world`, reprise après relance) ; {} en
## balade libre. Recalculé seulement quand la route change (nouvelle révision du monde vivant).
func _minimap_goal_for(r) -> Dictionary:
	var args = _ow_start_args
	if args == null:
		var last = ipc.core_config.get("last_choices", {})
		args = last.get("open_world") if last is Dictionary else null
	var key := [r, str(args)]
	if key == _minimap_goal_route:
		return _minimap_goal
	_minimap_goal_route = key
	var g := MinimapModel.goal_from_start(args)
	_minimap_goal = {}
	if not g.is_empty():
		var p := MinimapModel.geo_to_world(r, float(g["lat"]), float(g["lon"]))
		if is_finite(p.x) and is_finite(p.y):
			_minimap_goal = {"kind": g["kind"], "label": g["label"], "x": p.x, "z": p.y}
	return _minimap_goal


## Monde ouvert (lot W21) : portiques et panneaux des montées et sprints trouvés en roulant, arches de bonus
## jusqu'au bout de la route connue, jingles des lignes ; `from_s` : début de la route réécrite (nœuds refaits).
func _refresh_live_markers(from_s: float = INF) -> void:
	var arch_every_m := SegmentMarkersModel.arch_every_m_from_file()
	segment_markers.refresh(route, arch_every_m, from_s)
	event_sounds.set_route(arch_every_m, route.length_m, false, SegmentMarkersModel.gate_jingles(segment_markers.marks), false)
	segment_hud.merge_segments(route.segments)
	ipc.test_log("world_segments n=%d marks=%d" % [route.segments.size(), segment_markers.marks.size()])


## Dossier du parcours : <routes>/<route_id>.world, repli sur la démo embarquée pour « demo ».
## Carte du parcours de l'écran d'attente du départ (StartWaitModel.route_card) : entrée de la liste des
## parcours du core et profil du parcours chargé ; {} sans parcours (run Cyber-Rogue : `route_id` nul).
func _start_route_card(route_id) -> Dictionary:
	if route_id == null:
		return {}
	for item in menu_flow.routes_raw:
		if item is Dictionary and str(item.get("id", "")) == str(route_id):
			var prof: Dictionary = _route_profile.get("profile", {}) if _route_profile.get("id", "") == str(route_id) else {}
			return StartWaitModel.route_card(item, prof)
	return {}


func _route_path(route_id: String) -> String:
	if route_id.begins_with(OW_PREFIX):
		# Monde ouvert : « ow:<id> » désigne <open_world_dir>/<id>.world (contrat IPC 1.5, hello_ack.config).
		var ow_dir := str(ipc.core_config.get("open_world_dir", ""))
		var ow_path := ow_dir.path_join(route_id.trim_prefix(OW_PREFIX) + ".world")
		return ow_path if ow_dir != "" and DirAccess.dir_exists_absolute(ow_path) else ""
	var path := routes_dir.path_join(route_id + ".world")
	if DirAccess.dir_exists_absolute(path):
		return path
	if route_id == DEMO_ROUTE_ID:
		return DEMO_WORLD
	return ""


func _request_route(route_id) -> void:
	_route_id_requested = route_id
	if route_id == null or str(route_id) == "":
		return
	ipc.test_log("route_requested id=%s" % route_id)
	var path := _route_path(str(route_id))
	if path == "":
		var missing := routes_dir.path_join(str(route_id) + ".world")
		print("Parcours introuvable : ", missing)
		ipc.test_log("route_missing id=%s" % route_id)
		banner.show_message("route", "Parcours « %s » introuvable (%s)" % [route_id, missing])
		return
	if not _route_job.is_empty():
		# Un chargement est déjà en cours : son résultat sera ignoré (_poll_route_job).
		BgTasks.wait(_route_job["task"])
	var job := {"id": str(route_id), "route": RouteDataScript.new(), "path": path, "ok": false}
	job["route"].relief_k = _visual_grade_scale   # relief affiché (lot Q2) : toute la scène suit la route
	job["task"] = BgTasks.add(_load_route_job.bind(job), false, "chargement du parcours")
	_route_job = job


## Exécuté dans un fil de WorkerThreadPool : lecture des fichiers et contrôles, sans toucher à la scène.
func _load_route_job(job: Dictionary) -> void:
	job["ok"] = job["route"].load_world_dir(job["path"])      # un monde vivant (manifeste `live`) est reconnu par le manifeste


## Étapes du préchauffage d'un parcours (lot PI2), jouées une par image par warmup_plan.gd : premier dessin des
## portiques (et du portique d'élimination si le mode est préparé), des spectateurs, des passants et des
## cyclistes du décor (lots Y21 et AS7), puis des forêts lointaines (lot Y5). Avant, toutes dans la même image.
func _warmup_steps() -> Array:
	var steps: Array = [["portiques", func(): segment_markers.warm_up(camera, menu_flow.menu.mode == "survivor")]]
	if living_decor != null:
		if living_decor.crowd_view != null:
			steps.append_array(living_decor.crowd_view.warm_steps(camera))   # un MultiMesh par image (lot AC5)
		if living_decor.passersby_view != null:
			steps.append_array(living_decor.passersby_view.warm_steps(camera))
		if living_decor.cyclists_view != null and int(living_decor.living.get("cyclists", 0)) > 0:
			steps.append_array(living_decor.cyclists_view.warm_steps(camera))   # un temps par image (lot AC4)
	if streamer.forest_impostors != null:
		steps.append(["forets", func(): streamer.forest_impostors.warm_up(camera)])
	if streamer.osm_streamer != null:   # bâtiments, eau, mer, côte et ponts des tronçons à venir (lot AC2)
		steps.append_array(streamer.osm_streamer.warm_steps(camera))   # une sorte par image (banc rJ25J du 25/11)
	return steps


func _poll_route_job() -> void:
	if _route_job.is_empty() or not BgTasks.done(_route_job["task"]):
		return
	if _graphics_prep != null and _graphics_prep.running:
		return   # lot PG1 : décor construit après la préparation, ses shaders déjà passés
	var job := _route_job
	_route_job = {}
	BgTasks.wait(job["task"])
	if job["id"] != str(_route_id_requested):
		return
	if not job["ok"]:
		banner.show_message("route", "Parcours « %s » invalide : %s" % [job["id"], job["route"].load_error])
		return
	# Lot AC5 : les étapes du chargement, une par image (_step_loading), dans l'ordre d'avant.
	_load_job = job
	_load_phases = {"list": []}
	_load_plan.kind = "chargement"   # étapes notées « chargement <nom> » dans la sonde, comme les phases du lot PI1
	_load_world_pending = true
	_load_plan.start([
		["vidage", _load_clear],
		["streamer", _load_streamer.bind(job)],
		["suite", _load_rest.bind(job)],
	])


## Étape « suite » du chargement : les parties légères (quelques ms chacune au banc #981), dans une seule image, chacune
## notée dans la sonde (« chargement <partie> ») et dans la ligne « Phases du chargement ». Sous un rendu lent (Xvfb,
## lavapipe), chaque image après le streamer prend plusieurs secondes : une étape par partie retardait le parcours d'une
## minute dans les tests graphiques.
func _load_rest(job: Dictionary) -> void:
	var parts: Array = [
		["velodrome", _load_velodrome],
		["ciel", func(): _apply_sky_params(streamer._theme_dict)],
		["decor", _load_decor.bind(job)],
		["portiques_gp", _load_markers],
		["segments", _load_segments.bind(job)],
		["menu", _load_menu],
		["fenetre", func(): streamer.update_window(0.0, 0.0, route.sample_point(0.0) + Vector3(0.0, 1.4, 0.0))],
	]
	for part in parts:
		var t0 := Time.get_ticks_usec()
		(part[1] as Callable).call()
		var ms := (Time.get_ticks_usec() - t0) / 1000.0
		PerfProbe.mark("chargement", str(part[0]), ms)
		(_load_phases["list"] as Array).append("%s %.0f" % [part[0], ms])
	_load_end(job)


## Une image : une étape du chargement, sinon une étape du préchauffage, jamais les deux (lot AC5), et aucune si
## l'affichage du menu a déjà pris plus de BUSY_MS dans l'image (warmup_plan.gd). Un chargement remplacé par une
## nouvelle demande de parcours (ou par une run Cyber-Rogue) est abandonné : le suivant refait tout.
func _step_loading() -> void:
	# Seul l'affichage du menu compte (écran de bilan : 46 ms au banc #981) : sous un rendu lent, tout le début de
	# l'image dépassait le seuil et le préchauffage allait deux fois moins vite (tour « flancs » de la CI).
	var busy_ms := _menu_frame_ms
	if _load_plan.pending() > 0:
		if _load_job.is_empty() or str(_load_job["id"]) != str(_route_id_requested):
			_load_plan.start([])
			_load_job = {}
			_load_world_pending = false
		elif _load_plan.may_step(busy_ms):
			var t0 := Time.get_ticks_usec()
			var name: String = _load_plan.step()
			(_load_phases["list"] as Array).append("%s %.0f" % [name, (Time.get_ticks_usec() - t0) / 1000.0])
		return
	# Décor du départ encore en route (tuiles, arbres, tronçons OSM et leurs doublures de shaders) : le préchauffage
	# attend, pour ne pas compiler ses shaders dans les mêmes images (banc rJ25J du 25/11, warmup_plan.gd STREAM_WAIT_MS).
	var streaming: bool = session_state != "RUNNING" and not rogue_host.is_active() and streamer.pending_count() > 0
	if _warmup.may_step(busy_ms, streaming) and _warmup.step() != "" and _warmup.pending() == 0:
		print("Préchauffage fini (ms) : %s (à %d ms)" % [_warmup.summary(), Time.get_ticks_msec()])


## Étape « vidage » : tuiles, arbres, bâtiments et horizon du parcours d'avant libérés ; son décor de route caché
## jusqu'à l'étape « decor » (un instant sans sol sous le menu, comme pendant la reconstruction des tuiles).
func _load_clear() -> void:
	streamer.clear()
	if living_decor != null:
		living_decor.visible = false
	if living_world != null:
		living_world.visible = false


func _load_streamer(job: Dictionary) -> void:
	route = job["route"]
	_route_loaded_id = job["id"]
	_random_season = ""   # saisons « au hasard » (lot U13b) : nouveau tirage pour ce parcours
	if route.live:
		live_world.adopt(job["path"], route)
	else:
		live_world.close()
		streamer.set_previews([])
	follow.loop_length_m = route.length_m if route.is_loop() else 0.0
	bots_model.loop_length_m = follow.loop_length_m
	follow.reset()
	_menu_s = 0.0
	# Changement de parcours : tronçons et tuiles vidés puis reconstruits autour de s = 0.
	streamer.set_world(route, job["path"])
	if living_world != null:
		living_world.set_route(route, float(streamer.get("_road_width_m")))
		living_world.terrain_material = streamer.get("_terrain_material")
	_load_world_pending = false


## Piste du vélodrome (plan VD §7.2, lots VD4 et VD5) : salle couverte à la place du monde ouvert (ni ciel,
## météo, herbe, personnages, animaux ni engins du décor de route) ; ambiance de la salle posée par
## _apply_sky_params, celle d'avant rendue au parcours suivant.
func _load_velodrome() -> void:
	if velodrome_hall == null:
		return
	if route.is_track():
		velodrome_hall.build(route, _quality_name)
		print("Salle du vélodrome : %d spectateurs (préréglage %s)" % [velodrome_hall.crowd_count, _quality_name])
	else:
		velodrome_hall.clear()
		velodrome_hall.restore(world_env.environment, sun)


func _load_decor(job: Dictionary) -> void:
	var track: bool = route.is_track()
	if living_decor != null:
		living_decor.set_route(route, job["path"], float(streamer.get("_road_width_m")))
		living_decor.visible = not track
	if living_world != null:
		living_world.visible = not track


## Portiques, Grand Prix, puis préchauffage unique (lot PI2) : une étape par image dès le menu, le départ attend
## la fin du plan ; il ne commence qu'après la dernière étape du chargement (_step_loading).
func _load_markers() -> void:
	var arch_every_m := SegmentMarkersModel.arch_every_m_from_file()
	segment_markers.set_route(route, arch_every_m, float(streamer.get("_road_width_m")), not route.live)
	gp_scene.set_route(route)
	_warmup.start(_warmup_steps())
	_wtf_warm_queued = false
	event_sounds.set_route(arch_every_m, route.length_m, route.is_loop(), SegmentMarkersModel.gate_jingles(segment_markers.marks),
		not route.live)


func _load_segments(job: Dictionary) -> void:
	segment_hud.set_segments(route.segments)
	var seg_profiles := {}   # profil de chaque segment pour la carte des records (lot N20)
	for seg in route.segments:
		seg_profiles[str(seg["id"])] = hud.vm.profile(route, float(seg["s_start"]), 0.0,
			float(seg["s_end"]) - float(seg["s_start"]), SEGMENT_PROFILE_COLUMNS)
	menu_flow.records.set_segments(route.segments, seg_profiles)
	# Fichier des records de remplacement (tests visuels) ; vide : celui du profil en cours (lot EC9).
	menu_flow.records_path = OS.get_environment("OPENRIDE_RECORDS_FILE")
	_route_profile = {"id": job["id"], "profile": hud.vm.profile(route, 0.0, 0.0, route.length_m, ROUTE_PROFILE_COLUMNS)}


func _load_menu() -> void:
	_refresh_menu()
	if route.segments_present:
		print("Segments du parcours : %d" % route.segments.size())


func _load_end(job: Dictionary) -> void:
	banner.clear_message("route")
	banner.clear_message("cue")
	if _cues.load_for_route(job["id"]):
		print("[essai] %d consignes chargées (%s)" % [_cues.cues.size(), CueModel.path_for(job["id"])])
	elif _cues.load_error != "":
		print("[essai] consignes ignorées (%s) : %s" % [CueModel.path_for(job["id"]), _cues.load_error])
	_load_job = {}
	print("Phases du chargement (ms) : ", ", ".join(PackedStringArray(_load_phases["list"])), ", fin")
	print("Parcours « %s » chargé : %.0f m, type %s, terrain %s (%s) (à %d ms)" % [job["id"], route.length_m, route.type,
			"présent" if streamer.has_terrain else "absent (sol plat)", job["path"], Time.get_ticks_msec()])
	ipc.test_log("route_loaded id=%s length_m=%.1f path=%s" % [job["id"], route.length_m, job["path"]])
	_probe.route_ready()   # démarrage : première image jouable comptée à partir d'ici (lot X15)


# --- messages du core --------------------------------------------------------------------

## Messages de test (--test-mode) : « screenshot » enregistre l'image affichée en PNG et journalise
## l'état des éléments du HUD (texte, visibilité, rectangle à l'écran), pour tests/visual_check.py ;
## « command » fait envoyer une commande par l'engine ;
## « key » et « mouse » jouent une touche ou la souris par le vrai chemin des entrées de Godot, en menu comme en
## séance ; « menu_state » journalise l'état des menus (banc des menus, tests/menu_bench.py) ;
## « freeze » fige le décor (vent, nuages, herbe, personnages, animaux) à un instant donné.
func _on_test_message(msg: Dictionary) -> void:
	if _test_key_held:   # touche simulée tenue : ce message attend son relâchement (_test_key, lot ML2)
		_test_queue.append(msg)
		return
	match str(msg.get("action", "")):
		"screenshot":
			_test_screenshot(str(msg.get("path", "")), str(msg.get("tag", "")))
		"freeze":   # scène figée à l'instant `t` (s), null : libérée (tests graphiques, lot X20)
			var t = msg.get("t", null)
			_freeze_t = float(t) if (typeof(t) == TYPE_INT or typeof(t) == TYPE_FLOAT) else NAN
			AnimClock.freeze(_freeze_t)
		"key":
			_test_key(str(msg.get("key", "")), bool(msg.get("shift", false)), int(msg.get("hold_ms", 100)))
		"mouse":
			_test_mouse(str(msg.get("kind", "click")), str(msg.get("item", "")), msg.get("at", []), int(msg.get("hold_ms", 0)))
		"menu_state":
			ipc.test_log("menu_state " + JSON.stringify(_test_menu_state(str(msg.get("req", "")))))
		"camera_view":   # vue de caméra imposée, sans transition (tour visuel, lot X21)
			camera_views.set_view(str(msg.get("view", "")), -1.0, "message de test")
			ipc.test_log("camera_view done=" + camera_views.effective())
		"sky_cycle":   # heure et date imposées au jour et à la nuit et aux saisons (tests graphiques du lot P19)
			_cycle_test = {"hour": msg.get("hour", null), "date": msg.get("date", null)}
			_apply_cycle_modes(str(msg.get("day_night", _day_mode)), str(msg.get("seasons", _season_mode)), true)
			ipc.test_log("sky_cycle " + JSON.stringify(atmosphere_view.test_info()))
		"weather":   # météo imposée (tests graphiques du lot P17)
			if living_decor != null and typeof(msg.get("weather")) == TYPE_DICTIONARY:
				living_decor.set_weather(msg["weather"])
		"menu_focus":   # focus sur un élément de l'écran courant du menu (tests graphiques du Garage, lot V8)
			menu_flow.menu.focus_item(str(msg.get("id", "")))
			_refresh_menu()
		"decor_place":   # véhicule ou cyclistes du décor posés près du cycliste (captures et contrôle des voies, lot P32)
			if living_decor != null:
				living_decor.test_place(msg)
		"avatar_camera":   # caméra de contrôle derrière (« follow ») ou à côté (« side ») de l'avatar (lot V6)
			_avatar_cam = str(msg.get("view", "")) if str(msg.get("view", "")) in ["follow", "side"] else ""
			avatar_view.set_visible_for_view(_avatar_view_name())
		"minimap_zoom":   # zoom de la mini-carte imposé (galerie du HUD, lot W24) : indice de MinimapModel.ZOOM_TEXTS
			_set_minimap_zoom(int(msg.get("zoom", MinimapModel.DEFAULT_ZOOM)))
			menu_flow.minimap_zoom = MinimapModel.ZOOM_TEXTS[_minimap_zoom] if menu_flow.minimap_zoom != "" else ""
		"command":   # commande du contrat envoyée par l'engine lui-même (pause, end_session…)
			ipc.send_command(str(msg.get("name", "")), msg.get("args", {}) if msg.get("args") is Dictionary else {})


## Touche simulée (nom de OS.find_keycode_from_string : « A », « Enter », « Escape »…, ou un caractère seul comme
## « @ », dont le code Godot est le code ASCII, lot O21) : appui, puis relâchement `hold_ms` plus tard, par Input.parse_input_event : même chemin qu'une vraie touche (_unhandled_input, key_map.gd).
## Lot ML2 : l'attente ne bloque plus l'image en cours (OS.delay_usec figeait le fil principal pendant tout l'appui,
## d'où une image de 150 ms à chaque appui des bancs, rML2 du 17 novembre, absente du jeu). Les images continuent
## pendant l'appui ; key_map.gd classe le relâchement avec la durée demandée (`_test_hold_s`), même à 1 image/s sous
## Xvfb ; les messages de test reçus pendant l'appui attendent le relâchement (`_test_queue`), dans l'ordre.
func _test_key(key_name: String, shift: bool, hold_ms: int) -> void:
	var code := OS.find_keycode_from_string(key_name)
	if code == KEY_NONE and key_name.length() == 1:
		code = key_name.to_upper().unicode_at(0) as Key
	if code == KEY_NONE:
		ipc.test_log("key unknown=%s" % key_name)
		return
	var down := InputEventKey.new()
	down.keycode = code
	down.physical_keycode = code
	down.shift_pressed = shift
	down.pressed = true
	if key_name.length() == 1:
		down.unicode = (key_name.to_upper() if shift else key_name.to_lower()).unicode_at(0)
	elif code == KEY_SPACE:
		down.unicode = 32
	_test_key_held = true
	Input.parse_input_event(down)
	Input.flush_buffered_events()
	var release_us := Time.get_ticks_usec() + maxi(hold_ms, 0) * 1000
	while Time.get_ticks_usec() < release_us:
		await get_tree().process_frame
	var up: InputEventKey = down.duplicate()
	up.pressed = false
	_test_hold_s[code] = maxi(hold_ms, 0) / 1000.0
	Input.parse_input_event(up)
	Input.flush_buffered_events()
	_test_hold_s.erase(code)
	ipc.test_log("key done=%s shift=%s hold_ms=%d" % [key_name, shift, hold_ms])
	_test_key_held = false
	while not _test_queue.is_empty() and not _test_key_held:   # messages arrivés pendant l'appui, dans l'ordre
		_on_test_message(_test_queue.pop_front())


## Souris simulée : `kind` click (bouton gauche), right, wheel_up, wheel_down ou move ; sur la rangée de l'élément
## `item` du menu, sinon au point `at` ([x, y] en pixels de la fenêtre), sinon au centre de la fenêtre. Déplacement,
## appui puis relâchement à l'image suivante (rangées mises en page), par Input.parse_input_event (même chemin que la
## vraie souris), traités tout de suite. `hold_ms` > 0 : bouton tenu ce temps avant le relâchement (appui long à la
## souris du banc des menus, audit du 30/11 : un bouton tenu ne valide ni ne revient qu'une fois).
func _test_mouse(kind: String, item: String, at, hold_ms: int = 0) -> void:
	await get_tree().process_frame   # mise en page des rangées tout juste affichées faite (conteneurs triés en différé)
	var to_pixels := get_viewport().get_final_transform()
	var pos := get_viewport().get_visible_rect().get_center() * to_pixels.get_scale()
	if item != "":
		var r: Rect2 = menu_view.item_rect(item)
		if not r.has_area():
			ipc.test_log("mouse hidden=%s" % item)
			return
		pos = to_pixels * r.get_center()
	elif at is Array and at.size() == 2:
		pos = Vector2(float(at[0]), float(at[1]))
	var move := InputEventMouseMotion.new()
	move.position = pos
	move.global_position = pos
	Input.parse_input_event(move)
	Input.flush_buffered_events()
	var buttons := {"click": MOUSE_BUTTON_LEFT, "right": MOUSE_BUTTON_RIGHT, "wheel_up": MOUSE_BUTTON_WHEEL_UP,
		"wheel_down": MOUSE_BUTTON_WHEEL_DOWN}
	if buttons.has(kind):
		var press := InputEventMouseButton.new()
		press.position = pos
		press.global_position = pos
		press.button_index = buttons[kind]
		press.button_mask = 1 << (int(buttons[kind]) - 1)
		press.pressed = true
		Input.parse_input_event(press)
		Input.flush_buffered_events()
		if hold_ms > 0:
			await get_tree().create_timer(hold_ms / 1000.0).timeout
		var release: InputEventMouseButton = press.duplicate()
		release.pressed = false
		release.button_mask = 0
		Input.parse_input_event(release)
		Input.flush_buffered_events()
	ipc.test_log("mouse done=%s item=%s at=%d,%d hold_ms=%d" % [kind, item, int(pos.x), int(pos.y), hold_ms])


## État des menus pour le banc (`req` : numéro de la demande, rendu tel quel) : écran, titre, focus, éléments,
## rangées affichées avec leur rectangle en pixels, aide des boutons, pastilles des appareils, carte de détail, séance,
## monde ouvert, Cyber-Rogue.
func _test_menu_state(req: String) -> Dictionary:
	_flush_menu()   # rangées affichées à jour de la dernière demande
	var st: Dictionary = menu_flow.state()
	var items: Array = []
	for it in st["items"]:
		items.append({"id": str(it.get("id", "")), "label": str(it.get("label", "")), "detail": str(it.get("detail", "")),
			"enabled": bool(it.get("enabled", true))})
	var focus := int(st["focus"])
	var to_pixels := get_viewport().get_final_transform()
	var rows: Array = []
	for row in menu_view.test_rows():
		var r: Rect2 = to_pixels * (row["rect"] as Rect2)
		rows.append({"id": row["id"], "text": row["text"], "focused": row["focused"],
			"rect": [r.position.x, r.position.y, r.size.x, r.size.y]})
	var world := {"visible": world_menu_view != null and world_menu_view.visible}
	if world["visible"]:
		world["state"] = str(world_menu_view.vm.state)
		world["help"] = world_menu_view.help_label.text
		world["body"] = world_menu_view.body_label.text
		world["hint"] = world_menu_view.hint_text()
	return {"req": req, "visible": menu_view.visible, "screen": st["screen"], "title": st["title"],
		"status": st["status"], "focus": focus, "focus_id": items[focus]["id"] if focus >= 0 and focus < items.size() else "",
		"group": menu_flow.settings_group, "editing": st["editing"], "items": items, "rows": rows,
		"hint": menu_view.hint_text(), "devices": menu_view.devices.text() if menu_view.devices.visible else "",
		"card": menu_view.card.text() if menu_view.card.visible else "", "session_state": menu_flow.session_state, "world_menu": world,
		"rogue": rogue_host.is_active(), "hud": hud.visible,
		"markers": segment_markers != null and segment_markers.visible, "quality": _quality_name,
		"s_m": float(_last_state.get("s", 0.0)) if _last_state.get("s", null) != null else 0.0}


## Décor posé en plusieurs images après les tuiles : tronçons d'herbe du bord pas encore remplis (lot Y22) et
## forêts lointaines en attente (lot Y5). Une scène de référence est capturée quand ce compte est à 0.
## Core non joignable : la scène est figée exprès (_process), le décor n'avancera plus, rien n'est en attente.
func _decor_pending() -> int:
	if banner.has_message("core_lost"):
		return 0
	var n := 0
	if living_world != null and living_world.grass != null:
		n += living_world.grass.pending_count()
	if streamer.forest_impostors != null:
		n += streamer.forest_impostors.pending_tiles()
	return n


func _avatar_info() -> Dictionary:
	if avatar_view == null:
		return {}
	var info: Dictionary = avatar_view.test_info()
	info["standing"] = avatar_model.standing
	info["crank"] = avatar_model.crank_angle
	info["crank_turned"] = avatar_model.crank_turned   # avance réelle, sans repli à 2π
	info["crank_clock_s"] = avatar_model.clock_s       # instant de la pose capturée (et non de l'écriture du PNG)
	info["lane_m"] = follow.lane_m            # écart à l'axe affiché (lot AS2)
	info["camera_lane_m"] = follow.camera_lane_m
	info["on_screen"] = avatar_view.visible and not camera.is_position_behind(avatar_view.global_position + Vector3(0.0, 1.0, 0.0)) \
		and get_viewport().get_visible_rect().has_point(camera.unproject_position(avatar_view.global_position + Vector3(0.0, 1.0, 0.0)))
	return info


## Photo automatique (photo_moments_model.gd) : image déjà rendue (celle du passage de la ligne pour
## l'arrivée, avant que le bilan ne la couvre), écrite en JPEG en tâche de fond (bg_tasks.gd) sous
## ~/OpenRide/Captures/<séance>/. Jamais sans écran, ni en mode test (bancs, CI) sauf si `OPENRIDE_CAPTURES_DIR`
## donne un autre dossier (captures de validation), ni sous un menu plein écran (record).
func _take_photo(req: Dictionary) -> void:
	var base := OS.get_environment("OPENRIDE_CAPTURES_DIR")
	if (ipc.test_mode and base == "") or DisplayServer.get_name() == "headless":
		return
	if str(req.get("kind", "")) != PhotoMomentsModel.KIND_FINISH and _full_screen_menu():
		return
	var shot_us := Time.get_ticks_usec()
	var img := get_viewport().get_texture().get_image()
	_probe.mark_capture((Time.get_ticks_usec() - shot_us) / 1000.0)
	if img == null or img.is_empty():
		return
	var file: String = photo_moments.add_photo(req, Time.get_datetime_dict_from_system())
	if base == "":
		base = ThemeLoader._home_dir().path_join(PhotoMomentsModel.BASE_DIR)
	var dir := base.path_join(photo_moments.folder)
	BgTasks.add(func() -> void:
		DirAccess.make_dir_recursive_absolute(dir)
		var err := img.save_jpg(dir.path_join(file), 0.85)
		if err != OK:
			push_warning("Photo automatique non écrite (%s) : erreur %d" % [file, err]), false, "photo automatique")
	print("Photo automatique : %s/%s" % [photo_moments.folder, file])


func _test_screenshot(path: String, tag: String) -> void:
	# Menu à jour de la dernière commande avant l'image (mise à jour une fois par image depuis le lot ML1) :
	# sous Xvfb à 1 ou 2 images/s, la capture pouvait montrer l'écran d'avant (« Garage : avatar » au lieu de
	# « Taille », garage_modif de visual_check.py).
	_flush_menu()
	await RenderingServer.frame_post_draw
	var shot_us := Time.get_ticks_usec()
	var img := get_viewport().get_texture().get_image()
	var err := img.save_png(path) if path != "" else ERR_FILE_BAD_PATH
	# Coût de la lecture et de l'écriture, retiré de l'image par la sonde (lots X35 et PI1).
	_probe.mark_capture((Time.get_ticks_usec() - shot_us) / 1000.0)
	var widgets := {}
	var nodes := {
		"panel": hud.panel_center, "power": hud.power_val, "speed": hud.speed_val, "cadence": hud.cadence_val,
		"hr": hud.hr_val, "grade": hud.grade_val, "distance": hud.distance_val,
		"notice": hud.notice_label, "banner": banner, "menu": menu_view, "menu_title": menu_view.title_label,
		"menu_card": menu_view.card, "confirm_card": menu_view.confirm_card, "confirm_question": menu_view._confirm_question, "garage_preview": menu_view.preview, "button_bar": menu_view.button_bar,
		"erg_title": erg_panel.title_label, "erg_target": erg_panel.target_label,
		"erg_remaining": erg_panel.remaining_label, "erg_next": erg_panel.next_label, "erg_hist": erg_panel.histogram, "chart_erg": erg_panel.chart, "chart_sim": chart_sim,
		"bots_panel": hud.panel_bots, "bots_line1": hud.bots_lines[0], "bots_line2": hud.bots_lines[1],
		"bots_gap1": hud.bots_gaps[0],
		"bots_jerseys": hud.jerseys_label, "segment_panel": hud.panel_segment,
		"segment_title": hud.segment_title, "segment_main": hud.segment_main, "bonus_panel": hud.panel_bonus,
		"bonus_held": hud.bonus_held, "panel_left": hud.panel_left, "panel_right": hud.panel_right,
		"profile": hud.profile_panel,
		"power_caption": hud.power_val.get_meta("caption"), "speed_caption": hud.speed_val.get_meta("caption"),
		"cadence_caption": hud.cadence_val.get_meta("caption"), "hr_caption": hud.hr_val.get_meta("caption"),
		"grade_caption": hud.grade_val.get_meta("caption"),
		"gear": hud.gear_val, "time": hud.time_val,
		"wind": hud.panel_wind, "wind_speed": hud.wind_speed_label, "wind_direction": hud.wind_dir_label,
		"draft": hud.draft_label, "draft_w": hud.draft_w_label,
		"minimap": minimap_view,
	}
	# Rectangles en pixels de l'image : la mise à l'échelle canvas_items (base 1280×720) est appliquée.
	var to_pixels := get_viewport().get_final_transform()
	for key in nodes:
		var c: Control = nodes[key]
		var r := to_pixels * c.get_global_rect()
		widgets[key] = {
			"text": c.text if c is Label else _widget_text(key),
			"visible": c.is_visible_in_tree(),
			"rect": [r.position.x, r.position.y, r.size.x, r.size.y],
			"color": c.modulate.to_html(false),   # teinte du nœud (zones de la puissance et de la FC)
		}
	# Voisins immédiats : la ligne de l'encart qui porte leur triangle (lot X22), cachée sans voisin affiché.
	for dir in ["ahead", "behind"]:
		var line: Label = hud.neighbor_line(dir)
		var r := to_pixels * line.get_global_rect() if line != null else Rect2()
		widgets["bots_" + dir] = {"text": line.text if line != null else "", "visible": line != null,
			"rect": [r.position.x, r.position.y, r.size.x, r.size.y]}
	var meshes := 0
	for n in streamer.find_children("*", "MeshInstance3D", true, false):
		if (n as MeshInstance3D).is_visible_in_tree():
			meshes += 1
	var info := {
		"tag": tag, "path": path, "ok": err == OK, "size": [img.get_width(), img.get_height()],
		"fps": Engine.get_frames_per_second(), "meshes": meshes, "ticks_ms": Time.get_ticks_msec(),
		"quality": _quality_name,
		# État de la séance du core (RUNNING, PAUSED…) pour les bancs : plus écrit à l'écran depuis le lot NI1.
		"session_state": str(_last_state.get("session_state", "")),
		"menu_clipped": menu_view.clipped_labels() if menu_view.visible else [],
		"ui_scale": to_pixels.get_scale().x,
		"draw_calls": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		"triangles": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
		"streaming_pending": streamer.pending_count(),   # tuiles voulues pas encore affichées (tour visuel, X21)
		"decor_pending": _decor_pending(),   # herbe du bord et forêts lointaines pas encore posées (lot Y22)
		"camera": [camera.global_position.x, camera.global_position.y, camera.global_position.z],
		"camera_clock_s": _camera_clock_us / 1000000.0,
		"camera_view": camera_views.effective(), "camera_transition": camera_views.in_transition(),
		"widgets": widgets,
		"decor": living_decor.test_info(camera) if living_decor != null else {},
		"bots": bots_view.test_info(camera) if bots_view != null else {},
		"start_screen": start_screen.test_info() if start_screen != null else {},
		"avatar": _avatar_info(),
		"garage": _garage_info(),
		"rogue": rogue_host.test_info(),
		"wtf": wtf_scene.test_info(),
		"survivor": survivor_view.test_info() if survivor_view != null else {},
		"grandprix": gp_view.test_info() if gp_view != null else {},
		"grandprix_scene": gp_scene.test_info() if gp_scene != null else {},
		"survivor_arches": segment_markers.survivor_arches().size() if segment_markers != null else 0,
		"track": track_view.test_info() if track_view != null else {},
		"feedback": feedback_view.test_info() if feedback_view != null else {},
		"scoreboard": velodrome_hall.scoreboard_text() if velodrome_hall != null else "",
	}
	ipc.test_log("screenshot " + JSON.stringify(info))


## Garage (lot V8) pour les tests : solde, choix, avatar enregistré et brouillon, états des pièces, aperçu 3D.
func _garage_info() -> Dictionary:
	var g = menu_flow.garage
	var states := {}
	for it in g.items:
		states[str(it["id"])] = str(it.get("state", ""))
	var out := {"enabled": g.enabled, "level": g.level, "coins": g.coins, "equipped": g.equipped, "avatar": g.saved_avatar,
		"draft": g.draft_avatar, "dirty": g.is_dirty(), "message": g.message, "states": states, "preview": {}}
	if menu_view.preview.visible:
		out["preview"] = menu_view.preview.test_info()
	return out


## Texte des zones composées du menu (éléments, appareils, bilan), pour les tests graphiques.
func _widget_text(key: String) -> String:
	if key == "menu":
		return "%s || %s || %s || %s || %s || %s" % [menu_view.status_label.text, menu_view.items_text(),
				menu_view.collection.view_text() if menu_view.collection.visible else "",
				menu_view.devices.text() if menu_view.devices.visible else "",
				(menu_view.summary.text() + " || " + menu_view.summary.progress_text()) if menu_view.summary.visible else "", menu_view.card.text() if menu_view.card.visible else ""]
	if key == "minimap":
		return minimap_view.describe()
	return ""


## Avatar (lot V6) : réglages du profil et FTP du hello_ack (core sans `progression` : avatar par défaut).
func _configure_avatar() -> void:
	var prog = ipc.core_config.get("progression", {})
	var raw = prog.get("avatar") if prog is Dictionary else null
	camera_views.has_avatar = prog is Dictionary and not prog.is_empty()   # sans avatar : vue subjective seule (2.0-CAM-3)
	avatar_model.configure(raw, float(ipc.core_config.get("ftp_w", 0.0)))
	avatar_view.configure(avatar_model.settings, 0)
	avatar_view.set_visible_for_view(_avatar_view_name())


## Place du cycliste à `s` : dans la voie de droite, à `lateral` de l'axe (RoadBuilder.RIDER_LATERAL_M, lot P32 ;
## en séance avec des bots, `lane_m` du core, lot AS2) ; `heading` en radians. La caméra, l'avatar et la vue des
## menus en partent.
## Piste relevée (lot VD4) : roulis de l'avatar (relèvement sous lui, radians) et part de ce roulis prise par la caméra.
const CAMERA_BANK_SHARE := 0.5
var _bank_roll := 0.0
## Cap des caméras de séance (lot CY1) : cap du vélo lissé en CAMERA_YAW_TAU_S secondes ; NAN : à reprendre tel quel.
const CAMERA_YAW_TAU_S := 0.35
const CAMERA_YAW_JUMP_M := 5.0   # écart de position d'une image à l'autre au-delà duquel le cap est repris tel quel
var _camera_yaw := NAN
var _camera_yaw_s := NAN


func _rider_point(s: float, heading: float, lateral: float = RoadBuilder.RIDER_LATERAL_M) -> Vector3:
	return route.sample_point(s) + route.bank_right(s, heading) * lateral   # remonté sur la pente d'une piste (VD4)


## Cyber-Rogue : l'avatar du joueur roule et pédale sur le ruban (ou la grille) de la scène du mode, vu de la
## caméra de suivi de la scène. Avant la recette R14 (8 novembre), il restait figé là où le monde classique
## l'avait laissé, et l'écran passait pour bloqué.
func _step_rogue_avatar(now_us: int) -> void:
	if avatar_view == null or banner.has_message("core_lost"):
		return
	_bank_roll = 0.0
	# sans avatar : rien (2.0-CAM-3) ; vue « sur le vélo » du mode (lot R23) : caché, comme en vue subjective
	var shown: bool = camera_views.has_avatar and not rogue_host.scene.is_rider_view()
	avatar_view.set_visible_for_view("follow_near" if shown else "subjective")
	avatar_view.scale = Vector3.ONE
	_step_avatar(rogue_host.scene.rider_point(), 0.0, 0.0, now_us, rogue_host.scene.rider_pitch_deg())


## Vue de caméra courante (l'avatar est masqué en subjective) ; une caméra de contrôle de test prend le pas.
func _avatar_view_name() -> String:
	return _avatar_cam if _avatar_cam != "" else camera_views.effective()


## Une fois par image : pédalier et position du modèle d'après la dernière trame, avatar posé sur la route.
## `pos` : point de la route sous le cycliste (déjà à l'échelle du relief), `heading` (cap) et `roll` (roulis) en
## radians, de rider_pose.gd (lot CY1).
func _step_avatar(pos: Vector3, heading: float, roll: float, now_us: int, pitch_deg: float) -> void:
	if avatar_view == null:
		return
	var paused := session_state == "PAUSED"
	avatar_model.update(now_us / 1000000.0, _last_state.get("cadence", null), _last_state.get("power", null),
		_last_state.get("grade", null), paused)
	if bike_lights != null:
		bike_lights.place(pos, Vector3(deg_to_rad(pitch_deg), -heading, roll))
	if not avatar_view.visible:
		return
	avatar_view.apply(avatar_model)
	var v = _last_state.get("v", 0.0)
	avatar_view.set_speed(float(v) * 3.6 if (v is float or v is int) else 0.0, now_us / 1000000.0)
	avatar_view.position = pos
	avatar_view.rotation = Vector3(deg_to_rad(pitch_deg), -heading, roll)
	if _avatar_cam != "":
		var fwd := Vector3(sin(heading), 0.0, -cos(heading))
		var right := Vector3(cos(heading), 0.0, sin(heading))
		if _avatar_cam == "side":
			camera.global_position = pos + right * 3.2 + Vector3(0.0, 1.0, 0.0)
		else:
			camera.global_position = pos - fwd * 3.0 + Vector3(0.0, 1.7, 0.0)
		camera.look_at(pos + Vector3(0.0, 0.95, 0.0), Vector3.UP)


## Équipement affiché (lot V7) : `look` de chaque identifiant (message `garage`), identifiants équipés
## (hello_ack puis `progression`).
var _look_of_id := {}
var _equipped_ids := {}


func _on_garage(items: Array) -> void:
	_look_of_id.clear()
	for it in items:
		if it is Dictionary:
			_look_of_id[it.get("id")] = it.get("look")
	_apply_equipment()
	menu_flow.on_garage(items)
	_refresh_menu()


## `xp_result` de fin de séance (lot V9) : bilan dans le résumé.
## Retour d'essai du 22/11 : le bandeau du haut masquait le titre et « Rejouer » ; « Niveau N ! » reste écrit en
## vert dans le bloc « Progression » du bilan, le bandeau n'est plus affiché sur la fin de séance.
func _on_xp_result(msg: Dictionary) -> void:
	menu_flow.on_xp_result(msg)
	menu_view.summary.animate = _quality_name != "low"
	_refresh_menu()


## `progression` après equip, buy ou set_avatar : l'avatar et l'équipement affichés suivent, le catalogue
## est redemandé (états des pièces) et le Garage se met à jour.
func _on_progression(msg: Dictionary) -> void:
	var eq = msg.get("equipped")
	_equipped_ids = eq if eq is Dictionary else {}
	var prog := {}
	for key in ["level", "xp", "xp_level_start", "xp_next_level", "coins", "equipped", "avatar", "lives"]:
		if msg.has(key):
			prog[key] = msg[key]
	ipc.core_config["progression"] = prog
	_configure_avatar()
	_apply_equipment()
	menu_flow.on_progression(msg)
	# Toujours redemandé : la réponse donne aussi l'apparence (`look`) des pièces équipées. Le core n'envoie
	# `progression` qu'hors séance (Garage, bilan) ; au bilan (`FINISHED`), il accepte le Garage (lot GB1).
	ipc.request_garage()
	_refresh_menu()


func _apply_equipment() -> void:
	var looks := EquipmentMeshes.equip_looks(_equipped_ids, _look_of_id)
	if avatar_view != null:
		avatar_view.set_equipment(looks)
	if sound_player != null:
		sound_player.model.set_wheel_kind(EquipmentMeshes.wheel_sound(str(looks["wheels"])))


func _on_hello_ack(_ack: Dictionary) -> void:
	_configure_avatar()
	_apply_profile()
	var prog = ipc.core_config.get("progression", {})
	menu_flow.on_hello_progression(prog)
	var eq = prog.get("equipped") if prog is Dictionary else null
	_equipped_ids = eq if eq is Dictionary else {}
	_apply_equipment()
	if menu_flow.garage_listable():
		# Garage refusé en séance (`busy`) : nouvelle poignée de main en roulant (core gelé puis revenu), le core
		# répondait « Garage impossible pendant une séance » (lot ME2) ; l'écran Garage le redemande à l'ouverture.
		ipc.request_garage()
	# ipc.core_config garde ftp_w, gears_total et theme pour l'affichage. Core (re)démarré : listes
	# redemandées au prochain état affichant le menu. Modes de l'accueil : hello_ack.config.modes
	# (2.0 ; absent en 1.0).
	menu_flow.lists_needed()
	var ch := str(ipc.core_config.get("chart", "hidden"))
	if ch != chart_mode and ch in WorkoutChartView.MODES:
		chart_mode = ch
		_apply_chart_mode()
	menu_flow.menu.set_modes(ipc.core_config.get("modes"))
	menu_flow.menu.set_track_events(ipc.core_config.get("track"))   # écran Prêt du vélodrome (lot VD10)
	menu_flow.menu.set_mode_routes(ipc.core_config.get("mode_routes"))   # parcours propres aux modes (lot GP13)
	menu_flow.menu.set_free_route_tag(ipc.core_config.get("free_route_tag"))   # parcours de mode restés libres (lot GPL1)
	if not menu_flow.routes_raw.is_empty():
		menu_flow.set_routes(menu_flow.routes_raw)   # table reçue après la liste : parcours des modes recalculés
	menu_flow.on_hello_interrupted(ipc.core_config.get("interrupted"))   # lot O34
	menu_flow.rogue.configure(ipc.core_config.get("rogue"))
	# Derniers choix du profil (lot O32) : bot, fantôme, entraînement, départ du monde ouvert.
	var last = ipc.core_config.get("last_choices")
	menu_flow.menu.set_last_choices(last)
	world_menu_view.vm.set_last_start(last.get("open_world") if last is Dictionary else null)
	menu_flow.set_versions(ipc.engine_version, ipc.core_version)


## Option « gravel » et biome du décor choisis au menu (lot U16) : au lancement, `--gravel=` et `--biome=` décident
## (le lanceur y met `[gravel] mode` et `[render] biome`) ; seule une valeur changée ensuite au menu change le
## décor, pour que les bancs gardent leur gravel et leur biome forcés. Ruban, ou décor entier, reconstruit.
func _apply_gravel(mode: String) -> void:
	if mode in RoadSurface.MODES:
		if _gravel_setting != "" and mode != _gravel_setting and mode != streamer.gravel_mode:
			streamer.set_gravel_mode(mode)
			print("Gravel : ", mode)
		_gravel_setting = mode


func _apply_biome(id: String) -> void:
	if id == "auto" or BiomeIds.is_biome(id):
		if _biome_setting != "" and id != _biome_setting and id != streamer.forced_biome:
			streamer.forced_biome = id
			if _route_loaded_id != "" and _route_job.is_empty() and not _load_world_pending:   # monde vidé (run Cyber-Rogue) : rechargé au retour
				streamer.set_world(route, _route_path(str(_route_id_requested)))   # décor reconstruit avec le biome
			_apply_sky_params(_theme_dict)
			print("Biome : ", id)
		_biome_setting = id


## Jour et nuit, saisons (lot P19) : chaque réglage coupe tout son effet, indépendamment de l'autre.
## `month` (lot U13b) : réglage `render.month` ; vide : inchangé. Passer en `random` tire une nouvelle saison.
func _apply_cycle_modes(day_mode: String, season_mode: String, force: bool = false, month: String = "") -> void:
	var d := day_mode if day_mode in SkyCycle.DAY_MODES else "off"
	var s := season_mode if season_mode in SkyCycle.SEASON_MODES else "off"
	var m := month if month == "pc" or month in SkyCycle.MONTHS else _month_setting
	if d == _day_mode and s == _season_mode and m == _month_setting and not force:
		return
	if s == "random" and _season_mode != "random":
		_random_season = ""   # nouveau tirage au prochain pas du cycle
	_day_mode = d
	_season_mode = s
	_month_setting = m
	print("Jour et nuit : %s ; saisons : %s ; mois : %s" % [d, s, m])
	_step_cycle(Time.get_ticks_msec() / 1000.0, true)


## Biome le plus présent d'un dictionnaire de poids (voisinage sonore de living_world.gd, lot U11) ; "" sans poids.
static func _dominant_biome(weights: Variant) -> String:
	var best := ""
	var w := 0.0
	if typeof(weights) == TYPE_DICTIONARY:
		for b in weights:
			if float(weights[b]) > w:
				w = float(weights[b])
				best = str(b)
	return best


## Lumière de l'heure et paramètres de la saison posés dans la scène ; `force` : tout de suite.
func _step_cycle(now_s: float, force: bool = false) -> void:
	if not force and now_s - _cycle_at < CYCLE_PERIOD_S:
		return
	_cycle_at = now_s
	# Vélodrome (salle éclairée, VD5) : ni jour ni nuit, quel que soit le réglage (13 novembre)
	var indoor: bool = route != null and route.is_track()
	var day_mode := SkyCycle.effective_day_mode(_day_mode, indoor)
	if day_mode == "off" and _season_mode == "off" and not atmosphere_view.cycle_active() and _season_applied.is_empty() \
			and not NightLights.enabled:
		return
	var lat := NAN
	var lon := NAN
	if route != null and route.lat.size() > 0:
		lat = route.lat[0]
		lon = route.lon[0]
	var tz: Dictionary = Time.get_time_zone_from_system()
	var now: Dictionary = Time.get_datetime_dict_from_system()
	now["bias"] = int(tz.get("bias", 0))
	var date: Dictionary = _cycle_test["date"] if typeof(_cycle_test.get("date")) == TYPE_DICTIONARY \
		else SkyCycle.date_for_month(_month_setting, Time.get_date_dict_from_system())
	var hour = _cycle_test.get("hour", null)
	# Mode `random` (lot U13b) : une saison tirée par parcours chargé (pas par révision du monde ouvert).
	var season_mode := _season_mode
	if _season_mode == "random":
		if _random_season == "":
			_random_season = SkyCycle.random_season(randf())
			print("Saison tirée au hasard : ", _random_season)
		season_mode = _random_season
	# Saison du biome sous la roue (lot U13) : poids des biomes lissés au point du cycliste ; vides sans biome.
	var weights := {}
	if season_mode == "date" and atmosphere_view.atmosphere != null:
		weights = atmosphere_view.atmosphere.smoothed_weights(float(atmosphere_view.current.get("s", 0.0)))
	var out := SkyCycle.evaluate(day_mode, season_mode, _theme_dict, lat, lon, date,
		float(_last_state.get("elapsed_s", 0.0)), now, float(hour) if hour != null else NAN, weights)
	var light: Dictionary = out["daylight"]
	var lit := bool(light.get("active", false))
	if lit or atmosphere_view.cycle_active():
		atmosphere_view.set_cycle(light if lit else {})
		if indoor:
			_apply_indoor()   # lumière de la salle reposée par-dessus le ciel d'aujourd'hui
	# Lot P35 : sons d'ambiance à l'heure de la scène, phares des véhicules au coucher, lumières de nuit
	if living_world != null:
		living_world.solar_hour = float(light["solar_hour"]) if lit else NAN
	if living_decor != null:
		living_decor.set_sun_elevation(float(light["sun_elevation_deg"]) if lit else NAN)
	var glow := NightLights.level(light)
	if glow != NightLights.current or lit != NightLights.enabled:
		NightLights.apply(glow, lit)
	var season: Dictionary = out["season"]
	var params: Dictionary = season["params"] if bool(season["active"]) else {}
	# Pas de neige dans un paysage en feu (DB2, volcano_fx.gd `melt_snow`) : la limite ne descend plus l'hiver
	if not params.is_empty() and living_world != null and living_world.get("volcano") != null:
		params = living_world.volcano.melt_snow(params)
	if params != _season_applied:
		_season_applied = params
		var p: Dictionary = params if not params.is_empty() else SeasonModel.NEUTRAL
		SeasonModel.apply_globals(p)
		if streamer.tree_renderer != null:
			streamer.tree_renderer.set_winter(float(p.get("bare", 0.0)) > 0.0)
		if sound_player != null and sound_player.get("ambience") != null:
			sound_player.ambience.set_season(p)
		if living_decor != null:
			living_decor.season_falling_leaves = float(p.get("falling_leaves", 0.0))


func _on_core_error(code: String, message: String) -> void:
	if world_menu_view != null and world_menu_view.visible:
		world_menu_view.vm.on_error(code, message)
		world_menu_view.update_display()
	var explained: bool = menu_flow.explains_error(code)   # départ refusé, expliqué sur l'écran Prêt (lot RT4)
	menu_flow.on_error(code, message)
	_refresh_menu()
	if explained:
		print("Erreur du core (expliquée à l'écran Prêt) : ", code, " : ", message)
		return
	banner.show_message("error", "Erreur du core [%s] : %s" % [code, message], ERROR_MIN_S)
	banner.set_sticky("error", session_state == "ERROR")


func _on_core_shutdown() -> void:
	menu_flow.session_state = ""   # plus de core : menu caché jusqu'à la trame suivante
	_refresh_menu()
	banner.clear_message("core_lost")
	banner.show_message("shutdown", "Le core s'est arrêté")


func _on_core_lost() -> void:
	if not banner.has_message("shutdown"):
		banner.show_message("core_lost", "Core non joignable (nouvel essai chaque seconde)")


func _on_core_returned() -> void:
	banner.clear_message("core_lost")


func _on_command_failed(cmd_name: String) -> void:
	menu_flow.on_command_failed(cmd_name)
	if cmd_name in IpcClientScript.LIST_COMMANDS:
		return   # liste sans réponse : le menu l'indique (signal list_failed), pas de bandeau
	banner.show_message("command", "Commande « %s » sans réponse du core" % cmd_name, ERROR_MIN_S)


func _on_state_received(state: Dictionary) -> void:
	if not _first_state_logged:
		_first_state_logged = true
		print("Premier état reçu du core : ", state.get("session_state", "?"), " trainer=", state.get("trainer_status", "?"))
	banner.clear_message("shutdown")
	_last_state = menu_flow.with_devices(state)
	if DevicesViewModel.trainer_busy(_last_state):
		banner.show_message("trainer_busy", DevicesViewModel.TRAINER_BUSY_TEXT)
	else:
		banner.clear_message("trainer_busy")
	# Fin d'un entraînement (1er novembre) : RÉSULTAT et consigne de fin communs (feedback_model.gd, lot RT1).
	var end_turn := HudViewModel.end_u_turn_text(_dir, state)
	if end_turn != "":
		banner.show_message("press", end_turn, PRESS_HINT_S)
	_dir = HudViewModel.direction_of(state)
	_check_latency(state)
	for act in menu_flow.on_state(state, Time.get_ticks_msec() / 1000.0):
		_run_menu_action(act)
	# Écran « Start your engines » pendant l'attente du départ ; feux verts quand la séance part.
	var waiting: bool = not menu_flow.start_wait.is_empty()
	if waiting:
		if not _was_start_waiting:
			start_screen.set_route(_start_route_card(state.get("route_id", null)))
		start_screen.set_goal(_start_goal(state))   # lot RT2 : objectif écrit avant le départ
		start_screen.show_wait(menu_flow.start_wait, float(state.get("cadence", 0.0)))
		# Préchauffage des gags WTF sous l'écran d'attente, pas à RUNNING (lot Y20) ; Cyber-Rogue : rogue_host.gd.
		if menu_flow.menu.mode == "wtf" and not wtf_scene.warmed() and not _wtf_warm_queued:
			_wtf_warm_queued = true   # étape du préchauffage unique (lot PI2) : une image à elle, avant le départ
			_warmup.add("wtf", func(): wtf_scene.warm_up(camera))
	elif _was_start_waiting and str(state.get("session_state", "")) == "RUNNING":
		start_screen.show_go()
	else:
		start_screen.show_wait(null, 0.0)
		if str(state.get("session_state", "")) != "RUNNING":   # séance finie ou en pause : pas de feux sur le bilan
			start_screen.cancel_go()
	if not waiting:
		_wtf_warm_queued = false
	_was_start_waiting = waiting
	_refresh_menu()
	var new_session_state := str(state.get("session_state", ""))
	var previous_session_state := session_state
	if new_session_state != session_state:
		session_state = new_session_state
		if streamer.shader_warm != null:   # lot AC6 : rien de caché en séance (une tuile retardée se verrait)
			streamer.shader_warm.set_active(session_state != "RUNNING")
		# Rappel des commandes au départ et à la reprise ; effacé hors séance.
		if session_state == "RUNNING" and HudViewModel.is_ftp_warmup(state.get("erg", null)):
			banner.show_message("controls", HudViewModel.ftp_warmup_text(), CONTROLS_HINT_S)
		elif session_state == "RUNNING" and str(state.get("mode", "")) == "ROGUE":
			banner.clear_message("controls")   # lot R22 : le HUD du mode montre les boutons utiles en bas
		elif session_state == "RUNNING":
			banner.show_message("controls", HudViewModel.controls_text(state.get("erg", null) != null,
					str(state["erg"].get("kind", "workout")) if state.get("erg", null) is Dictionary else "workout",
					str(state.get("mode", "")) == "ROGUE"), CONTROLS_HINT_S)
		else:
			banner.clear_message("controls")
	# Test de FTP : rappel affiché à l'entrée dans la rampe, où + et − sont bloqués.
	var locked: bool = state.get("erg", null) is Dictionary and bool(state["erg"].get("bias_locked", false))
	if locked and not _bias_locked:
		banner.show_message("controls", HudViewModel.bias_locked_text(), CONTROLS_HINT_S)
	_bias_locked = locked
	if new_session_state != previous_session_state:
		# Une erreur reste au moins 5 s ; au-delà, elle reste tant que la séance est en ERROR.
		if banner.has_message("error"):
			banner.set_sticky("error", session_state == "ERROR")
	var route_id = state.get("route_id", null)
	if live_world.route != null:
		live_world.on_open_world(ipc.open_world)
	if world_menu_view != null and world_menu_view.visible:
		# Le monde est prêt : le menu se ferme et la balade démarre (départ au pédalage, lot W18).
		var ow_act: Dictionary = world_menu_view.vm.on_session(session_state, str(route_id))
		if not ow_act.is_empty():
			world_menu_view.close()
			if ow_act["action"] == "start":
				_run_menu_action(ow_act)
			_refresh_menu()
	# Aucun parcours choisi : la démo tourne en fond des menus (lot N6). Pendant une run Cyber-Rogue, pause
	# comprise, le monde classique reste gelé et vide (lot R-gel) : la pause demandait la démo, construite en
	# entier sous la scène du mode (images de 140 ms vers 104 s, passes PC r842b et r842c du 12 novembre).
	route_id = RogueHost.classic_route_id(route_id, menu_flow.is_visible(), rogue_host.is_active(), DEMO_ROUTE_ID)
	if route_id != _route_id_requested:
		_request_route(route_id)
	var running := session_state == "RUNNING"
	# Une seule heure de réception pour le cycliste et les bots de la trame : le core les donne au même instant.
	var t_frame_us := Time.get_ticks_usec()
	follow.push_frame(t_frame_us, float(state.get("s", 0.0)), float(state.get("v", 0.0)), running,
		HudViewModel.direction_of(state))   # sens de la marche après un demi-tour (lot N17)
	ipc.test_log("state seq=%d s=%.3f session=%s" % [int(state.get("seq", 0)), float(state.get("s", 0.0)), session_state])

	if running and route != null:
		_give_cues(state)
	if running:
		var live: Dictionary = _live_cue.poll(Time.get_ticks_msec())
		if not live.is_empty():
			banner.show_message("cue", live["text"], live["duration_s"])
			print("[essai] consigne en direct (%s) : %s" % [live["kind"], live["text"]])
	var in_session := running or session_state == "PAUSED"
	# Keirin (lot VD9) : le derny roule avec les bots (même extrapolation, même dessin), nommé « Derny ».
	bots_model.push(TrackHudModel.bots_with_pacer(state) if in_session else null, t_frame_us)
	bots_model.set_race(state if in_session else null)

	_feed_chart(state, running, previous_session_state)

	if not state.has("gears_total"):
		state["gears_total"] = ipc.core_config.get("gears_total", 24)
	var erg_eval: Dictionary = erg_view.update(state.get("erg", null), Time.get_ticks_usec() / 1e6)
	if erg_eval.get("beep", false):
		_play_tones(ERG_BEEP, ERG_BEEP_LEVEL)
		print("Bip ERG : bloc ", int(state["erg"].get("block_index", 0)))
		ipc.test_log("erg_beep block=%d" % int(state["erg"].get("block_index", 0)))
	if erg_panel != null:
		erg_panel.ftp_w = float(ipc.core_config.get("ftp_w", 0.0))
		erg_panel.update_display(state.get("erg", null), erg_eval)

	if hud != null and hud.has_method("update_display"):
		hud.ftp_w = float(ipc.core_config.get("ftp_w", 0.0))
		hud.hr_max_bpm = float(ipc.core_config.get("hr_max_bpm", 0.0))
		hud.update_display(state, erg_eval, route, float(state.get("s", 0.0)), HudViewModel.direction_of(state))
		var pu_view: Dictionary = segment_hud.view(state, Time.get_ticks_msec() / 1000.0)
		hud.update_segment(pu_view)
		var gp_state = state.get("gp", null)   # Furtif du Grand Prix (lot GP4) : même avatar que l'Échappée
		_show_power_up_effects("breakaway" if gp_state is Dictionary and GpItems.unseen(gp_state.get("fx", null))
			else str(pu_view["powerup"].get("active_kind", "")))
		wtf_view.update_view(WtfHudModel.view(state.get("wtf", null)))
		_update_survivor(state, in_session)
		_update_grandprix(state, in_session)
		_update_track(state, in_session)
		_update_feedback(state)
		if not state.has("wtf") and wtf_scene.is_active():   # séance WTF finie : rien ne reste derrière le menu
			wtf_scene.step({}, null, 0.0, Callable(), sun)
	# Mini-carte : _process la suit à chaque image (s lissé) ; ici, l'apparition et la disparition suivent la trame
	# même sans image de rendu (caméra du menu, core figé).
	if minimap_view != null and follow.has_frame() and (not minimap_view.visible or ipc.open_world.is_empty()):
		_update_minimap(float(follow.last_frame["s"]))
	if junction_view != null:
		junction_view.update_display(ipc.open_world if not ipc.open_world.is_empty() else null,
			get_viewport().get_visible_rect().size, hud.panel_center.get_global_rect().end.y, running)
	# Bots placés depuis la trame seulement quand l'image ne l'a pas fait (menu, pause, bots retirés) : en séance,
	# _process les place avec le s lissé de la caméra. Deux placements par image, l'un avec le s brut, faisaient
	# avancer les bots par à-coups (rejeu du 2 novembre, lot AS2).
	if Engine.get_process_frames() - _bots_frame > 1 or bots_model.count() == 0:
		_show_bots(float(state.get("s", 0.0)), float(state.get("v", 0.0)), t_frame_us)
	if living_decor != null:
		living_decor.ftp_w = float(ipc.core_config.get("ftp_w", 0.0))
	if living_world != null:
		# Vent du core (lot P16) : modèle du décor et indicateur du HUD, par rapport au cap de la route
		var wind_now_s := Time.get_ticks_msec() / 1000.0
		living_world.on_state(state, wind_now_s)
		var heading_deg: float = route.sample_heading_deg(route.wrap_s(float(state.get("s", 0.0)))) if route != null else 0.0
		if HudViewModel.direction_of(state) < 0:
			heading_deg += 180.0   # vent ressenti dans le sens de la marche (lot N17)
		if hud != null and hud.has_method("update_wind"):
			hud.update_wind(living_world.wind_hud(state, heading_deg, wind_now_s), _quality_name != "low")

	rogue_host.ftp_w = float(ipc.core_config.get("ftp_w", 0.0))
	rogue_host.legends_path = "" if ipc.test_mode else "user://rogue_legendes_vues.json"   # lot R22
	var rogue_before: bool = rogue_host.is_active()
	if rogue_host.update(state, self, [streamer, sun, living_decor, segment_markers], world_env, camera,
			_quality_name, float(Time.get_ticks_msec()) / 1000.0):
		ipc.request_rogue_resync()
	if rogue_host.is_active() and not rogue_before:
		_release_route_world()
	elif rogue_before and not rogue_host.is_active():
		ipc.test_log("rogue_scene_left")
	if menu_view != null:
		_sync_hud(_full_screen_menu())   # entrée et sortie de la run dans la même trame

	if sound_player != null and camera != null:
		var now_s := float(Time.get_ticks_msec()) / 1000.0
		sound_player.update_audio(state, now_s, camera.position)
	for jingle in event_sounds.on_state(state):
		_play_event(jingle)
	var move: Dictionary = bot_moves.on_state(state, float(Time.get_ticks_msec()) / 1000.0)
	if not move.is_empty():   # lot BA1 : « Grimpeur attaque, 40 m devant » et un son court
		banner.show_message("bot_move", str(move["text"]), BotMovesModel.SHOW_S)
		_play_event(str(move["jingle"]))
		ipc.test_log("bot_move " + str(move["text"]))
	for req in photo_moments.on_state(state, float(Time.get_ticks_msec()) / 1000.0):
		_take_photo(req)
	for jingle in wtf_sounds.on_state(state.get("wtf", null)):
		_play_event(jingle)


## Le Cyber-Rogue a sa propre scène : le décor du parcours d'avant (tuiles, arbres, forêts, OSM, horizon) est
## vidé, pas seulement caché (règle du propriétaire : quitter une partie ferme tout ; arbres de l'Alpe d'Huez
## encore chargés au départ d'une run, essai du 15 novembre). À la sortie, le parcours du menu est rechargé
## en entier (_request_route), comme tout changement de parcours.
func _release_route_world() -> void:
	var trees: int = streamer.tree_renderer.get_active_tree_count() if streamer.tree_renderer != null else 0
	streamer.clear()
	_route_id_requested = null
	_route_loaded_id = ""
	print("Cyber-Rogue : décor du parcours vidé (%d arbres libérés)" % trees)
	ipc.test_log("route_world_released trees=%d" % trees)


## Taille des courbes (lot O14) : ERG à la place de l'histogramme, SIM dans son panneau.
func _apply_chart_mode() -> void:
	if erg_panel != null:
		erg_panel.set_chart(null, chart_mode)
	if chart_sim != null:
		chart_sim.set_mode(chart_mode)


## Courbes (lot O14) : une seconde de plus à chaque trame RUNNING ; remise à zéro au départ d'une
## séance (pas à la reprise après pause), profil de l'entraînement ERG en cours.
func _feed_chart(state: Dictionary, running: bool, previous_state: String) -> void:
	var erg = state.get("erg", null)
	var in_erg: bool = typeof(erg) == TYPE_DICTIONARY and not (erg as Dictionary).is_empty()
	if running and previous_state != "RUNNING" and previous_state != "PAUSED":
		chart_model.reset()
		_chart_workout = ""
		_chart_points = 0
	var name_now := str(erg.get("workout_name", "")) if in_erg else ""
	if running and name_now != _chart_workout:
		_chart_workout = name_now
		var prof: Array = erg_panel.profile_of(name_now) if (erg_panel != null and in_erg) else []
		if prof.is_empty():
			chart_model.clear_workout()
		else:
			chart_model.set_workout(prof, float(ipc.core_config.get("ftp_w", 0.0)), 0.0)
	if running:
		var target = null
		if in_erg:
			target = erg.get("target_w", null)
		chart_model.push(float(state.get("t", -1.0)), state.get("power", null), state.get("hr", null), state.get("cadence", null), target)
	var n: int = chart_model.point_count()
	var shown: bool = chart_mode != "hidden" and not in_erg and not menu_flow.is_visible() and (running or session_state == "PAUSED")
	if chart_sim != null:
		chart_sim.visible = shown
	if n != _chart_points:
		_chart_points = n
		if chart_sim != null:
			chart_sim.refresh()
		if erg_panel != null and erg_panel.chart != null:
			erg_panel.chart.refresh()


## Bots (lot O7) : encart du HUD et silhouettes sur la route, aux positions affichées à l'instant.
## Dernier survivant (lots DS5 et DS6), à chaque trame : bloc, liste et bandeaux du HUD, portiques d'élimination.
## Hors du mode, tout est retiré (et l'état du modèle remis à zéro pour la course suivante).
func _update_survivor(state: Dictionary, in_session: bool) -> void:
	var sv = state.get("survivor", null) if in_session else null
	if sv == null:
		if survivor_view.visible or not segment_markers.survivor_arches().is_empty():
			survivor_view.update_view({"visible": false})
			segment_markers.set_survivor_arches([])
		if not in_session:
			survivor_hud.reset()
		return
	var t_step := Time.get_ticks_usec()
	survivor_hud.after_out = str(menu_flow.settings.item("survivor.after_out").get("value", "ride"))
	survivor_hud.ftp_w = float(ipc.core_config.get("ftp_w", 0.0))
	survivor_view.right_top = hud.free_right_top()
	survivor_view.update_view(survivor_hud.view(state, Time.get_ticks_msec() / 1000.0))
	segment_markers.set_survivor_arches(survivor_hud.arches_to_draw(state))
	PerfProbe.mark_since("survivant", "", t_step)   # banc (lot DS8) : une image lente nomme le mode


## Grand Prix des objets (lot GP8), à chaque trame : case d'objet, place, bande de course, voies et avertissements.
## Hors du mode, tout est retiré (et le modèle remis à zéro pour la course suivante).
func _update_grandprix(state: Dictionary, in_session: bool) -> void:
	var gp = state.get("gp", null) if in_session else null
	if gp == null:
		if gp_view.visible:
			gp_view.update_view({"visible": false})
		if not in_session:
			gp_hud.reset()
			gp_sounds.reset()
			gp_scene.reset()
		return
	var t_step := Time.get_ticks_usec()
	gp_scene.set_paused(str(state.get("session_state", "")) == "PAUSED", Time.get_ticks_msec() / 1000.0)   # E11-04
	for snd in gp_sounds.on_state(gp):   # roulette, lancer, sonnette, klaxon (lot GP7)
		_play_event(snd)
		gp_sounds.me_played(Time.get_ticks_msec() / 1000.0)
	gp_view.right_top = hud.free_right_top()
	gp_view.update_view(gp_hud.view(state, Time.get_ticks_msec() / 1000.0))
	PerfProbe.mark_since("grand_prix", "", t_step)   # banc : une image lente nomme le mode


## Épreuves de piste (lot VD9), à chaque trame : bandeau, tours, liste et blocs du HUD, tableau d'affichage de la
## salle, cloche, pistolet et public. Hors d'une épreuve, tout est retiré et le modèle remis à zéro.
func _update_track(state: Dictionary, in_session: bool) -> void:
	var tr = state.get("track", null) if in_session else null
	if tr == null:
		if track_view.visible:
			track_view.update_view({"visible": false})
			if velodrome_hall != null:
				velodrome_hall.set_scoreboard(track_hud.board_text({}))
		if not in_session:
			track_hud.reset()
		return
	track_view.right_top = hud.free_right_top()
	track_view.banner_top = hud.panel_center.offset_bottom + 6.0 if hud.panel_center.visible else 14.0
	track_view.update_view(track_hud.view(state))
	if velodrome_hall != null:
		velodrome_hall.set_scoreboard(track_hud.board_text(state))
	for j in track_hud.sounds(state):
		_play_event(j)


## Retours et consignes communs (lot RT1), à chaque trame : moments des modes (piste, Dernier survivant), départ et
## fin d'un entraînement, puis bandeau du moment, résultat et zone de consigne. Les éliminations du Dernier survivant
## arrivent par le message `elimination` (signal de ipc_client.gd).
func _update_feedback(state: Dictionary) -> void:
	var now_s := Time.get_ticks_msec() / 1000.0
	var moments: Array = track_hud.moments(state) + survivor_hud.moments(state) + refusals.on_state(state)
	var sounds: Array = feedback.push_all(moments, now_s)
	sounds += feedback.on_state(state, now_s, _mode_goal(state))
	for j in sounds:
		_play_event(j)
	feedback_view.update_view(feedback.view(state, now_s, _mode_consigne(state)))


## Appui sans effet en séance (lot RT4, refusal_model.gd) : bandeau « × REFUSÉ » commun, pourquoi et quoi faire.
## La trame connue est celle d'avant l'appui : le core relaie l'appui à l'engine avant de le traiter.
func _explain_press(event_name: String) -> void:
	if feedback.is_done():
		return   # course finie : la consigne de fin suffit
	var m := RefusalModel.press(event_name, _last_state, rogue_host.is_active(), menu_flow.is_visible())
	if m.is_empty():
		return
	for j in feedback.push_all([m], Time.get_ticks_msec() / 1000.0):
		_play_event(j)


## Consigne du mode en cours (lot RT1) : épreuve de piste, Dernier survivant, Grand Prix ; {} sinon.
func _mode_consigne(state: Dictionary) -> Dictionary:
	if state.get("track", null) is Dictionary:
		return track_hud.consigne(state)
	if state.get("survivor", null) is Dictionary:
		return survivor_hud.consigne(state)
	if state.get("gp", null) is Dictionary:
		return gp_hud.consigne(state)
	return {}


## Objectif du mode en une ligne, annoncé au départ (bandeau « ▶ DÉPART », lot RT1) ; "" sans objectif.
func _mode_goal(state: Dictionary) -> String:
	if state.get("track", null) is Dictionary:
		return track_hud.goal(state)
	if state.get("survivor", null) is Dictionary:
		return survivor_hud.goal(state)
	if state.get("gp", null) is Dictionary:
		return gp_hud.goal(state)
	return ""


## Objectif sur l'écran de départ (lot RT2) : celui du mode quand sa trame est là, sinon d'après le mode choisi
## au menu ; "" pour une séance libre.
func _start_goal(state: Dictionary) -> String:
	var g := _mode_goal(state)
	if g != "":
		return g
	match str(menu_flow.menu.mode):
		"survivor":
			return "être le dernier en course"
		"grandprix", "race":
			return "finir 1er"
		"erg":
			return "aller au bout de l'entraînement"
	return ""


## Coureurs du Grand Prix pour gp_scene.gd (lot GP7) : le cycliste à sa place affichée `pos`, puis les bots à
## la place de leur silhouette (bots_view.anchor_of, null hors de vue), avec leurs objets en cours.
func _gp_riders(pos: Vector3, heading: float) -> Array:
	var gp = _last_state.get("gp", null)
	if not gp is Dictionary:
		return []
	var out: Array = [{"id": "me", "pos": pos, "heading": heading, "fx": gp.get("fx", [])}]
	var bots = _last_state.get("bots", null)
	if bots is Array:
		for b in bots:
			if b is Dictionary and str(b.get("id", "")) != "":
				var id := str(b["id"])
				out.append({"id": id, "pos": bots_view.anchor_of(id), "heading": heading, "fx": gp_hud.fxs.get(id, [])})
	return out


## Bots vus du cycliste à `now_us`, l'instant où `rider_s` a été calculé (même horloge que les trames).
func _show_bots(rider_s: float, rider_v: float, now_us: int) -> void:
	bots_model.vehicles = living_decor.vehicle_places() if living_decor != null else []
	var view: Array = bots_model.view(rider_s, rider_v, now_us)
	if hud != null and hud.has_method("update_bots"):
		# Dernier survivant, Grand Prix et épreuves de piste : la liste des coureurs (survivor_view.gd), la bande
		# de course (grandprix/gp_view.gd) ou le HUD de piste (track/track_view.gd) remplace l'encart des bots
		hud.update_bots([] if _last_state.has("survivor") or _last_state.has("gp") or _last_state.has("track") else view, bots_model.race())
	if bots_view != null:
		bots_view.update_view(view, route)
	if living_decor != null:
		living_decor.bot_places = bots_model.places()


## Effets visibles du bonus actif (lot TT6, maquettes validées le 8 novembre) : Aspiration +, pastille d'abri en
## violet (la jauge au-dessus du bot est retirée au lot NI1) ; Échappée, avatar du cycliste translucide. Sans bonus (ERG, option coupée), tout revient.
func _show_power_up_effects(active_kind: String) -> void:
	hud.set_draft_boost(active_kind == "draft_plus")
	if avatar_view != null:
		avatar_view.set_breakaway(active_kind == "breakaway")


## Consignes d'essai atteintes : bandeau, bip et ligne « [essai] » dans le journal du lanceur, avec les
## relevés du moment (temps, puissance, cadence, FC, braquet, pente envoyée) : rien à chronométrer à la main.
## Un préavis (« Dans 1 min, prépare … ») laisse le temps de préparer le matériel.
func _give_cues(state: Dictionary) -> void:
	var s := float(state.get("s", 0.0))
	for c in _cues.update(s, float(state.get("t", -1.0))):
		var label := "Préavis %d/%d : %s" % [c["index"], c["count"], c["warn_text"]] if c["warn"] \
				else "Consigne %d/%d : %s" % [c["index"], c["count"], c["text"]]
		banner.show_message("cue", label, c["duration_s"])
		if c["beep"]:
			_play_tones(CUE_BEEP, ERG_BEEP_LEVEL)
		print("[essai] %s %d/%d à %.0f m, t = %.0f s, braquet %s, puissance %s W, cadence %s, FC %s, pente envoyée %s %% : %s" % [
				"préavis" if c["warn"] else "consigne", c["index"], c["count"], s, float(state.get("t", 0.0)),
				str(state.get("gear", "?")), str(state.get("power", "?")), str(state.get("cadence", "?")),
				str(state.get("hr", "?")), str(state.get("grade_sent", "?")),
				c["warn_text"] if c["warn"] else c["text"]])
		ipc.test_log("cue index=%d warn=%s s=%.1f" % [c["index"], str(c["warn"]), s])


## Fermeture de l'engine avec le code `code` (0 : quitter, EXIT_RELAUNCH, EXIT_SIM). Le journal date ensuite chaque
## étape depuis la demande (« Fermeture : … ») : une fermeture lente dit où elle attend (banc des menus, lot X55).
## Les nœuds cessent d'être traités, les tâches de fond pas encore démarrées sont sautées et celles qui tournent sont
## attendues (bg_tasks.gd, au plus QUIT_TASKS_MAX_S) : sinon l'arrêt de Godot peut attendre sans fin son pool de
## fils (lot X58).
func _quit(code: int) -> void:
	if _quit_ms >= 0:
		return   # fermeture déjà demandée (ses tâches de fond sont en cours d'attente)
	_quit_ms = Time.get_ticks_msec()
	_quit_code = code
	process_mode = Node.PROCESS_MODE_DISABLED   # plus d'image traitée : ni chargement ni tâche de fond nouvelle
	var got: Array = await BgTasks.drain(get_tree(), QUIT_TASKS_MAX_S)
	_quit_step("tâches de fond : %d attendues, %d abandonnées sans travail%s" % [got[0], got[2],
		"" if got[1].is_empty() else ", encore en cours au bout de %.0f s : %s" % [QUIT_TASKS_MAX_S, ", ".join(got[1])]])
	get_tree().quit(code)


func _quit_step(what: String) -> void:
	if _quit_ms >= 0:
		print("Fermeture : %s, %d ms après la demande." % [what, Time.get_ticks_msec() - _quit_ms])


func _exit_tree() -> void:
	_quit_step("nœuds de la scène sortis (décor, monde et IPC compris)")
	_stall_watch.stop()
	if not _route_job.is_empty():
		BgTasks.wait(_route_job["task"])
	_probe.close()
	_quit_step("chargement du parcours et sonde fermés")


## Garde-fou de charge (load_guard.gd), une fois par image : coupe ou rend un effet du préréglage selon le
## temps GPU de la vue. En pause pendant le Cyber-Rogue, qui a son propre Environment.
func _step_load_guard(delta: float) -> void:
	if not load_guard.enabled or rogue_host.is_active():
		return
	var change: Dictionary = load_guard.step(
		RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()), delta)
	var t_s := Time.get_ticks_msec() / 1000.0
	if not load_guard.gain_measured.is_empty():
		print(LoadGuard.log_line(load_guard.gain_measured, t_s))
	if change.is_empty():
		return
	load_guard.apply(QualityPresets.image(_quality_name), world_env.environment, get_viewport(), _forward_plus())
	fps_counter.shed = load_guard.shed_text()
	print(LoadGuard.log_line(change, t_s))


static func _forward_plus() -> bool:
	return RenderingServer.get_rendering_device() != null
