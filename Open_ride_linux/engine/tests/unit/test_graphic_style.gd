extends SceneTree

## Tests sans écran du style graphique (graphic_style.gd, lot CS1) : `realistic` ne change rien (saturation du
## préréglage gardée, shader rendu tel quel, même objet), `toon` pose la saturation « vif » et fabrique une
## variante du shader derrière `#define STYLE_TOON`, une seule fois par fichier. Lot CS2 : matériaux passés d'un
## style à l'autre (shaders à paliers, StandardMaterial3D en modes toon), Cyber-Rogue sauté.
## Lancement : godot --headless --path engine --script res://tests/unit/test_graphic_style.gd

const GraphicStyle := preload("res://scripts/graphic_style.gd")
const RenderQuality := preload("res://scripts/render_quality.gd")

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if not cond:
		_failures += 1
		printerr("ÉCHEC : ", msg)


func _init() -> void:
	_check(GraphicStyle.DEFAULT_STYLE == "realistic", "style par défaut : realistic")
	_check(GraphicStyle.is_valid("realistic") and GraphicStyle.is_valid("toon"), "deux styles valides")
	_check(not GraphicStyle.is_valid("") and not GraphicStyle.is_valid("manga"), "style inconnu refusé")

	var base: float = RenderQuality.LOOK["saturation"]
	_check(GraphicStyle.saturation("realistic", base) == base, "réaliste : saturation du préréglage")
	_check(GraphicStyle.saturation("inconnu", base) == base, "style inconnu : saturation du préréglage")
	_check(GraphicStyle.saturation("toon", base) == GraphicStyle.TOON_SATURATION and GraphicStyle.TOON_SATURATION > base,
		"dessin animé : couleurs plus vives que le préréglage")
	var env := Environment.new()
	env.adjustment_saturation = base
	GraphicStyle.apply("realistic", env, base)
	_check(is_equal_approx(env.adjustment_saturation, base), "réaliste appliqué : environnement inchangé")
	GraphicStyle.apply("toon", env, base)
	_check(is_equal_approx(env.adjustment_saturation, GraphicStyle.TOON_SATURATION), "dessin animé appliqué")
	GraphicStyle.apply("realistic", env, base)
	_check(is_equal_approx(env.adjustment_saturation, base), "retour au réaliste : saturation du préréglage")
	GraphicStyle.apply("toon", null, base)   # sans environnement : rien, pas d'erreur

	var code := "shader_type spatial;\nrender_mode cull_back;\nvoid fragment() {\n\tALBEDO = vec3(1.0);\n}\n"
	_check(GraphicStyle.variant_code(code, "realistic") == code, "réaliste : code du shader au caractère près")
	var toon_code := GraphicStyle.variant_code(code, "toon")
	_check(toon_code.begins_with("shader_type spatial;\n#define STYLE_TOON\n"), "dessin animé : définition après shader_type")
	_check(toon_code.replace("\n#define STYLE_TOON\n", "") == code, "dessin animé : rien d'autre ne change")
	_check(GraphicStyle.variant_code("void fragment() {}", "toon") == "void fragment() {}", "sans shader_type : code inchangé")

	var shader: Shader = load("res://shaders/terrain.gdshader")
	_check(GraphicStyle.variant(shader, "realistic") == shader, "réaliste : le même objet Shader, sans copie")
	_check(GraphicStyle.variant(null, "toon") == null, "shader absent : null")
	var v1 := GraphicStyle.variant(shader, "toon")
	_check(v1 != shader and v1.code.contains("#define STYLE_TOON"), "dessin animé : variante à part")
	_check(GraphicStyle.variant(shader, "toon") == v1, "variante gardée en mémoire")
	_check(not shader.code.contains("STYLE_TOON"), "shader d'origine intact")

	# Lot CS2 : ombrage à paliers.
	_check(GraphicStyle.has_toon_light(shader), "terrain : variante à paliers prévue")
	_check(GraphicStyle.is_toon(v1) and not GraphicStyle.is_toon(shader), "variante reconnue comme dessin animé")
	_check(GraphicStyle.variant(v1, "toon") == v1, "variante d'une variante : la même")
	_check(GraphicStyle.original(v1) == shader and GraphicStyle.original(shader) == shader, "retour au shader d'origine")
	var foreign := Shader.new()   # variante faite ailleurs à partir de la variante (découpe des tunnels)
	foreign.code = v1.code.replace("shader_type spatial;\n", "shader_type spatial;\n#define TUNNEL_CUT\n")
	var back := GraphicStyle.original(foreign)
	_check(not GraphicStyle.is_toon(back) and back.code.contains("#define TUNNEL_CUT") and GraphicStyle.original(foreign) == back,
		"variante d'ailleurs : même code sans la définition, gardé en mémoire")
	_check(not GraphicStyle.has_toon_light(load("res://shaders/sky_clouds.gdshader")), "ciel : pas de paliers (dégradé gardé)")
	var lit := ["beach", "building", "crowd", "fauna", "flag", "lava", "night_lamp", "props", "road_markings", "terrain",
		"terrain_biomes", "track_wood", "tree_impostor", "tree_sway", "vehicle", "vehicle_far", "velodrome_crowd"]
	for name in lit:
		_check(GraphicStyle.has_toon_light(load("res://shaders/%s.gdshader" % name)), "%s : variante à paliers" % name)
	# Lot CS5 (modes spéciaux) : chaussée en aplat, grain coupé derrière STYLE_TOON seulement
	var road_code: String = load("res://shaders/road_markings.gdshader").code
	_check(road_code.contains("#ifdef STYLE_TOON\n\t// Dessin animé (lot CS5)") and road_code.contains("vis_fine = 0.0;"),
		"route : grain de l'enrobé coupé en dessin animé")
	_check(not GraphicStyle.has_toon_light(load("res://shaders/sea.gdshader")), "mer : reflets réalistes gardés")
	var inc := FileAccess.get_file_as_string(GraphicStyle.TOON_INCLUDE)
	_check(inc.contains("#ifdef STYLE_TOON") and inc.contains("void light()"), "light() seulement derrière STYLE_TOON")

	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("grass_color", Color(0.1, 0.2, 0.3))
	GraphicStyle.restyle_material(mat, "realistic")
	_check(mat.shader == shader, "réaliste : matériau intact")
	GraphicStyle.restyle_material(mat, "toon")
	_check(mat.shader == v1 and mat.get_shader_parameter("grass_color") == Color(0.1, 0.2, 0.3),
		"dessin animé : variante posée, paramètres gardés")
	GraphicStyle.restyle_material(mat, "toon")
	_check(mat.shader == v1, "dessin animé deux fois : rien de plus")
	GraphicStyle.restyle_material(mat, "realistic")
	_check(mat.shader == shader, "retour au réaliste : shader d'origine")
	var sky := ShaderMaterial.new()
	sky.shader = load("res://shaders/sky_clouds.gdshader")
	var sky_shader := sky.shader
	GraphicStyle.restyle_material(sky, "toon")
	_check(sky.shader == sky_shader, "shader sans paliers : inchangé")

	var std := StandardMaterial3D.new()
	std.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT
	std.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	GraphicStyle.restyle_material(std, "toon")
	_check(std.diffuse_mode == BaseMaterial3D.DIFFUSE_TOON and std.specular_mode == BaseMaterial3D.SPECULAR_TOON,
		"StandardMaterial3D : modes toon")
	GraphicStyle.restyle_material(std, "toon")
	GraphicStyle.restyle_material(std, "realistic")
	_check(std.diffuse_mode == BaseMaterial3D.DIFFUSE_LAMBERT and std.specular_mode == BaseMaterial3D.SPECULAR_DISABLED
		and not std.has_meta(GraphicStyle.MODES_META), "StandardMaterial3D : modes d'origine rendus")
	var flat := StandardMaterial3D.new()
	flat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	GraphicStyle.restyle_material(flat, "toon")
	_check(flat.diffuse_mode == BaseMaterial3D.DIFFUSE_BURLEY, "matériau sans éclairage : inchangé")

	var root := Node3D.new()
	var mi := MeshInstance3D.new()
	var box := BoxMesh.new()
	var box_mat := StandardMaterial3D.new()
	box.material = box_mat
	mi.mesh = box
	var over := ShaderMaterial.new()
	over.shader = shader
	mi.material_override = over
	root.add_child(mi)
	var rogue := Node3D.new()
	rogue.set_meta(GraphicStyle.SKIP_META, true)
	var rogue_mi := MeshInstance3D.new()
	var rogue_mat := StandardMaterial3D.new()
	rogue_mi.material_override = rogue_mat
	rogue.add_child(rogue_mi)
	root.add_child(rogue)
	_check(GraphicStyle.restyle_tree(root, "toon") == 1, "branche : un objet 3D repris, Cyber-Rogue sauté")
	_check(over.shader == v1 and box_mat.diffuse_mode == BaseMaterial3D.DIFFUSE_TOON, "surcharge et matériau du maillage")
	_check(rogue_mat.diffuse_mode == BaseMaterial3D.DIFFUSE_BURLEY, "Cyber-Rogue : matériau intact")
	_check(GraphicStyle.is_skipped(rogue_mi) and not GraphicStyle.is_skipped(mi), "branche marquée reconnue")
	GraphicStyle.restyle_tree(root, "realistic")
	_check(over.shader == shader and box_mat.diffuse_mode == BaseMaterial3D.DIFFUSE_BURLEY, "branche rendue au réaliste")
	root.free()

	print("test_graphic_style : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
