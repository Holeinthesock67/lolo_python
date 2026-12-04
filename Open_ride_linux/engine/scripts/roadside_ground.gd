extends RefCounted

## Sol affiché sous les objets du bord de route (13/11 : « les bornes kilométriques lévitent »). Pas de
## class_name : charger par preload("res://scripts/roadside_ground.gd").
##
## Bornes, panneaux, torii, luminaires, balises, spectateurs et passants étaient posés à la hauteur de la
## chaussée décalée sur le côté. Or le terrain affiché est plus bas que la route à quelques mètres du bord :
## le compilateur et le terrain synthétique abaissent sous la chaussée toutes les cases de 10 m qu'elle touche
## (clear_road), le terrain descend sur le flanc aval, et le relief de séance (×2,5) multiplie l'écart. Mesuré
## sur les parcours de démonstration : 6 à 14 cm au relief réel, 15 à 35 cm au relief ×2,5, sous une borne
## de 58 cm de haut.
##
## Règle unique pour tous ces objets : leur pied est posé sur le sol visible (le plus haut du terrain affiché et
## du bas-côté ou du talus de la route, road_builder.gd), au point le plus bas de leurs appuis (une borne ou un
## poteau planté dans un talus a son pied aval enterré, jamais en l'air), enfoncé de FOOT_SINK_M. Sans couche terrain (pas de dossier de parcours), le sol est celui de la route : rien ne bouge.

const TerrainTiles := preload("res://scripts/terrain_tiles.gd")
const RoadBuilder := preload("res://scripts/road_builder.gd")

## Enfoncement du pied sous le sol affiché (m) : ni jour sous le socle, ni socle noyé.
const FOOT_SINK_M := 0.03
## Délai avant de relire une tuile absente (ms).
const MISSING_RETRY_MS := 2000


## Hauteur affichée du terrain en (x, z), comme world_streamer.gd la dessine, relief exagéré compris
## (`route.display_y`, lots Q2 et Y15) : tuile proche, sinon tuile lointaine abaissée de son `y_offset`
## (TerrainTiles.LEVELS, ajouté après l'exagération comme dans TerrainTiles.build_arrays), sinon altitude de la
## route la plus proche. Vide sans dossier de parcours. Chaque appel a son propre cache de tuiles : une fonction
## par fil. Monde ouvert (série W) : les tuiles s'écrivent pendant la séance ; une tuile absente est relue au
## plus tôt MISSING_RETRY_MS plus tard (sans cela, une tuile lue avant d'être écrite restait vide, et l'objet
## retombait à la hauteur de la route).
static func ground_fn(world_dir: String, route) -> Callable:
	if route == null or world_dir == "":
		return Callable()
	var cache := {}
	return func(x: float, z: float) -> float:
		for level in ["near", "far"]:
			var t := TerrainTiles.tile_of(level, x, z)
			var key := Vector3i(t.x, t.y, 0 if level == "near" else 1)
			var now := Time.get_ticks_msec()
			if not cache.has(key) or (cache[key][0].is_empty() and now - int(cache[key][1]) >= MISSING_RETRY_MS):
				cache[key] = [TerrainTiles.load_filled(world_dir, level, t.x, t.y, route) if level == "near" \
					else TerrainTiles.load_tile(world_dir, level, t.x, t.y), now]
			var h: PackedFloat32Array = cache[key][0]
			if h.is_empty():
				continue
			var y := TerrainTiles.mesh_height_at(h, level, t.x, t.y, x, z)
			if not is_nan(y):
				return route.display_y(y) + float(TerrainTiles.LEVELS[level]["y_offset"])
		return route.display_y(TerrainTiles.nearest_route_alt(route, x, z))


## Surface affichée de la chaussée et de ses abords à `d` mètres de l'axe (route à `road_y`, demi-largeur
## `half_m`), comme road_builder.gd la dessine : chaussée, bas-côté qui descend de SHOULDER_DROP_M, talus qui
## descend de SKIRT_DROP_M sur SKIRT_OUT_M ; -INF au-delà du talus.
static func road_surface_y(road_y: float, d: float, half_m: float) -> float:
	if d <= half_m:
		return road_y
	var outer := half_m + RoadBuilder.SHOULDER_WIDTH_M
	if d <= outer:
		return road_y - RoadBuilder.SHOULDER_DROP_M * (d - half_m) / RoadBuilder.SHOULDER_WIDTH_M
	if d <= outer + RoadBuilder.SKIRT_OUT_M:
		return road_y - RoadBuilder.SHOULDER_DROP_M - RoadBuilder.SKIRT_DROP_M * (d - outer) / RoadBuilder.SKIRT_OUT_M
	return -INF


## Sol visible en `p` près de l'axe `axis` (point de l'axe à la hauteur de la route, `right` horizontal
## unitaire vers la droite) : le plus haut du terrain affiché et de la surface de la route et de ses talus
## (le talus est enterré là où le terrain est au-dessus).
static func visible_ground_y(ground_at: Callable, p: Vector3, axis: Vector3, right: Vector3, half_m: float) -> float:
	var d := absf((p - axis).dot(right))
	return maxf(float(ground_at.call(p.x, p.z)), road_surface_y(axis.y, d, half_m))


## Hauteur du pied d'un objet posé en `xf` (repère du monde) dont les appuis sont `feet` (repère local), au bord
## de la route d'axe `axis` et de demi-largeur `half_m` : sol visible le plus bas sous les appuis, moins
## FOOT_SINK_M. Sans `ground_at` : hauteur de `xf` inchangée.
static func foot_y(ground_at: Callable, xf: Transform3D, axis: Vector3, right: Vector3, half_m: float,
		feet: PackedVector3Array = PackedVector3Array([Vector3.ZERO])) -> float:
	if not ground_at.is_valid():
		return xf.origin.y
	var y := INF
	for f in feet:
		y = minf(y, visible_ground_y(ground_at, xf * f, axis, right, half_m))
	if is_inf(y):
		return xf.origin.y
	return y - FOOT_SINK_M


## Comme `foot_y`, mais chaque appui est lu sur la coupe de la route qui passe par lui (abscisse s + son écart le
## long du cap), et non sur la coupe de l'objet (`s`) : la route monte ou descend entre deux appuis espacés le long
## du cap (une borne de 30 cm de profondeur sur une pente de 10 % : 3 cm, 7,5 cm au relief ×2,5), et le talus avec
## elle (23 novembre 2026 : borne km_2000 à 1 cm en l'air au relief ×2,5, banc de la pile monde ouvert ; le contrôle
## test_herbe_route.gd lit déjà la coupe qui passe par l'appui). Sans `ground_at` : hauteur de `xf` inchangée.
static func foot_y_on_route(ground_at: Callable, xf: Transform3D, route, s: float, half_m: float,
		feet: PackedVector3Array = PackedVector3Array([Vector3.ZERO])) -> float:
	if not ground_at.is_valid():
		return xf.origin.y
	var a0: Vector3 = route.sample_point(s)
	var h0 := deg_to_rad(route.sample_heading_deg(s))
	var fwd0 := Vector2(sin(h0), -cos(h0))
	var y := INF
	for f in feet:
		var p := xf * f
		var t := s + Vector2(p.x - a0.x, p.z - a0.z).dot(fwd0)
		if not route.is_loop():
			t = clampf(t, 0.0, route.length_m)
		var a: Vector3 = route.sample_point(t)
		var h := deg_to_rad(route.sample_heading_deg(t))
		y = minf(y, visible_ground_y(ground_at, p, a, Vector3(cos(h), 0.0, sin(h)), half_m))
	if is_inf(y):
		return xf.origin.y
	return y - FOOT_SINK_M


## Recherche de la coupe qui passe par un point (3 décembre 2026, contrôle final plan C : spectateurs de 6 cols
## enfouis ou en l'air près des sommets, jusqu'à +5,15 m au Stelvio au relief ×1,5). La route dessinée est faite de
## coupes tracées le long de la normale au cap (road_builder.gd) ; dans un virage, le point posé à `lateral` de
## l'axe sur la normale de SA coupe est aussi traversé par les coupes voisines, et la chaussée, le bas-côté et le
## talus visibles sous lui sont ceux de la coupe dont il est le plus près le long du cap (règle de
## test_herbe_route.gd, `_visible_ground`). Au creux d'une épingle serrée (rayon de quelques mètres, pas de 10 m
## du compilateur), plusieurs portions de la route, à des hauteurs différentes, passent par le même point.
const COUPE_SEARCH_M := 15.0       # demi-fenêtre de recherche autour de l'abscisse annoncée (comme le contrôle)
const COUPE_SEARCH_STEP_M := 0.25  # pas de la recherche (comme le contrôle)
const COUPE_ACROSS_MAX_M := 20.0   # coupe ignorée si le point est plus loin que ceci en travers
## Autre portion de la route qui passe aussi par le point (épingle) : à plus de COUPE_OTHER_M de la coupe gardée,
## à moins de COUPE_OTHER_ALONG_M le long de son cap, sur sa chaussée, son bas-côté ou son talus.
const COUPE_OTHER_M := 3.0
const COUPE_OTHER_ALONG_M := 0.5
## Écart de hauteur toléré entre la coupe gardée et une autre portion qui passe par le point.
const COUPE_AMBIGUOUS_M := 0.03


## Sol visible en `p` lu sur la coupe de la route qui passe par lui (écart le long du cap le plus petit à moins de
## COUPE_SEARCH_M de `s`), comme le contrôle du sol. NAN si une autre portion de la route passe aussi par `p` à une
## hauteur différente (creux d'une épingle) : aucun sol sûr, l'objet n'y est pas posé.
static func visible_ground_on_coupe(ground_at: Callable, route, s: float, p: Vector3, half_m: float) -> float:
	var reach := half_m + RoadBuilder.SHOULDER_WIDTH_M + RoadBuilder.SKIRT_OUT_M
	var best := INF
	var best_t := 0.0
	var d := INF
	var road_y := 0.0
	var near := []   # [t, y de la surface de la route en p] des coupes qui passent par p
	var t := maxf(0.0, s - COUPE_SEARCH_M)
	var t_end := minf(route.length_m, s + COUPE_SEARCH_M)
	while t <= t_end:
		var a: Vector4 = route.sample_xyzh(t)   # mêmes calculs que sample_point et sample_heading_deg, plus rapide
		var h := a.w
		var v := Vector2(p.x - a.x, p.z - a.z)
		var along := absf(v.dot(Vector2(sin(h), -cos(h))))
		var across := absf(v.dot(Vector2(cos(h), sin(h))))
		if along < best and across < COUPE_ACROSS_MAX_M:
			best = along
			best_t = t
			d = across
			road_y = a.y
		if along < COUPE_OTHER_ALONG_M and across <= reach:
			near.append([t, road_surface_y(a.y, across, half_m)])
		t += COUPE_SEARCH_STEP_M
	if is_inf(best):
		return float(ground_at.call(p.x, p.z))
	var own := road_surface_y(road_y, d, half_m)
	for c in near:
		if absf(float(c[0]) - best_t) > COUPE_OTHER_M and absf(float(c[1]) - own) > COUPE_AMBIGUOUS_M:
			return NAN
	return maxf(float(ground_at.call(p.x, p.z)), own)


## Point `pos` (un seul appui) posé sur le sol visible de la coupe qui passe par lui (`visible_ground_on_coupe`),
## enfoncé de FOOT_SINK_M ; Vector3(NAN, …) au creux d'une épingle. Sans `ground_at` : `pos` inchangé.
static func on_ground_coupe(ground_at: Callable, route, s: float, pos: Vector3, half_m: float) -> Vector3:
	if not ground_at.is_valid():
		return pos
	var y := visible_ground_on_coupe(ground_at, route, s, pos, half_m)
	if is_nan(y):
		return Vector3(NAN, NAN, NAN)
	return Vector3(pos.x, y - FOOT_SINK_M, pos.z)


## Point `pos` (un seul appui) posé sur le sol visible, même règle.
static func on_ground(ground_at: Callable, pos: Vector3, axis: Vector3, right: Vector3, half_m: float) -> Vector3:
	return Vector3(pos.x, foot_y(ground_at, Transform3D(Basis(), pos), axis, right, half_m), pos.z)
