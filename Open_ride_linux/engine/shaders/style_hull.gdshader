shader_type spatial;
// Coque de contour du style « dessin animé » (lot CS3, style_outline.gd) : le maillage est redessiné un peu
// gonflé le long de ses normales, faces avant retirées, en couleur de trait. Il ne reste visible que le liseré
// qui dépasse de la silhouette. Posé en `material_overlay` sur les pièces des cyclistes et des bots (normales
// lissées) : leur trait tient dans les trois qualités, y compris là où les contours d'écran sont fondus.
// L'épaisseur suit la distance (trait d'environ `width_px` pixels), bornée en mètres.
render_mode unshaded, cull_front, shadows_disabled, fog_disabled;

uniform float width_px = 1.6;
uniform float min_m = 0.004;
uniform float max_m = 0.035;
uniform vec3 line_color : source_color = vec3(0.06, 0.07, 0.10);

void vertex() {
	float dist = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
	// Taille d'un pixel à cette distance : 2 d tan(fov / 2) / hauteur, tan(fov / 2) = 1 / PROJECTION_MATRIX[1][1]
	float px_m = 2.0 * dist / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	VERTEX += NORMAL * clamp(width_px * px_m, min_m, max_m);
}

void fragment() {
	ALBEDO = line_color;
}
