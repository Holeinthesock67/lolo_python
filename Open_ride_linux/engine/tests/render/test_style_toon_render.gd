extends SceneTree

## Ombrage à paliers du style « dessin animé » (lot CS2, shaders/style_toon.gdshaderinc, graphic_style.gd).
## 1. Chaque shader éclairé qui inclut style_toon.gdshaderinc compile dans sa variante dessin animé (lu sans
##    dessiner : un shader refusé n'a aucun uniforme).
## 2. Sphère grise vue de face, soleil de biais, sans ambiance : en réaliste, la luminosité descend en dégradé
##    (beaucoup de valeurs) ; en dessin animé, elle tient en peu de paliers (ombre, demi-ton, lumière), les seuls
##    autres pixels étant ceux des deux bords nets.
## Tourne dans le moteur du jeu (Forward+, Vulkan logiciel en CI).

const RenderExit := preload("res://tests/render/render_exit.gd")
const GraphicStyle := preload("res://scripts/graphic_style.gd")

const SIZE := 96
const BG := Color(1.0, 0.0, 0.0)
const GREY_SHADER := "shader_type spatial;\nvoid fragment() { ALBEDO = vec3(0.5); ROUGHNESS = 1.0; SPECULAR = 0.0; }\n" \
	+ "#include \"res://shaders/style_toon.gdshaderinc\"\n"

var _failures := 0
var _checked := 0


func _init() -> void:
	call_deferred("_run")


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if not cond:
		_failures += 1
		printerr("ÉCHEC : ", msg)


func _scene(material: Material) -> SubViewport:
	var vp := SubViewport.new()
	vp.size = Vector2i(SIZE, SIZE)
	vp.own_world_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = BG
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color.BLACK
	env.ambient_light_energy = 0.0
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(0.0, 70.0, 0.0)   # de côté : la sphère passe de la lumière à l'ombre
	vp.add_child(sun)
	var mi := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radial_segments = 96
	sphere.rings = 48
	mi.mesh = sphere
	mi.material_override = material
	vp.add_child(mi)
	var cam := Camera3D.new()
	cam.position = Vector3(0.0, 0.0, 2.2)
	cam.current = true
	vp.add_child(cam)
	return vp


func _compiles(code: String) -> bool:
	var probe := Shader.new()
	probe.code = code + "\nuniform float style_toon_probe;\n"
	for u in probe.get_shader_uniform_list():
		if str(u["name"]) == "style_toon_probe":
			return true
	return false


func _distinct_levels(img: Image) -> int:
	var seen := {}
	var y := SIZE / 2
	for x in range(SIZE):
		var c := img.get_pixel(x, y)
		if c.is_equal_approx(BG) or (c.r > 0.9 and c.g < 0.1):
			continue
		seen[int(round(c.get_luminance() * 64.0))] = true
	return seen.size()


func _run() -> void:
	# 1. Compilation des variantes, sans dessin (une compilation de pipeline par shader et par style prenait
	#    80 s sur le Vulkan logiciel de la CI) : un shader refusé n'a aucun uniforme. Un uniforme témoin
	#    ajouté à la fin dit si le code passe, même pour un shader sans uniforme. Méthode vérifiée à la main sur
	#    un shader refusé (uniforme « light ») : liste vide. Pas de témoin ici, son erreur ferait échouer
	#    run_engine_tests.sh, qui refuse toute erreur Godot.
	var n := 0
	for f in DirAccess.get_files_at("res://shaders"):
		if not f.ends_with(".gdshader"):
			continue
		var sh: Shader = load("res://shaders/" + f)
		if not GraphicStyle.has_toon_light(sh):
			continue
		n += 1
		_check(_compiles(GraphicStyle.variant(sh, GraphicStyle.TOON).code), "%s : variante dessin animé compilée" % f)
	_check(n >= 16, "%d shaders à paliers vérifiés" % n)

	var grey := Shader.new()
	grey.code = GREY_SHADER
	var levels := {}
	for style in [GraphicStyle.REALISTIC, GraphicStyle.TOON]:
		var mat := ShaderMaterial.new()
		mat.shader = GraphicStyle.variant(grey, style)
		var vp := _scene(mat)
		for i in range(4):
			await process_frame
		levels[style] = _distinct_levels(vp.get_texture().get_image())
		vp.queue_free()
	print("niveaux de gris sur le diamètre : réaliste %d, dessin animé %d" % [levels["realistic"], levels["toon"]])
	_check(levels["realistic"] >= 12, "réaliste : dégradé (%d niveaux)" % levels["realistic"])
	_check(levels["toon"] <= 8 and levels["toon"] < levels["realistic"] / 2, "dessin animé : paliers (%d niveaux)" % levels["toon"])

	print("test_style_toon_render : %d vérifications, %d échecs" % [_checked, _failures])
	await RenderExit.settle(self)
	quit(1 if _failures > 0 else 0)
