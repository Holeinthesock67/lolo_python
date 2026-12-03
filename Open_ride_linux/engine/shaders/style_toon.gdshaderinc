// Style « dessin animé » (lot CS2, réglage `render.style`) : éclairage à paliers, commun à tous les shaders
// éclairés du décor, des véhicules et de la foule. N'existe que dans la variante compilée par
// GraphicStyle.variant() (`#define STYLE_TOON`) : sans la définition, ce fichier n'ajoute rien et le shader reste
// celui du style réaliste, au caractère près une fois le préprocesseur passé.
//
// Trois tons par lumière : ombre, demi-ton, lumière, avec un bord net entre eux (pas de dégradé). La lumière
// ambiante et le ciel restent ceux du jeu (ils ne passent pas par light()), d'où des ombres colorées et pas
// noires. Ombres portées du soleil à bord net (ATTENUATION en marche). Pas de reflet spéculaire : aplats.
#ifdef STYLE_TOON
// Part de la lumière au demi-ton et largeur du bord entre deux tons (en cosinus de l'angle à la lumière).
const float TOON_DEMI_TON = 0.55;
const float TOON_SEUIL_LUMIERE = 0.5;
const float TOON_BORD = 0.03;

void light() {
	float ndl = dot(NORMAL, LIGHT);
	float palier = smoothstep(0.0, TOON_BORD, ndl) * TOON_DEMI_TON
			+ smoothstep(TOON_SEUIL_LUMIERE, TOON_SEUIL_LUMIERE + TOON_BORD, ndl) * (1.0 - TOON_DEMI_TON);
	float ombre = LIGHT_IS_DIRECTIONAL ? smoothstep(0.45, 0.55, ATTENUATION) : ATTENUATION;
	DIFFUSE_LIGHT += palier * ombre * LIGHT_COLOR / PI;
}
#endif
