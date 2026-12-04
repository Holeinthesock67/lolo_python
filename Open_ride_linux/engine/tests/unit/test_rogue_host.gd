extends SceneTree

## Tests sans écran de l'hôte de la scène du Cyber-Rogue (lot R10) : la scène apparaît quand `mode` vaut
## « ROGUE » et masque le monde classique ; une salle inconnue demande une resynchronisation (une fois par
## seconde) ; la salle reçue construit le ruban, les repères et le Firewall ; la sortie rend le monde
## classique intact (visibilité, environnement, caméra).
## Lancement : godot --headless --path engine --script res://tests/unit/test_rogue_host.gd

const Host := preload("res://scripts/rogue/rogue_host.gd")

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
	call_deferred("_run")


func _rogue(phase: String, room_id: int, s: float, gap: float = 100.0, windows: Array = []) -> Dictionary:
	return {"phase": phase, "room_id": room_id, "room_index": 1, "rooms_total": 4, "archetype": "diesel",
		"boss_phase": null, "s_room": s, "enemy_hp": 100.0, "enemy_hp_max": 100.0, "shield": 50.0, "shield_max": 50.0,
		"adrenaline": 0.0, "w_bal_j": 0.0, "w_prime_j": 20000.0, "posture": "FLUIDE", "firewall_gap_m": gap,
		"gold": 0, "windows": windows, "hack": null, "overheat": false, "loot_focus": null, "events": []}


func _room_msg(rid: int) -> Dictionary:
	var prof: Array = []
	for i in 30:
		prof.append([i * 10.0, 3.0 if i < 15 else 7.0])
	return {"type": "room", "v": 1, "room_id": rid, "part": 1, "parts": 1, "archetype": "diesel", "variant": "",
		"length_m": 300.0, "nominal_s": 60.0, "profile": prof,
		"markers": [{"kind": "arch", "s_m": 100.0, "len_m": 10.0, "param": null},
			{"kind": "tunnel", "s_m": 150.0, "len_m": 50.0, "param": null}], "next": null}


func _run() -> void:
	var main := Node3D.new()
	root.add_child(main)
	var terrain := Node3D.new()
	var sun := DirectionalLight3D.new()
	var cam := Camera3D.new()
	var we := WorldEnvironment.new()
	var classic_env := Environment.new()
	we.environment = classic_env
	for n in [terrain, sun, cam, we]:
		main.add_child(n)
	cam.make_current()
	var host = Host.new()
	var classic := [terrain, sun, null]
	var sim := {"mode": "SIM", "rogue": null}
	_check(not host.update(sim, main, classic, we, cam, "low", 0.0) and not host.is_active(), "mode SIM : pas de scène du Cyber-Rogue")
	_check(terrain.visible and sun.visible and cam.current, "monde classique visible")
	# préchauffage (lot Y20) : la scène entre dès l'écran d'attente du départ, ruban plat et repères devant la caméra
	var wait := {"mode": "ROGUE", "rogue": null, "start_wait": {"phase": "cadence"}}
	_check(not host.update(wait, main, classic, we, cam, "low", 90.0) and host.is_active(), "attente du départ : scène créée")
	_check(host.scene.warm_count() == 8 + 6 and host.scene.ribbon.mesh != null and host.scene.ribbon.visible,
			"attente du départ : un repère de chaque sorte, un ennemi par archétype et un bout de ruban (préchauffage)")
	var guided := 0
	for n in host.scene._warm_markers:
		if n.find_children("*", "Label3D", true, false).size() > 0:
			guided += 1
	# Toutes les sortes étiquetées (l'onde du Firewall n'a pas d'étiquette).
	_check(guided == preload("res://scripts/rogue/marker_guides.gd").TAG_TOKENS.size(), "attente du départ : guides des repères (étiquette, zone Z, portique) préchauffés (lot R22)")
	_check(host.scene.hud_view.visible and host.scene.hud_view.banner.visible and host.scene.hud_view.holo.text != "",
			"attente du départ : hologramme, jauges et bandeau du HUD préchauffés")
	_check(not terrain.visible, "attente du départ : monde classique déjà masqué")
	host.update({"mode": "ROGUE", "rogue": null}, main, classic, we, cam, "low", 91.0)
	_check(host.is_active(), "fin de l'attente sans état de run : scène préchauffée gardée")
	host.update({"mode": "ROGUE", "rogue": null}, main, classic, we, cam, "low", 91.0 + host.LEAVE_GRACE_S)
	_check(not host.is_active() and terrain.visible, "départ annulé : scène retirée après %s s, monde classique rendu" % host.LEAVE_GRACE_S)
	host.update(wait, main, classic, we, cam, "low", 93.0)
	var warm_scene = host.scene
	host.update({"mode": "ROGUE", "rogue": null}, main, classic, we, cam, "low", 93.5)   # fin de l'attente
	_check(host.scene == warm_scene, "trame sans attente ni run juste avant le départ : même scène")
	# entrée en mode ROGUE sans salle connue
	var st := {"mode": "ROGUE", "rogue": _rogue("ROOM", 5, 20.0)}
	var wanted: bool = host.update(st, main, classic, we, cam, "low", 100.0)
	_check(host.is_active() and wanted, "mode ROGUE : scène créée et salle inconnue demandée")
	_check(host.scene == warm_scene and warm_scene.warm_count() == 0, "RUNNING : même scène, préchauffage retiré")
	_check(not warm_scene.hud_view.banner.visible, "RUNNING : bandeau du préchauffage caché")
	_check(not terrain.visible and not sun.visible, "monde classique masqué")
	# Lot CS5 : le style graphique se pose sur l'environnement du monde classique, pas sur celui de la run
	_check(we.environment != classic_env and host.classic_environment(we) == classic_env,
		"pendant la run : environnement classique gardé pour le style")
	_check(host.classic_environment(null) == classic_env, "sans WorldEnvironment : environnement gardé")
	_check(we.environment != classic_env and we.environment.glow_enabled, "environnement néon en place")
	_check(not cam.current and host.scene.camera.current, "la caméra de la scène est la caméra courante")
	_check(not host.scene.ribbon.visible, "pas de ruban tant que la salle est inconnue")
	_check(not host.update(st, main, classic, we, cam, "low", 100.4), "0,4 s plus tard : pas de seconde demande")
	_check(host.update(st, main, classic, we, cam, "low", 101.2), "1,2 s plus tard : nouvelle demande")
	_check(host.resync_requests == 2, "deux demandes comptées")
	# la salle arrive
	host.on_room(_room_msg(5))
	var windows := [{"kind": "arch", "s_start": 95.0, "s_end": 115.0}]
	host.update({"mode": "ROGUE", "rogue": _rogue("ROOM", 5, 120.0, 80.0, windows)}, main, classic, we, cam, "low", 102.0)
	var sc = host.scene
	_check(sc.ribbon.visible and sc.ribbon.mesh != null, "ruban construit depuis la salle")
	_check(sc.markers.size() == 2, "deux repères posés")
	_check(sc.markers[0]["node"].scale.x > 1.0 and is_equal_approx(sc.markers[1]["node"].scale.x, 1.0),
		"seule l'arche a sa fenêtre active")
	_check(is_equal_approx(sc.markers[0]["node"].position.z, -105.0), "arche à 105 m (z = −105)")
	_check(sc.firewall.visible and is_equal_approx(sc.firewall.position.z, -(sc._s_disp - 80.0)), "Firewall à 80 m derrière le joueur")
	_check(sc.ribbon_y(150.0) > sc.ribbon_y(50.0), "le ruban monte")
	# HUD diégétique (R11) : le modèle suit la trame, le HUD est dans la scène, le loot est relayé
	_check(sc.hud_model.is_active() and sc.hud_model.values()["gear_text"] == "01", "modèle du HUD alimenté par la trame")
	_check(sc.hud_view != null and sc.hud_view.panel != null and sc.hud_view.panel.name == "StatePanel", "HUD dans la scène (panneau d'état du lot R22)")
	sc._tick_hud(0.016)
	_check(sc.hud_view.visible, "HUD visible pendant la run")
	host.update({"mode": "ROGUE", "session_state": "PAUSED", "rogue": _rogue("ROOM", 5, 120.0, 80.0, windows)}, main, classic, we, cam, "low", 102.45)
	sc._tick_hud(0.016)   # le test n'attend pas d'image : application directe
	_check(sc.hud_model.values().get("paused", false), "pause : notée par le modèle du HUD")
	_check(not sc.hud_view.visible, "pause : le HUD du mode se retire sous le menu de pause (lot R22)")
	host.update({"mode": "ROGUE", "session_state": "RUNNING", "rogue": _rogue("ROOM", 5, 120.0, 80.0, windows)}, main, classic, we, cam, "low", 102.47)
	sc._tick_hud(0.016)   # le test n'attend pas d'image : application directe
	_check(sc.hud_view.visible, "reprise : le HUD revient")
	host.on_loot({"cards": [{}, {}, {}], "doors": [{}, {}], "reroll_cost": 50, "gold": 10})
	# Couloir tel que le vrai core l'envoie (revue E10-05) : salle finie gardée, position et écart nuls, sans ennemi.
	var corr := _rogue("CORRIDOR", 5, 0.0, 0.0)
	corr["archetype"] = null
	host.update({"mode": "ROGUE", "s": 2000.0, "rogue": corr}, main, classic, we, cam, "low", 102.5)
	_check(sc.hud_model.values()["corridor"]["cards"].size() == 3, "cartes du couloir relayées au modèle")
	_check(not sc.ribbon.visible and not sc.firewall.visible, "couloir : ni ruban ni Firewall (bande plate, revue E10-05)")
	_check(is_equal_approx(sc._s_target, 2000.0), "couloir : le vélo avance de la distance de la run, pas figé au début de la salle")
	# Ennemi (R12) : le corps de l'archétype est construit au premier rendu (de retour en salle, hors couloir)
	host.update({"mode": "ROGUE", "rogue": _rogue("ROOM", 5, 120.0, 80.0, windows)}, main, classic, we, cam, "low", 102.7)
	await process_frame
	await process_frame
	_check(sc.enemy_view.archetype == "diesel" and sc.enemy_view.visible, "ennemi : train du Diesel affiché")
	_check(sc.enemy_view.body.get_child_count() >= 1, "ennemi : volume construit")
	for arch in ["puncheur", "grimpeur", "sprinteur", "saboteur", "boss"]:
		sc.enemy_view.set_archetype(arch)
		_check(sc.enemy_view.body.get_child_count() >= 1, "ennemi %s : volume construit" % arch)
	sc.enemy_view.set_archetype("diesel")
	# échauffement : pas de ruban, mais le vélo avance sur la grille de la distance de la run (recette R14 du
	# 8 novembre : l'échauffement figé passait pour un blocage)
	host.on_loot({})     # plus d'offre en cours : l'échauffement montre son panneau (lot R22)
	host.update({"mode": "ROGUE", "s": 400.0, "rogue": _rogue("WARMUP", 0, 0.0)}, main, classic, we, cam, "low", 103.0)
	_check(not sc.ribbon.visible and not sc.firewall.visible, "échauffement : ni ruban ni Firewall")
	await process_frame
	host.update({"mode": "ROGUE", "s": 410.0, "rogue": _rogue("WARMUP", 0, 0.0)}, main, classic, we, cam, "low", 103.1)
	var z0: float = sc.bike.position.z
	for _i in 30:
		await process_frame
	_check(sc.bike.position.z < z0 - 0.5 and is_equal_approx(sc.rider_point().z, sc.bike.position.z),
		"échauffement : le vélo avance (z %.1f puis %.1f)" % [z0, sc.bike.position.z])
	_check(is_equal_approx(sc.grid.position.z, sc.bike.position.z) and sc.rider_pitch_deg() == 0.0, "échauffement : grille sous le vélo, à plat")
	_check(sc.hud_view.phase_label.visible and sc.hud_view.phase_label.text.begins_with("Échauffement"),
		"échauffement : la ligne « Échauffement » est affichée")
	_check(sc.audio != null and sc.audio.get_parent() == sc, "le noeud sonore du mode est dans la scène")
	# préchauffage (2 novembre) : la synthèse ne bloque pas l'image du départ, les flux arrivent ensuite
	_check(sc.audio.threaded and not sc.audio.streams_ready(), "sons : synthèse en tâche de fond, pas sur l'image du départ")
	sc.audio.finish_now()
	_check(sc.audio.streams_ready() and sc.audio.streams.size() == 31, "sons : 31 flux installés à la fin de la synthèse")
	_check(sc.audio.music_players.values().all(func(mp): return mp.stream != null),
			"musique : les couches ont leur flux à la fin de la synthèse")
	# sortie
	host.update({"mode": "SIM", "rogue": null}, main, classic, we, cam, "low", 104.0)
	await process_frame
	_check(not host.is_active(), "retour au mode SIM : scène libérée")
	_check(terrain.visible and sun.visible, "monde classique de nouveau visible")
	_check(we.environment == classic_env, "environnement classique rendu")
	_check(cam.current, "caméra classique de nouveau courante")
	_check(host.store.rooms.is_empty(), "salles oubliées à la sortie")
	main.queue_free()
	await process_frame
	_check_classic_route()
	print("test_rogue_host : %d vérifications, %d échecs" % [_checked, _failures])
	quit(0 if _failures == 0 else 1)


## Lot R-gel : monde classique gelé pendant la run, pause comprise ; démo des menus hors run seulement.
func _check_classic_route() -> void:
	_check(Host.classic_route_id(null, true, false, "demo") == "demo", "menu sans parcours : démo en fond")
	_check(Host.classic_route_id("", true, false, "demo") == "demo", "parcours vide au menu : démo en fond")
	_check(Host.classic_route_id(null, false, false, "demo") == null, "séance sans parcours hors menu : rien")
	_check(Host.classic_route_id("alpe", true, false, "demo") == "alpe", "parcours choisi : gardé")
	_check(Host.classic_route_id(null, true, true, "demo") == null, "pause d'une run Cyber-Rogue : pas de démo chargée")
	_check(Host.classic_route_id(null, false, true, "demo") == null, "run Cyber-Rogue : aucun parcours classique")
	_check(Host.classic_route_id("alpe", true, true, "demo") == null, "run Cyber-Rogue : parcours de la trame ignoré")
