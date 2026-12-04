extends RefCounted

## Aide « Sauvegarder et réinstaller » (lot J9-R6, cahier J9 §5.7 : troisième copie du LISEZMOI, dans le jeu).
## Lit le LISEZMOI installé (~/OpenRide/Outils/LISEZMOI.txt, copié de docs/INSTALLATION.md par
## scripts/install-desktop.sh à chaque installation et mise à jour) : un sujet par chapitre « ## N. Titre », découpé en pages si le chapitre est long,
## son texte dans la carte de détail à droite (comme l'aide ERG). Markdown simplifié en texte.
## Pas de class_name : charger par preload("res://scripts/lisezmoi_help.gd").

const SCREEN := "lisezmoi_help"
const TITLE := "Aide : sauvegarder et réinstaller"
const PREFIX := "lis:"
## Taille d'une page de la carte, en caractères (au-delà, le chapitre continue sur la ligne suivante).
const PAGE_CHARS := 650

## Pages : [{id, label, name, lines}], dans l'ordre des chapitres ; id « lis:<numéro du chapitre>-<page> ».
var pages: Array = []


## Texte du LISEZMOI : OPENRIDE_LISEZMOI (essais, développement), sinon la copie installée ; "" si aucune.
## Jamais un chemin du projet Godot : introuvable une fois exporté en .pck (lot EX1).
static func read_text() -> String:
	var paths := [OS.get_environment("OPENRIDE_LISEZMOI"),
		OS.get_environment("HOME").path_join("OpenRide/Outils/LISEZMOI.txt")]
	for p in paths:
		if p != "" and FileAccess.file_exists(p):
			var f := FileAccess.open(p, FileAccess.READ)
			if f != null:
				return f.get_as_text()
	return ""


## Charge le texte (lu sur le disque si `text` est vide) et compose les pages.
func reload(text: String = "") -> void:
	pages = paginate(chapters(text if text != "" else read_text()))


## Chapitres « ## N. Titre » : [{title, lines}] ; lignes vides et titres de niveau 1 ignorés.
static func chapters(text: String) -> Array:
	var out: Array = []
	var number := RegEx.create_from_string("^##\\s+\\d+\\.\\s+")
	for raw in text.split("\n"):
		var line := raw.strip_edges()
		if number.search(line) != null:
			out.append({"title": line.trim_prefix("##").strip_edges(), "lines": []})
		elif line.begins_with("#") or line == "" or out.is_empty():
			continue
		else:
			(out[-1]["lines"] as Array).append(plain(line))
	return out


## Markdown simplifié : gras, code et liens en texte ; puces en « • ».
static func plain(line: String) -> String:
	var s := line.replace("**", "").replace("`", "")
	var link := RegEx.create_from_string("\\[([^\\]]*)\\]\\([^)]*\\)")
	s = link.sub(s, "$1", true)
	if s.begins_with("- "):
		s = "• " + s.substr(2)
	return s


## Pages d'au plus PAGE_CHARS caractères (une ligne trop longue a sa page à elle).
static func paginate(chs: Array) -> Array:
	var out: Array = []
	for i in range(chs.size()):
		var groups: Array = [[]]
		var size := 0
		for l in chs[i]["lines"]:
			if size > 0 and size + str(l).length() > PAGE_CHARS:
				groups.append([])
				size = 0
			(groups[-1] as Array).append(l)
			size += str(l).length()
		for g in range(groups.size()):
			var title := str(chs[i]["title"])
			var label := title if groups.size() == 1 else "%s (%d/%d)" % [title, g + 1, groups.size()]
			out.append({"id": "%s%d-%d" % [PREFIX, title.to_int(), g + 1], "label": label, "name": label,
				"lines": groups[g]})
	return out


func items() -> Array:
	if pages.is_empty():
		return [{"id": "none", "label": "LISEZMOI introuvable : relancez scripts/install.sh", "enabled": false}]
	return pages.map(func(p): return {"id": p["id"], "label": p["label"], "enabled": true, "detail": ""})


## Carte de détail d'une page ({} si l'id est inconnu).
func sheet(item_id: String) -> Dictionary:
	for p in pages:
		if p["id"] == item_id:
			return {"title": TITLE, "name": str(p["name"]), "lines": (p["lines"] as Array).duplicate()}
	return {}
