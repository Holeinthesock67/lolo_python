shader_type spatial;
// Contours d'écran du style « dessin animé » (lot CS3, style_outline.gd) : quad plein écran posé devant la caméra,
// trait sombre là où la profondeur des pixels voisins rompt (silhouettes), fondu au loin. Avec
// `#define OUTLINE_NORMALS` (variante de medium et high), les ruptures de normale tracent aussi les arêtes
// (toits, murs, talus). Sans elle (low), le tampon des normales n'est pas demandé à Godot : il coûtait 2 à 3 ms
// sur la GTX 1060 (banc rCS0). Le quad ne lit jamais l'image : pas de copie d'écran.
render_mode unshaded, fog_disabled, depth_test_disabled, depth_draw_never, cull_disabled, shadows_disabled;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
#ifdef OUTLINE_NORMALS
uniform sampler2D normal_tex : hint_normal_roughness_texture, filter_nearest;
#endif
uniform float thickness = 1.25;      // épaisseur du trait en pixels
uniform float fade_m = 350.0;        // distance où le trait a disparu
uniform float strength = 0.85;       // opacité du trait
uniform vec3 line_color : source_color = vec3(0.06, 0.07, 0.10);

void vertex() {
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

float linear_depth(vec2 uv, mat4 inv_projection) {
	float d = texture(depth_tex, uv).r;
	vec4 p = inv_projection * vec4(uv * 2.0 - 1.0, d, 1.0);
	return -p.z / p.w;
}

void fragment() {
	vec2 px = thickness / VIEWPORT_SIZE;
	vec2 o[4] = {vec2(px.x, 0.0), vec2(-px.x, 0.0), vec2(0.0, px.y), vec2(0.0, -px.y)};
	float dc = linear_depth(SCREEN_UV, INV_PROJECTION_MATRIX);
	float dsum = 0.0;
	float dmin = dc;
#ifdef OUTLINE_NORMALS
	vec3 nc = texture(normal_tex, SCREEN_UV).xyz * 2.0 - 1.0;
	float ndiff = 0.0;
#endif
	for (int i = 0; i < 4; i++) {
		float di = linear_depth(SCREEN_UV + o[i], INV_PROJECTION_MATRIX);
		dsum += di;
		dmin = min(dmin, di);
#ifdef OUTLINE_NORMALS
		vec3 ni = texture(normal_tex, SCREEN_UV + o[i]).xyz * 2.0 - 1.0;
		ndiff = max(ndiff, 1.0 - dot(nc, ni));
#endif
	}
	// Laplacien de la profondeur rapporté à la distance : pas de faux trait sur la route vue en rasant
	float edge = smoothstep(0.02, 0.06, abs(dsum - 4.0 * dc) / max(dmin, 0.1));
#ifdef OUTLINE_NORMALS
	edge = max(edge, smoothstep(0.35, 0.7, ndiff) * step(dc, 5000.0));
#endif
	edge *= 1.0 - smoothstep(fade_m * 0.4, fade_m, dmin);
	ALBEDO = line_color;
	ALPHA = edge * strength;
}
