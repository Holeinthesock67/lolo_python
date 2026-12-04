extends SceneTree

## Tests sans écran du déroulé des menus `menu_flow.gd` et de leur affichage (Lot N6).
## Lancement : godot --headless --path engine --script res://tests/unit/test_menu_flow.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")
const RogueMenuModel := preload("res://scripts/rogue/rogue_menu_model.gd")
const SettingsViewModel := preload("res://scripts/settings_view_model.gd")
const MenuView := preload("res://scripts/menu_view.gd")
const MenuModel := preload("res://scripts/menu_model.gd")

const ROUTES := [
	{"id": "demo", "name": "Démo", "length_m": 4000.0, "is_loop": true, "status": "ready"},
	{"id": "vosges", "name": "Vosges", "length_m": 32000.0, "is_loop": false, "status": "ready"},
	{"id": "nouveau", "name": "Nouveau GPX", "length_m": 12000.0, "status": "to_compile"},
]
const WORKOUTS := [{"id": "sweet", "name": "Sweet spot", "duration_s": 3600, "selectable": true}]

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _ids(f) -> Array:
	return f.state()["items"].map(func(it): return it["id"])


func _focus_id(f) -> String:
	var st: Dictionary = f.state()
	return "" if st["focus"] < 0 else str(st["items"][st["focus"]]["id"])


func _test_full_session() -> void:
	var f = MenuFlow.new()
	f.connect_done = true   # écran de connexion : _test_connect_screen
	_check(not f.is_visible(), "menu caché avant le premier état")
	_check(f.handle("A_LONG").is_empty(), "aucune action sans état")
	var acts: Array = f.on_state({"session_state": "IDLE"})
	_check(acts == [{"action": "list"}], "listes demandées au premier état visible")
	_check(f.on_state({"session_state": "IDLE"}).is_empty(), "listes demandées une seule fois")
	f.set_routes(ROUTES)
	f.set_workouts(WORKOUTS)
	_check(f.is_visible() and f.state()["screen"] == "home", "accueil affiché en IDLE")
	_check(f.state()["items"][0]["label"] == "Parcours : à choisir", "accueil : parcours à choisir")
	f.handle("A_LONG")   # Parcours
	_check(f.state()["screen"] == "routes", "liste des parcours")
	var routes: Array = f.state()["items"]
	var to_compile: Array = routes.filter(func(it): return it["id"] == "nouveau")
	_check(to_compile.size() == 1 and not to_compile[0]["enabled"] and to_compile[0]["detail"] != "",
			"parcours à compiler désactivé avec sa raison (critère 3)")
	f.handle("PLUS_SHORT")   # 2ᵉ parcours
	var sel: Dictionary = f.handle("A_LONG")
	_check(sel.get("action") == "select_route" and sel.get("route_id") == _ids_route(routes, 1),
			"2ᵉ parcours choisi : select_route %s" % str(sel))
	_check(f.state()["screen"] == "home" and f.state()["items"][0]["label"] == "Parcours : Vosges",
			"retour à l'accueil, monde affiché : %s" % f.state()["items"][0]["label"])
	f.on_state({"session_state": "READY", "route_id": "vosges"})
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")   # Session ERG
	f.handle("A_LONG")
	_check(f.state()["screen"] == "workouts", "Session ERG : liste des entraînements")
	f.handle("PLUS_SHORT")
	var wk: Dictionary = f.handle("A_LONG")
	_check(wk == {"action": "select_workout", "workout_id": "sweet"}, "entraînement choisi : %s" % str(wk))
	_check(f.state()["screen"] == "ready" and "ERG" in f.state()["title"] and "Vosges" in f.state()["title"],
			"écran Prêt : %s" % f.state()["title"])
	_check(f.handle("A_LONG") == {"action": "start"}, "Démarrer")
	f.on_state({"session_state": "RUNNING"})
	_check(not f.is_visible(), "menu caché en RUNNING")
	_check(f.handle("A_LONG").is_empty(), "en RUNNING, les appuis ne naviguent pas")
	f.on_state({"session_state": "PAUSED"})
	_check(f.is_visible() and f.state()["screen"] == "pause" and _focus_id(f) == "resume",
			"pause : écran de pause, focus sur Reprendre")
	_check(f.handle("A_LONG") == {"action": "resume"}, "Reprendre")
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "PAUSED"})
	f.handle("PLUS_SHORT")
	var clock := [100000]   # horloge des essais (ms) : garde du bilan (retours du 28 novembre)
	f.now_ms = func() -> int: return clock[0]
	_check(f.handle("A_LONG") == {"action": "end_session", "save": true}, "Terminer et enregistrer")
	f.on_state({"session_state": "FINISHED", "summary": {"duration_s": 300.0, "distance_m": 2500.0}})
	_check(f.state()["screen"] == "summary" and f.summary.get("distance_m") == 2500.0, "bilan affiché en FINISHED")
	clock[0] += 800   # second A maintenu du Click, 0,8 s après (journal du 28/11, run Cyber-Rogue)
	_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "summary", "bilan : A maintenu qui déborde de la fin ignoré")
	_check(f.handle("Y_SHORT").is_empty() and f.state()["screen"] == "summary", "bilan : Y aussitôt après la fin ignoré")
	f.handle("PLUS_SHORT")   # naviguer reste permis
	clock[0] += 1300
	f.menu.focus_item("details")
	_check(f.handle("A_LONG").is_empty() and f.show_details, "Voir le bilan détaillé")
	f.menu.focus_item("new_session")
	_check(f.handle("A_LONG") == MAIN_MENU_VOSGES and f.state()["screen"] == "home",
			"Menu principal : accueil, entraînement retiré, listes redemandées et monde rechargé")
	_check(f.state()["items"][0]["label"] == "Parcours : Vosges", "le parcours reste choisi après la séance")
	f.on_state({"session_state": "FINISHED"})
	f.handle("MINUS_SHORT")   # Quitter (dernier élément de l'accueil)
	f.handle("A_LONG")
	_check(f.state()["screen"] == "confirm" and _focus_id(f) == "no", "Quitter demande confirmation, focus sur Non")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "quit"}, "Oui : quitter")


func _ids_route(items: Array, index: int) -> String:
	return str(items[index]["id"])


## Invite de fin de séance (1er novembre) : entraînement fini, la pause s'ouvre sur « Terminer et enregistrer »
## et le dit sur sa ligne d'état ; une pause ordinaire garde Reprendre en premier.
func _test_pause_after_workout_done() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "RUNNING", "mode": "SIM", "workout_done": {"workout_name": "Sweet spot"}})
	f.on_state({"session_state": "PAUSED", "pause_reason": "user", "mode": "SIM",
		"workout_done": {"workout_name": "Sweet spot"}})
	_check(f.state()["screen"] == "pause" and _focus_id(f) == "end_save",
		"entraînement fini : pause ouverte sur Terminer et enregistrer")
	_check(f.state()["status"] == MenuFlow.PAUSE_WORKOUT_DONE, "ligne d'état : A maintenu pour terminer et enregistrer")
	_check(f.handle("A_LONG") == {"action": "end_session", "save": true}, "Y puis A maintenu : terminer et enregistrer")
	var g = MenuFlow.new()
	g.connect_done = true
	g.on_state({"session_state": "RUNNING", "mode": "ERG"})
	g.on_state({"session_state": "PAUSED", "pause_reason": "user", "mode": "ERG"})
	_check(_focus_id(g) == "resume" and g.state()["status"] == "", "pause ordinaire : focus sur Reprendre, pas d'invite")
	var h = MenuFlow.new()
	h.connect_done = true
	h.on_state({"session_state": "RUNNING", "workout_done": {"workout_name": "x"}})
	h.on_state({"session_state": "PAUSED", "pause_reason": "trainer_lost", "workout_done": {"workout_name": "x"}})
	_check(h.state()["status"] == MenuFlow.PAUSE_REASONS["trainer_lost"], "pause subie : la raison passe avant l'invite")


## Lot N17 : « Faire demi-tour » proposé sur un parcours seulement (mêmes refus que le core), commande u_turn
## après confirmation, retour à la pause ; distance de la fiche de la pause croissante à rebours.
func _test_u_turn_entry() -> void:
	_check(MenuFlow.u_turn_allowed_of({"route_id": "vosges", "mode": "SIM"}), "demi-tour : parcours en SIM")
	_check(MenuFlow.u_turn_allowed_of({"route_id": "vosges", "mode": "ERG"}), "demi-tour : parcours en ERG")
	_check(not MenuFlow.u_turn_allowed_of({"route_id": "ow:abc", "mode": "SIM"}), "pas de demi-tour en monde ouvert")
	_check(not MenuFlow.u_turn_allowed_of({"route_id": null, "mode": "ROGUE"}), "pas de demi-tour en run Cyber-Rogue")
	_check(not MenuFlow.u_turn_allowed_of({"route_id": "vosges", "survivor": {}}), "pas de demi-tour en Dernier survivant")
	_check(not MenuFlow.u_turn_allowed_of({"route_id": "vosges", "gp": {}}), "pas de demi-tour en Grand Prix")
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "RUNNING", "route_id": "vosges", "mode": "SIM", "t": 600.0, "s": 3000.0})
	f.on_state({"session_state": "PAUSED", "pause_reason": "user", "route_id": "vosges", "mode": "SIM",
		"t": 600.0, "s": 3000.0})
	var ids: Array = []
	for it in f.state()["items"]:
		ids.append(str(it["id"]))
	_check(ids.slice(0, 4) == ["resume", "end_save", "abandon", "u_turn"], "pause : Faire demi-tour après Abandonner (%s)" % str(ids))
	for i in range(3):
		f.handle("PLUS_SHORT")
	_check(_focus_id(f) == "u_turn", "focus sur Faire demi-tour")
	f.handle("A_LONG")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "u_turn"}, "Oui : commande u_turn")
	_check(f.state()["screen"] == "pause", "retour à la pause après le demi-tour")
	f.on_state({"session_state": "PAUSED", "pause_reason": "user", "route_id": "vosges", "mode": "SIM", "dir": -1,
		"t": 600.0, "s": 3000.0})
	f.on_state({"session_state": "RUNNING", "route_id": "vosges", "mode": "SIM", "dir": -1, "t": 700.0, "s": 2600.0})
	f.on_state({"session_state": "PAUSED", "pause_reason": "user", "route_id": "vosges", "mode": "SIM", "dir": -1,
		"t": 700.0, "s": 2600.0})
	var tiles: Array = f.card(f.state()).get("tiles", [])
	_check(not tiles.is_empty() and str(tiles[1]["value"]) == "3,4", "fiche de la pause : 3,4 km parcourus à rebours (%s)" % str(tiles))


func _test_abandon_and_summary_quit() -> void:
	var f = MenuFlow.new()
	f.connect_done = true   # écran de connexion : _test_connect_screen
	_check(f.on_state({"session_state": "RUNNING"}) == [{"action": "list"}],
			"listes demandées même en RUNNING (profils des blocs ERG avec --autostart)")
	f.on_state({"session_state": "PAUSED"})
	f.handle("PLUS_SHORT")   # Terminer et enregistrer
	f.handle("PLUS_SHORT")   # Abandonner (avant les lignes modifiables de la pause, lot O18)
	f.handle("A_LONG")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "end_session", "save": false}, "Abandonner après confirmation")
	f.on_state({"session_state": "IDLE"})
	_check(f.state()["screen"] == "home", "séance abandonnée sans bilan : accueil")
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {}})
	f.handle("MINUS_SHORT")   # Quitter depuis le bilan
	f.handle("A_LONG")
	_check(f.state()["screen"] == "confirm", "Quitter depuis le bilan : confirmation")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "quit"}, "Quitter depuis le bilan")
	f.list_failed("routes")
	var g = MenuFlow.new()
	g.connect_done = true
	g.on_state({"session_state": "IDLE"})
	g.list_failed("routes")
	g.handle("A_LONG")
	var items: Array = g.state()["items"]
	_check(items.size() == 3 and not items[0]["enabled"] and items[1]["id"] == "_add_route",
		"liste indisponible : élément désactivé, aide de fin de liste gardée")
	g.lists_needed()
	_check(g.on_state({"session_state": "IDLE"}) == [{"action": "list"}], "core relancé : listes redemandées")


## Fin de séance (15 novembre) : « Rejouer » garde parcours, mode et choix et ouvre l'écran Prêt, l'accueil derrière ;
## « Menu principal » ramène à l'accueil.
func _test_summary_replay_and_main_menu() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.menu.world_id = "vosges"
	f.menu.prepare_wtf()
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {}})
	var labels: Array = f.state()["items"].map(func(it): return it["label"])
	_check(labels.slice(0, 2) == ["Rejouer", "Menu principal"] and _focus_id(f) == "replay",
		"bilan : Rejouer (focus) puis Menu principal (%s)" % str(labels))
	_check(f.handle("A_LONG") == {"action": "list", "route_id": "vosges"}, "Rejouer : le parcours est rechargé")
	_check(f.state()["screen"] == "ready" and f.menu.mode == "wtf", "Rejouer : écran Prêt du même mode")
	f.handle("Y_SHORT")
	_check(f.state()["screen"] == "home", "Retour depuis le Prêt rejoué : l'accueil")
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {}})
	f.menu.focus_item("new_session")
	_check(f.handle("A_LONG") == MAIN_MENU_VOSGES and f.state()["screen"] == "home"
		and f.menu.mode == "free", "Menu principal : l'accueil, mode remis à la session libre")
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {}})
	_check(f.handle("Y_SHORT") == MAIN_MENU_VOSGES and f.state()["screen"] == "home",
		"Retour (Y) depuis la fin de séance : Menu principal")


const MAIN_MENU_VOSGES := {"action": "sequence", "list": [{"action": "select_workout", "workout_id": null},
	{"action": "list", "route_id": "vosges"}]}


## Fin de séance (20 novembre) : « Rejouer » suit le dernier lancement, « Menu principal » le même accueil
## après tous les modes.
func _finish_session(f) -> void:
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {}})


func _test_summary_same_for_all_modes() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.menu.world_id = "vosges"
	# Cyber-Rogue : la run est effacée par le core à la fin ; « Rejouer » rouvre son écran de départ.
	f._note_launch_of({"action": "start_run", "args": {}})
	f.menu.set_rogue_ready("Objectif : boss")
	f._note_launch_of({"action": "start"})   # « Démarrer » de l'écran Prêt du Rogue : la run reste à rejouer
	_check(f.last_launch == "start_run", "Démarrer du Rogue après start_run : la run reste le lancement")
	_finish_session(f)
	_check(f.handle("A_LONG") == {"action": "list", "route_id": "vosges"}
		and f.state()["screen"] == RogueMenuModel.SCREEN and f.menu.mode == "free",
		"Rejouer après une run : écran de départ du Cyber-Rogue (%s)" % f.state()["screen"])
	f.handle("Y_SHORT")
	_check(f.state()["screen"] == "home", "Retour depuis le départ du Rogue rejoué : l'accueil")
	# Monde ouvert : lancé depuis le globe (main.gd) ; « Rejouer » rouvre le globe.
	f.note_launch("start_open_world")
	_finish_session(f)
	_check(f.handle("A_LONG") == {"action": "sequence", "list": [{"action": "list"}, {"action": "open_world_menu"}]}
		and f.state()["screen"] == "home", "Rejouer après le monde ouvert : le globe, l'accueil derrière")
	# Séance du jour d'un plan : rejouée comme entraînement, sans plan_day (séance du jour suivante sinon).
	f.menu.prepare_start("Séance du jour", {"plan_day": true})
	f._note_launch_of(f.handle("A_LONG"))
	_check(f.last_launch == "start", "Démarrer de l'écran Prêt : lancement « start »")
	_finish_session(f)
	f.handle("A_LONG")
	_check(f.state()["screen"] == "ready" and f.menu.mode == "erg" and not f.menu.start_args.has("plan_day"),
		"Rejouer la séance du plan : écran Prêt ERG, sans plan_day (%s)" % str(f.menu.start_args))
	# Menu principal : mode libre après tous les modes, entraînement du core retiré.
	for prep in ["erg", "grandprix", "track", "coach"]:
		match prep:
			"erg": f.menu.prepare_start("ERG court", {})
			"grandprix": f.menu.mode = "grandprix"
			"track": f.menu.prepare_track()
			"coach": f.menu.prepare_coach_race("Course", {}, "conseil")
		_finish_session(f)
		f.menu.focus_item("new_session")
		_check(f.handle("A_LONG") == MAIN_MENU_VOSGES and f.menu.mode == "free" and f.menu.route_mode == ""
			and f.state()["screen"] == "home", "Menu principal après %s : accueil en session libre" % prep)


func _test_view() -> void:
	var f = MenuFlow.new()
	f.connect_done = true   # écran de connexion : _test_connect_screen
	f.on_state({"session_state": "IDLE"})
	var many: Array = []
	for i in range(9):
		many.append({"id": "r%d" % i, "name": "Parcours %d" % i, "length_m": 1000.0 * (i + 1), "status": "ready"})
	for extra in ["9b", "9c"]:   # la liste dépasse la fenêtre de MAX_VISIBLE_ITEMS éléments
		many.append({"id": "r" + extra, "name": "Parcours " + extra, "length_m": 20000.0, "status": "ready"})
	f.set_routes(many)
	var v = MenuView.new()
	var state := {"session_state": "IDLE", "trainer_status": "MOCK", "input_status": "KEYBOARD"}
	v.update_display(f.state(), state, {}, false)
	_check(v.title_label.text == "OpenRide" and v.items_text().begins_with("[Parcours : "), "accueil : %s" % v.items_text())
	_check(v.devices.visible and v.devices.text().contains("Trainer"), "état des appareils : %s" % v.devices.text())
	f.handle("A_LONG")
	for i in range(7):
		f.handle("PLUS_SHORT")
	v.update_display(f.state(), state, {}, false)
	var shown := v.items_text().split(" | ")
	_check(shown.size() == MenuView.MAX_VISIBLE_ITEMS and v.items_text().contains("[Parcours 7"),
			"longue liste : fenêtre autour du focus (%s)" % v.items_text())
	_check(v.more_label.text == "8 / 14", "position dans la liste (tri puis aide en dernier) : %s" % v.more_label.text)
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {"duration_s": 1800.0, "distance_m": 15000.0,
			"avg_power_w": 210.0, "fit_path": "/x/y/seance.fit", "blocks": [[1, 200.0, 200.0], [2, 260.0, 230.0]]}})
	f.menu.focus_item("details")
	f.handle("A_LONG")   # détails
	v.update_display(f.state(), state, f.summary, f.show_details)
	_check(v.summary.visible and not v.devices.visible and v.summary.text().contains("Distance 15,00 km"),
			"bilan : %s" % v.summary.text())
	_check(v.summary.fit_label.text.contains("seance.fit"), "fichier FIT : %s" % v.summary.fit_label.text)
	_check(v.summary.blocks_box.get_child_count() == 2, "bilan détaillé : un bloc par ligne")
	# Paliers de `fit` quand la carte ne tient pas même resserrée : blocs sur deux colonnes, courbe cachée.
	v.summary.update_display({"duration_s": 1800.0, "distance_m": 15000.0, "blocks": [[1, 200.0, 200.0]],
			"power_profile": {"step_s": 10, "power_w": [150, 200, 180], "target_w": null}}, true)
	v.summary.fit(600.0, func() -> bool: return false)
	_check(v.summary.blocks_box.columns == 2 and not v.summary.chart_box.visible,
			"bilan trop haut : blocs sur deux colonnes, courbe de puissance cachée")
	v.summary.fit(600.0, func() -> bool: return true)
	_check(v.summary.blocks_box.columns == 1 and v.summary.chart_box.visible,
			"bilan qui tient : un bloc par ligne, courbe affichée")
	v.free()


const DEV_ALL := {"trainer": {"status": "CONNECTED", "name": "HomeTrainer 0001", "address": null},
	"click": [{"side": "plus", "status": "CONNECTED", "battery_pct": 80},
		{"side": "minus", "status": "CONNECTED", "battery_pct": 70}],
	"hr": {"status": "NONE", "source": null, "battery_pct": null}}


func _dev(minus_status: String, trainer_status := "CONNECTED") -> Dictionary:
	var d: Dictionary = DEV_ALL.duplicate(true)
	d["click"][1]["status"] = minus_status
	d["trainer"]["status"] = trainer_status
	return d


func _test_connect_screen() -> void:
	var f = MenuFlow.new()
	f.on_state({"session_state": "IDLE", "trainer_status": "SEARCHING", "devices": _dev("SEARCHING", "SEARCHING")}, 10.0)
	_check(f.state()["screen"] == "connect", "écran de connexion des appareils au premier état")
	_check(_focus_id(f) == "continue" and f.state()["items"][0]["label"] == "Passer"
			and "trainer" in f.state()["items"][0]["detail"], "« Passer » nomme ce qui manque : %s" % str(f.state()["items"][0]))
	# Trainer relié, un seul boîtier : passage unilatéral proposé, pas d'attente.
	f.on_state({"session_state": "IDLE", "trainer_status": "CONNECTED", "devices": _dev("SEARCHING")}, 11.0)
	_check(f.state()["items"][0]["detail"] == "un seul boîtier du Click", "Passer : un seul boîtier du Click")
	f.on_state({"session_state": "IDLE", "trainer_status": "CONNECTED"}, 30.0)   # trame sans `devices`
	_check(f.state()["screen"] == "connect", "trame sans devices : dernier objet gardé, on attend toujours")
	_check(f.with_devices({"session_state": "IDLE"}).has("devices"), "with_devices complète la trame")
	f.handle("A_LONG")   # Passer
	_check(f.state()["screen"] == "home" and f.connect_done, "Passer : accueil")
	# Premières trames sans `devices` : trainer relié mais boîtiers inconnus, l'écran reste même après CONNECT_HOLD_S.
	var e = MenuFlow.new()
	e.on_state({"session_state": "IDLE", "trainer_status": "MOCK", "input_status": "KEYBOARD"}, 1.0)
	e.on_state({"session_state": "IDLE", "trainer_status": "MOCK", "input_status": "KEYBOARD"}, 1.0 + MenuFlow.CONNECT_HOLD_S + 2.0)
	_check(e.state()["screen"] == "connect", "avant le premier objet devices : pas de départ seul vers l'accueil")
	# Tout relié : accueil seul après CONNECT_HOLD_S.
	var g = MenuFlow.new()
	g.on_state({"session_state": "IDLE", "trainer_status": "CONNECTED", "devices": DEV_ALL}, 5.0)
	_check(g.state()["screen"] == "connect" and g.state()["items"][0]["label"] == "Continuer", "tout relié : « Continuer », écran encore visible")
	g.on_state({"session_state": "IDLE", "trainer_status": "CONNECTED"}, 5.0 + MenuFlow.CONNECT_HOLD_S + 0.1)
	_check(g.state()["screen"] == "home", "tout relié depuis %.0f s : accueil" % MenuFlow.CONNECT_HOLD_S)
	_check(g.on_state({"session_state": "IDLE"}, 100.0).is_empty() and g.state()["screen"] == "home", "plus d'écran de connexion ensuite")
	# Séance déjà en cours au premier état (--autostart, reprise) : pas d'écran de connexion.
	var h = MenuFlow.new()
	h.on_state({"session_state": "RUNNING"}, 1.0)
	h.on_state({"session_state": "PAUSED"}, 2.0)
	_check(h.connect_done and h.state()["screen"] == "pause", "autostart : pas d'écran de connexion")
	# Rechercher et appairer depuis la connexion, puis retour.
	var k = MenuFlow.new()
	k.on_state({"session_state": "IDLE", "trainer_status": "SEARCHING", "devices": _dev("SEARCHING", "SEARCHING")}, 1.0)
	k.handle("PLUS_SHORT")
	var act: Dictionary = k.handle("A_LONG")
	_check(act.get("action") == "scan_devices" and k.state()["screen"] == "pairing", "Rechercher et appairer : écran Appareils et recherche")
	k.handle("Y_SHORT")
	_check(k.state()["screen"] == "connect", "retour à la connexion")
	k.handle("PLUS_SHORT")   # Quitter
	k.handle("A_LONG")
	_check(k.state()["screen"] == "confirm", "Quitter passe par la confirmation")


## Lot NI4 (audit M2) : « Session simulée » sort de l'accueil et se range dans Réglages › Appareils ; en
## session simulée, la même ligne propose de revenir au matériel réel. Confirmation avant la relance.
func _test_sim_session_in_devices() -> void:
	for in_sim in [false, true]:
		var f = MenuFlow.new()
		f.connect_done = true
		f.on_state({"session_state": "IDLE"})
		if in_sim:
			f.menu.set_sim_session(true)
		_check(not "sim" in _ids(f), "accueil sans « Session simulée » (%s)" % str(_ids(f)))
		f.handle("MINUS_SHORT")
		f.handle("MINUS_SHORT")   # Réglages
		f.handle("A_LONG")
		f.handle("A_LONG")   # Appareils
		_check(f.state()["screen"] == "pairing", "Réglages → Appareils")
		var sim: Dictionary = f.state()["items"].filter(func(it): return it["id"] == "sim")[0]
		var label := "Revenir au matériel réel" if in_sim else "Session simulée (sans matériel)"
		_check(sim["label"] == label and not sim["enabled"], "%s : grisée pendant la recherche" % label)
		f.on_scan_results({"type": "scan_results", "request_cmd_id": 3, "done": true, "plus_address": null, "items": []})
		f.menu.focus_item("sim")
		_check(_focus_id(f) == "sim", "%s : active après la recherche" % label)
		_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "confirm", "%s : confirmation d'abord" % label)
		f.handle("PLUS_SHORT")   # Oui
		var act: Dictionary = f.handle("A_LONG")
		_check(act == {"action": "relaunch" if in_sim else "relaunch_sim"}, "%s : relance (%s)" % [label, str(act)])


func _test_pairing_screen() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.handle("MINUS_SHORT")
	f.handle("MINUS_SHORT")   # Réglages (avant Quitter)
	f.handle("A_LONG")
	_check(f.state()["screen"] == "settings" and _focus_id(f) == "devices", "Réglages : Appareils")
	var act: Dictionary = f.handle("A_LONG")
	_check(act.get("action") == "scan_devices" and f.state()["screen"] == "pairing", "Réglages → Appareils : recherche lancée")
	_check(_focus_id(f) == "back", "recherche en cours : seul Retour est actif (%s)" % _focus_id(f))
	f.on_scan_results({"type": "scan_results", "request_cmd_id": 3, "done": true, "plus_address": null, "items": [
		{"role": "trainer", "name": "HomeTrainer 0001", "address": "AA:00:00:00:00:01", "rssi": -50, "configured": false},
		{"role": "click", "name": "Zwift Click", "address": "C1:1C:00:00:00:01", "rssi": -40, "configured": false},
		{"role": "click", "name": "Zwift Click", "address": "C1:1C:00:00:00:02", "rssi": -45, "configured": false}]})
	var labels: Array = f.state()["items"].map(func(it): return it["label"])
	_check("Trainer" in labels and f.state()["items"][labels.find("Trainer")]["detail"] == "HomeTrainer 0001",
		"trainer trouvé choisi : %s" % str(labels))
	f.menu.handle("PLUS_SHORT")
	while _focus_id(f) != "identify":
		f.handle("PLUS_SHORT")
	act = f.handle("A_LONG")
	_check(act.get("action") == "identify_click_plus", "identification du +")
	f.pairing.identify_cmd_id = 7
	f.on_scan_results({"type": "scan_results", "request_cmd_id": 7, "done": true, "plus_address": "C1:1C:00:00:00:02",
		"items": f.pairing.items})
	_check(f.pairing.choice["click_plus"] == "C1:1C:00:00:00:02" and f.pairing.choice["click_minus"] == "C1:1C:00:00:00:01",
			"+ reconnu, l'autre boîtier devient −")
	while _focus_id(f) != "save":
		f.handle("PLUS_SHORT")
	f.handle("A_LONG")
	_check(f.state()["screen"] == "confirm" and "trainer HomeTrainer 0001" in f.state()["title"], "confirmation avec les changements : %s" % f.state()["title"])
	f.handle("PLUS_SHORT")   # Oui
	act = f.handle("A_LONG")
	_check(act.get("action") == "pair_devices" and act["args"]["trainer"] == "AA:00:00:00:00:01"
			and act["args"]["click_plus"] == "C1:1C:00:00:00:02" and act["args"]["hr"] == null, "pair_devices : %s" % str(act))
	_check(f.state()["screen"] == "pairing", "retour à l'écran Appareils après Oui")
	f.on_command_acked("pair_devices")
	_check(f.state()["items"].any(func(it): return it["id"] == "relaunch"), "enregistré : Relancer OpenRide proposé")
	while _focus_id(f) != "relaunch":
		f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG").get("action") == "relaunch", "Relancer : action relaunch")
	f.on_error("pairing_failed", "adresse mal formée")
	_check(not f.pairing.saved and "refusé" in f.pairing.message, "pairing_failed affiché")


## Lot O26 : réglage pris au prochain lancement (décor vivant) : légende, carte, ligne « Relancer ».
func _test_relaunch_setting() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "difficulty_pct": 50})
	# Réglage booléen appliqué au prochain lancement : « Progression et Garage » (« Décor vivant », exemple d'avant,
	# est retiré du menu au lot NI4).
	var living := {"key": "progression.enabled", "label": "Progression et Garage", "group": "advanced", "type": "choice",
		"value": "on", "choices": ["on", "off"], "applies": "relaunch"}
	var feel := {"key": "wind.feel", "label": "Ressenti du vent", "group": "wind", "type": "choice", "value": "grade",
		"choices": ["grade", "ftms"], "applies": "next_session"}
	f.on_settings({"type": "settings", "request_cmd_id": 2, "items": [living, feel]})
	f.settings_group = "advanced"
	f._refresh_settings()
	f.menu.push_screen(f.SETTINGS_GROUP)
	var rows: Array = f.state()["items"]
	_check(rows.size() == 1 and rows[0]["detail"] == "oui", "progression affichée « oui », pas de relance (%s)" % str(rows))
	_check(f.state()["card"]["lines"] == ["Choix : oui, non (sans Garage)", "S'applique au prochain lancement d'OpenRide"],
		"carte : choix en français et prochain lancement (%s)" % str(f.state()["card"]))
	f.on_settings({"type": "settings", "request_cmd_id": 3, "items": [living.merged({"value": "off"}, true), feel]})
	rows = f.state()["items"]
	_check(rows.size() == 2 and rows[1]["id"] == "relaunch" and rows[1]["detail"] == "pour appliquer : Progression et Garage",
		"valeur changée : « Relancer OpenRide maintenant » (%s)" % str(rows))
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "relaunch"}, "Relancer : action relaunch (code 64)")
	f.on_settings({"type": "settings", "request_cmd_id": 4, "items": [living, feel]})
	_check(f.state()["items"].size() == 1, "valeur du lancement remise : plus de relance")
	_check(SettingsViewModel.format_value(feel, "ftms") == "par le trainer (essai)"
		and SettingsViewModel.format_value({"key": "wind.mode"}, "gusty") == "en rafales"
		and SettingsViewModel.format_value({"key": "wind.mode"}, "local") == "météo du jour"
		and SettingsViewModel.format_value({"key": "render.theme"}, "default") == "par défaut",
		"légendes du vent et du thème en français")
	var bool_it := {"key": "futur.interrupteur", "type": "choice", "choices": ["on", "off"]}
	_check(SettingsViewModel.format_value(bool_it, "on") == "oui" and SettingsViewModel.format_value(bool_it, "off") == "non"
		and SettingsViewModel.format_value({"key": "open_world.network", "choices": ["on", "off"]}, "off") == "non (hors ligne)"
		and SettingsViewModel.group_title("advanced") == "Avancé",
		"lot O27 : tout booléen en oui / non, légende du hors ligne, sous-écran Avancé")


func _test_settings_screen() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "difficulty_pct": 50})
	f.on_settings({"type": "settings", "request_cmd_id": 2, "items": [
		{"key": "rider.ftp_w", "label": "FTP", "group": "rider", "type": "int", "value": 250, "min": 50, "max": 600,
			"step": 5, "unit": "W", "applies": "next_session"},
		{"key": "trainer.difficulty_pct", "label": "Difficulté", "group": "ride", "type": "int", "value": 50,
			"min": 0, "max": 100, "step": 10, "unit": "%", "applies": "next_session"},
		{"key": "render.quality", "label": "Qualité graphique", "group": "graphics", "type": "choice", "value": "high",
			"choices": ["low", "medium", "high"], "applies": "now"},
		{"key": "wind.from_deg", "label": "Direction du vent", "group": "wind", "type": "int", "value": 270, "min": 0,
			"max": 360, "step": 45, "unit": "°", "applies": "next_session"},
		{"key": "futur.reglage", "label": "Réglage futur", "type": "int", "value": 1, "min": 0, "max": 2, "step": 1,
			"unit": "", "applies": "next_session"}]})
	f.handle("MINUS_SHORT")
	f.handle("MINUS_SHORT")
	f.handle("A_LONG")   # Réglages
	var labels: Array = f.state()["items"].map(func(it): return it["label"])
	_check(labels == ["Appareils : rechercher et appairer", "Contenus : entraînements, plans, parcours", "Cycliste", "Séance", "Graphisme", "Vent",
			"Autres réglages", "Sauvegarde et réinstallation : disque externe, aide", "Diagnostic : créer un fichier pour signaler un problème", "OpenRide " + f.engine_version], "réglages rangés en sous-écrans : %s" % str(labels))
	_check(f.state()["items"][2]["detail"] == "FTP", "détail d'un sous-écran : ses réglages")
	_check(f.state()["items"][-1]["enabled"] == false, "ligne de version non sélectionnable")
	# Version du core différente : alerte discrète dans le détail de la ligne (lots O2 et O4).
	f.set_versions("0.9.0", "0.9.0")
	_check(f.state()["items"][-1]["label"] == "OpenRide 0.9.0" and f.state()["items"][-1]["detail"] == "",
			"même version : « OpenRide 0.9.0 », sans alerte")
	f.set_versions("0.9.0", "0.8.0")
	_check(str(f.state()["items"][-1]["detail"]).begins_with("core 0.8.0 : versions différentes"),
			"versions différentes : %s" % str(f.state()["items"][-1]["detail"]))
	f.set_versions("0.9.0", "")
	_check(f.state()["items"][-1]["detail"] == "", "core pas encore connu : pas d'alerte")
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Cycliste
	_check(f.state()["screen"] == "settings_group" and f.state()["title"] == "Réglages › Cycliste"
			and f.state()["items"].map(func(it): return it["label"]) == ["FTP"] and f.state()["items"][0]["detail"] == "250 W",
			"sous-écran Cycliste : libellé à gauche, valeur à droite")
	_check(f.state()["card"]["name"] == "FTP" and f.state()["card"]["lines"] == ["S'applique à la séance suivante"],
			"carte du réglage sous le focus (%s)" % str(f.state()["card"]))
	f.handle("A_LONG")   # FTP : modification en place, pas d'autre écran
	_check(f.state()["screen"] == "settings_group" and f.state()["editing"] and f.state()["items"][0]["detail"] == "◀ 250 W ▶"
			and f.state()["items"][0]["editing"], "modification de la FTP dans la liste")
	for i in range(3):
		f.handle("PLUS_SHORT")
	_check(f.state()["items"][0]["detail"] == "◀ 265 W ▶", "+ trois fois : 265 W (%s)" % f.state()["items"][0]["detail"])
	var act: Dictionary = f.handle("A_LONG")
	_check(act == {"action": "set_setting", "key": "rider.ftp_w", "value": 265} and f.state()["screen"] == "settings_group"
			and not f.state()["editing"] and f.state()["items"][0]["detail"] == "265 W",
			"A maintenu : set_setting une fois, valeur affichée tout de suite (%s)" % str(act))
	f.handle("A_LONG")
	f.handle("PLUS_SHORT")
	_check(f.handle("Y_SHORT").is_empty() and f.state()["items"][0]["detail"] == "265 W" and f.state()["screen"] == "settings_group",
			"Y annule et rend la valeur d'avant")
	f.handle("Y_SHORT")   # retour aux Réglages, focus sur Cycliste
	_check(f.state()["screen"] == "settings" and _focus_id(f) == "group:rider", "retour aux Réglages sur Cycliste")
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Graphisme
	f.handle("A_LONG")   # Qualité
	f.handle("PLUS_SHORT")
	_check(f.state()["items"][0]["detail"] == "◀ basse ▶", "choix en boucle : haute → basse (valeur low, lot QG1)")
	_check(f.handle("Y_SHORT").is_empty() and f.state()["screen"] == "settings_group", "Y : annulé")
	f.handle("Y_SHORT")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Vent
	_check(f.state()["items"][0]["label"] == "Direction du vent" and f.state()["items"][0]["detail"] == "270° (ouest)",
			"direction avec le point cardinal (%s)" % f.state()["items"][0]["detail"])
	f.handle("Y_SHORT")
	# Curseur de difficulté sur l'écran de pause : set_difficulty, sans config.toml.
	f.on_state({"session_state": "RUNNING", "difficulty_pct": 50})
	f.on_state({"session_state": "PAUSED", "difficulty_pct": 50})
	f.menu.focus_item("difficulty")   # sous Abandonner ; puis mode (lot O18) et bots (lot N18)
	_check(_focus_id(f) == "difficulty" and f.state()["items"][3]["detail"] == "50 %" and f.state()["items"][3]["bar"] == 50,
			"pause : curseur de difficulté")
	f.handle("A_LONG")
	f.handle("MINUS_SHORT")
	f.handle("MINUS_SHORT")
	act = f.handle("A_LONG")
	_check(act == {"action": "set_difficulty", "pct": 30} and f.state()["screen"] == "pause"
			and f.state()["items"][3]["detail"] == "30 %" and not f.state()["items"][3]["editing"], "pause : set_difficulty à 30 (%s)" % str(act))


func _test_erg_submenu() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "route_id": "vosges"})
	f.set_workouts([{"id": "seuil", "name": "Seuil", "duration_s": 3600}])
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Session ERG
	_check(_ids(f) == ["_sim", "seuil", "_create", "_help"],
		"sous-menu ERG : liste puis Créer et Aide, sans import (révision 1.15) ni QWKcode (lot NI4) (%s)" % str(_ids(f)))
	f.handle("MINUS_SHORT")
	_check(_focus_id(f) == "_help" and f.state()["card"].get("name", "") == "Choisir un entraînement",
		"focus sur Comment ça marche ? : carte de l'aide (%s)" % str(f.state()["card"]))
	_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "workout_help"
		and f.state()["title"] == "Aide ERG", "écran Aide ERG")
	_check(_ids(f) == ["help:choose", "help:create", "help:qwk", "help:write", "help:ride"],
		"sujets de l'aide (%s)" % str(_ids(f)))
	f.handle("PLUS_SHORT")
	var help_card: Dictionary = f.state()["card"]
	_check(help_card.get("name", "") == "Créer des intervalles" and help_card.get("lines", []).size() == 4,
		"carte du sujet sous le focus (%s)" % str(help_card))
	_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "workout_help", "A long sur un sujet : rien")
	f.handle("Y_SHORT")
	_check(f.state()["screen"] == "workouts" and _focus_id(f) == "_help", "Y : retour à la liste")
	f.handle("MINUS_SHORT")
	_check(_focus_id(f) == "_create", "focus sur Créer un entraînement")
	_check(f.state()["card"].get("name", "") == "Créer des intervalles", "Créer : carte de l'aide")
	_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "workout_create", "écran Créer un entraînement")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Répétitions
	_check(f.state()["screen"] == "workout_create" and f.state()["items"][1]["detail"] == "◀ 5 ▶",
		"modification des répétitions en place")
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "workout_create" and not f.state()["editing"],
		"A long : valeur gardée dans l'écran Créer")
	_check(f.state()["items"][1]["detail"] == "7", "7 répétitions (%s)" % f.state()["items"][1]["detail"])
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Effort
	f.handle("PLUS_SHORT")
	_check(f.state()["items"][2]["detail"] == "◀ 4 min 15 s ▶", "effort par pas de 15 s (%s)" % f.state()["items"][2]["detail"])
	f.handle("Y_SHORT")  # annulé
	f.handle("MINUS_SHORT")
	f.handle("MINUS_SHORT")
	f.handle("MINUS_SHORT")
	_check(_focus_id(f) == "save", "focus sur Enregistrer")
	var act: Dictionary = f.handle("A_LONG")
	_check(act.get("action", "") == "create_workout" and act["args"]["reps"] == 7 and act["args"]["on_s"] == 240,
		"create_workout avec les sept paramètres : %s" % str(act.get("args", {})))
	f.on_error("bad_args", "reps hors bornes")
	_check(f.state()["screen"] == "workout_create" and f.state()["status"] == "Échec : reps hors bornes",
		"erreur du core sur l'écran Créer")
	var saved := {"type": "workout_saved", "request_cmd_id": 9, "workout_id": "intervalles_7x240s_105",
		"name": "Intervalles 7 × 4 min à 105 %", "created": true}
	_check(f.on_workout_saved(saved) and not f.on_workout_saved(saved), "réponse en double (copie renvoyée) ignorée")
	_check(f.state()["screen"] == "workouts" and f.state()["status"] == "Créé : Intervalles 7 × 4 min à 105 %",
		"retour à la liste, ligne d'état (%s)" % f.state()["status"])
	f.set_workouts([{"id": "intervalles_7x240s_105", "name": "Intervalles", "duration_s": 3540},
		{"id": "seuil", "name": "Seuil", "duration_s": 3600}])
	_check(_focus_id(f) == "intervalles_7x240s_105", "focus sur l'entraînement créé à l'arrivée de la liste")
	act = f.handle("A_LONG")
	_check(act == {"action": "select_workout", "workout_id": "intervalles_7x240s_105"} and f.state()["screen"] == "ready",
		"entraînement créé choisi : écran Prêt")
	# Fichier déposé à la main dans ~/OpenRide/Workouts/ (l'import du menu est retiré, révision 1.15).
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Changer d'entraînement
	_check(_focus_id(f) == "intervalles_7x240s_105", "liste ouverte sur le dernier entraînement choisi (lot O32)")
	f.set_workouts([{"id": "vo2", "name": "VO2", "duration_s": 0, "selectable": false, "error": "aucun bloc reconnu"}])
	_check(f.state()["screen"] == "workouts" and _focus_id(f) != "vo2", "fichier invalide : désactivé, pas de focus")
	_check(not "_import" in _ids(f), "aucune ligne Importer (%s)" % str(_ids(f)))

const DAY := {"week": 1, "day": "jour1", "date": "2026-10-27", "workout": "ss", "name": "Sweet spot",
	"duration_s": 2700.0, "tss": 60.8, "done": false}
const NEXT := {"week": 1, "day": "jour3", "date": "2026-10-29", "workout": "ftp_test:ramp",
	"name": "Test de FTP : rampe", "duration_s": 1500.0, "tss": 30.0, "done": false}
const PLAN_ITEMS := [{"id": "casse", "name": "casse", "weeks": 0, "sessions": 0, "active": false, "error": "TOML illisible"},
	{"id": "essai", "name": "Essai", "weeks": 4, "sessions": 8, "active": false, "error": null}]


func _plans_msg(active) -> Dictionary:
	var items: Array = PLAN_ITEMS.duplicate(true)
	items[1]["active"] = active != null
	return {"type": "plans", "v": 1, "request_cmd_id": 1, "items": items, "truncated": false, "active": active}


## Plans d'entraînement depuis le menu (lot O12, critère 2) : choisir, démarrer, séance du jour, arrêter.
func _test_plans() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "route_id": "vosges"})
	f.set_routes(ROUTES)
	_check(f.state()["items"][3]["label"] == "Choisir un plan", "accueil sans plan : Choisir un plan")
	for i in range(3):
		f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "list_plans"} and f.state()["screen"] == "plans", "écran Plans, list_plans")
	_check(f.state()["items"][0]["label"] == "Recherche des plans…", "en attendant la réponse")
	f.on_plans(_plans_msg(null))
	_check(_ids(f) == ["plan:casse", "plan:essai", "create"] and _focus_id(f) == "plan:essai",
		"liste des plans, plan invalide désactivé (%s)" % str(_ids(f)))
	_check(f.state()["items"][1]["detail"] == "4 semaines, 8 séances", "plan : semaines et séances")
	f.handle("A_LONG")
	_check(f.state()["screen"] == "plan" and f.state()["title"] == "Essai" and _focus_id(f) == "start", "écran du plan")
	var act: Dictionary = f.handle("A_LONG")
	_check(act == {"action": "start_plan", "id": "essai", "start_date": null} and f.state()["screen"] == "plans",
		"start_plan, retour à la liste (%s)" % str(act))
	_check(f.state()["status"] == "Démarrage du plan…", "ligne d'état pendant la demande")
	var active := {"id": "essai", "name": "Essai", "start": "2026-10-27", "week": 1, "weeks": 4, "finished": false,
		"done": 0, "total": 8, "done_pct": 0.0, "today": [DAY], "late": [], "next": NEXT, "plan_day": "ss"}
	f.on_plans(_plans_msg(active))
	_check(f.state()["status"] == "Plan démarré : Essai", "plan démarré (%s)" % f.state()["status"])
	_check(_ids(f) == ["today", "progress", "next", "stop", "plan:casse", "plan:essai", "create"], "suivi du plan actif (%s)" % str(_ids(f)))
	_check(f.state()["items"][1]["detail"] == "semaine 1 / 4, 0 % fait (0 / 8)", "progression : %s" % f.state()["items"][1]["detail"])
	f.menu.focus_item("today")
	_check(f.state()["card"]["title"] == "Séance du jour" and f.state()["card"]["name"] == "Sweet spot"
		and f.state()["card"]["tiles"][0]["value"] == "45 min", "plans : carte de la séance du jour (%s)" % str(f.state()["card"].get("tiles")))
	f.menu.focus_item("stop")
	_check(f.state()["card"]["title"] == "Plan en cours" and f.state()["card"]["tiles"][0]["value"] == "1 / 4",
		"plans : carte du plan en cours")
	f.menu.focus_item("plan:essai")
	_check(f.state()["card"]["name"] == "Essai" and f.state()["card"]["tiles"][2]["label"] == "Fait", "plans : carte d'un plan")
	f.handle("Y_SHORT")
	var home: Dictionary = f.state()["items"][3]
	_check(home["label"] == "Séance du jour : Sweet spot" and home["detail"] == "45 min, TSS 61",
		"accueil : séance du jour, durée et TSS (%s, %s)" % [home["label"], home["detail"]])
	_check(f.handle("A_LONG").is_empty() and f.state()["screen"] == "ready"
		and f.state()["title"] == "Prêt : séance du jour (Sweet spot) — Vosges", "séance du jour : écran Prêt (%s)" % f.state()["title"])
	_check(f.handle("A_LONG") == {"action": "start", "args": {"plan_day": true}}, "start avec plan_day")
	f.on_state({"session_state": "RUNNING", "route_id": "vosges"})
	f.on_state({"session_state": "FINISHED", "route_id": "vosges", "summary": {"duration_s": 2700.0}})
	f.menu.focus_item("new_session")
	_check(f.handle("A_LONG") == MAIN_MENU_VOSGES, "Menu principal : listes (plans compris) redemandées")
	var done: Dictionary = active.duplicate(true)
	done["today"][0]["done"] = true
	done["done"] = 1
	done["done_pct"] = 12.5
	done["plan_day"] = null
	f.on_plans(_plans_msg(done))
	_check(f.state()["items"][3]["label"] == "Plan : Essai" and f.state()["items"][3]["detail"] == "semaine 1 / 4, 13 % fait (1 / 8)",
		"séance comptée : %s" % f.state()["items"][3]["detail"])
	for i in range(3):
		f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "list_plans"} and _focus_id(f) == "stop", "sans séance du jour : écran Plans")
	f.handle("A_LONG")
	_check(f.state()["screen"] == "confirm" and f.state()["title"] == "Arrêter le plan Essai ?", "arrêt confirmé")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "stop_plan"} and f.state()["screen"] == "plans", "stop_plan")
	f.on_error("busy", "séance en cours")
	_check(f.state()["status"] == "Échec : séance en cours", "erreur du core sur la ligne d'état")
	f.handle("A_LONG")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")
	f.on_plans(_plans_msg(null))
	_check(f.state()["status"] == "Plan arrêté" and _ids(f)[0] == "plan:casse", "plan arrêté")


## Test de FTP depuis le menu et acceptation au bilan (lot O12, critère 2).
func _test_ftp_flow() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "route_id": "demo"})
	f.set_routes(ROUTES)
	f.on_settings({"items": [{"key": "rider.ftp_w", "value": 250}]})
	for i in range(4):
		f.handle("PLUS_SHORT")
	f.handle("A_LONG")
	_check(f.state()["screen"] == "ftp_test" and _ids(f) == ["ramp"] and f.state()["status"] != "",
		"écran Test de FTP : la rampe seule (lot O19), conseil (%s)" % f.state()["status"])
	_check(f.state()["items"][0]["detail"] == "≈ 22 min"
		and f.state()["card"]["name"] == "Rampe" and f.state()["card"]["tiles"][1]["value"] == "250",
		"test de FTP : durées calculées et carte (%s)" % str(f.state()["items"].map(func(it): return it["detail"])))
	f.handle("A_LONG")
	_check(f.state()["screen"] == "ready" and f.state()["title"].begins_with("Prêt : test de FTP (rampe)"), "rampe : écran Prêt")
	_check(f.handle("A_LONG") == {"action": "start", "args": {"ftp_test": "ramp"}}, "start avec ftp_test")
	f.on_state({"session_state": "RUNNING"})
	var ftp := {"test": "ramp", "ftp_w": 262, "previous_ftp_w": 250, "warnings": ["trainer_dropout"], "reliable": false}
	f.on_state({"session_state": "FINISHED", "summary": {"duration_s": 1500.0, "ftp_test": ftp}})
	_check(f.state()["status"] == "" and f.summary_model.ftp_result(f.summary) == {"value": "262 W", "before": "avant 250 W",
		"delta": "+12 W", "ok": false, "note": "coupure du trainer pendant l'effort"},
		"bilan : nouvelle FTP et avertissement au bandeau du bilan, rien sous le titre (lot N20)")
	_check(_ids(f) == ["accept_ftp", "keep_ftp", "replay", "new_session", "details", "quit"] and _focus_id(f) == "accept_ftp",
		"Accepter / Garder en tête du bilan")
	_check(f.handle("A_LONG") == {"action": "accept_ftp", "force": false}, "accept_ftp")
	f.on_error("ftp_result_doubtful", "résultat douteux")
	_check(f.state()["screen"] == "confirm" and f.state()["title"] == "Résultat douteux : enregistrer 262 W quand même ?",
		"résultat douteux : confirmation")
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "accept_ftp", "force": true} and f.state()["screen"] == "summary",
		"Oui : accept_ftp avec force")
	f.on_settings({"items": [{"key": "rider.ftp_w", "value": 262}]})
	_check(f.state()["status"] == "FTP enregistrée : 262 W" and _ids(f) == ["replay", "new_session", "details", "quit"],
		"FTP enregistrée, choix retirés (%s)" % f.state()["status"])
	_check(f.settings.item("rider.ftp_w")["value"] == 262, "nouvelle FTP dans les réglages (O4)")
	# Garder l'ancienne FTP ; test sans FTP calculable.
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {"ftp_test": ftp}})
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG").is_empty() and f.state()["status"] == "FTP gardée : 250 W" and _ids(f)[0] == "replay",
		"Garder : FTP inchangée")
	f.on_state({"session_state": "RUNNING"})
	f.on_state({"session_state": "FINISHED", "summary": {"ftp_test": {"test": "ramp", "ftp_w": null,
		"previous_ftp_w": 250, "warnings": ["too_short"], "reliable": false}}})
	_check(f.state()["status"] == "" and f.summary_model.ftp_result(f.summary)["note"] == "aucune FTP calculable ; test trop court"
		and _ids(f)[0] == "replay", "sans FTP calculable : rien à accepter, raison au bandeau du bilan")


## Bibliothèque de parcours (lot O12, critère 3) : filtrer « col », trier par dénivelé, lancer le premier.
func _test_library() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	var lib := [
		{"id": "plat", "name": "Plat", "length_m": 20000.0, "status": "ready", "stats": {"distance_m": 20000.0,
			"gain_m": 40.0, "max_grade_pct": 2.0, "duration_s": 2400.0, "difficulty": 1, "main_climb": null},
			"library": {"description": "", "region": "Alsace", "tags": ["plat"]}},
		{"id": "grand_col", "name": "Grand col", "length_m": 30000.0, "status": "ready", "stats": {"distance_m": 30000.0,
			"gain_m": 900.0, "max_grade_pct": 9.5, "duration_s": 5400.0, "difficulty": 4, "main_climb": {"length_m": 12000.0,
			"gain_m": 850.0, "avg_grade_pct": 7.1, "category": "1"}},
			"library": {"description": "Long col régulier.", "region": "Vosges", "tags": ["col", "montagne"]}},
		{"id": "petit_col", "name": "Petit col", "length_m": 10000.0, "status": "ready", "stats": {"distance_m": 10000.0,
			"gain_m": 300.0, "max_grade_pct": 8.0, "duration_s": 1800.0, "difficulty": 2, "main_climb": {"length_m": 4000.0,
			"gain_m": 280.0, "avg_grade_pct": 7.0, "category": "3"}},
			"library": {"description": "", "region": "Vosges", "tags": ["col"]}},
		{"id": "brut", "name": "Brut", "length_m": 5000.0, "status": "ready"},
	]
	f.set_routes(lib)
	f.handle("A_LONG")   # Parcours
	_check(_ids(f) == ["brut", "grand_col", "petit_col", "plat", "_sort", "_filter", "_add_route", "_route_help"],
		"par nom, puis tri, filtre et aide (%s)" % str(_ids(f)))
	_check(f.state()["items"][1]["label"] == "Grand col (30,0 km, ↑ 900 m)" and f.state()["items"][1]["detail"] == "col, montagne",
		"libellé avec dénivelé, étiquettes (%s — %s)" % [f.state()["items"][1]["label"], f.state()["items"][1]["detail"]])
	f.handle("MINUS_SHORT")   # Comment ça marche ?
	f.handle("MINUS_SHORT")   # Ajouter un parcours
	f.handle("MINUS_SHORT")   # Étiquette
	f.handle("A_LONG")
	_check(_ids(f) == ["grand_col", "petit_col", "_sort", "_filter", "_add_route", "_route_help"]
		and f.state()["items"][3]["label"] == "Étiquette : col"
		and _focus_id(f) == "_filter", "filtre « col », focus gardé (%s)" % str(_ids(f)))
	f.handle("MINUS_SHORT")   # Tri
	f.handle("A_LONG")        # distance
	f.handle("A_LONG")        # dénivelé
	_check(f.state()["items"][2]["label"] == "Trier par : dénivelé" and _ids(f).slice(0, 2) == ["petit_col", "grand_col"],
		"triés par dénivelé (%s)" % str(_ids(f)))
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")    # Ajouter un parcours
	# Aide des parcours (lot O22) : la carte de la ligne explique l'ajout ; A maintenu ouvre l'import (lot O23).
	_check(_focus_id(f) == "_add_route" and f.state()["card"].get("name") == "Ajouter une trace"
		and str(f.state()["card"]["lines"][0]).contains("Téléchargements"), "« Ajouter un parcours » : carte de l'import")
	_test_route_import(f)
	f.menu.focus_item("_route_help")
	f.handle("A_LONG")
	f.menu.focus_item("help:add")
	f.handle("PLUS_SHORT")
	_check(f.state()["card"].get("name") == "Fiche d'un parcours (.toml)" and f.handle("A_LONG") == {}
		and f.state()["screen"] == "route_help", "aide : carte du sujet suivant, A maintenu ne fait rien")
	f.handle("Y_SHORT")
	_check(f.state()["screen"] == "routes", "Y : retour à la liste")
	f.menu.focus_item("_route_help")
	_check(f.state()["card"].get("name") == "Choisir un parcours" and f.handle("A_LONG") == {}
		and _ids(f) == ["help:choose", "help:add", "help:sheet", "help:globe"], "« Comment ça marche ? » : écran Aide parcours")
	f.handle("Y_SHORT")
	f.menu.focus_item("_route_help")
	f.handle("PLUS_SHORT")    # boucle : premier parcours
	_check(_focus_id(f) == "petit_col", "focus sur le premier")
	_check(f.handle("A_LONG") == {"action": "select_route", "route_id": "petit_col"}, "premier parcours lancé")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Session libre
	var st: Dictionary = f.state()
	var tiles: Array = st["card"].get("tiles", []).map(func(t): return "%s %s %s" % [t["label"], t["value"], t["unit"]])
	_check(st["screen"] == "ready" and st["card"].get("id") == "petit_col" and st["card"]["title"] == "Parcours",
		"fiche sur l'écran Prêt (%s)" % str(st["card"]))
	_check(tiles == ["Distance 10,0 km", "Dénivelé ↑ 300 m", "Pente max 8,0 %"], "fiche : chiffres clés %s" % str(tiles))
	_check(st["card"]["lines"] == ["Montée principale : 4,0 km à 7,0 %, ↑ 280 m (cat. 3)", "Difficulté 2 / 5 · durée ≈ 30 min",
		"Vosges, col"], "fiche : lignes %s" % str(st["card"]["lines"]))
	f.set_workouts([{"id": "w", "name": "Watts", "duration_s": 600, "unit": "watts", "profile": [[600.0, 0.8, 1.2]]},
		{"id": "r", "name": "Relatif", "duration_s": 900, "profile": [[900.0, 0.8, 0.8]]}])
	f.on_settings({"items": [{"key": "rider.ftp_w", "value": 250}]})
	var w: Array = f.menu._screens["workouts"]["items"].filter(func(it): return it["id"] in ["w", "r"])
	_check(w[0]["detail"] == "watts fixes, jusqu'à 300 W" and w[1]["detail"] == "",
		"entraînement en watts : aperçu en watts (%s)" % w[0]["detail"])
	var v = MenuView.new()
	v.update_display(st, {"session_state": "IDLE"}, {}, false)
	_check(v.card.visible and v.card.text().contains("Distance 10,0 km"), "vue : fiche affichée (%s)" % v.card.text())
	v.free()

## Trace importée depuis le menu (lot O23) : liste, choix, avancement, refus, puis parcours prêt sous le
## focus, sans relancer. Part de la liste des parcours, focus sur « Ajouter un parcours », et y revient.
func _test_route_import(f) -> void:
	_check(f.handle("A_LONG") == {"action": "list_route_imports"} and f.state()["screen"] == "route_import"
		and f.state()["items"][0]["label"] == "Recherche des traces…", "« Ajouter un parcours » : list_route_imports")
	f.list_failed("route_imports")
	_check(f.state()["items"][0]["label"] == "Traces à importer indisponibles", "traces sans réponse")
	f.set_route_import_candidates([])
	_check(f.state()["items"][0]["label"] == "Aucune trace .gpx, .fit ou .tcx" and not f.state()["items"][0]["enabled"],
		"aucune trace : ligne désactivée qui dit où chercher")
	f.set_route_import_candidates([
		{"path": "/x/Téléchargements/Mon col.gpx", "file": "Mon col.gpx", "source": "Téléchargements", "imported": false},
		{"path": "/x/Bureau/casse.fit", "file": "casse.fit", "source": "Bureau", "imported": true}])
	var st: Dictionary = f.state()
	_check(st["items"][1]["detail"] == "Bureau, déjà importée" and st["card"]["name"] == "Mon col.gpx"
		and st["card"]["lines"][0] == "Dossier : Téléchargements"
		and str(st["card"]["lines"]).contains("pas besoin de relancer"),
		"traces : dossier, déjà importée, carte explicite (%s)" % str(st["card"]))
	# Trace refusée : raison sur la ligne d'état, rien d'ajouté.
	f.handle("PLUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "import_route", "path": "/x/Bureau/casse.fit"}, "import_route")
	_check(f.state()["status"].begins_with("Compilation de casse.fit… 0 s"), "compilation annoncée (%s)" % f.state()["status"])
	f.on_error("busy", "Une trace est déjà en cours de compilation.")
	_check(f.state()["status"] == "Échec : Une trace est déjà en cours de compilation." and f.state()["status_error"],
		"une seule compilation à la fois : refus du core affiché")
	f.on_route_import_status({"request_cmd_id": 7, "state": "compiling", "file": "casse.fit", "elapsed_s": 12})
	_check(f.state()["status"].begins_with("Compilation de casse.fit… 12 s"), "avancement (%s)" % f.state()["status"])
	_check(not f.on_route_import_status({"request_cmd_id": 7, "state": "failed", "file": "casse.fit",
		"message": "casse.fit : aucun point de trace exploitable"}), "échec : pas de nouvelle liste")
	_check(f.state()["status"] == "Échec : casse.fit : aucun point de trace exploitable" and f.state()["status_error"]
		and f.state()["screen"] == "route_import", "échec : raison affichée, on reste sur l'écran")
	f.on_error("busy", "Traces importables seulement hors séance.")
	_check(f.state()["status"] == "Échec : Traces importables seulement hors séance.", "refus du core sur la ligne d'état")
	# Trace acceptée : retour à la liste, puis focus sur le nouveau parcours quand la liste arrive.
	f.handle("MINUS_SHORT")
	_check(f.handle("A_LONG") == {"action": "import_route", "path": "/x/Téléchargements/Mon col.gpx"}, "seconde trace")
	_check(f.on_route_import_status({"request_cmd_id": 9, "state": "done", "file": "Mon col.gpx", "route_id": "mon-col",
		"name": "Mon col", "created": true}), "parcours prêt : nouvelle liste demandée")
	_check(not f.on_route_import_status({"request_cmd_id": 9, "state": "done", "file": "Mon col.gpx", "route_id": "mon-col"}),
		"réponse en double ignorée")
	_check(f.state()["screen"] == "routes" and f.state()["status"] == "Parcours ajouté : Mon col" and not f.state()["status_error"],
		"retour à la liste avec « Parcours ajouté » (%s)" % f.state()["status"])
	var lib: Array = f.routes_raw.duplicate()
	lib.append({"id": "mon-col", "name": "Mon col", "length_m": 8000.0, "status": "ready", "stats": {"distance_m": 8000.0,
		"gain_m": 1500.0, "max_grade_pct": 11.0, "duration_s": 3600.0, "difficulty": 5, "main_climb": null},
		"library": {"description": "", "region": "", "tags": ["col"]}})
	f.set_routes(lib)
	_check(_focus_id(f) == "mon-col", "focus sur le parcours importé (%s)" % _focus_id(f))
	f.menu.focus_item("_add_route")
	f.handle("A_LONG")
	_check(f.state()["status"] == "", "nouvel import : ligne d'état remise à zéro")
	f.handle("Y_SHORT")


## Records ouverts avant la fin du chargement du parcours (train #1266) : la liste se remplit quand les segments
## arrivent, sans quitter l'écran.
func _test_records_before_segments() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	var rec_path := ProjectSettings.globalize_path("user://test_menu_flow_records.json")
	var fa := FileAccess.open(rec_path, FileAccess.WRITE)
	var t := {"time_s": 300.0, "date": "2026-10-27 18:05", "avg_power_w": 250.0, "avg_wkg": 3.4}
	fa.store_string(JSON.stringify({"version": 1, "routes": {"vosges": {"climb1": {"no_bonus": [t], "bonus": []},
		"sprint1": {"no_bonus": [t], "bonus": []}}}}))
	fa.close()
	f.records_path = rec_path
	f.on_state({"session_state": "IDLE", "route_id": "vosges"})
	f.set_routes(ROUTES)
	f.handle("PLUS_SHORT")   # Session libre
	f.handle("A_LONG")
	f.menu.focus_item("records")
	f.handle("A_LONG")
	_check(f.state()["screen"] == "records", "écran des records ouvert (%s)" % f.state()["screen"])
	_check(not _ids(f).has("seg:climb1"), "segments pas encore chargés : aucune montée listée (%s)" % str(_ids(f)))
	f.set_record_segments([{"id": "climb1", "name": "Montée 1", "kind": "climb"}, {"id": "sprint1", "name": "Sprint 1", "kind": "sprint"}])
	_check(f.state()["screen"] == "records" and _ids(f).has("seg:climb1") and _ids(f).has("seg:sprint1"),
		"segments arrivés : liste reconstruite sur l'écran ouvert (%s)" % str(_ids(f)))
	f.menu.focus_item("seg:sprint1")
	f.set_record_segments([{"id": "climb1", "name": "Montée 1", "kind": "climb"}, {"id": "sprint1", "name": "Sprint 1", "kind": "sprint"}])
	_check(_focus_id(f) == "seg:sprint1", "focus gardé (%s)" % _focus_id(f))
	DirAccess.remove_absolute(rec_path)


## Bots de l'écran Prêt (lots O7 et PL1 ; lot NI3 : plus de lignes « Bot n ») : `start` avec l'argument `bots`.
func _test_bots_menu() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "route_id": "vosges"})
	f.set_routes(ROUTES)
	f.handle("PLUS_SHORT")   # Session libre
	f.handle("A_LONG")
	_check(f.state()["screen"] == "ready" and _ids(f) == ["start", "workout", "change_route", "ghost", "peloton", "records"],
		"écran Prêt : fantôme et peloton avant les records, plus de ligne « Bot 1 » (%s)" % str(_ids(f)))
	_check(f.state()["items"][3]["label"] == "Fantôme de la dernière séance : non", "par défaut : pas de fantôme")
	_check(f.handle("A_LONG") == {"action": "start"}, "sans bot : start sans argument (les bots de la ligne de commande restent)")
	f.handle("MINUS_SHORT")   # Records (boucle depuis Démarrer)
	f.handle("MINUS_SHORT")   # Peloton (lot PL1)
	f.handle("MINUS_SHORT")   # Fantôme
	_check(_focus_id(f) == "ghost", "focus sur le fantôme")
	f.handle("A_LONG")
	_check(f.state()["items"][3]["label"] == "Fantôme de la dernière séance : oui", "fantôme demandé")
	for i in range(3):
		f.handle("MINUS_SHORT")
	_check(_focus_id(f) == "start", "retour sur Démarrer")
	var act: Dictionary = f.handle("A_LONG")
	_check(act == {"action": "start", "args": {"bots": [{"kind": "ghost"}]}}, "start avec le fantôme (%s)" % str(act))
	f.on_error("bot_invalid", "aucune séance passée sur le parcours « vosges » pour le fantôme")
	_check(f.state()["status"] == "× REFUSÉ · Départ impossible : pas encore de fantôme sur ce parcours\nÀ faire : roule-le une fois en entier, ou retire la ligne « Fantôme »",
		"refus du core expliqué : pourquoi et quoi faire (lot RT4, %s)" % str(f.state()["status"]))
	f.handle("PLUS_SHORT")
	_check(f.state()["status"] == "", "ligne d'état effacée à l'appui suivant")
	# Un peloton de 4, avec un test de FTP préparé : les deux arguments partent ensemble.
	var g = MenuFlow.new()
	g.connect_done = true
	g.on_state({"session_state": "IDLE", "route_id": "vosges"})
	g.set_routes(ROUTES)
	g.menu.prepare_start("test de FTP (rampe)", {"ftp_test": "ramp"})
	g.menu.peloton = 4
	g.menu._refresh_home()
	var ga: Dictionary = g.handle("A_LONG")
	_check(ga.get("args", {}).get("ftp_test", "") == "ramp" and (ga["args"]["bots"] as Array).size() == 4,
		"test de FTP et peloton : arguments réunis (%s)" % str(ga))
	g.menu.reset()
	_check(g.menu.peloton == 4 and not g.menu.ghost, "nouvelle séance : le peloton de la séance lancée reste choisi (lot O32)")
	_test_peloton_menu()


## Peloton (lot PL1) : « Peloton : aucun », A long : 4, 8, 11 bots à profil sans niveau (réglés par l'Intensité du
## jour et la cote, lot NI3) ; repris des derniers choix, sans les anciens bots choisis un par un.
func _test_peloton_menu() -> void:
	var m = MenuModel.new()
	m.set_world("vosges", "Vosges")
	m.focus_item("ride")
	m.handle("A_LONG")   # écran Prêt
	m.focus_item("peloton")
	_check(m.state()["items"][m.state()["focus"]]["label"] == "Peloton : aucun", "peloton : aucun par défaut")
	for i in range(3):
		m.handle("A_LONG")   # 4, 8, 11
	_check(m.state()["items"][m.state()["focus"]]["label"] == "Peloton : 11 bots", "A long : 4, 8 puis 11 bots")
	m.ghost = true
	var args: Dictionary = m._start_args()
	_check(args["bots"].size() == 12 and args["bots"][0] == {"kind": "profile", "profile": "rouleur"}
		and args["bots"][1] == {"kind": "profile", "profile": "climber"} and args["bots"][-1] == {"kind": "ghost"},
		"onze bots à profil, en cycle, fantôme en plus (%s)" % str(args["bots"].slice(0, 2)))
	m.focus_item("peloton")
	m.handle("A_LONG")
	_check(m.peloton == 0 and not m._start_args()["bots"].any(func(b): return MenuModel._is_peloton_bot(b)), "A long après 11 : plus de peloton")
	# Derniers choix (lot O32) : peloton et fantôme repris ; un ancien bot choisi un par un (avant NI3) est sauté
	var n = MenuModel.new()
	n.set_last_choices({"bots": args["bots"]})
	_check(n.peloton_size() == 11 and n.ghost, "derniers choix : peloton repris (%d)" % n.peloton_size())
	n.set_last_choices({"bots": [{"kind": "constant", "power_w": 200}, {"kind": "profile", "profile": "climber", "level_pct": 110}]
		+ (args["bots"] as Array).slice(0, 7)})
	_check(n.peloton == 8 and not n.ghost, "ancien choix : bots un par un sautés, 7 bots de peloton : 8 (%d)" % n.peloton)
	n.set_last_choices({"bots": [{"kind": "profile", "profile": "diesel"}]})
	_check(n.peloton == 4, "un seul bot de peloton : la plus petite taille, 4")


## Lot NI4 : la saisie du QWKcode au clavier (lot O21) est retirée ; « Créer un entraînement » reste, et l'aide
## explique le fichier .qwk, toujours lu par le core.
func _test_qwk_entry() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE", "route_id": "vosges"})
	f.set_workouts([{"id": "seuil", "name": "Seuil", "duration_s": 3600}])
	f.handle("PLUS_SHORT")
	f.handle("PLUS_SHORT")
	f.handle("A_LONG")   # Session ERG
	_check(not "_qwk" in _ids(f) and "_create" in _ids(f), "liste ERG : plus de « Saisir du QWKcode », Créer reste")
	_check(not f.has_method("qwk_key"), "plus de saisie au clavier du QWKcode")
	_check(not f.state()["items"].any(func(it): return "QWKcode" in str(it.get("label", ""))),
		"aucune ligne QWKcode dans la liste")


## « Qui roule ? » ouvert sur le seul nombre de profils de `hello_ack`, la liste `profiles` arrivant après :
## focus sur le profil en cours, pas sur « Nouveau profil » (banc des menus, scénario `profils`, 20 novembre).
func _test_who_rides_focus_before_list() -> void:
	var f = MenuFlow.new()
	f.on_hello_profile({"id": "cycliste-a", "name": "Cycliste A", "type": "joueur", "count": 2})
	f.on_state({"session_state": "IDLE", "trainer_status": "CONNECTED", "devices": DEV_ALL}, 5.0)
	f.on_state({"session_state": "IDLE", "trainer_status": "CONNECTED"}, 5.0 + MenuFlow.CONNECT_HOLD_S + 0.1)
	_check(f.state()["screen"] == "profiles", "deux profils : « Qui roule ? » d'abord")
	_check(f.menu.state()["items"][f.menu.state()["focus"]]["id"] == "new", "avant la liste : seul « Nouveau profil »")
	var items := [{"id": "cycliste-b", "name": "Cycliste B", "type": "joueur"},
		{"id": "cycliste-a", "name": "Cycliste A", "type": "joueur"}]
	f.on_profiles({"items": items, "active": "cycliste-a"})
	var st: Dictionary = f.menu.state()
	_check(st["items"][st["focus"]]["id"] == "p:cycliste-a", "liste reçue : focus sur le profil en cours")
	f.menu.handle("PLUS_SHORT")
	f.on_profiles({"items": items, "active": "cycliste-a"})
	st = f.menu.state()
	_check(st["items"][st["focus"]]["id"] == "power", "liste renvoyée ensuite : focus du joueur gardé (« Ma puissance », lot PP3)")


## Sélecteur de parcours du globe (lot SP1) : « Choisir sur le globe » seulement avec des épingles, parcours de la
## liste affichée, « Lancer ce parcours » comme le choix dans la liste (filtre d'étiquette levé s'il le cachait).
func _test_globe_picker() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.set_routes(ROUTES)
	f.handle("A_LONG")   # Parcours
	_check(not _ids(f).has(MenuModel.GLOBE_ROUTES_ID), "sans épingle : pas de « Choisir sur le globe »")
	var pinned := [
		{"id": "demo", "name": "Col du lacet", "length_m": 40000.0, "status": "ready", "pin": {"lat": 42.8, "lon": 0.5, "place": "Pyrénées"}},
		{"id": "alpe", "name": "Alpe d'Huez", "length_m": 13800.0, "status": "ready", "pin": {"lat": 45.1, "lon": 6.0, "place": "Oisans"},
			"library": {"description": "", "region": "Oisans", "tags": ["col"]}},
		{"id": "circuit", "name": "Circuit des Prés", "length_m": 7000.0, "status": "ready", "route_type": "loop",
			"pin": {"lat": 46.0, "lon": 3.0, "place": "Bocage"}, "library": {"description": "", "region": null, "tags": ["grandprix"]}},
	]
	f.menu.set_mode_routes({"grandprix": "grandprix"})
	f.set_routes(pinned)
	_check(_ids(f).has(MenuModel.GLOBE_ROUTES_ID), "épingles : « Choisir sur le globe » dans la liste (%s)" % str(_ids(f)))
	var globe_ids: Array = f.globe_routes().map(func(r): return r["id"])
	_check(globe_ids == ["demo", "alpe"], "globe : parcours de la liste générale, pas ceux d'un mode (%s)" % str(globe_ids))
	f.menu.focus_item(MenuModel.GLOBE_ROUTES_ID)
	_check(f.handle("A_LONG") == {"action": "open_globe"}, "« Choisir sur le globe » : ouvre le globe")
	_check(f.state()["screen"] == "routes", "la liste reste derrière le globe")
	# Filtre « col » : le Col du lacet est caché dans la liste ; le choisir sur le globe lève le filtre.
	f.menu.focus_item(MenuModel.FILTER_ROUTES_ID)
	f.handle("A_LONG")
	_check(not _ids(f).has("demo"), "filtre « col » : Col du lacet caché de la liste")
	var act: Dictionary = f.pick_route("demo")
	_check(act.get("action") == "select_route" and act.get("route_id") == "demo", "Lancer ce parcours : select_route (%s)" % str(act))
	_check(f.state()["screen"] == "home" and f.state()["items"][0]["label"] == "Parcours : Col du lacet",
		"retour à l'accueil, parcours choisi (%s)" % f.state()["items"][0]["label"])
	_check(f.pick_route("alpe").is_empty(), "hors de la liste des parcours : rien")
	f.handle("A_LONG")   # Parcours
	_check(f.pick_route("inconnu").is_empty(), "parcours inconnu : rien")


func _init() -> void:
	_test_records_before_segments()
	_test_who_rides_focus_before_list()
	_test_summary_replay_and_main_menu()
	_test_summary_same_for_all_modes()
	_test_qwk_entry()
	_test_bots_menu()
	_test_plans()
	_test_ftp_flow()
	_test_library()
	_test_erg_submenu()
	_test_settings_screen()
	_test_connect_screen()
	_test_pairing_screen()
	_test_sim_session_in_devices()
	_test_relaunch_setting()
	_test_full_session()
	_test_abandon_and_summary_quit()
	_test_pause_after_workout_done()
	_test_u_turn_entry()
	_test_view()
	_test_globe_picker()
	print("test_menu_flow : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
