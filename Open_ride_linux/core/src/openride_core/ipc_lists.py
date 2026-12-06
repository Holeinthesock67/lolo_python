"""Formatage et découpage des messages IPC routes, workouts et plans (Contrat v1.1, Lot N2).

Construit les réponses aux commandes `list_routes` et `list_workouts`, avec limitation
à 200 éléments au plus, découpage en datagrammes de 60 000 octets au plus et profils
ERG limités à 30 triplets. Révision 1.3 (lot O12) : fiche des parcours (`stats`, `library`),
`unit` des entraînements, message `plans` (réponse à `list_plans`, `start_plan`, `stop_plan`).
Révision 1.5 (lot O28) : messages `history` et `history_session` (historique du menu).
Révision 1.12 (lot CO3) : message `coach` (séance conseillée, réponse à `get_coach` et aux saisies du conseil).
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

log = logging.getLogger("ipc_lists")

MAX_ITEMS = 200
MAX_DATAGRAM_BYTES = 60_000
MAX_PROFILE_TRIPLETS = 30


MAX_PLANS = 50
MAX_LATE = 7


def route_stats_to_dict(stats: Any, ftp_w: float) -> dict[str, Any] | None:
    """Fiche calculée d'un parcours (lot O15), réduite pour le menu : durée estimée à la FTP."""
    from .route_stats import duration_at, stats_usable

    if not stats_usable(stats):
        return None
    main = stats.get("main_climb")
    return {
        "distance_m": stats.get("distance_m"),
        "gain_m": stats.get("gain_m"),
        "max_grade_pct": stats.get("max_grade_pct"),
        "duration_s": duration_at(stats, ftp_w),
        "difficulty": stats.get("difficulty"),
        "main_climb": {k: main.get(k) for k in ("length_m", "gain_m", "avg_grade_pct", "category")}
        if isinstance(main, dict) else None,
    }


def _route_terrain(stats: dict[str, Any] | None) -> str | None:
    """Terrain d'un parcours pour le conseil d'équipement (révision 1.4, lot V11) ; `None` sans fiche."""
    from .equipment import route_terrain

    if not stats or not stats.get("distance_m"):
        return None
    return route_terrain(float(stats["distance_m"]), float(stats.get("gain_m") or 0.0))


def route_entry_to_dict(entry: Any, ftp_w: float = 250.0) -> dict[str, Any]:
    """Convertit un RouteEntry du catalogue vers la structure du contrat routes.schema.json."""
    out = {
        "id": entry.id,
        "name": entry.name,
        "status": entry.status,
        "length_m": round(entry.length_m, 1) if entry.length_m is not None else None,
        "route_type": entry.route_type,
        "has_terrain": bool(entry.has_terrain),
        "error": entry.error,
    }
    stats = route_stats_to_dict(getattr(entry, "stats", None), ftp_w)
    if stats is not None:
        out["stats"] = stats
    out["terrain"] = _route_terrain(stats)
    pin = getattr(entry, "pin", None)
    if pin:   # épingle du globe, sélecteur de parcours (lot SP1, révision en attente SP1)
        out["pin"] = {"lat": pin["lat"], "lon": pin["lon"], "place": pin.get("place", "")}
    library = getattr(entry, "library", None)
    if library:
        out["library"] = {"description": library.get("description"), "region": library.get("region"),
                          "tags": list(library.get("tags", []))}
    return out


def workout_info_to_dict(w: Any, ftp_w: float = 250.0) -> dict[str, Any]:
    """Convertit un WorkoutInfo vers la structure du contrat workouts.schema.json.

    Les blocs en watts absolus d'un `.erg` (lot O9) sont ramenés à `ftp_w` dans le profil.
    """
    if w.error is not None:
        return {
            "id": w.id,
            "name": w.name,
            "duration_s": 0.0,
            "block_count": 0,
            "selectable": False,
            "error": w.error,
            "profile": [],
            "profile_truncated": False,
        }

    profile_triplets: list[list[float]] = []
    for b in w.profile[:MAX_PROFILE_TRIPLETS]:
        start, end = b.profile_fracs(ftp_w)
        profile_triplets.append([
            round(b.duration_s, 1),
            round(start, 4),
            round(end, 4),
        ])

    return {
        "id": w.id,
        "name": w.name,
        "duration_s": round(w.duration_s, 1),
        "block_count": len(w.profile),
        "selectable": True,
        "error": None,
        "profile": profile_triplets,
        "profile_truncated": len(w.profile) > MAX_PROFILE_TRIPLETS,
        # Révision 1.3 (lot O12) : cibles du fichier en watts absolus (`.erg`), profil ramené à la FTP.
        "unit": "watts" if w.profile and all(b.absolute for b in w.profile) else "ftp",
    }


def chunk_list_message(
    msg_type: str,
    request_cmd_id: int,
    items: list[dict[str, Any]],
    truncated: bool,
    max_bytes: int = MAX_DATAGRAM_BYTES,
) -> list[dict[str, Any]]:
    """Découpe une liste d'éléments en parties (datagrammes UDP) de max_bytes au plus."""
    single_msg = {
        "type": msg_type,
        "v": 1,
        "request_cmd_id": request_cmd_id,
        "part": 1,
        "parts": 1,
        "truncated": truncated,
        "items": items,
    }
    raw = json.dumps(single_msg, separators=(",", ":")).encode("utf-8")
    if len(raw) <= max_bytes:
        return [single_msg]

    # Découpage en parties
    chunks: list[list[dict[str, Any]]] = []
    current_chunk: list[dict[str, Any]] = []

    header_template = {
        "type": msg_type,
        "v": 1,
        "request_cmd_id": request_cmd_id,
        "part": 999,
        "parts": 999,
        "truncated": truncated,
        "items": [],
    }
    header_bytes = len(json.dumps(header_template, separators=(",", ":")).encode("utf-8")) + 2
    current_bytes = header_bytes

    for item in items:
        item_bytes = len(json.dumps(item, separators=(",", ":")).encode("utf-8")) + 1
        if current_chunk and (current_bytes + item_bytes > max_bytes):
            chunks.append(current_chunk)
            current_chunk = [item]
            current_bytes = header_bytes + item_bytes
        else:
            current_chunk.append(item)
            current_bytes += item_bytes

    if current_chunk:
        chunks.append(current_chunk)

    total_parts = len(chunks) or 1
    out: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks, 1):
        out.append({
            "type": msg_type,
            "v": 1,
            "request_cmd_id": request_cmd_id,
            "part": idx,
            "parts": total_parts,
            "truncated": truncated,
            "items": chunk,
        })
    return out


WORLD_HEADER_MARGIN = 600     # place réservée aux champs propres à chaque message du menu du monde ouvert


def build_world_messages(msg_type: str, request_cmd_id: int, key: str, items: list[dict[str, Any]],
                         truncated: bool = False, extra: dict[str, Any] | None = None,
                         max_bytes: int = MAX_DATAGRAM_BYTES) -> list[dict[str, Any]]:
    """Messages `places` (`items`, recherche du globe ; `world_map` et `world_regions` retirés au lot MO3) : parties
    de 60 000 octets au plus, champs `extra` répétés dans chaque partie (révision 1.5, lot W11)."""
    parts = chunk_list_message(msg_type, request_cmd_id, items, truncated, max_bytes=max_bytes - WORLD_HEADER_MARGIN)
    out = []
    for p in parts:
        msg = {k: v for k, v in p.items() if k != "items"}
        msg.update(extra or {})
        msg[key] = p["items"]
        out.append(msg)
    return out


def build_routes_messages(
    request_cmd_id: int,
    routes_root: Path,
    gpx_dir: Path,
    max_items: int = MAX_ITEMS,
    max_bytes: int = MAX_DATAGRAM_BYTES,
    ftp_w: float = 250.0,
) -> list[dict[str, Any]]:
    """Lit le catalogue et produit les messages `routes` (1 à parts parties)."""
    from .catalog import list_routes

    entries = list_routes(routes_root=routes_root, gpx_dir=gpx_dir)
    truncated = len(entries) > max_items
    items = [route_entry_to_dict(e, ftp_w) for e in entries[:max_items]]
    return chunk_list_message("routes", request_cmd_id, items, truncated, max_bytes=max_bytes)


def build_workouts_messages(
    request_cmd_id: int,
    workouts_dir: Path,
    max_items: int = MAX_ITEMS,
    max_bytes: int = MAX_DATAGRAM_BYTES,
    ftp_w: float = 250.0,
) -> list[dict[str, Any]]:
    """Lit les entraînements et produit les messages `workouts` (1 à parts parties)."""
    from .workout import list_workouts

    workouts = list_workouts(workouts_dir)
    truncated = len(workouts) > max_items
    items = [workout_info_to_dict(w, ftp_w) for w in workouts[:max_items]]
    return chunk_list_message("workouts", request_cmd_id, items, truncated, max_bytes=max_bytes)


def _plan_entry(entry: dict[str, Any], plan: Any, ftp_w: float, workouts_dir: Path | None) -> dict[str, Any]:
    """Séance d'un plan pour le menu : nom de l'entraînement et TSS estimé ajoutés."""
    from . import ftp_test
    from .tools.workouts import estimate_metrics
    from .workout import WorkoutError, load_workout, workout_path

    wid = entry["workout"]
    name, tss = wid, None
    try:
        kind = ftp_test.kind_of(wid)
        w = ftp_test.planned_workout(kind, ftp_w) if kind else load_workout(workout_path(workouts_dir, wid))
        name, tss = w.name, round(estimate_metrics(w, ftp_w)["tss"], 1)
    except (WorkoutError, ftp_test.FtpTestError, OSError):
        pass
    return {"week": entry["week"], "day": entry["day"], "date": entry["date"], "workout": wid,
            "name": name, "duration_s": entry["duration_s"], "tss": tss, "done": entry["done"]}


def plan_day_entry(active: dict[str, Any] | None) -> dict[str, Any] | None:
    """Séance que lance `start` avec `plan_day` : la première du jour pas encore faite, sinon la
    première en retard encore rattrapable ; None s'il n'y en a pas."""
    if not active:
        return None
    for entry in active["today"]:
        if not entry["done"]:
            return entry
    return active["late"][0] if active["late"] else None


def build_plans_message(request_cmd_id: int, ftp_w: float, plans_dir: Path | None = None,
                        workouts_dir: Path | None = None, state_path: Path | None = None,
                        activities_dir: Path | None = None, on: Any = None, curve_cache_path: Path | None = None,
                        sources: Any = None) -> dict[str, Any]:
    """Message `plans` : plans du dossier (50 au plus) et suivi du plan actif (lot O12).

    Lot PP8b : avec `curve_cache_path` et `sources`, `active.curve` compare ta courbe avant et depuis le début du
    plan (`power_curve.plan_curve_change`) ; une courbe illisible laisse le suivi sans elle."""
    from . import plans

    infos = plans.list_plans(plans_dir, workouts_dir)
    st = plans.load_state(state_path)
    items = [{"id": i.id, "name": i.name, "weeks": i.weeks, "sessions": i.sessions,
              "active": bool(st and st.plan_id == i.id), "error": i.error} for i in infos[:MAX_PLANS]]
    active = None
    if st is not None:
        try:
            plan = plans.load_plan(st.plan_id, plans_dir, workouts_dir)
        except plans.PlanError as exc:
            log.warning("Plan actif illisible : %s", exc)
        else:
            res = plans.today(plan, st.start, plans.history_sessions(activities_dir, ftp_w), on)
            late = [e for e in res["late"] if e["catch_up"]][:MAX_LATE]
            active = {
                "id": plan.id, "name": plan.name, "start": res["start"], "week": res["week"],
                "weeks": res["weeks"], "finished": res["finished"], "done": res["done"], "total": res["total"],
                "done_pct": res["done_pct"],
                "today": [_plan_entry(e, plan, ftp_w, workouts_dir) for e in res["today"]],
                "late": [_plan_entry(e, plan, ftp_w, workouts_dir) for e in late],
                "next": _plan_entry(res["next"], plan, ftp_w, workouts_dir) if res["next"] else None,
            }
            day = plan_day_entry(active)
            active["plan_day"] = day["workout"] if day else None
            if curve_cache_path is not None and sources is not None:
                active["curve"] = _plan_curve(activities_dir, curve_cache_path, sources, st.start)
    return {"type": "plans", "v": 1, "request_cmd_id": request_cmd_id, "items": items,
            "truncated": len(infos) > MAX_PLANS, "active": active}


def _plan_curve(activities_dir: Path | None, cache_path: Path, sources: Any, start: Any) -> list[dict[str, Any]]:
    """`active.curve` du message `plans` (lot PP8b) : [{s, before, after}] des durées de 5 s, 1 min, 5 min et 20 min
    où tu as un effort depuis le début du plan ; [] si rien n'est lisible."""
    from datetime import datetime

    from . import profiles
    from .tools import power_curve

    try:
        act = Path(activities_dir) if activities_dir is not None else profiles.current().activities_dir
        kept = power_curve.kept_sessions(power_curve.session_entries(act, Path(cache_path)), tuple(sources))
        start_ts = datetime.combine(start, datetime.min.time()).timestamp()
        return power_curve.plan_curve_change(kept, start_ts)
    except Exception:
        log.exception("Courbe avant et après le plan illisible")
        return []


def best_effort_w(activities_dir: Path, cache_path: Path, sources: Any, seconds: int, now: float) -> float | None:
    """Meilleur effort de `seconds` s sur les 6 mois avant `now`, en W, de toutes les séances comptées (lot PP8b,
    entraînement calé sur la courbe) ; None sans effort de cette durée."""
    from .tools import power_curve

    kept = power_curve.kept_sessions(power_curve.session_entries(Path(activities_dir), Path(cache_path)),
                                     tuple(sources))
    return power_curve.best_watts(kept, seconds, start=now - power_curve.WINDOWS["months6"] * 86400.0)


MAX_SUMMARY_BLOCKS = 24


def summary_extras(records: list[dict[str, Any]], events: list[dict[str, Any]],
                   ftp_w: float) -> dict[str, Any]:
    """Champs du bilan enrichi (contrat v1.1), calculés comme `openride-core summary`.

    Reprend `tools/session_summary.py` sur les enregistrements en mémoire, sans relire le
    journal ; tout champ incalculable vaut `null`.
    """
    from .tools.session_summary import Session, compute_summary

    res: dict[str, Any] | None = None
    if records:
        try:
            res = compute_summary(Session(records, events, "jsonl"), ftp_w)
        except Exception:
            log.exception("Erreur lors du calcul du bilan enrichi")

    def pick(key: str, ndigits: int) -> float | None:
        value = res.get(key) if res else None
        return round(value, ndigits) if value is not None else None

    blocks = None
    blocks_truncated = False
    if res and res.get("erg") and res["erg"].get("blocks"):
        triplets = [
            [int(b["block"]), float(b["avg_power_w"]),
             float(b["target_w"]) if b.get("target_w") is not None else None]
            for b in res["erg"]["blocks"]
        ]
        blocks_truncated = len(triplets) > MAX_SUMMARY_BLOCKS
        blocks = triplets[:MAX_SUMMARY_BLOCKS]

    powers = [max(0.0, float(r["power"])) for r in records if r.get("power") is not None]
    cads = [float(r["cadence"]) for r in records if r.get("cadence")]
    hrs = [float(r["hr"]) for r in records if r.get("hr")]
    return {
        "np_w": pick("np_w", 1),
        "intensity_factor": pick("if", 2),
        "tss": pick("tss", 1),
        "elevation_gain_m": pick("elevation_gain_m", 1),
        "avg_cadence_rpm": round(sum(cads) / len(cads), 1) if cads else None,
        "avg_hr_bpm": round(sum(hrs) / len(hrs), 1) if hrs else None,
        "max_power_w": round(max(powers), 1) if powers else None,
        "blocks": blocks,
        "blocks_truncated": blocks_truncated,
        # Lot N20 (révision 1.10) : courbe réduite de la puissance pour le graphique du bilan.
        "power_profile": res.get("power_profile") if res else None,
        # Lot AS5 (révision 1.5) : temps dans la roue et énergie économisée, seulement avec des bots.
        **({k: res[k] for k in ("draft_time_s", "draft_kj")} if res and "draft_time_s" in res else {}),
    }


# --- historique (lot O28, révision 1.5) ------------------------------------------------------

MAX_HISTORY_SESSIONS = 60
MAX_HISTORY_CARDS = 8   # cartes posées sur une séance de l'historique (lot BC6)
MAX_HISTORY_WEEKS = 8
MAX_HISTORY_FTP_TESTS = 20
HISTORY_SESSION_KEYS = ("date", "route", "duration_s", "distance_m", "elevation_gain_m", "avg_power_w",
                        "np_w", "if", "tss", "status", "workout")


def build_history_message(request_cmd_id: int, ftp_w: float, activities_dir: Path,
                          earned: list[tuple[float, str]] | None = None) -> dict[str, Any]:
    """Réponse à `list_history` : séances, cumul par semaine et tests de FTP, calculés comme
    `openride-core history` et `ftp-test --history` (mêmes arrondis, même cache). `earned` : cartes de la
    collection gagnées (début de la séance, clé), posées sur leur séance (`cards`, révision 1.8, lot BC6)."""
    from . import ftp_test
    from .tools.history import MATCH_TOLERANCE_S, compute_history

    hist = compute_history(activities_dir, ftp=ftp_w, weeks=MAX_HISTORY_WEEKS)
    sessions = []
    for s in hist["sessions"]:
        if s["status"] == "error":
            continue
        entry = {"id": s["filename"], **{k: s[k] for k in HISTORY_SESSION_KEYS}}
        start = s.get("start_ts")
        keys = [k for ts, k in earned or [] if start is not None and abs(ts - start) <= MATCH_TOLERANCE_S]
        if keys:
            entry["cards"] = keys[:MAX_HISTORY_CARDS]
        sessions.append(entry)
    unreadable = sum(1 for s in hist["sessions"] if s["status"] == "error")
    tests = []
    for _path, r in reversed(ftp_test.find_results(activities_dir / ".journal")):
        tests.append({"date": time.strftime("%Y-%m-%d %H:%M", time.localtime(r.ts)) if r.ts else None,
                      "ftp_w": r.ftp_w, "previous_ftp_w": r.previous_ftp_w,
                      "warnings": list(r.warnings), "reliable": r.reliable})
    weeks = [{k: w[k] for k in ("week", "start_date", "count", "duration_s", "distance_m",
                                "elevation_gain_m", "tss")} for w in hist["weeks"]]
    return {"type": "history", "v": 1, "request_cmd_id": request_cmd_id,
            "sessions": sessions[:MAX_HISTORY_SESSIONS],
            "truncated": len(sessions) > MAX_HISTORY_SESSIONS, "unreadable": unreadable,
            "weeks": weeks, "ftp_tests": tests[:MAX_HISTORY_FTP_TESTS]}


def history_file(activities_dir: Path, session_id: str) -> Path | None:
    """Fichier d'une séance de l'historique (`id` du message `history`) ; None s'il n'y en a pas."""
    from .tools.history import _discover_files

    fits, jsonls = _discover_files(activities_dir)
    return next((p for p in fits + jsonls if p.name == session_id), None)


class HistoryError(Exception):
    """Séance de l'historique illisible (fichier devenu vide, tronqué ou effacé)."""


def build_history_session(request_cmd_id: int, session_id: str, path: Path, ftp_w: float) -> dict[str, Any]:
    """Réponse à `history_session` : le bilan d'une séance passée, de la forme du bilan de fin de séance
    (`state.summary`), calculé comme `openride-core summary` (lève HistoryError)."""
    from .fit_export import summarize
    from .tools.session_summary import SummaryError, load_session

    try:
        session = load_session(path)
    except SummaryError as exc:
        raise HistoryError(str(exc)) from exc
    s = summarize(session.records, session.events)
    summary = {
        "duration_s": round(s.timer_s, 1),
        "distance_m": round(s.distance_m, 1),
        "avg_power_w": round(s.avg_power or 0.0, 1),
        "fit_path": str(path) if session.fmt == "fit" else None,
        **summary_extras(session.records, session.events, ftp_w),
    }
    return {"type": "history_session", "v": 1, "request_cmd_id": request_cmd_id, "id": session_id,
            "summary": summary}


COACH_WORKOUT_KEYS = ("id", "name", "need", "dominant_zone", "tss_estimate")


def _coach_workout(w: dict[str, Any] | None) -> dict[str, Any] | None:
    if w is None:
        return None
    return {**{k: w[k] for k in COACH_WORKOUT_KEYS}, "duration_s": int(w["duration_min"]) * 60}


def build_coach_message(request_cmd_id: int, advice: dict[str, Any]) -> dict[str, Any]:
    """Message `coach` (lot CO3) depuis le conseil de `coach.advice_today` : mêmes clés que
    `openride-core coach --json`, durées en secondes ; `route` : séance de jeu calibrée (lot CO9) ou null."""
    workout = _coach_workout(advice["workout"])
    return {"type": "coach", "v": 1, "request_cmd_id": request_cmd_id, "date": advice["date"],
            "need": advice["need"], "need_label": advice["need_label"], "rule": advice["rule"],
            "reason": advice["reason"], "duration_s": int(advice["duration_min"]) * 60,
            "tss_estimate": workout["tss_estimate"] if workout else None,
            "notes": list(advice["notes"]), "alternatives": list(advice["alternatives"]),
            "workout": workout, "other_workouts": [_coach_workout(w) for w in advice["other_workouts"]],
            "route": advice.get("route"), "details": advice["details"],
            "week_goal": advice.get("week_goal")}   # lot OS1 : objectif de la semaine, facultatif


# --- collection de cartes (série BC, lot BC2, contrat IPC révision 1.8) -----------------------

def is_valid_collection_key(key: str, cards_by_id: dict[str, Any]) -> bool:
    """Vérifie si une clé correspond à une carte du catalogue (ou carte_saison:année)."""
    if not isinstance(key, str):
        return False
    if ":" in key:
        cid, sep, edition_str = key.partition(":")
        card = cards_by_id.get(cid)
        if card is None or card.kind not in ("saison", "ligue"):
            return False
        if not edition_str.isdigit():
            return False
        edition = int(edition_str)
        if card.kind == "ligue":   # trophée de la ligue d'hiver : édition = numéro de saison (lot CH4b)
            return 1 <= edition <= 9999
        return 2000 <= edition <= 2100
    card = cards_by_id.get(key)
    if card is None:
        return False
    if card.kind in ("saison", "ligue"):
        return False
    return True


def curve_cache(profile_ctx: Any, journal_dir: Path, given: Path | None = None) -> Path:
    """Cache de la courbe de puissance (série PP) : celui donné, sinon celui du profil pour ses propres journaux,
    sinon un cache à côté des activités lues (dossier donné : jamais le cache du profil pour d'autres séances)."""
    if given is not None:
        return Path(given)
    own = getattr(profile_ctx, "journal_dir", None)
    if own is not None and Path(journal_dir) == Path(own) and getattr(profile_ctx, "mmp_cache", None) is not None:
        return Path(profile_ctx.mmp_cache)
    return Path(journal_dir).parent / ".cache" / "mmp.json"


def collection_powers(profile_ctx: Any, journal_dir: Path) -> dict[str, dict[int, float]]:
    """Meilleurs efforts par journal pour les trophées de puissance (lot PP7b), depuis le cache de la
    courbe (lot PP1) ; un cache ou une séance illisible laisse la collection sans ces cartes."""
    from .tools import power_curve

    try:
        return power_curve.session_powers(Path(journal_dir).parent, curve_cache(profile_ctx, journal_dir))
    except Exception:
        log.exception("Collection : courbe de puissance illisible, trophées de puissance ignorés")
        return {}


def collection_league(profile_ctx: Any) -> list[Any]:
    """Trophées des saisons closes de la ligue d'hiver du profil (lot CH4b), pour la Collection : `ligue.json` et
    `ligue_saison_<n>.json` à côté des records, en lecture seule ; illisibles : aucun trophée."""
    from . import league

    records = getattr(profile_ctx, "records_path", None)
    if records is None:
        return []
    try:
        return league.trophies(Path(records).with_name(league.FILE_NAME))
    except Exception:
        log.exception("Collection : saisons de la ligue illisibles, trophées de la ligue ignorés")
        return []


def build_collection_message(request_cmd_id: int, profile_ctx: Any,
                             journal_dir: Path | None = None,
                             table_path: Path | None = None,
                             now: float | None = None) -> dict[str, Any]:
    """Réponse à `list_collection` : cartes du catalogue, cartes gagnées, avancement des autres."""
    from .collection import card_line, evaluate, load_catalogue, load_seen, new_cards, seen_path
    from .config import WORKOUTS_DIR
    from .garage import workout_duration_finder
    from .garage import CACHE_NAME
    from .progression import FactsCache, load_table, recompute

    journal_dir = journal_dir or profile_ctx.journal_dir
    table_path = table_path or getattr(profile_ctx, "table_path", None)
    table = load_table(table_path)
    cards = load_catalogue(table=table)
    cache = FactsCache(journal_dir / CACHE_NAME)
    progress = recompute(journal_dir, table, workout_duration_finder(WORKOUTS_DIR), cache=cache,
                         counted=profile_ctx.counted_sources, owns=profile_ctx.owns, since=getattr(profile_ctx, "stats_since", None))
    col = evaluate(progress, cards, table, now=now, powers=collection_powers(profile_ctx, journal_dir),
                   league=collection_league(profile_ctx))
    seen = load_seen(seen_path(profile_ctx.root))

    return {
        "type": "collection",
        "v": 1,
        "request_cmd_id": request_cmd_id,
        "cards_count": len(cards),
        "first_time": seen is None,
        "cards": [
            {
                "id": c.id,
                "title": c.title,
                "text": c.text,
                "family": c.family,
                "rarity": c.rarity,
                "visual": c.visual,
            }
            for c in cards
        ],
        "earned": [card_line(e) for e in col.earned],
        "remaining": [
            {"id": cid, "value": v, "target": t}
            for cid, (v, t) in col.progress.items()
        ],
        "new": [e.key for e in new_cards(col, seen)],
    }


def collection_earned(profile_ctx: Any, journal_dir: Path | None = None,
                      table_path: Path | None = None, now: float | None = None) -> list[tuple[float, str]]:
    """Cartes gagnées du profil en cours, (début de la séance, clé), pour l'historique (lot BC6)."""
    from .collection import evaluate, load_catalogue
    from .config import WORKOUTS_DIR
    from .garage import CACHE_NAME, workout_duration_finder
    from .progression import FactsCache, load_table, recompute

    journal_dir = journal_dir or profile_ctx.journal_dir
    table_path = table_path or getattr(profile_ctx, "table_path", None)
    table = load_table(table_path)
    progress = recompute(journal_dir, table, workout_duration_finder(WORKOUTS_DIR),
                         cache=FactsCache(journal_dir / CACHE_NAME),
                         counted=profile_ctx.counted_sources, owns=profile_ctx.owns, since=getattr(profile_ctx, "stats_since", None))
    col = evaluate(progress, load_catalogue(table=table), table, now=now,
                   powers=collection_powers(profile_ctx, journal_dir), league=collection_league(profile_ctx))
    return [(e.start_ts, e.key) for e in col.earned if e.start_ts is not None]


def record_collection_seen(profile_ctx: Any, keys: list[str],
                           catalogue_cards: tuple[Any, ...] | None = None) -> set[str]:
    """Valide les clés et les ajoute à `collection_vue.json` du profil en cours (lot BC2)."""
    from .collection import load_catalogue, load_seen, save_seen, seen_path

    if not isinstance(keys, list):
        raise ValueError("collection_seen attend une liste 'keys'")
    if catalogue_cards is None:
        catalogue_cards = load_catalogue()
    cards_by_id = {c.id: c for c in catalogue_cards}
    for k in keys:
        if not is_valid_collection_key(k, cards_by_id):
            raise ValueError(f"Clé de collection inconnue : {k!r}")

    path = seen_path(profile_ctx.root)
    existing = load_seen(path)
    current = set() if existing is None else existing
    current.update(keys)
    save_seen(path, current)
    return current


def rider_curve(activities_dir: Path, cache_path: Path, sources: Any, ftp_w: float,
                now: float | None = None) -> tuple[tuple[float, float], ...] | None:
    """Courbe du cycliste en % de sa FTP pour l'effort des bots (série PP, lot PP6) : meilleur effort par durée,
    libre ou ERG, des 6 semaines, sinon des 6 mois (`bot_effort.personal_curve`)."""
    import time as _time

    from . import bot_effort
    from .tools import power_curve as pc

    now = _time.time() if now is None else now
    kept = pc.kept_sessions(pc.session_entries(activities_dir, cache_path), tuple(sources))
    if not kept:
        return None
    m6 = pc.window_curve(kept, pc.WINDOWS["months6"], now)
    w6 = pc.window_curve(kept, pc.WINDOWS["weeks6"], now)
    return bot_effort.personal_curve(w6["points"], m6["points"], ftp_w)


def compute_summary_power(journal_path: Path, ftp_w: float, activities_dir: Path, cache_path: Path,
                          sources: Any, since: float | None = None) -> dict[str, Any] | None:
    """Records de puissance et signal « FTP à revoir » du bilan (série PP, lot PP4) : `tools.power_records`.
    `since` : remise à zéro des statistiques (lot RZ1), pour les records seulement."""
    from .tools.power_records import session_report

    return session_report(journal_path, ftp_w, activities_dir, cache_path, sources, since=since)


def compute_summary_collection(profile_ctx: Any,
                               journal_dir: Path | None = None,
                               table_path: Path | None = None,
                               now: float | None = None) -> dict[str, Any] | None:
    """Calcule l'annonce facultative summary.collection ({card, others}) à la fin d'une séance (lot BC2)."""
    from .collection import announcement, card_line, evaluate, load_catalogue, load_seen, seen_path
    from .config import WORKOUTS_DIR
    from .garage import workout_duration_finder
    from .garage import CACHE_NAME
    from .progression import FactsCache, load_table, recompute

    journal_dir = journal_dir or profile_ctx.journal_dir
    table_path = table_path or getattr(profile_ctx, "table_path", None)
    table = load_table(table_path)
    cards = load_catalogue(table=table)
    cache = FactsCache(journal_dir / CACHE_NAME)
    progress = recompute(journal_dir, table, workout_duration_finder(WORKOUTS_DIR), cache=cache,
                         counted=profile_ctx.counted_sources, owns=profile_ctx.owns, since=getattr(profile_ctx, "stats_since", None))
    col = evaluate(progress, cards, table, now=now, powers=collection_powers(profile_ctx, journal_dir),
                   league=collection_league(profile_ctx))
    seen = load_seen(seen_path(profile_ctx.root))
    ann = announcement(col, seen)
    if ann.card is None:
        return None
    return {
        "card": card_line(ann.card),
        "others": ann.others,
    }


# --- Ma puissance (série PP, lot PP3, révision 1.35) -------------------------------------------------

POWER_CURVE_MAX_BYTES = 4096


def _curve_point(p: dict[str, Any] | None) -> dict[str, Any] | None:
    """Point compact d'une fenêtre : {w, e, d, r, k} (watts, effort, date, parcours, entraînement), None sans effort."""
    if not p or p.get("watts") is None:
        return None
    sess = p.get("session") or {}
    return {"w": p["watts"], "e": p["effort"], "d": p["date"], "r": sess.get("route_id"),
            "k": sess.get("workout_id")}


def _fitness_of(activities_dir: Path, ftp_w: float, sources, now: float) -> dict[str, Any] | None:
    """Courbe de forme (lot FO1) : condition et fatigue du coach (`coach.fitness_series`) depuis les séances
    comptées du profil et le cache du conseil ; None si rien n'est lisible (la courbe de puissance reste)."""
    from datetime import date

    from . import coach

    try:
        table = coach.load_table()
        today = date.fromtimestamp(now)
        facts = coach.collect_facts(activities_dir, ftp_w, today, table, counted_sources=tuple(sources))
        return coach.fitness_series(facts, today, table)
    except Exception:
        log.exception("Courbe de forme illisible pour « Ma puissance »")
        return None


def build_power_curve_message(request_cmd_id: int, ftp_w: float, activities_dir: Path, cache_path: Path,
                              sources, profile_id: str | None = None, now: float | None = None,
                              routes: list | None = None, since: float | None = None) -> dict[str, Any]:
    """Réponse à `list_power_curve` : courbe du profil en cours (13 durées, 6 mois et 6 semaines, PP1), FTP estimée
    et sa proposition (PP2), évolution sur 6 mois ; un seul datagramme de moins de 4 096 octets.

    `since` (remise à zéro des statistiques, lot RZ1) : la courbe, le profil (PP5) et le défi (PP7) ne lisent que
    les séances d'après ; la FTP estimée, sa proposition et son évolution mensuelle lisent toutes les séances."""
    from .tools import ftp_estimate, power_challenge, power_curve, power_profile

    now = time.time() if now is None else now
    found = power_curve.session_entries(activities_dir, cache_path)
    kept = power_curve.kept_sessions(found, tuple(sources))
    stats = kept if since is None else power_curve.kept_sessions(found, tuple(sources), since)
    m6 = power_curve.window_curve(stats, power_curve.WINDOWS["months6"], now)
    w6 = power_curve.window_curve(stats, power_curve.WINDOWS["weeks6"], now)
    est = ftp_estimate.estimate_from_sessions(kept, ftp_w, now)
    e = est["estimate"]
    msg = {"type": "power_curve", "v": 1, "request_cmd_id": request_cmd_id, "profile_id": profile_id,
           "ftp_set_w": est["ftp_set_w"], "sessions": {"m6": m6["sessions"], "w6": w6["sessions"]},
           "points": [{"s": a["seconds"], "m6": _curve_point(a), "w6": _curve_point(b)}
                      for a, b in zip(m6["points"], w6["points"])],
           "estimate": ({"ftp_w": e["ftp_w"], "source": e["source"], "source_text": e["source_text"],
                         "date": e["date"]} if e else None),
           "confidence": est["confidence"], "reason": est["reason"],
           "proposal_w": est["proposal"]["ftp_w"] if est["proposal"] else None,
           "review": est["review"], "delta_pct": est["delta_pct"],
           "monthly": [{"m": x["month"], "ftp": x["ftp_w"], "p5": x["best_5min_w"], "p20": x["best_20min_w"]}
                       for x in est["monthly"]],
           "warnings": est["warnings"],
           "profile": power_profile.profile_from_windows(m6, w6, now)}   # lot PP5 : « Se connaître »
    chal = power_challenge.challenge(msg["profile"], m6["points"], routes or [])   # lot PP7 : défi
    if chal is not None and chal["route_name"]:
        chal["route_name"] = str(chal["route_name"])[:40]
    msg["challenge"] = chal
    msg["fitness"] = _fitness_of(activities_dir, ftp_w, sources, now)   # lot FO1 : « Ma forme »
    if len(json.dumps(msg, ensure_ascii=False).encode("utf-8")) > POWER_CURVE_MAX_BYTES:   # noms très longs
        for pt in msg["points"]:
            for key in ("m6", "w6"):
                if pt[key]:
                    pt[key]["r"] = (pt[key]["r"] or "")[:24] or None
                    pt[key]["k"] = None
    return msg
