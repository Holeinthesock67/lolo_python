extends RefCounted

## Fil rouge de la séance libre (lot FIL1, réglage « Fil rouge en séance libre ») : objet `fil_rouge` de la trame
## `state` traduit en mots pour la zone de consigne commune (feedback_model.gd) et ses moments. Sans nœud.
##
## - Consigne pendant une mission : « FIL ROUGE · MISSION 3 » / quoi faire, cible écrite en chiffres (tr/min ou W)
##   / ce qui reste (m ou s) et le compte des réussites. Rien entre deux missions (peu d'ajouts à l'écran).
## - Moments : nouvelle mission (bandeau « ▶ DÉPART », bip des micro-défis du WTF), mission réussie (« + BIEN ») ou
##   ratée (« ! ATTENTION »), chacune une seule fois. Tout est écrit : jamais la couleur seule.
## - Le bot à rattraper est nommé par son nom de la liste `bots` (jamais « le cycliste en rouge »).
## Pas de class_name : preload("res://scripts/fil_rouge_hud_model.gd").

const K := "FIL ROUGE · MISSION %d"
const NEXT_SUB := "La suivante dans 2 à 3 min"

var _seen_n := 0        # dernière mission annoncée
var _seen_last := 0     # dernière mission jugée annoncée


func reset() -> void:
	_seen_n = 0
	_seen_last = 0


static func _fr(state) -> Dictionary:
	if not state is Dictionary:
		return {}
	var f = state.get("fil_rouge", null)
	return f if f is Dictionary else {}


## Nom écrit d'un bot de la trame (`bots[].name`), son identifiant sinon.
static func bot_name(state: Dictionary, id: String) -> String:
	var bots = state.get("bots", null)
	if bots is Array:
		for b in bots:
			if b is Dictionary and str(b.get("id", "")) == id:
				var n := str(b.get("name", ""))
				return n if n != "" else id
	return id


## Quoi faire, en une ligne, pour une mission de la trame.
static func action(m: Dictionary, state: Dictionary = {}) -> String:
	var t := int(m.get("target", 0))
	match str(m.get("kind", "")):
		"cadence":
			return "Tiens %d tr/min (± 5) pendant 500 m" % t
		"spin":
			return "Mouline à %d tr/min ou plus pendant 10 s" % t
		"sprint":
			return "Sprint : %d W pendant 5 s" % t
		"recup":
			return "Récupère : reste sous %d W pendant 1 min" % t
		"steady":
			return ("Garde %d W (± 10 %%) jusqu'au bout" % t) if t > 0 else "Choisis ta puissance et garde-la 1 min"
		"descent":
			return "Descente : reste sous %d W jusqu'en bas" % t
		"climb":
			return "Montée : au moins %d W de moyenne jusqu'en haut" % t
		"chase":
			return "Rattrape %s, %d m devant" % [bot_name(state, str(m.get("rival", ""))), int(m.get("gap_m", 0))]
	return ""


## Ce qui reste et le compte : « Reste 320 m · réussies : 2 sur 3 ».
static func detail(m: Dictionary, fr: Dictionary) -> String:
	var parts := []
	if m.has("left_m"):
		parts.append("Reste %d m" % int(m.get("left_m", 0)))
	else:
		parts.append("Reste %d s" % int(m.get("left_s", 0)))
	if int(fr.get("of", 0)) > 0:
		parts.append("réussies : %d sur %d" % [int(fr.get("ok", 0)), int(fr.get("of", 0))])
	return " · ".join(parts)


## Consigne de la zone commune : {k, action, detail, chips} pendant une mission ; {} sinon.
func consigne(state) -> Dictionary:
	var fr := _fr(state)
	var m = fr.get("mission", null)
	if not m is Dictionary:
		return {}
	return {"k": K % int(fr.get("n", 0)), "action": action(m, state), "detail": detail(m, fr), "chips": []}


## Moments (lot RT1) : nouvelle mission, mission réussie ou ratée ; chacun une fois.
func moments(state) -> Array:
	var fr := _fr(state)
	if fr.is_empty():
		return []
	var out := []
	var last = fr.get("last", null)
	if last is Dictionary and int(last.get("n", 0)) > _seen_last:
		_seen_last = int(last.get("n", 0))
		var score := "réussies : %d sur %d" % [int(fr.get("ok", 0)), int(fr.get("of", 0))]
		if bool(last.get("ok", false)):
			out.append({"family": "bien", "title": "Mission réussie", "sub": score + " · " + NEXT_SUB,
				"sound": "wtf_round_ok"})
		else:
			out.append({"family": "attention", "title": "Mission ratée", "sub": "Pas grave · " + NEXT_SUB,
				"sound": "wtf_round_fail"})
	var m = fr.get("mission", null)
	var n := int(fr.get("n", 0))
	if m is Dictionary and n > _seen_n:
		_seen_n = n
		out.append({"family": "depart", "title": "Fil rouge : mission %d" % n, "sub": action(m, state),
			"sound": "wtf_micro"})
	return out
