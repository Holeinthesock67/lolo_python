extends RefCounted

## Ligue d'hiver au menu (série CH, lot CH4a, maquettes CH0 01 à 03 validées le 21 novembre 2026) : ligne de
## l'accueil, écran de la ligue (actions à gauche, classement général à droite), écran Prêt d'une manche et lignes
## du bilan. Ne décide rien : lit le message `league` du core (révision 1.30, réponse à `league_status` et
## `league_new`) et `summary.league`. Mots écrits avant la couleur : la ligne du cycliste est « Toi », encadrée.
## Pas de class_name : charger par preload("res://scripts/league_view_model.gd").

const SCREEN := "league"
## Choix de la date de la classique (lot CH5, maquette CH0 05) : samedis et dimanches de la saison.
const CLASSIC_SCREEN := "league_classic"
const SCREENS := [SCREEN, CLASSIC_SCREEN]
const CLASSIC_RUN_ID := "league_classic_run"
const CLASSIC_DATE_ID := "league_classic_date"
const CLASSIC_DAY_PREFIX := "classic_day:"   # élément de l'écran des dates : classic_day:AAAA-MM-JJ
const CLASSIC_NO_DAY_ID := "classic_day:none"
const CLASSIC_MIN_LINE_KM := 35   # classique sur un parcours en ligne (league.CLASSIC_MIN_LINE_M du core)
const DAYS := ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"]
const RUN_ID := "league_run"
const NEW_ID := "league_new"
const PALMARES_ID := "league_palmares"   # lot CH6 : saisons closes, fiche à droite au focus
## Écarts au cahier CH (lot CH8, maquette CH0 02, plan §3.1 et §3.5) : calendrier au focus, pause de la saison,
## manche de la semaine sur l'écran de la séance conseillée.
const CALENDAR_ID := "league_calendar"
const PAUSE_ID := "league_pause"
const COACH_RUN_ID := "coach_league"   # « Lancer la manche 3 : Grand Prix » de la séance conseillée
const PAUSE_MAX_WEEKS := 4   # league.PAUSE_MAX_WEEKS du core
## Noms courts des 8 manches (league.ROUNDS du core, comparés par core/tests/test_league_pause_calendar.py) : le
## message `league` n'a pas la place de les porter avec le palmarès.
const ROUND_SHORTS := ["Course en tours", "Dernier survivant", "Grand Prix", "Élimination", "Arrivée en côte", "Dernier survivant", "Grand Prix", "Finale"]
## Barème par place (league.POINTS du core, plan §3.2).
const POINTS := [25, 20, 16, 13, 11, 10, 9, 8, 7, 6, 5, 4]
const TABLE_ID := "league_table"   # lot CH4b : saison close, classement complet au focus (le podium sinon)
## Marches du podium (lot CH4b, maquette CH0 04) : mot écrit de chaque place, la couleur ne fait que l'accompagner.
const MEDALS := {1: "Or", 2: "Argent", 3: "Bronze"}
const MONTHS := ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
## Comment la manche s'enregistre (fin de séance commune RT2 : après l'arrivée on roule encore, « A maintenu =
## bilan ») : écrit sur la fiche de la ligue et sur la ligne « Démarrer ».
const RECORD_HINT := "La manche compte au bilan : après l'arrivée, Y puis A maintenu."
const STYLES := {"climber": "grimpeur", "rouleur": "rouleur", "sprinter": "sprinteur", "diesel": "diesel"}

## Saison du dernier message `league` (null : pas de saison) ; `loaded` : un message est arrivé (sinon, core sans
## ligue : la ligne de l'accueil n'apparaît pas).
var season = null
## Palmarès (`history` du message `league`, révision 1.40, lot CH6) : saisons closes, la plus récente d'abord.
var history: Array = []
var loaded := false
var message := ""
## Jour de la semaine (0 dimanche … 6 samedi, comme Time) ; -1 : celui du système (tests : jour imposé).
var weekday := -1
## Écran Prêt ouvert pour la classique (lot CH5) plutôt que pour la manche de la semaine.
var classic_selected := false


func on_league(msg: Dictionary) -> void:
	loaded = true
	season = msg.get("season") if msg.get("season") is Dictionary else null
	history = (msg.get("history") as Array).duplicate() if msg.get("history") is Array else []
	message = ""


## Détail de la ligne « Ligue d'hiver » de l'accueil (maquette 01).
func home_detail() -> String:
	if not loaded:
		return ""
	if season == null:
		return "8 semaines contre 11 rivaux"
	return str(season.get("home_line", ""))


func _round() -> Dictionary:
	return season.get("round", {}) if season is Dictionary and season.get("round") is Dictionary else {}


## Éléments de l'écran de la ligue : courir la manche de la semaine (grisée et expliquée sinon), ou commencer une
## saison quand il n'y en a pas (ou qu'elle est finie).
func items() -> Array:
	var out := _run_items()
	out.append_array(classic_items())
	out.append_array(season_items())
	if not history.is_empty():   # lot CH6 : palmarès dès qu'une saison est close
		out.append(_item(PALMARES_ID, "Palmarès", true,
			"%d saison%s close%s" % [history.size(), "s" if history.size() > 1 else "", "s" if history.size() > 1 else ""]))
	return out


func _run_items() -> Array:
	if season == null or season.get("closed") != null:
		var n := 1 if season == null else int(season.get("number", 0)) + 1
		var out := [_item(NEW_ID, "Commencer la saison %d" % n, true, "8 semaines, une manche par semaine")]
		if season != null:   # lot CH4b : le podium est la fiche par défaut, le classement complet à côté
			out.append(_item(TABLE_ID, "Classement complet", true, "12 coureurs"))
		return out
	var r := _round()
	var label := "Courir la manche %d : %s" % [int(r.get("index", 0)) + 1, str(r.get("short", ""))]
	var detail := ""
	if bool(season.get("paused", false)):
		label = "Manche %d" % (int(r.get("index", 0)) + 1)   # court : la ligne n'est pas coupée (capture ch8 du 4/12)
		detail = "saison en pause"
	elif bool(r.get("done", false)):   # libellé court : la ligne n'est pas coupée
		label = "Manche %d faite" % (int(r.get("index", 0)) + 1)
		detail = "prochaine lundi" if int(season.get("week", 1)) < int(season.get("weeks", 8)) else ""
	elif not bool(r.get("playable", false)):
		detail = "pas encore jouable dans cette version"
	return [_item(RUN_ID, label, bool(r.get("playable", false)), detail)]


static func _item(id: String, label: String, enabled := true, detail := "") -> Dictionary:
	return {"id": id, "label": label, "enabled": enabled, "detail": detail}


## Titre de l'écran : « Ligue d'hiver · saison 1 · semaine 3 sur 8 ».
func title() -> String:
	if season == null:
		return "Ligue d'hiver"
	match str(season.get("closed", "")):
		"fin":
			return "Ligue d'hiver · saison %d terminée" % int(season.get("number", 1))
		"pause":
			return "Ligue d'hiver · saison %d close" % int(season.get("number", 1))
	return "Ligue d'hiver · saison %d · semaine %d sur %d" % [int(season.get("number", 1)), int(season.get("week", 1)),
		int(season.get("weeks", 8))]


static func ordinal(place: int) -> String:
	return "1er" if place == 1 else "%de" % place


static func _points(v) -> String:
	var f := float(v)
	return ("%d" % int(round(f)) if is_equal_approx(f, round(f)) else ("%.1f" % f).replace(".", ",")) + " pts"


## Lignes du tableau du classement (detail_card.gd, clé `table`) : place, nom (« Toi » pour le cycliste),
## équipe écrite (lot MN1 ; caractère sans équipe), points, manches courues, couleur du maillot, ligne encadrée pour le
## cycliste.
static func table_rows(rows: Array, ftp_w: float, weeks := 8) -> Array:
	var out: Array = []
	for r in rows:
		if not (r is Dictionary):
			continue
		var me := bool(r.get("me", false))
		var style := ("FTP %d W" % int(round(ftp_w))) if me and ftp_w > 0.0 else ""
		if not me:   # lot MN1 (choix du propriétaire du 5/12) : l'équipe écrite à côté de sa pastille, jamais la couleur
			style = team_label(r)   # seule ; le caractère reste écrit sur le podium et en course
		out.append({"place": str(int(r.get("place", 0))), "name": "Toi" if me else str(r.get("name", "")),
			"style": style, "points": _points(r.get("points", 0)), "ran": "%d/%d" % [int(r.get("ran", 0)), weeks],
			"color": str(r.get("color", "")) if not me else "", "me": me})
	return out


## Équipe écrite d'un rival dans le classement (« Brume » pour « Équipe Brume », lot MN1) ; sans équipe (core plus
## ancien) : son caractère, comme avant.
static func team_label(r: Dictionary) -> String:
	var team := str(r.get("team", "")) if r.get("team") != null else ""
	if team != "":
		return team.trim_prefix("Équipe ").strip_edges()
	return str(STYLES.get(str(r.get("style", "")).to_lower(), str(r.get("style", "")))).to_lower()


## Fiche de droite de l'écran de la ligue (maquette 02) : classement général et lignes d'explication.
func sheet(ftp_w: float, focused := "") -> Dictionary:
	if focused == PALMARES_ID:
		return palmares_sheet()
	if focused == CALENDAR_ID and season is Dictionary:
		return calendar_sheet()
	if focused == PAUSE_ID and season is Dictionary:
		return pause_sheet()
	if season is Dictionary and season.get("closed") != null and focused != TABLE_ID:
		return podium_sheet()
	if season == null:
		return {"title": "Ligue d'hiver", "name": "Une saison de 8 semaines",
			"lines": ["Une manche par semaine, contre les mêmes 11 rivaux.",
				"Comptent : tes 6 meilleures manches sur 8.",
				"Fin de saison : podium et trophée."]}
	var done := 0
	for r in season.get("standings", []):
		if r is Dictionary and bool(r.get("me", false)):
			done = int(r.get("ran", 0))
	var r := _round()
	var lines: Array = []
	if season.get("closed") != null:   # lot CH4b : classement final
		lines.append("Classement final : tes 6 meilleures manches sur 8 comptent.")
		return {"title": "Classement final · %d manche%s courue%s par toi" % [done, "s" if done > 1 else "", "s" if done > 1 else ""],
			"name": str(season.get("home_line", "")),
			"table": table_rows(season.get("standings", []), ftp_w, int(season.get("weeks", 8))), "lines": lines}
	lines.append("Manche %d : %s, environ 27 min de course." % [int(r.get("index", 0)) + 1, str(r.get("title", ""))])
	if bool(r.get("open", false)):
		lines.append(_deadline())
	lines.append(RECORD_HINT)
	lines.append("Comptent : tes 6 meilleures manches sur 8.")
	lines.append(classic_sheet_line())
	return {"title": "Classement général · %d manche%s courue%s par toi" % [done, "s" if done > 1 else "", "s" if done > 1 else ""],
		"name": str(season.get("home_line", "")),
		"table": table_rows(season.get("standings", []), ftp_w, int(season.get("weeks", 8))), "lines": lines}


## Fiche de fin de saison (lot CH4b, maquette CH0 04) : trophée écrit en titre, podium des trois premiers
## (clé `podium` de detail_card.gd, marches 2, 1, 3 ; « Toi » écrit sur la tienne), et ce qui l'explique.
func podium_sheet() -> Dictionary:
	var n := int(season.get("number", 1))
	var weeks := int(season.get("weeks", 8))
	var me := {}
	var steps: Array = []
	for r in season.get("standings", []):
		if not (r is Dictionary):
			continue
		if bool(r.get("me", false)):
			me = r
		if int(r.get("place", 0)) in MEDALS:
			steps.append(podium_step(r))
	var place := int(me.get("place", 0))
	var ran := int(me.get("ran", 0))
	var trophy = season.get("trophy")
	var title := ""
	if trophy is Dictionary:
		var label := str(trophy.get("label", ""))
		title = ("%s : %s de la saison %d" % [label, ordinal(place), n]) if place in MEDALS \
			else "%s : %d manches courues dans la saison %d" % [label, ran, n]
	elif str(season.get("closed", "")) == "pause":
		title = "Saison %d close après une longue pause : %s sur %d" % [n, ordinal(place), int(season.get("standings", []).size())]
	else:
		title = "Saison %d terminée : %s sur %d" % [n, ordinal(place), int(season.get("standings", []).size())]
	var sub := "%d manche%s courue%s sur %d · tes 6 meilleures comptent" % [ran, "s" if ran > 1 else "",
		"s" if ran > 1 else "", weeks]
	var lines: Array = []
	if trophy is Dictionary:
		sub += " · le trophée rejoint ta Collection"
	elif str(season.get("closed", "")) == "pause":
		lines.append("Pas de trophée : la saison s'est arrêtée après plus de 4 semaines de pause.")
	else:
		lines.append("Pas de trophée : il faut le podium, ou 6 manches courues pour le trophée de régularité.")
	lines.append("Saison %d : les mêmes rivaux, sauf 3 nouveaux venus." % (n + 1))
	return {"title": title, "name": sub, "podium": steps, "lines": lines, "trophy": trophy is Dictionary}


## Marche du podium : place, mot écrit (« Or »…), nom (« Toi » pour le cycliste), caractère et points ;
## pour le cycliste, ses points et ses victoires.
static func podium_step(r: Dictionary) -> Dictionary:
	var me := bool(r.get("me", false))
	var place := int(r.get("place", 0))
	var wins := int(r.get("wins", 0))
	var sub := ""
	if me:
		sub = _points(r.get("points", 0)) + (" · %d victoire%s" % [wins, "s" if wins > 1 else ""] if wins > 0 else "")
	else:
		var style := str(STYLES.get(str(r.get("style", "")).to_lower(), str(r.get("style", "")))).to_lower()
		sub = (style + " · " if style != "" else "") + _points(r.get("points", 0))
	return {"place": place, "medal": str(MEDALS.get(place, "")), "name": "Toi" if me else str(r.get("name", "")),
		"sub": sub, "me": me}


## Fiche du palmarès (lot CH6) : une ligne écrite par saison close, la plus récente d'abord.
func palmares_sheet() -> Dictionary:
	var lines: Array = []
	for h in history:
		if h is Dictionary:
			lines.append(palmares_line(h))
	return {"title": "Palmarès", "name": "Tes saisons de la ligue d'hiver", "lines": lines}


## Ligne d'une saison : « Saison 1 (23 nov. – 17 janv.) : 3e sur 12, 142 pts · Trophée de bronze · vainqueur
## Alain Asphalte, 188 pts » ; « tu as gagné la saison » quand le vainqueur est le cycliste.
static func palmares_line(h: Dictionary) -> String:
	var parts: Array = ["%s sur %d, %s" % [ordinal(int(h.get("place", 0))), int(h.get("of", 12)), _points(h.get("points", 0))]]
	if h.get("trophy") != null:
		parts.append(str(h["trophy"]))
	if bool(h.get("winner_me", false)):
		parts.append("tu as gagné la saison")
	else:
		parts.append("vainqueur %s, %s" % [str(h.get("winner", "")), _points(h.get("winner_points", 0))])
	if str(h.get("closed", "")) == "pause":
		parts.append("close après une longue pause")
	return "Saison %d (%s – %s) : %s" % [int(h.get("number", 0)), _short_date(str(h.get("start", ""))),
		_short_date(str(h.get("end", ""))), " · ".join(parts)]


static func _short_date(iso: String) -> String:
	var p := iso.split("-")
	if p.size() != 3:
		return iso
	return "%d %s %s" % [int(p[2]), MONTHS[clampi(int(p[1]) - 1, 0, 11)], p[0]]


## Mode de course de la manche de la semaine (`start.mode`, lot CH4c) : race, survivor, grandprix ou track ;
## la classique se court en Course (lot CH5).
func round_mode() -> String:
	return "race" if classic_selected else str(_round().get("mode", "race"))


## Terrain voulu par la manche (`round.terrain` du core) : boucle, arrivee_cote, grandprix ou piste.
func terrain() -> String:
	return str(_round().get("terrain", "boucle"))


## Raison écrite pour laquelle `route` ne convient pas au terrain de la manche ("" : il convient) ; `rmode` : mode du
## parcours ("track" pour un vélodrome, "" libre).
func route_problem(route: Dictionary, rmode := "") -> String:
	var loop := str(route.get("route_type", "")) == "loop"
	if classic_selected:
		return classic_route_problem(route, rmode)
	match terrain():
		"piste":
			return "" if rmode == "track" else "choisis le vélodrome (« Changer de parcours »)"
		"arrivee_cote":
			if rmode == "track" or loop:
				return "choisis un parcours en ligne (« Changer de parcours »)"
		"grandprix":
			if rmode == "track":
				return "choisis un parcours sur route (« Changer de parcours »)"
		_:
			if rmode == "track" or not loop:
				return "choisis une boucle (« Changer de parcours »)"
	return ""


## Ligne « Démarrer » de l'écran Prêt d'une manche sur `route` (entrée de la liste des parcours, `rmode` : son mode) :
## {enabled, detail} ; grisée et expliquée sur un parcours qui ne va pas au terrain, une manche courue ou pas jouable.
func ready(route: Dictionary, rmode := "") -> Dictionary:
	if classic_selected:
		return classic_ready(route, rmode)
	var r := _round()
	if season == null or r.is_empty():
		return {"enabled": false, "detail": "pas de saison en cours"}
	if bool(r.get("done", false)):
		return {"enabled": false, "detail": "manche déjà courue cette semaine"}
	if not bool(r.get("playable", false)):
		return {"enabled": false, "detail": "pas encore jouable dans cette version"}
	var why := route_problem(route, rmode)
	if why != "":
		return {"enabled": false, "detail": why}
	return {"enabled": true, "detail": ready_text()}


## Échéance de la manche ouverte : « À courir avant dimanche soir » et, en fin de semaine (saison commencée un
## samedi, par exemple), les jours qui restent écrits.
func _deadline() -> String:
	var wd := weekday if weekday >= 0 else int(Time.get_date_dict_from_system()["weekday"])
	var left := 1 if wd == 0 else 8 - wd   # jours restants, aujourd'hui compris (dimanche : 1)
	if left > 3:
		return "À courir avant dimanche soir."
	return "À courir avant dimanche soir : %s." % ("dernier jour" if left == 1 else "encore %d jours" % left)


## Boucle où courir la manche (`routes` : liste des parcours du core, `current` : parcours choisi,
## `mode_of` : mode d'un parcours, "" libre) : `current` si c'est une boucle, sinon la première boucle libre, sinon
## le premier circuit du Grand Prix (les parcours libres de départ sont en ligne) ; "" : aucune.
static func pick_loop(routes: Array, current: String, mode_of: Callable) -> String:
	if is_loop(routes, current):
		return current
	for m in ["", "grandprix"]:
		for r in routes:
			var id := str(r.get("id", "")) if r is Dictionary else ""
			if id != "" and str(mode_of.call(id)) == m and is_loop(routes, id):
				return id
	return ""


## Parcours où courir la manche selon son terrain (lot CH4c) : `current` s'il convient, sinon le premier qui
## convient, parcours libres d'abord, puis ceux du Grand Prix, puis les vélodromes (Grand Prix : boucles d'abord) ;
## "" : aucun.
func pick_route(routes: Array, current: String, mode_of: Callable) -> String:
	if _fits(routes, current, mode_of):
		return current
	# Grand Prix et classique : une boucle d'abord (tours de la ligue), un parcours en ligne sinon.
	for loop_only in ([true, false] if terrain() == "grandprix" or classic_selected else [false]):
		for m in ["", "grandprix", "track"]:
			for r in routes:
				var id := str(r.get("id", "")) if r is Dictionary else ""
				if id != "" and str(mode_of.call(id)) == m and _fits(routes, id, mode_of) \
						and (not loop_only or str(r.get("route_type", "")) == "loop"):
					return id
	return ""


func _fits(routes: Array, id: String, mode_of: Callable) -> bool:
	for r in routes:
		if r is Dictionary and str(r.get("id", "")) == id and id != "":
			return str(r.get("status", "ready")) == "ready" and route_problem(r, str(mode_of.call(id))) == ""
	return false


static func is_loop(routes: Array, id: String) -> bool:
	for r in routes:
		if r is Dictionary and str(r.get("id", "")) == id:
			return str(r.get("route_type", "")) == "loop" and str(r.get("status", "ready")) == "ready"
	return false


## Texte de la ligne « Démarrer » de l'écran Prêt d'une manche.
func ready_text() -> String:
	var r := _round()
	return "manche %d sur %d · environ 27 min · %s · comptée au bilan (Y puis A maintenu)" % [int(r.get("index", 0)) + 1,
		int(season.get("weeks", 8)) if season is Dictionary else 8, str(r.get("title", ""))]


## Lignes du bilan d'une manche (`summary.league`, maquette 03) : place et points, général et mouvement écrit,
## puis les lignes du classement autour du cycliste (« Toi » écrit) ; [] sans manche.
static func summary_lines(summary: Dictionary) -> Array:
	var lg = summary.get("league")
	if not (lg is Dictionary):
		return []
	var out: Array = []
	if bool(lg.get("classic", false)):   # lot CH5 : points du barème × 1,5, comptés en plus des 6 meilleures
		out.append({"label": "Ligue d'hiver", "value": "classique de 1 h 30", "unit": ""})
		out.append({"label": "Classique", "value": "%s sur %d · +%s (barème × 1,5)" % [ordinal(int(lg.get("place", 0))),
			int(lg.get("of", 12)), _points(lg.get("classic_points", lg.get("points", 0)))], "unit": ""})
	else:
		out.append({"label": "Ligue d'hiver", "value": "manche %d sur %d" % [int(lg.get("round", 1)), int(lg.get("of_rounds", 8))], "unit": ""})
		out.append({"label": "Manche", "value": "%s sur %d · +%d points" % [ordinal(int(lg.get("place", 0))),
			int(lg.get("of", 12)), int(lg.get("points", 0))], "unit": ""})
	out.append({"label": "Général", "value": "%s, %s" % [ordinal(int(lg.get("general_after", 0))), str(lg.get("moved", ""))], "unit": ""})
	if bool(lg.get("easy", false)):
		out.append({"label": "Intensité", "value": "facile (noté au classement)", "unit": ""})
	for row in lg.get("rows", []):
		if row is Dictionary:
			var me := bool(row.get("me", false))
			out.append({"label": "%s %s" % [str(int(row.get("place", 0))), "Toi" if me else str(row.get("name", ""))],
				"value": _points(row.get("points", 0)), "unit": ""})
	return out


# --- Classique (lot CH5, maquette CH0 05) -----------------------------------------------------------------------

## Objet `season.classic` du core (lot CH5) ; {} : core plus ancien ou pas de saison.
func _classic() -> Dictionary:
	return season.get("classic", {}) if season is Dictionary and season.get("classic") is Dictionary else {}


## Éléments de la classique sur l'écran de la ligue : « Courir la classique » le jour venu, « Classique : date »
## (choisir ou changer, date écrite à droite) avant, « Classique courue » après ; rien sans saison en cours.
func classic_items() -> Array:
	var c := _classic()
	if c.is_empty() or season.get("closed") != null:
		return []
	if bool(c.get("done", false)):
		var d := ("%s · %s" % [ordinal(int(c["place"])), _points(c.get("points", 0))]) if c.get("place") != null \
			else "courue par les rivaux"
		return [_item(CLASSIC_RUN_ID, "Classique courue", false, d)]
	var out: Array = []
	if bool(c.get("open", false)):
		out.append(_item(CLASSIC_RUN_ID, "Courir la classique", true, "1 h 30 · points × 1,5 · une seule fois"))
	if c.get("from") != null:
		# libellé court (la colonne de gauche coupe au-delà de ~20 caractères avec le détail) : capture ch5 du 4/12
		var detail := "choisir la date" if c.get("day") == null else day_label(str(c["day"]))
		out.append(_item(CLASSIC_DATE_ID, "Classique : date", true, detail))
	elif not bool(c.get("open", false)) and c.get("day") != null:
		out.append(_item(CLASSIC_DATE_ID, "Classique : date", false, day_label(str(c["day"]))))
	return out


## Ligne de la fiche de la ligue sur la classique.
func classic_sheet_line() -> String:
	var c := _classic()
	if c.is_empty():   # core d'avant CH5 : date seule
		return "Classique : pas encore datée." if season.get("classic_day") == null \
			else "Classique : le %s." % str(season["classic_day"])
	if bool(c.get("done", false)):
		return "Classique courue." if c.get("place") != null else "Classique courue par les rivaux seulement."
	if bool(c.get("open", false)):
		return "Classique ouverte : 1 h 30, points × 1,5 en plus des 6 meilleures manches."
	if c.get("day") == null:
		return "Classique (1 h 30, points × 1,5) : pas encore datée, facultative."
	return "Classique (1 h 30, points × 1,5) : le %s" % day_label(str(c["day"]))   # « déc. » finit la phrase


## « samedi 12 déc. » d'une date AAAA-MM-JJ.
static func day_label(iso: String) -> String:
	var p := iso.split("-")
	if p.size() != 3:
		return iso
	var wd := int(Time.get_datetime_dict_from_unix_time(Time.get_unix_time_from_datetime_string(iso + "T12:00:00"))["weekday"])
	return "%s %d %s" % [DAYS[wd], int(p[2]), MONTHS[clampi(int(p[1]) - 1, 0, 11)]]


## Jours proposés pour la classique : samedis et dimanches de `classic.from` à la fin de la saison (`end`).
func classic_days() -> Array:
	var c := _classic()
	var out: Array = []
	if c.get("from") == null or not (season is Dictionary):
		return out
	var t := Time.get_unix_time_from_datetime_string(str(c["from"]) + "T12:00:00")
	var stop := Time.get_unix_time_from_datetime_string(str(season.get("end", "")) + "T12:00:00")
	while t <= stop and out.size() < 32:
		var d := Time.get_datetime_dict_from_unix_time(t)
		if int(d["weekday"]) in [0, 6]:
			out.append(Time.get_date_string_from_unix_time(t))
		t += 86400
	return out


## Éléments de l'écran des dates : un par jour proposé (« choisie » sur la date en cours), puis « Sans date ».
func classic_date_items() -> Array:
	var c := _classic()
	var out: Array = []
	for iso in classic_days():
		out.append(_item(CLASSIC_DAY_PREFIX + str(iso), day_label(str(iso)), true,
			"choisie" if str(c.get("day", "")) == str(iso) else ""))
	if c.get("day") != null:
		out.append(_item(CLASSIC_NO_DAY_ID, "Sans date", true, "la classique reste facultative"))
	return out


## Titre de l'écran des dates.
static func classic_date_title() -> String:
	return "Classique : choisir la date (1 h 30, samedi ou dimanche)"


## Date demandée par un élément de l'écran des dates : "AAAA-MM-JJ", null pour « Sans date », "" sinon.
static func classic_day_of(id: String):
	if id == CLASSIC_NO_DAY_ID:
		return null
	return id.substr(CLASSIC_DAY_PREFIX.length()) if id.begins_with(CLASSIC_DAY_PREFIX) else ""


## Parcours de la classique : une boucle (tours pour environ 1 h 30) ou un parcours en ligne d'au moins 35 km, sur
## route ("" : il convient).
static func classic_route_problem(route: Dictionary, rmode := "") -> String:
	if rmode == "track":
		return "choisis un parcours sur route (« Changer de parcours »)"
	if str(route.get("route_type", "")) == "loop":
		return ""
	var length = route.get("length_m", null)
	if (length is float or length is int) and float(length) >= CLASSIC_MIN_LINE_KM * 1000.0:
		return ""
	return "choisis une boucle ou un parcours en ligne d'au moins %d km" % CLASSIC_MIN_LINE_KM


## Ligne « Démarrer » de l'écran Prêt de la classique.
func classic_ready(route: Dictionary, rmode := "") -> Dictionary:
	if not bool(_classic().get("open", false)):
		return {"enabled": false, "detail": "classique pas ouverte aujourd'hui"}
	var why := classic_route_problem(route, rmode)
	if why != "":
		return {"enabled": false, "detail": why}
	return {"enabled": true, "detail": "classique · environ 1 h 30 · points × 1,5 · comptée au bilan (Y puis A maintenu)"}


# --- Calendrier, pause et séance conseillée (lot CH8, écarts au cahier CH) --------------------------------------

func _active() -> bool:
	return season is Dictionary and season.get("closed") == null


## « Calendrier » (maquette CH0 02) et « Mettre la saison en pause » ou « Reprendre la saison » (plan §3.1) ;
## rien sans saison en cours.
func season_items() -> Array:
	if not _active():
		return []
	var out: Array = []
	if season.get("calendar") is Array:   # core d'avant CH8 : pas de calendrier
		out.append(_item(CALENDAR_ID, "Calendrier", true, "8 manches"))
	if season.has("paused_weeks"):   # core d'avant CH8 : pas de commande de pause
		var weeks := int(season.get("paused_weeks", 0))
		if bool(season.get("paused", false)):
			out.append(_item(PAUSE_ID, "Reprendre la saison", true, "%d sem. gelée%s sur %d" % [weeks, "s" if weeks > 1 else "", PAUSE_MAX_WEEKS]))
		else:
			out.append(_item(PAUSE_ID, "Mettre la saison en pause", true))   # libellé du cahier ; détail sur la fiche
	return out


## Action de l'élément de pause : {"action": "league_pause", "paused": vrai pour mettre en pause} ; {} sans saison.
func pause_action() -> Dictionary:
	if not _active() or not season.has("paused_weeks"):
		return {}
	var pause := not bool(season.get("paused", false))
	message = "Mise en pause de la saison…" if pause else "Reprise de la saison…"
	return {"action": "league_pause", "paused": pause}


## Fiche de l'élément de pause : ce que fait la pause, en mots.
func pause_sheet() -> Dictionary:
	var weeks := int(season.get("paused_weeks", 0))
	if bool(season.get("paused", false)):
		return {"title": "Saison en pause", "name": "Reprendre la saison", "lines": [
			"Le calendrier est gelé : chaque lundi passé en pause décale les manches d'une semaine.",
			"Semaines gelées : %d sur %d au plus." % [weeks, PAUSE_MAX_WEEKS],
			"Au-delà de %d semaines, la saison est close au classement du moment, sans trophée." % PAUSE_MAX_WEEKS,
			"À la reprise, la manche de la semaine se court comme d'habitude."]}
	return {"title": "Mettre la saison en pause", "name": "Pour un arrêt long (maladie, voyage)", "lines": [
		"Le calendrier gèle : pas de manche à courir, les rivaux ne courent pas non plus.",
		"Chaque lundi passé en pause décale les manches d'une semaine.",
		"%d semaines gelées au plus dans la saison (déjà %d) ; au-delà, saison close sans trophée." % [PAUSE_MAX_WEEKS, weeks],
		"Reprendre la même semaine ne change rien au calendrier."]}


## Lundi de la manche `i` (0 à 7) : `start` + (i + `paused_weeks`) semaines, comme `Season.round_day` du core.
func round_day(i: int) -> String:
	var t := Time.get_unix_time_from_datetime_string(str(season.get("start", "")) + "T12:00:00")
	return Time.get_date_string_from_unix_time(t + (i + int(season.get("paused_weeks", 0))) * 7 * 86400)


## « 23 nov. » d'une date AAAA-MM-JJ.
static func day_month(iso: String) -> String:
	var p := iso.split("-")
	if p.size() != 3:
		return iso
	return "%d %s" % [int(p[2]), MONTHS[clampi(int(p[1]) - 1, 0, 11)]]


## Ligne du calendrier de la manche `i` : « Semaine 1 (23 nov.) · Course en tours : 1er, 25 pts ».
func calendar_line(i: int) -> String:
	var cal: Array = season.get("calendar", [])
	var mark = cal[i] if i < cal.size() else null
	var head := "Semaine %d (%s) · %s" % [i + 1, day_month(round_day(i)), ROUND_SHORTS[i] if i < ROUND_SHORTS.size() else ""]
	var what := "à venir"
	if mark is float or mark is int:
		var place := int(mark)
		what = "%s, %d pts" % [ordinal(place), POINTS[place - 1] if place >= 1 and place <= POINTS.size() else 0]
	elif str(mark) == "s":
		what = "non courue, 0 pt (rivaux simulés)"
	elif str(mark) == "n":
		what = "neutralisée"
	elif i == int(season.get("week", 1)) - 1:
		what = "en pause" if bool(season.get("paused", false)) else "cette semaine"
	elif i < int(season.get("week", 1)) - 1:
		what = "non courue"
	return "%s : %s" % [head, what]


## Fiche « Calendrier » : les 8 manches avec leur semaine, leur date et le résultat écrit, puis la classique.
func calendar_sheet() -> Dictionary:
	var lines: Array = []
	for i in range(int(season.get("weeks", 8))):
		lines.append(calendar_line(i))
	lines.append(classic_sheet_line())
	if bool(season.get("paused", false)):
		lines.append("Saison en pause : les dates glissent d'une semaine à chaque lundi passé en pause.")
	return {"title": "Calendrier · saison %d" % int(season.get("number", 1)),
		"name": "Une manche par semaine", "lines": lines}


## Manche de la semaine à courir (pas faite, jouable, saison ni close ni en pause) : séance de jeu possible de la
## séance conseillée (plan §3.5).
func round_to_run() -> bool:
	if not _active() or bool(season.get("paused", false)):
		return false
	var r := _round()
	return bool(r.get("open", false)) and bool(r.get("playable", false)) and not bool(r.get("done", false))


## Élément « Lancer la manche 3 : Grand Prix » de la séance conseillée ; {} sans manche à courir.
func coach_item() -> Dictionary:
	if not round_to_run():
		return {}
	var r := _round()
	# libellé court, mode en détail : la colonne de gauche coupe au-delà de ~20 caractères (capture ch8 du 4/12)
	return _item(COACH_RUN_ID, "Lancer la manche %d" % (int(r.get("index", 0)) + 1), true, str(r.get("short", "")))


## Détail de « Prochaine course » du conseil quand aucune course n'est annoncée : la manche de la semaine.
func race_detail() -> String:
	if not round_to_run():
		return ""
	return "ligue, manche %d" % (int(_round().get("index", 0)) + 1)


## Éléments de la séance conseillée complétés (plan §3.5) : « Lancer la manche » après « Lancer la course » (ou
## après le premier élément), et « Prochaine course » qui nomme la manche quand rien n'est annoncé.
static func merge_coach(items: Array, run_item: Dictionary, detail: String) -> Array:
	var out: Array = []
	var placed := run_item.is_empty()
	for it in items:
		var e: Dictionary = it.duplicate() if it is Dictionary else {}
		if str(e.get("id", "")) == "coach_race_date" and detail != "" and str(e.get("detail", "")) == "aucune":
			e["detail"] = detail
		out.append(e)
		if not placed and str(e.get("id", "")) in ["coach_race", "rest"]:
			out.append(run_item)
			placed = true
	if not placed:
		out.insert(mini(1, out.size()), run_item)
	return out


## Fiche de « Lancer la manche » au conseil : celle de la manche.
func coach_sheet(ftp_w: float) -> Dictionary:
	var sh := sheet(ftp_w)
	var r := _round()
	sh["title"] = "Ligue d'hiver · manche de la semaine"
	sh["name"] = "Manche %d : %s" % [int(r.get("index", 0)) + 1, str(r.get("short", ""))]
	return sh

