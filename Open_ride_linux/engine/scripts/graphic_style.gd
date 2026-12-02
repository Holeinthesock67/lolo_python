extends RefCounted

## Style graphique (lot CS1, réglage `render.style`, « Style graphique » de Réglages › Graphisme) : `realistic`
## (défaut, l'image du jeu telle quelle) ou `toon` (« dessin animé »). Le style est indépendant de la qualité
## (`render.quality` règle les distances et la densité, le style règle le look) et ne touche pas Cyber-Rogue,
## qui a sa scène et son environnement.
##
## CS1 a posé le réglage et son premier effet, les couleurs plus vives choisies par le propriétaire le
## 23 novembre (« vif », saturation 1,5 au lieu de RenderQuality.LOOK["saturation"]). CS2 ajoute l'ombrage à
## paliers : les shaders éclairés incluent `style_toon.gdshaderinc`, dont la fonction light() n'existe que derrière
## `#define STYLE_TOON`, et `variant()` compile ce même fichier une seconde fois avec la définition. Les
## `StandardMaterial3D` (cyclistes, route, portiques…) passent en `DIFFUSE_TOON` / `SPECULAR_TOON` de Godot.
## `restyle_tree()` et `restyle_node()` posent le style sur les matériaux déjà dans la scène, dans les deux sens ;
## main.gd les appelle au changement du réglage et, en dessin animé, sur chaque objet 3D qui entre en scène.
## En `realistic`, rien n'est touché : `variant()` rend le shader reçu, sans copie, et le code compilé par défaut
## reste celui du fichier une fois le préprocesseur passé. Les contours et les aplats viennent aux lots CS3 et CS4.
## Cyber-Rogue garde son style : ses shaders n'incluent pas le fichier, et sa scène porte la marque SKIP_META.
## Pas de class_name : charger par preload("res://scripts/graphic_style.gd").

const REALISTIC := "realistic"
const TOON := "toon"
const DEFAULT_STYLE := REALISTIC
const STYLES: Array[String] = [REALISTIC, TOON]
const SETTING_KEY := "render.style"
## Saturation de l'étalonnage en dessin animé (planches « Vif » du 23 novembre).
const TOON_SATURATION := 1.5
## Définition ajoutée devant le code d'un shader pour sa variante dessin animé.
const TOON_DEFINE := "STYLE_TOON"

## Fichier inclus par les shaders qui ont une variante d'éclairage à paliers.
const TOON_INCLUDE := "res://shaders/style_toon.gdshaderinc"
## Marque d'un nœud dont la branche garde son style propre (scène de Cyber-Rogue).
const SKIP_META := &"graphic_style_skip"
## Modes d'éclairage réalistes d'un StandardMaterial3D passé en dessin animé, pour revenir en arrière.
const MODES_META := &"graphic_style_modes"

static var _variants := {}
## Variante dessin animé (id d'instance) -> shader réaliste d'origine.
static var _originals := {}


static func is_valid(style: String) -> bool:
	return style in STYLES


## Saturation de l'étalonnage : `base` (celle du préréglage, essais compris) en réaliste.
static func saturation(style: String, base: float) -> float:
	return TOON_SATURATION if style == TOON else base


## À appeler après chaque RenderQuality.apply_preset (qui repose la saturation commune) et à chaque changement
## du réglage : `base` est la saturation que le préréglage vient de poser.
static func apply(style: String, env: Environment, base: float) -> void:
	if env == null:
		return
	env.adjustment_saturation = saturation(style, base)


## Code d'un shader pour un style : inchangé en réaliste ; en dessin animé, précédé de `#define STYLE_TOON`
## (après la ligne `shader_type`, qui doit rester la première instruction).
static func variant_code(code: String, style: String) -> String:
	if style != TOON:
		return code
	var at := code.find("shader_type")
	var end := code.find(";", at) if at >= 0 else -1
	if end < 0:
		return code
	return code.substr(0, end + 1) + "\n#define " + TOON_DEFINE + "\n" + code.substr(end + 1)


## Shader à utiliser pour un style : le shader reçu en réaliste (même objet), une variante gardée en mémoire
## en dessin animé (une seule compilation par fichier). Un shader déjà en dessin animé est rendu tel quel.
static func variant(shader: Shader, style: String) -> Shader:
	if shader == null or style != TOON or is_toon(shader):
		return shader
	var key := shader.resource_path if shader.resource_path != "" else str(shader.get_instance_id())
	if not _variants.has(key):
		var out := Shader.new()
		out.code = variant_code(shader.code, TOON)
		_variants[key] = out
		_originals[out.get_instance_id()] = shader
	return _variants[key]


## Vrai si le code du shader porte la définition du dessin animé (variante, ou variante d'une variante faite
## ailleurs, comme la découpe des tunnels de tunnel_cut.gd).
static func is_toon(shader: Shader) -> bool:
	return shader != null and shader.code.contains("\n#define " + TOON_DEFINE + "\n")


## Vrai si le shader a une variante à paliers (il inclut style_toon.gdshaderinc).
static func has_toon_light(shader: Shader) -> bool:
	return shader != null and shader.code.contains(TOON_INCLUDE)


## Shader réaliste d'un shader peut-être déjà passé en dessin animé : celui d'origine s'il vient de variant(),
## sinon (variante faite ailleurs à partir d'une variante) le même code sans la définition, compilé une fois.
static func original(shader: Shader) -> Shader:
	if shader == null or not is_toon(shader):
		return shader
	var id := shader.get_instance_id()
	if not _originals.has(id):
		var out := Shader.new()
		out.code = shader.code.replace("\n#define " + TOON_DEFINE + "\n", "")
		_originals[id] = out
	return _originals[id]


## Pose le style sur un matériau, dans les deux sens : ShaderMaterial dont le shader a la variante à paliers
## (le shader est remplacé, les paramètres restent), StandardMaterial3D éclairé (modes toon de Godot, modes
## d'origine gardés en méta). Les autres matériaux ne bougent pas. Sans effet si le style est déjà posé.
static func restyle_material(material: Material, style: String) -> void:
	if material is ShaderMaterial:
		var sm := material as ShaderMaterial
		var real := original(sm.shader)
		if not has_toon_light(real):
			return
		var wanted := variant(real, style)
		if sm.shader != wanted:
			sm.shader = wanted
	elif material is BaseMaterial3D:
		var bm := material as BaseMaterial3D
		if bm.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
			return
		if style == TOON:
			if not bm.has_meta(MODES_META):
				bm.set_meta(MODES_META, [bm.diffuse_mode, bm.specular_mode])
				bm.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
				bm.specular_mode = BaseMaterial3D.SPECULAR_TOON
		elif bm.has_meta(MODES_META):
			var modes: Array = bm.get_meta(MODES_META)
			bm.diffuse_mode = modes[0]
			bm.specular_mode = modes[1]
			bm.remove_meta(MODES_META)
	if material != null and material.next_pass != null:
		restyle_material(material.next_pass, style)


## Vrai si le nœud ou l'un de ses parents garde son style propre (SKIP_META).
static func is_skipped(node: Node) -> bool:
	var n := node
	while n != null:
		if n.has_meta(SKIP_META):
			return true
		n = n.get_parent()
	return false


## Matériaux d'un objet 3D : surcharge, superposition, surcharges par surface et matériaux du maillage.
static func restyle_node(node: Node, style: String) -> void:
	if not node is GeometryInstance3D:
		return
	var gi := node as GeometryInstance3D
	restyle_material(gi.material_override, style)
	restyle_material(gi.material_overlay, style)
	var mesh: Mesh = null
	if gi is MeshInstance3D:
		var mi := gi as MeshInstance3D
		mesh = mi.mesh
		for i in mi.get_surface_override_material_count():
			restyle_material(mi.get_surface_override_material(i), style)
	elif gi is MultiMeshInstance3D and (gi as MultiMeshInstance3D).multimesh != null:
		mesh = (gi as MultiMeshInstance3D).multimesh.mesh
	if mesh != null:
		for i in mesh.get_surface_count():
			restyle_material(mesh.surface_get_material(i), style)


## Toute une branche, sauf les sous-branches marquées SKIP_META. Rend le nombre d'objets 3D vus.
static func restyle_tree(root: Node, style: String) -> int:
	if root == null or root.has_meta(SKIP_META):
		return 0
	var seen := 1 if root is GeometryInstance3D else 0
	restyle_node(root, style)
	for child in root.get_children():
		seen += restyle_tree(child, style)
	return seen
