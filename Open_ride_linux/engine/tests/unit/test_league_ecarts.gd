extends SceneTree

## Écarts de la ligue d'hiver au cahier CH (lot CH8, maquette CH0 02, plan §3.1 et §3.5) : « Mettre la saison en
## pause » et « Reprendre la saison » (`league_pause`), « Calendrier » au focus (8 manches, dates, résultats
## écrits), manche de la semaine sur l'écran de la séance conseillée (« Lancer la manche 1 », « Prochaine course »).
## Message `league` au format de league.status() (rivaux fictifs, FTP fictive 250 W).
## Lancement : godot --headless --path engine --script res://tests/unit/test_league_ecarts.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")
const MenuModel := preload("res://scripts/menu_model.gd")
const League := preload("res://scripts/league_view_model.gd")
const Coach := preload("res://scripts/coach_view_model.gd")
const IpcClientScript := preload("res://scripts/ipc_client.gd")

const COACH_MSG := {"type": "coach", "v": 1, "request_cmd_id": 3, "date": "2026-11-25", "need": "light",
	"need_label": "aérobie léger", "rule": "R4", "reason": "Endurance du jour.", "duration_s": 3600, "notes": [],
	"alternatives": [], "workout": {"id": "endurance_1h", "name": "Endurance 1 h", "need": "light",
		"dominant_zone": "Z2", "duration_s": 3600, "tss_estimate": 45},
	"other_workouts": [], "route": {}, "details": {"objective": "endurance", "next_race": null}}

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


static func _standings() -> Array:
	var out: Array = []
	for i in range(12):
		var me := i == 3
		out.append({"place": i + 1, "id": "me" if me else "r%d" % i, "name": "Toi" if me else "Rival %d" % i,
			"style": null if me else "Rouleur", "team": null if me else "Équipe %d" % i,
			"color": null if me else "#7fc4d9", "points": 0.0, "ran": 0, "wins": 0, "me": me})
	return out


## Saison en semaine 3 : manche 1 courue (2e), manche 2 simulée, manche 3 à courir (ou en pause).
static func _msg(paused := false, paused_weeks := 0, done := false) -> Dictionary:
	return {"type": "league", "v": 1, "request_cmd_id": 4, "season": {"number": 1, "start": "2026-11-23",
		"end": "2027-01-17", "weeks": 8, "week": 3, "paused": paused, "closed": null,
		"home_line": "4e · manche 3/8 : Grand Prix, à courir cette semaine",
		"round": {"index": 2, "mode": "grandprix", "event": null, "title": "Grand Prix des objets",
			"short": "Grand Prix", "decides": "tête et objets", "terrain": "grandprix", "done": done,
			"open": not done and not paused, "playable": not done and not paused},
		"classic_day": null, "classic": {"day": null, "from": "2026-12-12", "open": false, "done": false,
			"place": null, "points": null},
		"paused_weeks": paused_weeks, "calendar": [2, "s", null, null, null, null, null, null],
		"trophy": null, "standings": _standings()}}


func _ids(st: Dictionary) -> Array:
	return st["items"].map(func(it): return str(it["id"]))


func _item(st: Dictionary, id: String) -> Dictionary:
	for it in st["items"]:
		if str(it["id"]) == id:
			return it
	return {}


func _init() -> void:
	_test_calendar()
	_test_pause()
	_test_coach()
	_test_older_core()
	print("test_league_ecarts : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)


func _test_calendar() -> void:
	var m = League.new()
	m.on_league(_msg())
	var ids := _ids({"items": m.items()})
	_check(ids == [League.RUN_ID, League.CLASSIC_DATE_ID, League.CALENDAR_ID, League.PAUSE_ID],
		"écran de la ligue : calendrier et pause après la classique (%s)" % str(ids))
	var sh: Dictionary = m.sheet(250.0, League.CALENDAR_ID)
	var lines: Array = sh["lines"]
	_check(sh["title"] == "Calendrier · saison 1" and lines.size() == 9, "fiche du calendrier : 8 manches et la classique")
	_check(lines[0] == "Semaine 1 (23 nov.) · Course en tours : 2e, 20 pts", "manche courue : place et points (%s)" % lines[0])
	_check(lines[1] == "Semaine 2 (30 nov.) · Dernier survivant : non courue, 0 pt (rivaux simulés)",
		"manche simulée écrite (%s)" % lines[1])
	_check(lines[2] == "Semaine 3 (7 déc.) · Grand Prix : cette semaine", "manche de la semaine (%s)" % lines[2])
	_check(lines[7] == "Semaine 8 (11 janv.) · Finale : à venir", "finale à venir (%s)" % lines[7])
	_check(str(lines[8]).begins_with("Classique"), "classique en bas du calendrier")
	# Pause passée : les dates glissent.
	m.on_league(_msg(false, 1))
	_check(m.sheet(250.0, League.CALENDAR_ID)["lines"][0].begins_with("Semaine 1 (30 nov.)"),
		"une semaine gelée : calendrier décalé d'une semaine")


func _test_pause() -> void:
	var m = League.new()
	m.on_league(_msg())
	var it: Dictionary = m.items()[3]
	_check(it["label"] == "Mettre la saison en pause" and it["enabled"], "libellé du cahier : « Mettre la saison en pause »")
	var sh: Dictionary = m.sheet(250.0, League.PAUSE_ID)
	_check(sh["title"] == "Mettre la saison en pause" and "4 semaines gelées au plus dans la saison (déjà 0) ; au-delà, saison close sans trophée." in sh["lines"],
		"fiche de la pause : limite de 4 semaines écrite")
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.on_league(_msg())
	f.menu.focus_item("league")
	f.handle("A_LONG")
	f.menu.focus_item(League.PAUSE_ID)
	var act: Dictionary = f.handle("A_LONG")
	_check(act == {"action": "league_pause", "paused": true} and f.state()["status"] == "Mise en pause de la saison…",
		"mettre en pause : league_pause vrai (%s)" % act)
	f.on_league(_msg(true))
	var st: Dictionary = f.state()
	_check(_item(st, League.PAUSE_ID)["label"] == "Reprendre la saison" and _item(st, League.PAUSE_ID)["detail"] == "0 sem. gelée sur 4",
		"en pause : « Reprendre la saison », semaines gelées écrites (%s)" % _item(st, League.PAUSE_ID)["detail"])
	_check(not _item(st, League.RUN_ID)["enabled"] and _item(st, League.RUN_ID)["label"] == "Manche 3"
		and _item(st, League.RUN_ID)["detail"] == "saison en pause",
		"en pause : manche grisée, expliquée")
	_check(f.card(st).get("title", "") == "Saison en pause", "fiche : saison en pause")
	f.menu.focus_item(League.PAUSE_ID)
	act = f.handle("A_LONG")
	_check(act == {"action": "league_pause", "paused": false} and f.state()["status"] == "Reprise de la saison…",
		"reprendre : league_pause faux")
	f.on_league(_msg(true, 2))
	_check(_item(f.state(), League.PAUSE_ID)["detail"] == "2 sem. gelées sur 4", "deux semaines gelées : pluriel écrit")
	var c = IpcClientScript.new()   # sans _ready : aucun port ouvert, envoi sans effet
	_check(c.league_pause(true) > 0, "client IPC : commande league_pause")


func _test_coach() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.set_routes([{"id": "boucle", "name": "Boucle des Prés", "status": "ready", "length_m": 4000, "route_type": "loop"}])
	f.on_coach(COACH_MSG)
	f.on_league(_msg())
	f.menu.push_screen(Coach.SCREEN)
	var st: Dictionary = f.state()
	var ids := _ids(st)
	_check(League.COACH_RUN_ID in ids and ids.find(League.COACH_RUN_ID) == ids.find("coach_race") + 1,
		"séance conseillée : « Lancer la manche » après « Lancer la course » (%s)" % str(ids))
	_check(_item(st, League.COACH_RUN_ID)["label"] == "Lancer la manche 3"
		and _item(st, League.COACH_RUN_ID)["detail"] == "Grand Prix", "libellé : manche et mode écrits")
	_check(_item(st, "coach_race_date")["detail"] == "ligue, manche 3",
		"« Prochaine course » : la manche de la semaine (%s)" % _item(st, "coach_race_date")["detail"])
	f.menu.focus_item(League.COACH_RUN_ID)
	_check(f.card(f.state()).get("title", "") == "Ligue d'hiver · manche de la semaine"
		and f.card(f.state()).get("name", "") == "Manche 3 : Grand Prix", "fiche : la manche")
	var act: Dictionary = f.handle("A_LONG")
	st = f.state()
	_check(act.get("action") == "sequence" and st["screen"] == MenuModel.READY and f.menu.mode == "league"
		and str(st["title"]).begins_with("Prêt : Ligue d'hiver"), "« Lancer la manche » ouvre l'écran Prêt de la manche (%s, %s, %s, %s)" % [act.get("action"), st["screen"], f.menu.mode, st["title"]])
	# Course annoncée : sa date reste ; manche faite ou saison en pause : rien de la ligue.
	var items: Array = League.merge_coach([{"id": "coach_race", "label": "Lancer la course"},
		{"id": "coach_race_date", "label": "Prochaine course", "detail": "sam. 12 déc."}], {"id": "x"}, "ligue, manche 3")
	_check(items[2]["detail"] == "sam. 12 déc." and items[1]["id"] == "x", "course annoncée : sa date gardée")
	var m = League.new()
	m.on_league(_msg(false, 0, true))
	_check(m.coach_item().is_empty() and m.race_detail() == "", "manche faite : rien au conseil")
	m.on_league(_msg(true))
	_check(m.coach_item().is_empty() and m.race_detail() == "", "saison en pause : rien au conseil")
	var rest: Array = League.merge_coach([{"id": "rest", "label": "Repos conseillé aujourd'hui"},
		{"id": "coach_other"}], {"id": League.COACH_RUN_ID}, "")
	_check(rest[1]["id"] == League.COACH_RUN_ID, "jour de repos : la manche reste proposée")


## Core d'avant CH8 (sans `paused_weeks` ni `calendar`) : rien de nouveau à l'écran.
func _test_older_core() -> void:
	var m = League.new()
	var msg := _msg()
	msg["season"].erase("paused_weeks")
	msg["season"].erase("calendar")
	m.on_league(msg)
	_check(_ids({"items": m.items()}) == [League.RUN_ID, League.CLASSIC_DATE_ID], "core plus ancien : ni calendrier ni pause")
