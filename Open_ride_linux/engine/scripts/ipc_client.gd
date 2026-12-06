extends Node

## Client IPC UDP localhost pour OpenRide Engine (Contrat IPC v1).
## Écoute sur le port d'état (5005 par défaut : state, input, hello_ack, error, shutdown) et émet
## vers le port de commandes (5006 par défaut : hello, heartbeat, cmd, bye). Ports lus par engine_args.gd.

signal state_received(state_dict: Dictionary)
signal input_event_received(event_name: String)
signal latency_input_received(press_id: int)   # appui suivi (core lancé avec --latence, lot X7)
signal hello_ack_received(ack_dict: Dictionary)
signal error_received(code: String, message: String)
signal shutdown_received
signal core_lost
signal core_returned
signal command_acked(cmd_name: String, cmd_id: int)
signal command_failed(cmd_name: String)
## Listes v1.1 (routes et workouts, lot N3)
signal routes_received(items: Array, msg: Dictionary)
signal workouts_received(items: Array, msg: Dictionary)
signal list_failed(list_name: String, error_message: String)
## Résultat d'une recherche d'appareils ou de l'identification du « + » (lot N13, contrat v1.2).
signal scan_results_received(msg: Dictionary)
## Réglages du menu (lots O3 et O4, contrat v1.3), réponse à list_settings ou set_setting.
signal settings_received(msg: Dictionary)
## Sous-menu ERG (lot N16, contrat v1.3, décision D4) : entraînement écrit par le core (create_workout ;
## create_workout_qwk n'est plus envoyé depuis le lot NI4) ; l'import de fichiers (list_imports, import_workout) est retiré en révision 1.15.
signal workout_saved_received(msg: Dictionary)
## Traces importées depuis le menu des parcours (lot O23, contrat 1.5) : traces importables
## (list_route_imports, en parties comme routes) et avancement de l'import (import_route).
signal route_imports_received(items: Array, msg: Dictionary)
signal route_import_status_received(msg: Dictionary)
## Plans d'entraînement et suivi du plan actif (lot O12, contrat v1.3) : réponse à list_plans,
## start_plan, stop_plan et create_plan (lot O30), en un seul datagramme.
signal plans_received(msg: Dictionary)
## Historique (lot O28, contrat 1.5) : réponse à list_history et bilan d'une séance (history_session).
signal history_received(msg: Dictionary)
## Effort des bots en watts avant le départ (lot GP-niv, contrat 1.22) : réponse à bots_preview.
signal bots_preview_received(msg: Dictionary)
signal history_session_received(msg: Dictionary)
## Collection de cartes (série BC, lot BC5, contrat 1.6) : réponse à list_collection.
signal collection_received(msg: Dictionary)
## Ma puissance (série PP, lot PP3, contrat 1.35) : réponse à list_power_curve.
signal power_curve_received(msg: Dictionary)
## Ligue d'hiver (série CH, lot CH4a, contrat 1.30) : réponse à league_status et league_new.
signal league_received(msg: Dictionary)
## Séance conseillée (série CO, lot CO5, contrat 1.12) : réponse à get_coach, set_next_race, clear_next_race,
## set_watch_advice et clear_watch_advice.
signal coach_received(msg: Dictionary)

## Recherche de lieux du globe (lot W11 ; carte et régions retirées au lot MO3) : réponse complète (parties
## réunies) à `world_search`. `kind` : "places".
signal world_menu_received(kind: String, msg: Dictionary)
## Message de test autre que send_command (seulement avec --test-mode), traité par main.gd (captures d'écran).
signal test_message_received(msg: Dictionary)
## Révision 1.4 (série T, lot T9) : passage de segment terminé (message répété 3 fois par le core).
signal segment_result_received(msg: Dictionary)
## Dernier survivant (révision 1.5, lot DS2) : une élimination, répétée 3 fois par le core (doublons écartés par
## survivor_hud_model.gd).
signal elimination_received(msg: Dictionary)
## Grand Prix des objets (révision 1.7, lot GP2) : un coureur touché par un objet, répété 3 fois par le core
## (doublons écartés par grandprix/gp_scene_model.gd).
signal gp_hit_received(msg: Dictionary)
signal gp_event_received(msg: Dictionary)   # révision 1.32 (lot GPO1)
## Garage (lots V3/V7, contrat 1.4) : `garage_received` une fois toutes les parties arrivées (éléments
## réunis) ; `progression_received` après chaque succès du Garage.
signal garage_received(items: Array)
## Bilan de progression de fin de séance (lot V9) : répété par le core jusqu'à 10 fois, une fois par seconde.
signal xp_result_received(msg: Dictionary)
signal progression_received(msg: Dictionary)
## Série R (lot R10, contrat 1.4) : salle du mode Cyber-Rogue (une partie) et butin proposé en couloir.
signal room_received(msg: Dictionary)
signal loot_received(msg: Dictionary)
## Règles du mode « What the fuck » (révision 1.5, lot WTF2) : réponse à list_wtf_rules et set_wtf_rule.
signal wtf_rules_received(msg: Dictionary)
## Options d'un mode (révision 1.7, lot GP2 ; écran des objets du Grand Prix, lot GP9) : réponse à
## list_mode_options et set_mode_option.
signal mode_options_received(msg: Dictionary)
## Profils de joueurs (lot MJ8, contrat 1.5) : réponse à list_profiles, create_profile, rename_profile,
## delete_profile (un seul datagramme).
signal profiles_received(msg: Dictionary)
## Copies du profil en cours (lot SV1) : réponse à list_profile_backups et restore_profile_backup.
signal profile_backups_received(msg: Dictionary)
## Séance interrompue d'un lancement précédent (lot O34, contrat 1.5) : réponse à recover_session.
signal interrupted_received(msg: Dictionary)
## Contenus installables (lot O25, contrat 1.5) : réponse à list_contents et install_content (un seul datagramme).
signal contents_received(msg: Dictionary)
## Fichier de diagnostic (lot DG1, contrat 1.37) : réponse à create_diagnostic.
signal diagnostic_received(msg: Dictionary)
## Grosse sauvegarde sur le disque externe (lot J9-R6) : état en mots jusqu'au bilan.
signal external_backup_received(msg: Dictionary)

const EngineArgs := preload("res://scripts/engine_args.gd")

const CONTRACT_VERSION := 1
## Révision du contrat annoncée dans hello (champ facultatif rev, révision 1.3).
const CONTRACT_REV := "1.7"   # série T (T8, T9), monde ouvert (W10 à W12), peloton (PL1) lus ; objet `track` (VD6) annoncé, affiché au lot VD9 ; de la 1.9, `dir` et `u_turn` (lot N17) déjà lus
## Version de l'engine, lue dans project.godot (source unique : fichier VERSION, lot O2).
var engine_version: String = str(ProjectSettings.get_setting("application/config/version", "0.0.0"))
const SERVER_HOST := "127.0.0.1"
const HELLO_PERIOD_MS := 1000        # contrat §5 : hello chaque seconde jusqu'au hello_ack
const HEARTBEAT_PERIOD_MS := 500     # contrat §6 : heartbeat à 2 Hz
const CLOCK_TICK_MS := 10            # pas du fil d'horloge (hello et heartbeat)
const CMD_RESEND_US := 200_000        # contrat §4 : renvoi toutes les 200 ms
const CMD_TIMEOUT_US := 3_000_000     # contrat §4 : abandon après 3 s
const CORE_TIMEOUT_US := 1_000_000    # contrat §6 : core injoignable après 1 s sans state
const GAP_REPORT_US := 60_000_000     # gigue (lot X17) : une ligne [gigue] par minute
const GAP_BINS := 500                 # écarts entre trames state, cases de 1 ms jusqu'à 500 ms

var state_port: int = EngineArgs.DEFAULT_STATE_PORT
var cmd_port: int = EngineArgs.DEFAULT_CMD_PORT
var test_mode := false

## Configuration reçue dans hello_ack (ftp_w, gears_total, theme) ; vide tant que le core n'a pas répondu.
var core_config: Dictionary = {}
var core_version: String = ""
## Révision du contrat annoncée par le core (vide : core antérieur à la révision 1.3).
var core_rev: String = ""
var last_state_seq := -1
## Diagnostic (contrat §6) : trames sautées (trous de seq) et trames arrivées en retard, ignorées.
var seq_gap_count := 0
var late_state_count := 0
var invalid_datagram_count := 0

var _peer := PacketPeerUDP.new()
## File de réception des trames `state` (30 Hz, ~1,5 Ko) : le défaut de Godot (64 Ko) ne tient qu'environ
## 1,5 s. Une image longue (compilation de shaders, chargement de tuiles, Vulkan logiciel des essais) la
## remplissait et Godot jetait des trames avec « Buffer full, dropping packets! ». 1 Mo tient ~20 s ;
## _poll_incoming lit tout à l'image suivante et garde la trame la plus récente (seq).
const STATE_RECV_BUFFER := 1 << 20
var _cmd_id_counter := 0
## Commandes en attente d'accusé : {cmd_id, name, args, first_us, last_us, sends, hello_gen, cut}.
var _pending: Array[Dictionary] = []
## Relance des listes v1.1 (contrat §4) : une seconde sans réponse complète, 3 fois au plus.
const LIST_RETRY_S := 1.0
const LIST_MAX_RETRIES := 3
## Listes relancées par le client : sans réponse, le menu l'indique (signal list_failed) et main.gd
## n'affiche pas de bandeau « sans réponse du core » (list_imports retirée en révision 1.15, lot NT2).
const LIST_COMMANDS: Array[String] = ["list_routes", "list_workouts", "list_route_imports"]
var _pending_list_routes: Dictionary = {}
var _pending_list_workouts: Dictionary = {}
var _pending_list_route_imports: Dictionary = {}
## Commande du conseil en attente de son message `coach` (lot CO5) : {name, args, cmd_ids, retries, timer}.
## Le message `coach` est une grande trame UDP qui peut se perdre : même commande renvoyée (elles sont
## toutes idempotentes) toutes les 3 s, 3 fois au plus ; le calcul du conseil prend jusqu'à 2 s.
const COACH_RETRY_S := 3.0
var _pending_coach: Dictionary = {}
## Recherche des appareils en attente de son `scan_results` final (lot TI2) : {timeout_s, cmd_ids, retries, since_us}.
## Ce message part une seule fois ; pendant un gel de l'engine (12 s vus sous Vulkan logiciel), le tampon UDP
## déborde de trames `state` et le perd : l'écran Appareils restait « Recherche en cours… ». Sans réponse finale
## SCAN_GRACE_S après la durée de recherche, la commande est renvoyée (le core l'ignore s'il cherche encore),
## SCAN_MAX_RETRIES fois au plus, puis l'écran reçoit l'erreur `scan_failed`.
## Demande `league_status` en attente de son message `league` (lot TI2) : même perte possible pendant un gel (banc
## des menus, scénario `ligue_hiver`, écran de la ligue resté sur la saison d'avant la manche). Lecture seule :
## renvoyée comme le conseil, toutes les COACH_RETRY_S, LIST_MAX_RETRIES fois au plus. {cmd_ids, retries, timer}.
var _pending_league: Dictionary = {}
## Demande `list_history` en attente de son message `history` (6.0.1) : grande trame UDP envoyée une seule fois, perdue
## pendant un gel de l'engine (banc des menus du 6/12, scénario `historique_ftp`, écran resté vide 107 s). Renvoyée
## toutes les HISTORY_RETRY_S, HISTORY_MAX_RETRIES fois au plus ; le core attend son calcul en cours au lieu d'en
## lancer un second (lot HL1). Sans réponse au bout du compte, l'écran reste « Chargement… », comme avant.
const HISTORY_RETRY_S := 10.0
const HISTORY_MAX_RETRIES := 6
var _pending_history: Dictionary = {}
## Identifiants des messages de test déjà joués (lot TI2), les 256 derniers.
var _test_ids_seen: Array[int] = []
const SCAN_GRACE_S := 6.0
const SCAN_MAX_RETRIES := 2
var _pending_scan: Dictionary = {}
var _hello_acked := false
## Hello demandés au fil d'horloge (contrat §5) ; _hello_now : envoyer dès son prochain tour.
var _hello_lock := Mutex.new()
var _hello_wanted := false
var _hello_now := false
## Nombre de hello envoyés par le fil d'horloge (sous _hello_lock). Le core remet son last_cmd_id à 0 à chaque
## hello (contrat §4) : une copie d'une commande envoyée avant un hello serait exécutée une seconde fois si le core
## avait déjà traité la première (core gelé plus d'une seconde, revue E1-02). Une commande n'est donc renvoyée
## que tant qu'aucun hello n'est parti depuis son premier envoi ; envois et hello passent sous le même verrou, pour
## que l'ordre reçu par le core soit celui vu ici.
var _hello_gen := 0
var _last_state_us := 0
## Écarts entre trames state reçues (lot X17) : histogramme fixe, une ligne [gigue] par minute.
## La lecture se fait à chaque image : l'écart mesuré comprend la cadence de l'affichage.
var _gap_counts := PackedInt32Array()
var _gap_n := 0
var _gap_max_ms := 0.0
var _gap_next_us := 0
## Pertes de trames state (essai du 22 novembre, gels de 9 à 10 s à Biarritz) : compteurs de la minute, publiés
## avec la ligne [gigue] dans une ligne « [ipc] state reçues … » (ipc_loss_line), et un trou de plus de
## LONG_GAP_MS noté tout de suite avec les seq avant et après : seq qui avance = le core a envoyé et la trame
## s'est perdue en route ; seq qui suit = le core n'a rien envoyé.
const LONG_GAP_MS := 2000.0
var _win_received := 0
var _win_late := 0
var _win_seq_skipped := 0
var _win_max_bytes := 0
var _win_long_gaps := 0
var _core_reachable := true
var _hb_thread: Thread
var _hb_stop := false
var _bound := false
## Port des trames pris (contrat §2) : l'engine doit s'arrêter avec le code 1. quit_handled : main.gd s'en charge.
var bind_failed := false
var quit_handled := false


func _ready() -> void:
	var cfg := EngineArgs.current()
	state_port = cfg["state_port"]
	cmd_port = cfg["cmd_port"]
	test_mode = cfg["test_mode"]
	var err := _peer.bind(state_port, SERVER_HOST, STATE_RECV_BUFFER)
	if err != OK:
		# Contrat §2 : port occupé, arrêt avec un message explicite.
		printerr("Port UDP %d indisponible (code %d) : un autre engine tourne-t-il déjà ? "
				% [state_port, err] + "Choisir un autre port avec -- --ipc-state-port=N.")
		# Revue E1-03 : main.gd ferme par sa séquence propre (_quit, tâches de fond attendues) en lisant
		# bind_failed dans son _ready ; repli pour un IpcClient seul (tests) : arrêt direct en fin d'image.
		bind_failed = true
		_quit_if_unhandled.call_deferred()
		return
	_bound = true
	print("IpcClient attaché sur ", SERVER_HOST, ":", state_port, ", commandes vers le port ", cmd_port)
	_last_state_us = Time.get_ticks_usec()
	_want_hello()
	# Heartbeat et hello dans un fil séparé : leur rythme tient même si le rendu saccade ou se
	# bloque (construction de la scène au démarrage, chargement d'un parcours, fenêtre masquée…).
	# Socket propre à ce fil.
	_hb_thread = Thread.new()
	_hb_thread.start(_clock_loop)


func _quit_if_unhandled() -> void:
	if not quit_handled:
		get_tree().quit(1)


func _clock_loop() -> void:
	var sock := PacketPeerUDP.new()
	sock.set_dest_address(SERVER_HOST, cmd_port)
	var seq := 0
	var next_beat := Time.get_ticks_msec()
	var next_hello := next_beat
	while not _hb_stop:
		var now := Time.get_ticks_msec()
		if now >= next_beat:
			seq += 1
			sock.put_packet(JSON.stringify({
				"type": "heartbeat",
				"v": CONTRACT_VERSION,
				"seq": seq,
				"fps": Engine.get_frames_per_second()
			}).to_utf8_buffer())
			next_beat = maxi(next_beat + HEARTBEAT_PERIOD_MS, now)
		# Envoi sous le verrou : aucun hello ne part après _stop_hello() (hello_ack reçu).
		_hello_lock.lock()
		if _hello_now:
			_hello_now = false
			next_hello = now
		if _hello_wanted and now >= next_hello:
			sock.put_packet(_hello_payload())
			_hello_gen += 1
			next_hello = now + HELLO_PERIOD_MS
		_hello_lock.unlock()
		OS.delay_msec(CLOCK_TICK_MS)
	sock.close()


## Hello chaque seconde à partir de maintenant, jusqu'au hello_ack (contrat §5).
func _want_hello() -> void:
	_hello_lock.lock()
	_hello_wanted = true
	_hello_now = true
	_hello_lock.unlock()


func _stop_hello() -> void:
	_hello_lock.lock()
	_hello_wanted = false
	_hello_now = false
	_hello_lock.unlock()


## Ligne de journal pour les tests sans écran (format « [test] clé=valeur »), seulement avec --test-mode.
func test_log(text: String) -> void:
	if test_mode:
		print("[test] ", text)


func is_hello_acked() -> bool:
	return _hello_acked


func pending_count() -> int:
	return _pending.size()


func _process(delta: float) -> void:
	if not _bound:
		return
	# Diagnostic : un gel de l'engine (rendu bloqué, fenêtre masquée…) coupe les heartbeats.
	if delta > 0.4:
		print("[diag] gel de l'engine : image de %.2f s (FPS moyen %d)" % [delta, Engine.get_frames_per_second()])
	_poll_incoming()
	var now := Time.get_ticks_usec()
	# Contrat §6 : plus de state depuis 1 s, core injoignable ; hello toutes les secondes.
	if _core_reachable and now - _last_state_us > CORE_TIMEOUT_US:
		_core_reachable = false
		if _hello_acked:
			_hello_acked = false
			_want_hello()   # hello dès maintenant ; sinon le rythme en cours continue
		# Un core relancé repart de seq = 0 : on accepte de nouveau toutes les trames.
		last_state_seq = -1
		print("Core non joignable (aucune trame depuis %.1f s)" % ((now - _last_state_us) / 1e6))
		test_log("core_lost age_ms=%d" % ((now - _last_state_us) / 1000))
		core_lost.emit()
	# Relances des listes (lot N3, contrat v1.1 §4) : sans réponse complète une seconde après la demande
	# ou après la dernière partie reçue, nouvelle demande avec un nouveau cmd_id, 3 fois au plus.
	_tick_list(_pending_list_routes, "list_routes", "routes",
		"Aucune réponse pour la liste des parcours après 3 tentatives", delta)
	_tick_list(_pending_list_workouts, "list_workouts", "workouts",
		"Aucune réponse pour la liste des entraînements après 3 tentatives", delta)
	_tick_list(_pending_list_route_imports, "list_route_imports", "route_imports",
		"Aucune réponse pour les traces à importer après 3 tentatives", delta)
	_tick_coach(delta)
	_tick_league(delta)
	_tick_history(delta)
	_tick_scan(now)

	_resend_pending(now)


func _poll_incoming() -> void:
	while _peer.get_available_packet_count() > 0:
		var pkt := _peer.get_packet()
		_win_max_bytes = maxi(_win_max_bytes, pkt.size())
		var json_obj = JSON.parse_string(pkt.get_string_from_utf8())
		if typeof(json_obj) != TYPE_DICTIONARY:
			invalid_datagram_count += 1
			print("[diag] datagramme illisible ignoré (total %d)" % invalid_datagram_count)
			continue
		var msg_type := str(json_obj.get("type", ""))
		match msg_type:
			"state":
				_on_state(json_obj)
			"input":
				if json_obj.has("latence_id"):
					latency_input_received.emit(int(json_obj["latence_id"]))
				input_event_received.emit(str(json_obj.get("event", "")))
			"hello_ack":
				_hello_acked = true
				_stop_hello()
				var cfg = json_obj.get("config", {})
				core_config = cfg if typeof(cfg) == TYPE_DICTIONARY else {}
				core_version = str(json_obj.get("core_version", ""))
				var rev = json_obj.get("rev", "")
				core_rev = rev if typeof(rev) == TYPE_STRING else ""
				if core_rev != CONTRACT_REV:
					# Même version majeure : compatible, les champs inconnus sont ignorés (contrat §8).
					print("Révisions du contrat différentes : core %s, engine %s"
						% [core_rev if core_rev != "" else "avant 1.3", CONTRACT_REV])
				# Revue E1-07 : pas la configuration entière (dernier départ du monde ouvert, FTP, profil, dossiers).
				print("hello_ack reçu : core ", core_version, ", configuration ", hello_config_log(core_config))
				test_log("hello_ack config=%s" % JSON.stringify(hello_config_public(core_config)))
				hello_ack_received.emit(json_obj)
			"error":
				_on_error(str(json_obj.get("code", "")), str(json_obj.get("message", "")))
			"shutdown":
				print("Le core s'est arrêté ; retour à l'attente.")
				test_log("shutdown")
				_hello_acked = false
				_want_hello()   # hello tout de suite, puis chaque seconde
				last_state_seq = -1
				shutdown_received.emit()
			"routes":
				_on_list_part(_pending_list_routes, "routes", json_obj)
			"workouts":
				_on_list_part(_pending_list_workouts, "workouts", json_obj)
			"workout_saved":
				workout_saved_received.emit(json_obj)
			"route_imports":
				_on_list_part(_pending_list_route_imports, "route_imports", json_obj)
			"route_import_status":
				route_import_status_received.emit(json_obj)
			"plans":
				plans_received.emit(json_obj)
			"history":
				_on_history(json_obj)
			"bots_preview":
				bots_preview_received.emit(json_obj)
			"history_session":
				history_session_received.emit(json_obj)
			"collection":
				collection_received.emit(json_obj)
			"power_curve":
				power_curve_received.emit(json_obj)
			"league":
				_pending_league.clear()
				league_received.emit(json_obj)
			"coach":
				_on_coach(json_obj)
			"places":
				_on_world_part(msg_type, json_obj)
			"scan_results":
				_on_scan_results(json_obj)
			"settings":
				_on_settings_part(json_obj)
			"segment_result":
				segment_result_received.emit(json_obj)
			"elimination":
				elimination_received.emit(json_obj)
			"gp_hit":
				gp_hit_received.emit(json_obj)
			"gp_event":
				gp_event_received.emit(json_obj)
			"garage":
				_on_garage_part(json_obj)
			"progression":
				progression_received.emit(json_obj)
			"profiles":
				profiles_received.emit(json_obj)
			"profile_backups":
				profile_backups_received.emit(json_obj)
			"interrupted":
				interrupted_received.emit(json_obj)
			"contents":
				contents_received.emit(json_obj)
			"diagnostic":
				diagnostic_received.emit(json_obj)
			"external_backup":
				external_backup_received.emit(json_obj)
			"xp_result":
				xp_result_received.emit(json_obj)
			"room":
				room_received.emit(json_obj)
			"loot":
				loot_received.emit(json_obj)
			"wtf_rules":
				wtf_rules_received.emit(json_obj)
			"mode_options":
				mode_options_received.emit(json_obj)
			"_test":
				if test_mode and _test_first_time(json_obj):
					_on_test_message(json_obj)


## Message de test (banc des menus) : accusé « [test] recu id=N » dès la lecture, avant toute file d'attente ; le banc
## renvoie le même message tant qu'il n'a pas cet accusé (datagramme perdu pendant un gel, lot TI2) et l'engine
## ignore les copies d'un id déjà reçu : jamais de double appui. Message sans `test_id` : joué tel quel.
func _test_first_time(msg: Dictionary) -> bool:
	if not msg.has("test_id"):
		return true
	var id := int(msg["test_id"])
	test_log("recu id=%d" % id)
	if id in _test_ids_seen:
		return false
	_test_ids_seen.append(id)
	if _test_ids_seen.size() > 256:
		_test_ids_seen.pop_front()
	return true


## Écart (ms) entre deux trames state ; publie la ligne de la minute quand elle est écoulée.
func note_state_gap(gap_ms: float, now_us: int) -> void:
	if _gap_counts.is_empty():
		_gap_counts.resize(GAP_BINS + 1)
		_gap_next_us = now_us + GAP_REPORT_US
	_gap_counts[mini(int(gap_ms), GAP_BINS)] += 1
	_gap_n += 1
	_gap_max_ms = maxf(_gap_max_ms, gap_ms)
	if now_us >= _gap_next_us:
		print(state_gap_line())
		print(ipc_loss_line())
		_reset_loss_window()
		_gap_counts.fill(0)
		_gap_n = 0
		_gap_max_ms = 0.0
		_gap_next_us = now_us + GAP_REPORT_US


## Quantile q des écarts : borne haute de sa case de 1 ms, bornée par le maximum (le maximum au-delà de 500 ms).
func state_gap_percentile(q: float) -> float:
	var rank := q * _gap_n
	var seen := 0
	for i in _gap_counts.size():
		seen += _gap_counts[i]
		if _gap_counts[i] > 0 and seen >= rank:
			return _gap_max_ms if i == GAP_BINS else minf(float(i + 1), _gap_max_ms)
	return _gap_max_ms


## Ligne de la minute sur les pertes de trames state (essai du 22 novembre).
func ipc_loss_line() -> String:
	return "[ipc] state reçues %d ; en retard %d ; seq sautés %d ; trous de plus de %d s %d ; plus gros datagramme %d o" % [
		_win_received, _win_late, _win_seq_skipped, int(LONG_GAP_MS / 1000.0), _win_long_gaps, _win_max_bytes]


func _reset_loss_window() -> void:
	_win_received = 0
	_win_late = 0
	_win_seq_skipped = 0
	_win_max_bytes = 0
	_win_long_gaps = 0


## Trame state acceptée : `prev_seq` dernier seq compté (-1 au premier), `seq` celui-ci, `gap_ms` écart en temps.
## Renvoie la ligne d'un trou de plus de LONG_GAP_MS (vide sinon), déjà écrite au journal.
func note_state_seq(prev_seq: int, seq: int, gap_ms: float) -> String:
	_win_received += 1
	var skipped := seq - prev_seq - 1 if prev_seq >= 0 else 0
	_win_seq_skipped += maxi(skipped, 0)
	if gap_ms < LONG_GAP_MS:
		return ""
	_win_long_gaps += 1
	var line := "[ipc] trou de %d ms entre deux trames state : seq %d -> %d (%d trames du core manquantes : %s)" % [
		int(gap_ms), prev_seq, seq, maxi(skipped, 0),
		"perdues en route" if skipped > 0 else "le core n'a rien envoyé"]
	print(line)
	return line


func state_gap_line() -> String:
	return "[gigue] state : écart entre trames p50 %.1f p99 %.1f max %.1f ms (%d trames)" % [
		state_gap_percentile(0.5), state_gap_percentile(0.99), _gap_max_ms, _gap_n]


func _on_state(msg: Dictionary) -> void:
	var seq := int(msg.get("seq", 0))
	if seq <= last_state_seq:
		# Contrat §3 et §6 : seule la trame au seq le plus élevé compte.
		late_state_count += 1
		_win_late += 1
		test_log("state_late seq=%d late=%d" % [seq, late_state_count])
		return
	if last_state_seq >= 0 and seq > last_state_seq + 1:
		seq_gap_count += seq - last_state_seq - 1
	var prev_seq := last_state_seq
	last_state_seq = seq
	var now_us := Time.get_ticks_usec()
	if _core_reachable and _hello_acked:
		var gap_ms := (now_us - _last_state_us) / 1000.0
		note_state_seq(prev_seq, seq, gap_ms)
		note_state_gap(gap_ms, now_us)
	_last_state_us = now_us
	if not _core_reachable:
		_core_reachable = true
		print("Core de nouveau joignable.")
		test_log("core_returned")
		core_returned.emit()
	_ack_pending(int(msg.get("last_cmd_id", 0)))
	state_received.emit(msg)


var _parts: Dictionary = {}     # type -> {rid, parts, got, done}


## Recherche de lieux du globe : réponse émise quand toutes ses parties sont là.
func _on_world_part(kind: String, msg: Dictionary) -> void:
	var whole := _assemble_parts(kind, msg, "items")
	if not whole.is_empty():
		world_menu_received.emit(kind, whole)


## Réglages du menu, en parties depuis le lot O27.
func _on_settings_part(msg: Dictionary) -> void:
	var whole := _assemble_parts("settings", msg, "items")
	if not whole.is_empty():
		settings_received.emit(whole)


## Réunit les parties d'une réponse (`places` ; `settings` depuis le lot O27) :
## le message entier, liste `key` complète, quand la dernière partie arrive, sinon {}. Une réponse en
## plusieurs parties déjà livrée (la commande est renvoyée tant qu'elle n'est pas acquittée) n'est pas
## livrée deux fois ; une réponse en une partie, ou sans `part` ni `parts` (core d'avant le lot O27, ou
## `settings` envoyé sans demande), est livrée telle quelle.
func _assemble_parts(kind: String, msg: Dictionary, key: String) -> Dictionary:
	var rid := int(msg.get("request_cmd_id", -1))
	var parts := maxi(1, int(msg.get("parts", 1)))
	var part := int(msg.get("part", 1))
	if part < 1 or part > parts:
		return {}
	if parts == 1:
		return msg
	var slot: Dictionary = _parts.get(kind, {})
	if int(slot.get("rid", -2)) != rid or int(slot.get("parts", 0)) != parts:
		slot = {"rid": rid, "parts": parts, "got": {}, "done": false}
	if slot["done"]:
		return {}
	slot["got"][part] = msg
	_parts[kind] = slot
	if slot["got"].size() < parts:
		return {}
	slot["done"] = true
	var whole: Dictionary = (slot["got"][1] as Dictionary).duplicate()
	var all := []
	for i in range(1, parts + 1):
		all.append_array(slot["got"][i].get(key, []))
	whole[key] = all
	return whole



## Messages de test (type « _test », seulement avec --test-mode) : permettent au faux core de
## déclencher une commande sans clavier, ou une capture d'écran (action « screenshot », traitée par
## main.gd, tests graphiques de tests/visual_check.py). Hors mode test, ce type inconnu est ignoré (contrat §1).
func _on_test_message(msg: Dictionary) -> void:
	if str(msg.get("action", "")) == "send_command":
		var args = msg.get("args", {})
		send_command(str(msg.get("name", "")), args if typeof(args) == TYPE_DICTIONARY else {})
	else:
		test_message_received.emit(msg)


func _send_json(dict: Dictionary) -> void:
	var payload := JSON.stringify(dict).to_utf8_buffer()
	_peer.set_dest_address(SERVER_HOST, cmd_port)
	var err := _peer.put_packet(payload)
	if err != OK:
		print("[diag] envoi UDP en échec (code ", err, ") : ", dict.get("type", "?"))


var _garage_parts := {}


## Demande le catalogue du Garage (lot V3). Réponse : signal garage_received.
func request_garage() -> int:
	_garage_parts.clear()
	return send_command("list_garage", {})


func _on_garage_part(msg: Dictionary) -> void:
	var parts := int(msg.get("parts", 1))
	_garage_parts[int(msg.get("part", 1))] = msg.get("items", [])
	if _garage_parts.size() < parts:
		return
	var items := []
	for n in range(1, parts + 1):
		items.append_array(_garage_parts.get(n, []))
	_garage_parts.clear()
	garage_received.emit(items)
## Salle inconnue du mode Cyber-Rogue (lot R10) : demande au core de renvoyer la salle courante et ses portes.
## Au plus une demande par seconde ; renvoie le cmd_id, ou -1 si la demande est trop proche de la précédente.
const ROGUE_RESYNC_MIN_MS := 1000
var _last_rogue_resync_ms := -ROGUE_RESYNC_MIN_MS


func request_rogue_resync() -> int:
	var now := Time.get_ticks_msec()
	if now - _last_rogue_resync_ms < ROGUE_RESYNC_MIN_MS:
		return -1
	_last_rogue_resync_ms = now
	return send_command("rogue_resync", {})


## Demande la liste des parcours au core (lot N3, contrat v1.1). Réponse : signal routes_received.
func list_routes() -> int:
	var cmd_id := send_command("list_routes", {})
	_reset_list_request(_pending_list_routes, cmd_id)
	return cmd_id


## Demande la liste des entraînements au core (lot N3, contrat v1.1). Réponse : signal workouts_received.
func list_workouts() -> int:
	var cmd_id := send_command("list_workouts", {})
	_reset_list_request(_pending_list_workouts, cmd_id)
	return cmd_id


## Séance conseillée (lot CO5, contrat 1.12) : get_coach, set_next_race, clear_next_race, set_watch_advice ou
## clear_watch_advice. Réponse : signal coach_received (seule la dernière demande compte), relancée sans réponse.
func coach_command(cmd_name: String, args: Dictionary = {}) -> int:
	var cmd_id := send_command(cmd_name, args)
	_pending_coach.clear()
	_pending_coach.merge({"name": cmd_name, "args": args, "cmd_ids": [cmd_id], "retries": 0, "timer": 0.0})
	return cmd_id


func _on_error(code: String, message: String) -> void:
	if code == "bad_args":
		_pending_coach.clear()   # saisie du conseil refusée : la renvoyer ne changerait rien
	if code == "scan_failed" or (code == "busy" and message.begins_with("Recherche")):
		_pending_scan.clear()   # recherche refusée ou impossible : la renvoyer ne changerait rien
	print("Erreur du core : ", code, " : ", message)
	error_received.emit(code, message)


## Message `coach` : émis s'il répond à la demande en cours (ou sans demande en cours), ignoré s'il répond
## à une demande remplacée depuis.
func _on_coach(msg: Dictionary) -> void:
	if _pending_coach.is_empty() or int(msg.get("request_cmd_id", -1)) in _pending_coach["cmd_ids"]:
		_pending_coach.clear()
		coach_received.emit(msg)


func _tick_coach(delta: float) -> void:
	if _pending_coach.is_empty():
		return
	_pending_coach["timer"] = float(_pending_coach["timer"]) + delta
	if _pending_coach["timer"] < COACH_RETRY_S:
		return
	_pending_coach["timer"] = 0.0
	_pending_coach["retries"] = int(_pending_coach["retries"]) + 1
	if _pending_coach["retries"] > LIST_MAX_RETRIES:
		_pending_coach.clear()
		list_failed.emit("coach", "Aucune réponse pour la séance conseillée après 3 tentatives")
		return
	test_log("coach_retry name=%s retries=%d" % [_pending_coach["name"], _pending_coach["retries"]])
	_pending_coach["cmd_ids"].append(send_command(str(_pending_coach["name"]), _pending_coach["args"]))


## Modifie la difficulté du trainer pendant la séance (lot Q1, contrat v1.2).
func send_set_difficulty(pct: int) -> int:
	return send_command("set_difficulty", {"pct": pct})


## Bots de la séance changés sur l'écran de pause (lot N18, contrat 1.9) : même liste que `bots` de `start`.
func send_set_bots(bots: Array) -> int:
	return send_command("set_bots", {"bots": bots})


## Compose une run du Cyber-Rogue (lot R13, contrat 1.4) : objective, duration_min, seed, w_prime_j, chassis.
func start_run(args: Dictionary) -> int:
	return send_command("start_run", args)


## Appairage depuis le menu (lot N13, contrat v1.2) : recherche, identification du « + », enregistrement.
func scan_devices(timeout_s: float = 8.0) -> int:
	var cmd_id := send_command("scan_devices", {"timeout_s": timeout_s})
	_pending_scan.clear()
	_pending_scan.merge({"timeout_s": timeout_s, "cmd_ids": [cmd_id], "retries": 0, "since_us": Time.get_ticks_usec()})
	return cmd_id


## Message `scan_results` : la réponse finale (`done`) arrête la relance de la recherche (lot TI2).
func _on_scan_results(msg: Dictionary) -> void:
	if bool(msg.get("done", false)):
		_pending_scan.clear()
	scan_results_received.emit(msg)


## Recherche sans réponse finale (lot TI2) : renvoyée, puis abandonnée avec l'erreur `scan_failed`.
func _tick_scan(now_us: int) -> void:
	if _pending_scan.is_empty():
		return
	if float(now_us - int(_pending_scan["since_us"])) / 1e6 < float(_pending_scan["timeout_s"]) + SCAN_GRACE_S:
		return
	_pending_scan["retries"] = int(_pending_scan["retries"]) + 1
	if int(_pending_scan["retries"]) > SCAN_MAX_RETRIES:
		_pending_scan.clear()
		test_log("scan_lost")
		_on_error("scan_failed", "Aucune réponse de la recherche des appareils : relancez-la.")
		return
	test_log("scan_retry retries=%d" % int(_pending_scan["retries"]))
	_pending_scan["since_us"] = now_us
	_pending_scan["cmd_ids"].append(send_command("scan_devices", {"timeout_s": _pending_scan["timeout_s"]}))


func identify_click_plus() -> int:
	return send_command("identify_click_plus", {})


func pair_devices(args: Dictionary) -> int:
	return send_command("pair_devices", args)


## Entraînement par intervalles écrit par le core (lot N16) ; args : les sept paramètres entiers.
## Réponse : workout_saved, ou error (bad_args, busy, workout_write_failed).
func create_workout(args: Dictionary) -> int:
	return send_command("create_workout", args)


## Traces importables depuis le menu des parcours (lot O23, contrat 1.5). Réponse : signal route_imports_received.
func list_route_imports() -> int:
	var cmd_id := send_command("list_route_imports", {})
	_reset_list_request(_pending_list_route_imports, cmd_id)
	return cmd_id


## Copie et compilation par le core d'une trace de la dernière réponse `route_imports` (lot O23).
## Réponses : route_import_status (compiling, puis done ou failed), ou error (route_invalid, busy).
func import_route(path: String) -> int:
	return send_command("import_route", {"path": path})


## Réglages du menu (lots O3 et O4, contrat v1.3).
func list_settings() -> int:
	return send_command("list_settings", {})


func set_setting(key: String, value) -> int:
	return send_command("set_setting", {"key": key, "value": value})


## Plans d'entraînement (lot O12, contrat v1.3). Réponse : signal plans_received.
func list_plans() -> int:
	return send_command("list_plans", {})


## Historique du profil en cours (lot O28, contrat 1.5). Réponse : signal history_received.
func list_history() -> int:
	var cmd_id := send_command("list_history", {})
	_pending_history.clear()
	_pending_history.merge({"cmd_ids": [cmd_id], "retries": 0, "timer": 0.0})
	return cmd_id


## Message `history` reçu : plus de relance, écran servi.
func _on_history(msg: Dictionary) -> void:
	_pending_history.clear()
	history_received.emit(msg)


## `list_history` sans réponse (6.0.1) : renvoyé toutes les HISTORY_RETRY_S, HISTORY_MAX_RETRIES fois au plus.
func _tick_history(delta: float) -> void:
	if _pending_history.is_empty():
		return
	_pending_history["timer"] = float(_pending_history["timer"]) + delta
	if _pending_history["timer"] < HISTORY_RETRY_S:
		return
	_pending_history["timer"] = 0.0
	_pending_history["retries"] = int(_pending_history["retries"]) + 1
	if _pending_history["retries"] > HISTORY_MAX_RETRIES:
		_pending_history.clear()
		return
	test_log("history_retry retries=%d" % _pending_history["retries"])
	_pending_history["cmd_ids"].append(send_command("list_history", {}))


## Courbe de puissance et FTP estimée du profil en cours (lot PP3). Réponse : power_curve_received.
func list_power_curve() -> int:
	return send_command("list_power_curve", {})


## Collection de cartes du profil en cours (lot BC5). Réponse : collection_received.
func list_collection() -> int:
	return send_command("list_collection", {})


## Ligue d'hiver (lot CH4a) : saison en cours et classement ; réponse : league_received.
func league_status() -> int:
	var cmd_id := send_command("league_status", {})
	_pending_league.clear()
	_pending_league.merge({"cmd_ids": [cmd_id], "retries": 0, "timer": 0.0})
	return cmd_id


## `league_status` sans réponse (lot TI2) : renvoyé toutes les COACH_RETRY_S, LIST_MAX_RETRIES fois au plus.
func _tick_league(delta: float) -> void:
	if _pending_league.is_empty():
		return
	_pending_league["timer"] = float(_pending_league["timer"]) + delta
	if _pending_league["timer"] < COACH_RETRY_S:
		return
	_pending_league["timer"] = 0.0
	_pending_league["retries"] = int(_pending_league["retries"]) + 1
	if _pending_league["retries"] > LIST_MAX_RETRIES:
		_pending_league.clear()
		list_failed.emit("league", "Aucune réponse pour la ligue d'hiver après 3 tentatives")
		return
	test_log("league_retry retries=%d" % _pending_league["retries"])
	_pending_league["cmd_ids"].append(send_command("league_status", {}))


## Nouvelle saison de la ligue d'hiver (refusée tant qu'une saison court) ; réponse : league_received.
func league_new() -> int:
	return send_command("league_new", {})


## Date de la classique de la ligue (lot CH5) : "AAAA-MM-JJ" ou null (date retirée) ; réponse : league_received.
func league_classic(day) -> int:
	return send_command("league_classic", {"day": day})


## Pause de la saison de la ligue (lot CH8) : vrai la met en pause, faux la reprend ; réponse : league_received.
func league_pause(paused: bool) -> int:
	return send_command("league_pause", {"paused": paused})


## Cartes montrées au joueur (clés « id » ou « id:année »), notées dans collection_vue.json du profil ;
## pas de réponse (clé inconnue : error bad_args).
func collection_seen(keys: Array) -> int:
	return send_command("collection_seen", {"keys": keys})


## Bilan d'une séance de l'historique (`id` du message `history`). Réponse : history_session_received, ou error bad_args.
func history_session(session_id: String) -> int:
	return send_command("history_session", {"id": session_id})


## Rend un plan actif ; `start_date` "AAAA-MM-JJ" ou null (aujourd'hui). Réponse : plans, ou error plan_invalid.
func start_plan(plan_id: String, start_date = null) -> int:
	return send_command("start_plan", {"id": plan_id, "start_date": start_date})


func stop_plan() -> int:
	return send_command("stop_plan", {})


## Plan maison (lot O30, révision 1.5) : entraînements dans l'ordre, jours, semaines (null : autant qu'il
## en faut). Réponse : plans avec `created`, ou error plan_invalid.
func create_plan(workouts: Array, days: Array, weeks = null) -> int:
	return send_command("create_plan", {"workouts": workouts, "days": days, "weeks": weeks, "name": null})


## Écrit la FTP du dernier test (summary.ftp_test) ; `force` pour un résultat douteux. Réponse : settings,
## ou error (ftp_result_missing, ftp_result_doubtful, setting_invalid, busy).
func accept_ftp(force := false) -> int:
	return send_command("accept_ftp", {"force": force})


## Demande en cours : {cmd_id (dernier envoyé), cmd_ids, retries, timer, answers}. `answers` range les parties
## reçues par request_cmd_id : {request_cmd_id: {parts, got: {part: items}, truncated}}. Le dictionnaire est
## modifié sur place (pas réaffecté) pour que les références gardées par _process restent valables.
static func _reset_list_request(req: Dictionary, cmd_id: int) -> void:
	req.clear()
	req.merge({"cmd_id": cmd_id, "cmd_ids": [cmd_id], "retries": 0, "timer": 0.0, "answers": {}})


func _tick_list(req: Dictionary, cmd_name: String, list_name: String, error_message: String, delta: float) -> void:
	if req.is_empty():
		return
	req["timer"] = float(req.get("timer", 0.0)) + delta
	if req["timer"] < LIST_RETRY_S:
		return
	req["timer"] = 0.0
	req["retries"] = int(req.get("retries", 0)) + 1
	if req["retries"] > LIST_MAX_RETRIES:
		req.clear()
		list_failed.emit(list_name, error_message)
		return
	var cid := send_command(cmd_name, {})
	req["cmd_id"] = cid
	if not req.has("cmd_ids"):
		req["cmd_ids"] = []
	req["cmd_ids"].append(cid)


## Une partie de `routes` ou `workouts` : rangée sous son request_cmd_id ; liste émise quand toutes les
## parties d'une même réponse sont là. Une réponse à une demande qui n'est plus en cours est ignorée.
func _on_list_part(req: Dictionary, list_name: String, msg: Dictionary) -> void:
	if req.is_empty():
		return
	var rid := int(msg.get("request_cmd_id", -1))
	if not rid in req.get("cmd_ids", [req.get("cmd_id", -1)]):
		return
	var parts := maxi(1, int(msg.get("parts", 1)))
	var part := int(msg.get("part", 1))
	if part < 1 or part > parts:
		return
	if not req.has("answers"):
		req["answers"] = {}
	var answers: Dictionary = req["answers"]
	if not answers.has(rid) or int(answers[rid]["parts"]) != parts:
		answers[rid] = {"parts": parts, "got": {}, "truncated": false}
	var answer: Dictionary = answers[rid]
	var raw_items = msg.get("items", [])
	answer["got"][part] = raw_items if raw_items is Array else []
	answer["truncated"] = bool(answer["truncated"]) or bool(msg.get("truncated", false))
	req["timer"] = 0.0   # une seconde de plus pour la partie suivante
	if answer["got"].size() < parts:
		return
	var items: Array = []
	for i in range(1, parts + 1):
		items.append_array(answer["got"][i])
	var whole := {"type": list_name, "request_cmd_id": rid, "parts": parts, "items": items,
		"truncated": answer["truncated"]}
	req.clear()
	match list_name:
		"routes":
			routes_received.emit(items, whole)
		"route_imports":
			route_imports_received.emit(items, whole)
		_:
			workouts_received.emit(items, whole)


func _hello_payload() -> PackedByteArray:
	return JSON.stringify({
		"type": "hello",
		"v": CONTRACT_VERSION,
		"rev": CONTRACT_REV,
		"engine_version": engine_version
	}).to_utf8_buffer()


## Envoie une commande avec accusé (contrat §4) : renvoi toutes les 200 ms jusqu'à ce qu'un state
## porte last_cmd_id ≥ cmd_id, abandon après 3 s (signal command_failed). Renvoie le cmd_id.
func send_command(cmd_name: String, args: Dictionary = {}) -> int:
	_cmd_id_counter += 1
	var now := Time.get_ticks_usec()
	var cmd := {"cmd_id": _cmd_id_counter, "name": cmd_name, "args": args,
			"first_us": now, "last_us": now, "sends": 1, "cut": false}
	_pending.append(cmd)
	_hello_lock.lock()
	cmd["hello_gen"] = _hello_gen
	_send_cmd(cmd)
	_hello_lock.unlock()
	test_log("cmd_sent name=%s id=%d" % [cmd_name, _cmd_id_counter])
	return _cmd_id_counter


## Clés de hello_ack.config écrites telles quelles au journal (revue E1-07) : rien de personnel. Les autres
## (last_choices, ftp_w, profile…) ne sont nommées que par leur clé.
const HELLO_LOG_KEYS: Array[String] = ["gears_total", "theme", "chart", "difficulty_pct", "modes",
		"free_route_tag"]


static func hello_config_public(cfg: Dictionary) -> Dictionary:
	var out := {}
	for key in HELLO_LOG_KEYS:
		if cfg.has(key):
			out[key] = cfg[key]
	return out


## Ligne du journal pour hello_ack.config : clés sûres avec leur valeur, autres clés nommées seulement.
static func hello_config_log(cfg: Dictionary) -> String:
	var others: Array[String] = []
	for key in cfg.keys():
		if not str(key) in HELLO_LOG_KEYS:
			others.append(str(key))
	others.sort()
	return "%s ; autres clés : %s" % [JSON.stringify(hello_config_public(cfg)),
			", ".join(others) if not others.is_empty() else "aucune"]


func _send_cmd(cmd: Dictionary) -> void:
	_send_json({
		"type": "cmd",
		"v": CONTRACT_VERSION,
		"cmd_id": cmd["cmd_id"],
		"name": cmd["name"],
		"args": cmd["args"]
	})


func _ack_pending(last_cmd_id: int) -> void:
	var kept: Array[Dictionary] = []
	for cmd in _pending:
		if int(cmd["cmd_id"]) <= last_cmd_id:
			test_log("cmd_acked name=%s id=%d sends=%d" % [cmd["name"], cmd["cmd_id"], cmd["sends"]])
			command_acked.emit(cmd["name"], cmd["cmd_id"])
		else:
			kept.append(cmd)
	_pending = kept


func _resend_pending(now: int) -> void:
	var kept: Array[Dictionary] = []
	var failed: Array[String] = []
	_hello_lock.lock()   # aucun hello entre le test de _hello_gen et le renvoi (revue E1-02)
	for cmd in _pending:
		if not cmd["cut"] and int(cmd["hello_gen"]) != _hello_gen:
			# Un hello est parti depuis le premier envoi : plus aucune copie (le core la rejouerait), la commande
			# reste en attente de son accusé jusqu'au délai habituel.
			cmd["cut"] = true
			print("Commande « %s » (id %d) plus renvoyée : hello envoyé au core depuis" % [cmd["name"], cmd["cmd_id"]])
			test_log("cmd_cut name=%s id=%d sends=%d" % [cmd["name"], cmd["cmd_id"], cmd["sends"]])
		if now - int(cmd["first_us"]) >= CMD_TIMEOUT_US:
			# Un appui abandonné n'est pas rejoué : la commande est simplement oubliée.
			print("Commande « %s » (id %d) abandonnée : aucun accusé du core en 3 s%s" % [cmd["name"], cmd["cmd_id"],
					" (coupée par un hello : peut-être exécutée)" if cmd["cut"] else ""])
			test_log("cmd_failed name=%s id=%d after_ms=%d sends=%d cut=%d"
					% [cmd["name"], cmd["cmd_id"], (now - int(cmd["first_us"])) / 1000, cmd["sends"], int(cmd["cut"])])
			# Coupée par un hello : le core était injoignable (son bandeau est déjà là) et l'a peut-être exécutée ;
			# pas de second bandeau « sans réponse ».
			if not cmd["cut"]:
				failed.append(str(cmd["name"]))
			continue
		if not cmd["cut"] and now - int(cmd["last_us"]) >= CMD_RESEND_US:
			cmd["last_us"] = now
			cmd["sends"] = int(cmd["sends"]) + 1
			_send_cmd(cmd)
		kept.append(cmd)
	_hello_lock.unlock()
	_pending = kept
	for cmd_name in failed:
		command_failed.emit(cmd_name)


func _exit_tree() -> void:
	if not _bound:
		return
	_hb_stop = true
	if _hb_thread:
		_hb_thread.wait_to_finish()
	_send_json({
		"type": "bye",
		"v": CONTRACT_VERSION
	})
	_peer.close()
