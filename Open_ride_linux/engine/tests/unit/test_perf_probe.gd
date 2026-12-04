extends SceneTree

## Tests unitaires sans écran de la sonde de performance (perf_probe.gd, lot X13).
## Lancement : godot --headless --path engine --script res://tests/unit/test_perf_probe.gd

const PerfProbe := preload("res://scripts/perf_probe.gd")
const EngineArgs := preload("res://scripts/engine_args.gd")
const PerfBudget := preload("res://tests/perf_budget.gd")

var _failures := 0
var _checked := 0


func _check(cond: bool, msg: String) -> void:
	_checked += 1
	if cond:
		print("[OK] ", msg)
	else:
		_failures += 1
		printerr("[ÉCHEC] ", msg)


func _init() -> void:
	var empty: Dictionary = PerfProbe.frame_stats([])
	_check(empty["fps"] == 0.0 and empty["frame_p99_ms"] == 0.0, "aucune image : tout à 0")

	var times: Array = []
	for i in 99:
		times.append(16.0)
	times.append(50.0)
	var st: Dictionary = PerfProbe.frame_stats(times)
	_check(absf(st["fps"] - 100.0 / 1.634) < 0.01, "images/s = nombre d'images / durée (%.2f)" % st["fps"])
	_check(st["frame_p50_ms"] == 16.0 and st["frame_max_ms"] == 50.0, "p50 16 ms, max 50 ms")
	_check(st["frame_p99_ms"] == 50.0, "p99 prend l'image lente sur 100")

	var line: String = PerfProbe.csv_line({"t_s": 1.0, "fps": 59.94, "draw_calls": 120, "preset": "low"})
	var cells := line.split(";")
	_check(cells.size() == PerfProbe.COLUMNS.size(), "une cellule par colonne (%d)" % cells.size())
	_check(cells[0] == "1.00" and cells[PerfProbe.COLUMNS.find("fps")] == "59.94" and cells[PerfProbe.COLUMNS.find("draw_calls")] == "120",
		"nombres écrits (réels à 2 décimales)")
	_check(cells[PerfProbe.COLUMNS.find("gpu_ms")] == "" and cells[cells.size() - 1] == "low", "colonne absente vide, préréglage en fin")
	# Lot EC10 (revue E12-51) : phase, force et rafale du vent écrites chaque seconde (wind_phase_check.py)
	var wl: String = PerfProbe.csv_line({"wind_phase": 1234.5, "wind_strength": 0.42, "wind_gust": 0.3, "preset": "low"})
	var wind_cells := wl.split(";")
	_check(wind_cells[PerfProbe.COLUMNS.find("wind_phase")] == "1234.50" and wind_cells[PerfProbe.COLUMNS.find("wind_strength")] == "0.42"
		and wind_cells[PerfProbe.COLUMNS.find("wind_gust")] == "0.30", "colonnes du vent écrites (lot EC10)")

	var rc: Dictionary = PerfProbe.render_counters()
	var keys_ok := true
	for k in ["draw_calls", "objects", "primitives", "vram_mb", "texture_mb", "buffer_mb", "static_mb", "nodes"]:
		keys_ok = keys_ok and rc.has(k) and PerfProbe.COLUMNS.has(k)
	_check(keys_ok and rc["static_mb"] > 0.0, "compteurs du rendu lus (mémoire statique %.1f Mo)" % rc["static_mb"])
	var wc: Dictionary = PerfProbe.world_counters(null)
	_check(wc["near_tiles"] == 0 and wc["trees"] == 0, "sans décor : compteurs du décor à 0")

	var args: Dictionary = EngineArgs.parse(PackedStringArray(["--perf-probe=~/sonde/a.csv"]))
	_check(args["perf_probe"] == OS.get_environment("HOME") + "/sonde/a.csv", "--perf-probe lu, ~ développé")
	_check(EngineArgs.parse(PackedStringArray())["perf_probe"] == "", "sonde inactive par défaut")

	# Écriture réelle : en-tête puis une ligne par seconde.
	var dir := OS.get_user_data_dir().path_join("test_perf_probe")
	var csv := dir.path_join("sonde.csv")
	var probe = PerfProbe.new()
	_check(probe.open(csv, null, "medium"), "fichier ouvert")
	probe.frame(0.016)
	_check(probe.rows_written == 0, "pas de ligne avant une seconde")
	probe._last_us -= PerfProbe.PERIOD_US
	probe.frame(0.020)
	probe.close()
	var text := FileAccess.get_file_as_string(csv)
	var lines := text.strip_edges().split("\n")
	_check(lines.size() == 2 and lines[0] == ";".join(PerfProbe.COLUMNS), "en-tête et une ligne écrits")
	_check(lines.size() == 2 and lines[1].ends_with(";medium") and lines[1].split(";")[PerfProbe.COLUMNS.find("fps")] == "55.56",
		"ligne : 2 images en 36 ms, 55.56 images/s")
	# Capture d'écran (lots X35 et PI1) : son coût mesuré est retiré de son image, le reste compte.
	var cs: Dictionary = PerfProbe.capture_stats([16.0, 16.0], [])
	_check(cs["capture"] == 0 and not cs.has("fps"), "sans capture : rien à corriger")
	probe = PerfProbe.new()
	_check(probe.open(csv, null, "low"), "fichier rouvert")
	for i in 10:
		probe.frame(0.016)
	probe.mark_capture(140.0)
	probe.frame(0.150)                 # 150 ms dont 140 de capture : 10 ms comptés
	probe.frame(0.016)
	probe.frame(0.016)
	probe.frame(0.016)
	probe._last_us -= PerfProbe.PERIOD_US
	probe.frame(0.016)
	probe.close()
	lines = FileAccess.get_file_as_string(csv).strip_edges().split("\n")
	var cells2 := lines[1].split(";") if lines.size() == 2 else PackedStringArray()
	var col := func(name: String) -> String: return cells2[PerfProbe.COLUMNS.find(name)] if cells2.size() == PerfProbe.COLUMNS.size() else "?"
	_check(col.call("capture") == "1" and col.call("capture_max_ms") == "150.00",
		"1 image de capture, 150 ms coût compris (%s, %s)" % [col.call("capture"), col.call("capture_max_ms")])
	_check(col.call("frame_max_ms") == "16.00" and col.call("frame_p99_ms") == "16.00",
		"p99 et pire image sans le coût de la capture (%s, %s)" % [col.call("frame_p99_ms"), col.call("frame_max_ms")])
	_check(col.call("fps") == "40.11", "images/s avec le coût de la capture : 15 images en 374 ms (%s)" % col.call("fps"))
	# Gel tombé sur une capture (banc rPI1 : 3,9 s de shaders pendant une capture de 300 ms) : il reste compté.
	probe = PerfProbe.new()
	_check(probe.open(csv, null, "low"), "fichier rouvert (gel pendant une capture)")
	for i in 3:
		probe.frame(0.016)
	probe.mark_capture(300.0)
	probe.frame(3.9)
	probe._last_us -= PerfProbe.PERIOD_US
	probe.frame(0.016)
	probe.close()
	lines = FileAccess.get_file_as_string(csv).strip_edges().split("\n")
	var cells3 := lines[1].split(";") if lines.size() == 2 else PackedStringArray()
	var max3 := cells3[PerfProbe.COLUMNS.find("frame_max_ms")] if cells3.size() == PerfProbe.COLUMNS.size() else "?"
	_check(max3 == "3600.00", "gel de 3,9 s pendant une capture de 300 ms : 3 600 ms comptés (%s)" % max3)
	var sac0 := FileAccess.get_file_as_string(csv.get_base_dir().path_join("saccades.csv")).strip_edges().split("\n")
	_check(sac0.size() >= 2 and sac0[-1].split(";")[4] == "inconnue" and sac0[-1].split(";")[5].begins_with("capture  300.0"),
		"saccade du gel : la capture n'en est pas la cause, elle reste listée (%s)" % sac0[-1])
	# Saccades et démarrage (lot X15).
	_check(not PerfProbe.active, "sonde fermée : inactive")
	PerfProbe.mark("tuile", "near:0:0", 50.0)
	PerfProbe.task("osm", "3", 80.0)
	_check(PerfProbe._steps.is_empty() and PerfProbe._tasks.is_empty(), "sans sonde, mark et task ne retiennent rien")
	var t_calls := Time.get_ticks_usec()
	for i in 10000:
		PerfProbe.mark("tuile", "near:0:0", 1.0)
	var per_call_us := float(Time.get_ticks_usec() - t_calls) / 10000.0
	print("mark sans sonde : %.2f µs par appel" % per_call_us)
	_check(PerfBudget.check("perf_probe_mark_off", per_call_us / 1000.0), "sans sonde, mark coûte moins de 20 µs (%.2f µs ; une dizaine d'appels par seconde)" % per_call_us)
	PerfProbe.mark_since("herbe", "40", Time.get_ticks_usec() - 90_000)
	_check(PerfProbe._steps.is_empty(), "sans sonde, mark_since ne retient rien")
	var sc: Dictionary = PerfProbe.saccade_cause([["tuile", "near:1:2", 12.0], ["arbres", "near:1:2", 30.5]], 60.0)
	_check(sc["cause"] == "arbres" and sc["steps"] == "tuile near:1:2 12.0 | arbres near:1:2 30.5",
		"cause : l'étape la plus longue (%s)" % sc["cause"])
	_check(PerfProbe.saccade_cause([["arbres", "near:1:2", 18.5]], 147.0)["cause"] == "inconnue",
		"étape de moins du quart de l'image : inconnue")
	_check(PerfProbe.saccade_cause([], 40.0)["cause"] == "inconnue"
		and PerfProbe.saccade_cause([["osm", "4", 9.0], ["capture", "", 30.0]], 40.0)["cause"] == "capture",
		"sans étape : inconnue ; capture du banc : une étape comme les autres")
	# Pire image (17/11) : cause « shaders » si des pipelines ont été compilés et qu'aucune étape n'explique l'image.
	_check(PerfProbe.saccade_cause([["osm", "4", 9.0]], 140.0, 3)["cause"] == "shaders"
		and PerfProbe.saccade_cause([["arbres", "1", 90.0]], 140.0, 3)["cause"] == "arbres"
		and PerfProbe.saccade_cause([["capture", "", 130.0]], 140.0, 3)["cause"] == "capture",
		"pipelines compilés sans étape qui explique : shaders ; étape longue et capture d'abord")
	_check(PerfProbe.saccade_cause([], 140.0, 0, 60.0)["cause"] == "scripts"
		and PerfProbe.saccade_cause([], 140.0, 0, 10.0)["cause"] == "inconnue",
		"scripts non notés (process_ms au moins le quart) : scripts ; sinon inconnue (rendu)")
	# Lot AC1 (à-coups de main, 21/11) : l'image qui suit une capture du banc est comptée avec la capture, sauf
	# si une étape à elle ou des shaders compilés l'expliquent.
	_check(PerfProbe.saccade_cause([], 70.0, 0, 290.0, true)["cause"] == "capture"
		and PerfProbe.saccade_cause([["arbres", "1", 50.0]], 70.0, 0, 0.0, true)["cause"] == "arbres"
		and PerfProbe.saccade_cause([], 70.0, 2, 0.0, true)["cause"] == "shaders",
		"image après une capture : capture ; étape longue et shaders d'abord")
	_check(PerfProbe.has_capture_step([["osm", "4", 1.0], ["capture", "", 277.0]])
		and not PerfProbe.has_capture_step([["osm", "4", 1.0]]), "étape capture repérée dans une image")
	# Temps d'image : Godot borne delta à 8 pas de physique (133 ms) ; le temps réel donne la vraie durée.
	_check(is_equal_approx(PerfProbe.frame_time_ms(0.1333, 1_000_000, 1_420_000), 420.0),
		"blocage de 420 ms, delta borné à 133 ms : 420 ms")
	_check(is_equal_approx(PerfProbe.frame_time_ms(0.016, 1_000_000, 1_015_000), 16.0)
		and is_equal_approx(PerfProbe.frame_time_ms(0.016, 0, 5_000_000), 16.0),
		"temps réel plus court que delta, ou première image : delta")
	_check(PerfProbe.pipeline_total() >= 0, "total des pipelines lisible (0 sous --headless)")
	probe = PerfProbe.new()
	_check(probe.open(csv, null, "low") and PerfProbe.active, "sonde rouverte : active")
	probe.route_ready()
	probe.distance_m = 1234.5
	PerfProbe.mark("tuile", "near:1:2", 40.0)
	probe.frame(0.045)                 # saccade due à la tuile
	probe.frame(0.016)                 # étapes déjà comptées : rien à signaler
	probe.frame(0.060)                 # saccade sans étape
	PerfProbe.mark_since("herbe", "1240", Time.get_ticks_usec() - 90_000)   # mise à jour de chaque image (04/11)
	probe.frame(0.110)                 # saccade due à l'herbe
	PerfProbe.task("arbres", "1:2", 7.25)
	for i in PerfProbe.PLAYABLE_FRAMES - 1:
		probe.frame(0.016)
	var started: bool = probe.startup_ms >= 0
	_check(not started, "9 images jouables : pas encore démarré")
	probe.frame(0.016)
	started = probe.startup_ms >= 0
	_check(started, "10 images de suite sous 33 ms : démarrage noté (%d ms)" % probe.startup_ms)
	probe._last_us -= PerfProbe.PERIOD_US
	probe.frame(0.016)
	probe.close()
	_check(not PerfProbe.active, "sonde refermée : inactive")
	var sac := FileAccess.get_file_as_string(dir.path_join("saccades.csv")).strip_edges().split("\n")
	_check(sac.size() == 4 and sac[0] == ";".join(PerfProbe.SACCADE_COLUMNS) and probe.saccades_written == 3, "trois saccades écrites")
	var s1 := sac[1].split(";") if sac.size() == 4 else PackedStringArray(["", "", "", "", "", ""])
	_check(s1[2] == "45.0" and s1[3] == "1234.5" and s1[4] == "tuile" and s1[5] == "tuile near:1:2 40.0",
		"saccade 1 : 45 ms à 1234,5 m, cause tuile (%s)" % sac[1] if sac.size() > 1 else "?")
	_check(sac.size() == 4 and sac[2].split(";")[4] == "inconnue", "saccade 2 sans étape : inconnue")
	var s3 := sac[3].split(";") if sac.size() == 4 else PackedStringArray(["", "", "", "", "", ""])
	_check(s3[4] == "herbe" and s3[5].begins_with("herbe 1240 "), "saccade 3 : cause herbe, notée par mark_since (%s)" % sac[-1])
	var tasks := FileAccess.get_file_as_string(dir.path_join("taches.csv")).strip_edges().split("\n")
	_check(tasks.size() == 2 and tasks[1].ends_with(";arbres;1:2;7.25"), "tâche de fond écrite à la seconde (%s)" % tasks[-1])
	_check(FileAccess.get_file_as_string(dir.path_join("demarrage.txt")).begins_with("Démarrage : première image jouable à "),
		"demarrage.txt écrit")
	# Lot AC1 : capture, image lente juste après (héritait des ~290 ms de la capture : « scripts »), puis une
	# image lente sans étape plus loin, qui garde sa cause.
	probe = PerfProbe.new()
	_check(probe.open(csv, null, "low"), "sonde rouverte pour les captures")
	probe.route_ready()
	probe.distance_m = 98.0
	probe.mark_capture(277.0)
	probe._frame_x15(299.0, 144.0, 0, 30.0)   # image de la capture
	probe._frame_x15(72.0, 72.0, 0, 295.0)    # image suivante : TIME_PROCESS encore celui de la capture
	probe._frame_x15(16.0, 16.0, 0, 20.0)     # image normale : seconde lecture de l'image suivante
	probe._frame_x15(60.0, 60.0, 0, 5.0)      # image lente sans capture avant elle
	probe._frame_x15(16.0, 16.0, 0, 5.0)
	probe.close()
	var sac_ac := FileAccess.get_file_as_string(dir.path_join("saccades.csv")).strip_edges().split("\n")
	var causes_ac := PackedStringArray()
	var proc_ac := PackedStringArray()
	for i in range(1, sac_ac.size()):
		causes_ac.append(sac_ac[i].split(";")[4])
		proc_ac.append(sac_ac[i].split(";")[8])
	_check(causes_ac == PackedStringArray(["capture", "capture", "inconnue"]),
		"capture, image suivante comptée avec elle, image lente plus loin gardée (%s)" % ",".join(causes_ac))
	_check(proc_ac.size() == 3 and proc_ac[1] == "20.0",
		"image après la capture : process_ms de sa propre lecture, pas celui de la capture (%s)" % ",".join(proc_ac))
	_pm3(csv, dir)
	_pm3_kinds()
	for f in ["saccades.csv", "taches.csv", "demarrage.txt"]:
		DirAccess.remove_absolute(dir.path_join(f))
	DirAccess.remove_absolute(csv)
	DirAccess.remove_absolute(dir)

	print("test_perf_probe : %d vérifications, %d échecs" % [_checked, _failures])
	quit(0 if _failures == 0 else 1)


## Lot PM3 : sortes de pipelines compilés, nommées ; 2D devenu visible.
func _pm3_kinds() -> void:
	var layer := Control.new()
	layer.name = "Hud"
	var a := Label.new()
	a.name = "Vitesse"
	var b := Label.new()
	b.name = "Courbes"
	b.visible = false
	layer.add_child(a)
	layer.add_child(b)
	var before: Dictionary = PerfProbe.visible_canvas(layer)
	_check(before.size() == 2, "visibles : le parent et l'étiquette montrée, pas la cachée (%d)" % before.size())
	b.visible = true
	var now: Dictionary = PerfProbe.visible_canvas(layer)
	_check(PerfProbe.newly_visible(before, now, 8) == ["Label Courbes <Hud"], "nouveau visible nommé (%s)" % str(PerfProbe.newly_visible(before, now, 8)))
	_check(PerfProbe.newly_visible({}, now, 1).size() == 2 and PerfProbe.newly_visible({}, now, 1)[1] == "+2",
		"au-delà de la limite : compté (%s)" % str(PerfProbe.newly_visible({}, now, 1)))
	layer.visible = false
	_check(PerfProbe.visible_canvas(layer).is_empty(), "parent caché : rien de visible")
	layer.free()
	_check(PerfProbe.pipeline_kinds([3, 5, 0, 0, 1], [4, 5, 2, 0, 1]) == ["canevas 1", "surface 2"],
		"sortes de pipelines : canevas et surface (%s)" % str(PerfProbe.pipeline_kinds([3, 5, 0, 0, 1], [4, 5, 2, 0, 1])))
	_check(PerfProbe.pipeline_kinds([1, 1, 1, 1, 1], [1, 1, 1, 1, 1]).is_empty(), "rien de compilé : aucune sorte")
	_check(PerfProbe.pipeline_counts().size() == PerfProbe.PIPELINE_KINDS.size(), "un nom par compteur")


## Lot PM3 : objets entrés dans la scène et évènements nommés dans les étapes de l'image lente.
func _pm3(csv: String, dir: String) -> void:
	var parent := Node3D.new()
	parent.name = "Portiques"
	var mesh := MeshInstance3D.new()
	mesh.name = "Panneau"
	parent.add_child(mesh)
	var anon := MeshInstance3D.new()
	parent.add_child(anon, true)
	_check(PerfProbe.describe(mesh) == "MeshInstance3D Panneau <Portiques", "ajout nommé : classe, nom, parent (%s)" % PerfProbe.describe(mesh))
	var anon_name := str(anon.name)
	_check(not PerfProbe.describe(anon).contains("@"), "nœud sans nom : pas de numéro de Godot (%s, nom %s)" % [PerfProbe.describe(anon), anon_name])
	var probe = PerfProbe.new()
	_check(probe.open(csv, null, "low"), "sonde rouverte (lot PM3)")
	var plain := Node.new()
	PerfProbe.note_added(plain)   # pas dessiné : ignoré
	plain.free()
	for i in 5:
		PerfProbe.note_added(mesh)
	PerfProbe.event("feux verts")
	probe._frame_x15(80.0, 80.0, 1, 5.0)
	probe._frame_x15(16.0, 16.0, 0, 5.0)
	PerfProbe.note_added(mesh)
	probe._frame_x15(70.0, 70.0, 1, 5.0)
	probe._frame_x15(16.0, 16.0, 0, 5.0)
	probe.close()
	var rows := FileAccess.get_file_as_string(dir.path_join("saccades.csv")).strip_edges().split("\n")
	_check(rows.size() == 3, "deux images lentes écrites (%d lignes)" % rows.size())
	if rows.size() == 3:
		var first := rows[1].split(";")
		var steps := first[5]
		_check(first[4] == "shaders", "cause « shaders » gardée (%s)" % first[4])
		_check(steps.count("ajout MeshInstance3D Panneau <Portiques 0.0") == PerfProbe.ADDED_PER_FRAME,
			"les %d premiers ajouts nommés (%s)" % [PerfProbe.ADDED_PER_FRAME, steps])
		_check(steps.contains("ajouts +2 0.0"), "le reste compté (%s)" % steps)
		_check(steps.contains("évènement feux verts 0.0"), "feux verts notés (%s)" % steps)
		var second := rows[2].split(";")[5]
		_check(second.count("ajout ") == 1 and not second.contains("ajouts"), "compte remis à zéro à chaque image (%s)" % second)
	# Branchement sur l'arbre (pendant _init, la vue racine n'a pas encore d'arbre : branché à la main).
	var live = PerfProbe.new()
	_check(live.open(csv, null, "low"), "sonde rouverte pour l'arbre")
	live.watch_tree(self)
	_check(node_added.is_connected(live._on_node_added), "ouverte : signal node_added de l'arbre branché")
	live.close()
	_check(not node_added.is_connected(live._on_node_added), "fermée : signal débranché")
	parent.free()
