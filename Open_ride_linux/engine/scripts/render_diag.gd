extends RefCounted

## Essais de rendu sur le PC (OPENRIDE_RENDER_DIAG) : liste séparée par des virgules de drapeaux (`sans_ombres`)
## et de réglages `clé=valeur` (`msaa=2`), lue une fois au démarrage. Sert à mesurer le coût de chaque effet au
## banc (engine/tests/cout_rendu.py) et à chercher l'effet qui dessine un défaut. Aucun réglage du joueur ne
## passe par là ; variable vide : rien ne change.
##
## Drapeaux et réglages (RenderQuality.apply_diagnostic sauf mention) :
##   sans_ombres, sans_ssao, sans_ssil, sans_brume, sans_glow, biais_ombres, ombres_2_cascades,
##   msaa=0|2|4, screen_aa=off|fxaa|smaa, ssao=low|medium|high, ssil=low|medium|high, atlas=2048|4096, ombres_m=M, filtre=hard|low|medium,
##   vegetation=F (densité des arbres, world_streamer), herbe=F (nombre de touffes, living_world), herbe_fin_m=M (fin du fondu des touffes, 250 m sans essai,
##   grass_tufts),
##   sans_ombres_arbres, arbres_lod0_m=M (tree_renderer), anisotropy=2|4|8|16, halo_niveaux=N,
##   toute clé de QualityPresets.IMAGE (`shadow_filter=high`, `glow=false`).
## Devenus réglages des préréglages le 6 novembre (plus des essais) : feuillage en lambert sans spéculaire,
##   arbres lointains sans vent, halo à 3 niveaux en linéaire, brume éclairée, nuages hors de la carte de
##   rayonnement et en demi-résolution, ciel en mode incrémental.
## Améliorations à faible coût (0 = rendu actuel) : soleil_brume=F (fog_sun_scatter du brouillard),
##   terrain_macro=F (prés plus ou moins mûrs, terrain_material ; sans essai : TerrainMaterial.MACRO_VARIATION, lot Y22), herbe_degrade=F (pied sombre, pointe claire,
##   grass_tufts et ground_details).
## Réglage de l'image (RenderQuality.apply_diagnostic) : brume_ambiante=F (0 à 2, au lieu de RenderQuality.VOLUMETRIC_AMBIENT_INJECT),
##   brume_densite=F (facteur sur la densité de la brume volumétrique, RenderQuality.volumetric_density), contraste=F, saturation=F,
##   agx_contraste=F, exposition=F (valeurs de LOOK remplacées), courbe_s=F (étalonnage en S, 0 à 1).
## Pistes du 6 novembre : brume=off|light|full (grille de la brume volumétrique), lod_maillage=F (seuil des niveaux
##   de détail des maillages, RenderQuality.diagnostic_image), sans_ombres_details (pierres et fleurs du sol sans
##   ombre, ground_details).
## Cultures et forêt (6 novembre) : vegetation_x=F (facteur sur la densité des arbres du préréglage, 0 : aucun arbre ;
##   `vegetation=F` remplace la densité, 0,3 en low, 0,8 en medium, 1 en high), ombres_arbres_m=M (ombre portée des
##   arbres proches limitée à M mètres de la caméra, 100 m sans essai, 0 : tous les arbres proches ;
##   tree_renderer.update_shadows et tree_sway.gdshader).
## Ciel (6 novembre, « Setup Sky » ≈ 0,8 ms par image) : ciel=automatic|quality|incremental|realtime
##   (Sky.process_mode, scène : incremental), ciel_radiance=32|64|128|256 (taille de la carte de rayonnement).
## Style dessin animé (lot CS0, 26 novembre, toon_essai.gd) : contours (trait d'écran sur les ruptures de profondeur
##   et de normale), contours_px=F (épaisseur, 1,25), contours_m=M (fondu, 350 m), paliers=N (image en N niveaux
##   de luminosité, 5 au prototype).
##   style=toon (lot CS3) : le jeu démarre en style « dessin animé » et ignore le réglage du core (bancs de coût).
##   contours_feuillage=plein (lot CS7, style_outline.gd) : trait du feuillage d'avant l'allègement ;
##   contours_feuillage_m=M (fondu du trait du feuillage, 150 m), contours_feuillage_seuil=F (rupture de profondeur
##   demandée près du feuillage, 0,10).
## Pas de class_name : charger par preload("res://scripts/render_diag.gd").

static var _parsed := false
static var _flags := PackedStringArray()
static var _values := {}


static func parse(text: String) -> Dictionary:
	var flags := PackedStringArray()
	var values := {}
	for item in text.replace(" ", "").split(",", false):
		var kv := item.split("=", false, 1)
		if kv.size() == 2:
			values[kv[0]] = kv[1]
		else:
			flags.append(item)
	return {"flags": flags, "values": values}


static func _load() -> void:
	if _parsed:
		return
	_parsed = true
	var d := parse(OS.get_environment("OPENRIDE_RENDER_DIAG"))
	_flags = d["flags"]
	_values = d["values"]


static func has(flag: String) -> bool:
	_load()
	return flag in _flags


static func value(key: String, default: String = "") -> String:
	_load()
	return str(_values.get(key, default))


static func number(key: String, default: float) -> float:
	var v := value(key)
	return float(v) if v.is_valid_float() else default


static func text() -> String:
	_load()
	var parts := Array(_flags)
	for k in _values:
		parts.append("%s=%s" % [k, _values[k]])
	return ", ".join(parts)
