extends SceneTree

## Tests sans écran de « Réglages › Sauvegarde et réinstallation » (lot J9-R6) : modèle (sauvegarde_view_model.gd),
## aide du LISEZMOI (lisezmoi_help.gd : chapitres, Markdown en texte, pages) et déroulé (menu_flow.gd : ouverture,
## commande start_external_backup, états du core en mots, aide lue dans docs/INSTALLATION.md du dépôt).
## Lancement : godot --headless --path engine --script res://tests/unit/test_sauvegarde_view_model.gd

const SauvegardeViewModel := preload("res://scripts/sauvegarde_view_model.gd")
const LisezmoiHelp := preload("res://scripts/lisezmoi_help.gd")
const MenuFlow := preload("res://scripts/menu_flow.gd")
const MenuModel := preload("res://scripts/menu_model.gd")

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _test_model() -> void:
	var m = SauvegardeViewModel.new()
	var items: Array = m.menu_items()
	_check(items.size() == 2 and items[0]["label"] == "Sauvegarder tout sur le disque externe" and items[0]["enabled"],
		"ligne « Sauvegarder tout sur le disque externe »")
	_check(m.handle("help") == {"open": "help"}, "Aide : ouvre le LISEZMOI")
	_check(m.handle("backup") == {"action": "start_external_backup"}, "choix : commande au core")
	_check(not m.menu_items()[0]["enabled"] and m.handle("backup").is_empty(), "pendant la sauvegarde : ligne grisée")
	m.on_external_backup({"type": "external_backup", "state": "running", "text": "Copie des parcours…"})
	_check(m.message == "Copie des parcours…" and m.busy, "étape en cours en mots")
	m.on_external_backup({"type": "external_backup", "state": "done", "text": "Tout est sauvegardé."})
	_check(m.message == "Fini : Tout est sauvegardé." and m.menu_items()[0]["enabled"], "bilan, ligne rendue")
	m.handle("backup")
	m.on_external_backup({"type": "external_backup", "state": "failed", "text": "Aucun disque externe branché."})
	_check(m.message == "Échec : Aucun disque externe branché." and not m.busy, "échec : cause écrite")
	var text := "\n".join(PackedStringArray(m.sheet("backup")["lines"]))
	_check(text.contains("ext4") and text.contains("Rien n'est effacé"), "carte : format du disque, rien n'est effacé")
	_check(m.sheet("autre").is_empty(), "pas de carte hors des lignes")


func _test_lisezmoi() -> void:
	var text := "# Titre\n\nIntro ignorée.\n\n## 1. Ce qui est où\n\n**Le jeu** : `~/Games`.\n- une puce\n" \
		+ "Voir [le guide](GUIDE.md).\n\n## 2. Long chapitre\n"
	for i in range(30):
		text += "Ligne numéro %d d'un chapitre assez long pour tenir sur plusieurs pages de la carte.\n" % i
	var chs: Array = LisezmoiHelp.chapters(text)
	_check(chs.size() == 2 and chs[0]["title"] == "1. Ce qui est où", "chapitres « ## N. » (%d)" % chs.size())
	_check(chs[0]["lines"] == ["Le jeu : ~/Games.", "• une puce", "Voir le guide."], "Markdown en texte : %s" % [chs[0]["lines"]])
	var h = LisezmoiHelp.new()
	h.reload(text)
	var items: Array = h.items()
	_check(items[0]["label"] == "1. Ce qui est où" and items.size() > 2 and str(items[1]["label"]).ends_with("(1/%d)" % (items.size() - 1)),
		"chapitre long en pages numérotées")
	for p in h.pages:
		var n := 0
		for l in p["lines"]:
			n += str(l).length()
		_check(n <= LisezmoiHelp.PAGE_CHARS, "page %s sous la limite (%d)" % [p["id"], n])
	_check(h.sheet(items[0]["id"])["lines"].size() == 3 and h.sheet("lis:9-9").is_empty(), "carte d'une page")
	var empty = LisezmoiHelp.new()
	empty.pages = []
	_check(not empty.items()[0]["enabled"] and str(empty.items()[0]["label"]).contains("introuvable"), "sans LISEZMOI : dit en mots")
	OS.set_environment("OPENRIDE_LISEZMOI", "/nulle/part/LISEZMOI.txt")
	OS.set_environment("HOME", "/nulle/part")
	_check(LisezmoiHelp.read_text() == "", "sans copie installée : rien (jamais un chemin du projet)")
	OS.set_environment("OPENRIDE_LISEZMOI", _docs())
	_check(LisezmoiHelp.read_text().contains("## 11. "), "LISEZMOI lu (docs/INSTALLATION.md, 11 chapitres)")


## docs/INSTALLATION.md du dépôt (les tests tournent depuis le dépôt, jamais exportés).
static func _docs() -> String:
	return ProjectSettings.globalize_path("res://").path_join("../docs/INSTALLATION.md").simplify_path()


func _test_flow() -> void:
	OS.set_environment("OPENRIDE_LISEZMOI", _docs())
	var f = MenuFlow.new()
	f.on_state({"session_state": "IDLE"})
	f.connect_done = true
	f.menu.open_screen(MenuModel.SETTINGS)
	_check(f.menu.focus_item("sauvegarde"), "Réglages : ligne Sauvegarde et réinstallation")
	var act: Dictionary = f.handle("A_LONG")
	_check(act.is_empty() and f.menu.current_screen() == SauvegardeViewModel.SCREEN, "ouverture de l'écran")
	_check(f.menu.focus_item("backup"), "ligne de la sauvegarde")
	_check(str(f.card(f.state()).get("name", "")) == "Grosse sauvegarde sur le disque externe", "carte de la ligne")
	act = f.handle("A_LONG")
	_check(act == {"action": "start_external_backup"}, "A maintenu : start_external_backup")
	f.on_external_backup({"type": "external_backup", "state": "running", "text": "Copie du jeu…"})
	_check(f.state()["status"] == "Copie du jeu…" and not f.state()["status_error"], "étape sur la ligne d'état")
	f.on_external_backup({"type": "external_backup", "state": "failed", "text": "Disque plein."})
	_check(f.state()["status"] == "Échec : Disque plein." and f.state()["status_error"], "échec en rouge, écrit")
	_check(f.menu.focus_item("help"), "ligne de l'aide")
	f.handle("A_LONG")
	_check(f.menu.current_screen() == LisezmoiHelp.SCREEN, "Aide : écran du LISEZMOI")
	_check(f.menu.focus_item("lis:4-1"), "chapitre 4 (Sauvegarder)")
	var card: Dictionary = f.card(f.state())
	_check(str(card.get("name", "")).begins_with("4. Sauvegarder") and not (card.get("lines", []) as Array).is_empty(),
		"carte : texte du chapitre (%s)" % card.get("name", ""))
	f.handle("Y_SHORT")
	_check(f.menu.current_screen() == SauvegardeViewModel.SCREEN, "Y : retour à l'écran Sauvegarde")
	f.handle("Y_SHORT")
	_check(f.menu.current_screen() == MenuModel.SETTINGS, "Y : retour aux Réglages")


func _init() -> void:
	_test_model()
	_test_lisezmoi()
	_test_flow()
	print("test_sauvegarde_view_model : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)
