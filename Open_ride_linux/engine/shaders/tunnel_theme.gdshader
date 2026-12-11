shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

// Intérieur des tunnels à thème (lot TU1, « embellir les tunnels contre l'ennui », 10/12), sans texture : tout est
// calculé ici, rien n'agrandit le dépôt. Quatre thèmes fantaisie, un par tunnel (tunnel_mesh.gd `theme_of`) :
//   0 néon années 80 : grille, bandes néon le long des parois, anneaux qui défilent sous la voûte ;
//   1 aquarium : vitres sur une eau bleue, reflets du soleil dans l'eau, poissons qui nagent, bulles ;
//   2 hyperespace : nuit noire, étoiles étirées qui filent, nébuleuse ;
//   3 grotte de cristaux : facettes de roche, cristaux qui brillent et respirent.
// Entrées (tunnel_mesh.gd, sorte de nœud « tunnel_inner ») :
// - UV : (s, v) en mètres : s le long du tube, v le long du profil intérieur depuis le pied du piédroit gauche ;
// - UV2 : (P, graine) : longueur du profil intérieur (m), graine du tunnel (0 à 1) ;
// - COLOR.r : (thème + 0,5) / 8 ; COLOR.a : 1 dans le tube, 0 sur le tableau des portails (cadre lumineux de
//   l'entrée, vu de loin).
// `detail` (osm_streamer.gd, préréglage) : 0 low (motifs de base seulement), 1 medium, 2 high (tout).
// Les parois sont presque noires : la lumière du ciel n'y compte presque pas, ce sont les émissions qui éclairent.
// Couleurs écrites en sRGB, converties une fois (règle de couleur_srgb.gdshaderinc).

#include "res://shaders/couleur_srgb.gdshaderinc"

uniform int detail : hint_range(0, 2) = 2;
uniform float energy = 2.4;

float h21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

// Trait de demi-largeur w centré sur c, bord adouci d'un pixel.
float trait(float x, float c, float w) {
	float d = abs(x - c);
	float aa = fwidth(x) + 1e-4;
	return 1.0 - smoothstep(w, w + aa, d);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

// 0 néon années 80
void neon(float s, float v, float P, float seed, inout vec3 alb, inout vec3 em) {
	vec3 magenta = lineaire(vec3(1.0, 0.16, 0.75));
	vec3 cyan = lineaire(vec3(0.1, 0.9, 1.0));
	alb = lineaire(vec3(0.05, 0.03, 0.08));
	// Bandes néon : basses en cyan, hautes en magenta, faîte rose pâle
	em += cyan * (trait(v, 1.1, 0.05) + trait(v, P - 1.1, 0.05)) * 1.4;
	em += magenta * (trait(v, 3.6, 0.06) + trait(v, P - 3.6, 0.06)) * 1.4;
	em += lineaire(vec3(1.0, 0.7, 0.95)) * trait(v, 0.5 * P, 0.04);
	// Anneaux tous les 6 m sous la voûte, une vague de lumière les parcourt
	float k = floor(s / 6.0);
	float ring = trait(fract(s / 6.0), 0.5, 0.012) * step(3.6, v) * step(v, P - 3.6);
	float wave = 0.25 + 1.6 * pow(fract(k * 0.125 - TIME * 0.9 + seed), 6.0);
	em += mix(magenta, cyan, mod(k, 2.0)) * ring * wave;
	if (detail >= 1) {
		// Grille fine façon années 80
		float g = max(trait(fract(s / 2.0), 0.5, 0.01), trait(fract(v / 0.9), 0.5, 0.015));
		em += magenta * g * 0.08;
	}
}

// 1 aquarium
void aquarium(float s, float v, float P, float seed, inout vec3 alb, inout vec3 em) {
	float hgt = min(v, P - v);                 // hauteur le long de la paroi depuis le pied
	float d = clamp(hgt / (0.5 * P), 0.0, 1.0);  // 0 en bas, 1 au faîte
	vec3 water = mix(lineaire(vec3(0.0, 0.12, 0.3)), lineaire(vec3(0.15, 0.6, 0.78)), d);
	alb = water * 0.2;
	em += water * 0.55;
	if (detail >= 1) {
		// Reflets du soleil dans l'eau
		float c = sin(s * 1.7 + TIME * 1.3 + sin(v * 2.1 + TIME)) * sin(v * 1.9 - TIME * 1.1 + sin(s * 1.3));
		em += pow(abs(c), 8.0) * lineaire(vec3(0.5, 0.85, 0.95)) * (0.15 + 0.35 * d);
	}
	// Poissons : couloirs de 1,2 m de haut, un poisson possible tous les 4 m, vitesse et sens propres au couloir
	float j = floor(hgt / 1.2) + 10.0 * step(0.5 * P, v);
	float hj = h21(vec2(j, seed * 97.0));
	float spd = (0.6 + 1.6 * hj) * (hj < 0.5 ? -1.0 : 1.0);
	float x = s + TIME * spd;
	float cell = floor(x / 4.0);
	float h = h21(vec2(cell, j + seed * 31.0));
	float present = step(detail >= 1 ? 0.35 : 0.6, h);
	float cx = cell * 4.0 + 1.6 + 0.8 * fract(h * 7.3);   // poisson entier dans sa case de 4 m (queue comprise)
	float cv = (floor(hgt / 1.2) + 0.5) * 1.2 + (fract(h * 3.1) - 0.5) * 0.4;
	float scale = 0.7 + 0.6 * fract(h * 5.7);
	vec2 q = vec2((cx - x) * sign(spd), hgt - cv) / scale;
	vec2 e = q / vec2(0.45, 0.2);
	float body = step(dot(e, e), 1.0);
	float tail = step(q.x, -0.38) * step(-0.75, q.x) * step(abs(q.y), (-0.38 - q.x) * 0.9);
	float fish = present * max(body, tail);
	float pick = fract(h * 11.0);
	vec3 col = pick < 0.25 ? vec3(1.0, 0.45, 0.05) : pick < 0.5 ? vec3(1.0, 0.85, 0.1)
		: pick < 0.75 ? vec3(1.0, 0.35, 0.6) : vec3(0.25, 0.55, 1.0);
	// Rayure blanche du poisson-clown, œil noir
	float stripe = present * body * trait(q.x, 0.05, 0.06) * step(pick, 0.25);
	float eye = present * step(length(q - vec2(0.27, 0.05)), 0.05);
	vec3 fishc = mix(lineaire(col), vec3(1.0), stripe);
	alb = mix(alb, fishc * 0.6, fish);
	em = mix(em, fishc * 0.9, fish);
	em *= 1.0 - eye;
	if (detail >= 2) {
		// Bulles qui montent le long des parois
		float bc = floor(s / 0.9);
		float hb = h21(vec2(bc, 7.0 + step(0.5 * P, v) + seed * 13.0));
		float by = fract(TIME * (0.15 + 0.2 * hb) + hb) * 0.5 * P;
		vec2 bq = vec2(s - (bc + 0.5) * 0.9 - 0.15 * sin(TIME * 2.0 + hb * 6.0), hgt - by);
		float r = length(bq);
		em += step(0.8, hb) * trait(r, 0.06, 0.012) * vec3(0.8);
	}
	// Montants des vitres tous les 5 m et seuil en bas
	float frame = max(trait(fract(s / 5.0), 0.5, 0.008), step(hgt, 0.25));
	alb = mix(alb, lineaire(vec3(0.2, 0.22, 0.25)), frame);
	em *= 1.0 - frame;
}

// 2 hyperespace
void hyperspace(float s, float v, float P, float seed, inout vec3 alb, inout vec3 em) {
	alb = vec3(0.005);
	if (detail >= 1) {
		float n = vnoise(vec2(s * 0.04 + seed * 50.0, v * 0.25));
		em += mix(lineaire(vec3(0.2, 0.05, 0.4)), lineaire(vec3(0.05, 0.15, 0.45)), n) * n * 0.35;
	}
	// Étoiles étirées qui filent : une étoile possible par case de 6 m × 0,5 m
	float x = s + TIME * 32.0;
	vec2 cell = floor(vec2(x / 6.0, v / 0.5));
	float h = h21(cell + seed * 17.0);
	float sx = cell.x * 6.0 + 6.0 * fract(h * 13.0);
	float sv = (cell.y + 0.5) * 0.5 + (fract(h * 7.0) - 0.5) * 0.3;
	float len = 1.5 + 3.5 * fract(h * 3.0);
	float dx = x - sx;
	float along = step(0.0, dx) * (1.0 - smoothstep(0.0, len, dx));
	float thick = trait(v, sv, 0.012 + 0.01 * fract(h * 5.0));
	vec3 col = mix(vec3(1.0), lineaire(vec3(0.55, 0.75, 1.0)), fract(h * 9.0));
	em += step(detail >= 1 ? 0.45 : 0.65, h) * along * thick * col * 1.8;
	// Deux lignes bleues le long des parois
	em += lineaire(vec3(0.2, 0.5, 1.0)) * (trait(v, 0.6, 0.03) + trait(v, P - 0.6, 0.03)) * 0.9;
}

// 3 grotte de cristaux
void crystals(float s, float v, float P, float seed, inout vec3 alb, inout vec3 em) {
	vec2 p = vec2(s, v) * 0.9 + seed * 40.0;
	vec2 i = floor(p);
	vec2 f = fract(p);
	float d1 = 8.0;
	float d2 = 8.0;
	vec2 id = i;
	int r = 1;   // 9 cases même en low : coût négligeable, et une seule case donnait un damier
	for (int y = -r; y <= r; y++) {
		for (int x = -r; x <= r; x++) {
			vec2 g = vec2(float(x), float(y));
			vec2 o = vec2(h21(i + g), h21(i + g + 19.7));
			float d = length(g + o - f);
			if (d < d1) {
				d2 = d1;
				d1 = d;
				id = i + g;
			} else if (d < d2) {
				d2 = d;
			}
		}
	}
	float h = h21(id + 3.3);
	alb = lineaire(vec3(0.12, 0.08, 0.16)) * (0.5 + 0.6 * h);
	float pick = fract(h * 13.0);
	vec3 col = pick < 0.3 ? vec3(0.1, 0.95, 0.85) : pick < 0.6 ? vec3(1.0, 0.3, 0.8)
		: pick < 0.85 ? vec3(0.65, 0.35, 1.0) : vec3(0.7, 0.9, 1.0);
	col = lineaire(col);
	float lit = step(0.55, h);
	float breath = 0.55 + 0.45 * sin(TIME * 1.4 + h * 6.283);
	em += lit * col * breath * (1.0 - smoothstep(0.0, 0.7, d1)) * 1.3;
	if (detail >= 1) {
		em += lit * col * (1.0 - smoothstep(0.0, 0.05, d2 - d1)) * 0.8;   // arêtes des cristaux
	}
	alb = mix(alb, col * 0.4, lit * 0.6);
}

vec3 frame_color(float t) {
	return t < 0.5 ? vec3(1.0, 0.16, 0.75) : t < 1.5 ? vec3(0.1, 0.8, 1.0) : t < 2.5 ? vec3(0.75, 0.85, 1.0)
		: vec3(0.1, 0.95, 0.85);
}

void fragment() {
	float t = floor(COLOR.r * 8.0);
	float s = UV.x;
	float v = UV.y;
	// Valeurs propres au tunnel, arrondies : l'interpolation les fait varier un peu d'un pixel à l'autre, et le
	// hachage amplifiait ces écarts (poissons en confettis sur la première capture).
	float P = max(floor(UV2.x * 100.0 + 0.5) / 100.0, 1.0);
	float seed = floor(UV2.y * 4096.0 + 0.5) / 4096.0;
	vec3 alb = vec3(0.03);
	vec3 em = vec3(0.0);
	if (COLOR.a < 0.5) {
		// Tableau du portail : cadre lumineux de l'entrée, aux couleurs du thème
		alb = vec3(0.02);
		em = lineaire(frame_color(t)) * (0.8 + 0.2 * sin(TIME * 2.0));
	} else if (t < 0.5) {
		neon(s, v, P, seed, alb, em);
	} else if (t < 1.5) {
		aquarium(s, v, P, seed, alb, em);
	} else if (t < 2.5) {
		hyperspace(s, v, P, seed, alb, em);
	} else {
		crystals(s, v, P, seed, alb, em);
	}
	ALBEDO = alb;
	ROUGHNESS = 0.55;
	SPECULAR = 0.3;
	EMISSION = em * energy;
}
