extends SceneTree

## Recherche des appareils relancée quand sa réponse finale se perd (lot TI2) : pendant un gel de l'engine, le
## tampon UDP déborde de trames `state` et le seul `scan_results` final se perdait (banc des menus, scénario
## `appareils`, écran resté « Recherche en cours… »). Client IPC sans port ouvert : envois sans effet. Même lot :
## gestes simulés du banc accusés par un identifiant, copies ignorées.
## Lancement : godot --headless --path engine --script res://tests/unit/test_ipc_relances.gd

const IpcClientScript := preload("res://scripts/ipc_client.gd")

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
	var c = IpcClientScript.new()
	var errors: Array = []
	var results: Array = []
	c.error_received.connect(func(code: String, _m: String) -> void: errors.append(code))
	c.scan_results_received.connect(func(m: Dictionary) -> void: results.append(m))
	var t0: int = Time.get_ticks_usec()
	var first: int = c.scan_devices(8.0)
	c._tick_scan(t0 + 13_000_000)
	_check(c._pending_scan["cmd_ids"] == [first], "pas de relance avant la durée de recherche + 6 s")
	c._on_scan_results({"type": "scan_results", "done": false, "items": []})
	_check(not c._pending_scan.is_empty(), "réponse « en cours » : toujours en attente de la fin")
	c._tick_scan(t0 + 14_500_000)
	_check(c._pending_scan["cmd_ids"].size() == 2 and c._pending_scan["retries"] == 1,
		"réponse finale perdue (gel de 12 s) : recherche renvoyée")
	c._on_scan_results({"type": "scan_results", "done": true, "items": [{}, {}, {}]})
	_check(c._pending_scan.is_empty() and results.size() == 2, "réponse finale reçue : plus de relance, écran servi")
	var t1: int = Time.get_ticks_usec()
	c.scan_devices(8.0)
	for i in 3:
		c._tick_scan(t1 + (i + 1) * 15_000_000)
	_check(errors == ["scan_failed"] and c._pending_scan.is_empty(), "sans réponse après 2 relances : erreur scan_failed")
	c.scan_devices(8.0)
	c._on_error("busy", "Recherche des appareils impossible pendant une séance.")
	_check(c._pending_scan.is_empty(), "recherche refusée (séance en cours) : pas de relance")
	c.scan_devices(8.0)
	c._on_error("busy", "garage")
	_check(not c._pending_scan.is_empty(), "autre refus « busy » : la recherche reste suivie")
	_check(c._test_first_time({"action": "key"}), "message de test sans identifiant : joué")
	_check(c._test_first_time({"action": "mouse", "test_id": 7}), "geste simulé : joué à la première lecture")
	_check(not c._test_first_time({"action": "mouse", "test_id": 7}), "copie renvoyée du même geste : ignorée (pas de double appui)")
	for i in 300:
		c._test_first_time({"action": "key", "test_id": 1000 + i})
	_check(c._test_ids_seen.size() == 256, "identifiants gardés : les 256 derniers")
	_check_history(c)
	c.free()
	print("test_ipc_relances : %d vérifications, %d échecs" % [_checked, _failures])
	quit(1 if _failures > 0 else 0)


## Historique (6.0.1) : réponse `history` perdue pendant un gel (banc des menus du 6/12, `historique_ftp`) : relancée.
func _check_history(c) -> void:
	var got: Array = []
	c.history_received.connect(func(m: Dictionary) -> void: got.append(m))
	var first: int = c.list_history()
	c._tick_history(9.0)
	_check(c._pending_history["cmd_ids"] == [first], "historique : pas de relance avant 10 s (calcul long sur le PC)")
	c._tick_history(1.5)
	_check(c._pending_history["cmd_ids"].size() == 2, "historique sans réponse après 10 s : demande renvoyée")
	c._on_history({"type": "history", "sessions": [], "weeks": [], "ftp_tests": []})
	_check(c._pending_history.is_empty() and got.size() == 1, "historique reçu : plus de relance, écran servi")
	c.list_history()
	for i in 8:
		c._tick_history(10.5)
	_check(c._pending_history.is_empty(), "sans réponse après 6 relances : plus de relance (écran « Chargement… » comme avant)")
