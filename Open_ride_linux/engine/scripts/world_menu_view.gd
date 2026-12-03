extends Control

## Affichage du sélecteur de parcours du globe (lot SP1, d'après le menu « Monde ouvert » du lot W11, abandonné) :
## globe en SphereMesh texturée avec côtes et frontières, une épingle par parcours installé avec son nom écrit
## (jamais la couleur seule : le parcours choisi porte « ▶ » et son nom est toujours écrit), fiche du parcours
## choisi à gauche, recherche d'un lieu ou d'un parcours. Dessine ce que `world_menu_model.gd` décrit ; ne reçoit
## pas la souris. Le bandeau des boutons (button_bar.gd, aide de button_help.gd) donne en bas les boutons du Click
## et les touches du clavier. Pas de class_name (charger par preload).

const UiTheme := preload("res://scripts/ui_theme.gd")
const ButtonBar := preload("res://scripts/button_bar.gd")
const ButtonHelp := preload("res://scripts/button_help.gd")
const CatalogModel := preload("res://scripts/catalog_model.gd")
const Model := preload("res://scripts/world_menu_model.gd")

const GLOBE_DIR := "res://assets/globe/"
const GLOBE_PX := 560
const BG := UiTheme.GLOBE_BG
const TEXT := UiTheme.GLOBE_TEXT
const DIM := UiTheme.GLOBE_DIM
const ACCENT := UiTheme.PICK
const COAST_COLOR := UiTheme.COAST
const BORDER_COLOR := UiTheme.BORDER
const PIN_COLOR := UiTheme.REGION
const LABEL_BG := UiTheme.GLOBE_PANEL
## Rotation de la sphère qui amène la longitude 0 face à la caméra (réglée sur le rendu, tests/render).
const TEXTURE_LON_OFFSET_DEG := 180.0
## Caméra du globe : distance au centre (rayon 1) et champ vertical (degrés).
const CAMERA_DISTANCE := 4.2
const CAMERA_FOV_DEG := 32.0
## Épingles : rayon du point (px), taille des noms (le choisi plus grand), noms écrits au plus (le choisi toujours,
## puis les plus proches du centre qui ne chevauchent pas un nom déjà écrit).
const PIN_RADIUS_PX := 5.0
const PIN_FOCUS_RADIUS_PX := 8.0
const PIN_LABEL_SIZE := 15
const PIN_FOCUS_LABEL_SIZE := 20
const MAX_PIN_LABELS := 12
## Lignes de résultats écrites (revue vague 3, E3-01 : le core en rend jusqu'à 50) : la fenêtre suit le
## choix, et « n / total » dit qu'il y en a d'autres. Pendant la saisie à la grille (6 lignes de plus), moins
## de lignes, pour que l'explication reste au-dessus du bandeau des boutons.
const MAX_RESULTS := 8
const MAX_RESULTS_TYPING := 3
## Nom d'un résultat sur une ligne du libellé de 440 px (revue vague 3, E3-03 : les noms complets
## d'OpenStreetMap, jusqu'à 80 caractères, prenaient 3 ou 4 lignes et la liste passait sous le bandeau) :
## au-delà de RESULT_NAME_MAX caractères, jusqu'à la deuxième virgule, puis `fit_line` coupe à la largeur.
const RESULT_NAME_MAX := 30
const TITLE := "Choisir un parcours sur le globe"
## Explication de chaque état, sous ses lignes. Textes alignés sur docs/GUIDE_UTILISATION.md.
const STATE_HELP := {
	Model.GLOBE: "Chaque épingle est un parcours installé, son nom écrit à côté. − et + passent d'un parcours à l'autre, les flèches tournent le globe, A lance le parcours choisi. Les parcours inventés (biomes) sont posés dans la région que leur paysage évoque. Aucun téléchargement.",
	Model.SEARCH: "Écris un parcours, une région ou un lieu (grille ou clavier). Un lieu tourne le globe vers lui.",
}

var vm := Model.new()
var globe_viewport: SubViewport
var globe_root: Node3D
var globe_view: TextureRect
var title_label: Label
var body_label: Label
var help_label: Label
var button_bar: PanelContainer
var _canvas: Control
var _pins_layer: Control


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	var bg := ColorRect.new()
	bg.color = BG
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)
	_build_globe()
	_canvas = Control.new()
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_draw_canvas)
	add_child(_canvas)
	# Épingles et noms par-dessus le globe (dessinés en 2D d'après la projection de la caméra du globe).
	_pins_layer = Control.new()
	_pins_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pins_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pins_layer.draw.connect(_draw_pins)
	add_child(_pins_layer)
	title_label = _label(34, TEXT, Vector2(40.0, 24.0))
	body_label = _label(24, TEXT, Vector2(40.0, 90.0))
	body_label.custom_minimum_size = Vector2(440.0, 0.0)
	body_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	help_label = _label(UiTheme.HELP_SIZE, DIM, Vector2(40.0, 0.0))
	help_label.custom_minimum_size = Vector2(440.0, 0.0)
	help_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	button_bar = ButtonBar.new()
	button_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	button_bar.anchor_left = 0.0
	button_bar.anchor_right = 1.0
	button_bar.anchor_top = 1.0
	button_bar.anchor_bottom = 1.0
	button_bar.offset_top = -UiTheme.HELP_H
	add_child(button_bar)


func _label(size: int, color: Color, pos: Vector2) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.position = pos
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(l)
	return l


# --- globe -------------------------------------------------------------------------------------

static func lonlat_to_vec(lon_deg: float, lat_deg: float, radius: float = 1.0) -> Vector3:
	var lon := deg_to_rad(lon_deg)
	var lat := deg_to_rad(lat_deg)
	return Vector3(cos(lat) * sin(lon), sin(lat), cos(lat) * cos(lon)) * radius


## Orientation du globe qui amène (lat, lon) face à la caméra.
static func globe_basis(lat_deg: float, lon_deg: float) -> Basis:
	return Basis(Vector3.RIGHT, deg_to_rad(lat_deg)) * Basis(Vector3.UP, deg_to_rad(-lon_deg))


## Point (lat, lon) du globe orienté sur (centre_lat, centre_lon), en pixels de l'image du globe (côté `px`,
## origine en haut à gauche) ; `z` : vrai s'il est sur la face visible. Même caméra que `_build_globe`.
static func project(lat: float, lon: float, centre_lat: float, centre_lon: float, px: float) -> Dictionary:
	var p: Vector3 = globe_basis(centre_lat, centre_lon) * lonlat_to_vec(lon, lat)
	var visible_side := p.z > 1.0 / CAMERA_DISTANCE + 0.02   # un peu avant l'horizon : nom lisible
	var f := px * 0.5 / tan(deg_to_rad(CAMERA_FOV_DEG * 0.5))
	var depth := CAMERA_DISTANCE - p.z
	return {"pos": Vector2(px * 0.5, px * 0.5) + Vector2(p.x, -p.y) * f / depth, "visible": visible_side}


func _build_globe() -> void:
	globe_viewport = SubViewport.new()
	globe_viewport.size = Vector2i(GLOBE_PX, GLOBE_PX)
	globe_viewport.transparent_bg = true
	globe_viewport.own_world_3d = true
	# Rendu seulement menu ouvert (open/close) : UPDATE_ALWAYS dessinait le globe à chaque image pendant la sortie
	globe_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS if visible else SubViewport.UPDATE_DISABLED
	add_child(globe_viewport)
	var cam := Camera3D.new()
	cam.position = Vector3(0.0, 0.0, CAMERA_DISTANCE)
	cam.fov = CAMERA_FOV_DEG
	globe_viewport.add_child(cam)
	globe_root = Node3D.new()
	globe_viewport.add_child(globe_root)
	var sphere := MeshInstance3D.new()
	var mesh := SphereMesh.new()
	mesh.radius = 1.0
	mesh.height = 2.0
	mesh.radial_segments = 96
	mesh.rings = 48
	sphere.mesh = mesh
	sphere.rotation_degrees.y = TEXTURE_LON_OFFSET_DEG
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var tex := _load_texture(GLOBE_DIR + "globe.jpg")
	if tex != null:
		mat.albedo_texture = tex
	else:
		mat.albedo_color = UiTheme.GLOBE_SEA
	sphere.material_override = mat
	globe_root.add_child(sphere)
	globe_root.add_child(_coast_node())
	globe_view = TextureRect.new()
	globe_view.texture = globe_viewport.get_texture()
	globe_view.custom_minimum_size = Vector2(GLOBE_PX, GLOBE_PX)
	globe_view.anchor_left = 1.0
	globe_view.anchor_right = 1.0
	globe_view.anchor_top = 0.5
	globe_view.anchor_bottom = 0.5
	globe_view.offset_left = -GLOBE_PX - 40.0
	globe_view.offset_right = -40.0
	globe_view.offset_top = -GLOBE_PX * 0.5
	globe_view.offset_bottom = GLOBE_PX * 0.5
	globe_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(globe_view)


## Image lue à l'exécution (le projet est lancé sans passage par l'éditeur : pas de fichiers .import).
static func _load_texture(path: String) -> Texture2D:
	# Octets lus par FileAccess : marche dans le projet et dans le .pck exporté (importeur « keep »).
	var img := Image.new()
	if img.load_jpg_from_buffer(FileAccess.get_file_as_bytes(path)) != OK:
		img = null
	return ImageTexture.create_from_image(img) if img != null else null


func _coast_node() -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var doc = JSON.parse_string(FileAccess.get_file_as_string(GLOBE_DIR + "coast.json")) \
		if FileAccess.file_exists(GLOBE_DIR + "coast.json") else null
	if typeof(doc) != TYPE_DICTIONARY:
		return node
	# Une surface par couche (le moteur en accepte 256 au plus) : segments isolés (PRIMITIVE_LINES).
	var mesh := ArrayMesh.new()
	for pair in [["borders", BORDER_COLOR], ["coast", COAST_COLOR]]:
		var verts := PackedVector3Array()
		for line in doc.get(pair[0], []):
			for i in range(0, line.size() - 3, 2):
				verts.append(lonlat_to_vec(line[i], line[i + 1], 1.002))
				verts.append(lonlat_to_vec(line[i + 2], line[i + 3], 1.002))
		if verts.is_empty():
			continue
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_LINES, arrays)
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = pair[1]
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mesh.surface_set_material(mesh.get_surface_count() - 1, mat)
	node.mesh = mesh
	return node


## Tourne le globe pour que (lat, lon) fasse face à la caméra.
func _orient_globe() -> void:
	globe_root.basis = globe_basis(vm.globe_lat, vm.globe_lon)


# --- affichage ---------------------------------------------------------------------------------

## Ouvre le sélecteur : `routes` (éléments de `routes` de la liste affichée par le menu) donnent les épingles ;
## `current_route` (parcours en cours du menu) est choisi s'il a une épingle.
func open(routes: Array = [], current_route := "") -> void:
	vm.current_route = current_route
	vm.set_pins(routes)
	vm.reset()
	visible = true
	if globe_viewport != null:
		globe_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	update_display()


func close() -> void:
	visible = false
	if globe_viewport != null:
		globe_viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED


## Met l'affichage à jour (à chaque événement ou réponse du core).
func update_display() -> void:
	if not visible:
		return
	_orient_globe()
	title_label.text = TITLE
	body_label.text = _body_text()
	help_label.text = str(STATE_HELP.get(vm.state, ""))
	button_bar.update_display(ButtonHelp.WORLD_PREFIX + vm.help_screen() + ("" if vm.pin_index >= 0 or vm.state != Model.GLOBE else "_none"))
	_canvas.queue_redraw()
	_pins_layer.queue_redraw()


func _body_text() -> String:
	match vm.state:
		Model.GLOBE:
			return "\n".join(pin_card_lines())
		Model.SEARCH:
			var lines := ["Recherche : " + vm.query + "_"]
			if vm.typing:
				lines.append_array(grid_lines())
			var res: Array = vm.results()
			var window := results_window()
			for i in range(window.x, window.y):
				var r: Dictionary = res[i]
				var mark := "▶" if i == vm.place_index and not vm.typing else "  "
				var suffix := "  (parcours)" if r["kind"] == "route" else ""
				lines.append(fit_line(mark + " ", short_name(str(r["name"])), suffix))
			if window.y - window.x < res.size():
				if vm.typing:
					lines.append("  %d en tout (A maintenu : liste)" % res.size())
				else:
					lines.append("  %d / %d" % [vm.place_index + 1, res.size()])
			if res.is_empty() and vm.query.length() >= 2:
				lines.append("  aucun résultat")
			return "\n".join(lines)
	return ""


## Fiche du parcours choisi (globe) : nom, lieu, distance et montée, place dans la liste ; sans choix, ce qu'il
## faut faire, en mots.
func pin_card_lines() -> Array:
	if vm.pins.is_empty():
		return ["Aucun parcours à placer sur le globe.",
			"Les parcours installés avec un lieu y apparaissent (Réglages › Contenus)."]
	var p := vm.focused()
	if p.is_empty():
		var lines: Array = []
		if vm.last_place != "":
			lines.append("Aucun parcours près de « %s »." % short_name(vm.last_place))
		else:
			lines.append("Aucun parcours au centre du globe.")
		lines.append("− et + vont au parcours le plus proche (%d sur le globe)." % vm.pins.size())
		return lines
	var lines: Array = ["▶ " + str(p["name"])]
	if str(p["place"]) != "":
		lines.append("Lieu : " + str(p["place"]))
	var r: Dictionary = p["route"]
	var st = r.get("stats")
	var length = st.get("distance_m", r.get("length_m")) if st is Dictionary else r.get("length_m")
	var numbers: Array = []
	if length is float or length is int:
		numbers.append(CatalogModel._format_fr_km(float(length)))
	if st is Dictionary and (st.get("gain_m") is float or st.get("gain_m") is int):
		numbers.append("%d m de montée" % int(round(float(st["gain_m"]))))
	if not numbers.is_empty():
		lines.append(" · ".join(numbers))
	lines.append("Parcours %d sur %d" % [vm.pin_index + 1, vm.pins.size()])
	lines.append("A : Lancer ce parcours")
	return lines


## Résultats écrits : [premier, après le dernier[. La liste a la main : fenêtre de MAX_RESULTS lignes qui
## suit le choix (comme les listes longues de menu_view.gd) ; en saisie : les premiers seulement.
func results_window() -> Vector2i:
	var n: int = vm.results().size()
	var shown := mini(n, MAX_RESULTS_TYPING if vm.typing else MAX_RESULTS)
	var first := 0
	if not vm.typing and n > shown:
		first = clampi(vm.place_index - shown / 2, 0, n - shown)
	return Vector2i(first, first + shown)


## Nom court d'un résultat : jusqu'à la deuxième virgule (« Sevrier, Annecy » pour le nom complet
## d'OpenStreetMap), puis coupé par « … » au-delà de RESULT_NAME_MAX caractères.
static func short_name(name: String) -> String:
	var out := name.strip_edges()
	if out.length() > RESULT_NAME_MAX:
		var parts := out.split(",")
		if parts.size() > 2:
			out = (parts[0] + "," + parts[1]).strip_edges()
	if out.length() > RESULT_NAME_MAX:
		out = out.left(RESULT_NAME_MAX - 1).strip_edges() + "…"
	return out


## Ligne « repère nom suffixe » tenue dans la largeur du libellé (police du thème, taille 24) : le nom est
## raccourci par « … » tant que la ligne dépasse, sans quoi elle passerait sur deux lignes.
func fit_line(prefix: String, name: String, suffix: String) -> String:
	var font: Font = body_label.get_theme_font("font")
	var size: int = body_label.get_theme_font_size("font_size")
	var width: float = body_label.custom_minimum_size.x - 8.0
	var line := prefix + name + suffix
	if font == null:
		return line
	var cut := name
	while cut.length() > 1 and font.get_string_size(line, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > width:
		cut = cut.left(cut.length() - 1).strip_edges()
		line = prefix + cut + "…" + suffix
	return line


## Grille de saisie au Click (lot O31), une ligne par rangée de la grille, case en focus entre crochets.
func grid_lines() -> Array:
	var items: Array = vm.entry.grid_items()
	var lines: Array = []
	var row: Array = []
	for i in range(items.size()):
		var label := str(items[i]["label"])
		row.append("[%s]" % label if i == vm.entry.cell else " %s " % label)
		var actions := i >= items.size() - 2
		if (not actions and row.size() == Model.TextEntry.GRID_COLUMNS) or i == items.size() - 3 or i == items.size() - 1:
			lines.append("".join(row))
			row = []
	return lines


## Aide des boutons en une ligne (tests graphiques, journal).
func hint_text() -> String:
	return ButtonHelp.text(ButtonHelp.WORLD_PREFIX + vm.help_screen() + ("" if vm.pin_index >= 0 or vm.state != Model.GLOBE else "_none"))


func _draw_canvas() -> void:
	var size := _canvas.size
	body_label.position = Vector2(40.0, 90.0)
	# Explication sous les lignes, sans déborder sur le globe (à droite).
	var help_w := minf(440.0, size.x - GLOBE_PX - 120.0)
	help_w = maxf(help_w, 260.0)
	help_label.custom_minimum_size.x = help_w
	help_label.size.x = help_w
	help_label.position = body_label.position + Vector2(0.0, body_label.get_combined_minimum_size().y + 18.0)


## Place de l'image du globe dans la vue : celle que ses ancres donnent (à droite, centrée en hauteur), calculée
## d'après la taille de la vue pour ne pas attendre la mise en page.
func globe_rect() -> Rect2:
	var full := _view_size()
	return Rect2(Vector2(full.x - GLOBE_PX - 40.0, full.y * 0.5 - GLOBE_PX * 0.5), Vector2(GLOBE_PX, GLOBE_PX))


func _view_size() -> Vector2:
	if size.x > 0.0 and size.y > 0.0:
		return size
	return Vector2(1280, 720)


## Épingles visibles du globe, en pixels de l'écran : [{index, pos, focused}], la choisie en premier, puis les
## plus proches du centre du globe.
func visible_pins() -> Array:
	var out: Array = []
	var area := globe_rect()
	var origin := area.position
	var scale := area.size.x / float(GLOBE_PX)
	for i in range(vm.pins.size()):
		var p: Dictionary = vm.pins[i]
		var pr := project(float(p["lat"]), float(p["lon"]), vm.globe_lat, vm.globe_lon, float(GLOBE_PX))
		if not pr["visible"]:
			continue
		out.append({"index": i, "pos": origin + pr["pos"] * scale, "focused": i == vm.pin_index,
			"d": Model.angular_distance_deg(vm.globe_lat, vm.globe_lon, float(p["lat"]), float(p["lon"]))})
	out.sort_custom(func(a, b):
		if a["focused"] != b["focused"]:
			return a["focused"]
		return a["d"] < b["d"])
	return out


## Noms écrits à côté des épingles : [{index, text, rect}] ; le choisi toujours (« ▶ nom »), puis les autres sans
## chevauchement, MAX_PIN_LABELS au plus.
func pin_labels() -> Array:
	var font: Font = ThemeDB.fallback_font
	var placed: Array = []
	if vm.state != Model.GLOBE:
		return placed
	var screen := Rect2(Vector2.ZERO, _view_size()).grow(-4.0)
	for v in visible_pins():
		if placed.size() >= MAX_PIN_LABELS:
			break
		var p: Dictionary = vm.pins[v["index"]]
		var fsize := PIN_FOCUS_LABEL_SIZE if v["focused"] else PIN_LABEL_SIZE
		var text := ("▶ " if v["focused"] else "") + str(p["name"])
		var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize).x + 10.0
		var h := float(fsize) + 8.0
		var gap := PIN_FOCUS_RADIUS_PX + 4.0
		# À droite de l'épingle, sinon à gauche, au-dessus ou au-dessous : la première place libre dans l'écran.
		var rect := Rect2()
		var found := false
		for off in [Vector2(gap, -h * 0.5), Vector2(-gap - w, -h * 0.5), Vector2(-w * 0.5, -gap - h), Vector2(-w * 0.5, gap)]:
			var cand := Rect2(v["pos"] + off, Vector2(w, h))
			if not screen.encloses(cand):
				continue
			if placed.all(func(o): return not (o["rect"] as Rect2).grow(2.0).intersects(cand)):
				rect = cand
				found = true
				break
		if not found and v["focused"]:   # le choisi est toujours écrit, rentré dans l'écran
			rect = Rect2(v["pos"] + Vector2(gap, -h * 0.5), Vector2(w, h))
			rect.position.x = clampf(rect.position.x, screen.position.x, screen.end.x - w)
			found = true
		if found:
			placed.append({"index": v["index"], "text": text, "rect": rect, "focused": v["focused"], "size": fsize})
	return placed


func _draw_pins() -> void:
	if not visible or vm.state != Model.GLOBE:
		return
	var font: Font = ThemeDB.fallback_font
	for v in visible_pins():
		var r := PIN_FOCUS_RADIUS_PX if v["focused"] else PIN_RADIUS_PX
		_pins_layer.draw_circle(v["pos"], r + 1.5, UiTheme.INK_EDGE)
		_pins_layer.draw_circle(v["pos"], r, ACCENT if v["focused"] else PIN_COLOR)
	var pins_at := {}
	for v in visible_pins():
		pins_at[v["index"]] = v["pos"]
	for l in pin_labels():
		var rect: Rect2 = l["rect"]
		# Trait de l'épingle à son nom : un nom posé à gauche, au-dessus ou au-dessous reste lié à la sienne.
		var at: Vector2 = pins_at.get(l["index"], rect.position)
		var edge := Vector2(clampf(at.x, rect.position.x, rect.end.x), clampf(at.y, rect.position.y, rect.end.y))
		_pins_layer.draw_line(at, edge, TEXT, 1.0)
		_pins_layer.draw_rect(rect, LABEL_BG)
		if l["focused"]:
			_pins_layer.draw_rect(rect, ACCENT, false, 2.0)
		_pins_layer.draw_string(font, rect.position + Vector2(5.0, rect.size.y * 0.5 + float(l["size"]) * 0.35), l["text"],
			HORIZONTAL_ALIGNMENT_LEFT, -1, l["size"], TEXT)
