extends RefCounted

## Contours du style « dessin animé » (lot CS3). Deux moyens, choisis au banc rCS0 (GTX 1060, 29 novembre) :
##
## - Contours d'écran (`shaders/style_outline.gdshader`) : un quad sous la caméra du jeu trace les silhouettes
##   du décor, des véhicules et des cyclistes jusqu'à FADE_M. En `medium` et `high`, il lit aussi les normales
##   (arêtes des toits et des murs) et l'anticrénelage passe du MSAA au SMAA : le trait coûtait 1 ms sous MSAA
##   et presque rien sous SMAA. En `low`, il ne lit que la profondeur : le tampon des normales y coûtait 2 à 3 ms.
## - Coques (`shaders/style_hull.gdshader`) : les pièces des cyclistes et des bots marquées HULL_META
##   (avatar_view.gd, niveaux de détail 0 et 1, fantôme exclu) sont redessinées gonflées, faces avant retirées.
##   Trait franc sur ce qui compte pour lire la course, dans les trois qualités.
##
## Lot CS4 : en dessin animé, image() coupe aussi l'occlusion ambiante et passe les ombres du soleil à bord net
## (main.gd les pose par RenderQuality.apply_ao_shadows), pour tenir le budget GPU de medium et high.
##
## Lot CS5 (modes spéciaux) : le trait ne passe pas le brouillard. follow_fog() ramène sa distance de fondu
## sous la fin du brouillard en profondeur (sous l'eau du récif, brume de la météo) ; sans brouillard (salle du
## vélodrome) elle reste FADE_M. Cyber-Rogue garde son anticrénelage : main.gd pose le style réaliste sur la vue
## pendant la run (view_style()).
##
## Lot CS7 (feuillage allégé, banc rCS4 : la forêt restait la zone la plus chère du dessin animé) : en `medium` et
## `high`, le feuillage, l'herbe et les forêts lointaines (marqués par une rugosité nulle dans le tampon des normales,
## tree_sway et tree_impostor) n'ont plus d'arêtes de normale, et à leur bord il faut une rupture de profondeur plus
## franche (FOLIAGE_EDGE) ; leur trait s'efface à FOLIAGE_FADE_M. Silhouettes des houppiers et troncs gardées. En
## `low` (profondeur seule, pas de tampon des normales), rien ne change. Essais au banc (OPENRIDE_RENDER_DIAG) :
## `contours_feuillage=plein` (trait du feuillage d'avant CS7), `contours_feuillage_m=M`, `contours_feuillage_seuil=F`.
##
## En `realistic`, rien n'est créé : aucun quad, aucune coque, anticrénelage du préréglage. Cyber-Rogue a sa
## caméra et sa scène : le quad, enfant de la caméra du jeu, n'y est pas dessiné.
## Pas de class_name : charger par preload("res://scripts/style_outline.gd").

const GraphicStyle := preload("res://scripts/graphic_style.gd")
const RenderDiag := preload("res://scripts/render_diag.gd")
const QualityPresets := preload("res://scripts/quality_presets.gd")
const RenderQuality := preload("res://scripts/render_quality.gd")

const SCREEN_SHADER_PATH := "res://shaders/style_outline.gdshader"
const HULL_SHADER_PATH := "res://shaders/style_hull.gdshader"
const NODE_NAME := "StyleOutline"
## Marque posée par le script qui crée une pièce à cerner d'une coque (vraie en réaliste aussi : sans effet).
const HULL_META := &"style_outline_hull"
const NORMALS_DEFINE := "OUTLINE_NORMALS"
const THICKNESS_PX := 1.25
const FADE_M := 350.0
## Dessiné avant les autres objets transparents (eau, particules, halos des lampes), qui restent par-dessus.
const RENDER_PRIORITY := -128
## Modes des contours d'écran.
const NONE := ""
const DEPTH := "depth"       # profondeur seule (low)
const FULL := "full"         # profondeur et normales (medium, high)
## Occlusion ambiante et filtre des ombres du soleil en dessin animé (lot CS4), dans les trois qualités.
## Part de la fin du brouillard en profondeur où le trait a fini de s'effacer (lot CS5).
const FOG_FADE_PART := 0.6
## Écart de distance de fondu (m) qui justifie de reposer le paramètre du quad.
const FOG_FADE_EPS_M := 1.0
const TOON_SSAO := "off"
## Feuillage allégé (lot CS7) : seuils du laplacien de profondeur près du feuillage (ailleurs 0,02 à 0,06) et
## distance où son trait a disparu.
const FOLIAGE_EDGE := Vector2(0.10, 0.25)
const FOLIAGE_FADE_M := 150.0
const TOON_SHADOW_FILTER := "hard"

static var _screen_shaders := {}
static var _hull_material: ShaderMaterial = null


## Mode des contours d'écran pour un style et un préréglage de qualité.
static func screen_mode(style: String, preset_name: String) -> String:
	if style != GraphicStyle.TOON:
		return NONE
	return DEPTH if QualityPresets.applied_name(preset_name) == "low" else FULL


## Qualité d'image du préréglage vue par le style. En dessin animé : le MSAA laisse la place au SMAA (le trait
## d'écran lit des tampons que le MSAA rend chers, lot CS3), l'occlusion ambiante est coupée et les ombres du
## soleil ont un bord net (lot CS4 : aplats, et 2 à 3 ms rendues au budget GPU de medium et high d'après le banc
## rCS0). Inchangée en réaliste (même dictionnaire).
static func image(style: String, img: Dictionary) -> Dictionary:
	if style != GraphicStyle.TOON:
		return img
	var out := img.duplicate(true)
	if int(img.get("msaa", 0)) != 0:
		out["msaa"] = 0
		out["screen_aa"] = "smaa"
	out["ssao"] = TOON_SSAO
	out["shadow_filter"] = TOON_SHADOW_FILTER
	return out


## Code du shader d'écran pour un mode (la variante FULL porte `#define OUTLINE_NORMALS`).
static func screen_code(code: String, mode: String) -> String:
	if mode != FULL:
		return code
	var end := code.find(";", code.find("shader_type"))
	return code.substr(0, end + 1) + "\n#define " + NORMALS_DEFINE + "\n" + code.substr(end + 1)


static func _screen_shader(mode: String) -> Shader:
	if not _screen_shaders.has(mode):
		var base: Shader = load(SCREEN_SHADER_PATH)
		var out := base
		if mode == FULL:
			out = Shader.new()
			out.code = screen_code(base.code, FULL)
		_screen_shaders[mode] = out
	return _screen_shaders[mode]


## Pose, change ou retire le quad des contours d'écran sous la caméra, et l'anticrénelage qui va avec. À appeler
## après chaque RenderQuality.apply_preset et à chaque changement du style. `keep_aa` : le réglage du viewport
## n'est pas touché (essais de rendu qui fixent l'anticrénelage). Renvoie le mode posé.
static func apply(style: String, preset_name: String, camera: Camera3D, viewport: Viewport, forward_plus: bool,
		keep_aa := false) -> String:
	if camera == null:
		return NONE
	var mode := screen_mode(style, preset_name) if forward_plus else NONE
	var quad := camera.get_node_or_null(NODE_NAME) as MeshInstance3D
	var was := str(quad.get_meta("mode")) if quad != null else NONE
	if mode == NONE:
		if quad != null:
			camera.remove_child(quad)
			quad.queue_free()
	else:
		if quad == null:
			quad = _new_quad()
			camera.add_child(quad)
			quad.position = Vector3(0.0, 0.0, -1.0)
		if was != mode:
			(quad.material_override as ShaderMaterial).shader = _screen_shader(mode)
			quad.set_meta("mode", mode)
	# Anticrénelage : seulement quand le style entre en jeu ou en sort (le chemin réaliste reste celui du préréglage)
	if viewport != null and not keep_aa and (mode != NONE or was != NONE):
		var img := RenderQuality.diagnostic_image(image(style, QualityPresets.image(preset_name)))
		viewport.msaa_3d = RenderQuality.MSAA[int(img["msaa"])]
		viewport.screen_space_aa = RenderQuality.SCREEN_AA[str(img["screen_aa"])] if forward_plus \
			else Viewport.SCREEN_SPACE_AA_DISABLED
	return mode


## Style de la vue : celui du réglage, sauf pendant une run Cyber-Rogue, qui garde l'image réaliste (pas de
## quad, anticrénelage et ombres de son préréglage). Lot CS5.
static func view_style(style: String, rogue_active: bool) -> String:
	return GraphicStyle.REALISTIC if rogue_active else style


## Distance de fondu du trait pour un environnement : FADE_M, ramenée à FOG_FADE_PART de la fin du brouillard en
## profondeur quand il est plus proche (lot CS5 : sous l'eau, les traits ne doivent pas sortir du bleu).
static func fog_fade_m(env: Environment) -> float:
	if env == null or not env.fog_enabled or env.fog_mode != Environment.FOG_MODE_DEPTH or env.fog_depth_end <= 0.0:
		return FADE_M
	return clampf(env.fog_depth_end * FOG_FADE_PART, 10.0, FADE_M)


## À chaque image : cale le fondu du quad (s'il existe) sur le brouillard de `env`. Rend la distance posée, ou
## -1 sans quad (style réaliste : rien n'est fait).
static func follow_fog(camera: Camera3D, env: Environment) -> float:
	if camera == null:
		return -1.0
	var quad := camera.get_node_or_null(NODE_NAME) as MeshInstance3D
	if quad == null:
		return -1.0
	var fade := fog_fade_m(env)
	if absf(float(quad.get_meta("fade_m", FADE_M)) - fade) > FOG_FADE_EPS_M:
		(quad.material_override as ShaderMaterial).set_shader_parameter("fade_m", fade)
		quad.set_meta("fade_m", fade)
	return fade


static func _new_quad() -> MeshInstance3D:
	var quad := MeshInstance3D.new()
	quad.name = NODE_NAME
	var mesh := QuadMesh.new()
	mesh.size = Vector2(2.0, 2.0)
	quad.mesh = mesh
	quad.extra_cull_margin = 16384.0
	quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	quad.set_meta(GraphicStyle.SKIP_META, true)
	var mat := ShaderMaterial.new()
	mat.render_priority = RENDER_PRIORITY
	mat.set_shader_parameter("thickness", THICKNESS_PX)
	mat.set_shader_parameter("fade_m", FADE_M)
	var leaf := foliage_params(RenderDiag.text())
	mat.set_shader_parameter("lighten_foliage", leaf["lighten"])
	mat.set_shader_parameter("foliage_edge", leaf["edge"])
	mat.set_shader_parameter("foliage_fade_m", leaf["fade_m"])
	quad.material_override = mat
	return quad


## Réglage du feuillage allégé (lot CS7) pour un texte d'essai de rendu (OPENRIDE_RENDER_DIAG, vide : défaut).
## `contours_feuillage=plein` rend le trait du feuillage d'avant CS7 ; `contours_feuillage_m=M` (20 à FADE_M) et
## `contours_feuillage_seuil=F` (seuil bas, 0,02 à 1, le haut vaut 2,5 F) règlent l'allègement.
static func foliage_params(diag_text: String) -> Dictionary:
	var d := RenderDiag.parse(diag_text)
	var values: Dictionary = d["values"]
	var out := {"lighten": true, "edge": FOLIAGE_EDGE, "fade_m": FOLIAGE_FADE_M}
	if str(values.get("contours_feuillage", "")) == "plein":
		out["lighten"] = false
	var m := str(values.get("contours_feuillage_m", ""))
	if m.is_valid_float():
		out["fade_m"] = clampf(float(m), 20.0, FADE_M)
	var lo := str(values.get("contours_feuillage_seuil", ""))
	if lo.is_valid_float():
		var x := clampf(float(lo), 0.02, 1.0)
		out["edge"] = Vector2(x, x * 2.5)
	return out


## Matériau de coque, partagé par toutes les pièces.
static func hull_material() -> ShaderMaterial:
	if _hull_material == null:
		_hull_material = ShaderMaterial.new()
		_hull_material.shader = load(HULL_SHADER_PATH)
	return _hull_material


## Pose (dessin animé) ou retire (réaliste) la coque d'une pièce marquée HULL_META. Les autres objets ne
## bougent pas, et une superposition posée par un autre script n'est jamais remplacée.
static func hull_node(node: Node, style: String) -> bool:
	if not node is GeometryInstance3D or not node.has_meta(HULL_META):
		return false
	var gi := node as GeometryInstance3D
	if style == GraphicStyle.TOON:
		if gi.material_overlay == null:
			gi.material_overlay = hull_material()
	elif gi.material_overlay == _hull_material and _hull_material != null:
		gi.material_overlay = null
	return true


## Toute une branche, sauf les sous-branches qui gardent leur style (GraphicStyle.SKIP_META). Rend le nombre
## de pièces à coque vues.
static func hull_tree(root: Node, style: String) -> int:
	if root == null or root.has_meta(GraphicStyle.SKIP_META):
		return 0
	var seen := 1 if hull_node(root, style) else 0
	for child in root.get_children():
		seen += hull_tree(child, style)
	return seen
