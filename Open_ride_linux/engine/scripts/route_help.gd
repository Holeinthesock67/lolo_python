extends RefCounted

## Aide de la liste des parcours (lot O22, demande du propriétaire du 31 octobre : « Le menu est
## explicite avec des légendes pour ces fonctions ? »), sans nœud. En fin de liste des parcours,
## « Ajouter un parcours » montre dans la carte de droite comment ajouter une trace et ouvre l'écran
## « Importer une trace » (lot O23), et « Comment ça marche ? » ouvre l'écran « Aide parcours » : un
## sujet par ligne, son explication dans la carte de
## détail (même carte que les fiches, menu_flow.card()). Textes alignés sur docs/GUIDE_UTILISATION.md
## §4 et §4 bis, et sur le core (config.py : GPX_DIR ; catalog.py : fiche `<trace>.toml` ;
## open_world_save.py : balade enregistrée en GPX au-delà de 500 m).
## Pas de class_name : charger par preload("res://scripts/route_help.gd").

const SCREEN := "route_help"
const TITLE := "Aide parcours"

## Sujets dans l'ordre de l'écran : id, libellé (ligne du menu et nom de la carte), lignes de la carte.
const TOPICS := [
	["choose", "Choisir un parcours", [
		"La liste montre les parcours compilés. La fiche à droite donne distance, dénivelé, montée principale et durée estimée.",
		"A maintenu (Entrée au clavier) choisit le parcours ; Démarrer, sur l'écran Prêt, lance la séance.",
		"En bas de la liste, « Trier par » et « Étiquette » : A maintenu passe au choix suivant.",
		"Un parcours illisible reste grisé, avec son erreur.",
	]],
	["add", "Ajouter une trace", [
		"A maintenu sur « Ajouter un parcours » liste les traces de Téléchargements, Bureau et ~/OpenRide/Import.",
		"Formats : .gpx, ou l'export de Garmin Connect tel quel (.fit, .tcx, .fit.gz, .tcx.gz, .zip).",
		"Choisis-en une : OpenRide la copie dans ~/OpenRide/GPX/ et la compile tout de suite, sans relancer ; le parcours arrive sous le focus.",
		"Une trace illisible affiche son erreur et n'est pas ajoutée. Une trace déposée à la main dans ~/OpenRide/GPX/ est compilée au lancement suivant.",
	]],
	["sheet", "Fiche d'un parcours (.toml)", [
		"À côté de la trace, un petit fichier du même nom en .toml rend la fiche plus parlante.",
		"Clés : name (nom), description, region, tags (étiquettes).",
		"Les étiquettes servent au filtre « Étiquette » de la liste.",
	]],
	["globe", "Choisir sur le globe", [
		"« Choisir sur le globe », dans cette liste, montre une épingle par parcours, son nom écrit à côté.",
		"− et + passent d'un parcours à l'autre, les flèches tournent le globe, Z (ou les lettres) cherche un parcours, une région ou un lieu.",
		"A lance le parcours choisi : l'écran Prêt s'ouvre, comme depuis la liste. Les parcours inventés sont posés dans la région que leur paysage évoque.",
	]],
]


## Éléments de l'écran « Aide parcours » : un par sujet.
static func items() -> Array:
	var out: Array = []
	for t in TOPICS:
		out.append({"id": "help:" + str(t[0]), "label": str(t[1]), "enabled": true, "detail": ""})
	return out


## Carte de détail d'un sujet ({} si l'id est inconnu).
static func sheet(topic: String) -> Dictionary:
	for t in TOPICS:
		if t[0] == topic:
			return {"title": TITLE, "name": str(t[1]), "lines": (t[2] as Array).duplicate()}
	return {}
