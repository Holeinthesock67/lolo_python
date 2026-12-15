extends SceneTree

## Rien du paysage sur la chaussée (demande du 31 octobre) : sur chaque parcours donné, le décor posé le long de
## la route et le terrain sont comparés à la route RÉELLE (axe en Catmull-Rom tous les 2 m, comme le ruban de
## road_builder.gd), sur tout le parcours, pas seulement au point qui pose l'objet.
##
##   $GODOT --headless --path engine --script res://tests/test_herbe_route.gd -- DOSSIER.world [DOSSIER.world ...]
##
## Contrôles, au relief réel (k = 1,0) et au relief de séance (EngineArgs.DEFAULT_VISUAL_GRADE) :
## - touffes d'herbe (grass_tufts.gd) : toutes les places de tous les tronçons au budget `high`, à au moins
##   TUFT_CLEAR_M du bord de la chaussée ;
## - détails de sol (ground_details.gd : rochers, herbes hautes, termitières) au budget `high`, si le parcours a
##   une couche biome : le rayon de l'objet hors de la chaussée ;
## - arbres semés au bruit (vegetation_placer.gd) sur les tuiles que touche la route : à au moins TREE_CLEAR_M
##   du bord ;
## - objets du bord de route posés sur le sol (13 novembre 2026, « les bornes kilométriques lévitent ») : bornes,
##   panneaux, torii et lanternes (roadside_props.gd, appuis de chaque maillage au sol), balises (street_lights.gd),
##   spectateurs (crowd_model.gd) et passants (passersby_model.gd), aux deux reliefs : sol visible = le plus haut du
##   sol affiché (_ground_fn) et de la chaussée, du bas-côté et du talus (road_builder.gd) à la distance réelle de
##   l'axe ; aucun appui en l'air (FOOT_AIR_TOL_M), aucun objet enfoui (FOOT_BURIED_MAX_M) ;
## - sol affiché sous la chaussée (_ground_fn, même choix que world_streamer.gd : tuile proche, sinon lointaine,
##   sinon tuile plate ; sol plat sans couche terrain) : en travers de la chaussée tous les SECTION_STEP_M mètres,
##   au moins TERRAIN_SINK_MIN_M sous la route (route enfoncée sous l'herbe ou le terrain) ; et la route
##   ne lévite pas (constat du 4 novembre 2026 sur la démonstration sans terrain) : là où le sol est à plus de
##   FLOAT_TOL_M sous la chaussée, les pieds des deux talus (road_builder.gd, SKIRT_DROP_M plus bas, SKIRT_OUT_M
##   plus loin que le bas-côté) doivent être enterrés, sinon on voit sous la route. Les remblais plus hauts que
##   FLOAT_TOL_M sont comptés et le plus haut est affiché. Sur un pont (couche `bridges`, bridge_mesh.gd
##   `deck_axis_alt`), la route n'a pas de talus : le tablier la porte, l'appui n'est pas demandé (22 novembre 2026 :
##   pont de 30 m sur un ruisseau au banc ea1_lac, 2,2 m sous la route, en échec au relief ×2,5). Dans un tunnel
##   (couche `tunnels`, lot EA5), le terrain n'est pas dessiné dans le tube ni dans l'approche des portails
##   (tunnel_cut.gd) et la colline reste au-dessus : un point de la chaussée dans ce volume (même calcul que le
##   shader, TunnelMesh.cut_contains) n'est contrôlé ni contre le sol au-dessus ni contre un remblai ; avant et
##   après le volume, le portail compris, la règle commune s'applique (26 novembre 2026 : Tromsø, +63 m sur la
##   moitié de la balade, réseau de tunnels sous la ville ; le générateur, qui exclut ces portions, comptait 0).
##   Le sol sous la route ne dépend pas du préréglage (low, medium et high ont les mêmes tuiles proches) : un
##   passage par parcours et par relief suffit pour les trois.
## Code de sortie 1 si un contrôle échoue ; les pires points sont listés (s, x, z) pour aller les voir.

const RouteDataScript := preload("res://scripts/route_data.gd")
const GrassTufts := preload("res://scripts/grass_tufts.gd")
const GroundDetails := preload("res://scripts/ground_details.gd")
const VegetationPlacer := preload("res://scripts/vegetation_placer.gd")
const OsmStreamer := preload("res://scripts/osm_streamer.gd")
const TerrainTiles := preload("res://scripts/terrain_tiles.gd")
const BiomeModel := preload("res://scripts/biome_model.gd")
const BiomeLayer := preload("res://scripts/biome_layer.gd")
const ThemeLoader := preload("res://scripts/theme_loader.gd")
const QualityPresets := preload("res://scripts/quality_presets.gd")
const EngineArgs := preload("res://scripts/engine_args.gd")
const RoadBuilder := preload("res://scripts/road_builder.gd")
const RoadsideModel := preload("res://scripts/roadside_model.gd")
const RoadsideProps := preload("res://scripts/roadside_props.gd")
const RoadsideGround := preload("res://scripts/roadside_ground.gd")
const StreetLights := preload("res://scripts/street_lights.gd")
const CrowdModel := preload("res://scripts/crowd_model.gd")
const PassersbyModel := preload("res://scripts/passersby_model.gd")
const LivingDecor := preload("res://scripts/living_decor.gd")
const BridgeMesh := preload("res://scripts/bridge_mesh.gd")
const TunnelMesh := preload("res://scripts/tunnel_mesh.gd")
const OsmLayers := preload("res://scripts/osm_layers.gd")
const TreeRenderer := preload("res://scripts/tree_renderer.gd")
const ExclusionZonesScript := preload("res://scripts/exclusion_zones.gd")
const ForestImpostors := preload("res://scripts/forest_impostors.gd")
const FarWater := preload("res://scripts/far_water.gd")

const ROAD_HALF_M := RoadBuilder.ROAD_WIDTH_M * 0.5
## Écart minimal au bord de la chaussée (m) : touffe (rayon et brins penchés), tronc d'arbre.
const TUFT_CLEAR_M := 0.5
const TREE_CLEAR_M := 1.0
## Terrain au moins 2 cm sous la chaussée (il est posé 5 cm dessous par le compilateur et le terrain synthétique).
## Avant le 7 novembre 2026, la règle admettait 2 cm AU-DESSUS : le terrain de la démonstration, 1 cm au-dessus de
## la route au changement de pente du km 1,74, passait le contrôle et recouvrait la chaussée à l'écran.
const TERRAIN_SINK_MIN_M := 0.02
## Route au plus 50 cm au-dessus du sol affiché, sur toute sa largeur.
const FLOAT_TOL_M := 0.5
const WorldStreamer := preload("res://scripts/world_streamer.gd")
const SECTION_STEP_M := 2.0
const ACROSS_STEP_M := 1.0
const WORST_SHOWN := 5
## Objets du bord de route (13 novembre 2026 : « les bornes kilométriques lévitent ») : aucun appui à plus de
## FOOT_AIR_TOL_M au-dessus du sol visible, et l'appui le plus bas pas enterré de plus de FOOT_BURIED_MAX_M.
const FOOT_AIR_TOL_M := 0.01
const FOOT_BURIED_MAX_M := 0.06
const AXIS_SEARCH_M := 15.0
const AXIS_SEARCH_STEP_M := 0.25

var _failures := 0
var _checked := 0


func _init() -> void:
	var dirs := OS.get_cmdline_user_args()
	if dirs.is_empty():
		printerr("Usage : -- DOSSIER.world [DOSSIER.world ...]")
		quit(2)
		return
	var theme: Dictionary = ThemeLoader.load_theme(ThemeLoader.DEFAULT_THEME_DIR)["theme"]
	for wd in dirs:
		for k in [1.0, EngineArgs.DEFAULT_VISUAL_GRADE]:
			_run(wd, k, theme)
	print("test_herbe_route : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)


## Lot MR8 (8/12, arbres plantés dans la mer au large de la Corniche d'Or) : arbres semés sur chaque tuile que touche
## la route, retirés de l'eau comme le fait le jeu (eau choisie par `OsmLayers.water_areas_in_rect`, celle que reçoit
## world_streamer.gd) ; aucun ne doit rester dans une aire d'eau du monde, lue ici tronçon par tronçon, sans l'index.
func _check_trees_water(tag: String, wd: String, route, height_at: Callable, theme: Dictionary, _bounds: Rect2) -> void:
	var outers := []
	var holes := []
	var dir := DirAccess.open(wd.path_join("water"))
	if dir != null:
		for f in dir.get_files():
			if f.begins_with("chunk_") and f.ends_with(".json"):
				var res := OsmLayers.load_chunk(wd, "water", int(f.trim_prefix("chunk_").trim_suffix(".json")))
				for w in res.get("areas", []):
					outers.append(VegetationPlacer._packed_ring(w["outer"]))
					for h in w.get("holes", []):
						if typeof(h) == TYPE_ARRAY and (h as Array).size() >= 3:
							holes.append(VegetationPlacer._packed_ring(h))
	if outers.is_empty():
		_check(true, "%s : arbres hors de l'eau (aucune aire d'eau)" % tag)
		return
	var water = ExclusionZonesScript.new(outers)
	var islands = ExclusionZonesScript.new(holes)
	var placer := VegetationPlacer.new()
	var bad := []
	var kept := 0
	# MR22 (Kona 46 km, Islande 55 km, 13/12) : tuiles que touche la route et leurs voisines, au lieu de tout le rectangle
	# de la route (900 tuiles et plus sur une côte en diagonale : contrôle du sol au-delà de 45 min, routes en ÉCHEC).
	for tile in _route_tiles(route, 1000.0):
		var tx: int = tile.x
		var tz: int = tile.y
		var trees: PackedVector4Array = placer.place_tile(tx, tz, 1000.0, height_at, route, theme, [])
		trees = TreeRenderer.exclude_water(trees, OsmLayers.water_areas_in_rect(wd,
			Rect2(tx * 1000.0, tz * 1000.0, 1000.0, 1000.0)))
		kept += trees.size()
		for t in trees:
			if water.contains(t.x, t.z) and not islands.contains(t.x, t.z):
				bad.append([1.0, "x = %.0f, z = %.0f (tuile %d, %d)" % [t.x, t.z, tx, tz]])
	_check(bad.is_empty(), "%s : arbres hors de l'eau (%d gardés, %d dans l'eau)%s" % [
		tag, kept, bad.size(), "" if bad.is_empty() else " — " + _worst(bad)])
	_check_far_forest_water(tag, wd, route, theme, water, islands)


## Lot MR11 (9/12, Corniche d'Or : points sombres sur la mer au loin) : forêts lointaines en imposteurs posées comme
## le fait world_streamer.gd sur chaque tuile lointaine du monde (relief creusé sous la route, grands lacs d'EA2) ;
## aucun bouquet ne doit tomber dans une aire d'eau du monde (mer comprise), hors des îles.
func _check_far_forest_water(tag: String, wd: String, route, theme: Dictionary, water, islands) -> void:
	var forest = ForestImpostors.new()
	forest.water_areas = func(rect: Rect2) -> Array: return OsmLayers.water_areas_in_rect(wd, rect)   # comme world_streamer
	var bad := []
	var kept := 0
	var dir := DirAccess.open(wd.path_join("terrain/far"))
	if dir != null:
		for f in dir.get_files():
			if not (f.begins_with("tile_") and f.ends_with(".f32")):
				continue
			var parts := f.trim_prefix("tile_").trim_suffix(".f32").split("_")
			var tx := int(parts[0])
			var tz := int(parts[1])
			var heights := TerrainTiles.load_filled(wd, "far", tx, tz, route)
			if heights.is_empty():
				continue
			heights = TerrainTiles.carve_under_route(heights, "far", tx, tz, route)
			var data: Dictionary = forest.prepare_tile(tx, tz, heights, route, theme, FarWater.load_levels(wd, tx, tz))
			for cell in data.get("cells", {}).values():
				var buf: PackedFloat32Array = cell["buffer"]
				var n := ForestImpostors.FLOATS_PER_INSTANCE
				for k in range(buf.size() / n):
					var x := buf[k * n + 3]
					var z := buf[k * n + 11]
					kept += 1
					if water.contains(x, z) and not islands.contains(x, z):
						bad.append([1.0, "x = %.0f, z = %.0f (tuile lointaine %d, %d)" % [x, z, tx, tz]])
	forest.free()
	_check(bad.is_empty(), "%s : forêts lointaines hors de l'eau (%d bouquets, %d dans l'eau)%s" % [
		tag, kept, bad.size(), "" if bad.is_empty() else " — " + _worst(bad)])


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


## Pires points d'une liste [écart, texte], triée du pire au moins grave.
static func _worst(items: Array) -> String:
	items.sort_custom(func(a, b): return a[0] > b[0])
	var out := []
	for i in range(mini(items.size(), WORST_SHOWN)):
		out.append(items[i][1])
	return "; ".join(out)


func _run(wd: String, k: float, theme: Dictionary) -> void:
	var name := wd.get_file()
	var route = RouteDataScript.new()
	if not route.load_world_dir(wd):
		_check(false, "%s : parcours lisible" % name)
		return
	route.relief_k = k
	var tag := "%s (relief ×%.1f)" % [name, k]
	var raw := OsmStreamer.terrain_height_fn(wd, route)
	var height_at := func(x: float, z: float) -> float: return route.display_y(float(raw.call(x, z)))
	var ground_at := _ground_fn(wd, route)
	# Chaussée dessinée (Catmull-Rom tous les 2 m, amorces comprises), celle que voient les poseurs (lot CD1).
	var bounds := _route_bounds(route)
	var corridor := ROAD_HALF_M + maxf(TUFT_CLEAR_M, TREE_CLEAR_M) + 2.0
	var road := VegetationPlacer._road_buckets(route, bounds, corridor)
	var bridges := []
	for kk in range(RoadBuilder.chunk_count(route)):
		bridges.append_array(OsmLayers.route_bridges(wd, route, kk))
	_check_terrain(tag, route, ground_at, bridges, _tunnel_cut(wd, route))
	_check_roadside(tag, wd, route, ground_at, road)
	if k != 1.0:
		return   # placement du décor : mêmes x et z au relief de séance, seule la pente change (contrôlé à ×k)
	_check_tufts(tag, route, height_at, road)
	_check_details(tag, wd, route, height_at, road, theme)
	_check_trees(tag, route, height_at, road, theme, bounds)
	_check_trees_water(tag, wd, route, height_at, theme, bounds)


## Tuiles de `tile_m` mètres que touche la route, et leurs huit voisines (MR22).
static func _route_tiles(route, tile_m: float) -> Array:
	var tiles := {}
	for i in range(route.n):
		var cx := floori(route.x[i] / tile_m)
		var cz := floori(route.z[i] / tile_m)
		for dz in range(-1, 2):
			for dx in range(-1, 2):
				tiles[Vector2i(cx + dx, cz + dz)] = true
	return tiles.keys()


static func _route_bounds(route) -> Rect2:
	var r := Rect2(route.x[0], route.z[0], 0.0, 0.0)
	for i in range(route.n):
		r = r.expand(Vector2(route.x[i], route.z[i]))
	return r


## Distance à la chaussée dessinée (drawn_road.gd, lot CD1b : la même que celle des poseurs), INF au-delà de 25 m.
static func _axis_distance(road: Dictionary, x: float, z: float) -> float:
	var drawn = road.get("road")
	return INF if drawn == null else drawn.distance(x, z)


## Hauteur affichée du sol en (x, z), relief de la route compris, telle que world_streamer.gd la dessine :
## sans couche terrain, sol plat FLAT_GROUND_BELOW_M sous l'altitude la plus basse ; sinon tuile proche,
## sinon tuile lointaine (abaissée de FAR_DROP_M), sinon tuile plate à l'altitude de la route la plus proche
## de son centre.
static func _ground_fn(wd: String, route) -> Callable:
	var manifest: Variant = JSON.parse_string(FileAccess.get_file_as_string(wd.path_join("manifest.json")))
	var layers: Variant = manifest.get("layers", {}) if typeof(manifest) == TYPE_DICTIONARY else {}
	var terrain: Variant = layers.get("terrain", {}) if typeof(layers) == TYPE_DICTIONARY else {}
	if typeof(terrain) != TYPE_DICTIONARY or not bool(terrain.get("present", false)) \
			or (TerrainTiles.scan_index(wd, "near").is_empty() and TerrainTiles.scan_index(wd, "far").is_empty()):
		var min_alt := INF
		for a in route.alt_m:
			min_alt = minf(min_alt, a)
		var flat_y: float = route.display_y(min_alt) - WorldStreamer.FLAT_GROUND_BELOW_M
		return func(_x: float, _z: float) -> float: return flat_y
	var cache := {}
	return func(x: float, z: float) -> float:
		for level in ["near", "far"]:
			var t := TerrainTiles.tile_of(level, x, z)
			var key := "%s:%d:%d" % [level, t.x, t.y]
			if not cache.has(key):
				cache[key] = TerrainTiles.load_filled(wd, level, t.x, t.y, route)
			var h: PackedFloat32Array = cache[key]
			if not h.is_empty():
				return route.display_y(TerrainTiles.mesh_height_at(h, level, t.x, t.y, x, z)) \
					+ float(TerrainTiles.LEVELS[level]["y_offset"])
		var c := TerrainTiles.tile_origin("near", TerrainTiles.tile_of("near", x, z).x, TerrainTiles.tile_of("near", x, z).y) \
			+ Vector3(500.0, 0.0, 500.0)
		return route.display_y(TerrainTiles.nearest_route_alt(route, c.x, c.z))


## Sol affiché en travers de la chaussée : ni au-dessus de la route (route enfoncée), ni trop dessous sans que
## les talus touchent le sol (route qui lévite).
func _check_terrain(tag: String, route, ground_at: Callable, bridges: Array = [], cut := PackedFloat32Array()) -> void:
	var above := []
	var floating := []
	var worst_up := -INF
	var worst_down := INF
	var banks := 0
	var decks := 0   # coupes sur remblai portées par un pont
	var in_tunnel := 0   # points de la chaussée dans le volume où le terrain n'est pas dessiné
	var n := 0
	var foot_off := ROAD_HALF_M + RoadBuilder.SHOULDER_WIDTH_M + RoadBuilder.SKIRT_OUT_M
	var deep := 0   # coupes portées par un talus prolongé jusqu'au sol (road_builder.gd skirt_drop, 3 décembre 2026)
	var s := 0.0
	while s <= route.length_m:
		var smp: Dictionary = route.sample(s)
		var y: float = smp["y"]
		var h := deg_to_rad(float(smp["heading_deg"]))
		var right := Vector2(cos(h), sin(h))
		var low := INF
		var low_txt := ""
		var off := -ROAD_HALF_M
		while off <= ROAD_HALF_M + 1e-6:
			var x: float = smp["x"] + right.x * off
			var z: float = smp["z"] + right.y * off
			if not cut.is_empty() and TunnelMesh.cut_contains(cut, Vector3(x, y, z)):
				in_tunnel += 1   # terrain non dessiné ici, colline au-dessus du tube
				off += ACROSS_STEP_M
				continue
			var d: float = float(ground_at.call(x, z)) - y
			n += 1
			worst_up = maxf(worst_up, d)
			worst_down = minf(worst_down, d)
			if d > -TERRAIN_SINK_MIN_M:
				above.append([d, "s = %.0f m, x = %.1f, z = %.1f : +%.2f m" % [s, x, z, d]])
			if d < low:
				low = d
				low_txt = "s = %.0f m, x = %.1f, z = %.1f : %.2f m" % [s, x, z, d]
			off += ACROSS_STEP_M
		if low < -FLOAT_TOL_M and _on_deck(bridges, route, smp):
			decks += 1
		elif low < -FLOAT_TOL_M:
			banks += 1
			# talus de road_builder.gd : du bord du bas-côté jusqu'au sol au pied (skirt_drop, au plus SKIRT_DROP_MAX_M)
			var buried := true
			var edge_y: float = y - RoadBuilder.SHOULDER_DROP_M
			var longer := false
			for side in [-1.0, 1.0]:
				var fx: float = smp["x"] + right.x * foot_off * side
				var fz: float = smp["z"] + right.y * foot_off * side
				var g := float(ground_at.call(fx, fz))
				var drop := RoadBuilder.skirt_drop(edge_y, g)
				buried = buried and g >= edge_y - drop
				longer = longer or drop > RoadBuilder.SKIRT_DROP_M
			if longer:
				deep += 1
			if not buried:
				floating.append([-low, low_txt])
		s += SECTION_STEP_M
	_check(above.is_empty(), "%s : sol au moins %.0f cm sous la chaussée (%d points, au plus %+.2f m, %d trop haut ; %d en tunnel)%s" % [
		tag, TERRAIN_SINK_MIN_M * 100.0, n, worst_up, above.size(), in_tunnel, "" if above.is_empty() else " — " + _worst(above)])
	_check(floating.is_empty(), "%s : route posée sur le sol ou sur ses talus (sol au plus %.2f m sous la route ; %d coupes sur remblai de plus de %.1f m, %d sans appui ; %d sur un pont ; %d sur un talus prolongé)%s" % [
		tag, -worst_down, banks, FLOAT_TOL_M, floating.size(), decks, deep, "" if floating.is_empty() else " — " + _worst(floating)])


## Volume des tunnels où le terrain n'est pas dessiné (tunnel_cut.gd), tel qu'osm_streamer.gd le construit :
## couche `tunnels` de chaque tronçon (tuiles liées d'un monde vivant), hauteurs au relief affiché.
static func _tunnel_cut(wd: String, route) -> PackedFloat32Array:
	var cut := PackedFloat32Array()
	var manifest: Variant = JSON.parse_string(FileAccess.get_file_as_string(wd.path_join("manifest.json")))
	if typeof(manifest) != TYPE_DICTIONARY or not OsmLayers.layers_present(manifest).has("tunnels"):
		return cut
	for kk in range(RoadBuilder.chunk_count(route)):
		var res := OsmLayers.load_chunk(wd, "tunnels", kk, route)
		if not res.get("ok", false):
			continue
		var items: Array = res.get("items", [])
		if route.relief_k != 1.0:
			items = OsmStreamer.scale_bridges(items, route)
		cut.append_array(TunnelMesh.build(items)["cut"])
	return cut


## Coupe posée sur un pont : axe sur un tablier, à la hauteur de la route (même règle que les talus retirés de
## road_builder.gd).
static func _on_deck(bridges: Array, route, smp: Dictionary) -> bool:
	if bridges.is_empty():
		return false
	var a := BridgeMesh.deck_axis_alt(bridges, float(smp["x"]), float(smp["z"]))
	return not is_nan(a) and absf(float(route.display_y(a)) - float(smp["y"])) <= BridgeMesh.ON_DECK_Y_TOL_M


## Sol visible en (x, z) : sol affiché, ou chaussée, bas-côté et talus là où ils sont au-dessus. La coupe de
## road_builder.gd est tracée le long de la normale au cap : on cherche, tous les AXIS_SEARCH_STEP_M à moins de
## AXIS_SEARCH_M de l'abscisse `s` annoncée par l'objet (un spectateur est tiré à quelques mètres de sa place), la
## coupe qui passe par le point (écart le long du cap le plus petit), et on y lit la distance en travers et la
## hauteur de la route.
static func _visible_ground(ground_at: Callable, route, s: float, p: Vector3) -> float:
	var best := INF
	var d := INF
	var road_y := 0.0
	var t := maxf(0.0, s - AXIS_SEARCH_M)
	while t <= minf(route.length_m, s + AXIS_SEARCH_M):
		var a: Vector3 = route.sample_point(t)
		var h := deg_to_rad(route.sample_heading_deg(t))
		var v := Vector2(p.x - a.x, p.z - a.z)
		var along := absf(v.dot(Vector2(sin(h), -cos(h))))
		var across := absf(v.dot(Vector2(cos(h), sin(h))))
		if along < best and across < 20.0:
			best = along
			d = across
			road_y = a.y
		t += AXIS_SEARCH_STEP_M
	return maxf(float(ground_at.call(p.x, p.z)), RoadsideGround.road_surface_y(road_y, d, ROAD_HALF_M))


## Un objet : `feet` (monde), écarts au sol visible ; ajoute aux listes `air` et `buried` s'il est en défaut.
func _foot_check(what: String, s: float, feet: PackedVector3Array, foot_y: float, ground_at: Callable, road: Dictionary,
		route, air: Array, buried: Array, worst: Array) -> void:
	var up := -INF   # appui le plus en l'air
	var down := INF  # enfoncement de l'appui le moins enterré
	for f in feet:
		var gap := foot_y - _visible_ground(ground_at, route, s, f)
		up = maxf(up, gap)
		down = minf(down, -gap)
	worst[0] = maxf(worst[0], up)
	worst[1] = maxf(worst[1], down)
	var txt := "%s s = %.0f m (%.1f, %.1f)" % [what, s, feet[0].x, feet[0].z]
	if up > FOOT_AIR_TOL_M:
		air.append([up, "%s : %+.2f m en l'air" % [txt, up]])
	elif down > FOOT_BURIED_MAX_M:
		buried.append([down, "%s : enfoui de %.2f m" % [txt, down]])


func _check_roadside(tag: String, wd: String, route, ground_at: Callable, road: Dictionary) -> void:
	var air := []
	var buried := []
	var worst := [-INF, -INF]
	var n := 0
	var ground := RoadsideGround.ground_fn(wd, route)
	# Bornes, panneaux, torii, lanternes : posés par add_chunk comme en séance
	var props = RoadsideProps.new()
	props.road_width_m = RoadBuilder.ROAD_WIDTH_M
	props.ground_at = ground
	root.add_child(props)
	var items: Array = RoadsideModel.items(route, LivingDecor.climbs_of(route), [], {}, RoadBuilder.ROAD_WIDTH_M)
	var chunks := int(ceil(route.length_m / LivingDecor.CHUNK_M))
	for k in range(maxi(1, chunks)):
		props.add_chunk(route, k, RoadsideModel.for_chunk(items, k))
	for c in props.get_children():
		if not c.has_meta("label") and not c.name.begins_with("torii") and not c.name.begins_with("lantern"):
			continue   # glissières : maillage sur le bas-côté, en coordonnées du monde
		var prop := c as Node3D
		var feet := PackedVector3Array()
		for f in RoadsideProps.feet(prop):
			feet.append(prop.transform * f)
		_foot_check(str(prop.name), float(str(prop.name).split("_")[1]), feet, prop.transform.origin.y, ground_at,
			road, route, air, buried, worst)
		n += 1
	props.free()
	# Balises (sans bâtiment : pas de luminaire)
	for k in range(maxi(1, chunks)):
		for it in StreetLights.post_positions(route, k, [], RoadBuilder.ROAD_WIDTH_M, ground):
			var p: Vector3 = it["pos"]
			_foot_check("balise", float(it["s"]), PackedVector3Array([p]), p.y, ground_at, road, route, air, buried, worst)
			n += 1
	# Spectateurs de toutes les montées et passants
	var cm = CrowdModel.new()
	cm.configure(route, LivingDecor.climbs_of(route), {}, true, 0, RoadBuilder.ROAD_WIDTH_M, ground)
	for sp in cm.spectators:
		var p: Vector3 = sp["pos"]
		_foot_check("spectateur", float(sp["s"]), PackedVector3Array([p]), p.y, ground_at, road, route, air, buried, worst)
		n += 1
	var pm = PassersbyModel.new()
	pm.configure(route, [], {}, 0, RoadBuilder.ROAD_WIDTH_M, [], ground)
	for person in pm.people:
		var p: Vector3 = person["pos"]
		_foot_check("passant", float(person["s"]), PackedVector3Array([p]), p.y, ground_at, road, route, air, buried, worst)
		n += 1
	_check(air.is_empty() and buried.is_empty(),
		"%s : objets du bord de route posés sur le sol (%d objets, appui le plus haut %+.2f m, le plus enfoncé %.2f m ; %d en l'air, %d enfouis)%s" % [
		tag, n, worst[0], worst[1], air.size(), buried.size(), "" if air.is_empty() and buried.is_empty() else " — " + _worst(air + buried)])


func _check_tufts(tag: String, route, height_at: Callable, road: Dictionary) -> void:
	var g = GrassTufts.new()
	root.add_child(g)
	g.configure(int(QualityPresets.living("high")["grass_tufts"]), route, RoadBuilder.ROAD_WIDTH_M)
	g.height_at = height_at
	var per_chunk: int = g._per_chunk
	var bad := []
	var placed := 0
	var nearest := INF
	for chunk in range(0, int(ceil(route.length_m / GrassTufts.CHUNK_M)) + 1):
		var stations: PackedVector4Array = g.chunk_stations(chunk)
		for slot in range(per_chunk):
			var xf: Variant = g.tuft_transform(chunk, slot, stations)
			if xf == null:
				continue
			placed += 1
			var p: Vector3 = (xf as Transform3D).origin
			var edge := _axis_distance(road, p.x, p.z) - ROAD_HALF_M
			nearest = minf(nearest, edge)
			if edge < TUFT_CLEAR_M:
				bad.append([-edge, "tronçon %d, x = %.1f, z = %.1f : %.2f m du bord" % [chunk, p.x, p.z, edge]])
	g.queue_free()
	_check(placed > 0 and bad.is_empty(), "%s : touffes d'herbe hors de la chaussée (%d posées, la plus proche à %.2f m du bord, %d trop près)%s" % [
		tag, placed, nearest, bad.size(), "" if bad.is_empty() else " — " + _worst(bad)])


func _check_details(tag: String, wd: String, route, height_at: Callable, road: Dictionary, theme: Dictionary) -> void:
	var manifest: Variant = JSON.parse_string(FileAccess.get_file_as_string(wd.path_join("manifest.json")))
	var model = BiomeModel.new(theme, BiomeLayer.new(wd, manifest if typeof(manifest) == TYPE_DICTIONARY else {}))
	if not model.active():
		print("[--] %s : pas de couche biome, détails de sol non posés" % tag)
		return
	var living := QualityPresets.living("high")
	var gd = GroundDetails.new()
	root.add_child(gd)
	gd.configure(GroundDetails.budgets(living), route, model, RoadBuilder.ROAD_WIDTH_M)
	gd.height_at = height_at
	var bad := []
	var placed := 0
	for chunk in range(0, int(ceil(route.length_m / GroundDetails.CHUNK_M)) + 1):
		var stations: PackedVector4Array = gd.chunk_stations(chunk)
		for layer in gd._layers:
			for slot in range(int(layer["per_chunk"])):
				var d: Variant = gd.detail_at(layer["kind"], layer["shape"], chunk, slot, stations)
				if d == null:
					continue
				placed += 1
				var xf: Transform3D = d["xf"]
				var radius: float = GroundDetails.RADIUS_M[layer["kind"]] * xf.basis.get_scale().x
				var edge := _axis_distance(road, xf.origin.x, xf.origin.z) - ROAD_HALF_M - radius
				if edge < 0.0:
					bad.append([-edge, "%s, x = %.1f, z = %.1f : déborde de %.2f m" % [layer["kind"], xf.origin.x, xf.origin.z, -edge]])
	gd.queue_free()
	_check(bad.is_empty(), "%s : rochers, herbes hautes et termitières hors de la chaussée (%d posés, %d dessus)%s" % [
		tag, placed, bad.size(), "" if bad.is_empty() else " — " + _worst(bad)])


func _check_trees(tag: String, route, height_at: Callable, road: Dictionary, theme: Dictionary, _bounds: Rect2) -> void:
	var placer := VegetationPlacer.new()
	var tile_m := 1000.0
	var bad := []
	var placed := 0
	for tile in _route_tiles(route, tile_m):   # MR22 : seules les tuiles de la route ont des arbres à 25 m d'elle
		var trees: PackedVector4Array = placer.place_tile(tile.x, tile.y, tile_m, height_at, route, theme, [])
		for t in trees:
			var edge := _axis_distance(road, t.x, t.z) - ROAD_HALF_M
			if edge == INF:
				continue
			placed += 1
			if edge < TREE_CLEAR_M:
				bad.append([-edge, "x = %.1f, z = %.1f : %.2f m du bord" % [t.x, t.z, edge]])
	_check(bad.is_empty(), "%s : arbres hors de la chaussée (%d près de la route, %d trop près)%s" % [
		tag, placed, bad.size(), "" if bad.is_empty() else " — " + _worst(bad)])
