extends SceneTree

## Tests unitaires sans écran des fonds d'ambiance `ambience_model.gd` (Lot P9, fonds des biomes : lot U11).
## Lancement : godot --headless --path engine --script res://tests/unit/test_ambience_model.gd

const AmbienceModel := preload("res://scripts/ambience_model.gd")
const QualityPresets := preload("res://scripts/quality_presets.gd")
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


func _neigh(forest: float, built: float, hour: float, extra: Dictionary = {}) -> Dictionary:
	var d := {"forest_share": forest, "built_share": built, "water_dist_m": INF, "water_kind": "",
		"alt_m": 300.0, "solar_hour": hour, "rain": 0.0, "wind_strength": 0.2, "paused": false}
	d.merge(extra, true)
	return d


func _loudest(vols: Dictionary) -> String:
	var best := ""
	var best_db := -1000.0
	for b in vols:
		if float(vols[b]) > best_db:
			best_db = float(vols[b])
			best = b
	return best


## Volumes stables après 30 s au même endroit.
func _settle(m, neigh: Dictionary, t0: float = 0.0) -> Dictionary:
	var v := {}
	for i in range(1800):
		v = m.evaluate(neigh, t0 + i / 60.0)
	return v


# Critère 2 : forêt, champ, eau, nuit
func _test_landscapes() -> void:
	var m = AmbienceModel.new()
	var forest := _settle(m, _neigh(0.8, 0.0, 12.0))
	_check(_loudest(forest) == "forest_birds", "forêt à 80 %%, jour : les oiseaux dominent (%s)" % _loudest(forest))
	m.reset()
	var field := _settle(m, _neigh(0.0, 0.0, 12.0))
	_check(_loudest(field) == "field_insects", "champ à midi : les insectes dominent (%s)" % _loudest(field))
	m.reset()
	var river := _settle(m, _neigh(0.0, 0.0, 12.0, {"water_dist_m": 20.0, "water_kind": "river"}))
	_check(float(river["water_flow"]) > -30.0, "rivière à 20 m : eau audible (%.1f dB)" % river["water_flow"])
	m.reset()
	var noon := float(AmbienceModel.new().targets(_neigh(0.8, 0.0, 12.0))["forest_birds"])
	var night := float(AmbienceModel.new().targets(_neigh(0.8, 0.0, 1.0))["forest_birds"])
	_check(night <= noon - 20.0, "nuit : oiseaux %.1f dB plus bas qu'à midi (≥ 20 dB)" % (noon - night))
	var t_night := AmbienceModel.new().targets(_neigh(0.0, 0.0, 1.0))
	_check(t_night["field_insects"] == AmbienceModel.SILENCE_DB, "insectes muets la nuit")
	var rainy := AmbienceModel.new().targets(_neigh(0.8, 0.0, 12.0, {"rain": 1.0}))
	_check(rainy["forest_birds"] < noon - 10.0 and rainy["rain"] > -20.0, "pluie : oiseaux plus bas, pluie audible")
	var high := AmbienceModel.new().targets(_neigh(0.0, 0.0, 12.0, {"alt_m": 2600.0, "wind_strength": 0.8}))
	_check(high["high_wind"] > -25.0 and high["high_wind"] > AmbienceModel.new().targets(_neigh(0.0, 0.0, 12.0))["high_wind"], "altitude : vent marqué (%.1f dB)" % high["high_wind"])
	var paused := m.evaluate(_neigh(0.8, 0.0, 12.0, {"paused": true}), 100.0)
	var all_silent := true
	for i in range(120):
		paused = m.evaluate(_neigh(0.8, 0.0, 12.0, {"paused": true}), 100.0 + i / 60.0)
	for b in paused:
		all_silent = all_silent and paused[b] == AmbienceModel.SILENCE_DB
	_check(all_silent, "en pause : tout au silence en 2 s")
	var themed = AmbienceModel.new()
	themed.set_theme({"ambience": {"volume": 0.0}})
	var t0 := themed.targets(_neigh(0.8, 0.5, 12.0, {"rain": 1.0, "water_dist_m": 5.0}))
	var none := true
	for b in t0:
		none = none and t0[b] == AmbienceModel.SILENCE_DB
	_check(none, "ambience.volume = 0 : tout muet")


# Critère 3 : jamais plus de `ambience_voices` fonds audibles
func _test_voices() -> void:
	for preset in ["low", "medium", "high"]:
		var m = AmbienceModel.new()
		m.voices = QualityPresets.living(preset)["ambience_voices"]
		var worst := 0
		var rich := _neigh(0.5, 0.4, 12.0, {"water_dist_m": 10.0, "water_kind": "river", "alt_m": 2400.0,
			"rain": 0.5, "wind_strength": 0.9})
		var t := 0.0
		for k in range(6):
			var n := rich if k % 2 == 0 else _neigh(0.9, 0.0, 12.0)
			for i in range(600):
				m.evaluate(n, t)
				t += 1.0 / 60.0
				worst = maxi(worst, m.audible_count())
		_check(worst <= m.voices, "%s : au plus %d fonds audibles (relevé %d)" % [preset, m.voices, worst])
	var two = AmbienceModel.new()
	two.voices = 2
	var most := 0
	for i in range(1200):
		two.evaluate(_neigh(0.5, 0.4, 12.0, {"water_dist_m": 10.0, "water_kind": "river", "rain": 0.5}), i / 60.0)
		most = maxi(most, two.audible_count())
	_check(most == 2, "2 voix pour 5 fonds possibles : 2 audibles (relevé %d)" % most)


# Essai vélo du 2 novembre : « le bruit des oiseaux en continu est pénible » ; chants par phrases.
func _test_bird_phrases() -> void:
	var on := 0
	var full := false
	var rest := 0.0
	var longest_rest := 0.0
	var steps := 0
	var t := 0.0
	while t < 180.0:
		var g := AmbienceModel.birds_gate(t)
		steps += 1
		if g > 0.0:
			on += 1
			rest = 0.0
		else:
			rest += 0.05
			longest_rest = maxf(longest_rest, rest)
		full = full or g >= 1.0
		t += 0.05
	var duty := float(on) / steps
	_check(duty > 0.15 and duty < 0.45, "oiseaux : chants %.0f %% du temps (15 à 45 %%)" % (duty * 100.0))
	_check(full and longest_rest >= 4.0, "oiseaux : phrases pleines et silences d'au moins 4 s (%.1f s)" % longest_rest)
	_check(AmbienceModel.birds_gate(37.3) == AmbienceModel.birds_gate(37.3), "oiseaux : tirage déterministe")
	_check(AmbienceModel.birds_phrase_db(-1.0) >= AmbienceModel.BIRD_REST_DB, "entre deux phrases : au plus 40 dB plus bas")


# Critère 4 : passage brusque de la forêt au champ, pas plus de 3 dB en 0,5 s
func _test_smooth() -> void:
	var m = AmbienceModel.new()
	var hist: Array = []
	var t := 0.0
	for i in range(1800):
		hist.append(m.evaluate(_neigh(1.0, 0.0, 12.0), t))
		t += 1.0 / 60.0
	for i in range(1800):
		hist.append(m.evaluate(_neigh(0.0, 0.0, 12.0), t))
		t += 1.0 / 60.0
	var worst := 0.0
	for i in range(1800 - 30, hist.size() - 30):
		for b in AmbienceModel.BEDS:
			var a := float(hist[i][b])
			var c := float(hist[i + 30][b])
			if a > AmbienceModel.SILENCE_DB and c > AmbienceModel.SILENCE_DB:
				worst = maxf(worst, absf(c - a))
	_check(worst <= 3.0, "forêt puis champ : variation max %.2f dB en 0,5 s (≤ 3 dB)" % worst)
	_check(float(hist[-1]["field_insects"]) > float(hist[-1]["forest_birds"]), "au champ, les insectes l'emportent ensuite")


# Critère 6 : cloches
func _test_bells() -> void:
	_check(AmbienceModel.bell_strikes(14.99, 15.01) == 3, "3 coups à 15 h")
	_check(AmbienceModel.bell_strikes(11.95, 12.02) == 12 and AmbienceModel.bell_strikes(23.99, 0.01) == 12,
		"12 coups à midi et à minuit")
	var none := true
	var h := 15.01
	while h < 15.99:
		none = none and AmbienceModel.bell_strikes(h, h + 0.01) == 0
		h += 0.01
	_check(none, "aucun coup hors de l'heure pleine")
	_check(AmbienceModel.bell_strikes(15.5, 14.0) == 0 and AmbienceModel.bell_strikes(NAN, 15.0) == 0,
		"horloge qui recule ou première lecture : rien")


func _test_describe_and_cost() -> void:
	var rider := Vector2(0, 0)
	var forest := PackedVector2Array([Vector2(-200, -200), Vector2(200, -200), Vector2(200, 0), Vector2(-200, 0)])
	var house := PackedVector2Array([Vector2(30, 30), Vector2(45, 30), Vector2(45, 45), Vector2(30, 45)])
	var river := {"kind": "river", "points": PackedVector2Array([Vector2(-300, 40), Vector2(300, 40)])}
	var d := AmbienceModel.describe(rider, [forest], [house], [river])
	_check(d["forest_share"] > 0.4 and d["forest_share"] < 0.65, "moitié en forêt : part %.2f" % d["forest_share"])
	_check(d["built_share"] > 0.0 and d["built_share"] < 0.1, "une maison : part bâtie %.2f" % d["built_share"])
	_check(is_equal_approx(d["water_dist_m"], 40.0) and d["water_kind"] == "river", "rivière à 40 m")
	var empty := AmbienceModel.describe(rider, [], [], [])
	_check(empty["forest_share"] == 0.0 and empty["water_dist_m"] == INF, "rien autour : aucune forêt, pas d'eau")
	var m = AmbienceModel.new()
	var n := _neigh(0.5, 0.2, 12.0, {"water_dist_m": 30.0, "water_kind": "stream"})
	var t0 := Time.get_ticks_usec()
	for i in range(5000):
		m.evaluate(n, i / 60.0)
	var ms := (Time.get_ticks_usec() - t0) / 1000.0 / 5000.0
	_check(PerfBudget.check("ambience_evaluate", ms), "evaluate : %.4f ms" % ms)


# --- Lot U11 : fonds propres aux biomes ---

func _default_theme() -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string("res://themes/default/theme.json"))


func _biome_model() -> Object:
	var m = AmbienceModel.new()
	m.set_theme(_default_theme())
	return m


# Critère 2 : tuile 100 % méditerranéenne, cigales en été à midi, muettes l'hiver
func _test_biome_seasons() -> void:
	var m = _biome_model()
	var summer := _neigh(0.0, 0.0, 12.0, {"biomes": {"mediterranean": 1.0}, "season": "summer"})
	var winter := _neigh(0.0, 0.0, 12.0, {"biomes": {"mediterranean": 1.0}, "season": "winter"})
	var gs := float(m.biome_gains(summer)["cicadas"])
	var gw := float(m.biome_gains(winter)["cicadas"])
	_check(gs > 0.5, "méditerranéen, été, midi : cigales %.2f (> 0,5)" % gs)
	_check(gw == 0.0 and m.targets(winter)["cicadas"] == AmbienceModel.SILENCE_DB, "méditerranéen, hiver : cigales muettes")
	var settled := _settle(m, summer)
	_check(float(settled["cicadas"]) > AmbienceModel.SILENCE_DB, "méditerranéen, été : cigales audibles (%.1f dB)" % settled["cicadas"])
	var night := float(m.biome_gains(_neigh(0.0, 0.0, 1.0, {"biomes": {"mediterranean": 1.0}, "season": "summer"}))["cicadas"])
	_check(night == 0.0, "méditerranéen, nuit : cigales muettes")
	var frogs_night := float(m.biome_gains(_neigh(0.0, 0.0, 23.0, {"biomes": {"wetland": 1.0}, "season": "spring"}))["frogs"])
	var frogs_noon := float(m.biome_gains(_neigh(0.0, 0.0, 12.0, {"biomes": {"wetland": 1.0}, "season": "spring"}))["frogs"])
	_check(frogs_night > frogs_noon and frogs_noon > 0.0, "zone humide : grenouilles plus fortes la nuit (%.2f contre %.2f)" % [frogs_night, frogs_noon])
	# Un fond par biome au moins : chaque fond de BIOME_BEDS est déclaré par un biome du thème par défaut
	var declared := {}
	for id in _default_theme()["biomes"]:
		var g: Dictionary = m.biome_gains(_neigh(0.0, 0.0, 12.0, {"biomes": {id: 1.0}, "season": "summer",
			"sea_dist_m": 10.0, "wind_strength": 1.0}))
		for bed in g:
			if float(g[bed]) > 0.0:
				declared[bed] = true
	_check(declared.size() == AmbienceModel.BIOME_BEDS.size(), "les %d fonds de biome sont déclarés par le thème (%d)" % [
		AmbienceModel.BIOME_BEDS.size(), declared.size()])


# Essai du 5/12 : pas de grillons ni de cigales en hiver, en haute montagne ou dans un biome froid
func _test_insects_winter_altitude() -> void:
	var m = _biome_model()
	var S := AmbienceModel.SILENCE_DB
	var plain := _neigh(0.0, 0.0, 12.0, {"biomes": {"temperate_grassland": 1.0}, "season": "summer"})
	var med := _neigh(0.0, 0.0, 12.0, {"biomes": {"mediterranean": 1.0}, "season": "summer"})
	_check(m.targets(plain)["field_insects"] > S and m.targets(med)["cicadas"] > S, "été en plaine : grillons et cigales audibles")
	var mid := _neigh(0.0, 0.0, 12.0, {"biomes": {"temperate_grassland": 1.0}, "season": "summer", "alt_m": 1350.0})
	_check(m.targets(mid)["field_insects"] < m.targets(plain)["field_insects"] and m.targets(mid)["field_insects"] > S,
		"1 350 m : grillons atténués, encore audibles")
	for alt in [1500.0, 2000.0, 2600.0]:
		var hi: Dictionary = m.targets(_neigh(0.0, 0.0, 12.0, {"biomes": {"temperate_grassland": 0.5, "mediterranean": 0.5},
			"season": "summer", "alt_m": alt}))
		_check(hi["field_insects"] == S and hi["cicadas"] == S, "%d m : grillons et cigales muets" % int(alt))
	for id in AmbienceModel.COLD_BIOMES:
		var cold: Dictionary = m.targets(_neigh(0.0, 0.0, 12.0, {"biomes": {id: 1.0}, "season": "summer", "alt_m": 300.0}))
		_check(cold["field_insects"] == S and cold["cicadas"] == S, "biome %s : grillons et cigales muets" % id)
	# Hiver du jeu de saisons (season_model, facteur `insects` 0) même si le thème dit « summer »
	var w = _biome_model()
	w.set_season({"insects": 0.0, "birds": 0.4})
	var tw: Dictionary = w.targets(med)
	var tp: Dictionary = w.targets(plain)
	_check(tw["cicadas"] == S and tp["field_insects"] == S, "hiver du jeu de saisons : grillons et cigales muets")
	_check(tw["waves"] == m.targets(med)["waves"] and tw["conifer_wind"] == m.targets(med)["conifer_wind"],
		"hiver : les autres fonds de biome ne changent pas")
	w.set_season({})
	_check(w.targets(med)["cicadas"] == m.targets(med)["cicadas"], "saisons coupées : cigales comme avant")


# Critère 3 : prairie tempérée, volumes identiques à P9
func _test_grassland_like_p9() -> void:
	var with_biome = _biome_model()
	var p9 = AmbienceModel.new()
	p9.set_theme({"ambience": _default_theme()["ambience"]})
	var same := true
	var t := 0.0
	for k in range(4):
		var base := _neigh(0.2 * k, 0.1 * k, 8.0 + 3.0 * k, {"water_dist_m": 30.0 + 20.0 * k, "water_kind": "river",
			"alt_m": 600.0 * k, "rain": 0.2 * k, "season": "summer"})
		var biome := base.duplicate()
		biome["biomes"] = {"temperate_grassland": 1.0}
		for i in range(300):
			var a: Dictionary = p9.evaluate(base, t)
			var b: Dictionary = with_biome.evaluate(biome, t)
			for bed in AmbienceModel.BEDS:
				same = same and is_equal_approx(float(a[bed]), float(b[bed]))
			t += 1.0 / 60.0
	_check(same, "prairie tempérée : volumes identiques à ceux de P9, sans fond de biome")


# Critère 4 : d'un biome à l'autre, aucun fond ne change de plus d'1/3 de son niveau plein par seconde
func _test_biome_crossfade() -> void:
	var m = _biome_model()
	m.voices = 8
	var tour := [{"boreal_forest": 1.0}, {"coast": 1.0}, {"mediterranean": 1.0}, {"jungle": 0.5, "wetland": 0.5},
		{"sand_desert": 1.0}, {"alpine": 1.0}, {"polar": 1.0}, {"volcanic": 1.0}, {"temperate_grassland": 1.0}]
	var hist: Array = []
	var t := 0.0
	for b in tour:
		var n := _neigh(0.3, 0.0, 12.0, {"biomes": b, "season": "summer", "sea_dist_m": 20.0, "wind_strength": 0.6})
		for i in range(600):
			hist.append(m.evaluate(n, t))
			t += 1.0 / 60.0
	var worst := 0.0
	var worst_bed := ""
	for i in range(hist.size() - 60):
		for bed in AmbienceModel.BEDS:
			var a := _lin(bed, float(hist[i][bed]))
			var c := _lin(bed, float(hist[i + 60][bed]))
			if absf(c - a) > worst:
				worst = absf(c - a)
				worst_bed = bed
	_check(worst <= 1.0 / 3.0 + 1e-3, "tour des biomes : variation max %.3f du niveau plein en 1 s (%s, ≤ 1/3)" % [worst, worst_bed])
	# Du plein au silence : 3 s au moins
	var f = _biome_model()
	var full := _neigh(0.0, 0.0, 12.0, {"biomes": {"coast": 1.0}, "season": "summer", "sea_dist_m": 0.0, "wind_strength": 1.0})
	var v := _settle(f, full)
	var t1 := 30.0
	var steps := 0
	while float(v["waves"]) > AmbienceModel.SILENCE_DB and steps < 3600:
		v = f.evaluate(_neigh(0.0, 0.0, 12.0, {"biomes": {"temperate_grassland": 1.0}}), t1)
		t1 += 1.0 / 60.0
		steps += 1
	_check(steps / 60.0 >= 3.0, "vagues : fondu de %.1f s du plein au silence (≥ 3 s)" % (steps / 60.0))


func _lin(bed: String, db: float) -> float:
	return 0.0 if db <= AmbienceModel.SILENCE_DB else pow(10.0, (db - float(AmbienceModel.BED_MAX_DB[bed])) / 20.0)


# Critère 5 : plafond de voix, fonds de biome compris
func _test_biome_voices() -> void:
	for preset in ["low", "medium", "high"]:
		var m = _biome_model()
		m.voices = QualityPresets.living(preset)["ambience_voices"]
		var worst := 0
		var t := 0.0
		var rich := _neigh(0.5, 0.3, 12.0, {"water_dist_m": 10.0, "water_kind": "river", "alt_m": 2400.0, "rain": 0.3,
			"wind_strength": 0.9, "sea_dist_m": 10.0, "season": "summer",
			"biomes": {"coast": 0.3, "mediterranean": 0.3, "alpine": 0.2, "wetland": 0.2}})
		for k in range(6):
			var n := rich if k % 2 == 0 else _neigh(0.0, 0.0, 12.0, {"biomes": {"jungle": 1.0}})
			for i in range(600):
				m.evaluate(n, t)
				t += 1.0 / 60.0
				worst = maxi(worst, m.audible_count())
		_check(worst <= m.voices, "%s, biomes mêlés : au plus %d fonds audibles (relevé %d)" % [preset, m.voices, worst])


# Mélange des biomes, rivage, repli sur le thème 1.x
func _test_biome_mix() -> void:
	var m = _biome_model()
	var g: Dictionary = m.biome_gains(_neigh(0.0, 0.0, 12.0, {"biomes": {"mediterranean": 0.5, "coast": 0.5},
		"season": "summer", "sea_dist_m": 0.0, "wind_strength": 1.0}))
	_check(is_equal_approx(float(g["cicadas"]), 0.5) and is_equal_approx(float(g["waves"]), 0.5),
		"moitié méditerranée, moitié littoral : cigales %.2f, vagues %.2f (0,5)" % [g["cicadas"], g["waves"]])
	var mixed: Dictionary = m.mix({"jungle": 0.5, "polar": 0.5})
	_check(is_equal_approx(float(mixed["volume"]), 0.7) and is_equal_approx(float(mixed["birds"]), 0.45),
		"volume et oiseaux pondérés par les biomes (%.2f, %.2f)" % [mixed["volume"], mixed["birds"]])
	var shore := []
	for d in [10.0, 200.0, 400.0, INF]:
		shore.append(float(m.biome_gains(_neigh(0.0, 0.0, 12.0, {"biomes": {"coast": 1.0}, "sea_dist_m": d,
			"wind_strength": 1.0}))["waves"]))
	_check(shore[0] == 1.0 and shore[1] > 0.0 and shore[1] < 1.0 and shore[2] == 0.0 and shore[3] == 0.0,
		"vagues selon la distance à la mer : %s" % str(shore))
	var t1 = AmbienceModel.new()
	t1.set_theme({"ambience": {"volume": 0.5, "layers": {"cicadas": 0.8, "inconnu": 1.0}}})
	_check(t1.mix({})["layers"] == {"cicadas": 0.8} and t1.mix({"mediterranean": 1.0})["layers"] == {"cicadas": 0.8},
		"thème 1.x : `ambience.layers` lu, fonds inconnus ignorés, repli des biomes sans entrée")
	var sea := {"kind": "sea", "area": true, "points": PackedVector2Array([Vector2(-500, 100), Vector2(500, 100),
		Vector2(500, 600), Vector2(-500, 600)])}
	var river := {"kind": "river", "points": PackedVector2Array([Vector2(-300, 40), Vector2(300, 40)])}
	var d := AmbienceModel.describe(Vector2.ZERO, [], [], [river, sea])
	_check(is_equal_approx(float(d["sea_dist_m"]), 100.0) and d["water_kind"] == "river",
		"mer à 100 m derrière une rivière à 40 m : sea_dist_m %.0f" % d["sea_dist_m"])
	var n := _neigh(0.5, 0.2, 12.0, {"water_dist_m": 30.0, "water_kind": "stream", "sea_dist_m": 50.0, "season": "summer",
		"biomes": {"coast": 0.4, "mediterranean": 0.3, "wetland": 0.2, "alpine": 0.1}})
	var t0 := Time.get_ticks_usec()
	for i in range(5000):
		m.evaluate(n, i / 60.0)
	var ms := (Time.get_ticks_usec() - t0) / 1000.0 / 5000.0
	_check(PerfBudget.check("ambience_evaluate", ms), "evaluate avec quatre biomes : %.4f ms" % ms)


func _init() -> void:
	_test_biome_seasons()
	_test_insects_winter_altitude()
	_test_grassland_like_p9()
	_test_biome_crossfade()
	_test_biome_voices()
	_test_biome_mix()
	_test_bird_phrases()
	_test_landscapes()
	_test_voices()
	_test_smooth()
	_test_bells()
	_test_describe_and_cost()
	print("test_ambience_model : %d vérifications, %d échecs" % [_checked, _failures])
	quit(0 if _failures == 0 else 1)
