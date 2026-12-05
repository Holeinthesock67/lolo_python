extends SceneTree

## Tests sans écran de strip_watch.gd (lot BG1) : une ligne « [bande] » quand la bande de course perd des lignes,
## rien quand elle grandit ou reste pareille, au plus une ligne par seconde.
## Lancement : godot --headless --path engine --script res://tests/unit/test_strip_watch.gd

const Watch := preload("res://scripts/strip_watch.gd")

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


static func _view(n: int) -> Dictionary:
	var rows: Array = []
	for i in n:
		rows.append({"place": i + 1})
	return {"visible": true, "strip": rows}


func _init() -> void:
	var w = Watch.new()
	var full := {"seq": 10, "session_state": "RUNNING", "gp": {}, "bots": [{}, {}], "bot_ahead": "b1"}
	_check(w.on_frame(_view(12), full, [], 0.0) == "", "première image : rien")
	_check(w.on_frame(_view(12), full, [], 0.03) == "", "même nombre de lignes : rien")
	var thin := {"seq": 11, "session_state": "RUNNING", "gp": {}, "bot_ahead": "b1"}
	var line: String = w.on_frame(_view(1), thin, ["bot_move"], 0.06)
	_check(line.begins_with("[bande] 12 -> 1 lignes : seq 11"), "bande réduite : ligne écrite (%s)" % line)
	_check(line.contains("bots absent") and line.contains("bandeau bot_move"), "contenu de la trame et bandeau cités")
	_check(w.on_frame(_view(12), full, [], 0.09) == "", "bande revenue : rien")
	_check(w.on_frame(_view(1), thin, [], 0.12) == "", "deuxième baisse dans la seconde : rien")
	_check(w.on_frame(_view(12), full, [], 1.5) == "", "remontée")
	_check(w.on_frame({"visible": false}, full, [], 1.6).begins_with("[bande] 12 -> 0"), "bande cachée en course : ligne")
	_check(w.lines_written == 2, "deux lignes écrites")
	print("test_strip_watch : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
