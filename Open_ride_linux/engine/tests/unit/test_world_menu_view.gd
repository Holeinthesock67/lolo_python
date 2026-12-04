extends SceneTree

## Affichage du sélecteur de parcours du globe (lot SP1) et réunion des parties de réponse du core (lot W11),
## sans écran.
## Lancement : godot --headless --path engine --script res://tests/unit/test_world_menu_view.gd

const View := preload("res://scripts/world_menu_view.gd")
const IpcClientScript := preload("res://scripts/ipc_client.gd")
const ModelTest := preload("res://tests/unit/test_world_menu_model.gd")

var _checked := 0
var _failures := 0
var _received: Array = []


func _check(ok: bool, what: String) -> void:
	_checked += 1
	if not ok:
		_failures += 1
		printerr("[ÉCHEC] ", what)
	else:
		print("[OK] ", what)


func _on_menu(kind: String, msg: Dictionary) -> void:
	_received.append([kind, msg])


func _init() -> void:
	# Géométrie du globe : (lon, lat) → vecteur unitaire ; le centre du globe fait face à la caméra (+z).
	_check(View.lonlat_to_vec(0.0, 0.0).is_equal_approx(Vector3(0, 0, 1)), "lon 0, lat 0 : vers +z")
	_check(View.lonlat_to_vec(90.0, 0.0).is_equal_approx(Vector3(1, 0, 0)), "lon 90 : vers +x")
	_check(View.lonlat_to_vec(10.0, 90.0).is_equal_approx(Vector3(0, 1, 0)), "pôle nord : +y")

	# Projection : le centre du globe au milieu de l'image, l'autre face cachée, l'est à droite.
	var c: Dictionary = View.project(45.0, 6.0, 45.0, 6.0, 560.0)
	_check(c["visible"] and (c["pos"] as Vector2).is_equal_approx(Vector2(280, 280)), "centre du globe : milieu de l'image")
	_check(not View.project(-45.0, -174.0, 45.0, 6.0, 560.0)["visible"], "antipode : caché")
	var east: Dictionary = View.project(45.0, 16.0, 45.0, 6.0, 560.0)
	var north: Dictionary = View.project(55.0, 6.0, 45.0, 6.0, 560.0)
	_check(east["visible"] and (east["pos"] as Vector2).x > 280.0, "est : à droite")
	_check(north["visible"] and (north["pos"] as Vector2).y < 280.0, "nord : en haut")

	# Affichage de bout en bout (lot SP1) : épingles nommées, fiche du parcours choisi, « Lancer ce parcours ».
	var v = View.new()
	root.add_child(v)
	_check(v.globe_rect() == Rect2(680, 80, 560, 560), "globe à droite, centré en hauteur (1280 × 720 sans mise en page)")
	_check(not v.visible, "caché au départ")
	v.open(ModelTest.routes(), "alpe-d-huez")
	_check(v.visible and v.globe_view.visible and v.title_label.text == "Choisir un parcours sur le globe", "globe affiché")
	_check(v.body_label.text.begins_with("▶ Alpe d'Huez") and v.body_label.text.contains("Lieu : Oisans")
		and v.body_label.text.contains("13,8 km · 1120 m de montée") and v.body_label.text.contains("Parcours 2 sur 6")
		and v.body_label.text.contains("A : Lancer ce parcours"), "fiche du parcours choisi : %s" % v.body_label.text)
	_check(v.help_label.text.contains("épingle") and v.help_label.text.contains("Aucun téléchargement"), "globe : explication")
	_check(v.hint_text().begins_with("A : Lancer ce parcours") and v.hint_text().contains("Suivant, précédent")
		and v.hint_text().contains("Clavier — Entrée : Lancer ce parcours") and v.hint_text().contains("Échap : Retour"),
		"globe : boutons du Click et touches du clavier : %s" % v.hint_text())
	# Noms écrits sur les épingles visibles : le choisi avec « ▶ », les voisins (Annecy, Ballon) sans chevauchement.
	var labels: Array = v.pin_labels()
	var texts: Array = []
	for l in labels:
		texts.append(l["text"])
	_check(texts.size() >= 3 and texts[0] == "▶ Alpe d'Huez", "nom du parcours choisi écrit, avec « ▶ » : %s" % str(texts))
	_check(not texts.has("Route de l'Altiplano"), "parcours de l'autre face du globe : pas écrit")
	for i in range(labels.size()):
		for j in range(i + 1, labels.size()):
			_check(not (labels[i]["rect"] as Rect2).intersects(labels[j]["rect"]), "noms sans chevauchement : %s, %s" % [texts[i], texts[j]])
	# Rien au centre : dit en mots, A n'est plus dans l'aide.
	v.vm.globe_lat = 0.0
	v.vm.globe_lon = -150.0
	v.vm.handle("LEFT_SHORT")
	v.update_display()
	_check(v.body_label.text.contains("Aucun parcours au centre") and v.body_label.text.contains("6 sur le globe")
		and not v.hint_text().contains("Lancer"), "rien au centre : expliqué, pas de « Lancer »")
	# Recherche : parcours d'abord, marqués « (parcours) », puis les lieux.
	v.vm.type_text("ve")
	v.vm.on_places([{"name": "Mont Ventoux", "kind": "peak", "lat": 44.17, "lon": 5.27, "cached": true, "source": "base"}])
	v.update_display()
	_check(v.vm.state == "search" and v.body_label.text.contains("Mont Ventoux") and v.pin_labels().is_empty(), "résultats de la recherche")
	v.vm.type_text("rs")    # « vers » : rien
	v.vm.on_places([])
	v.update_display()
	_check(v.body_label.text.contains("aucun résultat"), "aucun résultat dit en mots")
	v.vm.handle("Y_SHORT")
	v.vm.type_text("annecy")
	v.update_display()
	_check(v.body_label.text.contains("Tour du lac d'Annecy  (parcours)"), "parcours trouvé écrit « (parcours) »")
	v.vm.handle("A_SHORT")
	v.update_display()
	_check(v.vm.state == "globe" and v.body_label.text.begins_with("▶ Tour du lac d'Annecy"), "parcours trouvé : fiche sur le globe")
	v.close()
	_check(not v.visible, "fermé")
	# Aucun parcours avec épingle : dit en mots.
	v.open([], "")
	_check(v.body_label.text.contains("Aucun parcours à placer"), "sans épingle : expliqué")
	v.close()
	v.queue_free()

	# Réunion des parties de réponse.
	var ipc = IpcClientScript.new()
	ipc.world_menu_received.connect(_on_menu)
	var part := func(i: int, n: int, rid: int, roads: Array) -> Dictionary:
		return {"type": "world_map", "v": 1, "request_cmd_id": rid, "part": i, "parts": n, "lat": 44.0, "lon": 5.0,
			"radius_m": 8000.0, "truncated": false, "roads": roads}
	ipc._on_world_part("world_map", part.call(2, 2, 7, [{"c": "m", "xz": [1, 2, 3, 4]}]))
	_check(_received.is_empty(), "une partie sur deux : rien")
	ipc._on_world_part("world_map", part.call(1, 2, 7, [{"c": "t", "xz": [0, 0, 5, 5]}]))
	_check(_received.size() == 1 and _received[0][1]["roads"].size() == 2 and _received[0][1]["lat"] == 44.0, "parties réunies, en-tête gardé")
	ipc._on_world_part("world_map", part.call(1, 2, 7, []))      # copie renvoyée : pas de seconde livraison
	ipc._on_world_part("world_map", part.call(2, 2, 7, []))
	_check(_received.size() == 1, "réponse déjà livrée : ignorée")
	ipc._on_world_part("places", {"type": "places", "request_cmd_id": 8, "part": 1, "parts": 1, "items": [{"name": "x"}]})
	_check(_received.size() == 2 and _received[1][0] == "places" and _received[1][1]["items"].size() == 1, "places : une partie")
	ipc._on_world_part("world_map", part.call(1, 1, 9, [{"c": "t", "xz": [0, 0, 5, 5]}]))
	_check(_received.size() == 3, "nouvelle demande : livrée")
	var got_settings := []
	ipc.settings_received.connect(func(m: Dictionary) -> void: got_settings.append(m))
	var setting := func(i: int, n: int, key: String) -> Dictionary:
		return {"type": "settings", "v": 1, "request_cmd_id": 11, "part": i, "parts": n, "items": [{"key": key}]}
	ipc._on_settings_part(setting.call(1, 2, "rider.ftp_w"))
	_check(got_settings.is_empty(), "settings : une partie sur deux, rien")
	ipc._on_settings_part(setting.call(2, 2, "progression.enabled"))
	_check(got_settings.size() == 1 and got_settings[0]["items"].size() == 2, "settings en parties réunies (lot O27)")
	ipc._on_settings_part({"type": "settings", "v": 1, "request_cmd_id": 0, "items": [{"key": "render.fps"}]})
	ipc._on_settings_part({"type": "settings", "v": 1, "request_cmd_id": 0, "items": [{"key": "render.fps"}]})
	_check(got_settings.size() == 3, "settings sans parties : chaque message livré")
	ipc._track_open_world({"route_id": "ow:x", "open_world": {"rev": 3}})
	ipc._track_open_world({"route_id": "ow:x"})
	_check(ipc.open_world.get("rev") == 3, "open_world gardé quand une trame l'omet")
	ipc._track_open_world({"route_id": "demo"})
	_check(ipc.open_world.is_empty(), "hors monde ouvert : vidé")

	ipc.free()
	print("test_world_menu_view : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
