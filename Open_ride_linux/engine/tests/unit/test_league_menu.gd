extends SceneTree

## Ligue d'hiver au menu (série CH, lot CH4a, maquettes CH0 01 à 03) : ligne de l'accueil après la séance
## conseillée, écran de la ligue (classement, « Toi » écrit et encadré), écran Prêt d'une manche sur une boucle
## (`start` {mode race, league} ; lot CH4c : mode et parcours de chaque manche), saison à commencer, encart du bilan. Message `league` au format de
## league.status() (rivaux et équipes fictifs, FTP fictive 250 W).
## Lancement : godot --headless --path engine --script res://tests/unit/test_league_menu.gd

const MenuFlow := preload("res://scripts/menu_flow.gd")
const MenuModel := preload("res://scripts/menu_model.gd")
const League := preload("res://scripts/league_view_model.gd")
const Summary := preload("res://scripts/summary_view_model.gd")
const DetailCard := preload("res://scripts/detail_card.gd")
const IpcClientScript := preload("res://scripts/ipc_client.gd")

const NAMES := ["Fabien Lacroix", "Gaël Perrin", "Hugo Marchal", "Nils Pujol", "Oscar Lemaire", "Pierre Vasseur",
	"Simon Barral", "Théo Valette", "Toi", "Victor Chauvin", "Yann Mercier", "Zacharie Brun"]
const STYLES := ["Grimpeur", "Sprinteur", "Rouleur", "Diesel", "Rouleur", "Rouleur", "Grimpeur", "Diesel", "",
	"Sprinteur", "Grimpeur", "Sprinteur"]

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
	for i in range(NAMES.size()):
		var me: bool = NAMES[i] == "Toi"
		out.append({"place": i + 1, "id": "me" if me else "r%d" % i, "name": NAMES[i],
			"style": null if me else STYLES[i], "team": null if me else "Équipe %d" % i,
			"color": null if me else "#7fc4d9", "points": 0.0, "ran": 0, "wins": 0, "me": me})
	return out


static func _msg(done := false, playable := true, closed = null) -> Dictionary:
	return {"type": "league", "v": 1, "request_cmd_id": 4, "season": {"number": 1, "start": "2026-11-23",
		"end": "2027-01-17", "weeks": 8, "week": 1, "paused": false, "closed": closed,
		"home_line": "9e · manche 1/8 : Course en tours, à courir cette semaine",
		"round": {"index": 0, "mode": "race", "event": null, "title": "Course en tours, circuit vallonné",
			"short": "Course en tours", "decides": "rouleurs", "terrain": "boucle", "done": done, "open": not done,
			"playable": playable and not done},
		"classic_day": null, "trophy": null, "standings": _standings()}}


func _ids(st: Dictionary) -> Array:
	return st["items"].map(func(it): return str(it["id"]))


func _item(st: Dictionary, id: String) -> Dictionary:
	for it in st["items"]:
		if str(it["id"]) == id:
			return it
	return {}


func _init() -> void:
	_test_model()
	_test_flow()
	_test_grand_prix_loop()
	_test_other_modes()
	_test_card()
	_test_summary()
	_test_palmares()
	_test_podium()
	_test_classic()
	_test_relance()
	print("test_league_menu : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)


func _test_model() -> void:
	var m = League.new()
	_check(m.home_detail() == "", "accueil : rien avant la réponse du core")
	m.on_league({"type": "league", "v": 1, "request_cmd_id": 1, "season": null})
	_check(m.home_detail() == "8 semaines contre 11 rivaux" and m.items()[0]["id"] == League.NEW_ID
		and m.items()[0]["label"] == "Commencer la saison 1", "sans saison : la commencer")
	m.on_league(_msg())
	var it: Dictionary = m.items()[0]
	_check(it["id"] == League.RUN_ID and it["label"] == "Courir la manche 1 : Course en tours" and it["enabled"],
		"manche de la semaine à courir (%s)" % it["label"])
	_check(m.title() == "Ligue d'hiver · saison 1 · semaine 1 sur 8", "titre (%s)" % m.title())
	var rows: Array = League.table_rows(_msg()["season"]["standings"], 250.0)
	_check(rows.size() == 12 and rows[8]["name"] == "Toi" and rows[8]["me"] and rows[8]["style"] == "FTP 250 W"
		and rows[0]["style"] == "0" and rows[0]["points"] == "0 pts" and rows[0]["ran"] == "0/8",
		"tableau : « Toi » et la FTP, équipe écrite (« Équipe 0 » → « 0 ») (%s)" % str(rows[0]))
	_check(League.team_label({"team": "Équipe Coquelicot", "style": "sprinter"}) == "Coquelicot"
		and League.team_label({"team": null, "style": "climber"}) == "grimpeur",
		"lot MN1 : équipe écrite sans « Équipe », caractère si le core n'envoie pas d'équipe")
	_check(m.ready({"route_type": "loop"})["enabled"] and m.ready({"route_type": "loop"})["detail"].begins_with("manche 1 sur 8"),
		"Prêt : boucle acceptée")
	_check(not m.ready({"route_type": "open"})["enabled"] and "boucle" in m.ready({"route_type": "open"})["detail"],
		"Prêt : parcours en ligne refusé, expliqué")
	m.on_league(_msg(true))
	_check(not m.items()[0]["enabled"] and m.items()[0]["label"] == "Manche 1 faite" and m.items()[0]["detail"] == "prochaine lundi"
		and not m.ready({"route_type": "loop"})["enabled"], "manche courue : grisée, prochaine lundi")
	m.on_league(_msg())
	m.weekday = 6
	_check("À courir avant dimanche soir : encore 2 jours." in m.sheet(250.0)["lines"], "samedi : 2 jours écrits")
	m.weekday = 0
	_check("À courir avant dimanche soir : dernier jour." in m.sheet(250.0)["lines"], "dimanche : dernier jour")
	m.weekday = 2
	_check("À courir avant dimanche soir." in m.sheet(250.0)["lines"], "mardi : sans compte des jours")
	m.on_league(_msg(false, false))
	_check(m.items()[0]["detail"] == "pas encore jouable dans cette version", "mode pas encore jouable : expliqué")
	m.on_league(_msg(false, true, "fin"))
	_check(m.items()[0]["id"] == League.NEW_ID and m.items()[0]["label"] == "Commencer la saison 2",
		"saison finie : la suivante")


func _test_flow() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.set_routes([{"id": "ligne", "name": "Col en ligne", "status": "ready", "length_m": 12000, "route_type": "open"},
		{"id": "boucle", "name": "Boucle des Prés", "status": "ready", "length_m": 4000, "route_type": "loop"}])
	_check(not "league" in _ids(f.state()), "accueil : pas de ligne avant la réponse du core")
	f.on_league(_msg())
	var st: Dictionary = f.state()
	_check("league" in _ids(st) and _ids(st).find("league") == _ids(st).find("world") - 1
		and _item(st, "league")["detail"].begins_with("9e · manche 1/8"), "accueil : « Ligue d'hiver » avant le parcours")
	f.menu.coach_detail = "Endurance · 1 h"
	f.menu.set_coach_home("Endurance · 1 h")
	st = f.state()
	_check(_ids(st).find("league") == _ids(st).find("coach") + 1, "accueil : après « Séance conseillée »")
	f.menu.focus_item("league")
	_check(f.handle("A_LONG") == {"action": "league_status"}, "ouvrir : league_status demandé")
	st = f.state()
	_check(st["screen"] == League.SCREEN and _ids(st) == [League.RUN_ID] and st["title"].begins_with("Ligue d'hiver · saison 1"),
		"écran de la ligue")
	var card: Dictionary = f.card(st)
	_check(card.get("table", []).size() == 12 and str(card.get("title", "")).begins_with("Classement général"),
		"fiche : classement des 12")
	var act: Dictionary = f.handle("A_LONG")
	st = f.state()
	_check(act.get("action") == "sequence" and act["list"][0] == {"action": "select_route", "route_id": "boucle"}
		and act["list"][1] == {"action": "select_workout", "workout_id": null}, "manche : boucle choisie, sans ERG")
	_check(st["screen"] == MenuModel.READY and st["title"] == "Prêt : Ligue d'hiver — Boucle des Prés"
		and _ids(st) == ["start", "change_route"] and _item(st, "start")["enabled"], "écran Prêt de la manche")
	act = f.handle("A_LONG")
	_check(act == {"action": "start", "args": {"mode": "race", "league": true}}, "Démarrer : course de la ligue (%s)" % act)
	f.menu.reset()
	_check(f.menu.mode == "free", "retour à l'accueil : mode libre")
	# Saison finie : « Commencer la saison 2 » demande league_new.
	f.on_league(_msg(false, true, "fin"))
	f.menu.focus_item("league")
	f.handle("A_LONG")
	_check(f.handle("A_LONG") == {"action": "league_new"} and f.state()["status"] == "Création de la saison…",
		"nouvelle saison : league_new")
	f.on_error("bad_args", "Ligue d'hiver : une saison est déjà en cours.")
	_check(f.state()["status"].begins_with("Échec") and f.state()["status_error"], "refus du core sur la ligne d'état")


## Sans boucle libre (cas des contenus de départ : parcours libres en ligne), la manche prend le premier circuit du
## Grand Prix et « Changer de parcours » ouvre la liste du Grand Prix.
func _test_grand_prix_loop() -> void:
	var f = MenuFlow.new()
	f.connect_done = true
	f.menu.set_modes(["ride", "erg", "grandprix", "race"])
	f.menu.set_mode_routes({"track": "velodrome", "grandprix": "grandprix"})
	f.set_routes([{"id": "demo", "name": "Col du lacet", "status": "ready", "length_m": 5000.0, "route_type": "point_to_point"},
		{"id": "vignes", "name": "Route des Vignes", "status": "ready", "length_m": 6000.0, "route_type": "point_to_point",
			"library": {"tags": ["grandprix"]}},
		{"id": "demo-circuit", "name": "Circuit des Prés", "status": "ready", "length_m": 3000.0, "route_type": "loop",
			"library": {"tags": ["grandprix"]}}])
	f.on_state({"session_state": "IDLE"})
	f.on_league(_msg())
	f.menu.focus_item("league")
	f.handle("A_LONG")
	var act: Dictionary = f.handle("A_LONG")
	var st: Dictionary = f.state()
	_check(act.get("list", [{}])[0] == {"action": "select_route", "route_id": "demo-circuit"} and st["screen"] == MenuModel.READY
		and st["title"] == "Prêt : Ligue d'hiver — Circuit des Prés" and _item(st, "start")["enabled"],
		"sans boucle libre : circuit du Grand Prix (%s)" % st["title"])
	f.menu.focus_item("change_route")
	f.handle("A_LONG")
	st = f.state()
	# Lot GPL1 : un parcours de mode est une boucle ; la trace en ligne étiquetée « grandprix » reste libre, hors de
	# la liste du Grand Prix (Démarrer grisé sur un parcours en ligne : vérifié plus haut par LeagueViewModel.ready)
	_check(st["screen"] == MenuModel.ROUTES and "demo-circuit" in _ids(st) and not "demo" in _ids(st)
		and not "vignes" in _ids(st), "Changer de parcours : liste du Grand Prix, boucles seulement (%s)" % str(_ids(st)))


static func _round_msg(index: int, mode: String, terrain: String, short: String) -> Dictionary:
	var msg := _msg()
	msg["season"]["week"] = index + 1
	msg["season"]["round"].merge({"index": index, "mode": mode, "terrain": terrain, "short": short, "title": short,
		"event": "elimination" if mode == "track" else null}, true)
	return msg


func _flow_with_routes():
	var f = MenuFlow.new()
	f.connect_done = true
	f.menu.set_modes(["ride", "erg", "grandprix", "race", "track"])
	f.menu.set_mode_routes({"track": "velodrome", "grandprix": "grandprix"})
	f.set_routes([{"id": "ligne", "name": "Col en ligne", "status": "ready", "length_m": 12000, "route_type": "open"},
		{"id": "boucle", "name": "Boucle des Prés", "status": "ready", "length_m": 4000, "route_type": "loop"},
		{"id": "piste", "name": "Vélodrome", "status": "ready", "length_m": 250, "route_type": "loop",
			"library": {"tags": ["velodrome"]}}])
	f.on_state({"session_state": "IDLE"})
	return f


## Lot CH4c : chaque manche part dans son mode (`start.mode`) sur un parcours qui va à son terrain.
func _test_other_modes() -> void:
	var cases := [[1, "survivor", "boucle", "Dernier survivant", "boucle"],
		[2, "grandprix", "grandprix", "Grand Prix", "boucle"],
		[3, "track", "piste", "Élimination", "piste"],
		[4, "race", "arrivee_cote", "Arrivée en côte", "ligne"]]
	for c in cases:
		var f = _flow_with_routes()
		f.on_league(_round_msg(c[0], c[1], c[2], c[3]))
		f.menu.focus_item("league")
		f.handle("A_LONG")
		var act: Dictionary = f.handle("A_LONG")
		var st: Dictionary = f.state()
		_check(act.get("list", [{}])[0] == {"action": "select_route", "route_id": c[4]} and st["screen"] == MenuModel.READY
			and _item(st, "start")["enabled"], "manche %d (%s) : parcours %s (%s)" % [c[0] + 1, c[1], c[4], str(act)])
		act = f.handle("A_LONG")
		_check(act == {"action": "start", "args": {"mode": c[1], "league": true}},
			"manche %d : Démarrer en mode %s (%s)" % [c[0] + 1, c[1], str(act)])
	var m = League.new()
	m.on_league(_round_msg(3, "track", "piste", "Élimination"))
	_check(not m.ready({"route_type": "loop"})["enabled"] and "vélodrome" in m.ready({"route_type": "loop"})["detail"],
		"élimination sur une boucle : grisée, « vélodrome » écrit")
	m.on_league(_round_msg(4, "race", "arrivee_cote", "Arrivée en côte"))
	_check(not m.ready({"route_type": "loop"})["enabled"] and "en ligne" in m.ready({"route_type": "loop"})["detail"],
		"arrivée en côte sur une boucle : grisée, « en ligne » écrit")
	m.on_league(_msg())
	_check(not m.ready({"route_type": "loop"}, "track")["enabled"], "course en tours au vélodrome : grisée")
	_check(League.RECORD_HINT in m.sheet(250.0)["lines"] and "Y puis A maintenu" in m.ready_text(),
		"fiche et Démarrer : la manche compte au bilan, geste écrit")


func _test_card() -> void:
	var c = DetailCard.new()
	var m = League.new()
	m.on_league(_msg())
	c.update_display(m.sheet(250.0))
	var t: String = c.text()
	_check(c.table_box.visible and c.table_box.get_child_count() == 12 and "9 Toi FTP 250 W 0 pts 0/8 (toi)" in t and "1 Fabien Lacroix 0 0 pts 0/8" in t,
		"carte : tableau des 12, ligne du cycliste écrite, équipe des rivaux écrite (lot MN1)")
	c.update_display({"title": "Autre"})
	_check(not c.table_box.visible, "carte sans tableau : rien")
	c.free()


func _test_summary() -> void:
	var lg := {"round": 1, "of_rounds": 8, "title": "Course en tours", "place": 3, "of": 12, "points": 16,
		"general_before": 9, "general_after": 3, "moved": "gagne 6 places", "easy": false,
		"rows": [{"place": 1, "name": "Fabien Lacroix", "points": 25.0, "me": false},
			{"place": 3, "name": "Toi", "points": 16.0, "me": true}]}
	var lines: Array = League.summary_lines({"league": lg})
	_check(lines[0]["value"] == "manche 1 sur 8" and lines[1]["value"] == "3e sur 12 · +16 points"
		and lines[2]["value"] == "3e, gagne 6 places" and lines[4]["label"] == "3 Toi", "bilan : manche, général, classement")
	var s = Summary.new()
	var ml: Array = s.mode_lines({"league": lg})
	_check(ml.size() >= 5 and ml[0]["label"] == "Ligue d'hiver", "bilan : lignes du mode")
	_check(League.summary_lines({}).is_empty(), "séance hors ligue : rien")


## Lot CH6 : palmarès des saisons closes (`history`), ligne « Palmarès » et fiche écrite au focus.
func _test_palmares() -> void:
	var m = League.new()
	m.on_league(_msg())
	_check(not "league_palmares" in m.items().map(func(it): return str(it["id"])), "sans saison close : pas de palmarès")
	var msg := _msg(false, true, "fin")
	msg["history"] = [
		{"number": 2, "start": "2027-01-18", "end": "2027-03-14", "closed": "fin", "place": 1, "of": 12, "points": 150.0,
			"winner": "Toi", "winner_points": 150.0, "winner_me": true, "trophy": "Trophée d'or"},
		{"number": 1, "start": "2026-11-23", "end": "2027-01-17", "closed": "fin", "place": 3, "of": 12, "points": 142.0,
			"winner": "Fabien Lacroix", "winner_points": 188.5, "winner_me": false, "trophy": "Trophée de bronze"}]
	m.on_league(msg)
	var ids: Array = m.items().map(func(it): return str(it["id"]))
	_check(ids == [League.NEW_ID, League.TABLE_ID, League.PALMARES_ID] and m.items()[2]["detail"] == "2 saisons closes",
		"saison close : « Commencer la saison » puis « Palmarès » (%s)" % str(ids))
	var sh: Dictionary = m.sheet(250.0, League.PALMARES_ID)
	_check(sh["title"] == "Palmarès" and sh["lines"].size() == 2
		and sh["lines"][1] == "Saison 1 (23 nov. 2026 – 17 janv. 2027) : 3e sur 12, 142 pts · Trophée de bronze · vainqueur Fabien Lacroix, 188,5 pts",
		"fiche : saison 1 écrite (%s)" % str(sh["lines"]))
	_check("tu as gagné la saison" in sh["lines"][0] and sh["lines"][0].begins_with("Saison 2 (18 janv. 2027"),
		"fiche : victoire écrite en mots")
	_check(m.sheet(250.0, League.NEW_ID).get("title", "") != "Palmarès", "autre ligne : fiche de la ligue")
	_check(m.sheet(250.0, League.NEW_ID).has("podium"), "saison close : le podium sur « Commencer la saison »")
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.on_league(msg)
	f.menu.focus_item("league")
	f.handle("A_LONG")
	f.menu.focus_item(League.PALMARES_ID)
	_check(str(f.card(f.state()).get("title", "")) == "Palmarès", "écran de la ligue : fiche du palmarès au focus")



## Lot CH4b (maquette CH0 04) : fin de saison, podium des trois premiers, trophée écrit, classement complet à côté.
static func _final(me_place: int, ran: int, wins := 0, trophy = null, closed := "fin") -> Dictionary:
	var msg := _msg(false, true, closed)
	var rows: Array = []
	var others: Array = []
	for r in _standings():
		if not bool(r["me"]):
			others.append(r)
	for i in range(12):
		var r: Dictionary = (others[i if i < me_place - 1 else i - 1] if i != me_place - 1 else
			_standings()[8]).duplicate()
		r["place"] = i + 1
		r["points"] = 150.0 - 8.0 * i
		r["ran"] = ran if r["me"] else 8
		r["wins"] = wins if r["me"] else 0
		rows.append(r)
	msg["season"]["standings"] = rows
	msg["season"]["week"] = 8
	msg["season"]["trophy"] = trophy
	msg["season"]["home_line"] = "Saison finie · %de" % me_place
	return msg


func _test_podium() -> void:
	var m = League.new()
	m.on_league(_final(3, 7, 1, {"id": "bronze", "label": "Trophée de bronze"}))
	_check(m.title() == "Ligue d'hiver · saison 1 terminée", "titre : saison terminée (%s)" % m.title())
	_check(m.items().map(func(it): return str(it["id"])) == [League.NEW_ID, League.TABLE_ID]
		and m.items()[1]["label"] == "Classement complet", "fin de saison : nouvelle saison, classement complet")
	var sh: Dictionary = m.sheet(250.0)
	_check(sh["title"] == "Trophée de bronze : 3e de la saison 1" and bool(sh["trophy"]),
		"podium : trophée écrit en titre (%s)" % sh["title"])
	_check(sh["name"] == "7 manches courues sur 8 · tes 6 meilleures comptent · le trophée rejoint ta Collection",
		"podium : manches courues et Collection (%s)" % sh["name"])
	var steps: Array = sh["podium"]
	_check(steps.size() == 3 and steps[0]["place"] == 1 and steps[0]["medal"] == "Or" and steps[0]["name"] == "Fabien Lacroix"
		and steps[0]["sub"] == "grimpeur · 150 pts" and steps[1]["medal"] == "Argent",
		"podium : 1er en or, nom et caractère écrits (%s)" % str(steps[0]))
	_check(steps[2]["name"] == "Toi" and steps[2]["me"] and steps[2]["medal"] == "Bronze" and steps[2]["sub"] == "134 pts · 1 victoire",
		"podium : « Toi » écrit sur ta marche, points et victoire (%s)" % str(steps[2]))
	var table: Dictionary = m.sheet(250.0, League.TABLE_ID)
	_check(table["table"].size() == 12 and str(table["title"]).begins_with("Classement final · 7 manches"),
		"classement complet : les 12 (%s)" % table["title"])
	# Hors podium, sans 6 manches : pas de trophée, raison écrite.
	m.on_league(_final(7, 4))
	sh = m.sheet(250.0)
	_check(sh["title"] == "Saison 1 terminée : 7e sur 12" and not bool(sh["trophy"])
		and "6 manches courues" in sh["lines"][0] and not "Toi" in sh["podium"].map(func(s): return s["name"]),
		"sans trophée : place écrite, raison (%s)" % sh["title"])
	# Hors podium, 8 manches : trophée de régularité.
	m.on_league(_final(5, 8, 0, {"id": "regularite", "label": "Trophée de régularité"}))
	_check(m.sheet(250.0)["title"] == "Trophée de régularité : 8 manches courues dans la saison 1",
		"régularité (%s)" % m.sheet(250.0)["title"])
	# Saison close après une longue pause.
	m.on_league(_final(4, 3, 0, null, "pause"))
	_check(m.title() == "Ligue d'hiver · saison 1 close" and m.sheet(250.0)["title"].begins_with("Saison 1 close après une longue pause")
		and "pause" in m.sheet(250.0)["lines"][0], "pause longue : close, sans trophée")
	# Carte de détail : marches 2, 1, 3 dans l'ordre, mots écrits, titre en or.
	var card = DetailCard.new()
	root.add_child(card)
	m.on_league(_final(1, 8, 3, {"id": "or", "label": "Trophée d'or"}))
	card.update_display(m.sheet(250.0))
	var txt: String = card.text()
	_check(txt.begins_with("Trophée d'or : 1er de la saison 1") and "1 Or Toi 150 pts · 3 victoires (toi)" in txt
		and "2 Argent Fabien Lacroix" in txt and "3 Bronze" in txt, "carte : podium écrit (%s)" % txt)
	_check(card.podium_box.visible and card.podium_box.get_child_count() == 2, "carte : coupe et marches")
	var row = card.podium_box.get_child(1)
	_check(row.get_child(0).get_child(0).text == "Fabien Lacroix" and row.get_child(1).get_child(0).text == "Toi",
		"carte : 2e à gauche, 1er au centre")
	card.update_display(m.sheet(250.0, League.TABLE_ID))
	_check(not card.podium_box.visible and card.table_box.visible, "carte : classement complet sans podium")
	card.queue_free()


## Classique de la ligue (lot CH5, maquette CH0 05) : date choisie parmi les samedis et dimanches, « Courir la
## classique » le jour venu (Course, `league` et `classic`), boucle ou parcours en ligne de 35 km, encart du bilan.
static func _classic_msg(day, from_day, open := false, done := false, place = null) -> Dictionary:
	var msg := _msg()
	msg["season"]["classic_day"] = day
	msg["season"]["classic"] = {"day": day, "from": from_day, "open": open, "done": done, "place": place,
		"points": (37.5 if place == 1 else null)}
	return msg


func _test_classic() -> void:
	var m = League.new()
	m.on_league(_classic_msg(null, "2026-11-28"))
	_check(_ids({"items": m.items()}) == [League.RUN_ID, League.CLASSIC_DATE_ID]
		and m.items()[1]["label"] == "Classique : date" and m.items()[1]["detail"] == "choisir la date",
		"classique pas datée : choisir la date")
	var days: Array = m.classic_days()
	_check(days.size() == 16 and days[0] == "2026-11-28" and days[1] == "2026-11-29" and days[-1] == "2027-01-17",
		"jours proposés : samedis et dimanches jusqu'à la fin (%s)" % str(days))
	_check(League.day_label("2026-12-12") == "samedi 12 déc." and League.day_label("2027-01-17") == "dimanche 17 janv.",
		"jour écrit (%s)" % League.day_label("2026-12-12"))
	m.on_league(_classic_msg("2026-12-12", "2026-11-28"))
	var it: Dictionary = m.items()[1]
	_check(it["label"] == "Classique : date" and it["detail"] == "samedi 12 déc.", "date choisie écrite")
	var di: Array = m.classic_date_items()
	_check(di.size() == 17 and di[-1]["id"] == League.CLASSIC_NO_DAY_ID
		and di.filter(func(x): return x["detail"] == "choisie").size() == 1, "écran des dates : choisie et « Sans date »")
	m.on_league(_classic_msg("2026-12-12", "2026-12-12", true))
	_check(m.items()[1]["id"] == League.CLASSIC_RUN_ID and m.items()[1]["label"] == "Courir la classique"
		and m.items()[1]["enabled"], "jour venu : courir la classique")
	m.classic_selected = true
	_check(m.ready({"route_type": "loop"})["enabled"] and m.round_mode() == "race", "classique : boucle acceptée")
	_check(not m.ready({"route_type": "open", "length_m": 12000})["enabled"]
		and "35 km" in m.ready({"route_type": "open", "length_m": 12000})["detail"], "classique : ligne courte refusée")
	_check(m.ready({"route_type": "open", "length_m": 42000})["enabled"], "classique : ligne de 42 km acceptée")
	m.classic_selected = false
	m.on_league(_classic_msg("2026-12-12", null, false, true, 1))
	_check(not m.items()[1]["enabled"] and m.items()[1]["label"] == "Classique courue"
		and m.items()[1]["detail"] == "1er · 37,5 pts", "classique courue (%s)" % m.items()[1]["detail"])
	# Parcours du menu : date choisie puis départ.
	var f = MenuFlow.new()
	f.connect_done = true
	f.on_state({"session_state": "IDLE"})
	f.set_routes([{"id": "ligne", "name": "Col en ligne", "status": "ready", "length_m": 12000, "route_type": "open"},
		{"id": "boucle", "name": "Boucle des Prés", "status": "ready", "length_m": 4000, "route_type": "loop"}])
	f.on_league(_classic_msg(null, "2026-11-28"))
	f.menu.focus_item("league")
	f.handle("A_LONG")
	f.menu.focus_item(League.CLASSIC_DATE_ID)
	var act: Dictionary = f.handle("A_LONG")
	var st: Dictionary = f.state()
	_check(act.is_empty() and st["screen"] == League.CLASSIC_SCREEN and _ids(st)[0] == "classic_day:2026-11-28",
		"écran des dates ouvert (%s)" % st["screen"])
	f.menu.focus_item("classic_day:2026-12-12")
	act = f.handle("A_LONG")
	_check(act == {"action": "league_classic", "day": "2026-12-12"} and f.state()["screen"] == League.SCREEN,
		"date choisie : league_classic, retour à la ligue (%s)" % act)
	f.on_league(_classic_msg("2026-12-12", "2026-12-12", true))
	f.menu.focus_item(League.CLASSIC_RUN_ID)
	act = f.handle("A_LONG")
	st = f.state()
	_check(st["screen"] == MenuModel.READY and _item(st, "start")["enabled"] and "1 h 30" in _item(st, "start")["detail"],
		"écran Prêt de la classique (%s)" % _item(st, "start")["detail"])
	act = f.handle("A_LONG")
	_check(act == {"action": "start", "args": {"mode": "race", "league": true, "classic": true}},
		"Démarrer : classique (%s)" % act)
	var lines: Array = League.summary_lines({"league": {"round": 3, "of_rounds": 8, "title": "Classique de la ligue",
		"classic": true, "classic_points": 37.5, "place": 1, "of": 12, "points": 25, "general_before": 4,
		"general_after": 2, "moved": "gagne 2 places", "easy": false, "rows": []}})
	_check(lines[0]["value"] == "classique de 1 h 30" and lines[1]["value"] == "1er sur 12 · +37,5 pts (barème × 1,5)",
		"bilan de la classique (%s)" % lines[1]["value"])


## Lot TI2 : `league_status` perdu pendant un gel de l'engine (banc des menus, écran de la ligue resté sur la
## saison d'avant la manche) : renvoyé toutes les 3 s, 3 fois au plus, puis l'écran dit que le core ne répond pas.
func _test_relance() -> void:
	var c = IpcClientScript.new()   # sans _ready : aucun port ouvert, envois sans effet
	var failed: Array = []
	c.list_failed.connect(func(n: String, _t: String) -> void: failed.append(n))
	var first: int = c.league_status()
	c._tick_league(2.9)
	_check(c._pending_league["cmd_ids"] == [first], "ligue : pas de relance avant 3 s")
	c._tick_league(0.2)
	_check(c._pending_league["cmd_ids"].size() == 2, "ligue : league_status renvoyé après 3 s sans réponse")
	for i in 3:
		c._tick_league(3.0)
	_check(failed == ["league"] and c._pending_league.is_empty(), "ligue : échec signalé après 3 relances")
	c.free()
	var f = MenuFlow.new()
	f.on_league(_msg())
	f.list_failed("league")
	_check(f.league.message.contains("sans réponse"), "ligue sans réponse : message de la ligue, pas la liste des parcours")
