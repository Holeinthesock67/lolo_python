extends RefCounted

## Réglages d'image (SRS §8, lots E1, L4, E3, Y1, Y13 et S1) : caméra, ombres, anticrénelage, filtrage,
## occlusion ambiante, glow, rendu des tons, brouillard, tronçons, rayon des tuiles lointaines, rayon gardé
## autour de la caméra par le tri des tuiles proches.
##
## Applique les réglages de quality_presets.gd sur la caméra, la lumière, l'environnement, le viewport
## et le streamer. La table interne d'E1 est supprimée au profit de quality_presets.gd.
## Pas de class_name (charger par preload).

const QualityPresets := preload("res://scripts/quality_presets.gd")
const WorldStreamer := preload("res://scripts/world_streamer.gd")
const ViewCulling := preload("res://scripts/view_culling.gd")
const RenderDiag := preload("res://scripts/render_diag.gd")

const DEFAULT_PRESET := QualityPresets.DEFAULT_PRESET

const CAMERA_NEAR_M := 0.1
## Marge de `camera.far` au-delà de la fin du brouillard (lot Y1) : rien n'est coupé net avant d'être
## entièrement dans le brouillard. Le ciel n'est pas concerné (dessiné à l'infini).
const CAMERA_FAR_MARGIN := 0.03

## Brouillard en profondeur avec terrain (lot Y1) : opaque à `fog_end_m` du préréglage, début à 40 %
## de cette fin (1,6 / 2,4 / 3,6 km) pour que le relief proche et les villages restent nets.
const FOG_BEGIN_FRACTION := 0.4
## Sans terrain (sol plat) : début et fin fixes (m), la fin ne dépassant pas celle du préréglage.
const FOG_FLAT := {"begin": 300.0, "end": 3000.0}
const FOG_COLOR := Color(0.70, 0.78, 0.86)
## Voile de l'horizon des biomes (série U) : poussière et brume, mélangé à l'horizon selon `sky.haze` du biome.
const HAZE_COLOR := Color(0.86, 0.80, 0.68)
## Part du brouillard posée sur le ciel. Godot met 1 par défaut : en Forward+ (PC cible), le ciel entier
## prenait alors la couleur du brouillard et les nuages de P6 étaient invisibles (recette P16). À 0, le
## ciel reste dessiné ; le ciel nuageux raccorde son horizon à la couleur du brouillard (sky_clouds.gd).
const FOG_SKY_AFFECT := 0.0


## Rendu des tons et étalonnage communs à tous les préréglages (lot Y13, coût nul) : courbe « AgX »
## (Godot 4.4 ; étape 4, en 4.7) qui garde la couleur dans les hautes lumières du ciel et du soleil, au
## lieu de « Filmic » choisie en 4.3 parmi Linear, Reinhard, Filmic et ACES ; exposition relevée pour
## compenser la courbe, contraste et saturation légèrement relevés. Choisi sur captures Filmic contre AgX.
## Le moteur Compatibility (tests sous Xvfb) n'a pas de tampon HDR : AgX y blanchit ciel et herbe et efface
## les nuages, il garde donc Filmic (`white`), comme il se passe déjà de SSAO, SSIL et brume volumétrique.
const LOOK := {
	"tonemap": Environment.TONE_MAPPER_AGX,
	"tonemap_compatibility": Environment.TONE_MAPPER_FILMIC,
	"white": 6.0,
	"exposure": 1.25,
	"agx_white": 16.29,
	"agx_contrast": 1.25,
	"contrast": 1.08,
	"saturation": 1.18,
	# Étalonnage en S (table de couleurs 1D, coût nul), Forward+ seulement comme AgX : ombres plus denses
	# avec la brume éclairée (variante F du réglage de l'image, 6 novembre).
	"s_curve": 0.35,
}
## Glow des préréglages qui l'activent : léger, seulement sur ce qui dépasse le blanc (ciel, soleil).
## Trois premiers niveaux seulement, agrandis en linéaire (étude du rendu du 6 novembre : −0,45 ms en medium,
## halo à peine moins large). Intensité 0,6 → 0,4 (lot BH1, 23 novembre) : le halo blanchissait encore le ciel
## en medium et high (« un peu trop de brouillard/halo », Grand Prix compris). Coût inchangé.
const GLOW := {"intensity": 0.4, "strength": 1.0, "bloom": 0.0, "hdr_threshold": 1.0, "levels": 3, "bicubic": false}

const AO_QUALITY := {
	"low": RenderingServer.ENV_SSAO_QUALITY_LOW,
	"medium": RenderingServer.ENV_SSAO_QUALITY_MEDIUM,
	"high": RenderingServer.ENV_SSAO_QUALITY_HIGH,
}
const SSIL_QUALITY := {
	"low": RenderingServer.ENV_SSIL_QUALITY_LOW,
	"medium": RenderingServer.ENV_SSIL_QUALITY_MEDIUM,
	"high": RenderingServer.ENV_SSIL_QUALITY_HIGH,
}
const SHADOW_FILTER := {
	"hard": RenderingServer.SHADOW_QUALITY_HARD,
	"very_low": RenderingServer.SHADOW_QUALITY_SOFT_VERY_LOW,
	"low": RenderingServer.SHADOW_QUALITY_SOFT_LOW,
	"medium": RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM,
	"high": RenderingServer.SHADOW_QUALITY_SOFT_HIGH,
}
## Brume volumétrique par niveau (lot Y13, étape 3) : grille (cases en largeur et en hauteur d'écran),
## portée en m, densité minimale et anisotropie (le soleil éclaire la brume vers l'avant, rayons dans
## les trouées des arbres). Les densités des thèmes (0,0004 à 0,0012) ne se voient pas à ces portées :
## celle du thème ne l'emporte que si elle est plus forte. La brume prend la couleur de l'horizon.
## Densités divisées par deux (lot BH1, 23 novembre : 0,004 → 0,002 et 0,006 → 0,003) : voile bleu-gris au loin
## et ciel laiteux en medium et high, absents en low (captures du Grand Prix et du Cyber-Rogue, nuit du 22 au
## 23 novembre). La jungle (0,0018) reste juste sous le plancher. Coût inchangé (grille et portée identiques).
const VOLUMETRIC := {
	"light": {"grid": 48, "length_m": 600.0, "density": 0.002, "anisotropy": 0.6},
	"full": {"grid": 64, "length_m": 1200.0, "density": 0.003, "anisotropy": 0.6},
}
## Part de la lumière du ciel injectée dans la brume volumétrique : sans elle, la brume assombrit tout ce qui est
## au-delà de sa portée (montagnes noires, 5 novembre) ; à 1, elle voile l'image (trop claire, 6 novembre) :
## moitié retenue avec l'étalonnage en S (variante F de `tests/reglage_image.py`).
const VOLUMETRIC_AMBIENT_INJECT := 0.5
const VOLUMETRIC_DEPTH := 64
const MSAA := {0: Viewport.MSAA_DISABLED, 2: Viewport.MSAA_2X, 4: Viewport.MSAA_4X, 8: Viewport.MSAA_8X}
const SCREEN_AA := {"off": Viewport.SCREEN_SPACE_AA_DISABLED, "fxaa": Viewport.SCREEN_SPACE_AA_FXAA,
	"smaa": Viewport.SCREEN_SPACE_AA_SMAA}
const ANISOTROPY := {2: Viewport.ANISOTROPY_2X, 4: Viewport.ANISOTROPY_4X, 8: Viewport.ANISOTROPY_8X,
	16: Viewport.ANISOTROPY_16X}


static func apply_preset(preset_name: String, camera: Camera3D, light: DirectionalLight3D,
		env: Environment, viewport: Viewport, streamer: Variant = null) -> void:
	var key := preset_name.strip_edges()
	var p: Dictionary = QualityPresets.preset(key)
	camera.near = CAMERA_NEAR_M
	camera.far = camera_far_m(key)
	light.shadow_enabled = true
	light.directional_shadow_max_distance = QualityPresets.shadow_distance_m(key)
	# SSAO, SSIL et brouillard volumétrique n'existent qu'en Forward+ (sans RenderingDevice : Compatibility).
	var forward_plus := RenderingServer.get_rendering_device() != null
	apply_image(diagnostic_image(QualityPresets.image(key)), light, env, viewport, forward_plus)
	apply_diagnostic(light, env)

	if streamer != null:
		if "chunks_ahead" in streamer:
			streamer.chunks_ahead = int(p["chunks_ahead"])
		if "chunks_behind" in streamer:
			streamer.chunks_behind = int(p["chunks_behind"])
		if "vegetation_density_factor" in streamer:
			# Essais : `vegetation=F` remplace la densité du préréglage, `vegetation_x=F` la multiplie (0 : aucun arbre).
			streamer.vegetation_density_factor = RenderDiag.number("vegetation", float(p["vegetation_density_factor"])) \
				* maxf(0.0, RenderDiag.number("vegetation_x", 1.0))
		if "far_radius_m" in streamer:
			streamer.far_radius_m = WorldStreamer.far_radius_for(QualityPresets.fog_end_m(key))
		if "culling_keep_m" in streamer:
			streamer.culling_keep_m = ViewCulling.keep_radius_for(QualityPresets.shadow_distance_m(key))
		if "quality_preset" in streamer:
			streamer.quality_preset = key   # biomes par tuile et textures de sol (lot U6)
		if "forest_impostors" in streamer and streamer.forest_impostors != null:
			streamer.forest_impostors.set_preset(key)   # forêts lointaines (lot Y5)


## Saturation de l'étalonnage posée par les préréglages, essai `saturation=F` compris : celle que le style
## graphique « réaliste » garde (graphic_style.gd, lot CS1).
static func look_saturation() -> float:
	return RenderDiag.number("saturation", LOOK["saturation"])


## Qualité d'image (lot Y13) : anticrénelage, filtrage, occlusion ambiante, glow, ombres, LOD, et rendu
## des tons commun (LOOK). La résolution reste celle de l'écran : aucune mise à l'échelle 3D.
static func apply_image(img: Dictionary, light: DirectionalLight3D, env: Environment, viewport: Viewport,
		forward_plus: bool) -> void:
	viewport.msaa_3d = MSAA[int(img["msaa"])]
	viewport.anisotropic_filtering_level = ANISOTROPY[int(img["anisotropy"])]
	# Anticrénelage d'écran : Forward+ seulement, comme l'occlusion et la brume (Compatibility le refuse en 4.7)
	viewport.screen_space_aa = SCREEN_AA[str(img["screen_aa"])] if forward_plus else Viewport.SCREEN_SPACE_AA_DISABLED
	viewport.mesh_lod_threshold = float(img["mesh_lod_threshold"])
	viewport.scaling_3d_scale = 1.0

	var half := bool(img["ao_half_size"])
	apply_ao_shadows(img, env, forward_plus)
	var ssil := str(img["ssil"])
	env.ssil_enabled = forward_plus and SSIL_QUALITY.has(ssil)
	if env.ssil_enabled:
		RenderingServer.environment_set_ssil_quality(SSIL_QUALITY[ssil], half, 0.5, 4, 50.0, 300.0)

	apply_volumetric(env, str(img["fog_volumetric"]), forward_plus)

	env.glow_enabled = bool(img["glow"])
	env.glow_intensity = GLOW["intensity"]
	env.glow_strength = GLOW["strength"]
	env.glow_bloom = GLOW["bloom"]
	env.glow_hdr_threshold = GLOW["hdr_threshold"]
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	for i in range(7):
		env.set_glow_level(i, 1.0 if i < int(GLOW["levels"]) else 0.0)
	RenderingServer.environment_glow_set_use_bicubic_upscale(bool(GLOW["bicubic"]))

	env.tonemap_mode = LOOK["tonemap"] if forward_plus else LOOK["tonemap_compatibility"]
	env.tonemap_exposure = LOOK["exposure"]
	env.tonemap_white = LOOK["white"]
	env.tonemap_agx_white = LOOK["agx_white"]
	env.tonemap_agx_contrast = LOOK["agx_contrast"]
	env.adjustment_enabled = true
	env.adjustment_contrast = LOOK["contrast"]
	env.adjustment_saturation = LOOK["saturation"]
	env.adjustment_color_correction = s_curve(LOOK["s_curve"]) if forward_plus else null

	RenderingServer.directional_shadow_atlas_set_size(int(img["shadow_atlas"]), true)
	light.directional_shadow_mode = (DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS if int(img["shadow_splits"]) == 4
		else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS)


## Brume volumétrique `vol` ("off", "light", "full") : grille, portée et réglages ; aussi posée par le garde-fou de
## charge quand il passe la brume « full » en « light » (load_guard.gd, lot PF1).
static func apply_volumetric(env: Environment, vol: String, forward_plus: bool) -> void:
	env.volumetric_fog_enabled = forward_plus and VOLUMETRIC.has(vol)
	if env.volumetric_fog_enabled:
		RenderingServer.environment_set_volumetric_fog_volume_size(int(VOLUMETRIC[vol]["grid"]), VOLUMETRIC_DEPTH)
		RenderingServer.environment_set_volumetric_fog_filter_active(true)
		env.volumetric_fog_length = VOLUMETRIC[vol]["length_m"]
		env.volumetric_fog_anisotropy = VOLUMETRIC[vol]["anisotropy"]
		env.volumetric_fog_ambient_inject = VOLUMETRIC_AMBIENT_INJECT


## Occlusion ambiante et filtre des ombres du soleil de la qualité d'image : partie d'apply_image que le style
## « dessin animé » repose seule à son changement (style_outline.gd, lot CS4 : occlusion coupée, ombres nettes).
## Lot CS5 : `env` est celui du monde classique, même pendant une run Cyber-Rogue (qui a le sien).
static func apply_ao_shadows(img: Dictionary, env: Environment, forward_plus: bool) -> void:
	if env != null:
		var ssao := str(img["ssao"])
		env.ssao_enabled = forward_plus and AO_QUALITY.has(ssao)
		if env.ssao_enabled:
			RenderingServer.environment_set_ssao_quality(AO_QUALITY[ssao], bool(img["ao_half_size"]), 0.5, 2, 50.0,
				300.0)
	# Le filtre doux de Compatibility tire un bruit différent à chaque image (grain qui scintille) :
	# ombres dures sans RenderingDevice, comme pour SSAO et SSIL.
	RenderingServer.directional_soft_shadow_filter_set_quality(SHADOW_FILTER[str(img["shadow_filter"])] if forward_plus
		else RenderingServer.SHADOW_QUALITY_HARD)


## Essais de rendu sur le PC (OPENRIDE_RENDER_DIAG, render_diag.gd) : qualité d'image du préréglage modifiée
## pour mesurer le coût d'un effet ou trouver celui qui dessine un défaut (coutures des flancs, 29 octobre ;
## coût de chaque effet, 5 novembre). Toute entrée `clé=valeur` dont la clé est une clé de la qualité d'image
## (`shadow_filter=high`, `glow=false`, 2.0.1) la remplace, au type de la clé ; s'y ajoutent les raccourcis
## `atlas`, `filtre`, `brume`, `lod_maillage` et les drapeaux `sans_…`. `diag` : texte des essais (tests),
## vide = la variable d'environnement. Sans essai : `img` inchangé.
static func diagnostic_image(img: Dictionary, diag: String = "") -> Dictionary:
	var d := RenderDiag.parse(diag if diag != "" else RenderDiag.text())
	var flags: PackedStringArray = d["flags"]
	var values: Dictionary = d["values"]
	var out := img.duplicate(true)
	var alias := {"atlas": "shadow_atlas", "filtre": "shadow_filter", "brume": "fog_volumetric",
		"lod_maillage": "mesh_lod_threshold"}
	for key in values:
		var k: String = alias.get(key, key)
		if not out.has(k):
			continue
		var v: String = values[key]
		match typeof(out[k]):
			TYPE_INT:
				out[k] = v.to_int()
			TYPE_FLOAT:
				out[k] = v.to_float()
			TYPE_BOOL:
				out[k] = v == "true"
			_:
				out[k] = v
	if "ombres_2_cascades" in flags:
		out["shadow_splits"] = 2
	if "sans_ssao" in flags:
		out["ssao"] = "off"
	if "sans_ssil" in flags:
		out["ssil"] = "off"
	if "sans_brume" in flags:
		out["fog_volumetric"] = "off"
	if "sans_glow" in flags:
		out["glow"] = false
	return out


## Suite des essais (OPENRIDE_RENDER_DIAG) sur la lumière et l'environnement : `sans_ombres`, `biais_ombres`
## (biais plus forts, acné d'ombre), `ombres_m=M` (portée des ombres), `brume_ambiante=F` (lumière ambiante
## injectée dans la brume volumétrique), `halo_niveaux=N` (N premiers niveaux du halo), contraste, ciel
## (liste complète dans render_diag.gd).
static func apply_diagnostic(light: DirectionalLight3D, env: Environment) -> void:
	var diag := RenderDiag.text()
	if diag == "":
		return
	if RenderDiag.has("sans_ombres"):
		light.shadow_enabled = false
	if RenderDiag.has("biais_ombres"):
		light.shadow_bias = 0.3
		light.shadow_normal_bias = 3.0
	light.directional_shadow_max_distance = RenderDiag.number("ombres_m", light.directional_shadow_max_distance)
	if RenderDiag.value("brume_ambiante") != "":
		env.volumetric_fog_ambient_inject = clampf(RenderDiag.number("brume_ambiante", 1.0), 0.0, 2.0)
	env.adjustment_contrast = RenderDiag.number("contraste", env.adjustment_contrast)
	env.adjustment_saturation = RenderDiag.number("saturation", env.adjustment_saturation)
	env.tonemap_agx_contrast = RenderDiag.number("agx_contraste", env.tonemap_agx_contrast)
	env.tonemap_exposure = RenderDiag.number("exposition", env.tonemap_exposure)
	if env.sky != null and RenderDiag.value("ciel") != "":
		var modes := {"automatic": Sky.PROCESS_MODE_AUTOMATIC, "quality": Sky.PROCESS_MODE_QUALITY,
			"incremental": Sky.PROCESS_MODE_INCREMENTAL, "realtime": Sky.PROCESS_MODE_REALTIME}
		env.sky.process_mode = modes.get(RenderDiag.value("ciel"), env.sky.process_mode)
	if env.sky != null and RenderDiag.value("ciel_radiance") != "":
		var sizes := {"32": Sky.RADIANCE_SIZE_32, "64": Sky.RADIANCE_SIZE_64, "128": Sky.RADIANCE_SIZE_128,
			"256": Sky.RADIANCE_SIZE_256}
		env.sky.radiance_size = sizes.get(RenderDiag.value("ciel_radiance"), env.sky.radiance_size)
	if RenderDiag.value("courbe_s") != "":
		env.adjustment_color_correction = s_curve(clampf(RenderDiag.number("courbe_s", 0.0), 0.0, 1.0))
	if RenderDiag.value("halo_niveaux") != "":
		var levels := int(RenderDiag.value("halo_niveaux"))
		for i in range(7):
			env.set_glow_level(i, 1.0 if i < levels else 0.0)
	if RenderDiag.value("soleil_brume") != "":
		env.fog_sun_scatter = clampf(RenderDiag.number("soleil_brume", 0.0), 0.0, 1.0)
	print("Diagnostic de rendu : ", diag)


static var _s_curves := {}


## Courbe en S de l'étalonnage (table de couleurs 1D, `adjustment_color_correction`) : ombres plus sombres,
## hautes lumières plus claires, milieu de gamme inchangé ; `strength` 0 = droite (aucun effet), 1 = smoothstep.
static func s_curve(strength: float) -> GradientTexture1D:
	if _s_curves.has(strength):
		return _s_curves[strength]
	var g := Gradient.new()
	var offsets := PackedFloat32Array()
	var colors := PackedColorArray()
	for i in range(17):
		var x := i / 16.0
		var y := lerpf(x, x * x * (3.0 - 2.0 * x), strength)
		offsets.append(x)
		colors.append(Color(y, y, y))
	g.offsets = offsets
	g.colors = colors
	var tex := GradientTexture1D.new()
	tex.gradient = g
	tex.width = 256
	_s_curves[strength] = tex
	return tex


## Distance de vue de la caméra : fin du brouillard du préréglage plus CAMERA_FAR_MARGIN.
static func camera_far_m(preset_name: String) -> float:
	return QualityPresets.fog_end_m(preset_name) * (1.0 + CAMERA_FAR_MARGIN)


## Début et fin du brouillard de profondeur (m) pour le préréglage, avec ou sans terrain.
static func fog_range(preset_name: String, has_terrain: bool) -> Dictionary:
	var end_m := QualityPresets.fog_end_m(preset_name)
	if has_terrain:
		return {"begin": end_m * FOG_BEGIN_FRACTION, "end": end_m}
	var flat_end := minf(float(FOG_FLAT["end"]), end_m)
	return {"begin": minf(float(FOG_FLAT["begin"]), flat_end * FOG_BEGIN_FRACTION), "end": flat_end}


## `fog_end_factor` (atmosphere_model.gd, lot U10) rapproche début et fin dans l'air humide (1 = préréglage).
static func apply_fog(env: Environment, preset_name: String, has_terrain: bool,
		horizon_color: Color = FOG_COLOR, theme_fog_density: float = 0.0, fog_end_factor: float = 1.0) -> void:
	var fog := fog_range(preset_name, has_terrain)
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_light_color = horizon_color
	env.fog_density = 1.0
	env.fog_depth_begin = fog["begin"] * fog_end_factor
	env.fog_depth_end = fog["end"] * fog_end_factor
	env.fog_depth_curve = 1.0
	env.fog_sky_affect = FOG_SKY_AFFECT
	env.volumetric_fog_sky_affect = FOG_SKY_AFFECT
	if env.volumetric_fog_enabled:
		env.volumetric_fog_density = volumetric_density(preset_name, theme_fog_density)
		env.volumetric_fog_albedo = horizon_color


## Densité de la brume volumétrique : celle du niveau du préréglage, ou celle du thème si elle est plus forte.
static func volumetric_density(preset_name: String, theme_fog_density: float) -> float:
	var vol := str(QualityPresets.image(preset_name)["fog_volumetric"])
	if not VOLUMETRIC.has(vol):
		return 0.0
	var diag_factor := clampf(RenderDiag.number("brume_densite", 1.0), 0.0, 4.0)   # essais seulement
	return maxf(float(VOLUMETRIC[vol]["density"]), theme_fog_density) * diag_factor


## Brume de la météo (Lot P17, `fog_boost` de weather_model.gd, 0 à 1) : rapproche le brouillard en
## profondeur posé par `apply_fog` (début et fin `base` en m). À `fog_boost` = 1, le brouillard
## commence à MIST_BEGIN_M et est plein à MIST_END_M ; 0 redonne `base`. La brume volumétrique, si elle
## est active, s'épaissit avec : densité `vol_base` × (1 + MIST_VOLUMETRIC_GAIN × `fog_boost`).
const MIST_BEGIN_M := 20.0
const MIST_END_M := 450.0
const MIST_VOLUMETRIC_GAIN := 3.0


static func weather_fog_range(base: Vector2, fog_boost: float) -> Vector2:
	var b := clampf(fog_boost, 0.0, 1.0)
	var end := lerpf(base.y, minf(base.y, MIST_END_M), b)
	var begin := minf(lerpf(base.x, MIST_BEGIN_M, b), end * 0.5) if b > 0.0 else base.x
	return Vector2(begin, end)


static func apply_weather_fog(env: Environment, base: Vector2, fog_boost: float, vol_base: float = 0.0) -> void:
	var r := weather_fog_range(base, fog_boost)
	env.fog_depth_begin = r.x
	env.fog_depth_end = r.y
	if env.volumetric_fog_enabled and vol_base > 0.0:
		env.volumetric_fog_density = vol_base * (1.0 + MIST_VOLUMETRIC_GAIN * clampf(fog_boost, 0.0, 1.0))
