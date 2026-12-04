extends RefCounted

## Hôte de la scène du Cyber-Rogue (lot R10 §4.1) : instancie `rogue.tscn` comme enfant de la scène principale
## quand `state.mode` devient « ROGUE », masque le monde classique (terrain, décor, soleil, caméra) et son
## environnement, puis rend tout à la sortie. Garde les salles reçues (`room_store.gd`) même hors scène, car le
## core envoie la salle avant le premier état du mode. Pas de class_name :
## preload("res://scripts/rogue/rogue_host.gd").

const RoomStore := preload("res://scripts/rogue/room_store.gd")
const RogueEnvironment := preload("res://scripts/rogue/rogue_environment.gd")
const SCENE := preload("res://scenes/rogue.tscn")
const GraphicStyle := preload("res://scripts/graphic_style.gd")
const LEAVE_GRACE_S := 1.0         # mode ROGUE sans attente ni run : la scène reste ce temps avant d'être retirée

var store = RoomStore.new()
var last_loot: Dictionary = {}
var ftp_w := 0.0                   # hello_ack.config.ftp_w
## Légendes déjà vues (lot R22) : fichier posé par main.gd hors mode test ; vide : en mémoire seulement.
var legends_path := ""
var scene = null                   # rogue_scene.gd
var resync_requests := 0          # demandes `rogue_resync` émises (lues par main.gd)
var _hidden: Array = []           # [Node3D, était visible]
var _classic_camera: Camera3D = null
var _classic_env: Environment = null
var _world_env: WorldEnvironment = null
var _rogue_env: Environment = null
var _idle_since := -1.0           # heure de la première trame ROGUE sans attente ni run (-1 : aucune)


func is_active() -> bool:
	return scene != null


## Environnement du monde classique : celui gardé pendant la run (la scène a le sien), sinon celui en place.
## Le style graphique s'y pose sans toucher l'environnement de Cyber-Rogue (lot CS5).
func classic_environment(world_env: WorldEnvironment) -> Environment:
	if scene != null and _classic_env != null:
		return _classic_env
	return world_env.environment if world_env != null else null


## Parcours du monde classique à charger pour la trame (lot R-gel). `route_id` : celui de la trame ; sans
## parcours, la démo tourne en fond des menus (lot N6). Pendant une run (`run_active`, scène du mode
## présente), pause comprise, aucun : le décor vidé au départ (#897) reste vide jusqu'à la sortie de la scène,
## puis le parcours du menu est rechargé. La pause demandait la démo, construite en entier sous la scène du
## mode : images de 140 ms vers 104 s aux passes PC r842b et r842c (12 novembre).
static func classic_route_id(route_id, menu_shown: bool, run_active: bool, demo_id: String):
	if run_active:
		return null
	if (route_id == null or str(route_id) == "") and menu_shown:
		return demo_id
	return route_id


## Pour les tests (lot X41) : {} hors du mode, sinon ce que la scène affiche et les demandes `rogue_resync`.
func test_info() -> Dictionary:
	if scene == null:
		return {}
	var info: Dictionary = scene.test_info()
	info["resync_requests"] = resync_requests
	return info


func on_room(msg: Dictionary) -> void:
	store.add_part(msg)


## Message `loot` : cartes et portes du couloir, affichées par le modèle du HUD.
func on_loot(msg: Dictionary) -> void:
	last_loot = msg
	if scene != null:
		scene.hud_model.set_loot(msg)
		scene.audio.on_loot(msg, float(Time.get_ticks_msec()) / 1000.0)


## Appelé à chaque trame `state`. `classic` : nœuds 3D du monde classique à masquer ; `world_env` et `camera`
## : environnement et caméra de la scène principale (peuvent être null dans les tests). Renvoie true si une
## demande `rogue_resync` doit être envoyée.
func update(state: Dictionary, parent: Node, classic: Array, world_env: WorldEnvironment, camera: Camera3D,
		preset: String, now_s: float) -> bool:
	var rogue = state.get("rogue", null)
	var mode_rogue := str(state.get("mode", "")) == "ROGUE"
	var in_rogue: bool = mode_rogue and typeof(rogue) == TYPE_DICTIONARY
	# Préchauffage (lot Y20) : la scène entre dès l'écran d'attente du départ (`start_wait`), pour que le premier
	# dessin de ses matériaux (~2,3 s sur le PC) tombe sous cet écran et non juste après RUNNING.
	var waiting: bool = mode_rogue and typeof(state.get("start_wait", null)) == TYPE_DICTIONARY
	# Entre la fin de l'attente et le premier état de la run, le core envoie quelques trames ROGUE sans
	# `start_wait` ni `rogue` : la scène préchauffée est gardée LEAVE_GRACE_S au lieu d'être recréée au départ
	# (banc du 2 novembre : deuxième _enter à +0,09 s de RUNNING). Un autre mode la retire tout de suite.
	var idle: bool = mode_rogue and not in_rogue and not waiting
	if not idle:
		_idle_since = -1.0
	elif _idle_since < 0.0:
		_idle_since = now_s
	if (in_rogue or waiting) and scene == null:
		_enter(parent, classic, world_env, camera, preset)
		if not in_rogue:
			scene.warm_up()
	elif not in_rogue and not waiting and scene != null and (not idle or now_s - _idle_since >= LEAVE_GRACE_S):
		_leave()
	if scene == null or not in_rogue:
		return false
	scene.resync_requested = false
	scene.on_state(rogue, now_s, float(state.get("s", 0.0)))
	scene.on_hud(state, now_s)
	if scene.resync_requested:
		resync_requests += 1
		return true
	return false


func _enter(parent: Node, classic: Array, world_env: WorldEnvironment, camera: Camera3D, preset: String) -> void:
	scene = SCENE.instantiate()
	scene.store = store
	scene.preset = preset
	scene.hud_model.set_ftp(ftp_w)
	scene.hud_model.guide.load_seen(legends_path)    # lot R22 : légende une seule fois par objet
	scene.hud_model.set_loot(last_loot)
	scene.set_meta(GraphicStyle.SKIP_META, true)     # lot CS2 : le style dessin animé ne touche pas Cyber-Rogue
	parent.add_child(scene)
	for n in classic:
		if n is Node3D:
			_hidden.append([n, n.visible])
			n.visible = false
	_classic_camera = camera
	_world_env = world_env
	if world_env != null:
		_classic_env = world_env.environment
		_rogue_env = Environment.new()
		RogueEnvironment.apply(_rogue_env, preset)
		world_env.environment = _rogue_env


func _leave() -> void:
	if scene != null:
		scene.queue_free()
		scene = null
	for pair in _hidden:
		if is_instance_valid(pair[0]):
			pair[0].visible = pair[1]
	_hidden.clear()
	if _world_env != null and is_instance_valid(_world_env) and _classic_env != null:
		_world_env.environment = _classic_env
	if _classic_camera != null and is_instance_valid(_classic_camera) and _classic_camera.is_inside_tree():
		_classic_camera.make_current()
	_classic_env = null
	_rogue_env = null
	store.clear()
	last_loot = {}
