"""Export FIT minimal (SRS §9), avec la bibliothèque fit-tool.

Messages : file_id, event (début, pauses, fin), record à 1 Hz, lap, session (cycling /
virtual_activity) et activity. Aucun envoi en ligne.

Tours et séance portent les totaux que Garmin Connect et GoldenCheetah affichent tels quels
(lot X56) : calories, travail, D+ et D-, puissance normalisée, cadence et FC moyennes et maximales.
`device_info` nomme l'appareil créateur « OpenRide » avec la version du jeu.

fit-tool attend des horodatages en millisecondes Unix et des positions en degrés
(il convertit lui-même en semicercles, degrés × 2³¹ / 180).
"""

from __future__ import annotations

import logging
import math
import os
import struct

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

from fit_tool.fit_file import FitFile
from fit_tool.fit_file_builder import FitFileBuilder
from fit_tool.fit_file_header import FitFileHeader
from fit_tool.profile.messages.activity_message import ActivityMessage
from fit_tool.profile.messages.device_info_message import DeviceInfoMessage
from fit_tool.profile.messages.event_message import EventMessage
from fit_tool.profile.messages.file_id_message import FileIdMessage
from fit_tool.profile.messages.lap_message import LapMessage
from fit_tool.profile.messages.record_message import RecordMessage
from fit_tool.profile.messages.session_message import SessionMessage
from fit_tool.profile.profile_type import (
    Activity, Event, EventType, FileType, LapTrigger, Manufacturer, SessionTrigger, Sport, SubSport,
)
from fit_tool.utils.crc import crc16

from .config import OPENRIDE_HOME
from .journal import read_journal

log = logging.getLogger(__name__)

ACTIVITIES_DIR = OPENRIDE_HOME / "Activities"
FIT_EPOCH_S = 631065600  # 1989-12-31 00:00:00 UTC


def _software_version() -> float:
    """Version du jeu au format FIT (majeur.mineur, résolution 0,01) : « 2.0.0 » donne 2.0."""
    from . import __version__

    try:
        major, minor = (int(x) for x in __version__.split(".")[:2])
    except ValueError:
        return 0.0
    return major + min(minor, 99) / 100.0


def _ms(ts: float) -> int:
    return int(round(ts * 1000))


@dataclass
class Summary:
    start_ts: float
    end_ts: float
    elapsed_s: float
    timer_s: float
    distance_m: float
    avg_speed: float
    max_speed: float
    avg_power: float | None
    max_power: float | None
    avg_hr: int | None
    max_hr: int | None
    avg_cadence: int | None
    n_records: int


def _avg(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def running_intervals(events: list[dict], start: float, end: float) -> list[tuple[float, float]]:
    """Intervalles chronométrés (start/resume jusqu'à pause/stop) ; toute la séance sans événement."""
    if not events:
        return [(start, end)]
    out: list[tuple[float, float]] = []
    running_since: float | None = None
    for ev in sorted(events, key=lambda e: e["ts"]):
        if ev["event"] in ("start", "resume") and running_since is None:
            running_since = ev["ts"]
        elif ev["event"] in ("pause", "stop") and running_since is not None:
            out.append((running_since, ev["ts"]))
            running_since = None
    if running_since is not None:
        out.append((running_since, end))
    return out


def timer_between(intervals: list[tuple[float, float]], lo: float, hi: float) -> float:
    """Temps chronométré compris entre `lo` et `hi` : une pause dans un tour n'y compte pas (revue S7-04)."""
    return sum(max(min(b, hi) - max(a, lo), 0.0) for a, b in intervals)


# Plages des champs FIT d'un relevé (profil du SDK : type, échelle, décalage), valeurs invalides exclues.
FIT_CADENCE_MAX = 254            # uint8, 0xFF = invalide
FIT_HR_MAX = 254                 # uint8
FIT_POWER_MAX = 65534            # uint16
FIT_SPEED_MAX = 65.534           # uint16, échelle 1000
FIT_ALT_MIN, FIT_ALT_MAX = -500.0, 12606.0   # uint16, échelle 5, décalage 500
FIT_DISTANCE_MAX = 42949672.0    # uint32, échelle 100


def fit_safe_records(records: list[dict]) -> tuple[list[dict], int]:
    """Copie des relevés aux plages du format FIT (revue S7-01) : une seule valeur hors plage (trame
    fausse du trainer ou de la ceinture, altitude d'un parcours abîmé) faisait échouer tout l'export,
    et `recover` pareil. Une mesure hors plage est retirée de ce relevé (puissance, cadence, FC,
    altitude) ; vitesse et distance sont bornées. Le journal garde les valeurs brutes. Rend aussi
    le nombre de relevés corrigés."""
    out: list[dict] = []
    fixed = 0
    for r in records:
        c = dict(r)
        for key, hi in (("power", FIT_POWER_MAX), ("cadence", FIT_CADENCE_MAX), ("hr", FIT_HR_MAX)):
            v = c.get(key)
            if v is not None and not (isinstance(v, (int, float)) and math.isfinite(v) and 0 <= v <= hi):
                c[key] = None
        alt = c.get("alt")
        if alt is not None and not (isinstance(alt, (int, float)) and math.isfinite(alt)
                                    and FIT_ALT_MIN <= alt <= FIT_ALT_MAX):
            c["alt"] = None
        for key, hi in (("speed", FIT_SPEED_MAX), ("distance", FIT_DISTANCE_MAX)):
            v = c.get(key)
            if v is not None:
                v = float(v) if isinstance(v, (int, float)) and math.isfinite(v) else 0.0
                c[key] = min(max(v, 0.0), hi)
        if c != r:
            fixed += 1
        out.append(c)
    return out, fixed


def summarize(records: list[dict], events: list[dict]) -> Summary:
    start = min([r["ts"] for r in records] + [e["ts"] for e in events])
    end = max([r["ts"] for r in records] + [e["ts"] for e in events])

    # Temps chronométré : somme des intervalles entre start/resume et pause/stop.
    timer = 0.0
    running_since: float | None = None
    for ev in sorted(events, key=lambda e: e["ts"]):
        if ev["event"] in ("start", "resume") and running_since is None:
            running_since = ev["ts"]
        elif ev["event"] in ("pause", "stop") and running_since is not None:
            timer += ev["ts"] - running_since
            running_since = None
    if running_since is not None:
        timer += end - running_since
    if not events:
        timer = end - start

    powers = [r["power"] for r in records if r.get("power") is not None]
    hrs = [r["hr"] for r in records if r.get("hr")]
    cads = [r["cadence"] for r in records if r.get("cadence")]
    speeds = [r.get("speed", 0.0) for r in records]
    distance = max((r.get("distance", 0.0) for r in records), default=0.0)
    max_speed = max(speeds, default=0.0)
    # Garde-fou : un chrono aberrant (horloge déréglée) ne doit pas produire une vitesse absurde,
    # que le format FIT refuse (uint16) et qui ferait échouer tout l'export.
    avg_speed = min(distance / timer, max_speed) if timer > 0 else 0.0
    return Summary(
        start_ts=start, end_ts=end, elapsed_s=end - start, timer_s=timer,
        distance_m=distance,
        avg_speed=avg_speed,
        max_speed=max_speed,
        avg_power=_avg(powers), max_power=max(powers) if powers else None,
        avg_hr=round(_avg(hrs)) if hrs else None, max_hr=max(hrs) if hrs else None,
        avg_cadence=round(_avg(cads)) if cads else None,
        n_records=len(records),
    )


NP_WINDOW = 30          # puissance normalisée : moyenne glissante sur 30 s (définition usuelle)
ALT_STEP_M = 1.0        # D+ et D- : hystérésis de 1 m, le bruit d'altitude ne s'additionne pas
KCAL_PER_KJ = 1.0       # vélo : ~24 % de rendement, 1 kJ mécanique ≈ 1 kcal dépensée (règle usuelle)


@dataclass
class Totals:
    """Totaux d'une tranche d'enregistrements (un tour ou toute la séance), lot X56."""
    distance_m: float
    max_speed: float
    avg_power: float | None
    max_power: float | None
    work_j: float
    calories: int
    normalized_power: int | None
    avg_hr: int | None
    max_hr: int | None
    avg_cadence: int | None
    max_cadence: int | None
    has_alt: bool
    ascent_m: int
    descent_m: int


def normalized_power(powers: list[float]) -> int | None:
    """Puissance normalisée : racine quatrième de la moyenne des puissances⁴ lissées sur 30 s."""
    if len(powers) < NP_WINDOW:
        return None
    acc = sum(powers[:NP_WINDOW])
    rolled = [acc / NP_WINDOW]
    for i in range(NP_WINDOW, len(powers)):
        acc += powers[i] - powers[i - NP_WINDOW]
        rolled.append(acc / NP_WINDOW)
    return int(round((sum(p ** 4 for p in rolled) / len(rolled)) ** 0.25))


def climb(alts: list[float]) -> tuple[int, int]:
    """(D+, D-) en mètres entiers, avec une hystérésis de `ALT_STEP_M`."""
    up = down = 0.0
    ref = alts[0] if alts else 0.0
    for a in alts[1:]:
        if a - ref >= ALT_STEP_M:
            up += a - ref
            ref = a
        elif ref - a >= ALT_STEP_M:
            down += ref - a
            ref = a
    return int(round(up)), int(round(down))


def totals(records: list[dict], base_distance: float = 0.0) -> Totals:
    """Les enregistrements sont à 1 Hz : le travail est la somme des puissances × 1 s."""
    powers = [float(r["power"]) for r in records if r.get("power") is not None]
    hrs = [r["hr"] for r in records if r.get("hr")]
    cads = [r["cadence"] for r in records if r.get("cadence")]
    alts = [float(r["alt"]) for r in records if r.get("alt") is not None]
    work = sum(powers)
    ascent, descent = climb(alts)
    return Totals(
        distance_m=max(max((r.get("distance", 0.0) for r in records), default=0.0) - base_distance, 0.0),
        max_speed=max((r.get("speed", 0.0) for r in records), default=0.0),
        avg_power=_avg(powers), max_power=max(powers) if powers else None,
        work_j=work, calories=int(round(work / 1000.0 * KCAL_PER_KJ)),
        normalized_power=normalized_power(powers),
        avg_hr=round(_avg(hrs)) if hrs else None, max_hr=max(hrs) if hrs else None,
        avg_cadence=round(_avg(cads)) if cads else None, max_cadence=int(round(max(cads))) if cads else None,
        has_alt=bool(alts), ascent_m=ascent, descent_m=descent,
    )


def _event(ts: float, event_type: EventType) -> EventMessage:
    m = EventMessage()
    m.timestamp = _ms(ts)
    m.event = Event.TIMER
    m.event_type = event_type
    m.event_group = 0
    return m


LAP_LINES = {"rogue": ("room_start", None), "track": ("lap", "me"),   # (événement, coureur) de chaque sorte
             "chain": ("route_start", None)}   # parcours enchaîné en session libre (série PE, lot PE1)


def lap_starts(lines: list[dict]) -> list[float]:
    """Instants des tours : début de chaque salle et de chaque phase du boss d'une run Cyber-Rogue (lot R8),
    passage du cycliste sur la ligne d'arrivée d'une piste (épreuves du vélodrome, lot VD6), début de chaque
    parcours enchaîné en session libre (série PE, lot PE1)."""
    out = []
    for ln in lines:
        want = LAP_LINES.get(ln.get("kind"))
        if want and ln.get("event") == want[0] and ln.get("rider") == want[1]:
            out.append(ln["ts"])
    return sorted(out)


def _record_message(r: dict) -> RecordMessage:
    m = RecordMessage()
    m.timestamp = _ms(r["ts"])
    if r.get("lat") is not None and r.get("lon") is not None:
        m.position_lat = r["lat"]
        m.position_long = r["lon"]
    if r.get("alt") is not None:
        m.altitude = r["alt"]
    m.distance = r.get("distance", 0.0)
    m.speed = r.get("speed", 0.0)
    if r.get("power") is not None:
        m.power = int(round(r["power"]))
    if r.get("cadence") is not None:
        m.cadence = int(round(r["cadence"]))
    if r.get("hr"):
        m.heart_rate = int(r["hr"])
    return m


class _FitStream:
    """`FitFileBuilder` encodé par blocs (lot FM1) : mêmes octets que `build().to_bytes()`, sans garder tous
    les messages de la séance en objets. Le constructeur garde ses définitions d'un bloc à l'autre (une
    définition n'est écrite qu'une fois, comme avant) ; chaque bloc de `FLUSH_EVERY` enregistrements
    (16 : ~0,5 Mo d'objets fit-tool à la fois) est encodé par fit-tool lui-même (`FitFile.to_bytes`, en-tête et CRC du bloc retirés), puis oublié.
    L'en-tête et le CRC du fichier sont calculés à la fin sur les octets assemblés (~27 o par seconde)."""

    FLUSH_EVERY = 16

    def __init__(self) -> None:
        self._b = FitFileBuilder(auto_define=True, min_string_size=50)
        self._body = bytearray()

    def add(self, message) -> None:
        self._b.add(message)
        if len(self._b.records) >= self.FLUSH_EVERY:
            self._flush()

    def _flush(self) -> None:
        chunk, self._b.records = self._b.records, []
        if chunk:
            out = FitFile(FitFileHeader(records_size=0), chunk).to_bytes()
            self._body += out[out[0]:-2]   # octet 0 : taille de l'en-tête ; 2 derniers : CRC du bloc

    def to_bytes(self) -> bytes:
        self._flush()
        header = FitFileHeader(records_size=len(self._body)).to_bytes()
        return header + bytes(self._body) + struct.pack("<H", crc16(self._body, crc16(header)))


def write_fit(records: list[dict], events: list[dict], path: Path, laps: list[float] | None = None,
              private_start_m: float = 0.0) -> Summary:
    """Écrit le fichier FIT et renvoie le résumé de la séance. `laps` : débuts de tours (un seul tour sinon).
    `private_start_m` > 0 (lot PZ1, `privacy_zone.radius_m`) : aucune position à moins de cette distance du
    départ ; totaux et résumé calculés sur les relevés complets, qui ne changent pas."""
    if not records:
        raise ValueError("aucun échantillon : rien à exporter")
    records, fixed = fit_safe_records(records)
    if fixed:
        log.warning("Export FIT : %d relevé(s) hors des plages du format corrigé(s) (journal intact)", fixed)
    s = summarize(records, events)
    if private_start_m > 0:
        from .privacy_zone import mask_records

        records, n_masked = mask_records(records, private_start_m)
        if n_masked:
            log.info("Zone privée au départ : %d relevés sans position (%.0f m).", n_masked, private_start_m)
    intervals = running_intervals(events, s.start_ts, s.end_ts)
    if not events:
        events = [{"event": "start", "ts": s.start_ts}, {"event": "stop", "ts": s.end_ts}]

    b = _FitStream()

    fid = FileIdMessage()
    fid.type = FileType.ACTIVITY
    fid.manufacturer = Manufacturer.DEVELOPMENT.value
    fid.product = 1
    fid.serial_number = 0x0E0DE001
    fid.time_created = _ms(s.start_ts)
    b.add(fid)

    dev = DeviceInfoMessage()
    dev.timestamp = _ms(s.start_ts)
    dev.manufacturer = Manufacturer.DEVELOPMENT.value
    dev.product = 1
    dev.device_index = 0          # appareil créateur du fichier
    dev.product_name = "OpenRide"
    dev.software_version = _software_version()
    b.add(dev)

    # Frise des messages triée sans les construire : un `RecordMessage` de fit-tool pèse ~35 ko, toute la
    # séance en objets faisait ~300 Mo pour 2 h (lot FM1). On trie des clés légères (même ordre que l'ancien
    # tri stable : horodatage, puis start / relevé / stop, puis ordre d'arrivée) et on crée chaque message
    # au moment de l'ajouter ; `_FitStream` l'encode aussitôt en octets.
    timeline: list[tuple[float, int, int, object]] = []
    type_map = {"start": EventType.START, "resume": EventType.START,
                "pause": EventType.STOP_ALL, "stop": EventType.STOP_ALL}
    for ev in events:
        if ev["event"] not in type_map:   # resume_after_crash (lot N8) : pas un événement du chronomètre
            continue
        # À horodatage égal : start avant records, stop après.
        order = 0 if ev["event"] in ("start", "resume") else 2
        timeline.append((ev["ts"], order, len(timeline), ev))
    for r in records:
        timeline.append((r["ts"], 1, len(timeline), r))
    timeline.sort(key=lambda x: (x[0], x[1], x[2]))

    for ts, order, _, item in timeline:
        if order != 1:
            b.add(_event(ts, type_map[item["event"]]))
        else:
            b.add(_record_message(item))
    del timeline

    def fill(m, st: Totals, lo: float, hi: float, elapsed: float, timer: float) -> None:
        """Mêmes totaux pour un tour et pour la séance (lot X56) : ce que Garmin Connect et
        GoldenCheetah affichent sans recalculer (calories, travail, D+, NP, cadence, FC)."""
        m.timestamp = _ms(hi)
        m.start_time = _ms(lo)
        m.total_elapsed_time = elapsed
        m.total_timer_time = timer
        m.total_distance = st.distance_m
        # Garde-fou : un chrono aberrant (horloge déréglée) ne doit pas produire une vitesse absurde,
        # que le format FIT refuse (uint16) et qui ferait échouer tout l'export.
        m.avg_speed = min(st.distance_m / timer, s.max_speed) if timer > 0 else 0.0
        m.max_speed = st.max_speed
        if st.avg_power is not None:
            m.avg_power = int(round(st.avg_power))
            m.max_power = int(round(st.max_power))
            m.total_work = int(round(st.work_j))
            m.total_calories = st.calories
            if st.normalized_power is not None:
                m.normalized_power = st.normalized_power
        if st.avg_hr is not None:
            m.avg_heart_rate = st.avg_hr
            m.max_heart_rate = st.max_hr
        if st.avg_cadence is not None:
            m.avg_cadence = st.avg_cadence
            m.max_cadence = st.max_cadence
        if st.has_alt:
            m.total_ascent = st.ascent_m
            m.total_descent = st.descent_m
        m.event = Event.LAP
        m.event_type = EventType.STOP
        m.sport = Sport.CYCLING
        m.sub_sport = SubSport.VIRTUAL_ACTIVITY

    bounds = [s.start_ts] + [t for t in sorted(laps or []) if s.start_ts < t < s.end_ts] + [s.end_ts]
    n_laps = len(bounds) - 1
    for i in range(n_laps):
        lo, hi = bounds[i], bounds[i + 1]
        last = i == n_laps - 1
        part = [r for r in records if lo <= r["ts"] < hi or (last and r["ts"] == hi)]
        lap = LapMessage()
        if n_laps == 1:
            fill(lap, totals(records), s.start_ts, s.end_ts, s.elapsed_s, s.timer_s)
        else:
            # Base : dernier relevé du tour précédent (0 au premier), pour que les tours s'additionnent
            # à la séance ; temps chronométré sans les pauses du tour (revue S7-04).
            base = max((r.get("distance", 0.0) for r in records if r["ts"] < lo), default=0.0)
            fill(lap, totals(part, base_distance=base), lo, hi, hi - lo, timer_between(intervals, lo, hi))
        lap.message_index = i
        lap.lap_trigger = LapTrigger.SESSION_END if last else LapTrigger.MANUAL
        b.add(lap)

    sess = SessionMessage()
    fill(sess, totals(records), s.start_ts, s.end_ts, s.elapsed_s, s.timer_s)
    sess.event = Event.SESSION
    sess.message_index = 0
    sess.first_lap_index = 0
    sess.num_laps = n_laps
    sess.trigger = SessionTrigger.ACTIVITY_END
    b.add(sess)

    act = ActivityMessage()
    act.timestamp = _ms(s.end_ts)
    act.total_timer_time = s.timer_s
    act.num_sessions = 1
    act.type = Activity.MANUAL
    act.event = Event.ACTIVITY
    act.event_type = EventType.STOP
    offset = datetime.fromtimestamp(s.end_ts).astimezone().utcoffset()
    # local_date_time : secondes brutes depuis l'époque FIT, décalées à l'heure locale.
    act.local_timestamp = int(s.end_ts + (offset.total_seconds() if offset else 0)) - FIT_EPOCH_S
    b.add(act)

    write_atomic(b.to_bytes(), path)
    return s


def write_atomic(data: bytes, path: Path) -> None:
    """Écrit `path` d'un coup (revue S1-02) : fichier `.part` à côté, vidé sur le disque, puis renommé.
    Un arrêt en cours d'écriture laisse au pire un `.part`, jamais un FIT tronqué sous le vrai nom."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def default_fit_path(start_ts: float, route_name: str | None) -> Path:
    """FIT de la séance dans le dossier des séances du profil en cours (lot MJ1), suffixé `_essai`
    pour le profil d'essai (lot MJ2)."""
    from . import profiles

    ctx = profiles.current()
    stamp = datetime.fromtimestamp(start_ts).strftime("%Y-%m-%d_%H-%M")
    return ctx.activities_dir / f"{stamp}_{route_name or 'seance'}{ctx.fit_suffix()}.fit"


def configured_private_start_m() -> float:
    """Rayon de la zone privée selon la configuration du profil en cours (lot PZ1) ; 0 si elle est coupée."""
    from . import config as config_mod
    from .privacy_zone import radius_m

    try:
        return radius_m(config_mod.load())
    except config_mod.ConfigError as exc:
        log.warning("Zone privée au départ : configuration illisible (%s), positions gardées.", exc)
        return 0.0


def journal_to_fit(journal_path: Path, out_path: Path | None = None,
                   private_start_m: float | None = None) -> tuple[Path, Summary]:
    """Convertit un journal JSONL en FIT (utilisé en fin de séance et par `recover`). `private_start_m` :
    zone privée au départ (lot PZ1) ; None : celle de la configuration en cours."""
    records, events, route_id, laps = [], [], None, []
    for line in read_journal(journal_path):
        kind = line.get("kind")
        if kind in LAP_LINES:
            laps.append(line)
        if kind == "record":
            records.append(line)
        elif kind == "event":
            events.append(line)
        elif kind == "header":
            route_id = line.get("route_id")
    if not records:
        raise ValueError(f"journal vide : {journal_path}")
    out_path = out_path or default_fit_path(records[0]["ts"], route_id)
    if private_start_m is None:
        private_start_m = configured_private_start_m()
    return out_path, write_fit(records, events, out_path, lap_starts(laps), private_start_m)


def iter_records(fit_path: Path) -> Iterable:
    """Relecture d'un FIT (tests et vérification)."""
    from fit_tool.fit_file import FitFile
    return FitFile.from_file(str(fit_path)).records
