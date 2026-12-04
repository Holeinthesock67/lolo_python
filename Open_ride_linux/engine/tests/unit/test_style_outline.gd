extends SceneTree

## Tests sans écran des contours du dessin animé (style_outline.gd, lot CS3) : rien en réaliste, mode des
## contours d'écran par qualité, SMAA à la place du MSAA, quad unique sous la caméra, coques posées et retirées,
## feuillage allégé (lot CS7).
## Lancement : godot --headless --path engine --script res://tests/unit/test_style_outline.gd

const GraphicStyle := preload("res://scripts/graphic_style.gd")
const QualityPresets := preload("res://scripts/quality_presets.gd")
const StyleOutline := preload("res://scripts/style_outline.gd")
const RenderQuality := preload("res://scripts/render_quality.gd")
const AvatarModel := preload("res://scripts/avatar_model.gd")
const AvatarView := preload("res://scripts/avatar_view.gd")

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if not cond:
		_failures += 1
		printerr("ÉCHEC : ", msg)


func _init() -> void:
	var real := GraphicStyle.REALISTIC
	var toon := GraphicStyle.TOON
	# Modes et qualité d'image
	for q in ["low", "medium", "high"]:
		_check(StyleOutline.screen_mode(real, q) == StyleOutline.NONE, "réaliste %s : aucun contour d'écran" % q)
		var img: Dictionary = QualityPresets.image(q)
		_check(is_same(StyleOutline.image(real, img), img), "réaliste %s : qualité d'image inchangée (même dictionnaire)" % q)
		var t := StyleOutline.image(toon, img)
		_check(int(t["msaa"]) == 0 and str(t["screen_aa"]) in ["smaa", str(img["screen_aa"])], "dessin animé %s : pas de MSAA" % q)
		if int(img["msaa"]) > 0:
			_check(str(t["screen_aa"]) == "smaa" and int(img["msaa"]) > 0, "dessin animé %s : SMAA, préréglage intact" % q)
		# Lot CS4 : occlusion ambiante coupée, ombres nettes ; le reste de la qualité d'image ne bouge pas
		_check(str(t["ssao"]) == "off" and str(t["shadow_filter"]) == "hard", "dessin animé %s : sans occlusion, ombres nettes" % q)
		_check(str(img["shadow_filter"]) != "hard" and QualityPresets.image(q) == img, "%s : préréglage réaliste intact" % q)
		for key in ["ssil", "glow", "fog_volumetric", "shadow_atlas", "shadow_splits", "anisotropy", "mesh_lod_threshold"]:
			_check(t[key] == img[key], "dessin animé %s : %s inchangé" % [q, key])
	# Occlusion ambiante posée par le style (lot CS4) : coupée en dessin animé, celle du préréglage en réaliste
	var env := Environment.new()
	var med: Dictionary = QualityPresets.image("medium")
	RenderQuality.apply_ao_shadows(StyleOutline.image(toon, med), env, true)
	_check(not env.ssao_enabled, "dessin animé medium : occlusion ambiante coupée")
	RenderQuality.apply_ao_shadows(StyleOutline.image(real, med), env, true)
	_check(env.ssao_enabled, "retour au réaliste medium : occlusion ambiante du préréglage")
	_check(StyleOutline.screen_mode(toon, "low") == StyleOutline.DEPTH, "low : profondeur seule")
	_check(StyleOutline.screen_mode(toon, "medium") == StyleOutline.FULL and StyleOutline.screen_mode(toon, "high") == StyleOutline.FULL,
		"medium et high : profondeur et normales")

	# Code du shader d'écran : la version low ne demande pas le tampon des normales
	var code: String = (load(StyleOutline.SCREEN_SHADER_PATH) as Shader).code
	_check(StyleOutline.screen_code(code, StyleOutline.DEPTH) == code, "low : code du fichier tel quel")
	var full := StyleOutline.screen_code(code, StyleOutline.FULL)
	_check(full.begins_with("shader_type spatial;\n#define OUTLINE_NORMALS\n"), "medium : définition après shader_type")
	_check(code.find("hint_normal_roughness_texture") > code.find("#ifdef OUTLINE_NORMALS"), "normales lues derrière la définition")
	_check(not code.contains("hint_screen_texture"), "pas de copie d'écran")

	# Quad sous la caméra
	var cam := Camera3D.new()
	_check(StyleOutline.apply(real, "medium", cam, null, true) == StyleOutline.NONE and cam.get_child_count() == 0,
		"réaliste : aucun nœud sous la caméra")
	_check(StyleOutline.apply(toon, "medium", cam, null, false) == StyleOutline.NONE and cam.get_child_count() == 0,
		"sans Forward+ : aucun contour d'écran")
	_check(StyleOutline.apply(toon, "medium", cam, null, true) == StyleOutline.FULL and cam.get_child_count() == 1, "medium : un quad")
	var quad := cam.get_node(StyleOutline.NODE_NAME) as MeshInstance3D
	var mat := quad.material_override as ShaderMaterial
	_check(mat.shader.code.contains("\n#define OUTLINE_NORMALS\n"), "medium : variante avec normales")
	# Lot CS7 : feuillage allégé par défaut, réglable aux essais de rendu
	_check(bool(mat.get_shader_parameter("lighten_foliage")) and Vector2(mat.get_shader_parameter("foliage_edge")) == StyleOutline.FOLIAGE_EDGE
		and float(mat.get_shader_parameter("foliage_fade_m")) == StyleOutline.FOLIAGE_FADE_M, "medium : feuillage allégé par défaut")
	var leaf := StyleOutline.foliage_params("")
	_check(leaf["lighten"] and leaf["edge"] == StyleOutline.FOLIAGE_EDGE and leaf["fade_m"] == StyleOutline.FOLIAGE_FADE_M, "essai vide : défaut")
	_check(not StyleOutline.foliage_params("style=toon, contours_feuillage=plein")["lighten"], "contours_feuillage=plein : trait d'avant")
	leaf = StyleOutline.foliage_params("contours_feuillage_m=80,contours_feuillage_seuil=0.2")
	_check(leaf["lighten"] and leaf["fade_m"] == 80.0 and (leaf["edge"] as Vector2).is_equal_approx(Vector2(0.2, 0.5)), "essais de fondu et de seuil")
	_check(StyleOutline.foliage_params("contours_feuillage_m=5000")["fade_m"] == StyleOutline.FADE_M, "fondu du feuillage borné à FADE_M")
	_check(StyleOutline.FOLIAGE_EDGE.x > 0.06 and StyleOutline.FOLIAGE_FADE_M < StyleOutline.FADE_M, "feuillage : rupture plus franche, fondu plus tôt")
	# Le feuillage marqué l'est seulement en dessin animé (rugosité nulle derrière STYLE_TOON) et lu seulement avec les normales
	_check(code.find("is_foliage") > code.find("#ifdef OUTLINE_NORMALS") and code.contains("discard;"), "marque du feuillage lue avec les normales")
	for path in ["res://shaders/tree_sway.gdshader", "res://shaders/tree_impostor.gdshader"]:
		var sc: String = (load(path) as Shader).code
		var at := sc.find("ROUGHNESS = 0.0;")
		_check(at > 0 and sc.rfind("#ifdef STYLE_TOON", at) > sc.rfind("#endif", at), "%s : feuillage marqué en dessin animé seulement" % path.get_file())
	_check(mat.render_priority == StyleOutline.RENDER_PRIORITY and quad.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,
		"quad avant les transparents, sans ombre")
	_check(quad.has_meta(GraphicStyle.SKIP_META), "quad laissé par l'ombrage à paliers")
	_check(StyleOutline.apply(toon, "low", cam, null, true) == StyleOutline.DEPTH and cam.get_child_count() == 1, "low : le même quad")
	_check(not mat.shader.code.contains("\n#define OUTLINE_NORMALS\n") and mat.shader.resource_path == StyleOutline.SCREEN_SHADER_PATH,
		"low : shader du fichier")
	# Lot CS5 : fondu du trait calé sur le brouillard (sous l'eau), Cyber-Rogue en réaliste
	var fog_env := Environment.new()
	_check(StyleOutline.fog_fade_m(null) == StyleOutline.FADE_M and StyleOutline.fog_fade_m(fog_env) == StyleOutline.FADE_M,
		"sans brouillard : fondu à FADE_M")
	fog_env.fog_enabled = true
	fog_env.fog_mode = Environment.FOG_MODE_DEPTH
	fog_env.fog_depth_end = 2400.0
	_check(StyleOutline.fog_fade_m(fog_env) == StyleOutline.FADE_M, "brouillard lointain : fondu à FADE_M")
	fog_env.fog_depth_end = 60.0
	_check(is_equal_approx(StyleOutline.fog_fade_m(fog_env), 60.0 * StyleOutline.FOG_FADE_PART), "sous l'eau : trait effacé avant le brouillard")
	_check(is_equal_approx(StyleOutline.follow_fog(cam, fog_env), 60.0 * StyleOutline.FOG_FADE_PART)
		and is_equal_approx(float(mat.get_shader_parameter("fade_m")), 60.0 * StyleOutline.FOG_FADE_PART), "quad recalé sur le brouillard")
	fog_env.fog_enabled = false
	_check(StyleOutline.follow_fog(cam, fog_env) == StyleOutline.FADE_M and float(mat.get_shader_parameter("fade_m")) == StyleOutline.FADE_M,
		"brouillard coupé (vélodrome) : fondu rendu")
	_check(StyleOutline.view_style(toon, true) == real and StyleOutline.view_style(toon, false) == toon
		and StyleOutline.view_style(real, false) == real, "Cyber-Rogue : vue réaliste pendant la run")
	_check(StyleOutline.follow_fog(null, fog_env) == -1.0, "sans caméra : rien")
	_check(StyleOutline.apply(real, "low", cam, null, true) == StyleOutline.NONE and cam.get_child_count() == 0, "retour en réaliste : quad retiré")
	_check(StyleOutline.follow_fog(cam, fog_env) == -1.0, "réaliste : pas de quad, rien à caler")
	_check(StyleOutline.apply(toon, "medium", null, null, true) == StyleOutline.NONE, "sans caméra : rien")

	# Coques
	var plain := MeshInstance3D.new()
	_check(not StyleOutline.hull_node(plain, toon) and plain.material_overlay == null, "pièce non marquée : pas de coque")
	var part := MeshInstance3D.new()
	part.set_meta(StyleOutline.HULL_META, true)
	_check(StyleOutline.hull_node(part, real) and part.material_overlay == null, "réaliste : pas de coque")
	_check(StyleOutline.hull_node(part, toon) and part.material_overlay == StyleOutline.hull_material(), "dessin animé : coque posée")
	var hull := StyleOutline.hull_material()
	_check(hull.shader.code.contains("cull_front") and hull.shader.code.contains("unshaded"), "coque : faces avant retirées, sans éclairage")
	StyleOutline.hull_node(part, real)
	_check(part.material_overlay == null, "retour en réaliste : coque retirée")
	var other := StandardMaterial3D.new()
	part.material_overlay = other
	StyleOutline.hull_node(part, toon)
	_check(part.material_overlay == other, "superposition d'un autre script gardée")
	StyleOutline.hull_node(part, real)
	_check(part.material_overlay == other, "superposition d'un autre script gardée au retour")
	var root := Node3D.new()
	var skipped := Node3D.new()
	skipped.set_meta(GraphicStyle.SKIP_META, true)
	var inside := MeshInstance3D.new()
	inside.set_meta(StyleOutline.HULL_META, true)
	skipped.add_child(inside)
	part.material_overlay = null
	root.add_child(part)
	root.add_child(plain)
	root.add_child(skipped)
	_check(StyleOutline.hull_tree(root, toon) == 1 and inside.material_overlay == null, "branche à style propre laissée")

	# Cyclistes : pièces marquées aux niveaux 0 et 1, sauf roues et pédalier ; rien pour le fantôme ni le niveau 2
	AvatarView.wait_parts()
	for case in [[0, 1.0, true], [1, 1.0, true], [2, 1.0, false], [0, 0.4, false]]:
		var av = AvatarView.new()
		av.ghost_alpha = case[1]
		av.configure(AvatarModel.parse_settings({}), case[0])
		var marked := 0
		var wheels := 0
		for mi in av.find_children("*", "MeshInstance3D", true, false):
			if mi.has_meta(StyleOutline.HULL_META):
				marked += 1
		for part_name in AvatarView.HULL_SKIP_PARTS:
			for mi in av._list(part_name):
				if mi.has_meta(StyleOutline.HULL_META):
					wheels += 1
		_check((marked > 5) == case[2] and (case[2] or marked == 0), "cycliste niveau %d, alpha %.1f : %d pièces marquées" % [case[0], case[1], marked])
		_check(wheels == 0, "roues et pédalier sans coque")
		av.free()
	root.free()
	cam.free()

	print("test_style_outline : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
