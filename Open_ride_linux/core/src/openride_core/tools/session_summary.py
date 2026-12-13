"""Bilan d'une séance enregistrée (lot K7, SRS §6, §9, §11) : `openride-core summary`.

    openride-core summary [FICHIER] [--ftp W] [--json]

FICHIER est un journal `.jsonl` ou un `.fit` ; sans fichier, le dernier journal
(`journal.latest_journal`). Tout se calcule hors ligne, en moins d'une seconde.

Définitions :
- **Échantillons** : les relevés à 1 Hz ; chacun compte pour 1 s. Les relevés tombés dans une
  pause (entre `pause` et `resume`) sont écartés, et la série reprend sans trou après la pause :
  le temps de pause n'entre ni dans la durée, ni dans NP, ni dans les zones.
- **Durée de roulage** : temps chronométré (`fit_export.summarize`, hors pauses).
- **Distance** : plus grande distance relevée. **Dénivelé positif** : altitude lissée par moyenne
  glissante sur les 10 dernières secondes (fenêtre partielle au début), puis montées cumulées par paliers d'au moins 1 m (hystérésis).
- **Puissance moyenne** : moyenne des échantillons (0 W compris, puissance absente = 0 W).
- **Puissance normalisée (NP)** : moyenne glissante sur 30 s (calculée dès le 30ᵉ échantillon),
  élevée à la puissance 4, moyennée, racine 4. Séance de moins de 30 s : NP = moyenne.
- **IF** = NP / FTP ; **TSS** = durée_h × IF² × 100.
- **Zones de Coggan** (puissance de chaque seconde, en % de la FTP) : Z1 < 55, Z2 < 75,
  Z3 < 90, Z4 < 105, Z5 < 120, Z6 < 150, Z7 au-delà.
- **Meilleures puissances** : meilleure moyenne sur 5 s, 1 min, 5 min et 20 min ; absente si la
  séance est plus courte que la fenêtre.
- **Cadence, FC** : moyenne et maximum ; cadence nulle (roue libre) et FC à 0 ou absente ignorées.
- **ERG** : par bloc (`block` du journal), durée et puissance moyenne. La cible ERG n'est pas
  écrite dans le journal (format v1) : l'écart à la cible est alors signalé comme indisponible.
  Un `.fit` ne porte pas les blocs : `erg` vaut `null`.

Clés de la sortie `--json` (stables) :
    source, format ("jsonl" | "fit"), ftp_w, start_ts, duration_s, elapsed_s, distance_m,
    elevation_gain_m, avg_power_w, np_w, if, tss, zones (liste de {zone, low_pct, high_pct,
    seconds, pct}), best_power_w ({"5s", "1min", "5min", "20min"} : W ou null),
    cadence ({avg, max} ou null), hr ({avg, max} ou null),
    erg (null ou {target_available, note, blocks : [{block, seconds, avg_power_w,
    target_w, delta_w}]}).
Les puissances sont arrondies à 0,1 W, IF à 0,01, TSS à 0,1.

Clé ajoutée par le lot P3, présente seulement si le journal porte `draft` (bots, véhicule) :
`draft_time_s`, secondes passées à l'abri en roulant (abri d'au moins `draft.SHELTER_MIN`, 5 % du plafond de
groupe, vitesse d'au moins `draft.SHELTER_MIN_SPEED_MPS`) ; lot AS5 : `draft_kj`, énergie économisée à l'abri
(kJ, au dixième), somme des `draft_w` relevés à 1 Hz sur ces mêmes secondes (0 pour un journal antérieur au lot).

Clés ajoutées par le lot M4, présentes seulement pour un journal qui porte ces informations
(un journal antérieur donne exactement le même bilan qu'avant) :
- dans chaque bloc ERG, si le journal porte `erg_bias_pct` : `bias_pct` (biais moyen du Click,
  en %), `target_nobias_w` (cible moyenne sans biais : cible du `.zwo` × FTP, soit
  `target_w / (1 + biais / 100)`) et `delta_nobias_w` (puissance moyenne − cible sans biais) ;
- `devices` : {appareil : {drops, down_s}} (nombre de coupures et durée totale hors liaison,
  arrondie à 0,1 s ; une coupure non refermée court jusqu'à la fin de la séance), pour un
  journal qui contient des lignes `device`.

Clé ajoutée par le lot N20 (bilan en tuiles, révision 1.10) : `power_profile` = {step_s, power_w,
target_w}, courbe réduite de la séance pour le graphique du bilan : au plus `PROFILE_POINTS` points,
chacun la moyenne de `step_s` échantillons consécutifs (le dernier peut en compter moins), arrondie au
watt ; `target_w` : cible ERG moyenne des mêmes échantillons (`null` pour un point sans cible), ou `null`
pour une séance sans cible ; `power_profile` vaut `null` sans échantillon.

Clé ajoutée par le lot O10, présente seulement pour une séance de test de FTP (ligne `ftp_test`
du journal) : `ftp_test` = {test, ftp_w, method, ref_power_w, held_s, step_w, warnings,
previous_ftp_w} (voir `ftp_test.py`).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..draft import SHELTER_MIN, SHELTER_MIN_SPEED_MPS
from ..fit_export import summarize
from ..journal import GAME_KINDS, TIMER_EVENTS, read_journal

ZONES: tuple[tuple[str, float, float | None], ...] = (
    ("Z1", 0.0, 55.0), ("Z2", 55.0, 75.0), ("Z3", 75.0, 90.0), ("Z4", 90.0, 105.0),
    ("Z5", 105.0, 120.0), ("Z6", 120.0, 150.0), ("Z7", 150.0, None),
)
BEST_WINDOWS: tuple[tuple[str, int], ...] = (("5s", 5), ("1min", 60), ("5min", 300), ("20min", 1200))
NP_WINDOW_S = 30
ALT_SMOOTH_S = 10
CLIMB_THRESHOLD_M = 1.0


class SummaryError(Exception):
    """Fichier introuvable, illisible, vide ou d'extension non prise en charge."""


@dataclass
class Session:
    records: list[dict]
    events: list[dict]
    fmt: str
    devices: list[dict] = field(default_factory=list)   # lignes `device` (lot M4)
    ftp_tests: list[dict] = field(default_factory=list)   # lignes `ftp_test` (lot O10)
    games: list[dict] = field(default_factory=list)       # lignes de jeu (`journal.GAME_KINDS`), lues par CO6


# --- lecture ----------------------------------------------------------------------------

def load_session(path: Path) -> Session:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in (".jsonl", ".fit"):
        raise SummaryError(f"extension non prise en charge ({path.suffix or 'aucune'}) : attendu .jsonl ou .fit")
    if not path.is_file():
        raise SummaryError(f"fichier introuvable : {path}")
    try:
        session = _load_jsonl(path) if ext == ".jsonl" else _load_fit(path)
    except SummaryError:
        raise
    except Exception as exc:
        raise SummaryError(f"fichier illisible ({path}) : {exc}") from exc
    if not session.records:
        raise SummaryError(f"aucun relevé dans {path}")
    return session


def _load_jsonl(path: Path) -> Session:
    records, events, devices, ftp_tests, games = [], [], [], [], []
    for line in read_journal(path):
        if not isinstance(line, dict):
            continue
        if line.get("kind") == "record" and line.get("ts") is not None:
            records.append(line)
        elif line.get("kind") == "event" and line.get("event") in TIMER_EVENTS and line.get("ts") is not None:
            events.append(line)
        elif line.get("kind") == "device" and line.get("device") and line.get("ts") is not None:
            devices.append(line)
        elif line.get("kind") == "ftp_test":
            ftp_tests.append(line)
        elif line.get("kind") in GAME_KINDS:
            games.append(line)
    return Session(records, events, "jsonl", devices, ftp_tests, games)


def _load_fit(path: Path) -> Session:
    from fit_tool.profile.messages.event_message import EventMessage
    from fit_tool.profile.messages.record_message import RecordMessage
    from fit_tool.profile.profile_type import Event, EventType

    from ..fit_export import iter_records

    records, events = [], []
    for rec in iter_records(path):
        m = rec.message
        if isinstance(m, RecordMessage) and m.timestamp is not None:
            records.append({
                "ts": m.timestamp / 1000.0, "alt": m.altitude, "distance": m.distance or 0.0,
                "speed": m.speed or 0.0, "power": m.power, "cadence": m.cadence, "hr": m.heart_rate,
            })
        elif isinstance(m, EventMessage) and m.timestamp is not None and _enum_value(m.event) == Event.TIMER.value:
            kind = _enum_value(m.event_type)
            if kind == EventType.START.value:
                events.append({"event": "start" if not events else "resume", "ts": m.timestamp / 1000.0})
            elif kind == EventType.STOP_ALL.value:
                events.append({"event": "pause", "ts": m.timestamp / 1000.0})
    if events and events[-1]["event"] == "pause":
        events[-1]["event"] = "stop"
    return Session(records, events, "fit")


def _enum_value(v: Any) -> Any:
    return getattr(v, "value", v)   # fit-tool relit les énumérations en entiers


def running_records(records: list[dict], events: list[dict]) -> list[dict]:
    """Relevés hors pauses : ceux qui tombent strictement entre `pause` et `resume` sont écartés."""
    pauses: list[tuple[float, float]] = []
    paused_at: float | None = None
    for ev in sorted(events, key=lambda e: e["ts"]):
        if ev["event"] == "pause" and paused_at is None:
            paused_at = ev["ts"]
        elif ev["event"] == "resume" and paused_at is not None:
            pauses.append((paused_at, ev["ts"]))
            paused_at = None
    if paused_at is not None:
        pauses.append((paused_at, math.inf))
    return [r for r in records if not any(a < r["ts"] < b for a, b in pauses)]


MAX_GAP_S = 2.0   # trou de relevés au-delà duquel une meilleure puissance ne se prolonge pas (comme PP1)


def running_segments(records: list[dict], events: list[dict]) -> list[list[dict]]:
    """Tronçons continus des relevés hors pauses (revue RC13, C6-02) : coupés à chaque pause et à chaque trou
    de plus de `MAX_GAP_S` entre deux relevés. NP et zones lisent la série recollée (`running_records`) ;
    une meilleure puissance sur une fenêtre ne doit pas enjamber une pause."""
    pauses: list[tuple[float, float]] = []
    paused_at: float | None = None
    for ev in sorted(events, key=lambda e: e["ts"]):
        if ev["event"] == "pause" and paused_at is None:
            paused_at = ev["ts"]
        elif ev["event"] == "resume" and paused_at is not None:
            pauses.append((paused_at, ev["ts"]))
            paused_at = None
    if paused_at is not None:
        pauses.append((paused_at, math.inf))
    out: list[list[dict]] = []
    cur: list[dict] = []
    prev_ts: float | None = None
    for r in records:
        ts = float(r["ts"])
        if any(a < ts < b for a, b in pauses):
            if cur:
                out.append(cur)
            cur, prev_ts = [], None
            continue
        if prev_ts is not None and (ts - prev_ts > MAX_GAP_S or any(prev_ts <= a < ts for a, _ in pauses)):
            out.append(cur)
            cur = []
        cur.append(r)
        prev_ts = ts
    if cur:
        out.append(cur)
    return out


# --- calculs ----------------------------------------------------------------------------

def rolling_means(values: list[float], window: int) -> list[float]:
    """Moyennes glissantes complètes sur `window` échantillons (aucune si la série est plus courte)."""
    if window <= 0 or len(values) < window:
        return []
    out, acc = [], sum(values[:window])
    out.append(acc / window)
    for i in range(window, len(values)):
        acc += values[i] - values[i - window]
        out.append(acc / window)
    return out


def normalized_power(powers: list[float]) -> float:
    if not powers:
        return 0.0
    rolled = rolling_means(powers, NP_WINDOW_S) or [sum(powers) / len(powers)]
    return (sum(p ** 4 for p in rolled) / len(rolled)) ** 0.25


def elevation_gain(altitudes: list[float]) -> float:
    if not altitudes:
        return 0.0
    # Moyenne glissante sur les 10 dernières secondes (fenêtre partielle au début).
    smooth, acc = [], 0.0
    for i, a in enumerate(altitudes):
        acc += a
        if i >= ALT_SMOOTH_S:
            acc -= altitudes[i - ALT_SMOOTH_S]
        smooth.append(acc / min(i + 1, ALT_SMOOTH_S))
    gain, ref = 0.0, smooth[0]
    for a in smooth[1:]:
        if a - ref >= CLIMB_THRESHOLD_M:
            gain += a - ref
            ref = a
        elif a < ref:
            ref = a
    return gain


def zone_of(power: float, ftp: float) -> int:
    pct = power / ftp * 100.0
    for i, (_, _, high) in enumerate(ZONES):
        if high is None or pct < high:
            return i
    return len(ZONES) - 1


def _avg_max(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {"avg": round(sum(values) / len(values), 1), "max": round(max(values), 1)}


PROFILE_POINTS = 50   # lot N20 : points de la courbe réduite du bilan (`power_profile`)
DRAFT_MIN = SHELTER_MIN   # 5 % du plafond de groupe (0,55) : même seuil que « Abri 5 % » du HUD et que `draft_w`


def intensity_tss(np_w: float, duration_s: float, ftp_w: float) -> tuple[float, float]:
    """IF et TSS (non arrondis) depuis la NP et la durée de roulage, seule partie du bilan qui dépend de la FTP :
    l'historique les recalcule depuis son cache quand la FTP change, sans relire la séance."""
    intensity = np_w / ftp_w
    return intensity, duration_s / 3600.0 * intensity ** 2 * 100.0


def compute_summary(session: Session, ftp_w: float, source: str = "", raw: bool = False) -> dict[str, Any]:
    """Bilan d'une séance. `raw` : ajoute `np_raw` et `timer_raw` (NP et durée non arrondies, cache de l'historique)."""
    if ftp_w <= 0:
        raise SummaryError(f"FTP invalide : {ftp_w}")
    s = summarize(session.records, session.events)
    recs = running_records(session.records, session.events)
    powers = [max(0.0, float(r["power"])) if r.get("power") is not None else 0.0 for r in recs]
    duration_s = s.timer_s

    np_w = normalized_power(powers)
    intensity, tss = intensity_tss(np_w, duration_s, ftp_w)

    zone_s = [0] * len(ZONES)
    for p in powers:
        zone_s[zone_of(p, ftp_w)] += 1
    n = len(powers)
    zones = [{"zone": name, "low_pct": lo, "high_pct": hi, "seconds": zone_s[i],
              "pct": round(zone_s[i] / n * 100.0, 1) if n else 0.0}
             for i, (name, lo, hi) in enumerate(ZONES)]

    best = {}
    seg_powers = [[max(0.0, float(r["power"])) if r.get("power") is not None else 0.0 for r in seg]
                  for seg in running_segments(session.records, session.events)]
    for key, win in BEST_WINDOWS:   # par tronçon continu : une fenêtre n'enjambe pas une pause (RC13)
        rolled = [m for seg in seg_powers for m in rolling_means(seg, win)]
        best[key] = round(max(rolled), 1) if rolled else None

    alts = [float(r["alt"]) for r in recs if r.get("alt") is not None]
    cads = [float(r["cadence"]) for r in recs if r.get("cadence")]
    hrs = [float(r["hr"]) for r in recs if r.get("hr")]

    hr_dict = _avg_max(hrs)
    # Secondes où le driver a déclaré la FC relayée figée (lot Q5) : marquées dans le .jsonl
    # (`hr_frozen`), absentes d'un FIT ; un enregistrement par seconde.
    hr_ignored_s = float(sum(1 for r in recs if r.get("hr_frozen")))
    if hr_ignored_s > 0 and hr_dict is not None:
        hr_dict["ignored_s"] = hr_ignored_s

    out = {
        "source": source,
        "format": session.fmt,
        "ftp_w": round(ftp_w, 1),
        "start_ts": s.start_ts,
        "duration_s": round(duration_s, 1),
        "elapsed_s": round(s.elapsed_s, 1),
        "distance_m": round(s.distance_m, 1),
        "elevation_gain_m": round(elevation_gain(alts), 1),
        "avg_power_w": round(sum(powers) / n, 1) if n else 0.0,
        "np_w": round(np_w, 1),
        "if": round(intensity, 2),
        "tss": round(tss, 1),
        "zones": zones,
        "best_power_w": best,
        "cadence": _avg_max(cads),
        "hr": hr_dict,
        "erg": _erg_blocks(recs, powers),
        "power_profile": power_profile(recs, powers),
    }
    if raw:
        out["np_raw"], out["timer_raw"] = np_w, duration_s
    if hr_ignored_s > 0:
        out["hr_ignored_s"] = hr_ignored_s
    if session.devices:
        out["devices"] = _device_drops(session)
    if any(r.get("draft") is not None for r in recs):
        # lot P3 : relevés à 1 Hz, abri compté à partir de 5 % (comme l'indicateur du HUD), en roulant ; l'énergie
        # sur les mêmes secondes (audit du 12 décembre : plus de kJ hors du temps « dans la roue »)
        sheltered = [r for r in recs if (r.get("draft") or 0.0) >= DRAFT_MIN
                     and (r.get("speed") or 0.0) >= SHELTER_MIN_SPEED_MPS]
        out["draft_time_s"] = len(sheltered)
        out["draft_kj"] = round(sum(r.get("draft_w") or 0 for r in sheltered) / 1000.0, 1)   # W × 1 s par relevé
    if session.ftp_tests:   # lot O10 : dernier résultat écrit
        out["ftp_test"] = {k: v for k, v in session.ftp_tests[-1].items() if k not in ("kind", "ts")}
    return out


def power_profile(recs: list[dict], powers: list[float],
                  points: int = PROFILE_POINTS) -> dict[str, Any] | None:
    """Courbe réduite de la séance (lot N20) : moyennes de `step_s` échantillons consécutifs, au plus
    `points` points ; cible ERG moyenne des échantillons qui en ont une, `null` sans cible."""
    n = len(powers)
    if n == 0:
        return None
    step = math.ceil(n / points)
    power_w: list[int] = []
    target_w: list[int | None] = []
    for i in range(0, n, step):
        chunk = powers[i:i + step]
        power_w.append(int(round(sum(chunk) / len(chunk))))
        tgts = [float(r["target_w"]) for r in recs[i:i + step]
                if r.get("target_w") is not None and r.get("mode", "ERG") == "ERG"]
        target_w.append(int(round(sum(tgts) / len(tgts))) if tgts else None)
    has_target = any(t is not None for t in target_w)
    return {"step_s": step, "power_w": power_w, "target_w": target_w if has_target else None}


def _device_drops(session: Session) -> dict[str, dict[str, float]]:
    """Coupures par appareil : nombre de passages à `down` et durée jusqu'au retour (`up`)."""
    ends = [r["ts"] for r in session.records] + [e["ts"] for e in session.events]
    end_ts = max(ends) if ends else None
    out: dict[str, dict[str, float]] = {}
    down_since: dict[str, float] = {}
    for line in sorted(session.devices, key=lambda d: d["ts"]):
        dev, ts = str(line["device"]), float(line["ts"])
        stats = out.setdefault(dev, {"drops": 0, "down_s": 0.0})
        if line.get("state") == "down" and dev not in down_since:
            stats["drops"] += 1
            down_since[dev] = ts
        elif line.get("state") == "up" and dev in down_since:
            stats["down_s"] += ts - down_since.pop(dev)
    for dev, since in down_since.items():
        if end_ts is not None:
            out[dev]["down_s"] += max(end_ts - since, 0.0)
    for stats in out.values():
        stats["down_s"] = round(stats["down_s"], 1)
    return out


def _erg_blocks(recs: list[dict], powers: list[float]) -> dict[str, Any] | None:
    blocks: dict[int, list[float]] = {}
    for r, p in zip(recs, powers):
        if r.get("block") is not None and r.get("mode", "ERG") == "ERG":
            blocks.setdefault(int(r["block"]), []).append(p)
    if not blocks:
        return None
    targets: dict[int, list[float]] = {}
    for r in recs:
        if r.get("block") is not None and r.get("mode", "ERG") == "ERG" and r.get("target_w") is not None:
            targets.setdefault(int(r["block"]), []).append(float(r["target_w"]))
    biases: dict[int, list[float]] = {}
    nobias: dict[int, list[float]] = {}
    has_bias = any(r.get("erg_bias_pct") is not None for r in recs)
    for r in recs:
        if r.get("block") is not None and r.get("mode", "ERG") == "ERG" and \
                r.get("erg_bias_pct") is not None and r.get("target_w") is not None:
            b, bias = int(r["block"]), float(r["erg_bias_pct"])
            biases.setdefault(b, []).append(bias)
            nobias.setdefault(b, []).append(float(r["target_w"]) / (1.0 + bias / 100.0))
    out = []
    for b in sorted(blocks):
        avg_w = round(sum(blocks[b]) / len(blocks[b]), 1)
        tgt_w = round(sum(targets[b]) / len(targets[b]), 1) if b in targets else None
        row = {"block": b, "seconds": len(blocks[b]), "avg_power_w": avg_w,
               "target_w": tgt_w,
               "delta_w": round(avg_w - tgt_w, 1) if tgt_w is not None else None}
        if has_bias:
            nb = round(sum(nobias[b]) / len(nobias[b]), 1) if b in nobias else None
            row.update({"bias_pct": round(sum(biases[b]) / len(biases[b]), 1) if b in biases else None,
                        "target_nobias_w": nb,
                        "delta_nobias_w": round(avg_w - nb, 1) if nb is not None else None})
        out.append(row)
    available = bool(targets)
    return {"target_available": available,
            "note": None if available else "cible ERG absente du journal : écart à la cible indisponible",
            "blocks": out}


# --- affichage --------------------------------------------------------------------------

def _hms(seconds: float) -> str:
    total = int(round(max(seconds, 0.0)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}"


def format_text(r: dict[str, Any]) -> str:
    lines = [
        f"Bilan de séance : {r['source']}",
        f"Durée {_hms(r['duration_s'])} (écoulé {_hms(r['elapsed_s'])}), distance {r['distance_m'] / 1000:.2f} km, "
        f"dénivelé + {r['elevation_gain_m']:.0f} m",
        f"Puissance : moyenne {r['avg_power_w']:.0f} W, NP {r['np_w']:.0f} W ; "
        f"FTP {r['ftp_w']:.0f} W, IF {r['if']:.2f}, TSS {r['tss']:.0f}",
        "Zones :",
    ]
    for z in r["zones"]:
        rng = f"< {z['high_pct']:.0f} %" if z["low_pct"] == 0 else (
            f"> {z['low_pct']:.0f} %" if z["high_pct"] is None else f"{z['low_pct']:.0f} à {z['high_pct']:.0f} %")
        lines.append(f"  {z['zone']} {rng:<12} {_hms(z['seconds']):>8}  {z['pct']:5.1f} %")
    best = ", ".join(f"{k} {v:.0f} W" for k, v in r["best_power_w"].items() if v is not None)
    lines.append(f"Meilleures puissances : {best or 'séance trop courte'}")
    if r["cadence"]:
        lines.append(f"Cadence : moyenne {r['cadence']['avg']:.0f}, max {r['cadence']['max']:.0f} rpm")
    if r["hr"]:
        hr_line = f"FC : moyenne {r['hr']['avg']:.0f}, max {r['hr']['max']:.0f} bpm"
        ignored = r["hr"].get("ignored_s") or r.get("hr_ignored_s")
        if ignored:
            hr_line += f" (durée totale ignorée : {_hms(ignored)})"
        lines.append(hr_line)
    elif r.get("hr_ignored_s"):
        lines.append(f"FC : aucune mesure valide (durée totale ignorée : {_hms(r['hr_ignored_s'])})")
    if r["erg"]:
        lines.append("ERG, par bloc :")
        for b in r["erg"]["blocks"]:
            target = (f" / cible {b['target_w']:.0f} W, écart {b['delta_w']:+.0f} W"
                      if b["target_w"] is not None and b["delta_w"] is not None else "")
            if b.get("bias_pct") and b.get("delta_nobias_w") is not None:
                target += (f" (biais {b['bias_pct']:+.0f} % ; sans biais : cible "
                           f"{b['target_nobias_w']:.0f} W, écart {b['delta_nobias_w']:+.0f} W)")
            lines.append(f"  bloc {b['block']:>2} : {_hms(b['seconds'])}, {b['avg_power_w']:.0f} W{target}")
        if r["erg"]["note"]:
            lines.append(f"  ({r['erg']['note']})")
    if r.get("draft_time_s") is not None:
        lines.append(f"Temps à l'abri : {_hms(r['draft_time_s'])}")
        if r.get("draft_kj") is not None:
            lines.append(f"Énergie économisée à l'abri : {r['draft_kj']:.1f} kJ")
    if r.get("devices"):
        lines.append("Coupures des appareils :")
        for dev, d in r["devices"].items():
            lines.append(f"  {dev} : {d['drops']} coupure(s), {_hms(d['down_s'])} hors liaison")
    if r.get("ftp_test"):
        from ..ftp_test import FtpResult, FtpTestError

        try:
            lines.append(FtpResult.from_line(r["ftp_test"]).describe())
        except (FtpTestError, TypeError, ValueError):
            lines.append("Test de FTP : résultat illisible")
    return "\n".join(lines)


def run(path: Path | None, ftp: float | None, as_json: bool, config_path: Path | None = None) -> int:
    from .. import config as config_mod
    from ..journal import latest_journal

    if path is None:
        path = latest_journal()
        if path is None:
            print("Aucun journal trouvé.", file=sys.stderr)
            return 1
    if ftp is None:
        try:
            ftp = float(config_mod.load(config_path).rider.ftp_w)
        except config_mod.ConfigError as exc:
            print(f"openride-core : configuration invalide : {exc} (utiliser --ftp)", file=sys.stderr)
            return 1
    try:
        result = compute_summary(load_session(path), ftp, str(path))
    except SummaryError as exc:
        print(f"openride-core summary : {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2) if as_json else format_text(result))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m openride_core.tools.session_summary",
                                description="Bilan d'une séance (.jsonl ou .fit).")
    p.add_argument("file", nargs="?", type=Path, help="journal .jsonl ou .fit (défaut : dernier journal)")
    p.add_argument("--ftp", type=float, help="FTP en watts (défaut : config.toml)")
    p.add_argument("--json", action="store_true", help="sortie JSON")
    p.add_argument("--config", type=Path, help="config.toml (défaut : ~/OpenRide/config.toml)")
    a = p.parse_args(argv)
    return run(a.file, a.ftp, a.json, a.config)


if __name__ == "__main__":
    raise SystemExit(main())
