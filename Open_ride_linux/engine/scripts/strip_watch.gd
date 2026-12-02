extends RefCounted

## Sonde du clignotement de la bande de course (lot BG1, essais des 29 novembre et 2 décembre en mode Course :
## « quand le bandeau attaque apparaît, le tableau des écarts en bas à gauche clignote, ainsi que les bots » ;
## l'encart alterne entre la liste complète et « Toi » seul). Les journaux du 2 décembre montrent des trames
## complètes (aucune allégée, aucune perdue) : la cause est dans l'engine. Cette sonde écrit une ligne
## « [bande] » quand la bande perd des lignes ou disparaît en pleine course, avec ce que la trame portait, pour
## nommer la cause au prochain essai. Au plus une ligne par MIN_GAP_S. Pas de class_name :
## preload("res://scripts/strip_watch.gd").

const MIN_GAP_S := 1.0

var _rows := -1          # lignes de la bande à l'image d'avant (-1 : pas encore vue)
var _last_s := -INF      # instant de la dernière ligne écrite
var lines_written := 0


## Une trame de course. `view` : vue rendue par gp_hud_model.view ; `state` : trame reçue ; `banner_keys` : clés
## du bandeau actives. Rend la ligne à écrire, "" sinon.
func on_frame(view: Dictionary, state: Dictionary, banner_keys: Array, now_s: float) -> String:
	var shown := bool(view.get("visible", false))
	var rows: int = (view.get("strip", []) as Array).size() if shown and view.get("strip") is Array else 0
	var before := _rows
	_rows = rows
	if before < 0 or rows >= before or before <= 1:
		return ""
	if now_s - _last_s < MIN_GAP_S:
		return ""
	_last_s = now_s
	lines_written += 1
	var bots = state.get("bots", null)
	var bots_text := "absent" if not state.has("bots") else (str((bots as Array).size()) if bots is Array else "null")
	return "[bande] %d -> %d lignes : seq %d, session %s, bots %s, gp %s, bot_ahead %s, bandeau %s" % [
		before, rows, int(state.get("seq", -1)), str(state.get("session_state", "?")), bots_text,
		"oui" if state.get("gp") is Dictionary else "non", "oui" if state.has("bot_ahead") else "non",
		",".join(PackedStringArray(banner_keys)) if not banner_keys.is_empty() else "vide"]
