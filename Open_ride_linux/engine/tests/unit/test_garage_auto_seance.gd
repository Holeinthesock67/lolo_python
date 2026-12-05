extends SceneTree

## Catalogue du Garage redemandé sans geste du joueur (lot GA1, essai du 5 décembre) : au départ automatique, le
## message `progression` arrivait au chargement de la partie, l'engine redemandait le catalogue et le core, déjà en
## séance, répondait « Garage impossible pendant une séance » : bandeau « Erreur du core [busy] » affiché. Le
## catalogue n'est plus redemandé en séance à la poignée de main ; le refus d'une demande automatique est tu.
## Lancement : godot --headless --path engine --script res://tests/unit/test_garage_auto_seance.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")
const GarageViewModel := preload("res://scripts/garage_view_model.gd")

const REFUS := "Garage impossible pendant une séance (terminer d'abord)."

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


func _flow(state: String):
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": state})
	return f


func _test_not_requested_in_session() -> void:
	for st in ["LOADING", "RUNNING", "PAUSED"]:
		var f = _flow(st)
		_check(not f.want_auto_garage(), "%s : catalogue pas redemandé" % st)
		_check(not f.swallows_auto_garage_error("busy", REFUS), "%s : rien en attente, rien tu" % st)
	for st in ["IDLE", "READY", "FINISHED"]:
		_check(_flow(st).want_auto_garage(), "%s : catalogue redemandé" % st)


func _test_race_with_auto_start() -> void:
	var f = _flow("READY")
	_check(f.want_auto_garage(), "Prêt : catalogue redemandé")
	f.on_state({"session_state": "RUNNING"})   # départ automatique avant la réponse
	_check(f.swallows_auto_garage_error("busy", REFUS), "refus du core en séance : tu")
	_check(not f.swallows_auto_garage_error("busy", REFUS), "un seul refus tu par demande")


func _test_progression_in_session() -> void:
	# `progression` reçu en séance : catalogue redemandé quand même (apparence des pièces), refus du core tu
	var f = _flow("RUNNING")
	f.mark_auto_garage()
	_check(f.swallows_auto_garage_error("busy", REFUS), "progression en séance : refus du core tu")
	f.mark_auto_garage()
	f.on_garage([])
	_check(not f.swallows_auto_garage_error("busy", REFUS), "catalogue reçu en séance : plus rien en attente")


func _test_answered_then_other_busy() -> void:
	var f = _flow("IDLE")
	f.want_auto_garage()
	f.on_garage([])
	_check(not f.swallows_auto_garage_error("busy", REFUS), "catalogue reçu : plus rien en attente")
	f.want_auto_garage()
	_check(not f.swallows_auto_garage_error("busy", "Une autre action est en cours."),
		"busy d'une autre commande : toujours montré")
	_check(not f.swallows_auto_garage_error("bad_args", REFUS), "autre code : toujours montré")


func _test_garage_screen_keeps_message() -> void:
	var f = _flow("READY")
	f.menu.open_screen(GarageViewModel.SCREEN)
	f.want_auto_garage()
	_check(f.is_visible(), "Garage ouvert et visible")
	_check(not f.swallows_auto_garage_error("busy", REFUS), "Garage ouvert : refus laissé au Garage, en mots")


func _init() -> void:
	_test_not_requested_in_session()
	_test_race_with_auto_start()
	_test_progression_in_session()
	_test_answered_then_other_busy()
	_test_garage_screen_keeps_message()
	print("test_garage_auto_seance : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
