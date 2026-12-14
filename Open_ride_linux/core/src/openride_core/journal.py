"""Journal continu de séance (SRS §9).

Un fichier JSONL par séance, une ligne par seconde, vidée sur disque à chaque ligne : après
un plantage, `openride-core recover` peut transformer le dernier journal en FIT.

Sortes de lignes :
- `{"kind": "header", "version": 1, "route_id": ..., "workout_id": ..., "source": ...}` en tête
  (`workout_id` : entraînement ERG choisi ou `null`, absent des journaux antérieurs au lot N8 ;
  `source` : `live` (trainer réel), `simulated` (trainer `mock` ou `sim`) ou `replay` (rejeu),
  absent des journaux antérieurs au lot V2, qui le lit pour la progression ; `ftp_w` facultatif :
  FTP de la séance, lue pour les pièces gagnées à l'effort, lot V3b, écrite à partir de V11) ;
  champ facultatif `plan` = `{"id": ..., "week": n, "day": "mardi"}` quand la séance réalise une
  séance d'un plan d'entraînement actif (lot O11), absent sinon ;
  champ facultatif `loadout` = `{"frame": ..., "wheels": ..., "mass_delta_kg": ..., "cda_delta_pct": ...}`
  (équipement du cadre et des roues, lot V11), `null` pour une run Cyber-Rogue où il ne
  s'applique pas (lot V5) ; champs facultatifs `profile_id` et `profile_type` (`joueur` ou
  `essai`) : profil de joueur de la séance (série MJ, lot MJ2), absents sans profil choisi ;
- `{"kind": "record", "ts": ..., ...}`  échantillon à 1 Hz ;
- `{"kind": "event", "ts": ..., "event": "start" | "pause" | "resume" | "stop"}` ; une pause porte
  aussi sa raison, `"reason": "user" | "trainer_lost" | "engine_lost" | ...` (champ facultatif, absent
  des journaux antérieurs au 28 octobre 2026), lue par le chronométrage des segments ;
- `{"kind": "event", "ts": ..., "event": "resume_after_crash"}` : le core relancé après un
  plantage reprend la séance dans le même fichier (lot N8) ; ce n'est pas un événement du
  chronomètre : les lectures du chronomètre et le FIT ne gardent que `TIMER_EVENTS` ;
- `{"kind": "event", "ts": ..., "event": "decrochage"}` : repère posé par le cycliste (Z long au Click,
  Maj+Z au clavier, spécification générale §7.1, lot X47) quand il sent le trainer décrocher ; relu par
  l'outil `decrochages` (lot X44), hors chronomètre comme `resume_after_crash` ;
- `{"kind": "device", "ts": ..., "device": "trainer" | "click_plus" | "click_minus" | "hr",
  "state": "up" | "down"}` au changement d'état d'un appareil (lot M4, absentes des journaux
  antérieurs au 24 octobre 2026). Les lectures qui ne connaissent pas cette sorte l'ignorent ;
- `{"kind": "ftp_test", "ts": ..., "test": "ramp", "ftp_w": ..., "method": ...,
  "ref_power_w": ..., "held_s": ..., "step_w": ..., "warnings": [...], "previous_ftp_w": ...}`
  à la fin d'une séance de test de FTP, juste avant l'événement `stop` (lot O10, voir
  `ftp_test.py`) ; `ftp_w`, `ref_power_w` et `step_w` peuvent valoir `null`. Ligne facultative :
  les journaux sans test restent lus comme avant, et les lectures qui ne la connaissent pas l'ignorent.
- `{"kind": "junction", "ts": ..., "id": ..., "s_m": ..., "branch": ..., "of": n, "how": "default" |
  "click" | "key" | "validated", "road_class": "p" | "s" | "t" | "m" | "c" | "k"}` : en monde ouvert
  (lot W9), la branche prise à un carrefour, écrite au verrouillage ; `how` dit si c'est la branche par
  défaut du navigateur, un choix au Click, au clavier ou validé tout de suite. Les lectures qui ne
  connaissent pas cette sorte l'ignorent.
- `{"kind": "ftms", "ts": ..., "event": "status", "code": "0x14", "name": "SPIN_DOWN_STATUS", "data": "<hex>",
  "echo": bool}` : chaque Fitness Machine Status du trainer (0x02, 0x03, 0x14, 0xFF…) ; `"event":
  "training_status"` (`data`, avec `trace_ftms`) ; `"event": "brake_loss"` (`from_w`, `to_w`,
  `cadence_rpm`, `speed_kmh`), puis `"power_back"` (`after_s`, `power_w`) ou `"power_not_back"`
  (`after_s`) : le frein lâché du 29 octobre 2026 ; `"event": "resistance_weak"` (`retake`, `level`, `force_n`,
  `target_n`, `speed_kmh`, `k`) puis `"resistance_fallback"` (mêmes champs sans `retake`) : résistance
  calculée sans effet, contrôle repris puis repli sur le SIM du trainer (essai du 2 novembre). Lignes facultatives, absentes du FIT ; les lectures
  qui ne connaissent pas cette sorte l'ignorent.
- `{"kind": "bots", "ts": ..., "t": ..., "reason": "start" | "set_bots", "bots": [{"id": ..., "name": ...,
  "kind": "constant" | "ghost", "power_w": ... | "profile": ..., "level_pct": ...}]}` : bots de la séance
  au départ (s'il y en a) et à chaque changement fait sur l'écran de pause (commande `set_bots`, lot N18) ;
  `t` : temps de la séance ; `power_w` pour un bot à puissance constante, `profile` (et `level_pct` s'il
  a été choisi) pour un bot à profil. Ligne facultative, absente du FIT ; les lectures qui ne
  connaissent pas cette sorte l'ignorent.
`ts` est l'heure Unix (secondes, UTC).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import IO, Iterator

from .config import OPENRIDE_HOME

JOURNAL_DIR = OPENRIDE_HOME / "Activities" / ".journal"

FSYNC_EVERY_S = 5.0   # fsync bloque la boucle ~7 ms ; flush à chaque ligne protège déjà d'un plantage du programme

TIMER_EVENTS = ("start", "pause", "resume", "stop")
EVENTS = (*TIMER_EVENTS, "resume_after_crash", "decrochage", "u_turn")   # u_turn : demi-tour (lot N17)
DEVICES = ("trainer", "click_plus", "click_minus", "hr")
DEVICE_STATES = ("up", "down")


@dataclass
class Record:
    ts: float
    t: float                     # temps de séance chronométré (s)
    lat: float | None = None
    lon: float | None = None
    alt: float | None = None
    distance: float = 0.0        # m
    speed: float = 0.0           # m/s
    power: float | None = None   # W
    cadence: float | None = None # rpm
    hr: int | None = None        # bpm
    grade: float | None = None   # %
    mode: str = "SIM"
    gear: int | None = None
    grade_sent: float | None = None   # % envoyé au trainer en SIM (braquet, anticipation, lissage)
    difficulty_pct: int | None = None
    block: int | None = None     # bloc d'entraînement ERG (à partir de 1)
    target_w: float | None = None  # cible ERG envoyée au trainer (W), None en SIM / FreeRide / pause
    erg_bias_pct: float | None = None  # biais du Click appliqué à la cible (%, 0 sans appui), None hors ERG actif
    head_mps: float | None = None      # vent de face (m/s, positif de face), None vent coupé (lot P2)
    cross_mps: float | None = None     # vent de travers (m/s, positif venant de droite), None vent coupé (lot P34)
    wind_grade_pct: float | None = None  # supplément de pente dû au vent et à l'abri (SIM), lots P2 et P3
    draft: float | None = None         # abri de la physique (0 à 0,60 : bots, véhicule), None en solo (lot P3)
    draft_w: int | None = None         # watts économisés aux pédales (W), None sous draft.SHELTER_MIN (lot AS5)
    hr_frozen: bool | None = None      # True : FC relayée par le trainer figée, ignorée (lot Q5)
    erg_kind: str | None = None        # ERG d'une session libre : `free` ou `cadence`, None sinon (lot O18)
    cadence_target_rpm: int | None = None  # cadence cible de l'ERG cadence (tr/min), None sinon (lot O18)
    surface: str | None = None         # surface roulée (paved, compacted, gravel, dirt), None gravel coupé (lot U21)
    gravel_grade_pct: float | None = None  # supplément de pente du gravel avant la borne commune, None gravel coupé
    pos: float | None = None           # position sur le parcours (m) quand elle diffère de `distance`, après un demi-tour (lot N17)


# Champs facultatifs (séries P et Q, lot O18) absents de la ligne quand ils valent None (vent coupé,
# pas de bot, pas d'ERG libre, gravel coupé) :
# une séance sans vent ni bot garde exactement les lignes d'avant, et la mémoire de la séance aussi.
OPTIONAL_RECORD_KEYS = ("head_mps", "cross_mps", "wind_grade_pct", "draft", "draft_w", "hr_frozen", "erg_kind", "cadence_target_rpm",
                        "surface", "gravel_grade_pct", "pos")


# Lignes de jeu de la série T (lot T7), lues par les records (T5) et la progression (V5).
GAME_KINDS = ("mode_error",   # filet de la boucle : erreur d'un mode, séance terminée (audit du 22 novembre, R3)
              "powerup", "segment", "jersey", "rogue", "rogue_run", "rogue_snapshot",   # R8 : run Cyber-Rogue
              "wtf_start", "wtf", "wtf_summary",   # lot WTF2 : mode « What the fuck »
              "survivor_start", "survivor", "survivor_summary",   # lot DS2 : Dernier survivant
              "gp_start", "gp", "gp_summary",   # lot GP2 : Grand Prix des objets
              "track_start", "track", "track_summary",   # lot VD6 : épreuves de piste
              "elo",   # lot BOT-elo : cote du cycliste après une course à classement
              "league_new", "league_start", "league_round",   # lot CH3 : ligue d'hiver
              "chain",   # lot PE1b : parcours enchaîné en session libre (un tour du FIT)
              "fil_rouge", "fil_rouge_summary",   # lot FIL1 : fil rouge de la séance libre (missions et bilan)
              "race_snapshot")   # lot RC1 : instantané d'une course, pour la reprendre après un plantage

def record_line(rec: Record) -> dict:
    # Dictionnaire construit sans ces clés (un `del` ne réduirait pas sa table en mémoire).
    return {"kind": "record", **{k: v for k, v in asdict(rec).items()
                                 if v is not None or k not in OPTIONAL_RECORD_KEYS}}


class JournalWriter:
    def __init__(self, path: Path, route_id: str | None = None, workout_id: str | None = None,
                 header: bool = True, source: str | None = None, plan: dict | None = None,
                 progression: dict | None = None, profile: dict | None = None) -> None:
        """Ouvre le journal en ajout ; `header=False` continue un journal existant (reprise, lot N8)."""
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._fh: IO[str] = path.open("a", encoding="utf-8")
        self._last_sync = 0.0
        if header:
            head = {"kind": "header", "version": 1, "route_id": route_id, "workout_id": workout_id}
            if source is not None:
                head["source"] = source
            if plan:
                head["plan"] = plan
            if progression:   # `loadout` et `ftp_w` de la série V (lot V11), absents sans progression
                head.update(progression)
            if profile:   # `profile_id` et `profile_type` (série MJ, lot MJ2), absents sans profil choisi
                head.update(profile)
            self._write(head)

    def _write(self, obj: dict) -> None:
        self._fh.write(json.dumps(obj, separators=(",", ":")) + "\n")
        self._fh.flush()   # survit à un plantage du programme
        now = time.monotonic()
        if now - self._last_sync >= FSYNC_EVERY_S:   # survit aussi à une coupure de courant (à 5 s près)
            os.fsync(self._fh.fileno())
            self._last_sync = now

    def record(self, rec: Record) -> None:
        self._write(record_line(rec))

    def event(self, name: str, ts: float, reason: str | None = None, extra: dict | None = None) -> None:
        """Événement ; `extra` : champs propres à l'événement (`s`, `distance` et `dir` du demi-tour, lot N17)."""
        if name not in EVENTS:
            raise ValueError(f"événement inconnu : {name}")
        line = {"kind": "event", "event": name, "ts": ts}
        if reason:
            line["reason"] = reason
        if extra:
            line.update(extra)
        self._write(line)

    def device(self, device: str, state: str, ts: float) -> None:
        """Changement d'état d'un appareil (coupure ou retour), lot M4."""
        if device not in DEVICES:
            raise ValueError(f"appareil inconnu : {device}")
        if state not in DEVICE_STATES:
            raise ValueError(f"état d'appareil inconnu : {state}")
        self._write({"kind": "device", "ts": ts, "device": device, "state": state})

    def ftp_test(self, line: dict) -> None:
        """Résultat d'un test de FTP (lot O10) : `FtpResult.to_line()`."""
        self._write({**line, "kind": "ftp_test"})

    def ftms(self, line: dict) -> None:
        """Statut ou perte de frein du trainer (29 octobre 2026) : ligne `ftms` déjà formée."""
        self._write({**line, "kind": "ftms"})

    def junction(self, line: dict) -> None:
        """Branche prise à un carrefour du monde ouvert (lot W9)."""
        self._write({**line, "kind": "junction"})

    def bots(self, line: dict) -> None:
        """Bots de la séance (lot N18) : ligne `bots` déjà formée."""
        self._write({**line, "kind": "bots"})

    def powerup(self, kind: str, t_start: float, duration_s: float, ts: float) -> None:
        """Bonus activé (série T, lot T5) : type, début en temps chronométré, durée."""
        self._write({"kind": "powerup", "ts": ts, "powerup": kind, "t": round(t_start, 2),
                     "duration_s": round(duration_s, 2)})

    def game(self, line: dict) -> None:
        """Ligne de jeu de la série T (lot T7) : `powerup`, `segment` ou `jersey`, déjà formée."""
        if line.get("kind") not in GAME_KINDS:
            raise ValueError(f"ligne de jeu inconnue : {line.get('kind')}")
        self._write(line)

    def close(self) -> None:
        if not self._fh.closed:
            self._fh.flush()
            os.fsync(self._fh.fileno())
            self._fh.close()

    def __enter__(self) -> "JournalWriter":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def read_journal(path: Path) -> Iterator[dict]:
    """Relit un journal ; une dernière ligne tronquée (plantage en cours d'écriture) est ignorée."""
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def latest_journal(directory: Path | None = None) -> Path | None:
    """Journal le plus récent de `directory` (défaut : journaux du profil en cours, lot MJ1)."""
    if directory is None:
        from . import profiles
        directory = profiles.current().journal_dir
    files = sorted(directory.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None
