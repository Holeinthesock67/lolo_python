shader_type spatial;

// Marquages de la route (Lot P14), dessinés à partir des UV du ruban d'E1 : u en travers de 0 (bord gauche
// du bas-côté) à 1 (bord droit), v = s / v_repeat_m. À appliquer par P17 à la place de
// road_builder.make_material (ce lot ne touche pas road_builder.gd).
// - Ligne médiane discontinue : dash_m peints sur period_m (3 m sur 13 m), largeur line_w_m.
// - Bandes de rive continues à edge_inset_m du bord de la chaussée.
// - Chiffres des kilomètres restants peints sur la voie de droite (marks : s, chiffre), lisibles par le
//   cycliste qui arrive ; au plus 8 par tronçon. Lot N24 : chiffre négatif = montée du retour (après un
//   demi-tour), peint sur l'autre voie et tourné d'un demi-tour, lisible par le cycliste qui roule à rebours.
// Anticrénelage par fwidth : pas de scintillement des traits au loin. `wear` éclaircit et casse la
// peinture (0 : neuve).
// Lot P17 : `wetness` (météo de P8, 0 à 1) assombrit la chaussée mouillée et la rend plus brillante.
// Lot Y11 (chaussée, techniques A1 à A4, procédurales, sans texture) : grain de l'enrobé (gravillons de
// 4 cm et bosses de 25 cm) en faux relief et en teinte, effacé quand il devient plus fin qu'un pixel ;
// variation lente de teinte (25 m) et rapiéçages plus sombres et plus rugueux ; bandes de roulement
// plus lisses ; bas-côtés en gravillons et terre avec une limite irrégulière. `grain` règle le relief
// (0 : chaussée lisse d'avant Y11).
// Lot U22 (option « gravel ») : sur les portions non revêtues, le ruban porte COLOR = couleur de la surface du
// thème avec a = 1 − part non revêtue, et UV2.x = demi-largeur de la chaussée (ruban plus étroit, bords
// irréguliers). Sans ces tableaux (COLOR blanc opaque, UV2 nul) : la chaussée d'avant U22. Pas de peinture sur
// la terre ni le gravier ; grain plus gros (gravillons de 3 cm et cailloux de 12 cm) et teinte de la surface.
#include "res://shaders/surface_detail.gdshaderinc"
// COLOR (couleur sRGB de la surface, thème) est converti en linéaire avant d'être mêlé aux uniformes
// `source_color` (règle de couleur_srgb.gdshaderinc).
#include "res://shaders/couleur_srgb.gdshaderinc"
uniform vec3 road_color : source_color = vec3(0.29, 0.29, 0.30);
uniform vec3 line_color : source_color = vec3(0.95, 0.95, 0.95);
uniform float road_width_m = 6.0;
uniform float shoulder_m = 0.5;
uniform float v_repeat_m = 6.0;
uniform float dash_m = 3.0;
uniform float period_m = 13.0;
uniform float line_w_m = 0.12;
uniform float edge_w_m = 0.15;
uniform float edge_inset_m = 0.2;
uniform float wear : hint_range(0.0, 1.0) = 0.15;
uniform float wetness : hint_range(0.0, 1.0) = 0.0;
uniform vec2 marks[8];
uniform int mark_count = 0;
uniform float digit_len_m = 2.4;
uniform float digit_w_m = 1.2;
uniform float digit_lane_m = 1.5;     // centre du chiffre, à droite de l'axe
uniform float grain : hint_range(0.0, 2.0) = 1.0;
uniform vec3 shoulder_color : source_color = vec3(0.36, 0.33, 0.27);

const int SEG[10] = int[](0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F);

// Couverture d'un trait de demi-largeur half_w par le pixel (largeur aa) : 1 au centre dès qu'il couvre
// un pixel, s'estompe au lieu de scintiller quand il devient plus fin qu'un pixel.
float band(float x, float half_w, float aa) {
	return clamp((half_w - abs(x)) / aa + 0.5, 0.0, 1.0) * clamp(2.0 * half_w / aa, 0.0, 1.0);
}

float box(vec2 p, vec2 lo, vec2 hi) {
	return step(lo.x, p.x) * step(p.x, hi.x) * step(lo.y, p.y) * step(p.y, hi.y);
}

// Chiffre à sept segments dans le carré unité (u en travers, w le long ; w = 1 en haut, vers l'avant).
float digit_mask(int d, vec2 uv) {
	float t = 0.16;
	int m = SEG[clamp(d, 0, 9)];
	float o = 0.0;
	if ((m & 1) != 0) o = max(o, box(uv, vec2(0.0, 1.0 - t), vec2(1.0, 1.0)));
	if ((m & 2) != 0) o = max(o, box(uv, vec2(1.0 - t, 0.5), vec2(1.0, 1.0)));
	if ((m & 4) != 0) o = max(o, box(uv, vec2(1.0 - t, 0.0), vec2(1.0, 0.5)));
	if ((m & 8) != 0) o = max(o, box(uv, vec2(0.0, 0.0), vec2(1.0, t)));
	if ((m & 16) != 0) o = max(o, box(uv, vec2(0.0, 0.0), vec2(t, 0.5)));
	if ((m & 32) != 0) o = max(o, box(uv, vec2(0.0, 0.5), vec2(t, 1.0)));
	if ((m & 64) != 0) o = max(o, box(uv, vec2(0.0, 0.5 - t * 0.5), vec2(1.0, 0.5 + t * 0.5)));
	return o;
}

void fragment() {
	float total = road_width_m + 2.0 * shoulder_m;
	float lat = UV.x * total - total * 0.5;          // m, positif à droite
	float half_w = UV2.x > 0.0 ? UV2.x : road_width_m * 0.5;
	float unpaved = clamp(1.0 - COLOR.a, 0.0, 1.0);
	float s = UV.y * v_repeat_m;                       // m le long du parcours
	float aa_lat = max(fwidth(lat), 1e-4);
	float aa_s = max(fwidth(s), 1e-4);

	float paint = 0.0;
	// Ligne médiane discontinue
	float ph = mod(s, period_m);
	float dash = band(ph - dash_m * 0.5, dash_m * 0.5, aa_s);
	paint = max(paint, band(lat, line_w_m * 0.5, aa_lat) * dash);
	// Bandes de rive
	float edge = half_w - edge_inset_m - edge_w_m * 0.5;
	paint = max(paint, band(abs(lat) - edge, edge_w_m * 0.5, aa_lat));
	// Chiffres des kilomètres restants
	for (int i = 0; i < 8; i++) {
		if (i >= mark_count) break;
		float back = marks[i].y < 0.0 ? -1.0 : 1.0;   // -1 : montée du retour (lot N24), repère retourné
		vec2 uv = vec2((back * lat - (digit_lane_m - digit_w_m * 0.5)) / digit_w_m, back * (s - marks[i].x) / digit_len_m);
		if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) {
			paint = max(paint, digit_mask(int(abs(marks[i].y) + 0.5), uv));
		}
	}
	// Limite chaussée / bas-côté irrégulière (A4)
	vec2 p = vec2(lat, s);
	float edge_jitter = (sd_noise(vec2(s * 1.3, 3.1)) - 0.5) * 0.16;
	float on_road = 1.0 - smoothstep(-0.02, 0.02, abs(lat) - half_w - edge_jitter);
	// Hors chaussée (bas-côtés) : pas de peinture
	paint *= on_road * (1.0 - unpaved);
	// Usure : peinture éclaircie et cassée par plaques de 20 cm
	float worn = step(sd_cell_hash(floor(vec2(lat, s) * 5.0), 4u), wear * 0.6);
	paint *= (1.0 - worn) * (1.0 - 0.35 * wear);

	// Grain de l'enrobé (A1) : gravillons de 4 cm et bosses de 25 cm, effacés au loin
	float vis_fine = sd_visible(p, 0.04) * grain;
	float vis_mid = sd_visible(p, 0.25) * grain;
#ifdef STYLE_TOON
	// Dessin animé (lot CS5) : chaussée en aplat comme le sol (CS4). Gravillons, bosses et grain du gravier coupés ;
	// marquage, chiffres, rapiéçages, bandes de roulement et variation lente (plus douce) restent.
	vis_fine = 0.0;
	vis_mid = 0.0;
#endif
	vec2 peb = sd_pebbles(p / 0.04);
	float stone = 1.0 - smoothstep(0.15, 0.55, peb.x);
	float bumps = sd_noise(p / 0.25);
	// Variation lente (A2) et rapiéçages (A3)
	float macro = sd_noise(p / 25.0) - 0.5;
#ifdef STYLE_TOON
	macro *= 0.5;
#endif
	vec2 cell = floor(p / vec2(1.5, 5.0));
	vec2 in_cell = fract(p / vec2(1.5, 5.0)) - 0.5;
	vec2 half_size = vec2(0.15, 0.1) + sd_cell_hash2(cell, 5u) * vec2(0.2, 0.2);
	vec2 aa_cell = max(fwidth(in_cell), vec2(1e-4));
	vec2 inside = clamp((half_size - abs(in_cell)) / aa_cell + 0.5, 0.0, 1.0);
	float patch = step(sd_cell_hash(cell, 7u), 0.03) * inside.x * inside.y * on_road;
	// Bandes de roulement : deux par voie, à 0,8 m de part et d'autre du milieu de la voie
	float lane_off = abs(abs(lat) - road_width_m * 0.25);
	float track = (1.0 - smoothstep(0.25, 0.55, abs(lane_off - 0.8))) * on_road;

	float h = (stone * 0.004 * (0.6 + 0.8 * peb.y)) * vis_fine + bumps * 0.006 * vis_mid;
	h *= 1.0 - 0.7 * paint;
	NORMAL = sd_bump(NORMAL, VERTEX, h * (1.0 - 0.6 * patch));

	vec3 asphalt = road_color * (1.0 + macro * 0.12 - patch * 0.12 - track * 0.05);
	asphalt *= 1.0 + (peb.y - 0.5) * 0.35 * stone * vis_fine;
	vec3 verge = shoulder_color * (0.85 + 0.3 * peb.y * vis_fine) * (1.0 + macro * 0.2);
	// Terre ou gravier (U22) : teinte de la surface, grain plus gros et irrégulier
	vec2 grit = sd_pebbles(p / 0.03);
	float gravel_vis = sd_visible(p, 0.03);
	float cobble = sd_noise(p / 0.12);
#ifdef STYLE_TOON
	gravel_vis = 0.0;
	cobble = 0.5;
#endif
	vec3 unpaved_col = lineaire(COLOR.rgb) * (1.0 + (grit.y - 0.5) * 0.3 * gravel_vis + (cobble - 0.5) * 0.12 + macro * 0.15);
	asphalt = mix(asphalt, unpaved_col, unpaved);
	// Aspect de la chaussée par biome (lot SM2, UV2.y = 1) : le bas-côté se fond dans la piste, un peu plus sombre
	verge = mix(verge, unpaved_col * 0.92, clamp(UV2.y, 0.0, 1.0) * unpaved);
	vec3 base = mix(verge, asphalt, on_road);
	ALBEDO = mix(base, line_color, paint) * (1.0 - 0.45 * wetness);
	float rough = mix(0.97, mix(0.9 - 0.14 * track + 0.06 * patch, 0.97, unpaved), on_road);
	ROUGHNESS = mix(mix(rough, 0.7, paint), 0.3, wetness);
	// Terre et gravier sans reflet du ciel : au ras du sol, le reflet spéculaire par défaut (0,5) lavait la
	// surface en gris bleuté quelle que soit sa couleur (planches gravier v2 et v3 du 03/11).
	SPECULAR = mix(0.5, 0.08, unpaved * on_road * (1.0 - wetness));
}

// Style dessin animé (lot CS2) : éclairage à paliers, seulement dans la variante dessin animé de GraphicStyle.
#include "res://shaders/style_toon.gdshaderinc"
