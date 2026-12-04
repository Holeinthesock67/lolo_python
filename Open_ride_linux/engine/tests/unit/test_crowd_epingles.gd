extends SceneTree

## Spectateurs posés sur le sol dans les lacets (3 décembre 2026, contrôle final plan C : spectateurs de 6 cols enfouis
## ou en l'air près des sommets, jusqu'à +3,00 m au relief ×1,0 et +5,15 m au relief ×1,5 au Stelvio). Montée en
## lacets synthétique, comme les traces compilées (points tous les 10 m, cap lissé sur 3 points comme
## pipeline._heading), épingles de 4 à 14 m de rayon à 9 % : chaque spectateur est comparé au sol visible tel que le
## contrôle du sol le lit (copie de test_herbe_route.gd `_visible_ground` : coupe qui passe par le point), aux reliefs
## ×1,0 et ×1,5 ; l'ancienne pose (coupe de l'échantillon du spectateur) est mesurée pour montrer le défaut.
## Lancement : godot --headless --path engine --script res://tests/unit/test_crowd_epingles.gd

const RouteDataScript := preload("res://scripts/route_data.gd")
const CrowdModel := preload("res://scripts/crowd_model.gd")
const RoadsideGround := preload("res://scripts/roadside_ground.gd")
const RoadBuilder := preload("res://scripts/road_builder.gd")

## Seuils du contrôle du sol (test_herbe_route.gd).
const FOOT_AIR_TOL_M := 0.01
const FOOT_BURIED_MAX_M := 0.06
const DS_M := 10.0

var _failures := 0
var _checked := 0
var _route


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _init() -> void:
	call_deferred("_run")


## Montée en `legs` lacets de `leg_m` mètres reliés par des demi-tours de rayon `radius`, à `grade` %, rééchantillonnée
## tous les DS_M mètres (cordes), cap moyen sur 3 points.
static func make_switchbacks(radius: float, grade: float, legs: int, leg_m: float):
	var pts := [Vector2.ZERO]
	var p := Vector2.ZERO
	var dir := Vector2(0, -1)
	for l in range(legs):
		for i in range(int(leg_m)):
			p += dir
			pts.append(p)
		var turn := 1.0 if l % 2 == 0 else -1.0
		var center := p + Vector2(-dir.y, dir.x) * radius * turn
		var a0 := (p - center).angle()
		var n := int(ceil(PI * radius))
		for i in range(1, n + 1):
			var a := a0 + turn * PI * float(i) / float(n)
			pts.append(center + Vector2(cos(a), sin(a)) * radius)
		p = pts[pts.size() - 1]
		dir = -dir
	var acc := [0.0]
	for i in range(1, pts.size()):
		acc.append(acc[i - 1] + (pts[i] - pts[i - 1]).length())
	var rs := []
	var target := 0.0
	var j := 0
	while target <= acc[acc.size() - 1]:
		while j < pts.size() - 2 and acc[j + 1] < target:
			j += 1
		var u: float = (target - acc[j]) / maxf(acc[j + 1] - acc[j], 1e-9)
		rs.append((pts[j] as Vector2).lerp(pts[j + 1], clampf(u, 0.0, 1.0)))
		target += DS_M
	var raw := []
	for i in range(rs.size()):
		var a: Vector2 = rs[maxi(i - 1, 0)]
		var b: Vector2 = rs[mini(i + 1, rs.size() - 1)]
		raw.append(atan2(b.x - a.x, -(b.y - a.y)))
	var cols := {"lat": [], "lon": [], "alt_m": [], "x": [], "z": [], "grade_pct": [], "heading_deg": []}
	for i in range(rs.size()):
		var sx := 0.0
		var sy := 0.0
		for k in range(maxi(i - 1, 0), mini(i + 2, rs.size())):
			sx += sin(raw[k])
			sy += cos(raw[k])
		cols["lat"].append(46.5)
		cols["lon"].append(10.4)
		cols["alt_m"].append(2000.0 + grade / 100.0 * i * DS_M)
		cols["x"].append(rs[i].x)
		cols["z"].append(rs[i].y)
		cols["grade_pct"].append(grade)
		cols["heading_deg"].append(fposmod(rad_to_deg(atan2(sx, sy)), 360.0))
	var nn: int = cols["x"].size()
	var d := {"version": "1.0", "ds_m": DS_M, "n": nn, "length_m": float(nn - 1) * DS_M, "type": "open"}
	d.merge(cols)
	var r = RouteDataScript.new()
	r.load_route_dict(d)
	return r


## Terrain affiché : 30 cm sous le point de route le plus proche (terrain abaissé sous la chaussée).
func _ground(x: float, z: float) -> float:
	return _route.display_y(_route.alt_m[_route.nearest_index(x, z)]) - 0.3


## Copie de test_herbe_route.gd `_visible_ground` (référence du contrôle du sol, AXIS_SEARCH_M = 15, pas de 0,25 m).
static func _reference_ground(ground_at: Callable, route, s: float, p: Vector3) -> float:
	var best := INF
	var d := INF
	var road_y := 0.0
	var t := maxf(0.0, s - 15.0)
	while t <= minf(route.length_m, s + 15.0):
		var a: Vector3 = route.sample_point(t)
		var h := deg_to_rad(route.sample_heading_deg(t))
		var v := Vector2(p.x - a.x, p.z - a.z)
		var along := absf(v.dot(Vector2(sin(h), -cos(h))))
		var across := absf(v.dot(Vector2(cos(h), sin(h))))
		if along < best and across < 20.0:
			best = along
			d = across
			road_y = a.y
		t += 0.25
	return maxf(float(ground_at.call(p.x, p.z)), RoadsideGround.road_surface_y(road_y, d, RoadBuilder.ROAD_WIDTH_M * 0.5))


## Écart du pied à la référence : [plus en l'air, plus enfoncé, nombre en l'air, nombre enfouis].
func _gaps(spectators: Array, g: Callable, key: String = "pos") -> Array:
	var out := [-INF, -INF, 0, 0]
	for sp in spectators:
		var p: Vector3 = sp[key]
		var gap := p.y - _reference_ground(g, _route, float(sp["s"]), p)
		out[0] = maxf(out[0], gap)
		out[1] = maxf(out[1], -gap)
		if gap > FOOT_AIR_TOL_M:
			out[2] += 1
		elif -gap > FOOT_BURIED_MAX_M:
			out[3] += 1
	return out


func _run() -> void:
	var g := Callable(self, "_ground")
	var half := RoadBuilder.ROAD_WIDTH_M * 0.5
	var old_worst := 0.0
	for radius in [4.0, 6.0, 10.0, 14.0]:
		for k in [1.0, 1.5]:
			_route = make_switchbacks(radius, 9.0, 6, 120.0)
			_route.relief_k = k
			var climbs := [{"start_s": 0.0, "summit_s": _route.length_m, "length_m": _route.length_m, "dir": 1}]
			var cm = CrowdModel.new()
			cm.configure(_route, climbs, {}, true, 0, RoadBuilder.ROAD_WIDTH_M, g)
			var gp := _gaps(cm.spectators, g)
			_check(cm.spectators.size() > 200 and gp[2] == 0 and gp[3] == 0,
				"lacets de %.0f m de rayon, relief ×%.1f : %d spectateurs, appui le plus haut %+.2f m, le plus enfoncé %.2f m ; %d en l'air, %d enfouis" % [
				radius, k, cm.spectators.size(), gp[0], gp[1], gp[2], gp[3]])
			# Ancienne pose : sol de la coupe de l'échantillon du spectateur (avant le 3/12)
			var old := []
			for sp in cm.spectators:
				var p: Vector3 = sp["pos"]
				var smp: Dictionary = _route.sample(float(sp["s"]))
				var hd := deg_to_rad(float(smp["heading_deg"]))
				var axis := Vector3(smp["x"], smp["y"], smp["z"])
				old.append({"s": sp["s"], "pos": RoadsideGround.on_ground(g, p, axis, Vector3(cos(hd), 0.0, sin(hd)), half)})
			var go := _gaps(old, g)
			old_worst = maxf(old_worst, maxf(go[0], go[1]))
	_check(old_worst > 0.5, "l'ancienne pose (coupe de l'échantillon) s'écarte de %.2f m du sol visible dans les épingles : le test voit le défaut" % old_worst)
	print("test_crowd_epingles : %d vérifications, %d échecs" % [_checked, _failures])
	quit(0 if _failures == 0 else 1)
