shader_type spatial;
// Contours d'écran du style « dessin animé » (lot CS3, style_outline.gd) : quad plein écran posé devant la caméra,
// trait sombre là où la profondeur des pixels voisins rompt (silhouettes), fondu au loin. Avec
// `#define OUTLINE_NORMALS` (variante de medium et high), les ruptures de normale tracent aussi les arêtes
// (toits, murs, talus). Sans elle (low), le tampon des normales n'est pas demandé à Godot : il coûtait 2 à 3 ms
// sur la GTX 1060 (banc rCS0). Le quad ne lit jamais l'image : pas de copie d'écran.
//
// Feuillage allégé (lot CS7, variante OUTLINE_NORMALS seulement) : le feuillage, l'herbe et les forêts lointaines
// de la variante dessin animé écrivent une rugosité nulle (tree_sway, tree_impostor). Sur ces pixels, ni arête de
// normale (les facettes d'un houppier restent lisibles par les paliers) ni lecture des quatre normales voisines ; à
// côté d'eux, il faut une rupture de profondeur plus franche (foliage_edge) : les touffes d'herbe et les feuilles
// d'un même arbre ne font plus de traits, les silhouettes des houppiers et des troncs restent. Le trait du feuillage
// s'efface aussi plus tôt (foliage_fade_m). Partout, un pixel sans trait est jeté (rien à mélanger).
render_mode unshaded, fog_disabled, depth_test_disabled, depth_draw_never, cull_disabled, shadows_disabled;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
#ifdef OUTLINE_NORMALS
uniform sampler2D normal_tex : hint_normal_roughness_texture, filter_nearest;
#endif
uniform float thickness = 1.25;      // épaisseur du trait en pixels
uniform float fade_m = 350.0;        // distance où le trait a disparu
uniform float strength = 0.85;       // opacité du trait
uniform vec3 line_color : source_color = vec3(0.06, 0.07, 0.10);
uniform bool lighten_foliage = true;           // faux : feuillage tracé comme le reste (essai contours_feuillage=plein)
uniform vec2 foliage_edge = vec2(0.10, 0.25);  // seuils du laplacien de profondeur près du feuillage (ailleurs 0,02-0,06)
uniform float foliage_fade_m = 150.0;          // distance où le trait du feuillage a disparu

void vertex() {
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

float linear_depth(vec2 uv, mat4 inv_projection) {
	float d = texture(depth_tex, uv).r;
	vec4 p = inv_projection * vec4(uv * 2.0 - 1.0, d, 1.0);
	return -p.z / p.w;
}

#ifdef OUTLINE_NORMALS
// Feuillage marqué (rugosité nulle) : canal w du tampon à 0 sur 8 bits. Vu au rendu (Godot 4.7.2) : w vaut la
// rugosité ; sol à 1, ciel vide à 0 (d'où la borne de 5 km dans fragment()). Les objets en mouvement, qui peuvent
// ranger 1 - w, ne sont pas du feuillage : seul 0 compte.
bool is_foliage(float w) {
	return w < 0.5 / 255.0;
}
#endif

void fragment() {
	vec2 px = thickness / VIEWPORT_SIZE;
	vec2 o[4] = {vec2(px.x, 0.0), vec2(-px.x, 0.0), vec2(0.0, px.y), vec2(0.0, -px.y)};
	float dc = linear_depth(SCREEN_UV, INV_PROJECTION_MATRIX);
	float dsum = 0.0;
	float dmin = dc;
	vec2 edge_lo_hi = vec2(0.02, 0.06);
	float fade = fade_m;
#ifdef OUTLINE_NORMALS
	vec4 nrc = texture(normal_tex, SCREEN_UV);
	vec3 nc = nrc.xyz * 2.0 - 1.0;
	float ndiff = 0.0;
	// Ciel (au-delà de 5 km) jamais marqué : la silhouette d'un houppier sur le ciel garde son trait au loin.
	bool leaf_c = lighten_foliage && dc < 5000.0 && is_foliage(nrc.w);
	bool leaf_near = leaf_c;
	if (leaf_c) {
		fade = min(fade_m, foliage_fade_m);
	}
#endif
	for (int i = 0; i < 4; i++) {
		float di = linear_depth(SCREEN_UV + o[i], INV_PROJECTION_MATRIX);
		dsum += di;
		dmin = min(dmin, di);
#ifdef OUTLINE_NORMALS
		if (!leaf_c) {
			vec4 nri = texture(normal_tex, SCREEN_UV + o[i]);
			ndiff = max(ndiff, 1.0 - dot(nc, nri.xyz * 2.0 - 1.0));
			leaf_near = leaf_near || (lighten_foliage && di < 5000.0 && is_foliage(nri.w));
		}
#endif
	}
#ifdef OUTLINE_NORMALS
	if (leaf_near) {
		edge_lo_hi = foliage_edge;
	}
#endif
	// Laplacien de la profondeur rapporté à la distance : pas de faux trait sur la route vue en rasant
	float edge = smoothstep(edge_lo_hi.x, edge_lo_hi.y, abs(dsum - 4.0 * dc) / max(dmin, 0.1));
#ifdef OUTLINE_NORMALS
	// Pas d'arête de normale sur le feuillage ni à son bord (rupture de normale feuille / sol ou feuille / tronc)
	if (!leaf_near) {
		edge = max(edge, smoothstep(0.35, 0.7, ndiff) * step(dc, 5000.0));
	}
#endif
	edge *= 1.0 - smoothstep(fade * 0.4, fade, dmin);
	if (edge * strength < 0.004) {
		discard;
	}
	ALBEDO = line_color;
	ALPHA = edge * strength;
}
