"""Fil rouge de la séance libre (lot FIL1, idée choisie par le propriétaire le 14 décembre, module pur).

En séance libre, une petite mission toutes les 2 à 3 minutes : « Tiens 90 tr/min pendant 500 m », « Rattrape
<nom> », « Reste sous 125 W dans la descente »… Réussie ou ratée, la suivante arrive. Réglage `ride.fil_rouge`
(« Fil rouge en séance libre », coupé par défaut : le fil rouge est optionnel).

Règles :
- jamais deux fois la même mission de suite, et toutes les missions possibles passent avant qu'une revienne
  (sac) ; une mission du terrain (montée, descente) ou d'un bot devant passe en priorité quand l'occasion est là ;
- missions dosées pour une séance de tous les jours : sprint à 130 % de la FTP (150 % en mode WTF), montée à
  80 % de la FTP, cadence à ± 5 tr/min (variabilité réelle au home trainer, plus large que les ± 3 du WTF) ;
- rien ne se juge pendant une coupure des mesures ; en ERG (entraînement, ERG libre de la pause), la mission en
  cours est annulée sans compter et aucune autre ne part : la puissance n'y est pas au cycliste ;
- la puissance mesurée, la pente et la physique ne changent jamais : le fil rouge ne fait que proposer et juger.

Les micro-défis de temps (cadence, sprint, plafond, régularité, moulinette) viennent du mode WTF
(`micro_challenges.py`) ; la montée et la chasse sont propres au fil rouge. Le terrain devant et les bots devant
sont lus par des fonctions passées à `step`, appelées seulement quand une mission se choisit.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .micro_challenges import Challenge

FIRST_S = 60.0                  # première mission après 1 min de séance
PERIOD_S = (120.0, 180.0)       # une mission toutes les 2 à 3 min (d'un début au suivant)
REST_S = 30.0                   # au moins 30 s sans mission entre deux
LOOK_M = 1000.0                 # terrain lu devant pour choisir une mission de montée ou de descente
STEP_M = 25.0
CLIMB_PCT, DESCENT_PCT = 3.0, -2.0
TERRAIN_MIN_M, TERRAIN_MAX_M = 200.0, 1000.0
CHASE_GAP_M = (20.0, 200.0)     # bot devant, assez près pour être rattrapé en 2 min
CHASE_S = 120.0
CADENCES = (85.0, 90.0, 95.0, 100.0)
SUMMARY_MAX = 40

# Missions : sorte → (fenêtre de temps en s, distance en m ou None). Ordre fixe (tirage reproductible).
KINDS = ("cadence", "spin", "sprint", "recup", "steady", "descent", "climb", "chase")
TERRAIN_KINDS = ("descent", "climb", "chase")


@dataclass(frozen=True)
class FilInput:
    dt: float
    s: float                 # position cumulée du cycliste (m)
    power_w: float
    cadence_rpm: float
    measures_ok: bool = True


@dataclass(frozen=True)
class Rival:
    id: str
    s: float                 # position cumulée (m), même repère que `FilInput.s`


def terrain_ahead(grade_at: Callable[[float], float], s: float) -> tuple[float, float]:
    """Longueurs (m) de montée (≥ 3 %) et de descente (≤ −2 %) qui commencent juste devant `s`, par pas de 25 m,
    sur 1 km au plus ; `grade_at(x)` rend la pente en % dans le sens de marche à la position `x`."""
    def run(ok: Callable[[float], bool]) -> float:
        n = 0
        while n * STEP_M < LOOK_M and ok(grade_at(s + (n + 0.5) * STEP_M)):
            n += 1
        return n * STEP_M
    return run(lambda g: g >= CLIMB_PCT), run(lambda g: g <= DESCENT_PCT)


class Mission:
    """Une mission en cours : un micro-défi (temps, éventuellement borné par une distance), une montée ou une
    chasse. `step` rend True, False ou None (pas encore tranchée)."""

    def __init__(self, n: int, kind: str, s0: float, ftp_w: float, *,
                 cadence: float = 90.0, dist_m: float | None = None, rival: Rival | None = None) -> None:
        self.n, self.kind, self.s0 = n, kind, s0
        self.dist_m = dist_m
        self.rival = rival
        self.ch: Challenge | None = None
        self._w_sum = self._t_sum = 0.0
        self.gap0 = 0.0
        self.gap = 0.0
        self.t = 0.0
        self.target = 0.0
        w5 = lambda frac: round(frac * ftp_w / 5) * 5.0   # noqa: E731
        if kind == "cadence":       # cadence pile sur 500 m
            self.ch = Challenge("cadence", cadence, 180.0, tol=5.0, frac=0.6)
            self.dist_m = 500.0
        elif kind == "spin":
            self.ch = Challenge("spin", 110.0, 30.0)
        elif kind == "sprint":
            self.ch = Challenge("sprint", w5(1.3), 30.0)
        elif kind == "recup":       # récupère sous 55 % de la FTP pendant 1 min
            self.ch = Challenge("cap", w5(0.55), 60.0)
        elif kind == "steady":
            self.ch = Challenge("steady", 0.0, 60.0)
        elif kind == "descent":     # reste sous 50 % de la FTP jusqu'au bas de la descente
            self.ch = Challenge("cap", w5(0.5), 240.0)
        elif kind == "climb":       # au moins 80 % de la FTP en moyenne sur la montée
            self.target = w5(0.8)
        elif kind == "chase":
            assert rival is not None
            self.gap0 = self.gap = rival.s - s0
        else:
            raise ValueError(f"mission inconnue : {kind}")
        if self.ch is not None:
            self.target = self.ch.target
        self.window_s = self.ch.window_s if self.ch is not None else (CHASE_S if kind == "chase" else 300.0)

    def step(self, inp: FilInput, rival_s: float | None) -> bool | None:
        self.t += inp.dt
        done_m = inp.s - self.s0
        if self.ch is not None:
            verdict = self.ch.step(inp.power_w, inp.cadence_rpm, inp.dt)
            self.target = self.ch.target
            if verdict is None and self.dist_m is not None and done_m >= self.dist_m:
                verdict = self.ch.close()
            return verdict
        if self.kind == "climb":
            self._w_sum += inp.power_w * inp.dt
            self._t_sum += inp.dt
            if done_m >= (self.dist_m or 0.0):
                return self._w_sum / self._t_sum >= self.target if self._t_sum else False
            return False if self.t >= self.window_s else None
        # chasse : bot rejoint avant 2 min ; bot disparu (rangé, retiré) = mission ratée
        if rival_s is None:
            return False
        self.gap = rival_s - inp.s
        if self.gap <= 0.0:
            return True
        return False if self.t >= self.window_s else None

    def progress(self, s: float) -> float:
        if self.kind == "climb":
            return min(max((s - self.s0) / (self.dist_m or 1.0), 0.0), 1.0)
        if self.kind == "chase":
            return min(max(1.0 - self.gap / self.gap0, 0.0), 1.0) if self.gap0 > 0 else 0.0
        if self.ch is not None and self.ch.kind in ("cadence",) and self.dist_m:
            return min(max((s - self.s0) / self.dist_m, 0.0), 1.0)
        return self.ch.progress() if self.ch is not None else 0.0

    def frame(self, s: float) -> dict:
        out: dict = {"kind": self.kind, "target": int(round(self.target)),
                     "left_s": int(max(self.window_s - self.t, 0.0) + 0.999),
                     "progress": round(self.progress(s), 2)}
        if self.dist_m is not None:
            out["left_m"] = int(max(self.dist_m - (s - self.s0), 0.0))
        if self.kind == "chase" and self.rival is not None:
            out["rival"] = self.rival.id
            out["gap_m"] = int(max(self.gap, 0.0))
        return out


class FilRouge:
    """Chef du fil rouge : choisit la mission suivante, la fait vivre, tient le compte."""

    def __init__(self, ftp_w: float, seed: int = 0) -> None:
        self.ftp_w = float(ftp_w)
        self.rng = random.Random(seed)
        self.clock = 0.0
        self.next_at = FIRST_S
        self.mission: Mission | None = None
        self.count = 0
        self.ok = 0
        self.done = 0
        self.last: dict | None = None
        self.used: set[str] = set()
        self.last_kind: str | None = None
        self.last_cadence: float | None = None
        self.results: list[dict] = []
        self._journal: list[dict] = []
        self._started_at = 0.0

    # --- choix --------------------------------------------------------------------------------

    def _choose(self, s: float, terrain: Callable[[], tuple[float, float]],
                rivals: Callable[[], Sequence[Rival]]) -> Mission:
        climb_m, descent_m = terrain()
        near = [r for r in rivals() if CHASE_GAP_M[0] <= r.s - s <= CHASE_GAP_M[1]]
        ok = {"descent": descent_m >= TERRAIN_MIN_M, "climb": climb_m >= TERRAIN_MIN_M, "chase": bool(near)}
        eligible = [k for k in KINDS if ok.get(k, True) and k != self.last_kind]
        fresh = [k for k in eligible if k not in self.used]
        if not fresh:   # toutes passées : nouveau tour du sac (jamais la même que la dernière)
            self.used = set()
            fresh = eligible
        chances = [k for k in fresh if k in TERRAIN_KINDS]   # l'occasion du terrain ou d'un bot d'abord
        kind = self.rng.choice(chances or fresh)
        self.used.add(kind)
        self.count += 1
        if kind == "cadence":
            choices = [c for c in CADENCES if c != self.last_cadence]
            self.last_cadence = self.rng.choice(choices)
            return Mission(self.count, kind, s, self.ftp_w, cadence=self.last_cadence)
        if kind in ("descent", "climb"):
            length = descent_m if kind == "descent" else climb_m
            return Mission(self.count, kind, s, self.ftp_w, dist_m=min(length, TERRAIN_MAX_M))
        if kind == "chase":
            rival = min(near, key=lambda r: r.s - s)
            return Mission(self.count, kind, s, self.ftp_w, rival=rival)
        return Mission(self.count, kind, s, self.ftp_w)

    # --- pas ----------------------------------------------------------------------------------

    def step(self, inp: FilInput, terrain: Callable[[], tuple[float, float]],
             rivals: Callable[[], Sequence[Rival]]) -> None:
        """Un pas de séance en roulant (RUNNING, hors ERG) ; rien ne se juge pendant une coupure des mesures."""
        if not inp.measures_ok:
            return
        self.clock += inp.dt
        m = self.mission
        if m is None:
            if self.clock >= self.next_at:
                self.mission = self._choose(inp.s, terrain, rivals)
                self._started_at = self.clock
            return
        rival_s = None
        if m.kind == "chase" and m.rival is not None:
            rival_s = next((r.s for r in rivals() if r.id == m.rival.id), None)
        verdict = m.step(inp, rival_s)
        if verdict is not None:
            self._finish(verdict)

    def _finish(self, verdict: bool | None) -> None:
        m = self.mission
        assert m is not None
        self.mission = None
        self.last_kind = m.kind
        line = {"kind": "fil_rouge", "n": m.n, "mission": m.kind, "target": int(round(m.target)), "ok": verdict}
        self._journal.append(line)
        if verdict is None:   # annulée (ERG) : ne compte pas
            self.next_at = self.clock + REST_S
            return
        self.done += 1
        self.ok += int(verdict)
        self.last = {"n": m.n, "kind": m.kind, "ok": bool(verdict)}
        if len(self.results) < SUMMARY_MAX:
            self.results.append({"kind": m.kind, "ok": bool(verdict)})
        period = self.rng.uniform(*PERIOD_S)
        self.next_at = max(self._started_at + period, self.clock + REST_S)

    def suspend(self) -> None:
        """ERG ou hyperespace : mission en cours annulée sans compter, aucune autre ne part."""
        if self.mission is not None:
            self._finish(None)

    # --- sorties ------------------------------------------------------------------------------

    def frame(self, s: float) -> dict:
        """Objet `fil_rouge` de la trame `state` (révision du lot FIL1)."""
        return {"mission": self.mission.frame(s) if self.mission is not None else None,
                "n": self.mission.n if self.mission is not None else self.count,
                "ok": self.ok, "of": self.done, "last": self.last,
                "next_s": None if self.mission is not None else int(max(self.next_at - self.clock, 0.0) + 0.999)}

    def take_journal(self) -> list[dict]:
        out, self._journal = self._journal, []
        return out

    def summary(self) -> dict:
        """Section `fil_rouge` du bilan : missions réussies sur missions jugées, et leur liste (40 au plus)."""
        return {"ok": self.ok, "of": self.done, "missions": list(self.results)}
