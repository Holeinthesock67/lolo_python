extends Node3D

## Décor vivant (Lot P17, première vague) : branche dans la scène principale la météo légère (P8), les
## animaux (P11), les éoliennes, les drapeaux et l'eau qui scintille (P12), les véhicules croisés (P13),
## les panneaux, bornes et marquages (P14), les spectateurs (P15) et les passants (P21). Deuxième vague
## (P22 à P29, intégrée par P27) : oiseaux de campagne (P23) et animaux selon le terrain (P24) dans
## fauna_renderer.gd ; circulation des routes voisines et tracteurs des champs (P25, road_traffic_model.gd)
## et phares de tous les véhicules par brume, pluie ou soleil bas (traffic_model.gd `headlights`) ; avions
## de ligne, hélicoptère, parapentes au-dessus des montées et montgolfières (P26, sky_traffic_model.gd),
## variés selon le biome, et paramoteurs des pays plats (P31) ;
## cyclistes du décor sur la route, qui laissent la place aux bots (P28, road_cyclists_model.gd) ; bateaux
## des lacs et des cours d'eau, feux allumés avec les phares (P29, boat_model.gd). Pas de class_name :
## charger par preload("res://scripts/living_decor.gd"). Créé par main.gd, à côté de living_world.gd
## (P16), dont il reprend le vent évalué.
##
## - `configure(preset, enabled, theme, environment, sound_player, world_streamer)` : budgets
##   `living(preset, enabled)`, météo du thème, marquages de la route et eau qui scintille, animaux placés
##   par les tâches de fond d'osm_streamer.gd. `enabled` faux (`[render] living = false`) : rien de tout
##   cela, rendu et sons de la 1.0.
## - `set_route(route, world_dir, road_width_m)` : une tâche de fond lit les couches OSM de tout le parcours
##   (bâtiments, eau, points d'intérêt), prend les montées (couche `segments`, sinon détection), prépare
##   les objets du bord de route, les chiffres peints, les spectateurs et les passants ; `step` applique
##   le résultat dès qu'il est prêt
##   (éoliennes, drapeaux, circulation, panneaux des tronçons déjà chargés).
## - `set_fog_base(env)` après chaque `RenderQuality.apply_fog` : brouillard de référence de la brume.
## - `step(now_s, dt_s, cam_pos, cam_s, rider_v, alt_m, paused, wind_eval, state, beep_active)` une fois
##   par image (sauf core non joignable : décor figé) : météo (particules, brume au plus toutes les
##   FOG_PERIOD_S, chaussée mouillée, pluie dans l'ambiance), oiseaux et animaux, éoliennes et drapeaux,
##   reflets de l'eau ; puis, une fois le parcours préparé, dans cet ordre (lot P27) : cyclistes du décor,
##   véhicules de la route, véhicules lointains, ciel et bateaux (figés en pause), spectateurs (clameur
##   selon la puissance et les bots doublés) et passants. Option « gravel » (U22) : `surface_here` (surface
##   effective sous le cycliste), poussière derrière la roue (weather_particles.update_dust) et crissement des
##   pneus (sound_model.set_surface). La météo évaluée (`weather_eval`), le vent
##   (`wind_eval`) et les bots de `state` sont lus une seule fois par image et passés à chacun ;
##   `wave2_us` / `wave2_frames` : temps moyen des lots P23 à P26, P28 et P29 (enveloppe de P27).
## Panneaux et animaux suivent les tronçons d'osm_streamer.gd (`chunk_loaded` / `chunk_freed`) : au plus
## un nœud par panneau ou borne, quelques-uns par tronçon ; aucun autre nœud n'est créé après `configure`.

const QualityPresets := preload("res://scripts/quality_presets.gd")
const RenderQuality := preload("res://scripts/render_quality.gd")
const PerfProbe := preload("res://scripts/perf_probe.gd")
const OsmLayers := preload("res://scripts/osm_layers.gd")
const RoadBuilder := preload("res://scripts/road_builder.gd")
const WeatherModel := preload("res://scripts/weather_model.gd")
const WeatherParticles := preload("res://scripts/weather_particles.gd")
const FaunaRenderer := preload("res://scripts/fauna_renderer.gd")
const WindTurbines := preload("res://scripts/wind_turbines.gd")
const Flags := preload("res://scripts/flags.gd")
const Wrecks := preload("res://scripts/wrecks.gd")
const WaterMesh := preload("res://scripts/water_mesh.gd")
const TrafficModel := preload("res://scripts/traffic_model.gd")
const TrafficRenderer := preload("res://scripts/traffic_renderer.gd")
const RoadTrafficModel := preload("res://scripts/road_traffic_model.gd")
const RoadTrafficRenderer := preload("res://scripts/road_traffic_renderer.gd")
const RoadCyclistsModel := preload("res://scripts/road_cyclists_model.gd")
const RoadCyclistsRenderer := preload("res://scripts/road_cyclists_renderer.gd")
const ThemeRenderParams := preload("res://scripts/theme_render_params.gd")
const SkyTrafficModel := preload("res://scripts/sky_traffic_model.gd")
const SkyTrafficRenderer := preload("res://scripts/sky_traffic_renderer.gd")
const BoatModel := preload("res://scripts/boat_model.gd")
const BoatRenderer := preload("res://scripts/boat_renderer.gd")
const ClimbDetector := preload("res://scripts/climb_detector.gd")
const SegmentMarkersModel := preload("res://scripts/segment_markers_model.gd")
const RoadsideModel := preload("res://scripts/roadside_model.gd")
const RoadsideProps := preload("res://scripts/roadside_props.gd")
const RoadsideGround := preload("res://scripts/roadside_ground.gd")
const StreetLights := preload("res://scripts/street_lights.gd")
const CrowdModel := preload("res://scripts/crowd_model.gd")
const CrowdRenderer := preload("res://scripts/crowd_renderer.gd")
const PassersbyModel := preload("res://scripts/passersby_model.gd")
const AtmosphereModel := preload("res://scripts/atmosphere_model.gd")
const BgTasks := preload("res://scripts/bg_tasks.gd")

const FOG_PERIOD_S := 0.5
const SOUND_POLL_S := 0.25          # relevé des sons du décor qui démarrent (P30)
const VALLEY_WINDOW_M := 2000.0     # altitude de vallée : moyenne de la route à ± 2 km
const CHUNK_M := 1000.0

var enabled := true
var preset := "low"
var living: Dictionary = {}
var theme: Dictionary = {}
var weather: Dictionary = {}
var weather_eval: Dictionary = {}
var season_falling_leaves := 0.0   # densité des feuilles qui tombent de la saison (lot P19, season_model.gd)
var sound_player = null
var world_streamer = null
var osm_streamer = null
## Premier dessin à froid (lot AC6, banc w24 du 26/11) : vues qui commencent à dessiner quand le décor devient prêt,
## cachées jusqu'au passage des doublures de leurs shaders (shader_warm.gd `warm`, une par image) ; clés attendues.
var _warm_keys: Array = []
var _warm_hidden: Array = []   # [vue, visibilité d'avant]
var environment: Environment = null
var living_world = null             # living_world.gd (P16) : pluie dans l'ambiance

var particles: Node3D = null
var fauna: Node3D = null
var turbines: Node3D = null
var flags: Node3D = null
var wrecks: Node3D = null   # épaves des points `wreck` (lot SM2)
var traffic = TrafficModel.new()
var traffic_view: Node3D = null
var road_traffic = RoadTrafficModel.new()
var road_traffic_view: Node3D = null
var cyclists = RoadCyclistsModel.new()
var cyclists_view: Node3D = null
var headlights := false
var sky = SkyTrafficModel.new()
var sky_view: Node3D = null
var boats = BoatModel.new()
var boats_view: Node3D = null
var props: Node3D = null
var street_lights: Node3D = null   # luminaires publics des villages (lot P35)
var crowd_all_climbs := false       # --crowd=all (bancs, lot Y21) : spectateurs sur toutes les montées
var crowd = CrowdModel.new()
var crowd_view: Node3D = null
var _crowds: Array = []              # [aller, retour] (lot N24) : `crowd` est celle du sens de marche
var passersby = PassersbyModel.new()
var passersby_view: Node3D = null
var underwater := false             # parcours sous l'eau (lot SM1, AtmosphereModel.route_underwater)

var climbs: Array = []
## Prolongations de la route appliquées (monde ouvert, tests).
var extensions := 0
var pois: Array = []
var roadside_items: Array = []
var prepared := false               # résultat de la tâche de fond appliqué
var fog_updates := 0                # brouillard recalculé (tests)
var last_cheer := 0.0
var ftp_w := 0.0                    # FTP du core (hello_ack), pour la clameur des spectateurs
var last_event: Dictionary = {}
var wave2_us := 0                   # temps cumulé des lots P23 à P26, P28 et P29 dans `step` (P27, enveloppe)
var wave2_frames := 0
var sounds_heard: Dictionary = {}   # nom du son (sound_player.gd) -> départs relevés depuis `configure` (P30)
var _audio: Array = []              # lecteurs 3D du décor, tous créés par _build_nodes
var _audio_was_playing: Array = []
var _sound_at := -INF

var _route = null
var _road_width_m := RoadBuilder.ROAD_WIDTH_M
var _world_dir := ""
var _pending_extend = null            # route prolongée arrivée pendant une préparation (monde ouvert)
var _rider_lane_m := RoadBuilder.RIDER_LATERAL_M   # écart à l'axe du cycliste de la dernière trame (lot AS2)
var _cam_s := 0.0                  # dernière abscisse du cycliste reçue par step (placements des tests, lot P32)
var _rider_v := 0.0
var _model_s := 0.0                # abscisse du cycliste dans le repère de la circulation (u = L - s à rebours, lot N23)
var _dir := 1                      # sens de marche de la dernière trame (lot N23 : `dir` de l'état, -1 après un demi-tour)
var _cam_lateral := 0.0            # écart de la caméra à l'axe, mesuré (positif à droite), pour les tests
const CONTACT_M := 300.0
## Demi-longueur d'un vélo pour le compte des contacts : celle du core (draft.BIKE_LENGTH_M = 1,7 m d'un vélo à
## l'autre quand ils se touchent), pour qu'une roue prise à 1,75 m par le placement du core (lot AS2) ne compte pas
## comme un contact (banc du Dernier survivant, 3 novembre).
const CONTACT_BIKE_HALF_M := 0.85
var surface_here := "paved"        # lot U22 : surface effective sous le cycliste (world_streamer.surface_at)
var contacts := 0                  # lot P32 : contacts vus sur la route (images × paires), doit rester à 0
var last_contact := ""             # lot P32 : qui touchait qui la dernière fois, pour le rapport des tests
var bot_places: Array = []         # places affichées des bots [{s, lateral}] (bots_view_model.places(), lot Z2)
var _job: Dictionary = {}
var _generation := 0
var _loaded_chunks: Dictionary = {}  # k -> true (tronçons OSM affichés)
var _fog_base := Vector2(-1.0, -1.0)
var _fog_vol_base := 0.0
var _fog_at := -INF
var _fog_boost := 0.0
var _valley_alt := 0.0
var _valley_at_s := -INF
var _sun_elevation_deg := 45.0
var _theme_sun_deg := 45.0      # hauteur du soleil du thème, quand le jour et la nuit (P19) est coupé


func configure(preset_name: String, living_enabled: bool, p_theme: Dictionary, p_environment: Environment = null,
		p_sound_player = null, p_world_streamer = null) -> void:
	preset = preset_name
	enabled = living_enabled
	living = QualityPresets.living(preset, enabled)
	theme = p_theme
	sound_player = p_sound_player
	world_streamer = p_world_streamer
	weather = WeatherModel.from_theme(theme) if enabled else WeatherModel.clear()
	weather_eval = {}
	sounds_heard = {}
	set_fog_base(p_environment)
	if particles == null:
		_build_nodes()
	particles.configure(int(living.get("weather_particles", 0)))
	fauna.set_preset(preset, enabled)
	fauna.setup_sound(sound_player)
	crowd_view.set_preset(preset, enabled)
	passersby_view.set_preset(preset, enabled)
	props.set_preset(QualityPresets.applied_name(preset))
	street_lights.set_preset(QualityPresets.applied_name(preset))
	turbines.set_preset(QualityPresets.applied_name(preset))
	wrecks.set_preset(QualityPresets.applied_name(preset))
	traffic.set_budget(0 if underwater else int(living.get("vehicles", 0)))
	road_traffic.set_budget(int(living.get("distant_vehicles", 0)))
	road_traffic_view.set_budget(int(living.get("distant_vehicles", 0)))
	cyclists.set_budget(0 if underwater else int(living.get("cyclists", 0)))
	cyclists_view.set_quality(QualityPresets.applied_name(preset))
	sky.set_budget(0 if underwater else int(living.get("aircraft", 0)))
	boats.set_budget(int(living.get("boats", 0)))
	_theme_sun_deg = float(ThemeRenderParams.sky_params(theme)["sun_elevation_deg"])
	_sun_elevation_deg = _theme_sun_deg
	turbines.visible = enabled
	flags.visible = enabled
	wrecks.visible = enabled
	if world_streamer != null:
		if world_streamer.has_method("set_road_markings"):
			world_streamer.set_road_markings(enabled)
		var osm = world_streamer.get("osm_streamer")
		if osm != null and osm != osm_streamer:
			osm_streamer = osm
			osm_streamer.chunk_loaded.connect(_on_chunk_loaded)
			osm_streamer.chunk_freed.connect(_on_chunk_freed)
	if osm_streamer != null:
		osm_streamer.fauna_enabled = enabled and int(living.get("animals", 0)) + int(living.get("birds", 0)) > 0
		osm_streamer.traffic_enabled = enabled and int(living.get("distant_vehicles", 0)) > 0
		osm_streamer.boats_enabled = enabled and int(living.get("boats", 0)) > 0
		osm_streamer.set_water_shimmer(enabled and bool(living.get("water_shimmer", false)))


func _build_nodes() -> void:
	particles = WeatherParticles.new()
	particles.name = "WeatherParticles"
	add_child(particles)
	fauna = FaunaRenderer.new()
	fauna.name = "Fauna"
	add_child(fauna)
	turbines = WindTurbines.new()
	turbines.name = "WindTurbines"
	add_child(turbines)
	flags = Flags.new()
	flags.name = "Flags"
	add_child(flags)
	wrecks = Wrecks.new()
	wrecks.name = "Wrecks"
	add_child(wrecks)
	traffic_view = TrafficRenderer.new()
	traffic_view.name = "Traffic"
	add_child(traffic_view)
	traffic_view.setup(traffic, sound_player)
	road_traffic_view = RoadTrafficRenderer.new()
	road_traffic_view.name = "RoadTraffic"
	add_child(road_traffic_view)
	road_traffic_view.setup(road_traffic)
	cyclists_view = RoadCyclistsRenderer.new()
	cyclists_view.name = "RoadCyclists"
	add_child(cyclists_view)
	cyclists_view.setup(cyclists, sound_player)
	sky_view = SkyTrafficRenderer.new()
	sky_view.name = "SkyTraffic"
	add_child(sky_view)
	sky_view.setup(sky, sound_player)
	boats_view = BoatRenderer.new()
	boats_view.name = "Boats"
	add_child(boats_view)
	boats_view.setup(boats, sound_player)
	props = RoadsideProps.new()
	props.name = "RoadsideProps"
	add_child(props)
	street_lights = StreetLights.new()
	street_lights.name = "StreetLights"
	add_child(street_lights)
	crowd_view = CrowdRenderer.new()
	crowd_view.name = "Spectators"
	add_child(crowd_view)
	crowd_view.setup(crowd, sound_player)
	passersby_view = CrowdRenderer.new("passersby")
	passersby_view.name = "Passersby"
	add_child(passersby_view)
	passersby_view.setup_passersby(passersby, sound_player)
	_audio = find_children("*", "AudioStreamPlayer3D", true, false)
	_audio_was_playing.resize(_audio.size())
	_audio_was_playing.fill(false)


## Départs des sons du décor, relevés toutes les SOUND_POLL_S (lecteur qui passe à `playing`) : tests
## automatiques des sons (lot P30), sans toucher aux lots qui les jouent.
func _poll_sounds(now_s: float) -> void:
	if now_s - _sound_at < SOUND_POLL_S or sound_player == null:
		return
	_sound_at = now_s
	for i in range(_audio.size()):
		var a: AudioStreamPlayer3D = _audio[i]
		var on := a.playing
		if on and not _audio_was_playing[i]:
			var kind: String = sound_player.kind_of(a.stream)
			if kind != "":
				sounds_heard[kind] = int(sounds_heard.get(kind, 0)) + 1
		_audio_was_playing[i] = on


## Nouveau parcours : préparation en tâche de fond (voir l'en-tête). `world_dir` vide : pas de couche OSM.
func set_route(route, world_dir: String = "", road_width_m: float = RoadBuilder.ROAD_WIDTH_M) -> void:
	_wait_job()
	_generation += 1
	_route = route
	_world_dir = world_dir
	_pending_extend = null
	underwater = false
	_road_width_m = road_width_m
	props.road_width_m = road_width_m
	street_lights.road_width_m = road_width_m
	# Pieds des objets du bord de route sur le sol visible (roadside_ground.gd) ; fil principal : sa propre fonction
	var ground_at := RoadsideGround.ground_fn(world_dir, route) if enabled else Callable()
	props.ground_at = ground_at
	street_lights.ground_at = ground_at
	prepared = false
	climbs = []
	pois = []
	roadside_items = []
	traffic.configure(null, theme, [], 0)
	cyclists.configure(null, [], [], 0)
	sky.configure(null, theme, [], 0)
	crowd.configure(null, [])
	_crowds = []
	passersby.configure(null)
	turbines.set_points([])
	flags.set_points([])
	wrecks.set_points([])
	for k in _loaded_chunks.keys():
		props.remove_chunk(k)
	street_lights.clear()
	if enabled and route != null:
		for k in _loaded_chunks.keys():
			street_lights.add_chunk(route, k, _chunk_buildings(k))
	_valley_at_s = -INF
	if world_streamer != null and world_streamer.has_method("set_road_marks"):
		world_streamer.set_road_marks({})
	if route == null or not enabled:
		return
	_start_job(route, false)


## Monde ouvert : route prolongée (même début, abscisses gardées ; main.gd après chaque révision du générateur).
## Le décor du parcours est recalculé en tâche de fond sur toute la route connue, comme au chargement, puis
## appliqué sans rien retirer autour du cycliste : bornes, panneaux et balises des tronçons affichés reposés,
## spectateurs et passants remplacés, véhicules et cyclistes du décor gardés sur la nouvelle route. Une
## prolongation arrivée pendant une préparation attend la fin de celle-ci (la dernière seule est gardée).
func extend_route(route) -> void:
	if route == null or _route == null or not enabled:
		return
	if not _job.is_empty():
		_pending_extend = route
		return
	_route = route
	_start_job(route, true)


func _start_job(route, extend: bool) -> void:
	var layers: Array = osm_streamer.layers_present.duplicate() if osm_streamer != null and not _world_dir.is_empty() else []
	var job := {"gen": _generation, "route": route, "world_dir": _world_dir, "layers": layers, "extend": extend,
		"road_width_m": _road_width_m, "crowd_all_climbs": crowd_all_climbs, "result": {}}
	var bm = _active_biome_model()   # torii et lanternes des montées du biome japan (lot JP5) ; tuiles lues sous verrou
	job["biome_at"] = Callable(bm, "dominant_at") if bm != null else Callable()
	job["city_at"] = Callable(bm, "neon_at") if bm != null else Callable()   # ville néon : trottoirs animés (lot NV5)
	# Parcours sous l'eau (lot SM1) : ni circulation, ni cyclistes du décor, ni spectateurs, passants ou objets du bord
	underwater = AtmosphereModel.route_underwater(bm, route) >= AtmosphereModel.UNDERWATER_ROUTE
	job["underwater"] = underwater
	job["task"] = BgTasks.add(_prepare_job.bind(job), false, "décor du parcours")
	_job = job


## Tâche de fond, sans toucher à la scène : modèles purs (RefCounted) et listes.
static func _prepare_job(job: Dictionary) -> void:
	var r = job["route"]
	var w_dir: String = job["world_dir"]
	var layers: Array = job["layers"]
	var buildings := []
	var water := {"lines": [], "areas": []}
	var all_pois := []
	var n := int(ceil(float(r.length_m) / CHUNK_M))
	for k in range(maxi(1, n)):
		if layers.has("buildings"):
			var b := OsmLayers.load_chunk(w_dir, "buildings", k)
			if b.get("ok", false):
				buildings.append_array(b.get("items", []))
		if layers.has("water"):
			var w := OsmLayers.load_chunk(w_dir, "water", k)
			if w.get("ok", false):
				water["lines"].append_array(w.get("lines", []))
				water["areas"].append_array(w.get("areas", []))
		if layers.has("poi"):
			var p := OsmLayers.load_chunk(w_dir, "poi", k)
			if p.get("ok", false):
				all_pois.append_array(p.get("items", []))
	var road_w: float = job["road_width_m"]
	var found: Array = climbs_of(r)
	var ground_at := RoadsideGround.ground_fn(w_dir, r)   # tâche de fond : sa propre fonction (cache de tuiles)
	var uw := bool(job.get("underwater", false))   # sous l'eau (lot SM1) : ni spectateurs ni passants
	# Lot N24 : montées du retour (après un demi-tour), panneaux d'approche et chiffres peints dans les deux sens
	var back: Array = ClimbDetector.detect_back(r)
	var people: Array = [] if uw else found
	var cm = CrowdModel.new()
	cm.configure(r, people, water, bool(job["crowd_all_climbs"]) and not uw, 0, road_w, ground_at)
	var cm_back = CrowdModel.new()   # spectateurs des montées du retour, affichés après un demi-tour (N24)
	cm_back.configure(r, [] if uw else back, water, bool(job["crowd_all_climbs"]) and not uw, 0, road_w, ground_at)
	var pm = PassersbyModel.new()
	# Sous l'eau, aucun passant : ni au village ni en campagne (14/11 : un promeneur restait au bord du récif)
	pm.city_at = job.get("city_at", Callable())
	pm.configure(null if uw else r, buildings, water, 0, road_w,
		PassersbyModel.crowd_zones(people, bool(job["crowd_all_climbs"]) and not uw), ground_at)
	var marks := {}
	for m in RoadsideModel.paint_marks(found + back):
		var k := int(floor(float(m["s"]) / CHUNK_M))
		if not marks.has(k):
			marks[k] = []
		marks[k].append(m)
	job["result"] = {
		"climbs": found, "climbs_back": back, "pois": all_pois, "crowd": cm, "crowd_back": cm_back, "passersby": pm, "marks": marks,
		"items": [] if uw else RoadsideModel.items(r, found + back, all_pois, water, road_w, job["biome_at"]),
	}


## Montées du parcours : celles de la couche `segments` quand elle existe (lot T8, une seule source avec
## le chronométrage du core), sinon celles de climb_detector.gd (P14).
static func climbs_of(r) -> Array:
	if r.get("segments_present") == true:
		return SegmentMarkersModel.climbs(r, r.segments)
	return ClimbDetector.detect(r)


func _wait_job() -> void:
	if not _job.is_empty():
		BgTasks.wait(_job["task"])
		_job = {}


## Attend la tâche de fond et applique son résultat (tests, chargement initial).
func flush() -> void:
	_poll_job(true)


func _poll_job(wait: bool = false) -> void:
	if _job.is_empty() or (not wait and not BgTasks.done(_job["task"])):
		return
	var job := _job
	_job = {}
	BgTasks.wait(job["task"])
	if int(job["gen"]) != _generation:
		return
	var res: Dictionary = job["result"]
	climbs = res["climbs"]
	pois = res["pois"]
	roadside_items = res["items"]
	_crowds = [res["crowd"], res["crowd_back"]]
	crowd = _crowds[1] if _dir < 0 else _crowds[0]
	crowd_view.setup(crowd, sound_player)
	passersby = res["passersby"]
	passersby_view.setup_passersby(passersby, sound_player)
	if bool(job.get("extend", false)):
		_apply_extension(res)
		return
	traffic.configure(_route, theme, pois, 0 if underwater else int(living.get("vehicles", 0)))
	# Option gravel : seuls tracteurs et motos sur les chemins (surface effective de world_streamer)
	traffic.unpaved_at = Callable()
	if world_streamer != null and world_streamer.has_method("surface_at"):
		traffic.unpaved_at = func(s: float) -> bool: return world_streamer.surface_at(s) != "paved"
	# Option gravel : les cyclistes du décor restent sur le chemin (largeur du ruban de world_streamer)
	var half_at := Callable()
	if world_streamer != null and world_streamer.has_method("rideable_half"):
		half_at = func(s: float) -> float: return world_streamer.rideable_half(s, _road_width_m)
	cyclists.configure(_route, climbs, pois, 0 if underwater else int(living.get("cyclists", 0)), 0, _road_width_m, traffic, half_at)
	cyclists.set_back_climbs(res["climbs_back"])   # montées du retour, celles des cyclistes du décor à rebours (N24)
	sky.biome_model = _active_biome_model()
	sky.configure(_route, theme, climbs, 0 if underwater else int(living.get("aircraft", 0)))
	sky.set_back_climbs([] if underwater else res["climbs_back"])
	sky.set_direction(_dir)
	turbines.set_points(pois)
	flags.set_points(pois)
	wrecks.set_points(pois)
	if world_streamer != null and world_streamer.has_method("set_road_marks"):
		world_streamer.set_road_marks(res["marks"])
	for k in _loaded_chunks:
		props.add_chunk(_route, k, RoadsideModel.for_chunk(roadside_items, k))
	prepared = true
	_warm_first_draw()


## Décor prêt : les vues qui vont dessiner pour la première fois (cyclistes, circulation, routes voisines, ciel,
## bateaux, objets du bord de route, luminaires, spectateurs, passants) restent cachées le temps que shader_warm.gd
## dessine une doublure de chacun de leurs shaders nouveaux, une par image ; sans lui (ou en séance), rien ne change.
func _warm_first_draw() -> void:
	var warm = world_streamer.get("shader_warm") if world_streamer != null else null
	if warm == null:
		return
	var views: Array = [traffic_view, road_traffic_view, cyclists_view, sky_view, boats_view, props, street_lights,
		crowd_view, passersby_view]
	var nodes: Array = []
	for v in views:
		if v != null:
			nodes.append_array((v as Node).find_children("*", "GeometryInstance3D", true, false))
	var keys: Array = warm.warm(nodes)
	if keys.is_empty():
		return
	_warm_keys = keys
	if _warm_hidden.is_empty():
		for v in views:
			if v != null:
				_warm_hidden.append([v, (v as Node3D).visible])
				(v as Node3D).visible = false
	preload("res://scripts/perf_probe.gd").mark("shaders", "décor %d" % keys.size(), 0.0)   # preload direct, sans constante


## Doublures du décor passées : les vues reprennent leur visibilité d'avant.
func _warm_check() -> void:
	if _warm_hidden.is_empty():
		return
	var warm = world_streamer.get("shader_warm") if world_streamer != null else null
	if warm != null and not warm.keys_done(_warm_keys):
		return
	for pair in _warm_hidden:
		if is_instance_valid(pair[0]):
			(pair[0] as Node3D).visible = bool(pair[1])
	_warm_hidden.clear()
	_warm_keys = []


## Décor en attente de ses doublures (tests).
func is_warming() -> bool:
	return not _warm_hidden.is_empty()


## Route prolongée prête (extend_route) : véhicules et cyclistes gardés sur la nouvelle route, éoliennes,
## drapeaux et chiffres peints repris, objets du bord de route et luminaires des tronçons affichés reposés.
func _apply_extension(res: Dictionary) -> void:
	traffic.extend_route(_route, pois)
	cyclists.extend_route(_route, climbs, pois)
	cyclists.set_back_climbs(res["climbs_back"])   # montées du retour recalculées sur la route prolongée (N24)
	sky.set_back_climbs([] if underwater else res["climbs_back"])
	# Même règle qu'au chargement : sous l'eau (lot SM1, recalculé sur la route prolongée), ni circulation ni cyclistes
	traffic.set_budget(0 if underwater else int(living.get("vehicles", 0)))
	cyclists.set_budget(0 if underwater else int(living.get("cyclists", 0)))
	sky.set_budget(0 if underwater else int(living.get("aircraft", 0)))
	turbines.set_points(pois)
	flags.set_points(pois)
	if world_streamer != null and world_streamer.has_method("set_road_marks"):
		world_streamer.set_road_marks(res["marks"])
	for k in _loaded_chunks:
		props.add_chunk(_route, k, RoadsideModel.for_chunk(roadside_items, k))
		street_lights.add_chunk(_route, k, _chunk_buildings(k))
	prepared = true
	extensions += 1
	if _pending_extend != null:
		var next = _pending_extend
		_pending_extend = null
		extend_route(next)


## Modèle de biome du parcours quand il suit des biomes (couche ou forçage, lot U5), sinon null (lot P31).
func _active_biome_model():
	var model = world_streamer.get("biome_model") if world_streamer != null else null
	return model if model != null and model.active() else null


func _on_chunk_loaded(k: int, extras: Dictionary) -> void:
	_loaded_chunks[k] = true
	if not enabled:
		return
	var groups: Array = extras.get("fauna", [])
	if not groups.is_empty():
		fauna.set_chunk(k, groups)
	road_traffic.set_chunk(k, extras.get("traffic", []))
	boats.set_chunk(k, extras.get("boats", []))
	if _route != null:
		street_lights.add_chunk(_route, k, _chunk_buildings(k))
	if prepared:
		props.add_chunk(_route, k, RoadsideModel.for_chunk(roadside_items, k))


## Contours des bâtiments du tronçon `k` (osm_streamer.gd), pour les luminaires (lot P35).
func _chunk_buildings(k: int) -> Array:
	if osm_streamer == null:
		return []
	var sh: Dictionary = osm_streamer.get("_shapes_by_chunk").get(k, {})
	return sh.get("buildings", [])


func _on_chunk_freed(k: int) -> void:
	_loaded_chunks.erase(k)
	street_lights.remove_chunk(k)
	fauna.remove_chunk(k)
	road_traffic.remove_chunk(k)
	boats.remove_chunk(k)
	props.remove_chunk(k)


## Hauteur du soleil du jour et de la nuit (P19, posée par main.gd) : phares et feux des véhicules et des
## bateaux allumés au coucher ; NAN (jour et nuit coupé) : soleil du thème.
func set_sun_elevation(deg: float) -> void:
	_sun_elevation_deg = _theme_sun_deg if is_nan(deg) else deg


## Brouillard de référence (RenderQuality.apply_fog, posé par atmosphere_view.gd) : la brume le rapproche.
func set_fog_base(env: Environment) -> void:
	if env == null:
		return
	environment = env
	_fog_base = Vector2(env.fog_depth_begin, env.fog_depth_end)
	_fog_vol_base = env.volumetric_fog_density if env.volumetric_fog_enabled else 0.0
	_fog_at = -INF
	_fog_boost = -1.0   # brouillard reposé (atmosphere_view.gd) : la brume de la météo est rajoutée au pas suivant


## Altitude moyenne de la route à ± VALLEY_WINDOW_M de `s` (9 points), recalculée tous les 100 m.
func _valley_alt_at(s: float) -> float:
	if _route == null:
		return 0.0
	if absf(s - _valley_at_s) < 100.0:
		return _valley_alt
	_valley_at_s = s
	var total := 0.0
	for i in range(9):
		var q: float = _route.wrap_s(clampf(s + (i - 4) * VALLEY_WINDOW_M / 4.0, 0.0, _route.length_m))
		total += float(_route.sample(q)["alt_m"])
	_valley_alt = total / 9.0
	return _valley_alt


func step(now_s: float, dt_s: float, cam_pos: Vector3, cam_s: float, rider_v: float, alt_m: float,
		paused: bool, wind_eval: Dictionary, state: Dictionary = {}, beep_active: bool = false) -> void:
	_poll_job()
	_warm_check()
	if not enabled or _route == null:
		return
	# Lot AC3 : sous-étapes du décor notées dans la sonde (« decor meteo 2.1 | decor faune 12.4… ») : l'image lente
	# due au décor dit quelle partie a pris le temps (DB1 high, rNUIT20 : étape « decor » de 13 à 18 ms).
	var t_sub := Time.get_ticks_usec()
	_cam_s = cam_s
	_rider_v = rider_v
	var h := deg_to_rad(float(_route.sample(cam_s)["heading_deg"]))
	_cam_lateral = (cam_pos - _route.sample_point(cam_s)).dot(Vector3(cos(h), 0.0, sin(h)))
	var rider_pos := cam_pos - Vector3(0.0, 1.4, 0.0)
	# Météo (P8)
	weather_eval = WeatherModel.evaluate(weather, alt_m, _valley_alt_at(cam_s), wind_eval)
	if underwater:   # lot SM1 (14/11 : « pas de neige sous l'eau ») : ni pluie, ni neige, ni route mouillée
		for key in ["rain", "snow", "wetness"]:
			weather_eval[key] = 0.0
	if living_world != null and living_world.get("volcano") != null:
		weather_eval = living_world.volcano.melt_snow(weather_eval)   # pas de neige dans un paysage en feu (DB2)
	particles.update(cam_pos, weather_eval)
	PerfProbe.mark_since("decor", "meteo", t_sub)
	t_sub = Time.get_ticks_usec()
	street_lights.update(cam_pos, now_s)   # lot P35 : projecteurs sous les luminaires proches, la nuit
	# Gravel (U22) : surface sous la roue, poussière derrière elle par temps sec et crissement des pneus
	surface_here = world_streamer.surface_at(cam_s) if world_streamer != null and world_streamer.has_method("surface_at") else "paved"
	var back := Vector3(-sin(h), 0.0, cos(h))
	_rider_lane_m = _lane_of(state, RoadBuilder.RIDER_LATERAL_M)   # placement dans la roue (lot AS2)
	var wheel: Vector3 = _route.sample_point(cam_s) + Vector3(cos(h), 0.0, sin(h)) * _rider_lane_m
	particles.update_dust(wheel, back, 0.0 if paused else rider_v, surface_here)
	# Feuilles qui tombent (saisons, lots P18 et P19) : près des forêts seulement, au vent
	var falling := 0.0 if underwater else season_falling_leaves   # pas de feuilles qui tombent sous l'eau (SM1)
	if falling > 0.0 or particles.get_emitter("leaves") != null and particles.get_emitter("leaves").emitting:
		var forest_dist := float(living_world.neigh.get("forest_dist_m", INF)) if living_world != null else INF
		particles.update_leaves(WeatherParticles.leaves_intensity(falling, forest_dist), wind_eval)
	if sound_player != null and sound_player.get("model") != null:
		sound_player.model.set_surface(surface_here)
	if world_streamer != null and world_streamer.has_method("set_road_wetness"):
		world_streamer.set_road_wetness(float(weather_eval.get("wetness", 0.0)))
	if living_world != null:
		living_world.rain = float(weather_eval.get("rain", 0.0))
	if environment != null and _fog_base.y > 0.0 and now_s - _fog_at >= FOG_PERIOD_S:
		_fog_at = now_s
		var boost := float(weather_eval.get("fog_boost", 0.0))
		if absf(boost - _fog_boost) > 0.01 or fog_updates == 0:
			_fog_boost = boost
			RenderQuality.apply_weather_fog(environment, _fog_base, boost, _fog_vol_base)
			fog_updates += 1
	# Oiseaux et animaux (P11, P22 à P24), éoliennes, drapeaux et eau (P12)
	PerfProbe.mark_since("decor", "lumieres_sol_feuilles", t_sub)
	var t_fauna := Time.get_ticks_usec()
	fauna.update(cam_pos, rider_pos, now_s)
	wave2_us += Time.get_ticks_usec() - t_fauna
	PerfProbe.mark_since("decor", "faune", t_fauna)
	t_sub = Time.get_ticks_usec()
	wave2_frames += 1
	turbines.update(wind_eval, cam_pos, dt_s)
	flags.update(wind_eval, dt_s)
	wrecks.update(cam_pos)
	if osm_streamer != null:
		WaterMesh.update_shimmer(osm_streamer.water_material(), wind_eval, dt_s)
	PerfProbe.mark_since("decor", "eoliennes_drapeaux_epaves_eau", t_sub)
	if not prepared:
		return
	t_sub = Time.get_ticks_usec()
	# Bots de l'état du core, lus une fois : spectateurs (P15) ; leurs places affichées (bot_places, posées par
	# main.gd depuis bots_view_model.places()) : cyclistes du décor (P28), véhicules et contacts (P32)
	var bots: Array = []
	var bots_raw = state.get("bots", [])
	if typeof(bots_raw) == TYPE_ARRAY:
		bots = bots_raw
	var t_wave2 := Time.get_ticks_usec()
	# Cyclistes du décor (P28), figés en pause, qui laissent la place aux bots ; lot AS7 : cyclistes proches
	# calculés par le core (liste `riders`, une trame sur trois)
	# Lot N23 : à rebours, circulation et cyclistes du décor roulent sur le parcours retourné (u = L - s), où le
	# cycliste avance encore vers les u croissants, comme dans le core ; listes du core et places des bots converties
	var d = state.get("dir", 1)
	_dir = -1 if (d is int or d is float) and float(d) < 0.0 else 1
	traffic.set_direction(_dir)
	sky.set_direction(_dir)
	if _crowds.size() == 2 and crowd != _crowds[1 if _dir < 0 else 0]:   # foule des montées du sens suivi (N24)
		crowd = _crowds[1 if _dir < 0 else 0]
		crowd_view.setup(crowd, sound_player)
	cyclists.set_direction(_dir, cam_s)
	_model_s = traffic.model_s(cam_s)
	var bots_m: Array = []
	for b in bot_places:
		bots_m.append({"s": traffic.model_s(float(b["s"])), "lateral": _dir * float(b["lateral"])})
	# Lot AS11 (révision 1.20) : `road_part` = [rang, parties] de la liste de la trame : le core envoie tous ses
	# usagers de la route par parties, l'engine ne fait plus que les afficher
	var part := -1
	var parts := 0
	var rp = state.get("road_part")
	if typeof(rp) == TYPE_ARRAY and rp.size() == 2:
		part = int(rp[0])
		parts = maxi(1, int(rp[1]))
	# Lot AS11 : comme les véhicules, chaque cycliste du décor garde son écart du core au cycliste de la trame (`core_s`),
	# pas sa position absolue : le cycliste affiché est extrapolé à l'image (rejeu Volcan à 50 km/h : 0,3 m de moins,
	# « cycliste / décor » roue dans la roue)
	var core_s := traffic.model_s(float(state["s"])) if typeof(state.get("s")) in [TYPE_INT, TYPE_FLOAT] else NAN
	if typeof(state.get("riders")) == TYPE_ARRAY and typeof(state.get("seq")) in [TYPE_INT, TYPE_FLOAT]:
		cyclists.sync_core(_core_list(state["riders"]), int(state["seq"]), _model_s, core_s, part, parts)
	cyclists.update(_model_s, rider_v, dt_s, paused, bots_m, _dir * _rider_lane_m)   # lot AS10 : à sa vraie place (repère du décor)
	cyclists_view.update(dt_s, paused, _model_s)
	PerfProbe.mark_since("decor", "cyclistes", t_sub)
	t_sub = Time.get_ticks_usec()
	# Véhicules de la route (P13), puis routes voisines et champs (P25), figés en pause ; phares (P25)
	headlights = TrafficModel.headlights(weather_eval, _sun_elevation_deg)
	var others: Array = cyclists.riders()
	for b in bots_m:
		others.append({"s": float(b["s"]), "lateral": float(b["lateral"]), "dir": _dir})
	# Lot AS6 : véhicules proches calculés par le core (liste `vehicles`, une trame sur trois)
	if typeof(state.get("vehicles")) == TYPE_ARRAY and typeof(state.get("seq")) in [TYPE_INT, TYPE_FLOAT]:
		traffic.sync_core(_core_list(state["vehicles"]), int(state["seq"]), _model_s, core_s, part, parts)
	traffic.update(_model_s, rider_v, dt_s, paused, others)
	if not paused:
		_count_contacts(others)
	traffic_view.set_lights(headlights)
	traffic_view.update(paused)
	road_traffic.update(cam_pos, dt_s, paused)
	road_traffic_view.set_lights(headlights)
	road_traffic_view.update()
	PerfProbe.mark_since("decor", "circulation", t_sub)
	t_sub = Time.get_ticks_usec()
	# Ciel (P26), figé en pause
	sky.update(cam_pos, dt_s, wind_eval, weather_eval, paused)
	sky_view.update(paused)
	# Bateaux (P29), figés en pause, feux avec les phares
	boats.update(cam_pos, dt_s, wind_eval, weather_eval, paused)
	boats_view.set_lights(headlights)
	boats_view.update(paused)
	wave2_us += Time.get_ticks_usec() - t_wave2
	PerfProbe.mark_since("decor", "ciel_bateaux", t_sub)
	t_sub = Time.get_ticks_usec()
	# Spectateurs (P15) et passants (P21)
	crowd.update(rider_pos, cam_s, now_s)
	if not bots.is_empty():
		crowd.observe_bots(cam_s, bots, now_s)
	var power := float(state["power"]) if typeof(state.get("power")) in [TYPE_INT, TYPE_FLOAT] else NAN
	last_cheer = crowd.cheer(cam_s, now_s, power, ftp_w if ftp_w > 0.0 else NAN)
	crowd_view.update(cam_pos, now_s, 0.0 if paused else last_cheer)   # clameur muette en pause (E9-03)
	PerfProbe.mark_since("decor", "spectateurs", t_sub)
	t_sub = Time.get_ticks_usec()
	last_event = passersby.update(rider_pos, cam_s, now_s, beep_active)
	passersby_view.update_passersby(cam_pos, cam_s, now_s, last_event)
	_poll_sounds(now_s)
	PerfProbe.mark_since("decor", "passants_sons", t_sub)


## Météo imposée (mode test des tests graphiques) : même forme que `weather` du thème 1.2.
func set_weather(w: Dictionary) -> void:
	weather = WeatherModel.from_theme({"weather": w, "terrain": theme.get("terrain", {})}) if enabled else WeatherModel.clear()


## Somme des positions de ce qui se fige en pause (véhicules de la route et lointains, cyclistes du décor,
## ciel, bateaux), arrondie au centimètre : deux valeurs égales en pause = rien n'a bougé (lot P30).
func frozen_signature() -> float:
	var sig := 0.0
	for v in traffic.vehicles:
		sig += float(v["s"])
	for g in cyclists.groups:
		sig += float(g["s"])
	for list in [road_traffic.vehicles, sky.craft, boats.boats]:
		for o in list:
			var p: Vector3 = (o["xform"] as Transform3D).origin
			sig += p.x + p.y + p.z
	return snappedf(sig, 0.01)


## Animaux au sol affichés (P11, P24), pour test_info.
func _animal_count() -> int:
	var n := 0
	if fauna != null:
		for sp in FaunaRenderer.GROUND_SPECIES:
			n += fauna.visible_count(sp)
	return n


## État du décor pour les captures des tests graphiques : nombres affichés, météo, et le panneau le plus
## proche devant la caméra (texte, distance, hauteur des lettres à l'écran en pixels de l'image).
## Placement demandé par un test (`_test` « decor_place », lot P32) : `vehicle` {kind, dir, rel_m, kmh} et
## `cyclists` {case, rel_m, size, abreast}, posés par rapport à la dernière position du cycliste.
func test_place(spec: Dictionary) -> void:
	if not prepared:
		return
	if spec.get("vehicle") is Dictionary:
		var v: Dictionary = spec["vehicle"]
		traffic.place_for_test(_model_s, _rider_v, str(v.get("kind", "car_a")), int(v.get("dir", -1)), float(v.get("rel_m", 60.0)),
			float(v.get("kmh", 50.0)))
	if spec.get("cyclists") is Dictionary:
		var c: Dictionary = spec["cyclists"]
		cyclists.place_for_test(_model_s, _rider_v, str(c.get("case", "ahead")), float(c.get("rel_m", 30.0)),
			int(c.get("size", 1)), bool(c.get("abreast", false)))


## Usagers de la route du parcours à moins de `within_m` du cycliste (lot P32) : sorte, sens (+1 comme le
## cycliste), écart à l'axe (positif à droite du sens du parcours) et abscisse relative.
func road_users(within_m: float = 300.0) -> Array:
	var out := []
	for v in traffic.vehicles:   # repère du parcours, à rebours aussi (lot N23)
		var rel := traffic.model_s(float(v["s"])) - _cam_s
		if absf(rel) <= within_m:
			out.append({"what": "vehicle", "kind": str(v["kind"]), "dir": _dir * int(v["dir"]), "lateral": _dir * float(v["lateral"]),
				"half_width": float(TrafficModel.KINDS[v["kind"]]["half_width"]), "rel_m": rel})
	for r in cyclists.riders():
		var rel := cyclists.model_s(float(r["s"])) - _cam_s
		if absf(rel) <= within_m:
			out.append({"what": "cyclist", "id": str(r["id"]), "kind": str(r["group"]["case"]), "dir": _dir * int(r["dir"]), "lateral": _dir * float(r["lateral"]),
				"half_width": RoadCyclistsModel.RIDER_HALF_WIDTH_M, "rel_m": rel})
	return out


## Véhicules de la route (dernière image), {s, dir} dans le repère du parcours, pour que les bots serrent à droite à
## leur approche (bots_view_model.gd, `vehicles`).
func vehicle_places() -> Array:
	var out: Array = []
	for v in traffic.vehicles:
		out.append({"s": traffic.model_s(float(v["s"])), "dir": _dir * int(v["dir"])})
	return out


## Lot N23 : liste `vehicles` ou `riders` du core (repère du parcours) dans le repère de la circulation : telle quelle
## dans le sens du parcours ; à rebours, abscisse u = L - s, sens et écart à l'axe de signe opposé.
func _core_list(list: Array) -> Array:
	if _dir > 0:
		return list
	var out: Array = []
	for item in list:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var c: Dictionary = item.duplicate()
		if typeof(c.get("s")) in [TYPE_INT, TYPE_FLOAT]:
			c["s"] = traffic.model_s(float(c["s"]))
		c["dir"] = -1 if int(c.get("dir", 1)) >= 0 else 1
		if typeof(c.get("lane_m")) in [TYPE_INT, TYPE_FLOAT]:
			c["lane_m"] = -float(c["lane_m"])
		out.append(c)
	return out


## Lot P32 : compte les paires qui se touchent à cette image (carrosseries et cyclistes de moins de CONTACT_M de
## la caméra) : véhicules entre eux, véhicule et cycliste, cyclistes de groupes différents, bots et cycliste
## compris. `others` : cyclistes du décor et bots, comme traffic_model.gd les reçoit.
func _count_contacts(others: Array) -> void:
	var items := []
	for v in traffic.vehicles:
		if absf(float(v["s"]) - _model_s) <= CONTACT_M:   # repère de la circulation (lot N23)
			var k: Dictionary = TrafficModel.KINDS[v["kind"]]
			items.append({"name": str(v["kind"]), "s": float(v["s"]), "lateral": float(v["lateral"]),
				"half_len": float(k["length"]) * 0.5, "half_width": float(k["half_width"]), "group": v})
	var you := {"s": _model_s, "lateral": _dir * _rider_lane_m, "name": "cycliste"}
	for o in others + [you]:
		if absf(float(o["s"]) - _model_s) <= CONTACT_M:
			items.append({"name": str(o["group"]["case"]) if o.has("group") else str(o.get("name", "bot")),
				"s": float(o["s"]), "lateral": float(o["lateral"]), "half_len": CONTACT_BIKE_HALF_M,
				"half_width": TrafficModel.RIDER_HALF_WIDTH_M, "group": o.get("group", o)})
	for i in range(items.size()):
		for j in range(i + 1, items.size()):
			var a: Dictionary = items[i]
			var b: Dictionary = items[j]
			if is_same(a["group"], b["group"]):
				continue
			if absf(float(a["s"]) - float(b["s"])) < float(a["half_len"]) + float(b["half_len"]) \
					and absf(float(a["lateral"]) - float(b["lateral"])) < float(a["half_width"]) + float(b["half_width"]):
				contacts += 1
				last_contact = "%s / %s à %.0f m (écarts à l'axe %.1f et %.1f m)" % [a["name"], b["name"],
					float(a["s"]) - _model_s, float(a["lateral"]), float(b["lateral"])]


func test_info(cam: Camera3D) -> Dictionary:
	var out := {
		"enabled": enabled, "prepared": prepared, "props": props.prop_count() if props != null else 0,
		"spectators": crowd_view.visible_count() if crowd_view != null else 0,
		"passersby": passersby_view.visible_count() if passersby_view != null else 0,
		"vehicles": traffic_view.visible_count() if traffic_view != null else 0,
		"distant_vehicles": road_traffic_view.visible_count() if road_traffic_view != null else 0,
		"cyclists": cyclists_view.visible_count() if cyclists_view != null else 0,
		"cyclist_lods": cyclists_view.lod_counts() if cyclists_view != null else [0, 0, 0],
		"headlights": headlights,
		"birds": fauna.visible_count("bird") if fauna != null else 0,
		"animals": _animal_count(),
		"aircraft": sky_view.visible_count() if sky_view != null else 0,
		"boats": boats_view.visible_count() if boats_view != null else 0,
		"particles": particles.get_active_count() if particles != null else 0,
		"rain": float(weather_eval.get("rain", 0.0)), "wetness": float(weather_eval.get("wetness", 0.0)),
		"fog_boost": float(weather_eval.get("fog_boost", 0.0)),
		"sounds": sounds_heard.duplicate(),
		"frozen_sig": frozen_signature(),
		"road_users": road_users(),
		"bot_places": bot_places.map(func(b): return {"rel_m": float(b["s"]) - _cam_s, "lateral": float(b["lateral"])}),
		"rider_lateral": _cam_lateral,
		"contacts": contacts, "last_contact": last_contact,
		"sign": {},
	}
	if cam == null or props == null:
		return out
	var fwd := -cam.global_transform.basis.z
	var best: Node3D = null
	var best_d := INF
	for n in props.get_children():
		var nd := n as Node3D
		if nd == null or not nd.has_meta("label"):
			continue
		var rel := nd.global_position - cam.global_position
		var d := rel.dot(fwd)
		if d > 5.0 and d < best_d and not cam.is_position_behind(nd.global_position):
			best_d = d
			best = nd
	if best != null:
		var label: Label3D = best.get_meta("label")
		var h := RoadsideProps.letter_height_m(best)
		var p0 := cam.unproject_position(label.global_position)
		var p1 := cam.unproject_position(label.global_position + Vector3(0.0, h, 0.0))
		var px := absf(p1.y - p0.y)
		var vh := maxf(1.0, cam.get_viewport().get_visible_rect().size.y)
		out["sign"] = {"text": label.text, "dist_m": best_d, "letter_px": px, "letter_px_720": px * 720.0 / vh}
	return out


func _exit_tree() -> void:
	_wait_job()


## Préchauffage au chargement (après la route, comme les portiques de segment_markers.gd) : cyclistes du décor
## (lot AS7 : avatars et matériaux) s'il y en a au préréglage, spectateurs et passants (lot Y21 : premier dessin
## de chaque MultiMesh) ; rien avec `living = false`. Retourne le nombre d'avatars de cyclistes prêts.
func warm_up(camera: Node3D) -> int:
	if crowd_view != null:
		crowd_view.warm_up(camera)
	if passersby_view != null:
		passersby_view.warm_up(camera)
	if cyclists_view == null or int(living.get("cyclists", 0)) <= 0:
		return 0
	return cyclists_view.warm_up(camera)


## Écart à l'axe `lane_m` d'une trame ou d'un bot (lot AS2) ; `fallback` sans lui (core d'avant AS2, pas de bot).
static func _lane_of(d: Dictionary, fallback: float) -> float:
	var v = d.get("lane_m", null)
	return float(v) if (v is float or v is int) else fallback
