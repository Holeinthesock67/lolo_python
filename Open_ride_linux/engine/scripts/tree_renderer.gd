extends Node3D

## Gestionnaire et affichage de la végétation par tuiles (Lot E3 §4.3, Lot E4 §4.3, SRS §8).
## Pas de class_name (charger par preload).
##
## Découpe chaque tuile proche de 1 000 m en 16 cases de 250 m × 250 m.
## Chaque case avec arbres possède deux MultiMeshInstance3D :
## - LOD 0 (0 à 450 m) : modèle polygonal bas (tronc + cônes, <= 120 triangles), ombres actives.
## - LOD 1 (450 à 1 500 m) : quadrilatères croisés (4 triangles), sans ombre.
## Le budget global d'instances (QualityPresets.tree_budget) est respecté en mettant de côté les cases
## les plus éloignées en cas de dépassement : nœuds cachés, tampons gardés, et la case revient dès qu'elle
## repasse parmi les plus proches (revue E7-03 : une case retirée ne revenait jamais tant que sa tuile restait
## chargée, d'où des clairières carrées de 250 m atteintes ensuite par le cycliste).
## Vent (Lot P5) : quand `QualityPresets.living(preset).tree_sway` est vrai, les deux LOD utilisent le
## shader `tree_sway.gdshader` ; sinon les StandardMaterial3D d'origine (rendu inchangé).
## `apply_wind(eval)` met à jour une fois par image les paramètres globaux du vent du shader.
## Biomes (lot U7) : avec `biome_model` actif (couche biome ou forçage), la densité et la limite des
## arbres suivent les biomes de la tuile et chaque arbre reçoit une espèce (tree_species.gd) ; une case
## a alors une paire de MultiMeshInstance3D par espèce présente (`parts`). Sans biome : rendu inchangé.
## Plantes basses (lot « herbe au loin », `TreeSpecies.lod0_m`, rangs de vigne à 200 m) : passage au modèle
## lointain arbre par arbre dans le shader de balancement, ombre portée coupée au même endroit (`lod_ranges`).

const VegetationPlacer := preload("res://scripts/vegetation_placer.gd")
const TerrainTiles := preload("res://scripts/terrain_tiles.gd")
const QualityPresets := preload("res://scripts/quality_presets.gd")
const ViewCulling := preload("res://scripts/view_culling.gd")
const TreeSwayShader := preload("res://shaders/tree_sway.gdshader")
const TreeSpecies := preload("res://scripts/tree_species.gd")
const RenderDiag := preload("res://scripts/render_diag.gd")
const ExclusionZones := preload("res://scripts/exclusion_zones.gd")
const LOD1_SWAY_FACTOR := 0.6   # amplitude réduite des panneaux croisés du LOD 1

const CELL_SIZE_M := 250.0
const CELLS_PER_TILE := 4   # 4 x 4 = 16 cases par tuile de 1000 m
## Bascule LOD 0 → LOD 1 éloignée de 300 à 450 m (demande user 01/11 : simplification trop proche).
const LOD0_MAX_DIST_M := 450.0
const LOD1_MAX_DIST_M := 1500.0
## Espèces à passage propre (`TreeSpecies.lod0_m`, rangs de vigne) : fondu en taille du passage (m) et rayon
## d'une case vue de son centre (demi-diagonale et marge), pour les plages de visibilité des deux modèles.
const SPECIES_LOD_BLEND_M := 6.0
const CELL_RADIUS_M := CELL_SIZE_M * 0.7072 + 10.0
## Ombre portée des arbres proches limitée (lot « cultures et forêt », 6-7 novembre) : avec `shadow_end_m` > 0
## (essai `ombres_arbres_m=M`), le modèle proche ne projette plus d'ombre ; un MultiMesh « ombre seule » par espèce
## porte les seuls arbres des carrés de SHADOW_BUCKET_M dont un point est à moins de M de la caméra, reconstruit
## quand la caméra a bougé de SHADOW_UPDATE_STEP_M (tranches du tampon des cases, mises bout à bout), et le shader
## replie l'ombre au-delà de M. Le banc du 7 novembre a montré qu'un réglage par case de 250 m laissait presque
## tous les sommets dans la passe d'ombre (gain 0,3 ms au lieu de 1,3 à 2,1).
## Limite par défaut (7 novembre, banc r732c/d : forêt −1,1 ms en medium, −1,7 à −1,9 ms en high, aspect validé
## par le propriétaire le 7 novembre) ; l'essai `ombres_arbres_m=0` rend l'ombre de tous les arbres proches.
const TREE_SHADOW_M := 100.0
const SHADOW_UPDATE_STEP_M := 10.0
const SHADOW_BUCKET_M := 25.0
const BUF_STRIDE := 16   # flottants par arbre du tampon MultiMesh.buffer : transformation 3×4 et couleur
const SHADOW_STRIDE := BUF_STRIDE
## Lot S1 : distance ajoutée au rang d'une case hors du champ, pour qu'elle passe avant toute case visible.
const OUT_OF_VIEW_RANK_M := 1.0e6
## Revue E7-03 : avec des cases mises de côté, le budget est revu quand la caméra a bougé de BUDGET_STEP_M
## (ou quand une tuile entre ou sort), pas à chaque image.
const BUDGET_STEP_M := 25.0
## Distance minimale entre un tronc et le mur d'un bâtiment OSM (houppier compris).
const BUILDING_CLEARANCE_M := 3.0

# Constantes de région pour le semis hors polygones OSM (Lot E4 §4.3)
const REGION_OSM_COVERAGE_FACTOR := 0.8
const REGION_OSM_THRESHOLD := 0.4
const REGION_BUILDINGS_THRESHOLD := 0.1
const REGION_TREELINE_MARGIN_M := 300.0

var placer := VegetationPlacer.new()
var _lod0_mesh: ArrayMesh
var _lod1_mesh: ArrayMesh
var _lod0_material: Material
var _lod1_material: Material
var _tree_sway := false
## Modèle de biome (biome_model.gd) ; null ou inactif : végétation d'avant la série U.
var biome_model = null
## (x, z) -> vrai près de l'eau (oasis des déserts) ; invalide : aucun palmier au désert.
var near_water := Callable()
## Maillages et matériaux par espèce, construits à la première rencontre : { index: {lod0, lod1, m0, m1} }.
var _species := {}
## Hiver (lot P18, `set_winter`) : feuillus de TreeSpecies.WINTER_BRANCHES dessinés avec leur charpente de branches.
var winter := false

## { tile_key: { cell_idx: { lod0: MultiMeshInstance3D, lod1: MultiMeshInstance3D, count: int, center: Vector3 } } }
var _tiles: Dictionary = {}
var _active_tree_count := 0
var _budget := 20000
## Arbres des cases mises de côté par le budget (cachées, tampons gardés : `parked` dans la case).
var _parked_tree_count := 0
var _budget_cam := Vector3(INF, INF, INF)
var _budget_dirty := true
## Limite de l'ombre portée des arbres proches (m, 0 : sans borne) ; dernière position de la caméra traitée.
var shadow_end_m := 0.0
var _shadow_cam := Vector3(INF, INF, INF)
## MultiMeshInstance3D « ombre seule » par espèce (shadow_end_m > 0).
var _shadow_mmis := {}
## Temps des étapes du dernier `prepare_tile`, en ms (lot O1) : placement (détail de
## `placer.last_profile`), semis hors zones OSM, bâtiments, répartition en cases.
var last_profile := {}


func _init() -> void:
	shadow_end_m = maxf(0.0, RenderDiag.number("ombres_arbres_m", TREE_SHADOW_M))   # essai de coût (render_diag.gd)
	_init_materials()
	_lod0_mesh = build_lod0_mesh()
	_lod1_mesh = build_lod1_mesh()


func _init_materials() -> void:
	if _tree_sway:
		_lod0_material = sway_material(false)
		_lod1_material = sway_material(true, true)
		(_lod0_material as ShaderMaterial).set_shader_parameter("shadow_end_m", shadow_end_m)
		return
	_lod0_material = StandardMaterial3D.new()
	_lod0_material.vertex_color_use_as_albedo = true
	_lod0_material.vertex_color_is_srgb = true   # couleurs de sommet sRGB (couleur_srgb.gdshaderinc)
	_lod0_material.roughness = 0.85

	_lod1_material = StandardMaterial3D.new()
	_lod1_material.vertex_color_use_as_albedo = true
	_lod1_material.vertex_color_is_srgb = true   # couleurs de sommet sRGB (couleur_srgb.gdshaderinc)
	_lod1_material.cull_mode = BaseMaterial3D.CULL_DISABLED
	_lod1_material.roughness = 0.85


func set_preset(preset_name: String, living_enabled: bool = true) -> void:
	_budget = QualityPresets.tree_budget(preset_name)
	_budget_dirty = true
	var sway: bool = QualityPresets.living(preset_name, living_enabled)["tree_sway"]
	if sway != _tree_sway:
		_tree_sway = sway
		_init_materials()
		_species.clear()
		for tile_cells in _tiles.values():
			for cell_info in tile_cells.values():
				for part in cell_info["parts"]:
					var look := _look(int(part["species"]))
					var ranges := lod_ranges(int(part["species"]), look["m0"] is ShaderMaterial)
					(part["lod0"] as MultiMeshInstance3D).material_override = look["m0"]
					(part["lod1"] as MultiMeshInstance3D).material_override = look["m1"]
					(part["lod0"] as MultiMeshInstance3D).visibility_range_end = ranges.x
					(part["lod1"] as MultiMeshInstance3D).visibility_range_begin = ranges.y
		for species in _shadow_mmis:
			(_shadow_mmis[species] as MultiMeshInstance3D).material_override = _look(int(species))["m0"]


## Maillage proche d'une espèce selon la saison : charpente de branches l'hiver (lot P18).
func _lod0_of(look: Dictionary) -> Mesh:
	return look.get("lod0_bare", look["lod0"]) if winter else look["lod0"]


## Saisons (lot P18) : vrai dès qu'une part des feuillus est dénudée (`season_model.params` `bare` > 0) ; les
## maillages proches des feuillus de TreeSpecies.WINTER_BRANCHES prennent leur charpente, sans rien reconstruire.
func set_winter(on: bool) -> void:
	if on == winter:
		return
	winter = on
	for tile_cells in _tiles.values():
		for cell_info in tile_cells.values():
			for part in cell_info["parts"]:
				var mmi := part["lod0"] as MultiMeshInstance3D
				if mmi != null and mmi.multimesh != null:
					mmi.multimesh.mesh = _lod0_of(_look(int(part["species"])))
	for species in _shadow_mmis:   # arbres « ombre seule » : même maillage que les arbres affichés
		(_shadow_mmis[species] as MultiMeshInstance3D).multimesh.mesh = _lod0_of(_look(int(species)))


func is_tree_sway() -> bool:
	return _tree_sway


## Shader des panneaux croisés (copie cull_disabled de tree_sway.gdshader), un seul pour tous les
## matériaux : un Shader par matériau ferait compiler autant de fois les mêmes pipelines (lot Y8 étape 2).
static var _lod1_shader: Shader


## Matériau de balancement (Lot P5) ; `lod1` : panneaux croisés vus des deux côtés, amplitude réduite.
## `far` : arbres lointains (LOD 1 des arbres, pas l'herbe) : sans vent, invisible à cette distance (6 novembre).
static func sway_material(lod1: bool, far: bool = false) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	if lod1:
		if _lod1_shader == null:
			_lod1_shader = Shader.new()
			_lod1_shader.code = TreeSwayShader.code.replace("render_mode cull_back,", "render_mode cull_disabled,")
		mat.shader = _lod1_shader
		mat.set_shader_parameter("sway_amplitude_m", 0.0 if far else 0.45 * LOD1_SWAY_FACTOR)
	else:
		mat.shader = TreeSwayShader
	return mat


## Maillages et matériaux d'une espèce (GENERIC : arbre d'avant la série U).
func _look(index: int) -> Dictionary:
	if index == TreeSpecies.GENERIC:
		return {"lod0": _lod0_mesh, "lod1": _lod1_mesh, "m0": _lod0_material, "m1": _lod1_material}
	if not _species.has(index):
		var built := TreeSpecies.build(TreeSpecies.kind_of(index))
		var m0: Material = _lod0_material
		var m1: Material = _lod1_material
		if _tree_sway:
			m0 = sway_material(false)
			m1 = sway_material(true, true)
			for m in [m0, m1]:
				(m as ShaderMaterial).set_shader_parameter("sway_height_m", float(built["height"]))
				var sway := TreeSpecies.sway_factor(TreeSpecies.kind_of(index))
				if sway != 1.0:   # laminaires couchées par le courant, coraux immobiles (lot SM1)
					# (get_shader_parameter rend null pour un paramètre resté à sa valeur par défaut, 0,45 m)
					var base: Variant = (m as ShaderMaterial).get_shader_parameter("sway_amplitude_m")
					(m as ShaderMaterial).set_shader_parameter("sway_amplitude_m", (float(base) if base != null else 0.45) * sway)
				(m as ShaderMaterial).set_shader_parameter("lod_blend_m", SPECIES_LOD_BLEND_M)
				# Saisons (lot P18) : feuillage d'automne et arbres dénudés l'hiver pour les espèces caduques
				(m as ShaderMaterial).set_shader_parameter("deciduous", TreeSpecies.is_deciduous(TreeSpecies.kind_of(index)))
			# De loin (panneaux croisés), un feuillu nu garde une couronne de rameaux gris-brun au lieu de disparaître
			(m1 as ShaderMaterial).set_shader_parameter("bare_as_twigs", true)
			(m0 as ShaderMaterial).set_shader_parameter("shadow_end_m", shadow_end_m)
			var switch_m := TreeSpecies.lod0_m(TreeSpecies.kind_of(index))
			if switch_m > 0.0:
				# Passage touffe par touffe (tree_sway.gdshader) : modèle proche jusqu'à switch_m, lointain au-delà.
				(m0 as ShaderMaterial).set_shader_parameter("lod_end_m", switch_m)
				(m1 as ShaderMaterial).set_shader_parameter("lod_begin_m", switch_m)
		_species[index] = {"lod0": built["lod0"], "lod1": built["lod1"], "m0": m0, "m1": m1,
			"lod0_bare": built.get("lod0_bare", built["lod0"]) if _tree_sway else built["lod0"]}
	return _species[index]


## Met à jour en un appel par image le vent de tous les arbres et touffes (sortie de wind_model.evaluate).
## Les quatre paramètres globaux (`wind_dir`, `wind_strength`, `wind_gust`, `wind_phase`) sont déclarés
## dans `project.godot` ([shader_globals]).
static func apply_wind(wind_eval: Dictionary) -> void:
	RenderingServer.global_shader_parameter_set("wind_dir", wind_eval.get("dir", Vector3.ZERO))
	RenderingServer.global_shader_parameter_set("wind_strength", float(wind_eval.get("strength", 0.0)))
	RenderingServer.global_shader_parameter_set("wind_gust", float(wind_eval.get("gust", 0.0)))
	RenderingServer.global_shader_parameter_set("wind_phase", float(wind_eval.get("phase", 0.0)))


func get_active_tree_count() -> int:
	return _active_tree_count


## Arbres des cases mises de côté par le budget (cachées, prêtes à revenir).
func get_parked_tree_count() -> int:
	return _parked_tree_count


## Génère les données de placement des arbres d'une tuile (exécutable en thread secondaire).
## `heights` : hauteurs réelles (pente, limite des arbres et biomes jugés sur le vrai relief) ; les arbres gardés sont
## posés à la hauteur affichée de la route (`route.display_y`, relief exagéré des lots Q2 et Y15).
## `waters` : aires d'eau OSM de la tuile (couche `water`, `outer` et `holes`, mer comprise) : aucun arbre dedans,
## les îles (trous) gardent les leurs (revue E7-05).
## Renvoie un dictionnaire avec la clé de tuile et les listes d'arbres par case [0..15].
func prepare_tile(tile_x: int, tile_z: int, heights: PackedFloat32Array, route, theme: Dictionary,
		density_factor: float, areas: Array = [], buildings: Array = [], waters: Array = []) -> Dictionary:
	var t_start := Time.get_ticks_usec()
	# Seule la section `vegetation` change : copie superficielle du thème, copie de cette section.
	var tile_theme := theme.duplicate()
	var veg = tile_theme.get("vegetation", {})
	veg = veg.duplicate(true) if typeof(veg) == TYPE_DICTIONARY else {}
	var base_dens = veg.get("max_density_per_ha", VegetationPlacer.DEFAULT_MAX_DENSITY)
	veg["max_density_per_ha"] = float(base_dens) * clampf(density_factor, 0.0, 1.0)
	var biomes_on: bool = biome_model != null and biome_model.active()
	if biomes_on:
		# Placement à la densité du biome le plus dense de la tuile, puis éclaircie par biome (assign_species).
		var dens := 0.0
		var treeline := -INF
		# Paysage de la tuile (lot U25) : la densité suit le bloc du biome dans ce paysage.
		var variant = biome_model.variant_at((tile_x + 0.5) * 1000.0, (tile_z + 0.5) * 1000.0)
		for b in biome_model.top_biomes(tile_x, tile_z, 4).keys():
			var bv: Dictionary = biome_model.params(b, "", 0.0, variant)["vegetation"]
			dens = maxf(dens, float(bv["max_density_per_ha"]))
			treeline = maxf(treeline, 1.0e6 if bv["treeline_m"] == null else float(bv["treeline_m"]))
		veg["max_density_per_ha"] = dens * clampf(density_factor, 0.0, 1.0)
		veg["treeline_m"] = treeline
	tile_theme["vegetation"] = veg

	var height_fn: Callable
	if heights.is_empty():
		var flat_alt := 0.0
		if route != null and route.n > 0:
			flat_alt = route.alt_m[0]
		height_fn = func(_x: float, _z: float) -> float: return flat_alt
	else:
		var h0 := heights[0]
		# Optimisation terrain plat (évite interpolation bilinéaire inutile pour sol uniforme)
		if heights[heights.size() - 1] == h0 and heights[heights.size() / 2] == h0 and heights[101] == h0 and heights[1020] == h0:
			height_fn = func(_x: float, _z: float) -> float: return h0
		else:
			var origin_x := float(tile_x * 1000)
			var origin_z := float(tile_z * 1000)
			height_fn = func(x: float, z: float) -> float:
				var fi := clampf((x - origin_x) / 10.0, 0.0, 100.0)
				var fj := clampf((z - origin_z) / 10.0, 0.0, 100.0)
				var i := mini(int(fi), 99)
				var j := mini(int(fj), 99)
				var u := fi - i
				var v := fj - j
				var a := heights[j * 101 + i]
				var b := heights[j * 101 + i + 1]
				var c := heights[(j + 1) * 101 + i]
				var d := heights[(j + 1) * 101 + i + 1]
				if u + v <= 1.0:
					return a + u * (b - a) + v * (c - a)
				return d + (1.0 - u) * (c - d) + (1.0 - v) * (b - d)

	# 1. Placement selon zones OSM ou bruit de base (Lots E3 & E4)
	var t_place := Time.get_ticks_usec()
	var trees: PackedVector4Array = placer.place_tile(tile_x, tile_z, 1000.0, height_fn, route, tile_theme, areas)
	var place_profile: Dictionary = placer.last_profile

	# 2. Si des zones OSM existent, semer également au hasard hors des zones (Lot E4 §4.3)
	var t_region := Time.get_ticks_usec()
	if not areas.is_empty():
		var noise_trees: PackedVector4Array = placer.place_tile(tile_x, tile_z, 1000.0, height_fn, route, tile_theme, [])
		var treeline: float = float(veg.get("treeline_m", VegetationPlacer.DEFAULT_TREELINE_M))
		# Anneaux extérieurs des zones convertis une fois par tuile, avec leur boîte englobante
		# (un point hors de la boîte est hors de l'anneau).
		var rings: Array[PackedVector2Array] = []
		var boxes := PackedFloat64Array()   # (x min, z min, x max, z max) par anneau
		for area in areas:
			if typeof(area) == TYPE_DICTIONARY:
				var outer = area.get("outer", [])
				if typeof(outer) == TYPE_ARRAY and outer.size() >= 3:
					var ring := VegetationPlacer._packed_ring(outer)
					var lo := Vector2(INF, INF)
					var hi := Vector2(-INF, -INF)
					for q in ring:
						lo = lo.min(q)
						hi = hi.max(q)
					rings.append(ring)
					boxes.append_array([lo.x, lo.y, hi.x, hi.y])
		for tree in noise_trees:
			var px := tree.x
			var pz := tree.z
			var y := tree.y
			# Vérifier que l'arbre n'est pas dans une zone OSM
			var inside_osm := false
			for r in range(rings.size()):
				if px < boxes[4 * r] or pz < boxes[4 * r + 1] or px > boxes[4 * r + 2] or pz > boxes[4 * r + 3]:
					continue
				if VegetationPlacer._in_ring(px, pz, rings[r]):
					inside_osm = true
					break
			if inside_osm:
				continue
			# Facteur d'altitude : s'éclaircit sous la limite des arbres
			var alt_factor := smoothstep(treeline, treeline - REGION_TREELINE_MARGIN_M, y)
			var p_region := alt_factor
			var draw := float((VegetationPlacer.hash3(0x7EE5, int(px), int(pz)) & 0xFFFF)) / 65536.0
			if draw < p_region:
				trees.append(tree)

	# 3. Aucun arbre dans un bâtiment OSM ni à moins de BUILDING_CLEARANCE_M de ses murs
	#    (défaut vu au banc simulé le 25 octobre : sapins plantés dans les maisons des villages).
	var t_buildings := Time.get_ticks_usec()
	if not buildings.is_empty():
		trees = exclude_buildings(trees, buildings)
	if not waters.is_empty():
		trees = exclude_water(trees, waters)
	var tree_species := PackedByteArray()
	if biomes_on:
		var assigned := VegetationPlacer.assign_species(trees, biome_model, float(veg["max_density_per_ha"]) / maxf(clampf(density_factor, 0.0, 1.0), 1e-6), near_water)
		trees = assigned["trees"]
		tree_species = assigned["species"]
	if route != null and route.relief_k != 1.0:
		for k in range(trees.size()):
			var tr := trees[k]
			trees[k] = Vector4(tr.x, route.display_y(tr.y), tr.z, tr.w)
	var t_cells := Time.get_ticks_usec()

	# Répartition des arbres dans les 16 cases de 250 m x 250 m
	var tile_origin_x := float(tile_x * 1000)
	var tile_origin_z := float(tile_z * 1000)
	var cells: Array[PackedVector4Array] = []
	var cell_species: Array[PackedByteArray] = []
	for i in range(16):
		cells.append(PackedVector4Array())
		cell_species.append(PackedByteArray())

	for k in range(trees.size()):
		var tree := trees[k]
		var cx := clampi(int(floor((tree.x - tile_origin_x) / CELL_SIZE_M)), 0, CELLS_PER_TILE - 1)
		var cz := clampi(int(floor((tree.z - tile_origin_z) / CELL_SIZE_M)), 0, CELLS_PER_TILE - 1)
		var cell_idx := cz * CELLS_PER_TILE + cx
		cells[cell_idx].append(tree)
		cell_species[cell_idx].append(tree_species[k] if biomes_on else TreeSpecies.GENERIC)

	var t_end := Time.get_ticks_usec()
	last_profile = {
		"total_ms": (t_end - t_start) / 1000.0,
		"placement_ms": (t_region - t_place) / 1000.0,
		"placement": place_profile,
		"hors_zones_ms": (t_buildings - t_region) / 1000.0,
		"batiments_ms": (t_cells - t_buildings) / 1000.0,
		"cases_ms": (t_end - t_cells) / 1000.0,
		"arbres": trees.size(),
	}
	# Tampons des MultiMesh calculés ici, hors du fil principal (à-coups de 100 à 157 ms à l'entrée d'une tuile
	# proche, sonde rW17g du 15/11) : add_tile ne fait plus que créer les nœuds et copier les tampons.
	var t_buffers := Time.get_ticks_usec()
	var built := build_cells(tile_x, tile_z, cells, cell_species,
		shadow_end_m > 0.0 and not RenderDiag.has("sans_ombres_arbres"))
	last_profile["tampons_ms"] = (Time.get_ticks_usec() - t_buffers) / 1000.0
	last_profile["total_ms"] = (Time.get_ticks_usec() - t_start) / 1000.0
	return {
		"tile_x": tile_x,
		"tile_z": tile_z,
		"tile_key": Vector2i(tile_x, tile_z),
		"cells": cells,
		"species": cell_species,
		"built": built,
		"tile_origin": Vector3(tile_origin_x, 0.0, tile_origin_z),
	}


## Cases d'une tuile prêtes à instancier (exécutable en thread secondaire) : une entrée par case non vide,
## {cell_idx, center, count, parts}, chaque partie (une par espèce, dans l'ordre des numéros d'espèce) portant
## `buf`, le tampon de MultiMesh.buffer (BUF_STRIDE flottants par arbre : transformation 3×4 puis couleur),
## et, avec `with_shadow_buckets`, les carrés d'ombre de add_to_bucket.
static func build_cells(tile_x: int, tile_z: int, cells: Array, species_data: Array, with_shadow_buckets: bool) -> Array:
	var out := []
	for cell_idx in range(cells.size()):
		var tree_list: PackedVector4Array = cells[cell_idx]
		if tree_list.is_empty():
			continue
		var cx := cell_idx % CELLS_PER_TILE
		var cz := cell_idx / CELLS_PER_TILE
		var sum_y := 0.0
		for t in tree_list:
			sum_y += t.y
		var center := Vector3((tile_x * 1000.0) + (cx + 0.5) * CELL_SIZE_M, sum_y / float(tree_list.size()),
			(tile_z * 1000.0) + (cz + 0.5) * CELL_SIZE_M)
		# Arbres de la case groupés par espèce (une seule espèce, GENERIC, sans biome).
		var groups := {}
		var sp: PackedByteArray = species_data[cell_idx] if cell_idx < species_data.size() else PackedByteArray()
		for i in range(tree_list.size()):
			var key := int(sp[i]) if i < sp.size() else TreeSpecies.GENERIC
			if not groups.has(key):
				groups[key] = []   # Array (référence) : un tableau compact serait copié par groups[key]
			(groups[key] as Array).append(tree_list[i])
		var keys := groups.keys()
		keys.sort()
		var parts := []
		for key in keys:
			parts.append(build_part(int(key), PackedVector4Array(groups[key]), with_shadow_buckets))
		out.append({"cell_idx": cell_idx, "center": center, "count": tree_list.size(), "parts": parts})
	return out


## Tampon d'une espèce dans une case (exécutable en thread secondaire) : rotation, échelle et teinte de chaque
## arbre tirées de sa position, rangs de vigne alignés par case de 250 m.
static func build_part(species: int, tree_list: PackedVector4Array, with_shadow_buckets: bool) -> Dictionary:
	var count := tree_list.size()
	var vine := species == TreeSpecies.index_of("vine_row")
	var palette := TreeSpecies.palette(TreeSpecies.kind_of(species))
	var buf := PackedFloat32Array()
	buf.resize(count * BUF_STRIDE)
	var buckets := {}
	for i in range(count):
		var t := tree_list[i]
		var px := t.x
		var py := t.y
		var pz := t.z
		var scale_f := t.w
		var h_rot := VegetationPlacer.hash3(0x5EED, int(px), int(pz))
		var angle := float(h_rot & 0xFFFF) / 65536.0 * TAU
		if vine:
			# Rangs de vigne parallèles dans toute la case (orientation tirée par case de 250 m).
			angle = float(VegetationPlacer.hash3(0x7111, int(floor(px / CELL_SIZE_M)), int(floor(pz / CELL_SIZE_M))) & 0x3) * 0.25 * PI
			scale_f = 1.0
		var b := Basis(Vector3.UP, angle).scaled(Vector3.ONE * scale_f)
		var h_col := VegetationPlacer.hash3(0xCAFE, int(px), int(pz))
		var tint := (float(h_col & 0xFF) / 255.0 - 0.5) * 0.16
		var col := Color(1.0 + tint, 1.0 + tint, 1.0 + tint, 1.0)
		if not palette.is_empty():   # coraux et gorgones (lot SM1) : une couleur de la palette par arbre
			col = (palette[(h_col >> 8) % palette.size()] as Color) * (1.0 + tint)
			col.a = 1.0
		var o := i * BUF_STRIDE
		buf[o] = b.x.x; buf[o + 1] = b.y.x; buf[o + 2] = b.z.x; buf[o + 3] = px
		buf[o + 4] = b.x.y; buf[o + 5] = b.y.y; buf[o + 6] = b.z.y; buf[o + 7] = py
		buf[o + 8] = b.x.z; buf[o + 9] = b.y.z; buf[o + 10] = b.z.z; buf[o + 11] = pz
		buf[o + 12] = col.r; buf[o + 13] = col.g; buf[o + 14] = col.b; buf[o + 15] = col.a
		if with_shadow_buckets:
			add_to_bucket(buckets, Transform3D(b, Vector3(px, py, pz)), col)
	var part := {"species": species, "count": count, "buf": buf}
	if with_shadow_buckets:
		part["buckets"] = buckets
	return part


## Retire les arbres situés dans l'emprise d'un bâtiment (anneau `outer`) ou à moins de
## BUILDING_CLEARANCE_M de ses murs. Exécutable en thread secondaire.
static func exclude_buildings(trees: PackedVector4Array, buildings: Array) -> PackedVector4Array:
	var rings: Array[PackedVector2Array] = []
	var boxes: Array[Rect2] = []
	for b in buildings:
		if typeof(b) != TYPE_DICTIONARY:
			continue
		var outer = b.get("outer", [])
		if typeof(outer) != TYPE_ARRAY or outer.size() < 3:
			continue
		rings.append(VegetationPlacer._packed_ring(outer))
		boxes.append(VegetationPlacer._ring_bounds(outer).grow(BUILDING_CLEARANCE_M))
	if rings.is_empty():
		return trees
	var out := PackedVector4Array()
	for tree in trees:
		var p := Vector2(tree.x, tree.z)
		var blocked := false
		for i in range(rings.size()):
			if not boxes[i].has_point(p):
				continue
			if VegetationPlacer._in_ring(p.x, p.y, rings[i]) or _ring_distance(p, rings[i]) < BUILDING_CLEARANCE_M:
				blocked = true
				break
		if not blocked:
			out.append(tree)
	return out


## Retire les arbres posés dans un plan d'eau (anneau `outer` d'une aire de la couche `water` : lac, étang,
## réservoir, rivière en surface, mer), sauf sur ses îles (anneaux `holes`). Revue E7-05 : ni le placeur ni le
## semis hors zones ne connaissaient l'eau, des arbres sortaient de la surface des lacs. Zones indexées
## (exclusion_zones.gd) : coût par arbre indépendant de la taille des contours (côtes de la mer). Exécutable en
## thread secondaire.
static func exclude_water(trees: PackedVector4Array, waters: Array) -> PackedVector4Array:
	var outers := []
	var holes := []
	for w in waters:
		if typeof(w) != TYPE_DICTIONARY or typeof(w.get("outer", null)) != TYPE_ARRAY:
			continue
		var ring := VegetationPlacer._packed_ring(w["outer"])
		if ring.size() < 3:
			continue
		outers.append(ring)
		var hs = w.get("holes", [])
		if typeof(hs) == TYPE_ARRAY:
			for h in hs:
				if typeof(h) == TYPE_ARRAY and (h as Array).size() >= 3:
					holes.append(VegetationPlacer._packed_ring(h))
	if outers.is_empty():
		return trees
	var water := ExclusionZones.new(outers)
	var islands := ExclusionZones.new(holes)
	var out := PackedVector4Array()
	for tree in trees:
		if water.contains(tree.x, tree.z) and not islands.contains(tree.x, tree.z):
			continue
		out.append(tree)
	return out


static func _ring_distance(p: Vector2, ring: PackedVector2Array) -> float:
	var best := INF
	var n := ring.size()
	for i in range(n):
		var q := Geometry2D.get_closest_point_to_segment(p, ring[i], ring[(i + 1) % n])
		best = minf(best, p.distance_to(q))
	return best


## Instancie les MultiMesh d'une tuile préparée (fil principal) : nœuds créés et tampons de build_cells copiés
## d'un bloc, sans calcul par arbre.
func add_tile(data: Dictionary) -> void:
	var tile_key: Vector2i = data["tile_key"]
	if _tiles.has(tile_key):
		remove_tile(tile_key)
	var tile_cells := {}
	for cell in data["built"]:
		var parts := []
		for p in cell["parts"]:
			parts.append(_make_part(p))
		tile_cells[int(cell["cell_idx"])] = {"parts": parts, "count": int(cell["count"]), "center": cell["center"]}
		_shadow_cam = Vector3(INF, INF, INF)   # nouvelle case : ombres à recalculer au prochain update_shadows
		_active_tree_count += int(cell["count"])
	_tiles[tile_key] = tile_cells
	_budget_dirty = true


## Paire de MultiMeshInstance3D (LOD 0 et LOD 1) d'une partie de build_part (une espèce dans une case).
func _make_part(p: Dictionary) -> Dictionary:
	var species := int(p["species"])
	var count := int(p["count"])
	var buf: PackedFloat32Array = p["buf"]
	var look := _look(species)
	var mm0 := MultiMesh.new()
	mm0.transform_format = MultiMesh.TRANSFORM_3D
	mm0.use_colors = true
	mm0.mesh = _lod0_of(look)
	mm0.instance_count = count
	mm0.buffer = buf
	var mm1 := MultiMesh.new()
	mm1.transform_format = MultiMesh.TRANSFORM_3D
	mm1.use_colors = true
	mm1.mesh = look["lod1"]
	mm1.instance_count = count
	mm1.buffer = buf

	var mmi0 := MultiMeshInstance3D.new()
	mmi0.multimesh = mm0
	mmi0.material_override = look["m0"]
	# Essais de coût (OPENRIDE_RENDER_DIAG, render_diag.gd) : `sans_ombres_arbres`, `arbres_lod0_m=M`.
	mmi0.cast_shadow = (GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if RenderDiag.has("sans_ombres_arbres") or shadow_end_m > 0.0 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
	var ranges := lod_ranges(species, look["m0"] is ShaderMaterial)
	mmi0.visibility_range_begin = 0.0
	mmi0.visibility_range_end = ranges.x
	add_child(mmi0)

	var mmi1 := MultiMeshInstance3D.new()
	mmi1.multimesh = mm1
	mmi1.material_override = look["m1"]
	mmi1.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi1.visibility_range_begin = ranges.y
	mmi1.visibility_range_end = LOD1_MAX_DIST_M
	add_child(mmi1)
	var part := {"lod0": mmi0, "lod1": mmi1, "species": species, "count": count}
	if p.has("buckets"):
		part["buckets"] = p["buckets"]
	return part


## Plages de visibilité d'une case (distance de la caméra au centre de sa boîte) : (fin du modèle proche, début
## du lointain). Passage par case à LOD0_MAX_DIST_M ; une espèce à passage propre (`TreeSpecies.lod0_m`) avec le
## shader de balancement passe touffe par touffe dans le shader, les plages ne font qu'écarter les cases dont
## tous les arbres sont du même côté du passage.
static func lod_ranges(species: int, shader_lod: bool) -> Vector2:
	var switch_m := TreeSpecies.lod0_m(TreeSpecies.kind_of(species)) if species != TreeSpecies.GENERIC else 0.0
	if switch_m <= 0.0 or not shader_lod:
		var lod0_m := RenderDiag.number("arbres_lod0_m", LOD0_MAX_DIST_M)   # essai de coût (render_diag.gd)
		return Vector2(lod0_m, lod0_m)
	return Vector2(switch_m + SPECIES_LOD_BLEND_M + CELL_RADIUS_M,
		maxf(0.0, switch_m - SPECIES_LOD_BLEND_M - CELL_RADIUS_M))


func _free_cell(cell_info: Dictionary) -> void:
	_shadow_cam = Vector3(INF, INF, INF)   # arbres « ombre seule » à reprendre sans cette case
	for part in cell_info["parts"]:
		for key in ["lod0", "lod1"]:
			var mmi: MultiMeshInstance3D = part[key]
			if mmi != null:
				if mmi.get_parent() == self:
					remove_child(mmi)
				mmi.free()


## MultiMeshInstance3D d'une tuile (modèles proche et lointain de chaque espèce de chaque case) : préchauffage
## des shaders au premier affichage (lot AC6, shader_warm.gd).
func tile_nodes(tile_key: Vector2i) -> Array:
	var out: Array = []
	if not _tiles.has(tile_key):
		return out
	var tile_cells: Dictionary = _tiles[tile_key]
	for cell_idx in tile_cells:
		for part in tile_cells[cell_idx]["parts"]:
			for key in ["lod0", "lod1"]:
				if part[key] != null:
					out.append(part[key])
	return out


func remove_tile(tile_key: Vector2i) -> void:
	if not _tiles.has(tile_key):
		return
	var tile_cells: Dictionary = _tiles[tile_key]
	for cell_idx in tile_cells.keys():
		var cell_info: Dictionary = tile_cells[cell_idx]
		if bool(cell_info.get("parked", false)):
			_parked_tree_count -= int(cell_info["count"])
		else:
			_active_tree_count -= int(cell_info["count"])
		_free_cell(cell_info)
	_tiles.erase(tile_key)
	_budget_dirty = true


func clear() -> void:
	for tile_key in _tiles.keys():
		var tile_cells: Dictionary = _tiles[tile_key]
		for cell_idx in tile_cells.keys():
			_free_cell(tile_cells[cell_idx])
	_tiles.clear()
	_active_tree_count = 0
	_parked_tree_count = 0
	_budget_dirty = true


## Ajoute un arbre au carré de SHADOW_BUCKET_M qui contient son pied ({Vector2i: PackedFloat32Array}), dans l'ordre
## du tampon de MultiMesh.buffer : lignes de la transformation 3×4 (base en colonnes, origine en 4e), puis couleur.
static func add_to_bucket(buckets: Dictionary, xform: Transform3D, col: Color) -> void:
	var o := xform.origin
	var key := Vector2i(int(floor(o.x / SHADOW_BUCKET_M)), int(floor(o.z / SHADOW_BUCKET_M)))
	var b := xform.basis
	var buf: PackedFloat32Array = buckets.get(key, PackedFloat32Array())   # tableau compact : copie, remise après
	buf.append_array(PackedFloat32Array([
		b.x.x, b.y.x, b.z.x, o.x, b.x.y, b.y.y, b.z.y, o.y, b.x.z, b.y.z, b.z.z, o.z, col.r, col.g, col.b, col.a]))
	buckets[key] = buf


## Reconstruit les MultiMesh « ombre seule » autour de la caméra (`shadow_end_m`). Sans limite : rien ne change.
func update_shadows(cam_pos: Vector3) -> void:
	if shadow_end_m <= 0.0 or RenderDiag.has("sans_ombres_arbres"):
		return
	if Vector2(cam_pos.x - _shadow_cam.x, cam_pos.z - _shadow_cam.z).length() < SHADOW_UPDATE_STEP_M:
		return
	_shadow_cam = cam_pos
	var per_species := {}
	var half_bucket := Vector3(SHADOW_BUCKET_M * 0.5, 0.0, SHADOW_BUCKET_M * 0.5)
	for tile_cells in _tiles.values():
		for cell_info in tile_cells.values():
			if bool(cell_info.get("parked", false)) or not casts_shadow(cell_info["center"], cam_pos, shadow_end_m):
				continue
			for part in cell_info["parts"]:
				var buckets: Dictionary = part.get("buckets", {})
				for key in buckets:
					var c := Vector3(key.x * SHADOW_BUCKET_M, 0.0, key.y * SHADOW_BUCKET_M) + half_bucket
					if not casts_shadow(c, cam_pos, shadow_end_m, SHADOW_BUCKET_M):
						continue
					var sp := int(part["species"])
					var acc: PackedFloat32Array = per_species.get(sp, PackedFloat32Array())   # copie, remise après
					acc.append_array(buckets[key])
					per_species[sp] = acc
	for sp in _shadow_mmis.keys():
		if not per_species.has(sp):
			per_species[sp] = PackedFloat32Array()
	for sp in per_species:
		_set_shadow_casters(int(sp), per_species[sp])


## Arbres « ombre seule » d'une espèce (tampon de SHADOW_STRIDE flottants par arbre).
func _set_shadow_casters(species: int, buf: PackedFloat32Array) -> void:
	if not _shadow_mmis.has(species):
		var look := _look(species)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = _lod0_of(look)
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = look["m0"]
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		add_child(mmi)
		_shadow_mmis[species] = mmi
	var m: MultiMesh = (_shadow_mmis[species] as MultiMeshInstance3D).multimesh
	m.instance_count = buf.size() / SHADOW_STRIDE
	if m.instance_count > 0:
		m.buffer = buf


## Nombre d'arbres qui projettent une ombre avec la limite (essais et tests).
func shadow_caster_count() -> int:
	var n := 0
	for sp in _shadow_mmis:
		n += (_shadow_mmis[sp] as MultiMeshInstance3D).multimesh.instance_count
	return n


## Vrai si un point du carré de centre `center` et de côté `size_m` est à moins de `limit_m` (plus le fondu du
## shader) de la caméra, en plan.
static func casts_shadow(center: Vector3, cam_pos: Vector3, limit_m: float, size_m: float = CELL_SIZE_M) -> bool:
	var half := size_m * 0.5
	var dx := maxf(absf(cam_pos.x - center.x) - half, 0.0)
	var dz := maxf(absf(cam_pos.z - center.z) - half, 0.0)
	return Vector2(dx, dz).length() <= limit_m + SPECIES_LOD_BLEND_M


## Vérifie et applique le budget d'instances : les cases sont rangées de la plus proche à la plus lointaine et
## affichées tant que le total tient dans le budget ; les suivantes sont mises de côté (nœuds cachés, tampons
## gardés) et reviennent quand elles repassent parmi les plus proches (revue E7-03). Lot S1 : avec la vue de la
## caméra active (view_culling.gd), les cases hors du champ passent après celles du champ. Revu quand le budget
## est dépassé, ou, avec des cases de côté, quand la caméra a bougé de BUDGET_STEP_M ou qu'une tuile a changé.
func enforce_budget(cam_pos: Vector3, view: Dictionary = {}) -> void:
	if _active_tree_count <= _budget:
		if _parked_tree_count == 0:
			_budget_dirty = false
			return
		if not _budget_dirty and Vector2(cam_pos.x - _budget_cam.x, cam_pos.z - _budget_cam.z).length() < BUDGET_STEP_M:
			return
	_budget_cam = cam_pos
	_budget_dirty = false

	# Toutes les cases (affichées ou de côté) avec leur rang
	var all_cells := []
	for tile_key in _tiles.keys():
		var tile_cells: Dictionary = _tiles[tile_key]
		for cell_idx in tile_cells.keys():
			var cell_info: Dictionary = tile_cells[cell_idx]
			var center: Vector3 = cell_info["center"]
			var dist: float = center.distance_to(cam_pos)
			if not view.is_empty() and not ViewCulling.rect_in_view(Rect2(center.x - CELL_SIZE_M * 0.5,
					center.z - CELL_SIZE_M * 0.5, CELL_SIZE_M, CELL_SIZE_M), view):
				dist += OUT_OF_VIEW_RANK_M
			all_cells.append({"dist": dist, "cell": cell_info})

	all_cells.sort_custom(func(a, b) -> bool: return a["dist"] < b["dist"])

	var total := 0
	var full := false
	for item in all_cells:
		var cell_info: Dictionary = item["cell"]
		var n := int(cell_info["count"])
		if not full and total + n <= _budget:
			total += n
			_set_parked(cell_info, false)
		else:
			full = true   # la plus proche qui ne tient pas : elle et toutes les suivantes de côté
			_set_parked(cell_info, true)


## Met une case de côté (nœuds cachés, comptée à part) ou la rend à l'affichage.
func _set_parked(cell_info: Dictionary, parked: bool) -> void:
	if bool(cell_info.get("parked", false)) == parked:
		return
	cell_info["parked"] = parked
	var n := int(cell_info["count"])
	_active_tree_count += -n if parked else n
	_parked_tree_count += n if parked else -n
	_shadow_cam = Vector3(INF, INF, INF)   # arbres « ombre seule » à reprendre
	for part in cell_info["parts"]:
		for key in ["lod0", "lod1"]:
			var mmi: MultiMeshInstance3D = part[key]
			if mmi != null:
				mmi.visible = not parked


# --- Génération des maillages LOD 0 et LOD 1 ---

static func build_lod0_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var trunk_col := TreeSpecies.mat(Color(0.35, 0.22, 0.12), TreeSpecies.MAT_BARK)
	var sides := 6

	# Tronc (6 faces latérales = 12 triangles)
	for i in range(sides):
		var a0 := TAU * float(i) / sides
		var a1 := TAU * float(i + 1) / sides
		var cos0 := cos(a0)
		var sin0 := sin(a0)
		var cos1 := cos(a1)
		var sin1 := sin(a1)
		var p00 := Vector3(cos0 * 0.25, 0.0, sin0 * 0.25)
		var p10 := Vector3(cos1 * 0.25, 0.0, sin1 * 0.25)
		var p01 := Vector3(cos0 * 0.18, 1.8, sin0 * 0.18)
		var p11 := Vector3(cos1 * 0.18, 1.8, sin1 * 0.18)
		var n := Vector3((cos0 + cos1) * 0.5, 0.0, (sin0 + sin1) * 0.5).normalized()

		st.set_color(trunk_col)
		st.set_normal(n)
		st.add_vertex(p00)
		st.set_color(trunk_col)
		st.set_normal(n)
		st.add_vertex(p10)
		st.set_color(trunk_col)
		st.set_normal(n)
		st.add_vertex(p01)

		st.set_color(trunk_col)
		st.set_normal(n)
		st.add_vertex(p10)
		st.set_color(trunk_col)
		st.set_normal(n)
		st.add_vertex(p11)
		st.set_color(trunk_col)
		st.set_normal(n)
		st.add_vertex(p01)

	# Feuillage : 3 cônes empilés (3 x 6 x 2 = 36 triangles)
	# Total = 48 triangles (bien inférieur au plafond de 120 triangles)
	var cones := [
		{"y0": 1.2, "r": 1.5, "y1": 3.2},
		{"y0": 2.2, "r": 1.2, "y1": 4.2},
		{"y0": 3.2, "r": 0.8, "y1": 5.4},
	]
	var foliage_col := TreeSpecies.mat(Color(0.18, 0.40, 0.18), TreeSpecies.MAT_NEEDLES)
	for c in cones:
		var y0: float = c["y0"]
		var r: float = c["r"]
		var y1: float = c["y1"]
		var tip := Vector3(0.0, y1, 0.0)
		for i in range(sides):
			var a0 := TAU * float(i) / sides
			var a1 := TAU * float(i + 1) / sides
			var p0 := Vector3(cos(a0) * r, y0, sin(a0) * r)
			var p1 := Vector3(cos(a1) * r, y0, sin(a1) * r)
			var n := (tip - p0).cross(p1 - p0).normalized()   # vers l'extérieur, avant de la face (p0, p1, tip)

			st.set_color(foliage_col)
			st.set_normal(n)
			st.add_vertex(p0)
			st.set_color(foliage_col)
			st.set_normal(n)
			st.add_vertex(p1)
			st.set_color(foliage_col)
			st.set_normal(n)
			st.add_vertex(tip)

			var n_down := Vector3.DOWN
			st.set_color(TreeSpecies.shade(foliage_col, 0.8))
			st.set_normal(n_down)
			st.add_vertex(Vector3(0.0, y0, 0.0))
			st.set_color(TreeSpecies.shade(foliage_col, 0.8))
			st.set_normal(n_down)
			st.add_vertex(p1)
			st.set_color(TreeSpecies.shade(foliage_col, 0.8))
			st.set_normal(n_down)
			st.add_vertex(p0)

	return st.commit()


static func build_lod1_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var col := TreeSpecies.mat(Color(0.20, 0.38, 0.18), TreeSpecies.MAT_NEEDLES)
	var w := 1.4
	var h := 5.4

	# Quad 1 (dans le plan X-Y)
	var p0 := Vector3(-w, 0.0, 0.0)
	var p1 := Vector3(w, 0.0, 0.0)
	var p2 := Vector3(w, h, 0.0)
	var p3 := Vector3(-w, h, 0.0)
	var n1 := Vector3.FORWARD

	st.set_color(col); st.set_normal(n1); st.add_vertex(p0)
	st.set_color(col); st.set_normal(n1); st.add_vertex(p1)
	st.set_color(col); st.set_normal(n1); st.add_vertex(p2)
	st.set_color(col); st.set_normal(n1); st.add_vertex(p0)
	st.set_color(col); st.set_normal(n1); st.add_vertex(p2)
	st.set_color(col); st.set_normal(n1); st.add_vertex(p3)

	# Quad 2 (dans le plan Z-Y)
	var q0 := Vector3(0.0, 0.0, -w)
	var q1 := Vector3(0.0, 0.0, w)
	var q2 := Vector3(0.0, h, w)
	var q3 := Vector3(0.0, h, -w)
	var n2 := Vector3.RIGHT

	st.set_color(col); st.set_normal(n2); st.add_vertex(q0)
	st.set_color(col); st.set_normal(n2); st.add_vertex(q1)
	st.set_color(col); st.set_normal(n2); st.add_vertex(q2)
	st.set_color(col); st.set_normal(n2); st.add_vertex(q0)
	st.set_color(col); st.set_normal(n2); st.add_vertex(q2)
	st.set_color(col); st.set_normal(n2); st.add_vertex(q3)

	return st.commit()
