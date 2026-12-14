"""Micro-défis communs (module pur) : sortis du mode WTF (lot WTF1, `wtf/events.Micro`) pour servir aussi au
fil rouge de la séance libre (`fil_rouge.py`, lot FIL1).

Un défi juge les mesures d'un pas (puissance, cadence) sur une fenêtre de temps et rend son verdict dès qu'il est
tranché, ou à la fin de la fenêtre. Cinq sortes (`KINDS`) :

- `cadence` : cadence à ± `tol` tr/min de la cible, `frac` du temps de la fenêtre ;
- `sprint` : puissance au-dessus de la cible pendant `hold_s` secondes (cumulées) avant la fin ;
- `cap` : plafond ; raté dès que la puissance a passé la cible plus de `grace_s` secondes ;
- `steady` : puissance fixée pendant les `ref_s` premières secondes, puis tenue à ± 10 %, `frac` du temps restant ;
- `spin` : cadence au-dessus de la cible pendant `hold_s` secondes (cumulées) avant la fin.

Les valeurs par défaut sont celles du mode WTF ; le calcul est le même octet pour octet (filet « à l'identique »).
`close()` clôt un défi borné par une distance (fil rouge) : la part de temps se juge alors sur le temps écoulé.
"""

from __future__ import annotations

KINDS = ("cadence", "sprint", "cap", "steady", "spin")
# Seuils du mode WTF (fenêtre de 30 s) : temps à tenir pour réussir, dépassement toléré du plafond.
DEFAULTS = {"cadence": {"tol": 3.0, "frac": 0.6}, "sprint": {"hold_s": 5.0}, "cap": {"grace_s": 3.0},
            "steady": {"ref_s": 5.0, "frac": 0.7, "band": 0.10}, "spin": {"hold_s": 10.0}}


class Challenge:
    """Un micro-défi en cours. `step` rend True (réussi), False (raté) ou None (pas encore tranché)."""

    def __init__(self, kind: str, target: float, window_s: float = 30.0, **params: float) -> None:
        if kind not in KINDS:
            raise ValueError(f"micro-défi inconnu : {kind}")
        self.kind = kind
        self.target = target
        self.window_s = window_s
        self.round_left = window_s
        self.acc = 0.0          # temps réussi cumulé
        self.over = 0.0         # temps au-dessus du plafond
        self.ref_w: float | None = None
        self._ref_sum = self._ref_t = 0.0
        p = dict(DEFAULTS[kind])
        p.update(params)
        self.tol = p.get("tol", 3.0)
        self.frac = p.get("frac", 0.0)
        self.hold_s = p.get("hold_s", 0.0)
        self.grace_s = p.get("grace_s", 3.0)
        self.ref_s = p.get("ref_s", 5.0)
        self.band = p.get("band", 0.10)
        self.verdict: bool | None = None

    @property
    def elapsed_s(self) -> float:
        return self.window_s - self.round_left

    def _early(self) -> bool | None:
        """Vrai ou faux si le défi est déjà tranché, None s'il faut attendre la fin."""
        if self.kind in ("sprint", "spin") and self.acc >= self.hold_s:
            return True
        if self.kind == "cap" and self.over > self.grace_s:
            return False
        return None

    def _end(self, span: float) -> bool:
        if self.kind == "cadence":
            return self.acc >= self.frac * span
        if self.kind == "cap":
            return self.over <= self.grace_s
        if self.kind == "steady":
            return self.acc >= self.frac * (span - self.ref_s)
        return False   # sprint et spin non atteints

    def step(self, power_w: float, cadence_rpm: float, dt: float) -> bool | None:
        if self.verdict is not None:
            return self.verdict
        k = self.kind
        if k == "cadence" and abs(cadence_rpm - self.target) <= self.tol:
            self.acc += dt
        elif k == "sprint" and power_w >= self.target:
            self.acc += dt
        elif k == "cap" and power_w > self.target:
            self.over += dt
        elif k == "spin" and cadence_rpm >= self.target:
            self.acc += dt
        elif k == "steady":
            if self.window_s - self.round_left < self.ref_s:   # premières secondes : la référence
                self._ref_sum += power_w * dt
                self._ref_t += dt
            else:
                if self.ref_w is None:
                    self.ref_w = self._ref_sum / self._ref_t if self._ref_t else power_w
                    self.target = round(self.ref_w)
                if self.ref_w and abs(power_w - self.ref_w) <= self.band * self.ref_w:
                    self.acc += dt
        self.round_left -= dt
        verdict = self._early()
        if verdict is None and self.round_left <= 1e-9:
            verdict = self._end(self.window_s)
        self.verdict = verdict
        return verdict

    def close(self) -> bool:
        """Fin avant la fenêtre (défi borné par une distance) : verdict sur le temps écoulé."""
        if self.verdict is None:
            self.verdict = self._early()
            if self.verdict is None:
                self.verdict = self._end(self.elapsed_s)
        return self.verdict

    def progress(self) -> float:
        """Avancement de 0 à 1 (barre de la carte) ; plafond : part de la tolérance qui reste."""
        if self.kind == "cap":
            return max(0.0, 1.0 - self.over / self.grace_s)
        need = {"cadence": self.frac * self.window_s, "sprint": self.hold_s, "spin": self.hold_s,
                "steady": self.frac * (self.window_s - self.ref_s)}[self.kind]
        return min(self.acc / need, 1.0) if need > 0 else 1.0
