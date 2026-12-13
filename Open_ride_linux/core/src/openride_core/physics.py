"""Physique 1D sur rail (SRS §5).

La vitesse est déduite de l'énergie cinétique :
    d/dt (1/2 m v²) = η P − F_res(v) · v
    F_res(v) = 1/2 ρ CdA (1 − α) (v + v_w)|v + v_w| + m g (sin θ + Crr cos θ)

Ce module est pur (aucune E/S) : il est piloté à 50 Hz par la boucle du core.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

G = 9.80665
RHO0 = 1.225          # kg/m³ au niveau de la mer
H_SCALE_M = 8400.0    # hauteur d'échelle de l'atmosphère
V_FLOOR = 0.5         # m/s, vitesse plancher d'amorçage
V_MAX = 80.0          # m/s, plafond anti-aberration
DT_DEFAULT = 0.02     # 50 Hz


@dataclass
class PhysicsParams:
    mass_kg: float = 84.0
    cda_m2: float = 0.32
    crr: float = 0.004
    efficiency: float = 0.97
    wind_mps: float = 0.0   # vent de face positif

    @classmethod
    def from_config(cls, cfg) -> "PhysicsParams":
        return cls(
            mass_kg=cfg.total_mass_kg,
            cda_m2=cfg.bike.cda_m2,
            crr=cfg.bike.crr,
            efficiency=cfg.bike.drivetrain_efficiency,
        )


WHEEL_CIRCUMFERENCE_M = 2.105   # circonférence par défaut d'une roue de 700 × 28c


def gear_speed_mps(cadence_rpm: float, chainring: float, sprocket: float,
                   wheel_m: float = WHEEL_CIRCUMFERENCE_M) -> float:
    """Vitesse (m/s) au braquet réel plateau × pignon (dents) : celle du volant d'un trainer à
    entraînement direct, qui tourne avec les pédales."""
    return cadence_rpm / 60.0 * chainring / sprocket * wheel_m


def gear_cadence_rpm(speed_mps: float, chainring: float, sprocket: float,
                     wheel_m: float = WHEEL_CIRCUMFERENCE_M) -> float:
    """Cadence (rpm) qui donne `speed_mps` au braquet réel : réciproque de `gear_speed_mps`."""
    return speed_mps * 60.0 * sprocket / (chainring * wheel_m)


def air_density(alt_m: float) -> float:
    return RHO0 * math.exp(-alt_m / H_SCALE_M)


def resistive_force(v: float, grade_pct: float, alt_m: float, p: PhysicsParams,
                    alpha_draft: float = 0.0) -> float:
    """Somme des forces résistantes en newtons (négative si la gravité entraîne le vélo)."""
    theta = math.atan(grade_pct / 100.0)
    va = v + p.wind_mps
    aero = 0.5 * air_density(alt_m) * p.cda_m2 * (1.0 - alpha_draft) * va * abs(va)
    gravity_rolling = p.mass_kg * G * (math.sin(theta) + p.crr * math.cos(theta))
    return aero + gravity_rolling


def draft_saving_w(v: float, alt_m: float, p: PhysicsParams, alpha_draft: float, grade_pct: float = 0.0) -> float:
    """Puissance économisée à l'abri (lot AS5), en watts aux pédales : ce qu'il faudrait pédaler de plus pour
    tenir la vitesse `v` sans abri, au vent de face `p.wind_mps` et à la pente `grade_pct` du moment.

    Aéro économisée `½ ρ CdA α va² v`, bornée par la puissance qu'il faudrait sans abri (jamais plus de watts
    économisés que de watts nécessaires : en descente, la gravité fait le reste, audit du 12 décembre), puis
    divisée par le rendement de transmission (watts aux pédales, comme le capteur). 0 quand l'air pousse (vent
    de dos plus rapide que le vélo) ou quand rien n'est à pédaler."""
    va = v + p.wind_mps
    if va <= 0.0 or v <= 0.0 or alpha_draft <= 0.0:
        return 0.0
    aero_w = 0.5 * air_density(alt_m) * p.cda_m2 * alpha_draft * va * va * v
    needed_w = max(resistive_force(v, grade_pct, alt_m, p) * v, 0.0)   # à la roue, sans abri
    return min(aero_w, needed_w) / p.efficiency


class RiderPhysics:
    """État du coureur sur la route : position `s` (m), vitesse `v` (m/s), sens `direction` et distance
    parcourue `distance` (m).

    `direction` vaut 1 dans le sens du parcours, -1 à rebours après un demi-tour (lot N17) : `s` décroît
    alors, et `distance` croît toujours (distance du journal et du FIT). Sans demi-tour, `distance` = `s`."""

    def __init__(self, params: PhysicsParams, s: float = 0.0, v: float = 0.0) -> None:
        self.p = params
        self.s = s
        self.v = v
        self.direction = 1
        self.distance = s

    def place(self, s: float, distance: float | None = None, direction: int = 1) -> None:
        """Pose le coureur à l'arrêt en `s` (parcours chargé, reprise d'une séance) ; `distance` vaut `s` par
        défaut."""
        self.s, self.v = s, 0.0
        self.distance = s if distance is None else distance
        self.direction = -1 if direction < 0 else 1

    def u_turn(self, keep_speed: bool = False) -> None:
        """Demi-tour sur place (lot N17) : même position, même distance, sens inversé ; vitesse remise à 0
        depuis l'écran de pause, gardée en roulant (Y maintenu, `keep_speed`)."""
        self.direction = -self.direction
        if not keep_speed:
            self.v = 0.0

    def step(self, power_w: float, grade_pct: float, alt_m: float = 0.0,
             dt: float = DT_DEFAULT, alpha_draft: float = 0.0) -> float:
        """Avance d'un pas `dt` et renvoie la nouvelle vitesse."""
        m = self.p.mass_kg
        power_w = max(power_w, 0.0)

        # Amorçage : sans cela, à v = 0 le terme F·v est nul et le vélo ne repartirait jamais.
        if self.v < V_FLOOR:
            gravity_drives = resistive_force(0.0, grade_pct, alt_m, self.p, alpha_draft) < 0.0
            if power_w > 0.0 or gravity_drives:
                self.v = V_FLOOR

        energy = 0.5 * m * self.v * self.v
        f_res = resistive_force(self.v, grade_pct, alt_m, self.p, alpha_draft)
        energy += (self.p.efficiency * power_w - f_res * self.v) * dt
        # Jamais de recul : énergie bornée à 0 (montée à 0 W -> arrêt).
        self.v = min(math.sqrt(max(energy, 0.0) * 2.0 / m), V_MAX)
        self.s += self.direction * self.v * dt
        self.distance += self.v * dt
        return self.v


EQUILIBRIUM_STEPS = 24   # dichotomie courte : 80 m/s / 2^24, bien sous le mm/s


def equilibrium_speed(power_w: float, grade_pct: float, params: PhysicsParams, alt_m: float = 0.0) -> float:
    """Vitesse d'équilibre à `power_w`, en 24 pas (appelée à chaque pas pour chaque coureur du Grand Prix,
    lot GP2) ; 0 sans puissance sur le plat ou en montée."""
    if power_w <= 0.0 and grade_pct >= 0.0:
        return 0.0
    lo, hi = 0.0, V_MAX
    target = params.efficiency * max(power_w, 0.0)
    # Lot PF2 : les termes de `resistive_force` qui ne dépendent pas de la vitesse sont calculés une fois, dans le
    # même ordre d'opérations (mêmes flottants au bit près) ; 24 × 12 appels par pas en moins au Grand Prix.
    theta = math.atan(grade_pct / 100.0)
    k_aero = 0.5 * air_density(alt_m) * params.cda_m2 * (1.0 - 0.0)
    gravity_rolling = params.mass_kg * G * (math.sin(theta) + params.crr * math.cos(theta))
    wind = params.wind_mps
    for _ in range(EQUILIBRIUM_STEPS):
        mid = 0.5 * (lo + hi)
        va = mid + wind
        if (k_aero * va * abs(va) + gravity_rolling) * mid < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def steady_speed(power_w: float, grade_pct: float, params: PhysicsParams,
                 alt_m: float = 0.0) -> float:
    """Vitesse d'équilibre η P = F_res(v) v, par dichotomie (outil de test et de calibrage)."""
    lo, hi = 0.0, V_MAX
    target = params.efficiency * power_w
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if resistive_force(mid, grade_pct, alt_m, params) * mid < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
