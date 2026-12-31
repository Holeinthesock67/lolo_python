"""Import des données Garmin Connect (bibliothèque non officielle `garminconnect`).

Principe de robustesse : chaque réponse brute est stockée telle quelle (table raw_garmin),
puis analysée séparément. Si Garmin change un champ, rien n'est perdu : on corrige le
parseur et on ré-analyse les données brutes.
"""
import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db

log = logging.getLogger("garmin")


class RateLimited(Exception):
    """Garmin demande de ralentir (HTTP 429)."""


class GarminUnavailable(Exception):
    """Garmin injoignable (réseau, DNS, panne) : la synchro Garmin est sautée, le reste continue."""


def _chain(e):
    """L'exception et ses causes (garminconnect enveloppe l'erreur HTTP d'origine)."""
    seen = []
    while e is not None and e not in seen:
        seen.append(e)
        e = e.__cause__ or e.__context__
    return seen


def classify(e):
    """'rate' (429), 'auth' (401) ou None, d'après le code HTTP ou le type d'exception.
    Le texte du message ne sert qu'en dernier recours, sans confondre avec un numéro d'activité de l'URL."""
    chain = _chain(e)
    names = " ".join(type(x).__name__ for x in chain)
    codes = [c for c in (getattr(getattr(x, "response", None), "status_code", None) for x in chain) if isinstance(c, int)]
    if 429 in codes or "TooManyRequests" in names:
        return "rate"
    if 401 in codes or "Authentication" in names:
        return "auth"
    if codes:
        return None
    msg = " ".join(str(x) for x in chain)
    if re.search(r"(?<![\d/])429(?![\d/])|Too Many Requests", msg):
        return "rate"
    if re.search(r"(?<![\d/])401(?![\d/])|unauthori", msg, re.I):
        return "auth"
    return None


def _reachable(url="https://connect.garmin.com", timeout=10):
    try:
        import requests
        requests.head(url, timeout=timeout)
        return True
    except Exception:
        return False


def dig(d, *path, default=None):
    """Accès sûr dans dicts/listes imbriqués."""
    for p in path:
        if isinstance(d, dict):
            d = d.get(p)
        elif isinstance(d, list) and isinstance(p, int) and -len(d) <= p < len(d):
            d = d[p]
        else:
            return default
        if d is None:
            return default
    return d


# ---------- parseurs (fonctions pures, testables) ----------
def _pos(v):
    """Garmin renvoie -1 ou -2 quand la mesure n'existe pas : on le traite comme absent."""
    return None if v is None or (isinstance(v, (int, float)) and v < 0) else v


def parse_stats(s):
    return {k: _pos(v) for k, v in dict(resting_hr=dig(s, "restingHeartRate"), steps=dig(s, "totalSteps"),
                body_battery_high=dig(s, "bodyBatteryHighestValue"),
                body_battery_low=dig(s, "bodyBatteryLowestValue"),
                stress_avg=dig(s, "averageStressLevel"),
                im_moderate=dig(s, "moderateIntensityMinutes"),
                im_vigorous=dig(s, "vigorousIntensityMinutes")).items()}


def parse_hrv(h):
    return dict(hrv_last_night=dig(h, "hrvSummary", "lastNightAvg"),
                hrv_weekly_avg=dig(h, "hrvSummary", "weeklyAvg"),
                hrv_status=dig(h, "hrvSummary", "status"))


def parse_sleep(s):
    dto = dig(s, "dailySleepDTO", default={})
    start_min = None
    ms = dto.get("sleepStartTimestampLocal")
    if ms:  # horodatage « local » exprimé en ms ; on lit h/min comme du UTC
        t = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
        start_min = t.hour * 60 + t.minute + (1440 if t.hour < 12 else 0)  # après minuit = +24 h
    return dict(sleep_seconds=dto.get("sleepTimeSeconds"),
                sleep_score=dig(dto, "sleepScores", "overall", "value"),
                sleep_start_min=start_min)


def parse_readiness(r):
    return dict(training_readiness=dig(r, "score") if isinstance(r, dict) else dig(r, 0, "score"))


def parse_vo2(m):
    g = dig(m, 0, "generic", default={}) if isinstance(m, list) else dig(m, "generic", default={})
    return dict(vo2max=g.get("vo2MaxPreciseValue") or g.get("vo2MaxValue"))


def find(obj, key):
    """Première valeur de `key` trouvée en profondeur (structure Garmin variable selon les versions)."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        obj = list(obj.values())
    if isinstance(obj, list):
        for v in obj:
            r = find(v, key)
            if r is not None:
                return r
    return None


def _primary(m):
    """Dans une table {appareil: données}, prend l'appareil principal d'entraînement."""
    if not isinstance(m, dict) or not m:
        return {}
    vals = [v for v in m.values() if isinstance(v, dict)]
    return next((v for v in vals if v.get("primaryTrainingDevice")), vals[0] if vals else {})


def parse_training_status(p):
    """Statut d'entraînement : charge aiguë/chronique, rapport, répartition de charge sur 4 semaines."""
    st = _primary(find(p, "latestTrainingStatusData")) or {}
    acute = st.get("acuteTrainingLoadDTO") or find(p, "acuteTrainingLoadDTO") or {}
    bal = _primary(find(p, "metricsTrainingLoadBalanceDTOMap")) or {}
    a, c = acute.get("dailyTrainingLoadAcute"), acute.get("dailyTrainingLoadChronic")
    ratio = acute.get("dailyAcuteChronicWorkloadRatio")
    if ratio is None and a is not None and c:
        ratio = round(a / c, 2)
    phrase = st.get("trainingStatusFeedbackPhrase")
    return dict(acute_load=a, chronic_load=c, acwr=ratio, acwr_status=acute.get("acwrStatus"),
                training_status=phrase.rsplit("_", 1)[0] if phrase and phrase.rsplit("_", 1)[-1].isdigit() else phrase,
                load_aer_low=bal.get("monthlyLoadAerobicLow"), load_aer_high=bal.get("monthlyLoadAerobicHigh"),
                load_anaer=bal.get("monthlyLoadAnaerobic"),
                load_aer_low_min=bal.get("monthlyLoadAerobicLowTargetMin"), load_aer_low_max=bal.get("monthlyLoadAerobicLowTargetMax"),
                load_aer_high_min=bal.get("monthlyLoadAerobicHighTargetMin"), load_aer_high_max=bal.get("monthlyLoadAerobicHighTargetMax"),
                load_anaer_min=bal.get("monthlyLoadAnaerobicTargetMin"), load_anaer_max=bal.get("monthlyLoadAnaerobicTargetMax"),
                load_balance=bal.get("trainingBalanceFeedbackPhrase"))


def parse_ftp(p):
    v = find(p, "functionalThresholdPower")
    return dict(ftp_w=v if isinstance(v, (int, float)) and v > 0 else None)


def parse_hr_zones(p):
    """Temps passé dans chaque zone cardiaque (get_activity_hr_in_timezones)."""
    out = {}
    for z in p if isinstance(p, list) else []:
        n = z.get("zoneNumber")
        if isinstance(n, int) and 1 <= n <= 5:
            out[f"z{n}_s"] = z.get("secsInZone")
    return out


ENDPOINTS = [  # (nom, méthode de la bibliothèque, parseur)
    ("stats", "get_stats", parse_stats),
    ("hrv", "get_hrv_data", parse_hrv),
    ("sleep", "get_sleep_data", parse_sleep),
    ("readiness", "get_training_readiness", parse_readiness),
    ("maxmetrics", "get_max_metrics", parse_vo2),
    ("training_status", "get_training_status", parse_training_status),
]
PARSERS = {name: parser for name, _, parser in ENDPOINTS}


def parse_activity(a):
    start = a.get("startTimeLocal") or ""
    raw_rpe = a.get("workoutRpe")
    if raw_rpe is None:
        raw_rpe = dig(a, "summaryDTO", "directWorkoutRpe")
    if raw_rpe is None:
        raw_rpe = dig(a, "summaryDTO", "workoutRpe")
    rpe = round(raw_rpe / 10.0, 1) if isinstance(raw_rpe, (int, float)) and raw_rpe > 10 else raw_rpe
    feel = a.get("workoutFeel")
    if feel is None:
        feel = dig(a, "summaryDTO", "directWorkoutFeel")
    if feel is None:
        feel = dig(a, "summaryDTO", "workoutFeel")
    return dict(activity_id=a.get("activityId"), day=start[:10], start_local=start,
                type=dig(a, "activityType", "typeKey"), name=a.get("activityName"),
                duration_s=a.get("duration"), distance_m=a.get("distance"),
                avg_hr=a.get("averageHR"), max_hr=a.get("maxHR"),
                avg_power=a.get("avgPower"), norm_power=a.get("normPower"),
                elevation_gain_m=a.get("elevationGain"), calories=a.get("calories"),
                training_load=a.get("activityTrainingLoad"),
                aerobic_te=a.get("aerobicTrainingEffect"), anaerobic_te=a.get("anaerobicTrainingEffect"),
                te_label=a.get("trainingEffectLabel"),
                rpe=rpe, feel=feel,
                **{f"z{i}_s": a.get(f"hrTimeInZone_{i}") for i in range(1, 6)})


def parse_sets(payload, activity_id):
    """Séries d'une séance de musculation (get_activity_exercise_sets)."""
    out = []
    for i, st in enumerate(dig(payload, "exerciseSets", default=[]) or []):
        ex = (st.get("exercises") or [{}])
        best = max(ex, key=lambda e: e.get("probability") or 0) if ex else {}
        w = st.get("weight")
        if w is not None:
            w = round(w / 1000, 2) if w > 500 else w   # Garmin renvoie des grammes
            w = None if w < 0 else w
        out.append(dict(activity_id=activity_id, set_idx=i, set_type=st.get("setType"),
                        category=best.get("category"), exercise=best.get("name"),
                        reps=st.get("repetitionCount"), weight_kg=w,
                        duration_s=st.get("duration"), start_time=st.get("startTime"),
                        probability=best.get("probability"), wkt_step=st.get("wktStepIndex")))
    return out


SET_COLS = ("activity_id", "set_idx", "set_type", "category", "exercise", "reps", "weight_kg",
            "duration_s", "start_time", "probability", "wkt_step")


def store_sets(con, aid, rows):
    con.execute("DELETE FROM strength_sets WHERE activity_id=?", (aid,))
    for r in rows:
        con.execute(f"INSERT OR REPLACE INTO strength_sets ({','.join(SET_COLS)}) VALUES ({','.join('?' for _ in SET_COLS)})",
                    [r[c] for c in SET_COLS])


def reparse_sets(con):
    """Reconstruit strength_sets depuis les réponses brutes déjà stockées (aucun appel réseau)."""
    n = 0
    for day, payload in con.execute("SELECT day, payload FROM raw_garmin WHERE endpoint='exercise_sets'").fetchall():
        aid = int(day.split(":", 1)[1])
        store_sets(con, aid, parse_sets(json.loads(payload), aid))
        n += 1
    con.commit()
    return n


def reparse_daily(con):
    """Réapplique les parseurs à toutes les réponses quotidiennes stockées (nouveaux champs, sans réseau)."""
    for day, ep, payload in con.execute("SELECT day, endpoint, payload FROM raw_garmin "
                                        "WHERE day NOT LIKE 'activity:%'").fetchall():
        parser = PARSERS.get(ep) or (parse_ftp if ep == "ftp" else None)
        if parser:
            row = {k: v for k, v in parser(json.loads(payload)).items() if v is not None}
            if row:
                db.upsert(con, "daily", {"day": day, **row}, "day")
    for day, ep, payload in con.execute("SELECT day, endpoint, payload FROM raw_garmin "
                                        "WHERE endpoint IN ('activity', 'hr_zones')").fetchall():
        aid = int(day.split(":", 1)[1])
        data = json.loads(payload)
        row = parse_activity(data) if ep == "activity" else {"activity_id": aid, **parse_hr_zones(data)}
        db.upsert(con, "activities", {k: v for k, v in row.items() if v is not None or k == "activity_id"}, "activity_id")
    con.commit()


# ---------- connexion ----------
def login(email, password, tokenstore, interactive=False):
    """Utilise le jeton enregistré. Si le jeton ne marche pas :
    - interactive (commande `login`) : connexion par identifiants (+ code MFA saisi) ;
    - sinon (synchro planifiée) : RateLimited, GarminUnavailable si Garmin est injoignable,
      PermissionError si le jeton est absent ou refusé. Jamais de saisie au clavier."""
    from garminconnect import Garmin
    ts = str(Path(tokenstore).expanduser())
    if not interactive and not Path(ts).exists():
        raise PermissionError(f"Pas de jeton Garmin dans {ts} : lance `python coach.py login` sur le PC.")
    try:
        api = Garmin()
        api.login(ts)
        return api
    except Exception as e:
        if not interactive:
            if classify(e) == "rate":
                raise RateLimited(str(e)) from e
            if not _reachable():
                raise GarminUnavailable(f"Garmin injoignable ({type(e).__name__}) : synchro Garmin sautée, "
                                        "elle rattrapera ces jours au prochain lancement.") from e
            raise PermissionError(f"Jeton Garmin refusé ({type(e).__name__}: {str(e)[:120]}) : "
                                  "relance `python coach.py login` sur le PC.") from e
        log.info("Pas de jeton valide (%s) : connexion par identifiants.", type(e).__name__)
    if not (email and password):
        raise SystemExit("Identifiants manquants : renseigne GARMIN_EMAIL et GARMIN_PASSWORD "
                         "dans le fichier .env pour la première connexion.")
    api = Garmin(email=email, password=password,
                 prompt_mfa=lambda: input("Code MFA Garmin : ").strip())
    api.login(ts)  # les versions récentes enregistrent le jeton dans `ts`
    if not Path(ts).exists() and hasattr(api, "garth"):  # anciennes versions
        api.garth.dump(ts)
    return api


# ---------- collecte ----------
class Collector:
    def __init__(self, api, con, pause=0.7):
        self.api, self.con, self.pause = api, con, pause

    def _call(self, method, *args):
        time.sleep(self.pause)
        try:
            return getattr(self.api, method)(*args)
        except Exception as e:
            msg = str(e)
            kind = classify(e)
            if kind == "rate":
                raise RateLimited(msg) from e
            if kind == "auth":
                raise PermissionError("Jeton Garmin expiré : relance `python coach.py login`.") from e
            log.warning("%s%s : %s", method, args, msg[:150])
            return None

    def _raw(self, day, name, payload):
        self.con.execute("INSERT OR REPLACE INTO raw_garmin VALUES (?,?,?,?)",
                         (day, name, json.dumps(payload, ensure_ascii=False),
                          datetime.now().isoformat(timespec="seconds")))

    def run(self, start, end):
        d = start
        while d <= end:
            iso = d.isoformat()
            row = {"day": iso}
            for name, method, parser in ENDPOINTS:
                payload = self._call(method, iso)
                if payload is None:
                    continue
                self._raw(iso, name, payload)
                row.update({k: v for k, v in parser(payload).items() if v is not None})
            db.upsert(self.con, "daily", row, "day")
            self.con.commit()
            log.info("Garmin %s : %d champs", iso, len(row) - 1)
            d += timedelta(days=1)
        self._activities(start, end)
        self._weights(start, end)
        self._ftp(end)
        self._hr_zones()
        reparse_daily(self.con)  # applique les règles de lecture actuelles à tout l'historique
        reparse_sets(self.con)
        self._strength_sets()
        self.con.commit()

    def activities_only(self, start, end):
        """Rattrapage : liste des activités (effet d'entraînement) + zones cardiaques, sans le reste."""
        self._activities(start, end)
        self._hr_zones(limit=400, days=(end - start).days)
        reparse_daily(self.con)
        self.con.commit()

    def _ftp(self, day):
        if not hasattr(self.api, "get_cycling_ftp"):
            return
        payload = self._call("get_cycling_ftp")
        if payload is not None:
            self._raw(day.isoformat(), "ftp", payload)
            row = parse_ftp(payload)
            if row["ftp_w"]:
                db.upsert(self.con, "daily", {"day": day.isoformat(), **row}, "day")

    def _hr_zones(self, limit=60, days=120):
        """Temps en zones cardiaques des activités d'endurance qui ne l'ont pas encore."""
        if not hasattr(self.api, "get_activity_hr_in_timezones"):
            return
        todo = [r[0] for r in self.con.execute(
            "SELECT activity_id FROM activities WHERE type <> 'strength_training' AND avg_hr IS NOT NULL "
            "AND z1_s IS NULL AND day >= date('now', ?) "
            "AND 'activity:' || activity_id NOT IN (SELECT day FROM raw_garmin WHERE endpoint='hr_zones') "
            "ORDER BY start_local DESC LIMIT ?", (f"-{days} day", limit))]
        for aid in todo:
            payload = self._call("get_activity_hr_in_timezones", aid)
            if payload is None:
                continue
            self._raw(f"activity:{aid}", "hr_zones", payload)
            row = parse_hr_zones(payload)
            if row:
                db.upsert(self.con, "activities", {"activity_id": aid, **row}, "activity_id")
            self.con.commit()
        if todo:
            log.info("Garmin : zones cardiaques lues pour %d activité(s)", len(todo))

    def _activities(self, start, end):
        payload = self._call("get_activities_by_date", start.isoformat(), end.isoformat())
        acts = payload if isinstance(payload, list) else []
        for a in acts:
            row = parse_activity(a)
            if row["activity_id"]:
                self._raw(f"activity:{row['activity_id']}", "activity", a)
                db.upsert(self.con, "activities", row, "activity_id")
        log.info("Garmin : %d activités", len(acts))
        if isinstance(payload, list):  # réponse valide : ce qui manque a été supprimé dans Garmin Connect
            self._purge_deleted(start, end, {a.get("activityId") for a in acts})

    def _purge_deleted(self, start, end, kept):
        gone = [r for r in self.con.execute(
            "SELECT activity_id, start_local, type FROM activities WHERE day>=? AND day<=?",
            (start.isoformat(), end.isoformat())) if r[0] not in kept]
        for aid, when, typ in gone:
            self.con.execute("DELETE FROM activities WHERE activity_id=?", (aid,))
            self.con.execute("DELETE FROM strength_sets WHERE activity_id=?", (aid,))
            self.con.execute("DELETE FROM strength_fetched WHERE activity_id=?", (aid,))
            self.con.execute("DELETE FROM raw_garmin WHERE day=?", (f"activity:{aid}",))  # sinon reparse la recrée
            log.info("Garmin : activité %s (%s, %s) supprimée dans Garmin Connect, retirée de la base", aid, when, typ)
        self.con.commit()

    def _strength_sets(self, limit=120):
        """Détail série par série des séances de musculation pas encore lues."""
        todo = [r[0] for r in self.con.execute(
            "SELECT activity_id FROM activities WHERE type='strength_training' "
            "AND (activity_id NOT IN (SELECT activity_id FROM strength_fetched) "
            "     OR day >= date('now', '-3 day')) "  # séances récentes relues : charges parfois corrigées après coup
            "ORDER BY start_local DESC LIMIT ?", (limit,))]
        for aid in todo:
            payload = self._call("get_activity_exercise_sets", aid)
            if payload is None:
                continue
            self._raw(f"activity:{aid}", "exercise_sets", payload)
            rows = parse_sets(payload, aid)
            store_sets(self.con, aid, rows)
            self.con.execute("INSERT OR REPLACE INTO strength_fetched VALUES (?,?,?)",
                             (aid, len(rows), datetime.now().isoformat(timespec="seconds")))
            self.con.commit()
        if todo:
            log.info("Garmin : détail des séries lu pour %d séance(s) de musculation", len(todo))

    def _weights(self, start, end):
        payload = self._call("get_body_composition", start.isoformat(), end.isoformat())
        for e in dig(payload, "dateWeightList", default=[]):
            day, w = e.get("calendarDate"), e.get("weight")
            if day and w:
                db.upsert(self.con, "daily",
                          {"day": day, "weight_kg": round(w / 1000 if w > 300 else w, 2)}, "day")
