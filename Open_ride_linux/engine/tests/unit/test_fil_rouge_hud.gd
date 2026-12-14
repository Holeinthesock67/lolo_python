extends SceneTree

## Tests sans écran du fil rouge de la séance libre (lot FIL1) : objet `fil_rouge` de la trame `state` traduit en
## consigne écrite (zone « À FAIRE » commune) et en moments (nouvelle mission, réussie, ratée), une seule fois
## chacun ; bot à rattraper nommé, jamais désigné par une couleur ; rien hors du fil rouge.
## Lancement : godot --headless --path engine --script res://tests/unit/test_fil_rouge_hud.gd

const Model := preload("res://scripts/fil_rouge_hud_model.gd")
const Feedback := preload("res://scripts/feedback_model.gd")
const EventSounds := preload("res://scripts/event_sounds_model.gd")
const SummaryViewModel := preload("res://scripts/summary_view_model.gd")

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _init() -> void:
	call_deferred("_run")


func _state(fr, bots: Array = []) -> Dictionary:
	return {"session_state": "RUNNING", "s": 1200.0, "bots": bots, "fil_rouge": fr}


func _run() -> void:
	var m = Model.new()
	_check(m.consigne({"session_state": "RUNNING"}).is_empty(), "sans fil rouge : pas de consigne")
	_check(m.moments({"session_state": "RUNNING"}).is_empty(), "sans fil rouge : pas de moment")
	_check(m.consigne(null).is_empty(), "sans trame : rien")

	var waiting := {"mission": null, "n": 0, "ok": 0, "of": 0, "last": null, "next_s": 40}
	_check(m.consigne(_state(waiting)).is_empty(), "entre deux missions : zone de consigne libre")
	_check(m.moments(_state(waiting)).is_empty(), "avant la première mission : aucun moment")

	var cad := {"mission": {"kind": "cadence", "target": 95, "left_s": 150, "left_m": 320, "progress": 0.36},
		"n": 1, "ok": 0, "of": 0, "last": null, "next_s": null}
	var c: Dictionary = m.consigne(_state(cad))
	_check(c["k"] == "FIL ROUGE · MISSION 1", "titre de la consigne : %s" % c["k"])
	_check(c["action"] == "Tiens 95 tr/min (± 5) pendant 500 m", "cadence écrite : %s" % c["action"])
	_check(c["detail"] == "Reste 320 m", "reste en mètres : %s" % c["detail"])
	var mo: Array = m.moments(_state(cad))
	_check(mo.size() == 1 and mo[0]["family"] == "depart" and mo[0]["title"] == "Fil rouge : mission 1",
		"nouvelle mission annoncée")
	_check(m.moments(_state(cad)).is_empty(), "annoncée une seule fois")

	var won := {"mission": null, "n": 1, "ok": 1, "of": 1, "last": {"n": 1, "kind": "cadence", "ok": true},
		"next_s": 120}
	mo = m.moments(_state(won))
	_check(mo.size() == 1 and mo[0]["family"] == "bien" and mo[0]["title"] == "Mission réussie"
		and "réussies : 1 sur 1" in str(mo[0]["sub"]), "mission réussie : + BIEN, compte écrit")
	_check(m.moments(_state(won)).is_empty(), "réussite annoncée une seule fois")

	var bots := [{"id": "climber#1", "name": "Léo Marchal", "s": 1260.0}]
	var chase := {"mission": {"kind": "chase", "target": 0, "left_s": 95, "progress": 0.2, "rival": "climber#1",
		"gap_m": 60}, "n": 2, "ok": 1, "of": 1, "last": {"n": 1, "kind": "cadence", "ok": true}, "next_s": null}
	c = m.consigne(_state(chase, bots))
	_check(c["action"] == "Rattrape Léo Marchal, 60 m devant", "bot nommé, pas de couleur : %s" % c["action"])
	_check(c["detail"] == "Reste 95 s · réussies : 1 sur 1", "reste en secondes et compte : %s" % c["detail"])
	_check(not ("rouge" in c["action"] or "bleu" in c["action"]), "jamais une couleur pour désigner le bot")
	mo = m.moments(_state(chase, bots))
	_check(mo.size() == 1 and mo[0]["family"] == "depart", "deuxième mission annoncée")

	var lost := {"mission": null, "n": 2, "ok": 1, "of": 2, "last": {"n": 2, "kind": "chase", "ok": false},
		"next_s": 150}
	mo = m.moments(_state(lost))
	_check(mo.size() == 1 and mo[0]["family"] == "attention" and mo[0]["title"] == "Mission ratée",
		"mission ratée : ! ATTENTION écrit")

	# toutes les sortes ont des mots, et leurs sons existent
	for kind in ["cadence", "spin", "sprint", "recup", "steady", "descent", "climb", "chase"]:
		var a := Model.action({"kind": kind, "target": 200, "rival": "x", "gap_m": 50})
		_check(a != "", "%s : %s" % [kind, a])
	_check(Model.action({"kind": "steady", "target": 0}) == "Choisis ta puissance et garde-la 1 min",
		"régularité avant la référence")
	for snd in ["wtf_micro", "wtf_round_ok", "wtf_round_fail"]:
		_check(EventSounds.JINGLES.has(snd), "son %s connu" % snd)

	# la zone commune reprend la consigne telle quelle
	var fb = Feedback.new()
	var view: Dictionary = fb.view(_state(cad), 0.0, m.consigne(_state(cad)))
	_check(view["consigne"]["k"] == "FIL ROUGE · MISSION 1", "zone de consigne commune")

	# bilan : une ligne écrite, rien sans mission jugée
	var svm = SummaryViewModel.new()
	var lines: Array = svm.mode_lines({"fil_rouge": {"ok": 3, "of": 5, "missions": []}})
	_check(lines.size() == 1 and lines[0]["label"] == "Fil rouge" and lines[0]["value"] == "3 réussies sur 5",
		"ligne du bilan : %s" % str(lines))
	_check(svm.mode_lines({"fil_rouge": {"ok": 0, "of": 0, "missions": []}}).is_empty(), "bilan sans mission : rien")

	m.reset()
	_check(m.moments(_state(cad)).size() == 1, "après reset : nouvelle séance, missions réannoncées")

	print("test_fil_rouge_hud : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
