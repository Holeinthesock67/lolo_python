extends SceneTree

## Liste des parcours restée « indisponible » (répétition de l'essai du 28 novembre) : core sans réponse au
## démarrage, trois demandes perdues, puis core de nouveau joignable ; l'écran Parcours gardait
## « Liste des parcours indisponible — core sans réponse » jusqu'à la relance du jeu. menu_flow.gd redemande
## désormais la liste seule toutes les LIST_RETRY_S secondes, tant qu'elle manque et que le core envoie ses trames.
## Lancement : godot --headless --path engine --script res://tests/unit/test_relance_listes.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")
const MenuModel := preload("res://scripts/menu_model.gd")

const ROUTES := [{"id": "demo", "name": "Démo", "length_m": 4000.0, "is_loop": true, "status": "ready"}]
const WORKOUTS := [{"id": "sweet", "name": "Sweet spot", "duration_s": 3600, "selectable": true}]

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("  OK  ", msg)
	else:
		_failures += 1
		push_error("ÉCHEC : " + msg)
		print("  ÉCHEC  ", msg)


func _labels(f, screen: String) -> Array:
	var out: Array = []
	for it in f.menu._screens[screen]["items"]:
		out.append(str(it.get("label", "")))
	return out


func _test_routes_retried_until_answer() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	_check(f.on_state({"session_state": "IDLE"}, 0.0) == [{"action": "list"}], "premier état : toutes les listes demandées")
	f.list_failed("routes")   # trois demandes sans réponse (ipc_client.gd)
	_check("Liste des parcours indisponible" in _labels(f, MenuModel.ROUTES), "liste indisponible affichée")
	_check(f.on_state({"session_state": "IDLE"}, 2.0).is_empty(), "pas de nouvelle demande avant LIST_RETRY_S")
	var acts: Array = f.on_state({"session_state": "IDLE"}, 0.0 + MenuFlow.LIST_RETRY_S + 0.1)
	_check(acts == [{"action": "relist", "lists": ["routes"]}], "liste des parcours redemandée seule (%s)" % str(acts))
	_check(f.on_state({"session_state": "IDLE"}, 6.0).is_empty(), "une seule demande en cours à la fois")
	f.list_failed("routes")   # nouvel échec : nouvelle relance plus tard
	acts = f.on_state({"session_state": "IDLE"}, 6.0 + MenuFlow.LIST_RETRY_S + 0.1)
	_check(acts == [{"action": "relist", "lists": ["routes"]}], "core toujours muet : relancée encore")
	f.set_routes(ROUTES)   # le core répond de nouveau
	_check(not "Liste des parcours indisponible" in _labels(f, MenuModel.ROUTES), "liste reçue : parcours affichés")
	f.list_failed("workouts")
	f.set_routes(ROUTES)
	acts = f.on_state({"session_state": "IDLE"}, 100.0)
	_check(acts == [{"action": "relist", "lists": ["workouts"]}], "parcours reçus : seuls les entraînements relancés (%s)" % str(acts))
	f.set_workouts(WORKOUTS)
	f.list_failed("routes")
	f.set_routes(ROUTES)
	_check(f.on_state({"session_state": "IDLE"}, 200.0).is_empty(), "tout est reçu : plus de relance")


func _test_no_retry_without_core() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"}, 0.0)
	f.list_failed("routes")
	_check(f.on_state({}, 50.0).is_empty(), "trame sans état (core pas encore là) : pas de relance")
	f.lists_needed()   # core relancé : toutes les listes repartent, la relance seule attend leur échec
	_check(f.on_state({"session_state": "IDLE"}, 60.0) == [{"action": "list"}], "core relancé : listes redemandées")
	_check(f.on_state({"session_state": "IDLE"}, 70.0).is_empty(), "pas de relance en double avec « list »")


func _test_route_imports_not_retried() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"}, 0.0)
	f.list_failed("route_imports")
	f.list_failed("coach")
	_check(f.on_state({"session_state": "IDLE"}, 50.0).is_empty(), "traces à importer et conseil : demandés à l'ouverture, pas relancés")


func _init() -> void:
	_test_routes_retried_until_answer()
	_test_no_retry_without_core()
	_test_route_imports_not_retried()
	print("test_relance_listes : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
