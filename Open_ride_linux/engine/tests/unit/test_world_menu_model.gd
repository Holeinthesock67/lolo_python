extends SceneTree

## Sélecteur de parcours du globe sans affichage (lot SP1) : épingles prises dans `routes`, parcours suivant et
## précédent, tour du globe, recherche d'un parcours ou d'un lieu, « Lancer ce parcours ».
## Lancement : godot --headless --path engine --script res://tests/unit/test_world_menu_model.gd

const Model := preload("res://scripts/world_menu_model.gd")

var _checked := 0
var _failures := 0


func _check(ok: bool, what: String) -> void:
	_checked += 1
	if not ok:
		_failures += 1
		printerr("[ÉCHEC] ", what)
	else:
		print("[OK] ", what)


## Éléments de `routes` (contrat IPC, champ `pin` du lot SP1), comme le core les envoie.
static func routes() -> Array:
	return [
		{"id": "alpe-d-huez", "name": "Alpe d'Huez", "status": "ready", "pin": {"lat": 45.1, "lon": 6.0, "place": "Oisans"},
			"stats": {"distance_m": 13800.0, "gain_m": 1120.0, "max_grade_pct": 11.5, "duration_s": 3600, "difficulty": 5, "main_climb": null}},
		{"id": "tour-du-lac-d-annecy", "name": "Tour du lac d'Annecy", "status": "ready", "pin": {"lat": 45.9, "lon": 6.1, "place": "Haute-Savoie"}},
		{"id": "ballon-d-alsace", "name": "Ballon d'Alsace", "status": "ready", "pin": {"lat": 47.7, "lon": 6.8, "place": "Vosges"}},
		{"id": "demo-savane", "name": "Route de la Savane", "status": "ready", "pin": {"lat": -2.3, "lon": 34.8, "place": "Serengeti"}},
		{"id": "demo-taiga", "name": "Route de la Taïga", "status": "ready", "pin": {"lat": 62.0, "lon": 31.0, "place": "Carélie"}},
		{"id": "demo-altiplano", "name": "Route de l'Altiplano", "status": "ready", "pin": {"lat": -19.5, "lon": -67.5, "place": "Altiplano, Bolivie"}},
		{"id": "velodrome", "name": "Vélodrome", "status": "ready"},                                       # sans épingle
		{"id": "a-compiler", "name": "Trace à compiler", "status": "to_compile", "pin": {"lat": 1.0, "lon": 1.0, "place": ""}},
		{"id": "mal-forme", "name": "Épingle mal formée", "status": "ready", "pin": {"lat": "45", "lon": 6.0}},
	]


func _init() -> void:
	var m = Model.new()
	m.set_pins(routes())
	_check(m.pins.size() == 6, "épingles : parcours prêts avec une épingle valide seulement (%d)" % m.pins.size())
	var order: Array = []
	for p in m.pins:
		order.append(p["id"])
	_check(order == ["demo-altiplano", "alpe-d-huez", "tour-du-lac-d-annecy", "ballon-d-alsace", "demo-taiga", "demo-savane"],
		"ordre d'ouest en est : %s" % str(order))

	# Ouverture : le parcours en cours du menu est choisi et le globe tourné vers lui.
	m.current_route = "tour-du-lac-d-annecy"
	m.reset()
	_check(m.state == "globe" and m.focused_id() == "tour-du-lac-d-annecy", "ouverture : parcours en cours choisi")
	_check(absf(m.globe_lat - 45.9) < 1e-9 and absf(m.globe_lon - 6.1) < 1e-9, "globe tourné vers le parcours en cours")
	m.current_route = "velodrome"
	m.reset()
	_check(m.focused_id() == "demo-altiplano", "parcours en cours sans épingle : premier parcours choisi")

	# − et + : parcours précédent, suivant, en boucle ; le globe suit.
	m.handle("PLUS_SHORT")
	_check(m.focused_id() == "alpe-d-huez" and absf(m.globe_lon - 6.0) < 1e-9, "+ : parcours suivant, globe tourné vers lui")
	m.handle("MINUS_SHORT")
	m.handle("MINUS_SHORT")
	_check(m.focused_id() == "demo-savane", "− depuis le premier : dernier parcours (boucle)")
	_check(m.handle("A_SHORT") == {"action": "pick_route", "route_id": "demo-savane"}, "A : lancer le parcours choisi")
	_check(m.handle("A_LONG") == {"action": "pick_route", "route_id": "demo-savane"}, "A maintenu (Entrée) : pareil")

	# Tour libre du globe : l'épingle la plus proche du centre, à 20° près, ou aucune.
	m.globe_lat = 45.0
	m.globe_lon = -20.0
	m.handle("RIGHT_SHORT")      # centre 45° N, 10° O : les Alpes sont à ~12°
	_check(m.globe_lon == -10.0 and m.focused_id() == "alpe-d-huez", "droite : globe tourné, parcours le plus proche choisi")
	m.globe_lon = -150.0
	m.globe_lat = 0.0
	m.handle("LEFT_SHORT")       # Pacifique : rien à 20°
	_check(m.pin_index == -1 and m.handle("A_SHORT").is_empty(), "rien au centre : aucun parcours, A ne lance rien")
	m.handle("PLUS_SHORT")
	_check(m.focused_id() == "demo-altiplano", "sans choix, + : premier parcours à l'est du centre")
	m.globe_lon = 175.0
	m.pin_index = -1
	m.handle("PLUS_SHORT")
	_check(m.focused_id() == "demo-altiplano", "sans choix au bout du monde, + : retour au plus à l'ouest")
	var lat0: float = m.globe_lat
	m.handle("MINUS_LONG")
	_check(absf(m.globe_lat - minf(lat0 + 10.0, 80.0)) < 1e-9, "appui long − : incline vers le nord")
	for i in range(20):
		m.handle("PLUS_LONG")
	_check(m.globe_lat == -80.0, "inclinaison bornée à 80°")
	m.globe_lon = 175.0
	m.handle("RIGHT_SHORT")
	_check(absf(m.globe_lon - (-175.0)) < 1e-9, "tour complet : longitude ramenée à [−180 ; 180[")

	# Recherche d'un parcours par son nom, sans accent : « taiga » trouve « Route de la Taïga ».
	m.current_route = ""
	m.reset()
	var act: Dictionary = m.type_text("t")
	_check(act.is_empty() and m.state == "search", "première lettre : recherche ouverte, rien demandé (moins de 2 lettres)")
	act = m.type_text("aiga")
	_check(act == {"action": "world_search", "query": "taiga"}, "lieux demandés au core : %s" % str(act))
	var res: Array = m.results()
	_check(res.size() == 1 and res[0]["kind"] == "route" and res[0]["name"] == "Route de la Taïga", "parcours trouvé par son nom")
	m.handle("A_SHORT")
	_check(m.state == "globe" and m.focused_id() == "demo-taiga" and absf(m.globe_lat - 62.0) < 1e-9, "parcours trouvé : choisi sur le globe")

	# Recherche par la région du parcours, puis un lieu du core : globe tourné, parcours le plus proche choisi.
	m.type_text("vosges")
	_check(m.results().size() == 1 and m.results()[0]["name"] == "Ballon d'Alsace", "parcours trouvé par sa région")
	m.search_request = 12
	m.on_places([{"name": "Sevrier", "lat": 45.86, "lon": 6.14}], 11)
	_check(m.results().size() == 1, "réponse d'une recherche plus ancienne ignorée")
	m.on_places([{"name": "Sevrier", "lat": 45.86, "lon": 6.14}], 12)
	res = m.results()
	_check(res.size() == 2 and res[0]["kind"] == "route" and res[1]["kind"] == "place", "parcours d'abord, puis les lieux")
	m.handle("PLUS_SHORT")
	m.handle("A_SHORT")
	_check(m.state == "globe" and absf(m.globe_lat - 45.86) < 1e-9 and m.focused_id() == "tour-du-lac-d-annecy",
		"lieu choisi : globe tourné vers lui, parcours le plus proche choisi")
	m.type_text("honolulu")
	m.search_request = -1
	m.on_places([{"name": "Honolulu", "lat": 21.3, "lon": -157.8}])
	m.handle("A_SHORT")
	_check(m.pin_index == -1 and m.last_place == "Honolulu", "lieu sans parcours proche : aucun choisi, lieu gardé pour le dire")
	m.handle("MINUS_SHORT")
	_check(m.focused_id() != "" and m.last_place == "", "− : parcours le plus proche à l'ouest, message effacé")

	# Saisie au Click : Y efface, puis revient au globe ; Y sur le globe ferme.
	m.handle("Z_SHORT")
	_check(m.state == "search" and m.typing, "Z : recherche à la grille")
	m.handle("Z_SHORT")                    # écrit la première case
	_check(m.query.length() == 1, "Z à la grille : une lettre écrite")
	m.handle("Y_SHORT")
	_check(m.query == "" and m.state == "search", "Y : efface")
	m.handle("Y_SHORT")
	_check(m.state == "globe", "Y sur un texte vide : retour au globe")
	_check(m.handle("Y_SHORT") == {"action": "close"}, "Y sur le globe : fermer")

	# Liste des résultats au Click : Y revient au globe.
	m.type_text("route")
	_check(m.results().size() == 3 and not m.typing, "« route » : trois parcours, la liste a la main")
	m.handle("PLUS_SHORT")
	_check(m.place_index == 1, "+ : deuxième résultat")
	m.handle("Y_SHORT")
	_check(m.state == "globe", "Y dans la liste : retour au globe")
	_check(m.help_screen() == "globe", "aide des boutons : globe")

	# Aucun parcours avec épingle : rien à choisir, rien ne casse.
	m = Model.new()
	m.set_pins([{"id": "velodrome", "name": "Vélodrome", "status": "ready"}])
	m.reset()
	_check(m.pins.is_empty() and m.pin_index == -1 and m.handle("PLUS_SHORT").is_empty() and m.handle("A_SHORT").is_empty(),
		"sans épingle : rien à choisir")

	# Liste reçue à nouveau (profil, filtre) : le choix reste sur le même parcours.
	m = Model.new()
	m.set_pins(routes())
	m.current_route = "ballon-d-alsace"
	m.reset()
	m.set_pins(routes().slice(1))
	_check(m.focused_id() == "ballon-d-alsace", "nouvelle liste : même parcours choisi")
	_check(absf(Model.angular_distance_deg(0.0, 0.0, 0.0, 90.0) - 90.0) < 1e-6, "distance de grand cercle")
	_check(Model.fold("Taïga Éole") == "taiga eole", "comparaison sans accents ni majuscules")

	print("test_world_menu_model : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
