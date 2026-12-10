extends SceneTree

## Rendu hors écran de l'intérieur des tunnels à thème (lot TU1) : tunnel droit de 200 m (tunnel_mesh.gd), caméra
## au milieu à 1,6 m au-dessus de la chaussée qui regarde le long du tube, chacun des quatre thèmes en low et en high
## (shaders/tunnel_theme.gdshader compilé). Contrôles : image lumineuse (les émissions éclairent le tube, parois presque
## noires), motifs (pas une teinte unie), thèmes différents les uns des autres.
## Captures pour l'œil : OPENRIDE_TUNNEL_CAPTURES=<dossier> (images 960 × 540, `tunnel_<thème>_<qualité>.png`).
## Lancé par run_engine_tests.sh sous Xvfb (Forward+ sur Vulkan).

const RenderExit := preload("res://tests/render/render_exit.gd")
const TunnelMesh := preload("res://scripts/tunnel_mesh.gd")

var _failures := 0
var _checked := 0
var _out_dir := ""


func _init() -> void:
	call_deferred("_run")


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _tunnel_item() -> Dictionary:
	var pts := []
	for i in range(21):
		pts.append([0.0, -10.0 * i, 100.0])
	return {"id": "t0", "kind": "tunnel", "length_m": 200.0, "half_width_m": 3.0, "points": pts}


func _arrays(d: Dictionary) -> Array:
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = d["vertices"]
	arr[Mesh.ARRAY_NORMAL] = d["normals"]
	arr[Mesh.ARRAY_COLOR] = d["colors"]
	if d.has("uvs"):
		arr[Mesh.ARRAY_TEX_UV] = d["uvs"]
		arr[Mesh.ARRAY_TEX_UV2] = d["uvs2"]
	arr[Mesh.ARRAY_INDEX] = d["indices"]
	return arr


## Image du thème `theme` au préréglage `preset`.
func _shot(theme: int, preset: String) -> Image:
	var item := _tunnel_item()
	TunnelMesh.themed = true
	TunnelMesh.theme_shift = 0
	var base := TunnelMesh.theme_of(item)
	TunnelMesh.theme_shift = (theme - base + TunnelMesh.THEMES.size()) % TunnelMesh.THEMES.size()
	var built := TunnelMesh.build([item])
	var size := Vector2i(960, 540) if _out_dir != "" else Vector2i(160, 90)
	var vp := SubViewport.new()
	vp.size = size
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	vp.own_world_3d = true
	root.add_child(vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.55, 0.7, 0.9)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.6, 0.65, 0.7)
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.9, 0.4, 0.0)
	vp.add_child(sun)
	for part in [["shell", TunnelMesh.make_material()], ["inner", TunnelMesh.make_theme_material(preset)]]:
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _arrays(built[part[0]]))
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		mi.material_override = part[1]
		vp.add_child(mi)
	var road := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(6.0, 220.0)
	road.mesh = plane
	var road_mat := StandardMaterial3D.new()
	road_mat.albedo_color = Color(0.22, 0.22, 0.23)
	road.material_override = road_mat
	road.position = Vector3(0.0, 100.01, -100.0)
	vp.add_child(road)
	var cam := Camera3D.new()
	cam.fov = 70.0
	cam.near = 0.05
	cam.far = 400.0
	vp.add_child(cam)
	cam.position = Vector3(0.8, 101.6, -60.0)
	cam.rotation = Vector3(-0.03, 0.08, 0.0)
	cam.current = true
	for i in 8:
		await process_frame
	var img := vp.get_texture().get_image()
	vp.queue_free()
	await process_frame
	if _out_dir != "":
		img.save_png(_out_dir.path_join("tunnel_%s_%s.png" % [TunnelMesh.THEMES[theme], preset]))
	return img


## Moyenne et écart type de la luminance, teinte moyenne.
func _stats(img: Image) -> Dictionary:
	var n := 0
	var sum := 0.0
	var sum2 := 0.0
	var mean := Color(0, 0, 0)
	var step := maxi(1, img.get_width() / 160)
	for y in range(0, img.get_height(), step):
		for x in range(0, img.get_width(), step):
			var c := img.get_pixel(x, y)
			var l := 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b
			sum += l
			sum2 += l * l
			mean += c
			n += 1
	var m := sum / n
	return {"mean": m, "std": sqrt(maxf(0.0, sum2 / n - m * m)), "color": mean / float(n)}


func _run() -> void:
	_out_dir = OS.get_environment("OPENRIDE_TUNNEL_CAPTURES")
	if _out_dir != "":
		DirAccess.make_dir_recursive_absolute(_out_dir)
	var colors := []
	for t in TunnelMesh.THEMES.size():
		for preset in ["low", "high"]:
			var img: Image = await _shot(t, preset)
			var st := _stats(img)
			var name := "%s (%s)" % [TunnelMesh.THEMES[t], preset]
			_check(st["mean"] > 0.03, "%s : tube éclairé par ses motifs (luminance moyenne %.3f)" % [name, st["mean"]])
			_check(st["std"] > 0.02, "%s : motifs visibles, pas une teinte unie (écart type %.3f)" % [name, st["std"]])
			if preset == "high":
				colors.append(st["color"])
	var distinct := true
	for i in colors.size():
		for j in range(i + 1, colors.size()):
			var a: Color = colors[i]
			var b: Color = colors[j]
			if absf(a.r - b.r) + absf(a.g - b.g) + absf(a.b - b.b) < 0.03:
				distinct = false
	_check(distinct, "quatre thèmes de teintes différentes")
	TunnelMesh.theme_shift = -1
	await RenderExit.settle(self)   # sortie en ordre (render_exit.gd)
	print("test_tunnel_theme_render : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
