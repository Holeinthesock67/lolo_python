extends SceneTree

## Faux refus de l'écran Prêt (lot ME2, répétition de l'essai du 28 novembre) : au Cyber-Rogue, « × REFUSÉ · Départ
## impossible : une autre action est en cours » s'affichait alors que la run démarrait. Le core ne refuse jamais
## `start` par `busy` : ce `busy` répondait à une autre commande (list_garage d'une nouvelle poignée de main, séance
## déjà partie côté core). Le refus du départ ne s'écrit plus que pour les codes d'un vrai refus de `start`, écran
## Prêt affiché, et s'efface quand la séance part.
## Lancement : godot --headless --path engine --script res://tests/unit/test_refus_pret_busy.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")
const MenuModel := preload("res://scripts/menu_model.gd")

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


func _ready_flow():
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "READY"})
	f.menu.mode = "rogue"
	f.menu.open_screen(MenuModel.READY)
	return f


func _status(f) -> String:
	return str(f.state().get("status", ""))


func _test_busy_not_a_start_refusal() -> void:
	var f = _ready_flow()
	_check(not f.explains_error("busy"), "busy : pas un refus du départ (bandeau du core à la place)")
	f.on_error("busy", "Garage impossible pendant une séance (terminer d'abord).")
	_check(_status(f).find("REFUSÉ") < 0, "Prêt du Cyber-Rogue : pas de « × REFUSÉ » pour un busy (%s)" % _status(f))
	# un vrai refus du départ reste expliqué
	f.on_error("bad_args", "Le mode WTF se joue sans entraînement ERG.")
	_check(_status(f).begins_with("× REFUSÉ · Départ impossible : "), "vrai refus du départ toujours expliqué")


func _test_hidden_ready_screen() -> void:
	var f = _ready_flow()
	# « Démarrer » accepté : attente du départ au pédalage, menu caché, écran Prêt encore courant
	f.on_state({"session_state": "READY", "start_wait": {"phase": "pedalage"}})
	_check(not f.is_visible(), "attente du départ : menu caché")
	f.on_error("bad_args", "refus tardif")
	_check(f.ready_message == "", "menu caché : aucun refus noté sur l'écran Prêt")
	f.on_state({"session_state": "RUNNING"})
	f.on_error("plan_invalid", "Aucune séance du plan à faire aujourd'hui.")
	_check(f.ready_message == "", "séance en route : aucun refus noté")


func _test_cleared_when_session_starts() -> void:
	var f = _ready_flow()
	f.on_error("workout_invalid", "Entraînement « x » invalide")
	_check(f.ready_message != "", "refus affiché")
	f.on_state({"session_state": "RUNNING"})
	_check(f.ready_message == "", "séance partie : refus effacé")


func _init() -> void:
	_test_busy_not_a_start_refusal()
	_test_hidden_ready_screen()
	_test_cleared_when_session_starts()
	print("test_refus_pret_busy : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
