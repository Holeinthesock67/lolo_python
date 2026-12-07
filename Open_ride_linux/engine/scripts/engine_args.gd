extends RefCounted

## Arguments de l'engine, lus après `--` sur la ligne de commande (OS.get_cmdline_user_args()).
##
##   --ipc-state-port=5005    port d'écoute des trames du core
##   --ipc-cmd-port=5006      port du core vers lequel partent hello, heartbeat, cmd, bye
##   --routes-dir=CHEMIN      dossier des parcours (défaut : ~/OpenRide/Parcours, lot J9-R4)
##   --quality=low|medium|high préréglage de qualité graphique (défaut : low, lot L4)
##   --theme=NOM              thème visuel actif (défaut : default, lot L4)
##   --texture-level=auto|low|medium|high  niveau des textures du décor imposé (défaut : auto, lot P20)
##   --biome=ID|auto          biome forcé sur tout le parcours, pour les essais (défaut : auto ; série U, lot U5)
##   --gravel=off|auto|compacted|gravel|dirt  rendu des routes non revêtues (défaut : off ; série U, lot U22)
##   --visual-grade=K         exagération visuelle du relief de 1.0 à 3.0 (défaut : 1.5, lots Q2, Y15 et RP1)
##   --perf-probe=FICHIER.csv sonde de performance : une ligne de mesures par seconde (lot X13)
##   --sim-session            session simulée (lanceur, code 65) : l'accueil propose de revenir au matériel
##   --living=on|off          décor vivant de la série P (défaut : on) ; off : rendu de la 1.0 (lot P16)
##   --culling=on|off         tri de ce que la caméra ne voit pas (défaut : off, aucun gain mesuré ; on : essai, lot S1)
##   --forest=on|off          forêts lointaines en imposteurs au-delà de 1,5 km (défaut : on ; off : banc avant/après, lot Y5)
##   --horizon=on|off         relief d'horizon jusqu'à 40 km, tuiles terrain/horizon (défaut : on ; off : banc avant/après, lot JP4)
##   --crowd=climbs|all       spectateurs sur les montées d'au moins 3 km (défaut) ou sur toutes (bancs, lot Y21)
##   --load-guard=on|off      garde-fou de charge (lot Y6, load_guard.gd) ; défaut : on, off avec --test-mode
##   --graphics-prep=on|off   préparation des graphismes au premier lancement (lot PG1, graphics_prep.gd) ; défaut : on,
##                            off avec --test-mode (les bancs la demandent)
##   --graphics-catalog-dir=CHEMIN  dossier où le catalogue des graphismes est écrit (défaut : user://graphismes/catalogue ;
##                            outil du catalogue de départ, lot PG1)
##   --display=windowed|borderless|fullscreen  mode d'affichage (défaut : windowed ; display_mode.gd)
##   --camera=subjective|follow_near|follow_far|side  vue de caméra de départ (défaut : follow_near ; camera_views.gd)
##   --camera-height=M        hauteur de la vue follow_far, de 2 à 300 m (défaut : 6 m ; bancs : voir loin, lot Y5)
##   --test-mode              journal « [test] clé=valeur » et messages de test (engine/tests/README.md)
## Pas de class_name : la scène est lancée sans passer par l'éditeur (charger par preload).

const DEFAULT_STATE_PORT := 5005
const DEFAULT_CMD_PORT := 5006
const DEFAULT_QUALITY := "low"
const DEFAULT_THEME := "default"
const DEFAULT_VISUAL_GRADE := 1.5   # relief affiché par défaut (lot RP1, 150 % gardé après l'essai du 2/12 ; 2,5 avant)
const MIN_VISUAL_GRADE := 1.0
const MAX_VISUAL_GRADE := 3.0
const VALID_QUALITIES := ["low", "medium", "high"]
const VALID_TEXTURE_LEVELS := ["auto", "low", "medium", "high"]
const DisplayMode := preload("res://scripts/display_mode.gd")
const CameraViews := preload("res://scripts/camera_views.gd")
const BiomeIds := preload("res://scripts/biome_ids.gd")
const RoadSurface := preload("res://scripts/road_surface.gd")

static var last_error := ""


static func _home() -> String:
	return OS.get_environment("HOME")


## Même règle que `install_paths.routes_dir()` du core (lot J9-R4) : ~/OpenRide/Parcours s'il existe, sinon
## l'ancien dossier s'il existe encore (déménagement pas fait), sinon ~/OpenRide/Parcours.
static func default_routes_dir() -> String:
	var new_dir := _home().path_join("OpenRide/Parcours")
	var old_dir := _home().path_join(".local/share/openride/routes")
	if DirAccess.dir_exists_absolute(new_dir):
		return new_dir
	if DirAccess.dir_exists_absolute(old_dir):
		return old_dir
	return new_dir


## Renvoie {state_port, cmd_port, routes_dir, quality, theme, texture_level, biome, gravel, visual_grade, living, culling, forest, horizon, crowd_all_climbs, load_guard, graphics_prep, graphics_catalog_dir, display, camera, camera_height, test_mode, sim_session, perf_probe}, avec les valeurs par défaut pour ce qui manque.
static func parse(args: PackedStringArray) -> Dictionary:
	last_error = ""
	var out := {
		"state_port": DEFAULT_STATE_PORT,
		"cmd_port": DEFAULT_CMD_PORT,
		"routes_dir": default_routes_dir(),
		"quality": DEFAULT_QUALITY,
		"theme": DEFAULT_THEME,
		"texture_level": "auto",
		"biome": "auto",
		"gravel": "off",
		"visual_grade": DEFAULT_VISUAL_GRADE,
		"living": true,
		"culling": false,
		"forest": true,
		"horizon": true,
		"crowd_all_climbs": false,
		"load_guard": true,
		"graphics_prep": true,
		"graphics_catalog_dir": "",
		"display": DisplayMode.DEFAULT,
		"camera": CameraViews.DEFAULT_VIEW,
		"camera_height": CameraViews.FAR_HEIGHT_M,
		"test_mode": false,
		"sim_session": false,
		"perf_probe": "",
	}
	var guard_given := false
	var prep_given := false
	for arg in args:
		if arg.begins_with("--ipc-state-port="):
			out["state_port"] = _port(arg, DEFAULT_STATE_PORT)
		elif arg.begins_with("--ipc-cmd-port="):
			out["cmd_port"] = _port(arg, DEFAULT_CMD_PORT)
		elif arg.begins_with("--routes-dir="):
			var path := arg.get_slice("=", 1)
			if path.begins_with("~"):
				path = _home() + path.substr(1)
			out["routes_dir"] = path
		elif arg.begins_with("--quality="):
			out["quality"] = _quality(arg, DEFAULT_QUALITY)
		elif arg.begins_with("--theme="):
			out["theme"] = _theme(arg, DEFAULT_THEME)
		elif arg.begins_with("--texture-level="):
			out["texture_level"] = _texture_level(arg, "auto")
		elif arg.begins_with("--biome="):
			out["biome"] = _biome(arg, "auto")
		elif arg.begins_with("--gravel="):
			out["gravel"] = _gravel(arg, "off")
		elif arg.begins_with("--visual-grade="):
			out["visual_grade"] = _visual_grade(arg, DEFAULT_VISUAL_GRADE)
		elif arg.begins_with("--perf-probe="):
			var csv := arg.get_slice("=", 1).strip_edges()
			if csv.begins_with("~"):
				csv = _home() + csv.substr(1)
			out["perf_probe"] = csv
		elif arg.begins_with("--living="):
			out["living"] = _on_off(arg, true, "décor vivant")
		elif arg.begins_with("--culling="):
			out["culling"] = _on_off(arg, false, "tri du visible")
		elif arg.begins_with("--forest="):
			out["forest"] = _on_off(arg, true, "forêts lointaines")
		elif arg.begins_with("--horizon="):
			out["horizon"] = _on_off(arg, true, "relief d'horizon")
		elif arg.begins_with("--crowd="):
			out["crowd_all_climbs"] = arg.get_slice("=", 1) == "all"
		elif arg.begins_with("--load-guard="):
			out["load_guard"] = _on_off(arg, true, "garde-fou de charge")
			guard_given = true
		elif arg.begins_with("--graphics-prep="):
			out["graphics_prep"] = _on_off(arg, true, "préparation des graphismes")
			prep_given = true
		elif arg.begins_with("--graphics-catalog-dir="):
			var cdir := arg.get_slice("=", 1).strip_edges()
			if cdir.begins_with("~"):
				cdir = _home() + cdir.substr(1)
			out["graphics_catalog_dir"] = cdir
		elif arg.begins_with("--camera="):
			out["camera"] = _camera(arg, CameraViews.DEFAULT_VIEW)
		elif arg.begins_with("--camera-height="):
			out["camera_height"] = _camera_height(arg, CameraViews.FAR_HEIGHT_M)
		elif arg.begins_with("--display="):
			out["display"] = _display(arg, DisplayMode.DEFAULT)
		elif arg == "--test-mode":
			out["test_mode"] = true
		elif arg == "--sim-session":
			out["sim_session"] = true
	# Les outils de test mesurent les préréglages tels quels : garde-fou coupé sauf demande explicite.
	if out["test_mode"] and not guard_given:
		out["load_guard"] = false
	if out["test_mode"] and not prep_given:
		out["graphics_prep"] = false
	return out


static func _port(arg: String, fallback: int) -> int:
	var text := arg.get_slice("=", 1)
	if not text.is_valid_int() or int(text) < 1 or int(text) > 65535:
		last_error = "Argument ignoré (port invalide) : " + arg
		printerr("Argument ignoré (port invalide) : ", arg)
		return fallback
	return int(text)


static func _quality(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if not (val in VALID_QUALITIES):
		last_error = "Argument ignoré (qualité invalide) : " + arg
		printerr("Argument ignoré (qualité invalide) : ", arg)
		return fallback
	return val


static func _texture_level(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if not (val in VALID_TEXTURE_LEVELS):
		last_error = "Argument ignoré (niveau des textures : auto, low, medium ou high) : " + arg
		printerr("Argument ignoré (niveau des textures : auto, low, medium ou high) : ", arg)
		return fallback
	return val


static func _camera(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if not CameraViews.is_valid(val):
		last_error = "Argument ignoré (vue de caméra : subjective, follow_near, follow_far ou side) : " + arg
		printerr("Argument ignoré (vue de caméra : subjective, follow_near, follow_far ou side) : ", arg)
		return fallback
	return val


static func _camera_height(arg: String, fallback: float) -> float:
	var text := arg.get_slice("=", 1).strip_edges()
	if not text.is_valid_float() or float(text) < CameraViews.MIN_FAR_HEIGHT_M or float(text) > CameraViews.MAX_FAR_HEIGHT_M:
		last_error = "Argument ignoré (hauteur de caméra : de 2 à 300 m) : " + arg
		printerr("Argument ignoré (hauteur de caméra : de 2 à 300 m) : ", arg)
		return fallback
	return float(text)


static func _display(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if not DisplayMode.is_valid(val):
		last_error = "Argument ignoré (affichage : windowed, borderless ou fullscreen) : " + arg
		printerr("Argument ignoré (affichage : windowed, borderless ou fullscreen) : ", arg)
		return fallback
	return val


static func _theme(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if val.is_empty():
		last_error = "Argument ignoré (thème vide) : " + arg
		printerr("Argument ignoré (thème vide) : ", arg)
		return fallback
	return val


## Biome forcé pour les essais et les captures (série U, lot U5) ; le menu passera par le lot U16.
static func _biome(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if val != "auto" and not BiomeIds.is_biome(val):
		last_error = "Argument ignoré (biome inconnu) : " + arg
		printerr("Argument ignoré (biome inconnu) : ", arg)
		return fallback
	return val


static func _gravel(arg: String, fallback: String) -> String:
	var val := arg.get_slice("=", 1).strip_edges()
	if val in RoadSurface.MODES:
		return val
	last_error = "--gravel inconnu : « %s » (attendu %s)" % [val, ", ".join(RoadSurface.MODES)]
	push_warning(last_error)
	return fallback


static func _visual_grade(arg: String, fallback: float) -> float:
	var text := arg.get_slice("=", 1).strip_edges()
	if not text.is_valid_float():
		last_error = "Argument ignoré (visual_grade non numérique) : " + arg
		printerr("Argument ignoré (visual_grade non numérique) : ", arg)
		return fallback
	var val := float(text)
	if val < MIN_VISUAL_GRADE or val > MAX_VISUAL_GRADE:
		last_error = "Argument ignoré (visual_grade hors bornes [1.0, 3.0]) : " + arg
		printerr("Argument ignoré (visual_grade hors bornes [1.0, 3.0]) : ", arg)
		return fallback
	return val


static func _on_off(arg: String, fallback: bool, what: String) -> bool:
	var val := arg.get_slice("=", 1).strip_edges().to_lower()
	if val in ["on", "true", "1", "oui"]:
		return true
	if val in ["off", "false", "0", "non"]:
		return false
	last_error = "Argument ignoré (%s : on ou off) : %s" % [what, arg]
	printerr(last_error)
	return fallback


static func current() -> Dictionary:
	return parse(OS.get_cmdline_user_args())
