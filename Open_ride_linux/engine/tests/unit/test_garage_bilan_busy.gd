extends SceneTree

## Bandeau « Erreur du core [busy] garage » au bilan (lot GB1, essai guidé du 2 décembre) : le message `progression`
## envoyé avec le bilan fait redemander le catalogue du Garage. L'engine ne le redemande plus de lui-même pendant une
## séance (chargement, route, pause), où le core répond `busy` ; après la séance (`FINISHED`, `ERROR`), il le
## redemande, et le core l'accepte désormais.
## Lancement : godot --headless --path engine --script res://tests/unit/test_garage_bilan_busy.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")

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


func _test_states() -> void:
	var f = MenuFlow.new()
	_check(f.garage_listable(), "avant le premier état (poignée de main) : catalogue demandé")
	for st in ["IDLE", "READY", "FINISHED", "ERROR"]:
		f.on_state({"session_state": st})
		_check(f.garage_listable(), "%s : catalogue demandé (le core l'accepte)" % st)
	for st in ["LOADING", "RUNNING", "PAUSED"]:
		f.on_state({"session_state": st})
		_check(not f.garage_listable(), "%s : catalogue pas redemandé (le core répondrait busy)" % st)


func _init() -> void:
	_test_states()
	print("test_garage_bilan_busy : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
