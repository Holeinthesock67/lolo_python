extends SceneTree

## Tests sans écran des marques des segments et des arches de bonus (lot T8) : lecture de la couche
## `segments` par route_data.gd, modèle segment_markers_model.gd (panneaux, portiques, arches, fenêtre
## autour de la caméra, montées pour le décor) et affichage segment_markers.gd (nœuds, budget).
## Lancement : godot --headless --path engine --script res://tests/unit/test_segment_markers_model.gd

const RouteDataScript := preload("res://scripts/route_data.gd")
const Model := preload("res://scripts/segment_markers_model.gd")
const SegmentMarkers := preload("res://scripts/segment_markers.gd")
const LivingDecor := preload("res://scripts/living_decor.gd")
const ClimbTest := preload("res://tests/unit/test_climb_detector.gd")

const MAX_NODES := 50

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _flat(_s: float) -> float:
	return 0.0


func _init() -> void:
	call_deferred("_run")


func _summary(marks: Array) -> Array:
	var out := []
	for m in marks:
		out.append("%s@%d" % [m["kind"], int(round(float(m["s"])))])
	return out


func _run() -> void:
	_vectors()
	_demo_route()
	_without_layer_and_invalid()
	_loop_and_window()
	_render()
	print("test_segment_markers_model : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)


## Vecteurs partagés avec le core (ArchSchedule et lecture de powerups.toml, lots T6 et T8).
func _vectors() -> void:
	var doc = JSON.parse_string(FileAccess.get_file_as_string("res://tests/data/arch_schedule_vectors.json"))
	_check(typeof(doc) == TYPE_DICTIONARY, "vecteurs des arches lisibles")
	if typeof(doc) != TYPE_DICTIONARY:
		return
	var bad := []
	for case in doc["positions"]:
		var got := Model.arch_positions(float(case["every_m"]), float(case["length_m"]))
		var want := PackedFloat64Array()
		for p in case["positions"]:
			want.append(float(p))
		if got != want:
			bad.append("%s : %s" % [str(case), str(got)])
	_check(bad.is_empty(), "positions des arches identiques au core (%s)" % str(bad))
	bad = []
	for case in doc["files"]:
		var got := Model.arch_every_m_from_text(str(case["text"]))
		if absf(got - float(case["arch_every_m"])) > 1e-6:
			bad.append("%s → %s" % [str(case["text"]).c_escape(), str(got)])
	_check(bad.is_empty(), "arch_every_m de powerups.toml lu comme le core (%s)" % str(bad))
	_check(Model.arch_every_m_from_file("res://tests/data/absent_powerups.toml") == Model.DEFAULT_ARCH_EVERY_M,
		"sans fichier : une arche tous les 5 000 m")


## Parcours de démonstration : montée de 0 à 1 500 m (cat. 4), sprint de 2 860 à 3 290 m, 5 km.
func _demo_route() -> void:
	var route = RouteDataScript.new()
	_check(route.load_world_dir("res://demo/demo.world"), "demo.world chargé : " + route.load_error)
	_check(route.segments_present and route.segments.size() == 2
		and route.segments[0]["id"] == "climb1" and route.segments[1]["id"] == "sprint1",
		"couche segments lue : climb1 puis sprint1 (%s)" % str(route.segments))
	var marks: Array = Model.items(route, route.segments, 5000.0)
	var expect := ["start@0", "panel@15", "panel@500", "panel@1000", "finish@1500", "panel@1860",
		"panel@2360", "panel@2660", "start@2860", "finish@3290", "finish@5000"]
	_check(_summary(marks) == expect, "marques du parcours de démonstration (%s)" % str(_summary(marks)))
	var texts := {}
	for m in marks:
		if m["kind"] == "panel":
			texts[int(round(float(m["s"])))] = m["lines"]
	_check(texts.get(15) == ["Montée de 4e catégorie", "1,5 km à 3,6 %"],
		"pied de montée au départ : catégorie, longueur et pente (%s)" % str(texts.get(15)))
	_check(texts.get(500) == ["Sommet dans 1 km"] and texts.get(1000) == ["Sommet dans 500 m"],
		"sommet dans 1 km et 500 m")
	_check(texts.get(1860) == ["Sprint dans 1 km"] and texts.get(2360) == ["Sprint dans 500 m"]
		and texts.get(2660) == ["Sprint dans 200 m"], "sprint dans 1 km, 500 m et 200 m")
	var gantry: Dictionary = marks[0]
	_check(gantry["style"] == "route_start" and gantry["lines"] == ["Départ", "Montée 1 · 4e catégorie"]
		and gantry["type"] == "climb" and gantry["segment_id"] == "climb1",
		"départ du parcours fondu avec celui de la montée : titre, nom et catégorie (%s)" % str(gantry["lines"]))
	_check(marks[4]["style"] == "summit" and marks[4]["lines"] == ["Sommet", "Montée 1 · 4e catégorie"],
		"sommet de la montée (%s)" % str(marks[4]["lines"]))
	_check(marks[8]["style"] == "sprint_start" and marks[8]["lines"] == ["Sprint", "Sprint 1"]
		and marks[9]["style"] == "sprint_finish" and marks[9]["lines"] == ["Fin du sprint", "Sprint 1"],
		"départ et fin du sprint")
	_check(marks[10]["style"] == "route_finish" and marks[10]["lines"] == ["Arrivée"] and marks[10]["segment_id"] == "",
		"arrivée du parcours ouvert")
	_check(Model.gate_jingles(marks) == [{"s": 2860.0, "jingle": "jingle_start"}],
		"portiques sonores : départ du sprint (départ du parcours : début de séance) (%s)" % str(Model.gate_jingles(marks)))
	_check(marks.all(func(m): return m["kind"] != "panel" or int(m["side"]) == -1), "panneaux à gauche de la route")
	_check(Model.category_text("HC") == "hors catégorie" and Model.category_text("1") == "1re catégorie"
		and Model.category_text("3") == "3e catégorie", "noms des catégories")
	var climbs: Array = LivingDecor.climbs_of(route)
	_check(climbs.size() == 1 and float(climbs[0]["start_s"]) == 0.0 and float(climbs[0]["summit_s"]) == 1500.0
		and is_equal_approx(float(climbs[0]["summit_alt_m"]), float(route.sample(1500.0)["alt_m"]))
		and float(climbs[0]["max_km_grade_pct"]) >= float(climbs[0]["avg_grade_pct"]) - 0.5,
		"décor : montée prise dans la couche segments (%s)" % str(climbs))


func _without_layer_and_invalid() -> void:
	var plain = ClimbTest.make_route(12000.0, Callable(self, "_flat"))
	_check(not plain.segments_present and plain.segments.is_empty(), "route sans couche : aucun segment")
	_check(_summary(Model.items(plain, plain.segments, 5000.0)) == ["start@0", "arch@5000", "arch@10000", "finish@12000"],
		"route sans couche : départ, arches, arrivée")
	_check(_summary(Model.items(plain, plain.segments, 5000.0, false)) == ["arch@5000", "arch@10000"],
		"monde ouvert (sans portiques du parcours) : seulement les arches")
	_check(Model.items(plain, plain.segments, 0.0, false).is_empty(), "arch_every_m = 0 : aucune arche")
	_check(LivingDecor.climbs_of(plain).is_empty(), "décor : détection de climb_detector.gd sans couche")
	var good := {"version": "1.0", "segments": [
		{"id": "sprint1", "name": "Sprint", "type": "sprint", "s_start": 4000.0, "s_end": 4400.0, "extra": 1}]}
	_check(plain.load_segments_dict(good) and plain.segments.size() == 1, "champ inconnu ignoré")
	var cases := {
		"type inconnu": {"version": "1.0", "segments": [{"id": "a", "type": "descente", "s_start": 1.0, "s_end": 2.0}]},
		"hors du parcours": {"version": "1.0", "segments": [{"id": "a", "type": "climb", "s_start": 1.0, "s_end": 99000.0}]},
		"version": {"version": "2.0", "segments": []},
		"double": {"version": "1.0", "segments": [{"id": "a", "type": "climb", "s_start": 1.0, "s_end": 2.0},
			{"id": "a", "type": "sprint", "s_start": 3.0, "s_end": 4.0}]},
		"illisible": null,
	}
	for label in cases:
		var ok: bool = plain.load_segments_dict(cases[label])
		_check(not ok and plain.segments.is_empty() and not plain.segments_present and plain.segments_error != "",
			"couche invalide (%s) ignorée : %s" % [label, plain.segments_error])


func _loop_and_window() -> void:
	var loop = ClimbTest.make_route(5000.0, Callable(self, "_flat"))
	loop.type = "loop"   # boucle fictive (la route d'essai n'est pas fermée) : seules les positions comptent
	var ok: bool = loop.load_segments_dict({"version": "1.0", "segments": [
		{"id": "sprint1", "name": "Sprint", "type": "sprint", "s_start": 300.0, "s_end": 700.0}]})
	_check(ok, "boucle : couche lue")
	var marks: Array = Model.items(loop, loop.segments, 0.0)
	_check(_summary(marks) == ["start@0", "panel@100", "start@300", "finish@700", "panel@4300", "panel@4800"],
		"boucle : ligne et panneaux d'approche au tour précédent (%s)" % str(_summary(marks)))
	_check(marks[0]["style"] == "route_line" and marks[0]["lines"] == ["Départ · Arrivée"],
		"boucle : une seule ligne de départ et d'arrivée")
	_check(Model.gate_jingles(marks) == [{"s": 0.0, "jingle": "jingle_lap"}, {"s": 300.0, "jingle": "jingle_start"}],
		"boucle : la ligne sonne à chaque tour, le départ du sprint aussi")
	var merged = ClimbTest.make_route(5000.0, Callable(self, "_flat"))
	merged.type = "loop"
	merged.load_segments_dict({"version": "1.0", "segments": [
		{"id": "s1", "name": "Sprint final", "type": "sprint", "s_start": 4700.0, "s_end": 4990.0}]})
	var m2: Array = Model.items(merged, merged.segments, 0.0)
	_check(_summary(m2).count("start@0") == 1 and not _summary(m2).has("finish@4990")
		and m2[0]["lines"] == ["Départ · Arrivée", "Sprint final"],
		"boucle : sprint qui finit sur la ligne fondu avec elle (%s)" % str(_summary(m2)))
	var starts := Model.starts(marks)
	var seen := []
	for i in Model.window(starts, 4900.0, 5000.0, true):
		seen.append(_summary([marks[i]])[0])
	seen.sort()
	_check(seen == ["panel@100", "start@0", "start@300"], "fenêtre à cheval sur la ligne (%s)" % str(seen))
	var open_seen := Model.window(starts, 4700.0, 5000.0, false)
	_check(open_seen.size() == 1 and marks[open_seen[0]]["s"] == 4800.0,
		"parcours ouvert : pas de retour au départ (%s)" % str(open_seen))
	_check(Model.window(starts, 2500.0, 5000.0, true).is_empty(), "rien de proche : aucune marque")


func _render() -> void:
	var route = RouteDataScript.new()
	route.load_world_dir("res://demo/demo.world")
	var view = SegmentMarkers.new()
	root.add_child(view)
	view.set_route(route, 5000.0, 6.0)
	view.update(0.0, true)
	_check(_summary(view.shown()).size() == 2, "départ : portique et panneau de la montée (%s)" % str(_summary(view.shown())))
	view.update(2650.0, true)
	var shown := _summary(view.shown())
	shown.sort()
	_check(shown == ["panel@2660", "start@2860"], "avant le sprint : panneau des 200 m et portique (%s)" % str(shown))
	_check(view.active_node_count() > 0 and view.active_node_count() < MAX_NODES,
		"budget : %d nœuds actifs (moins de %d)" % [view.active_node_count(), MAX_NODES])
	view.direction = -1   # lot N22 : à rebours, les marques vers le départ sont « devant »
	view.update(3100.0, true)
	_check(_summary(view.shown()) == ["start@2860"], "à rebours : portique 240 m devant vers le départ (%s)" % str(_summary(view.shown())))
	view.direction = 1
	view.update(3100.0, true)
	_check(not _summary(view.shown()).has("start@2860"), "même endroit dans le sens du parcours : portique 240 m derrière, retiré")
	view.update(4500.0, true)
	_check(view.shown().is_empty() and view.active_node_count() == 0, "aucun segment proche : aucun nœud")
	var long = ClimbTest.make_route(12000.0, Callable(self, "_flat"))
	view.set_route(long, 5000.0, 6.0)
	view.update(4800.0, false)
	_check(view.shown().is_empty(), "arches cachées en ERG ou option « Bonus » coupée")
	view.update(4800.0, true)
	_check(_summary(view.shown()) == ["arch@5000"], "arche de bonus à 5 000 m")
	var arch: Node3D = view.get_children().filter(func(n): return not n.is_queued_for_deletion())[0]
	_check(absf(arch.global_position.x - float(long.sample(5000.0)["x"])) < 0.01, "arche posée sur la route")
	# Préchauffage (02/11) : une marque de chaque sorte sous la caméra, retirée après WARM_FRAMES images.
	var cam := Camera3D.new()
	root.add_child(cam)
	_check(view.warm_up(null) == 0 and view.warm_count() == 0, "préchauffage sans caméra : rien")
	var kinds := {}
	for m in view.marks:
		kinds["%s/%s" % [m["kind"], m.get("style", "")]] = true
	var n: int = view.warm_up(cam)
	_check(n == kinds.size() and n > 0 and view.warm_count() == n,
		"préchauffage : %d exemplaires, un par sorte de marque (%d)" % [n, kinds.size()])
	var warm: Node3D = cam.get_child(0)
	_check(warm.scale.x < 0.001 and warm.position.z < 0.0, "exemplaires minuscules, devant la caméra")
	var before: int = view.active_node_count()
	for i in SegmentMarkers.WARM_FRAMES - 1:
		view.update(4800.0, true)
	_check(view.warm_count() == n and view.active_node_count() == before,
		"exemplaires gardés %d images, hors budget des marques" % SegmentMarkers.WARM_FRAMES)
	view.update(4800.0, true)
	_check(view.warm_count() == 0 and warm.is_queued_for_deletion(), "exemplaires retirés ensuite")
	view.warm_up(cam)
	view.set_route(long, 5000.0, 6.0)
	_check(view.warm_count() == 0, "nouveau parcours : préchauffage précédent retiré")
	cam.queue_free()
	_two_faces(view)
	view.queue_free()
	_paced()


## Lot PM1 (sonde Alpe d'Huez du 30/11) : avec `paced`, rien n'est posé avant la fin du préchauffage, puis une
## marque par image ; une sorte jamais dessinée passe d'abord en exemplaire ; garde-fou sans préchauffage.
func _paced() -> void:
	var route = RouteDataScript.new()
	route.load_world_dir("res://demo/demo.world")
	var view = SegmentMarkers.new()
	view.paced = true
	root.add_child(view)
	var cam := Camera3D.new()
	root.add_child(cam)
	view.set_route(route, 5000.0, 6.0)
	for i in 5:
		view.update(0.0, true)
	_check(view.shown().is_empty(), "lot PM1 : rien de posé avant le préchauffage")
	var n: int = view.warm_up(cam)
	for i in SegmentMarkers.WARM_FRAMES - 1:
		view.update(0.0, true)
	_check(n > 0 and view.warm_count() == n and view.shown().is_empty(),
		"lot PM1 : toujours rien pendant le préchauffage")
	view.update(0.0, true)
	_check(view.shown().size() == 1, "lot PM1 : une marque quand le préchauffage part (%d)" % view.shown().size())
	view.update(0.0, true)
	_check(view.shown().size() == 2, "lot PM1 : la suivante à l'image d'après (%d)" % view.shown().size())
	# Sorte jamais dessinée (monde ouvert : montée trouvée en roulant) : exemplaire d'abord, la vraie marque ensuite.
	view._warmed.erase(SegmentMarkers.kind_key(view.marks[view.marks.size() - 1]))
	var last: Dictionary = view.marks[view.marks.size() - 1]
	var s_last := float(last["s"]) - 50.0
	view.update(s_last, true)
	_check(view.warm_count() == 1 and not _summary(view.shown()).has("%s@%d" % [last["kind"], int(last["s"])]),
		"lot PM1 : sorte nouvelle, exemplaire devant la caméra d'abord (%d)" % view.warm_count())
	for i in SegmentMarkers.WARM_FRAMES + 3:
		view.update(s_last, true)
	_check(view.warm_count() == 0 and _summary(view.shown()).has("%s@%d" % [last["kind"], int(last["s"])]),
		"lot PM1 : puis la vraie marque (%s)" % str(_summary(view.shown())))
	# Garde-fou : préchauffage jamais demandé, marques posées au bout de HOLD_MAX_FRAMES images.
	view.set_route(route, 5000.0, 6.0)
	for i in SegmentMarkers.HOLD_MAX_FRAMES - 1:
		view.update(0.0, true)
	_check(view.shown().is_empty(), "lot PM1 : en attente du préchauffage")
	view.update(0.0, true)
	_check(view.shown().size() == 1, "lot PM1 : garde-fou au bout de %d images" % SegmentMarkers.HOLD_MAX_FRAMES)
	cam.queue_free()
	view.queue_free()


## Demi-tour (lot N17) : bandeau imprimé des deux côtés, dos du départ d'un parcours en ligne « Arrivée ».
func _two_faces(view) -> void:
	var gate: Node3D = view.build_mark({"kind": "start", "style": "sprint_start", "s": 0.0, "side": 0,
		"lines": ["Sprint", "Col du test · 2,0 km"]})
	var front := []
	var back := []
	for c in gate.get_children():
		if c is Label3D:
			((front if (c as Label3D).basis.z.z > 0.5 else back) as Array).append((c as Label3D).text)
	_check(front.size() == 2 and back == front and front[0] == "SPRINT",
		"bandeau à deux faces, même texte des deux côtés (%s / %s)" % [str(front), str(back)])
	gate.free()
	_check(SegmentMarkers.back_lines({"style": "route_start", "lines": ["Départ"]}) == ["Arrivée"]
		and SegmentMarkers.back_lines({"style": "route_line", "lines": ["Départ · Arrivée"]}) == ["Départ · Arrivée"],
		"dos du départ d'un parcours en ligne : « Arrivée » (fin de séance à rebours)")
