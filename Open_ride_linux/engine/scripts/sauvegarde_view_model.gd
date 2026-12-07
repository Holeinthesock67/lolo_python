extends RefCounted

## Écran « Réglages › Sauvegarde et réinstallation » (lot J9-R6, cahier J9 §5.7). Modèle sans nœud, relié par
## menu_flow.gd. « Sauvegarder tout sur le disque externe » envoie `start_external_backup` : le core lance à part le
## programme « Réinstaller OpenRide », sans fenêtre, et relaie son état en mots (message `external_backup`) jusqu'au
## bilan. Rien n'est effacé depuis le jeu. « Aide » ouvre le LISEZMOI chapitre par chapitre (lisezmoi_help.gd).
## Pas de class_name : charger par preload("res://scripts/sauvegarde_view_model.gd").

const SCREEN := "sauvegarde"
const TITLE := "Sauvegarde et réinstallation"
const BACKUP := "backup"
const HELP := "help"

## Sauvegarde en cours (en attente du bilan du core).
var busy := false
## Ligne d'état : étape en cours, bilan ou échec, en mots.
var message := ""


func menu_items() -> Array:
	return [{"id": BACKUP, "label": "Sauvegarder tout sur le disque externe" if not busy
			else "Sauvegarde en cours…", "enabled": not busy},
		{"id": HELP, "label": "Aide : sauvegarder et réinstaller", "enabled": true}]


## Choix d'une ligne : {"action": "start_external_backup"}, {"open": "help"} ou {}.
func handle(item_id: String) -> Dictionary:
	if item_id == HELP:
		return {"open": HELP}
	if item_id != BACKUP or busy:
		return {}
	busy = true
	message = "Sauvegarde demandée : recherche du disque externe…"
	return {"action": "start_external_backup"}


## Message `external_backup` du core : état `running`, `done` ou `failed` et son texte.
func on_external_backup(msg: Dictionary) -> void:
	var text := str(msg.get("text", ""))
	match str(msg.get("state", "")):
		"running":
			busy = true
			message = text if text != "" else "Sauvegarde en cours…"
		"done":
			busy = false
			message = "Fini : " + (text if text != "" else "tout est sauvegardé.")
		_:
			busy = false
			message = "Échec : " + (text if text != "" else "sauvegarde non faite.")


## Carte de détail sous le focus.
func sheet(item_id: String) -> Dictionary:
	if item_id == BACKUP:
		return {"title": TITLE, "name": "Grosse sauvegarde sur le disque externe", "lines": [
			"Copie tout : profils, jeu, parcours, thèmes, paquet et caches, dans le dossier OpenRide/ du disque.",
			"Branchez d'abord le disque (format NTFS ou ext4). La première fois, choisissez-le depuis l'icône du bureau « OpenRide – Sauvegarder tout sur le disque externe ».",
			"Seuls les fichiers changés sont recopiés. Rien n'est effacé depuis le jeu.",
			"Le jeu reste utilisable pendant la copie ; la ligne du bas dit où elle en est, puis le bilan.",
			"Pas pendant une séance. A maintenu (Entrée au clavier) : lancer la sauvegarde."]}
	if item_id == HELP:
		return {"title": TITLE, "name": "Aide : sauvegarder et réinstaller", "lines": [
			"Le LISEZMOI, chapitre par chapitre : ce qui est où, installer, mettre à jour, sauvegarder, réinstaller après un crash, restaurer un profil, dépannage.",
			"Le même texte est sur le PC (~/OpenRide/Outils/LISEZMOI.txt), sur le disque externe et sur GitHub."]}
	return {}
