extends RefCounted

## Sélecteur de parcours du globe, sans affichage (lot SP1, décision du propriétaire du 30 novembre : le monde
## ouvert est abandonné, le globe et la recherche de lieux deviennent un sélecteur de parcours). Le globe montre
## une épingle par parcours installé (champ `pin` de `routes`, contrat IPC : `{lat, lon, place}`), son nom écrit ;
## A sur l'épingle choisie : « Lancer ce parcours » (écran Prêt du parcours, menu_flow.gd). Aucun réseau pour les
## épingles : elles viennent des parcours déjà installés. La recherche de lieux reste (liste embarquée du core,
## bases locales, puis Nominatim seulement si le réseau du menu est permis) ; elle trouve aussi les parcours par
## leur nom ou leur région.
##
## `handle(événement)` prend les événements du menu (Click ou clavier) et renvoie l'action à faire : {} (rien),
## {action: "world_search", query}, {action: "pick_route", route_id} ou {action: "close"}. La réponse du core à
## la recherche arrive par `on_places`. Pas de class_name (charger par preload).
##
## Touches : globe — − et + passent au parcours précédent, suivant (d'ouest en est) et tournent le globe vers lui ;
## gauche et droite tournent le globe, appui long sur + ou − l'incline ; l'épingle la plus proche du centre
## (à FOCUS_RADIUS_DEG près) est alors choisie ; A lance le parcours choisi ; Z (ou taper un nom) ouvre la
## recherche ; Y ferme. Recherche (lot O31) — saisie partagée (text_entry.gd) : + et − changent de case,
## maintenus de ligne, Z écrit, Y efface (texte vide : retour), A maintenu passe aux résultats ; résultats —
## − et + choisissent, A valide (un parcours : il est choisi ; un lieu : le globe s'y tourne et choisit le parcours
## le plus proche), Z revient à la grille, Y revient au globe. Au clavier, on tape le nom et la liste garde la main.

const TextEntry := preload("res://scripts/text_entry.gd")
const QUERY_MAX := 40

const GLOBE := "globe"
const SEARCH := "search"

const ROTATE_STEP_DEG := 10.0
const TILT_STEP_DEG := 10.0
const MAX_TILT_DEG := 80.0
## Rayon (degrés de grand cercle) autour du centre du globe où l'épingle la plus proche est choisie après un
## tour du globe ou un lieu trouvé ; au-delà, aucun parcours n'est choisi (dit en mots par la vue).
const FOCUS_RADIUS_DEG := 20.0
## Parcours trouvés par la recherche, en tête des résultats, au plus.
const MAX_ROUTE_RESULTS := 8

var state := GLOBE
## Centre du globe (degrés) et inclinaison.
var globe_lon := 6.0
var globe_lat := 45.0
## Épingles : [{id, name, lat, lon, place, route}] triées d'ouest en est ; `route` : l'élément de `routes` reçu.
var pins: Array = []
## Épingle choisie (indice dans `pins`), -1 : aucune.
var pin_index := -1
## Parcours en cours du menu (`menu.world_id`) : choisi à l'ouverture s'il a une épingle.
var current_route := ""
## Dernier lieu trouvé par la recherche sans parcours proche (message de la vue), "" sinon.
var last_place := ""
## Recherche : texte saisi (`entry`, `query`), lieux reçus du core (`places`), ligne choisie dans `results()` ;
## `typing` : la saisie a la main, sinon la liste des résultats.
var entry = TextEntry.new(QUERY_MAX, ["'"])
var query: String:
	get:
		return entry.text
	set(value):
		entry.text = value
var typing := true
var places: Array = []
## Identifiant de commande de la dernière recherche envoyée (posé par main.gd) ; -1 : inconnu.
var search_request := -1
var place_index := 0


## Épingles reçues : les éléments de `routes` (déjà filtrés par le menu : liste du mode affiché) qui portent un
## `pin` valide et sont prêts à rouler. Ordre d'ouest en est, puis du nord au sud, puis par nom.
func set_pins(routes: Array) -> void:
	var keep_id := focused_id()
	pins = []
	for r in routes:
		if not (r is Dictionary) or str(r.get("id", "")) == "" or str(r.get("status", "ready")) != "ready":
			continue
		var p = r.get("pin")
		if not (p is Dictionary) or not _is_number(p.get("lat")) or not _is_number(p.get("lon")):
			continue
		pins.append({"id": str(r["id"]), "name": str(r.get("name", r["id"])), "lat": float(p["lat"]),
			"lon": _wrap_lon(float(p["lon"])), "place": str(p.get("place", "")), "route": r})
	pins.sort_custom(func(a, b):
		if a["lon"] != b["lon"]:
			return a["lon"] < b["lon"]
		if a["lat"] != b["lat"]:
			return a["lat"] > b["lat"]
		return a["name"] < b["name"])
	pin_index = _index_of(keep_id)


func reset() -> void:
	state = GLOBE
	query = ""
	entry.cell = 0
	typing = true
	places = []
	place_index = 0
	last_place = ""
	pin_index = _index_of(current_route)
	if pin_index < 0 and not pins.is_empty():
		pin_index = 0
	_center_on_focus()


func focused() -> Dictionary:
	return pins[pin_index] if pin_index >= 0 and pin_index < pins.size() else {}


func focused_id() -> String:
	return str(focused().get("id", ""))


# --- événements ------------------------------------------------------------------------------

func handle(event: String) -> Dictionary:
	match state:
		GLOBE:
			return _on_globe(event)
		SEARCH:
			return _on_search(event)
	return {}


func _on_globe(event: String) -> Dictionary:
	match event:
		"Y_SHORT":
			return {"action": "close"}
		"LEFT_SHORT":
			globe_lon = _wrap_lon(globe_lon - ROTATE_STEP_DEG)
			_focus_nearest()
		"RIGHT_SHORT":
			globe_lon = _wrap_lon(globe_lon + ROTATE_STEP_DEG)
			_focus_nearest()
		"PLUS_LONG":
			globe_lat = clampf(globe_lat - TILT_STEP_DEG, -MAX_TILT_DEG, MAX_TILT_DEG)
			_focus_nearest()
		"MINUS_LONG":
			globe_lat = clampf(globe_lat + TILT_STEP_DEG, -MAX_TILT_DEG, MAX_TILT_DEG)
			_focus_nearest()
		"PLUS_SHORT":
			_step_pin(1)
		"MINUS_SHORT":
			_step_pin(-1)
		"A_SHORT", "A_LONG":
			if pin_index >= 0:
				return {"action": "pick_route", "route_id": focused_id()}
		"Z_SHORT":
			_open_search()
	return {}


## Parcours suivant (1) ou précédent (-1) d'ouest en est, en boucle ; sans choix : le plus proche à l'est
## (ou à l'ouest) du centre du globe.
func _step_pin(direction: int) -> void:
	if pins.is_empty():
		return
	last_place = ""
	if pin_index < 0:
		pin_index = 0 if direction > 0 else pins.size() - 1
		for i in range(pins.size()):
			var k: int = i if direction > 0 else pins.size() - 1 - i
			if (direction > 0 and pins[k]["lon"] >= globe_lon) or (direction < 0 and pins[k]["lon"] <= globe_lon):
				pin_index = k
				break
	else:
		pin_index = (pin_index + direction + pins.size()) % pins.size()
	_center_on_focus()


func _center_on_focus() -> void:
	var p := focused()
	if p.is_empty():
		return
	globe_lon = float(p["lon"])
	globe_lat = clampf(float(p["lat"]), -MAX_TILT_DEG, MAX_TILT_DEG)


## Épingle la plus proche du centre du globe, à FOCUS_RADIUS_DEG près ; aucune au-delà.
func _focus_nearest() -> void:
	last_place = ""
	pin_index = nearest_pin(globe_lat, globe_lon, FOCUS_RADIUS_DEG)


func nearest_pin(lat: float, lon: float, radius_deg: float) -> int:
	var best := -1
	var best_d := radius_deg
	for i in range(pins.size()):
		var d := angular_distance_deg(lat, lon, float(pins[i]["lat"]), float(pins[i]["lon"]))
		if d <= best_d:
			best_d = d
			best = i
	return best


func _open_search() -> void:
	state = SEARCH
	query = ""
	entry.cell = 0
	typing = true
	places = []
	place_index = 0


## Résultats de la recherche : parcours dont le nom contient le texte, puis ceux dont le lieu le contient (au plus
## MAX_ROUTE_RESULTS en tout), puis les lieux reçus du core. Élément : {kind: "route" | "place", name, detail, index (épingle) | lat, lon}.
func results() -> Array:
	var out: Array = []
	var q := fold(query.strip_edges())
	if q.length() >= 2:
		for key in ["name", "place"]:
			for i in range(pins.size()):
				var p: Dictionary = pins[i]
				if out.size() < MAX_ROUTE_RESULTS and fold(str(p[key])).contains(q) \
						and (key == "name" or not fold(str(p["name"])).contains(q)):
					out.append({"kind": "route", "name": str(p["name"]), "detail": str(p["place"]), "index": i})
	for pl in places:
		if pl is Dictionary:
			out.append({"kind": "place", "name": str(pl.get("name", "?")), "detail": "",
				"lat": float(pl.get("lat", 0.0)), "lon": float(pl.get("lon", 0.0))})
	return out


## Texte sans accents ni majuscules, pour comparer (« Taïga » trouve « taiga »).
static func fold(text: String) -> String:
	var out := text.to_lower()
	for pair in [["àâä", "a"], ["éèêë", "e"], ["îï", "i"], ["ôö", "o"], ["ùûü", "u"], ["ç", "c"], ["ñ", "n"], ["á", "a"], ["í", "i"], ["ó", "o"], ["ú", "u"]]:
		for ch in pair[0]:
			out = out.replace(ch, pair[1])
	return out


func _on_search(event: String) -> Dictionary:
	if typing:
		return _on_typing(event)
	var res := results()
	match event:
		"Y_SHORT":
			state = GLOBE
		"Z_SHORT":
			typing = true
		"MINUS_SHORT", "LEFT_SHORT":
			place_index = maxi(0, place_index - 1)
		"PLUS_SHORT", "RIGHT_SHORT":
			place_index = mini(maxi(0, res.size() - 1), place_index + 1)
		"A_SHORT", "A_LONG":
			if place_index < res.size():
				_choose_result(res[place_index])
	return {}


## Résultat validé : un parcours est choisi ; un lieu tourne le globe vers lui et choisit le parcours le plus
## proche (aucun dans FOCUS_RADIUS_DEG : la vue le dit). Retour au globe dans les deux cas.
func _choose_result(r: Dictionary) -> void:
	state = GLOBE
	if r["kind"] == "route":
		pin_index = int(r["index"])
		last_place = ""
		_center_on_focus()
		return
	globe_lat = clampf(float(r["lat"]), -MAX_TILT_DEG, MAX_TILT_DEG)
	globe_lon = _wrap_lon(float(r["lon"]))
	pin_index = nearest_pin(float(r["lat"]), float(r["lon"]), FOCUS_RADIUS_DEG)
	last_place = str(r["name"]) if pin_index < 0 else ""


## Saisie du nom au Click : comme le nom d'un profil (text_entry.gd) ; Valider passe aux résultats.
func _on_typing(event: String) -> Dictionary:
	match event:
		"PLUS_SHORT", "RIGHT_SHORT", "A_SHORT":
			entry.move(1)
		"MINUS_SHORT", "LEFT_SHORT":
			entry.move(-1)
		"PLUS_LONG", "MINUS_LONG":
			entry.move(TextEntry.GRID_COLUMNS * (1 if event == "PLUS_LONG" else -1))
		"Z_SHORT":
			match entry.press_cell(entry.cell_id()):
				TextEntry.VALIDATE:
					_show_results()
				"changed":
					return _search_action()
		"A_LONG":
			_show_results()
		"Y_SHORT":
			if entry.backspace():
				return _search_action()
			state = GLOBE
	return {}


## Résultats : la liste prend la main s'il y en a.
func _show_results() -> void:
	if not results().is_empty():
		typing = false
		place_index = 0


## Saisie de texte (clavier) : sur le globe, ouvre la recherche ; en recherche, complète le nom.
func type_text(text: String) -> Dictionary:
	if state == GLOBE:
		_open_search()
	typing = false   # au clavier, la liste garde la main : − et + choisissent, A valide
	for ch in text:
		entry.type_text(ch)
	return _search_action()


func backspace() -> Dictionary:
	if state != SEARCH or not entry.backspace():
		return {}
	return _search_action()


func _search_action() -> Dictionary:
	place_index = 0
	if query.strip_edges().length() < 2:
		places = []
		return {}
	return {"action": "world_search", "query": query.strip_edges()}


# --- réponses du core ------------------------------------------------------------------------

func on_places(items: Array, request_cmd_id: int = -1) -> void:
	# Réponses dans le désordre (bancs du 25 novembre : « sevrie » affiché après « sevrier ») : seule la réponse à
	# la dernière recherche envoyée (`search_request`) remplace la liste ; -1 des deux côtés : pas de contrôle.
	if request_cmd_id >= 0 and search_request >= 0 and request_cmd_id != search_request:
		return
	places = items
	place_index = 0


# --- géométrie -------------------------------------------------------------------------------

static func _wrap_lon(lon: float) -> float:
	return fposmod(lon + 180.0, 360.0) - 180.0


static func _is_number(v: Variant) -> bool:
	return v is float or v is int


## Distance de grand cercle entre deux points, en degrés.
static func angular_distance_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
	var a := deg_to_rad(lat1)
	var b := deg_to_rad(lat2)
	var c := sin(a) * sin(b) + cos(a) * cos(b) * cos(deg_to_rad(lon2 - lon1))
	return rad_to_deg(acos(clampf(c, -1.0, 1.0)))


func _index_of(route_id: String) -> int:
	if route_id == "":
		return -1
	for i in range(pins.size()):
		if pins[i]["id"] == route_id:
			return i
	return -1


## Écran de l'aide des boutons (button_help.gd) : l'état, ou `search_results` quand la liste a la main.
func help_screen() -> String:
	return "search_results" if state == SEARCH and not typing else state
