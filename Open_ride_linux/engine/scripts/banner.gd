extends Label

## Bandeau en haut de l'écran : plusieurs messages peuvent être actifs, chacun sous une clé
## (core_lost, shutdown, error, route, command…), avec ou sans durée. Caché quand aucun n'est actif.
## Rouge tant qu'une alerte est active, sinon sombre et transparent comme les panneaux du HUD (clés de
## INFO_KEYS : rappel des boutons, appui ambigu, consigne, niveau gagné (fin d'entraînement : feedback_model.gd, lot RT1) ;
## 28/10, le rouge était agressif).
## Pas de class_name (script attaché dans main.tscn).

const UiTheme := preload("res://scripts/ui_theme.gd")
const INFO_KEYS := ["controls", "press", "cue", "level_up", "bot_move"]   # bot_move : lot BA1

signal changed(text: String)

## clé -> {text, until_us} ; until_us = 0 pour un message sans échéance.
var _messages: Dictionary = {}
var _order: Array[String] = []
var _warming := false   # lot PM3 : doublure réduite montrée pendant l'attente du départ


func _ready() -> void:
	visible = false


## Affiche (ou remplace) le message de la clé ; duration_s ≤ 0 : jusqu'à clear_message().
func show_message(key: String, msg: String, duration_s: float = 0.0) -> void:
	var until := 0
	if duration_s > 0.0:
		until = Time.get_ticks_usec() + int(duration_s * 1e6)
	if not _messages.has(key):
		_order.append(key)
	_messages[key] = {"text": msg, "until_us": until}
	_refresh()


func clear_message(key: String) -> void:
	if _messages.erase(key):
		_order.erase(key)
		_refresh()


func has_message(key: String) -> bool:
	return _messages.has(key)


## Vrai si le message de la clé a dépassé son échéance (ou n'existe pas).
func is_expired(key: String) -> bool:
	if not _messages.has(key):
		return true
	var until: int = _messages[key]["until_us"]
	return until > 0 and Time.get_ticks_usec() >= until


func _process(_delta: float) -> void:
	var now := Time.get_ticks_usec()
	var expired: Array[String] = []
	for key in _order:
		var until: int = _messages[key]["until_us"]
		if until > 0 and now >= until and not _messages[key].get("sticky", false):
			expired.append(key)
	for key in expired:
		clear_message(key)


## Garde le message après son échéance tant que sticky est vrai (erreur toujours d'actualité).
func set_sticky(key: String, sticky: bool) -> void:
	if _messages.has(key):
		_messages[key]["sticky"] = sticky


func _refresh() -> void:
	if _warming:   # un vrai message remplace la doublure
		_warming = false
		scale = Vector2.ONE
	var lines: Array[String] = []
	for key in _order:
		lines.append(_messages[key]["text"])
	text = "\n".join(lines)
	visible = not lines.is_empty()
	add_theme_stylebox_override("normal", _style(is_alert()))
	changed.emit(text)


func _style(alert: bool) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.content_margin_left = 16.0
	s.content_margin_right = 16.0
	s.content_margin_top = 8.0
	s.content_margin_bottom = 8.0
	s.set_corner_radius_all(8)
	s.bg_color = UiTheme.BANNER_ALERT if alert else UiTheme.PANEL_BG
	if not alert:
		s.border_color = UiTheme.BANNER_INFO_BORDER
		s.set_border_width_all(1)
	return s


## Doublure du départ (lot PM3) : bandeau d'information réduit à `scale_to` tant que `on`, sans message ni signal
## `changed` (journal des bancs inchangé) ; rien si un vrai message est affiché. `on` faux : doublure retirée.
func warm(on: bool, scale_to: float) -> void:
	if on:
		if not _messages.is_empty() or _warming:
			return
		_warming = true
		text = "Préparation"
		add_theme_stylebox_override("normal", _style(false))
		scale = Vector2.ONE * scale_to
		visible = true
	elif _warming:
		_warming = false
		scale = Vector2.ONE
		text = ""
		visible = false


## Vrai pendant la doublure du départ (tests).
func is_warming() -> bool:
	return _warming


## Alerte affichée (bandeau rouge) : au moins un message hors INFO_KEYS (tests).
func is_alert() -> bool:
	return _order.any(func(k): return not k in INFO_KEYS)


## Place le bandeau à droite du HUD (rectangle `hud` à l'écran) s'il y reste au moins MIN_WIDTH pixels,
## sinon sous le HUD sur toute la largeur. Renvoie {left, top} pour offset_left et offset_top
## (ancres : haut, toute la largeur ; offset_right reste à −MARGIN).
const MARGIN := 20.0
const MIN_WIDTH := 360.0


static func layout_for(hud: Rect2, viewport_width: float) -> Dictionary:
	var left := hud.end.x + MARGIN
	if viewport_width - MARGIN - left >= MIN_WIDTH:
		return {"left": left, "top": MARGIN}
	return {"left": MARGIN, "top": hud.end.y + MARGIN / 2.0}


func place_beside(hud: Rect2) -> void:
	var pos := layout_for(hud, get_viewport_rect().size.x)
	offset_left = pos["left"]
	offset_top = pos["top"]
