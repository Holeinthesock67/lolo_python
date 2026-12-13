"""Aspiration derrière les bots (lot P3, SRS §5, contrat IPC révision 1.3 : `draft`, `draft_bot`).

Module pur (aucune E/S), en une dimension le long de la route, d'après les mesures en soufflerie
et en simulation numérique de Blocken et coll. (2013 à 2018) :
- courbe exponentielle `α = ALPHA_MAX · exp(−(gap − GAP_MIN_M) / DECAY_M)`, coupée à 0 au-delà de
  `GAP_CUTOFF_M` et devant le bot ; il reste un abri résiduel de quelques pour cent jusqu'à 10 m ;
- abri de groupe (lot AS4, remplace l'effet de file de P3) : chaque coureur devant à moins de 15 m et à
  moins de `GROUP_SIDE_M` sur le côté donne un abri `α_i` ; l'abri total vaut `1 − Π(1 − k_i·α_i)`, `k_i`
  = 1 pour la source la plus forte, `K_GROUP` pour les autres, `K_LINE` pour une source cachée derrière
  un coureur plus proche sur sa ligne ; plafonné à `ALPHA_GROUP_CAP` (0,55, décision du propriétaire du
  29 octobre ; jusqu'à 90 % au cœur d'un grand peloton chez Blocken et coll., 2018) ;
- vent de travers (lot AS3, remplace la baisse de P3 de − 50 % à 45°) : la zone abritée de chaque source glisse
  sous le vent de `gap · tan(lacet)` (`crosswind_shift_m`, au plus 1,5 m), `lateral_factor` s'applique autour de
  ce centre décalé ; bien placé en diagonale, on perd encore jusqu'à 20 % à 45° (`crosswind_residual`) ;
- poussée vers l'avant : un bot suivi de près gagne `PUSH_FROM_BEHIND` de résistance en moins ;
- le fantôme n'abrite pas (décision du propriétaire du 25 octobre) : seuls les bots `constant` comptent ;
- lot AS1 : les bots s'abritent aussi, derrière les autres bots et derrière le cycliste (`draft_for`,
  `update_bots`), sur les positions du pas précédent pour que l'ordre des bots ne compte pas ;
- lot AS2 : deux dimensions. Chaque coureur a un écart à l'axe de la route (`Lane.m`, positif à droite) ;
  l'abri est multiplié par `lateral_factor(dx)`, `dx` étant l'écart latéral entre les deux coureurs.
  La courbe en cloche (1 jusqu'à 0,3 m, 0,5 vers 0,6 m, 0 au-delà de 1,0 m) reprend l'ordre de grandeur
  des mesures en soufflerie de coureurs décalés latéralement (Barry et coll., 2015, Sports Engineering ;
  Blocken et coll., 2018, J. Wind Eng. Ind. Aerodyn., peloton) : l'abri tombe de moitié quand la roue
  avant ne recouvre plus qu'à moitié le sillage, et disparaît à un guidon d'écart. Le placement
  automatique (`update_lanes`) range chaque coureur dans la roue du coureur devant et l'en sort pour
  doubler ; deux coureurs qui se chevauchent gardent au moins `SIDE_CLEAR_M` d'écart latéral ;
- lot AS3 : par vent de travers, le placement vise la diagonale sous le vent (`echelon_lane`), bornée à
  la voie de droite ; le meneur d'un groupe passe au bord de la voie côté vent. Derrière un groupe, chacun vise la diagonale de celui qui le précède : l'éventail
  s'arrête au bord de la voie, les suivants roulent en file au bord, exposés (la bordure).

`gap` est l'écart entre la roue arrière du bot et la roue avant du cycliste : la différence de
position `s` moins `BIKE_LENGTH_M`.
"""

from __future__ import annotations

import bisect
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, NamedTuple

from .wind import apparent_yaw_deg

ALPHA_MAX = 0.40          # roue dans la roue
GAP_MIN_M = 0.3
DECAY_M = 4.0
GAP_CUTOFF_M = 15.0
BIKE_LENGTH_M = 1.7       # d'un axe à l'autre plus les demi-roues : écart s entre deux vélos collés
CROSSWIND_FULL_DEG = 45.0     # lacet du vent apparent où la perte résiduelle est entière
CROSSWIND_RESIDUAL_LOSS = 0.2  # lot AS3 : abri perdu à 45° même bien placé en diagonale (tourbillon)
CROSSWIND_SHIFT_MAX_M = 1.5    # lot AS3 : décalage maximal de la zone abritée sous le vent
PUSH_FROM_BEHIND = 0.025  # résistance aérodynamique en moins pour un bot suivi à moins de 1 m
PUSH_GAP_M = 1.0
PUSH_ENABLED = True       # poussée vers l'avant (facultative) : False la coupe
SMOOTH_TAU_S = 1.0        # lissage de l'abri ressenti
SMOOTH_MIN_RATE = 0.1     # vitesse minimale de la fin du lissage (par seconde)
WHEEL_GAP_M = 3.0         # lot AS1 : un bot à profil à moins de 3 m derrière un coureur prend sa roue
RIDER_ID = "rider"
SHELTER_MIN = 0.0275      # « à l'abri » : 5 % du plafond de groupe (0,55), seuil unique du HUD (« Abri 5 % »),
                          # des watts économisés et du temps dans la roue du bilan (audit du 12 décembre)
SAVED_W_MIN_DRAFT = SHELTER_MIN   # lot AS5 : watts économisés (`draft_w`) envoyés à partir de cet abri
SHELTER_MIN_SPEED_MPS = 2.0       # à l'arrêt ou presque (moins de 7,2 km/h), pas de temps « dans la roue »

# Lot AS4 : abri dans un groupe (constantes à recaler sur les mesures publiées)
ALPHA_GROUP_CAP = 0.55    # plafond au cœur d'un groupe (SRS §5)
GROUP_SIDE_M = 1.5        # au-delà de 1,5 m sur le côté, une source ne compte pas
K_GROUP = 0.6             # part de l'abri d'une source après la plus forte, sur une autre ligne
K_LINE = 0.3              # même chose cachée derrière un coureur plus proche : file de P3 à ±0,02 (1,12, 1,18)
CDA_REF_M2 = 0.32         # CdA de référence (PhysicsParams.cda_m2 par défaut)
SIZE_MIN, SIZE_MAX = 0.85, 1.15   # gabarit : abri × (CdA_source / CdA_réf)^0,5, borné

# Lot AS2 : position sur la route, écart à l'axe positif à droite (constantes de voie de road_builder.gd, lot P32)
LATERAL_FULL_M = 0.3      # abri entier jusqu'à 0,3 m d'écart latéral
LATERAL_HALF_M = 0.6      # moitié de l'abri vers 0,6 m
LATERAL_CUTOFF_M = 1.0    # plus d'abri au-delà de 1,0 m
RIDER_LANE_M = 1.2        # place du cycliste sans placement (RoadBuilder.RIDER_LATERAL_M)
BOT_LANE_M = 2.1          # place des bots seuls (RoadBuilder.BOT_LATERAL_M), 0,9 m à droite du cycliste
ECHELON_LEAD_SHIFT_M = 0.3   # lot AS3 : meneur côté vent dès que la zone glisse de 0,3 m à 1 m d'écart (~17°)
LANE_MIN_M = 0.3          # hors dépassement, jamais plus près de l'axe (circulation à droite)
LANE_MAX_M = 2.6          # bord de la voie de droite (chaussée de 6 m, 0,4 m du bord)
LANE_EDGE_M = 0.4         # chemin étroit (option gravel, 7/11) : axe du vélo à 0,4 m au moins du bord sûr
PASS_LANE_MIN_M = -1.5    # dépassement : jamais plus loin dans la voie d'en face
LANE_RATE_MPS = 0.8       # vitesse latérale maximale
LANE_ACCEL_MPS2 = 1.6     # accélération latérale maximale : pas d'à-coup
LANE_TAU_S = 0.6          # approche de la cible
FOLLOW_LOOK_M = 15.0      # placement dans la roue d'un coureur à moins de 15 m devant
FOLLOW_SPEED_TOL_MPS = 0.5   # « même vitesse » : pas plus de 0,5 m/s plus vite que soi
FOLLOW_CLOSE_MPS = 1.5    # lot AS10 : pas de roue prise chez celui qu'on rattrape à plus de 1,5 m/s (5,4 km/h)
PASS_SPEED_MPS = 0.5      # dépassement : plus de 0,5 m/s plus vite...
PASS_GAP_M = 3.0          # ... à moins de 3 m de sa roue
PASS_TOUCH_GAP_M = 0.2    # roue contre roue en se rapprochant, quel que soit l'écart de vitesse : on se décale
PASS_OFFSET_M = 1.0       # on double à 1,0 m à gauche du coureur doublé
SIDE_CLEAR_M = 0.9        # deux coureurs qui se chevauchent : au moins 0,9 m d'écart latéral
SIDE_LOOK_S = 1.0         # on se décale dès qu'on toucherait la roue (devant ou derrière) dans 1 s
START_ROW_M = BIKE_LENGTH_M + 1.0   # grille de départ : un rang de deux bots tous les 2,7 m derrière le cycliste
RIDER_WIDTH_M = 0.6       # largeur d'un coureur (2 × RIDER_HALF_WIDTH_M de traffic_model.gd) : contact en dessous
SIDE_EXTRA_MARGIN = 1.5    # lot AS6 : on commence à doubler un véhicule assez tôt pour avoir fini de se décaler
VEHICLE_REJOIN_M = 2.0     # lot AS6 : on ne se rabat qu'à 2 m de la carrosserie d'un véhicule doublé (contacts
                           # « tracteur / cycliste » du banc circulation_proche du 8 novembre, rabattu au ras du pare-chocs)
# Lot PL1 (peloton) : un coureur plus rapide qu'un autre juste devant dans sa ligne (moins de BLOCK_SIDE_M d'écart
# latéral, roue dans moins de BLOCK_MIN_GAP_M + écart de vitesse × BLOCK_LOOK_S), ou déjà à sa hauteur à moins de
# BLOCK_SIDE_M (coincé dans un paquet), est enfermé (`Lane.blocked`, posé par update_lanes) : un bot lève le pied
# (et freine roue contre roue) le temps que son placement le sorte de la ligne.
BLOCK_SIDE_M = 0.75
PARKED_APART_M = 2.0      # coureur rangé (placement coupé) à 2 m ou plus de côté : hors de notre ligne, ni roue ni
                          # dépassement (sortis rangés en haut du vélodrome, essai du 22 novembre)
BLOCK_MIN_GAP_M = 0.3
BLOCK_LOOK_S = 1.0
BLOCKED_PASS_DV_MPS = -0.2     # enfermé : il double un coureur à peine plus lent que lui (il a levé le pied pour lui)
BLOCK_ESCAPE_GAP_M = 0.1        # en s'écartant, il n'est enfermé qu'à moins de 10 cm de la roue (jamais de contact)
SIDE_GUARD_M = 0.1              # garde en travers (lot PL1) : roues qui se chevauchent, jamais plus près que la
                                # largeur d'un coureur plus 10 cm


@dataclass
class Lane:
    """Écart à l'axe d'un coureur (lot AS2) : position `m`, vitesse latérale `rate`, place `home` sans
    roue à prendre ; `auto` faux : le coureur garde `home` (placement coupé) et les autres l'évitent ;
    `rank` départage deux coureurs à la même place (départ groupé) : le plus grand passe à gauche.
    Lot AS6 : `half_width` et `length` d'un véhicule de la circulation (ceux d'un vélo par défaut) ; on
    le suit dans sa ligne, on le double et on le longe à la même distance de sa carrosserie qu'un vélo.
    `follow` faux (voie tenue, lot GP12 : voie imposée du Grand Prix) : placement automatique sans prendre de roue
    ni d'éventail, la cible reste `home` ; il double, garde son couloir et s'enferme comme les autres."""

    m: float
    home: float
    auto: bool = True
    follow: bool = True
    rank: int = 0
    half_width: float = RIDER_WIDTH_M / 2.0
    length: float = BIKE_LENGTH_M
    rate: float = 0.0
    target: float = 0.0
    passing: bool = False
    blocked: tuple[float, float] | None = None   # lot PL1 : (écart roue à roue, vitesse) du coureur qui l'enferme

    def __post_init__(self) -> None:
        self.target = self.m


class Source(NamedTuple):
    """Le cycliste vu comme une source d'abri pour les bots (lot AS1) ; `lane_m` : son écart à l'axe (AS2)."""

    s: float
    v: float
    id: str = RIDER_ID
    kind: str = "constant"
    lane_m: float | None = None
    cda_m2: float | None = None
    shelters: bool = True        # faux pendant l'Échappée (lot TT4) : les suiveurs ne reçoivent plus son abri


def lane_of(runner: Any) -> float | None:
    """Écart à l'axe d'un coureur (`lane_m` ou `lane.m`) ; None s'il n'en a pas (aligné sur tous)."""
    m = getattr(runner, "lane_m", None)
    if m is None:
        lane = getattr(runner, "lane", None)
        m = lane.m if lane is not None else None
    return m


def lateral_factor(dx_m: float) -> float:
    """Part de l'abri gardée à l'écart latéral `dx_m` (m) entre deux coureurs (lot AS2) : 1 jusqu'à
    `LATERAL_FULL_M`, environ 0,5 à `LATERAL_HALF_M`, 0 à `LATERAL_CUTOFF_M` et au-delà ; décroissante
    et continue (cloche gaussienne recalée pour s'annuler à `LATERAL_CUTOFF_M`)."""
    dx = abs(dx_m)
    if dx <= LATERAL_FULL_M:
        return 1.0
    if dx >= LATERAL_CUTOFF_M:
        return 0.0
    return (math.exp(-_BELL_K * (dx - LATERAL_FULL_M) ** 2) - _BELL_FLOOR) / (1.0 - _BELL_FLOOR)


_BELL_K = math.log(2.0) / (LATERAL_HALF_M - LATERAL_FULL_M) ** 2   # cloche de lateral_factor, calculée une fois
_BELL_FLOOR = math.exp(-_BELL_K * (LATERAL_CUTOFF_M - LATERAL_FULL_M) ** 2)


def size_factor(source: Any) -> float:
    """Gabarit d'une source (lot AS4) : `(CdA / CDA_REF_M2)^0,5` borné à [`SIZE_MIN`, `SIZE_MAX`]. CdA :
    `cda_m2` (le cycliste) ou celui de sa physique sans la poussée du pas précédent (bots) ; 1 sans CdA."""
    cda = getattr(source, "cda_m2", None)
    if cda is None:
        params = getattr(source, "params", None)
        if params is None:
            return 1.0
        cda = params.cda_m2 / (1.0 - getattr(source, "push", 0.0))
    return min(max(math.sqrt(max(cda, 0.0) / CDA_REF_M2), SIZE_MIN), SIZE_MAX)


def _shelters(sources: Iterable[Any]) -> list[tuple[float, Any, float | None, float]]:
    """Sources qui abritent (bots `constant`, cycliste) : (s, objet, écart à l'axe, gabarit)."""
    return [(b.s, b, lane_of(b), size_factor(b)) for b in sources if getattr(b, "kind", "constant") == "constant"]


def draft_coefficient(gap_m: float, cutoff_m: float = GAP_CUTOFF_M) -> float:
    """Abri derrière un seul bot à l'écart `gap_m` (m) ; 0 devant le bot et au-delà de `cutoff_m` (15 m ;
    25 m pendant l'Aspiration +, lot TT3)."""
    if gap_m < 0.0 or gap_m > cutoff_m:
        return 0.0
    return ALPHA_MAX * math.exp(-max(gap_m - GAP_MIN_M, 0.0) / DECAY_M)


def crosswind_shift_m(gap_m: float, rider_v: float, head_mps: float, cross_mps: float) -> float:
    """Décalage latéral (m, positif à droite) du centre de la zone abritée à l'écart `gap_m` (lot AS3).

    La zone glisse sous le vent de `gap · tan(lacet)`, le lacet étant l'angle du vent apparent (P2) :
    `cross_mps` est positif pour un vent venant de droite (vitesse · sin(provenance − cap)), la zone
    glisse alors à gauche. Borné à ± `CROSSWIND_SHIFT_MAX_M` ; 0 sans vent de travers.
    """
    if cross_mps == 0.0 or gap_m <= 0.0:
        return 0.0
    shift = -gap_m * cross_mps / max(rider_v + head_mps, 1e-6)
    return max(-CROSSWIND_SHIFT_MAX_M, min(CROSSWIND_SHIFT_MAX_M, shift))


def crosswind_residual(rider_v: float, head_mps: float, cross_mps: float) -> float:
    """Part de l'abri gardée par un coureur bien placé en diagonale (lot AS3) : 1 sans vent de travers,
    1 − `CROSSWIND_RESIDUAL_LOSS` (0,8) à 45° de lacet et au-delà."""
    if cross_mps == 0.0:
        return 1.0
    yaw = apparent_yaw_deg(rider_v, head_mps, cross_mps)
    return 1.0 - CROSSWIND_RESIDUAL_LOSS * min(yaw / CROSSWIND_FULL_DEG, 1.0)


def echelon_lane(wheel_lane_m: float, gap_m: float, rider_v: float, head_mps: float, cross_mps: float) -> float:
    """Écart à l'axe visé derrière la roue à `wheel_lane_m` (lot AS3) : la diagonale sous le vent, bornée
    à la voie de droite. Au bord, le coureur reste au bord et reçoit l'abri de sa position réelle : c'est
    la bordure. Sans vent de travers : la ligne de la roue (AS2)."""
    target = wheel_lane_m + crosswind_shift_m(gap_m, rider_v, head_mps, cross_mps)
    return max(LANE_MIN_M, min(LANE_MAX_M, target))


def ahead_distance(rider_s: float, bot_s: float, length_m: float | None, is_loop: bool) -> float:
    """Distance du bot devant le cycliste le long de la route (négative derrière) ; boucle comprise."""
    d = bot_s - rider_s
    if is_loop and length_m:
        d %= length_m
        if d > length_m / 2.0:
            d -= length_m
    return d


_GROUP_REACH_M = GAP_CUTOFF_M + BIKE_LENGTH_M + 1.0   # au-delà, draft_coefficient vaut 0


def _source_alpha(d: float, lane_m: float | None, b_lane: float | None, size: float, shift_m: float = 0.0,
                  cutoff_m: float = GAP_CUTOFF_M) -> float:
    """Abri `α_i` d'une source à `d` m devant (lot AS4) : courbe de P3 × `lateral_factor` × gabarit ; 0 au-delà
    de `GROUP_SIDE_M` sur le côté. L'écart est pris au centre de la zone abritée, décalé de `shift_m` sous le
    vent de travers (lot AS3). Roues qui se chevauchent (côte à côte) : rien, comme P3 (cahier AS4, § 9)."""
    if lane_m is None or b_lane is None:   # écart inconnu : on est dans la roue de la source (lot AS3)
        return draft_coefficient(d - BIKE_LENGTH_M, cutoff_m) * lateral_factor(shift_m) * size
    dx = abs(lane_m - b_lane - shift_m)
    if dx > GROUP_SIDE_M:
        return 0.0
    return draft_coefficient(d - BIKE_LENGTH_M, cutoff_m) * lateral_factor(dx) * size


def _combine(found: list[tuple[float, float, float | None, str]]) -> tuple[float, str | None]:
    """Abri de groupe (lot AS4) des sources `found` (α_i, distance devant, écart à l'axe, id), avant vent de
    travers, et `id` de la plus forte : `1 − Π(1 − k_i·α_i)` plafonné à `ALPHA_GROUP_CAP`."""
    if not found:
        return 0.0, None
    top = max(found, key=lambda f: (f[0], -f[1]))
    keep = 1.0 - top[0]
    for f in found:
        if f is top:
            continue
        hidden = 0.0   # caché derrière un coureur plus proche sur sa ligne : K_LINE au lieu de K_GROUP
        for g in found:
            if g[1] < f[1]:
                hidden = max(hidden, 1.0 if g[2] is None or f[2] is None else lateral_factor(f[2] - g[2]))
                if hidden >= 1.0:
                    break
        keep *= 1.0 - (K_GROUP - (K_GROUP - K_LINE) * hidden) * f[0]
    return min(1.0 - keep, ALPHA_GROUP_CAP), top[3]


def _group_draft(rider_s: float, lane_m: float | None, shelters: list[tuple[float, Any, float | None, float]],
                 length_m: float | None, is_loop: bool, skip: Any = None, rider_v: float = 0.0,
                 head_mps: float = 0.0, cross_mps: float = 0.0,
                 cutoff_m: float = GAP_CUTOFF_M) -> tuple[float, str | None]:
    """Abri de groupe (lot AS4) avant la perte résiduelle du vent de travers, et `id` de la source la plus
    forte ; zone abritée de chaque source décalée sous le vent (lot AS3)."""
    found = []
    reach = _GROUP_REACH_M + max(cutoff_m - GAP_CUTOFF_M, 0.0)
    for s, b, b_lane, size in shelters:
        if b is skip or not getattr(b, "shelters", True):   # Échappée (TT4), Furtif du Grand Prix (GP4)
            continue
        d = ahead_distance(rider_s, s, length_m, is_loop)
        if 0.0 < d <= reach:
            shift = crosswind_shift_m(d - BIKE_LENGTH_M, rider_v, head_mps, cross_mps)
            alpha = _source_alpha(d, lane_m, b_lane, size, shift, cutoff_m)
            if alpha > 0.0:
                found.append((alpha, d, b_lane, b.id))
    return _combine(found)


def draft_for(rider_s: float, sources: Iterable[Any], length_m: float | None = None, is_loop: bool = False,
              rider_v: float = 0.0, head_mps: float = 0.0, cross_mps: float = 0.0, skip: Any = None,
              lane_m: float | None = None, boost: Any = None) -> tuple[float, str | None]:
    """Abri d'un coureur à `rider_s` dans le groupe devant lui et `id` de la source la plus forte. Sert au
    cycliste comme aux bots (lot AS1).

    `sources` : objets avec `s`, `id` et `kind` (bots de N9, `Source` du cycliste) ; seuls les
    `constant` abritent ; `skip` (le coureur lui-même) est ignoré. `lane_m` : écart à l'axe du
    coureur (lot AS2) ; l'abri de chaque source est multiplié par `lateral_factor` de l'écart latéral au
    centre de sa zone abritée, décalé sous le vent de travers (lot AS3).
    Lot AS4 : abri de toutes les sources devant et sur les côtés, combinées (`_group_draft`).
    `boost` (`powerups.DraftBoost`, Aspiration + du lot TT3, cycliste seulement) : portée `reach_m`, abri
    final × `factor` plafonné à `cap`.
    """
    cutoff = max(GAP_CUTOFF_M, boost.reach_m) if boost is not None else GAP_CUTOFF_M
    alpha, best_id = _group_draft(rider_s, lane_m, _shelters(sources), length_m, is_loop, skip,
                                  rider_v, head_mps, cross_mps, cutoff)
    if best_id is None:
        return 0.0, None
    alpha *= crosswind_residual(rider_v, head_mps, cross_mps)
    if boost is not None:
        alpha = min(alpha * boost.factor, boost.cap)
    return alpha, best_id


def best_draft(rider_s: float, bots: Iterable[Any], length_m: float | None = None, is_loop: bool = False,
               rider_v: float = 0.0, head_mps: float = 0.0, cross_mps: float = 0.0, lane_m: float | None = None,
               boost: Any = None) -> tuple[float, str | None]:
    """Abri du cycliste derrière les bots (lot P3) : `draft_for` avec les bots pour sources ; `boost` :
    Aspiration + (lot TT3)."""
    return draft_for(rider_s, bots, length_m, is_loop, rider_v, head_mps, cross_mps, lane_m=lane_m, boost=boost)


def push_bonus(rider_s: float, bot_s: float, length_m: float | None = None, is_loop: bool = False,
               dx_m: float = 0.0) -> float:
    """Résistance aérodynamique en moins pour un bot suivi de près par le cycliste (0 sinon) ; `dx_m` :
    écart latéral entre les deux (lot AS2), la poussée suit `lateral_factor` comme l'abri."""
    d = ahead_distance(rider_s, bot_s, length_m, is_loop) - BIKE_LENGTH_M
    return PUSH_FROM_BEHIND * lateral_factor(dx_m) if 0.0 <= d < PUSH_GAP_M else 0.0


def smooth(current: float, target: float, dt: float, tau_s: float = SMOOTH_TAU_S) -> float:
    """Premier ordre de constante de temps `tau_s` : pas d'à-coup en entrant ou en sortant de la roue.

    La fin de l'approche se fait à `SMOOTH_MIN_RATE` au moins, pour atteindre vraiment la cible
    (0,40 vers 0 en 2,4 s) au lieu de s'en approcher sans fin.
    """
    diff = target - current
    step = max(abs(diff) * (1.0 - math.exp(-dt / tau_s)), SMOOTH_MIN_RATE * dt)
    return target if step >= abs(diff) else current + math.copysign(step, diff)


def update_bots(bots: list[Any], rider: Source | None, dt: float, length_m: float | None = None,
                is_loop: bool = False, cross_of: Callable[[Any], float] | None = None) -> None:
    """Abri lissé (`draft`), roue suivie (`wheel` : écart et vitesse) et poussée (`push`) de chaque bot
    `constant` (lot AS1). Sources : les autres bots `constant` et le cycliste ; le fantôme n'en est pas.

    Tout se calcule sur les positions du pas précédent avant que quiconque n'avance : le résultat ne
    dépend pas de l'ordre des bots. `cross_of(bot)` : vent de travers au bot (m/s), 0 sans.
    """
    sources: list[Any] = [b for b in bots if getattr(b, "kind", "constant") == "constant"]
    if rider is not None:
        sources.append(rider)
    shelters = _shelters(sources)   # positions, voies et gabarits lus une fois par pas (lot AS4)
    for b in sources:
        if b is rider:
            continue
        params = getattr(b, "params", None)
        head = params.wind_mps if params is not None else 0.0
        cross = cross_of(b) if cross_of else 0.0
        me, b_s = lane_of(b), b.s
        found = []
        wheel: tuple[float, Any] | None = None
        push = 0.0
        for s, f, f_lane, size in shelters:   # une distance par paire : abri, roue suivie et poussée (lot AS4)
            if f is b:
                continue
            d = s - b_s
            if is_loop and length_m:
                d %= length_m
                if d > length_m / 2.0:
                    d -= length_m
            if d > 0.0:
                if d <= _GROUP_REACH_M and getattr(f, "shelters", True):   # Échappée (TT4) : abri annulé
                    shift = crosswind_shift_m(d - BIKE_LENGTH_M, b.v, head, cross)   # lot AS3
                    alpha = _source_alpha(d, me, f_lane, size, shift)
                    if alpha > 0.0:
                        found.append((alpha, d, f_lane, f.id))
                    if d <= BIKE_LENGTH_M + WHEEL_GAP_M and (wheel is None or d < wheel[0]):
                        wheel = (d, f)
            elif PUSH_ENABLED and 0.0 <= -d - BIKE_LENGTH_M < PUSH_GAP_M:
                dx = 0.0 if me is None or f_lane is None else f_lane - me
                push = max(push, PUSH_FROM_BEHIND * lateral_factor(dx))
        target, src = _combine(found)
        if src is not None:
            target *= crosswind_residual(b.v, head, cross)
        b.draft = smooth(getattr(b, "draft", 0.0), target, dt)
        b.wheel = None if wheel is None else (wheel[0] - BIKE_LENGTH_M, wheel[1].v)
        b.push = push


def _wider(lane: Lane) -> float:
    """Demi-largeur en plus de celle d'un vélo (lot AS6 : véhicule de la circulation)."""
    return lane.half_width - RIDER_WIDTH_M / 2.0


def _side_reach(lane: Lane, other: Lane) -> float:
    """Distance centre à centre en dessous de laquelle deux coureurs sont côte à côte (lot AS6) : leurs demi-longueurs,
    plus `VEHICLE_REJOIN_M` si l'un est un véhicule de la circulation."""
    extra = VEHICLE_REJOIN_M if _wider(lane) > 0.0 or _wider(other) > 0.0 else 0.0
    return 0.5 * (lane.length + other.length) + extra


def _side_time(lane: Lane, other: Lane) -> float:
    """Temps en plus pour se décaler de la largeur en plus d'un véhicule (lot AS6), marge d'accélération
    comprise ; 0 entre deux vélos."""
    extra = _wider(lane) + _wider(other)
    return 0.0 if extra <= 0.0 else SIDE_EXTRA_MARGIN * (PASS_OFFSET_M + extra) / LANE_RATE_MPS


PASS_SAFETY_S = 1.0       # lot AS11 : on sort doubler une seconde de rapprochement avant d'avoir besoin de la place
PASS_MARGIN_M = 0.3       # lot AS11 : marge en long d'un rabattement (`road_space.MARGIN_LEN_M`)


def pass_window(len_a: float, len_b: float, closing_mps: float, lateral_m: float, lateral_mps: float,
                margin_m: float = PASS_MARGIN_M) -> tuple[float, float]:
    """Règle commune de dépassement (lot AS11, demande du propriétaire du 17 novembre : « rabattre plus tôt ») :
    fenêtre (début, fin) de l'écart du centre de celui qui double au centre de celui qu'il double (négatif :
    derrière) où il roule hors de sa ligne. Il sort quand il lui faut encore le temps de se décaler de `lateral_m`
    à `lateral_mps`, plus `PASS_SAFETY_S`, avant de toucher ; il se rabat dès que, rabattu à cette vitesse de
    rapprochement, il ne touchera plus (gabarits `len_a` et `len_b` et `margin_m`). Mêmes valeurs pour les
    véhicules et les cyclistes du décor, au lieu d'une zone fixe propre à chacun (−60 à +30 m, 20 m devant)."""
    reach = 0.5 * (len_a + len_b) + margin_m
    t_lat = abs(lateral_m) / max(lateral_mps, 0.1)
    dv = max(closing_mps, 0.5)
    return -(reach + dv * (t_lat + PASS_SAFETY_S)), reach + dv * t_lat


def lane_target(s: float, v: float, lane: Lane, others: Iterable[tuple[float, float, Lane]],
                length_m: float | None = None, is_loop: bool = False, head_mps: float = 0.0,
                cross_mps: float = 0.0) -> tuple[float, bool]:
    """Écart à l'axe visé par un coureur (lot AS2) et vrai s'il double.

    Placement automatique (`lane.auto`) : à moins de `FOLLOW_LOOK_M` derrière un coureur plus lent ou à
    la même vitesse, sa ligne, ou par vent de travers la diagonale sous le vent bornée à la voie (lot AS3,
    `echelon_lane` ; `head_mps`, `cross_mps` : vent au coureur) ; pour doubler (plus de `PASS_SPEED_MPS` plus vite à moins de `PASS_GAP_M`),
    `PASS_OFFSET_M` à gauche du plus à gauche des coureurs rattrapés (jamais entre deux, essai du 2 novembre) ; sinon `lane.home`, ou par vent de travers, s'il mène un coureur à moins
    de `FOLLOW_LOOK_M` derrière lui, le bord de la voie côté vent (lot AS3, décision du propriétaire du
    31 octobre : l'éventail a toute la voie). Puis le couloir : chaque coureur côte à côte (roues
    qui se chevauchent, ou qui se toucheront dans `SIDE_LOOK_S`, devant comme derrière) borne la cible
    à `SIDE_CLEAR_M` de lui, du côté où l'on est déjà ; à écart égal, celui de derrière (à la même place,
    celui de plus grand `rank` ; face à un coureur figé, toujours soi) passe à gauche. Coincé entre deux coureurs trop proches : le milieu du couloir.
    Voie tenue (`lane.follow` faux, lot GP12) : ni roue ni éventail, `home` au lieu de la roue ; dépassement et couloir inchangés.
    `others` : (s, v, Lane) des autres coureurs, positions du pas précédent. Placement coupé : `home`.
    """
    if not lane.auto:
        return lane.home, False
    target, passing = lane.home, False
    # Bornes de la chaussée pour la carrosserie, pas pour l'axe (bloc coureur et voiture d'équipe, lot GP4) : un
    # coureur plus large qu'un vélo (`_wider`) garde ses bords là où ceux d'un vélo peuvent aller
    w = _wider(lane)
    pass_min, lane_min, lane_max = PASS_LANE_MIN_M + w, LANE_MIN_M + w, LANE_MAX_M - w
    left_bound, right_bound = pass_min, lane_max
    lead: tuple[float, float, Lane, float] | None = None
    leads = False
    others = [o for o in others if o[2].auto or abs(o[2].m - lane.m) < PARKED_APART_M]
    for o_s, o_v, o_lane in others:
        d = ahead_distance(s, o_s, length_m, is_loop)
        reach = 0.5 * (lane.length + o_lane.length)  # BIKE_LENGTH_M entre deux vélos
        leads = leads or -reach - FOLLOW_LOOK_M <= d < 0.0
        if 0.0 < d <= reach + FOLLOW_LOOK_M and (lead is None or d - reach < lead[0] - lead[3]):
            lead = (d, o_v, o_lane, reach)
    # Dépassement (essai vélo du 2 novembre : « on dépasse à gauche », jamais entre deux coureurs) : on double
    # à gauche du plus à gauche des coureurs qu'on rattrape, devant ou déjà à notre hauteur.
    # Le décalage commence assez tôt pour avoir le temps de gagner cette ligne (LANE_RATE_MPS).
    pass_left: float | None = None
    # Lot PL1 : enfermé au pas précédent (`lane.blocked`, il a levé le pied), il double sans attendre d'aller plus vite
    pass_dv = BLOCKED_PASS_DV_MPS if lane.blocked is not None else PASS_SPEED_MPS
    if lead is not None and v - lead[1] > pass_dv:
        group: list[tuple[float, float]] = []      # (écart roue à roue, ligne de dépassement) des coureurs rattrapés
        for o_s, o_v, o_lane in others:
            d = ahead_distance(s, o_s, length_m, is_loop)
            reach = 0.5 * (lane.length + o_lane.length)
            if v - o_v > pass_dv and -reach < d <= reach + FOLLOW_LOOK_M:
                group.append((d - reach, o_lane.m - PASS_OFFSET_M - _wider(lane) - _wider(o_lane)))
        dv = v - lead[1]
        side_s = _side_time(lane, lead[2])
        near = [m for gap, m in group if gap < lead[0] - lead[3] + 2.0 * BIKE_LENGTH_M]   # même paquet que la roue
        if near:
            line = min(near)
            need_s = side_s + max(0.0, lane.m - line) / LANE_RATE_MPS
            if lead[0] - lead[3] < PASS_GAP_M + dv * need_s:
                pass_left = line
    for o_s, o_v, o_lane in others:
        d = ahead_distance(s, o_s, length_m, is_loop)
        reach = _side_reach(lane, o_lane)
        gap = abs(d) - reach                         # roue à roue (2 m de plus le long d'un véhicule), devant ou derrière
        closing = (v - o_v) if d > 0.0 else (o_v - v)   # > 0 : on se rapproche
        look_s = SIDE_LOOK_S + _side_time(lane, o_lane)
        # Lot AS10 (banc rAS10 du volcan, « core / cycliste », écarts 2,5 et 1,9) : déjà hors de sa ligne, on regarde en
        # plus le temps de s'en écarter de nouveau (SIDE_CLEAR_M à LANE_RATE_MPS) ; on revenait dans la roue de celui
        # qu'on rattrapait encore (0,45 m/s, dépassement abandonné sous PASS_SPEED_MPS) et l'écart arrivait trop tard
        if abs(lane.m - o_lane.m) > 0.05:
            look_s += SIDE_CLEAR_M / LANE_RATE_MPS
        if not (gap < 0.0 or closing > 0.0 and gap < max(PASS_TOUCH_GAP_M, closing * look_s)):
            continue
        dx = lane.m - o_lane.m
        tie_left = d > 0.0 or (d == 0.0 and lane.rank > o_lane.rank) or not o_lane.auto
        clear = SIDE_CLEAR_M + _wider(lane) + _wider(o_lane)
        # en dépassement, ceux qu'on double sont à notre droite, même si on est encore à leur droite ; sauf celui qui
        # est déjà à notre hauteur (roues qui se chevauchent) à notre gauche : on ne lui passe pas à travers (lot PL1)
        beside_left = gap < 0.0 and dx > 0.05
        doubled = pass_left is not None and pass_left < o_lane.m and v - o_v > pass_dv and not beside_left
        # celui qui nous double (derrière, plus vite, en dépassement) passe à notre gauche : on tient sa ligne
        # au lieu de s'écarter devant lui (bots qui « vibraient » au dépassement, essai du 2 novembre)
        passer = d < 0.0 and o_lane.passing and o_v - v > PASS_SPEED_MPS
        if passer:
            left_bound = max(left_bound, o_lane.m + clear)
        elif doubled or dx < -0.05 or (abs(dx) <= 0.05 and tie_left):
            right_bound = min(right_bound, o_lane.m - clear)   # il est à ma droite
        else:
            left_bound = max(left_bound, o_lane.m + clear)
    if pass_left is not None:
        target, passing = pass_left, True
    elif not lane.follow:
        pass                                         # voie tenue (lot GP12) : sa place, sans roue ni éventail
    elif lead is not None:
        d, o_v, o_lane, reach = lead
        gap = d - reach
        # Lot AS10 (banc du volcan à 55 km/h : « core / cycliste à 0 m », écarts 2,5 et 1,9) : pas dans la roue de celui
        # qu'on rattrape vite (plus de FOLLOW_CLOSE_MPS) ; on serrait vers sa ligne pour s'en écarter au dernier moment
        # (frôlé à 0,55 m de 36 à 52 km/h) ; dans un paquet, rien ne change
        if v - FOLLOW_CLOSE_MPS <= o_v <= v + FOLLOW_SPEED_TOL_MPS:
            target = echelon_lane(o_lane.m, gap, v, head_mps, cross_mps)
    elif leads:
        shift = crosswind_shift_m(1.0, v, head_mps, cross_mps)
        if abs(shift) >= ECHELON_LEAD_SHIFT_M:
            target = LANE_MIN_M if shift > 0.0 else LANE_MAX_M      # la zone glisse à droite : vent de gauche
    if not passing:
        target = max(target, lane_min)
    if left_bound > right_bound:
        target = 0.5 * (left_bound + right_bound)
    else:
        target = min(max(target, left_bound), right_bound)
    passing = passing or target < lane_min
    return min(max(target, pass_min if passing else lane_min), lane_max), passing


def start_grid(bots: Iterable[Any], rider_s: float) -> None:
    """Grille de départ (lot AS2) : les bots `constant` posés à la place du cycliste (bots du menu, recréés
    au départ) se rangent par deux, à `BOT_LANE_M` et `LANE_MIN_M` (0,9 m de chaque côté du cycliste), le
    premier rang à sa hauteur, les suivants `START_ROW_M` derrière (avant la ligne de départ s'il le faut,
    `s` négatif) : personne ne part dans un autre coureur, et aucun bot ne part devant le cycliste."""
    placed = 0
    for b in bots:
        lane = getattr(b, "lane", None)
        if lane is None or getattr(b, "kind", "constant") != "constant" or abs(b.s - rider_s) >= BIKE_LENGTH_M:
            continue
        row, side = divmod(placed, 2)
        lane.m = lane.target = BOT_LANE_M if side == 0 else LANE_MIN_M
        lane.rate = 0.0
        b.physics.s = rider_s - row * START_ROW_M
        placed += 1


def step_lane(lane: Lane, target: float, dt: float) -> None:
    """Avance l'écart à l'axe vers `target` : au plus `LANE_RATE_MPS`, accélération bornée, sans à-coup."""
    want = max(-LANE_RATE_MPS, min(LANE_RATE_MPS, (target - lane.m) / LANE_TAU_S))
    dv = max(-LANE_ACCEL_MPS2 * dt, min(LANE_ACCEL_MPS2 * dt, want - lane.rate))
    lane.rate += dv
    lane.m += lane.rate * dt
    if abs(target - lane.m) < 0.005 and abs(lane.rate) < 0.05:
        lane.m, lane.rate = target, 0.0


def path_bounds(half_m: float) -> tuple[float, float]:
    """Écarts à l'axe permis à un vélo sur une chaussée de demi-largeur sûre `half_m` (correctif du 7/11) :
    ceux de la chaussée de 6 m (PASS_LANE_MIN_M, LANE_MAX_M), resserrés à LANE_EDGE_M des bords d'un chemin."""
    edge = max(half_m - LANE_EDGE_M, 0.0)
    return max(PASS_LANE_MIN_M, -edge), min(LANE_MAX_M, edge)


def update_lanes(runners: list[tuple[float, float, Lane]], dt: float, length_m: float | None = None,
                 is_loop: bool = False, wind_at: Callable[[float], tuple[float, float]] | None = None,
                 half_at: Callable[[float], float] | None = None) -> None:
    """Placement de tous les coureurs (lot AS2) : cibles calculées sur les positions du pas précédent,
    puis chacun avance ; l'ordre de la liste ne compte pas. `runners` : (s, v, Lane) du cycliste et des
    bots `constant` (le fantôme n'en est pas : il passe à travers). `wind_at(s)` : (vent de face, vent de
    travers) en m/s à la position `s` (lot AS3), sans vent si None. `half_at(s)` : demi-largeur sûre de la
    chaussée (option gravel, `surface_physics.rideable_half_m`) : les vélos restent sur le chemin
    (`path_bounds`) ; serrés sur un chemin étroit, ils s'enferment et se suivent en file (`blocked_by`)."""

    def on_path(s: float, lane: Lane, target: float) -> float:
        # Placement automatique seulement : un véhicule de la circulation garde sa voie, un coureur au placement
        # coupé sa place (bot éliminé du Dernier survivant qui se range sur l'accotement, cycliste à 1,2 m)
        if half_at is None or not lane.auto or lane.length != BIKE_LENGTH_M or lane.half_width != RIDER_WIDTH_M / 2.0:
            return target
        lo, hi = path_bounds(half_at(s))
        return min(max(target, lo), hi)

    targets = []
    near = _near_runners(runners, length_m, is_loop)
    for i, (s, v, lane) in enumerate(runners):
        head, cross = wind_at(s) if wind_at else (0.0, 0.0)
        target, passing = lane_target(s, v, lane, near[i], length_m, is_loop, head, cross)
        targets.append((on_path(s, lane, target), passing))
    for i, (s, v, lane) in enumerate(runners):
        others = near[i]
        target = on_path(s, lane, side_guard(s, lane, targets[i][0], others, length_m, is_loop))
        targets[i] = (target, targets[i][1])
        lane.blocked = blocked_by(s, v, lane, target, others, length_m, is_loop)
    for (_, _, lane), (target, passing) in zip(runners, targets):
        lane.target, lane.passing = target, passing
        step_lane(lane, target, dt)


NEAR_MARGIN_M = 1.0   # lot PF2 : marge du tri par distance de `_near_runners`


def _near_runners(runners: list[tuple[float, float, Lane]], length_m: float | None,
                  is_loop: bool) -> list[list[tuple[float, float, Lane]]]:
    """Lot PF2 (audit du 12/12 : pas du core de 3 à 4 ms en course à 11 bots, seuils de la SRS §14.1 dépassés) :
    pour chaque coureur, les seuls autres qui peuvent compter dans son placement à ce pas, dans l'ordre de
    `runners`. Aucune règle de `lane_target`, `side_guard`, `blocked_by` ni `third_abreast` ne regarde un coureur
    plus loin que : les demi-longueurs et `VEHICLE_REJOIN_M`, plus la plus grande de `FOLLOW_LOOK_M` (roue à
    prendre, paquet doublé) et de la distance de rapprochement sur le plus long regard (`SIDE_LOOK_S`, temps de se
    décaler d'un véhicule, `SIDE_CLEAR_M` à `LANE_RATE_MPS` ; `BLOCK_LOOK_S` et `BLOCK_MIN_GAP_M`). Les autres
    sont écartés avant les règles : même résultat, sans regarder 23 coureurs étalés sur le parcours."""
    wmax = max([_wider(lane) for _, _, lane in runners] + [0.0])
    look_s = max(SIDE_LOOK_S + SIDE_EXTRA_MARGIN * (PASS_OFFSET_M + 2.0 * wmax) / LANE_RATE_MPS
                 + SIDE_CLEAR_M / LANE_RATE_MPS, BLOCK_LOOK_S)
    floor_m = max(FOLLOW_LOOK_M, PASS_TOUCH_GAP_M, BLOCK_ESCAPE_GAP_M, SIDE_GUARD_M) + NEAR_MARGIN_M
    extra_m = VEHICLE_REJOIN_M + BLOCK_MIN_GAP_M + NEAR_MARGIN_M
    # Fenêtre large commune (plus grande longueur, plus grand écart de vitesse) cherchée dans les positions triées ;
    # la règle exacte, par paire, ne regarde que ces candidats.
    n = len(runners)
    loop = bool(is_loop and length_m)
    vs = [r[1] for r in runners]
    wide = (max([r[2].length for r in runners] + [0.0])
            + max(floor_m, extra_m + ((max(vs) - min(vs)) if vs else 0.0) * look_s))
    pos = sorted(((r[0] % length_m if loop else r[0]), j) for j, r in enumerate(runners))
    keys = [p for p, _ in pos]
    out: list[list[tuple[float, float, Lane]]] = []
    for i, (s, v, lane) in enumerate(runners):
        if loop and 2.0 * wide >= length_m:
            cand = range(n)
        else:
            c = s % length_m if loop else s
            spans = [(c - wide, c + wide)]
            if loop:
                spans += [(c - wide + length_m, c + wide + length_m), (c - wide - length_m, c + wide - length_m)]
            found = []
            for lo, hi in spans:
                found += [pos[k][1] for k in range(bisect.bisect_left(keys, lo), bisect.bisect_right(keys, hi))]
            cand = sorted(found)
        kept = []
        for j in cand:
            if j == i:
                continue
            r = runners[j]
            d = r[0] - s
            if loop:
                d %= length_m
                if d > length_m / 2.0:
                    d -= length_m
            reach = 0.5 * (lane.length + r[2].length)
            if abs(d) <= reach + max(floor_m, extra_m + abs(v - r[1]) * look_s):
                kept.append(r)
        out.append(kept)
    return out


def side_guard(s: float, lane: Lane, target: float, others: Iterable[tuple[float, float, Lane]],
               length_m: float | None = None, is_loop: bool = False) -> float:
    """Cible bornée pour ne jamais se rabattre sur un coureur à sa hauteur (lot PL1) : un coureur dont les roues
    chevauchent les siennes garde au moins la largeur d'un coureur plus `SIDE_GUARD_M` d'écart latéral, plus la
    distance pour arrêter son glissement vers lui (`LANE_ACCEL_MPS2`), du côté où l'on est déjà ; dans sa roue (sans chevauchement), rien ne change.
    Placement coupé compris (lot DS8) : un bot éliminé du Dernier survivant qui se range au bas-côté (`home`) attend
    que le coureur à sa hauteur l'ait dépassé au lieu de lui couper la route (à 11 adversaires, banc du 6 novembre).
    Coincé entre deux coureurs (garde de gauche au-delà de celle de droite) : le milieu des deux gardes, quel que soit
    l'ordre des coureurs (frottement de deux sprinteurs au banc du 15 novembre, échelle commune du plateau)."""
    left, right = -math.inf, math.inf
    for o_s, _, o_lane in others:
        d = ahead_distance(s, o_s, length_m, is_loop)
        reach = _side_reach(lane, o_lane)
        # Lot DS8 : un bot enfermé roue contre roue en diagonale derrière soi (`blocked`, plus d'une demi-largeur
        # d'écart) compte dès SIDE_GUARD_M avant le chevauchement : on ne glisse plus devant sa roue (contact vu à
        # 11 adversaires avec la tactique Y10). Prendre la roue de celui de devant, ou un coureur en ligne derrière :
        # rien ne change.
        behind_diagonal = (d < 0.0 and o_lane.blocked is not None
                           and abs(o_lane.m - lane.m) >= 0.5 * RIDER_WIDTH_M)
        if abs(d) >= reach + (SIDE_GUARD_M if behind_diagonal else 0.0):
            continue
        clear = RIDER_WIDTH_M + SIDE_GUARD_M + _wider(lane) + _wider(o_lane)
        # à la même place, celui de derrière (ou de plus grand `rank`) garde la gauche, comme dans `lane_target` :
        # sans cela, deux coureurs collés s'écartent du même côté sans fin
        on_left = lane.m < o_lane.m or (lane.m == o_lane.m and (d > 0.0 or (d == 0.0 and lane.rank > o_lane.rank)))
        toward = lane.rate if on_left else -lane.rate   # vitesse latérale vers lui
        clear += max(toward, 0.0) ** 2 / (2.0 * LANE_ACCEL_MPS2)     # et la distance pour s'arrêter en travers
        if on_left:
            right = min(right, o_lane.m - clear)
        else:
            left = max(left, o_lane.m + clear)
    if left > right:
        return 0.5 * (left + right)     # coincé entre deux coureurs à sa hauteur : le milieu, comme `lane_target`
    return min(max(target, left), right)


def blocked_by(s: float, v: float, lane: Lane, target: float, others: Iterable[tuple[float, float, Lane]],
               length_m: float | None = None, is_loop: bool = False) -> tuple[float, float] | None:
    """Coureur qui enferme celui-ci (lot PL1) : (écart roue à roue, vitesse) du plus proche devant dans sa ligne
    (moins de `BLOCK_SIDE_M` d'écart latéral, plus la largeur en plus d'un véhicule), déjà à sa hauteur (roues qui
    se chevauchent) ou qu'il touchera dans `BLOCK_LOOK_S` (plus `BLOCK_MIN_GAP_M`) sans que sa cible `target` le sorte
    de la ligne ; s'il s'en écarte, seulement à moins de `BLOCK_ESCAPE_GAP_M` de sa roue (il double, on ne le
    ralentit pas plus tôt) ; None sinon. Placement coupé : None."""
    if not lane.auto:
        return None
    best: tuple[float, float] | None = None
    for o_s, o_v, o_lane in others:
        d = ahead_distance(s, o_s, length_m, is_loop)
        side = BLOCK_SIDE_M + _wider(lane) + _wider(o_lane)
        dx = abs(o_lane.m - lane.m)
        if d <= 0.0 or dx >= side:
            continue
        gap = d - 0.5 * (lane.length + o_lane.length)
        closing = v - o_v
        if abs(target - o_lane.m) >= side:   # il s'écarte de sa ligne : enfermé seulement roue dans la roue
            if gap >= BLOCK_ESCAPE_GAP_M:
                continue
        elif gap >= 0.0 and (closing <= 0.0 or gap >= BLOCK_MIN_GAP_M + closing * BLOCK_LOOK_S):
            continue
        if best is None or gap < best[0]:
            best = (gap, o_v)
    if best is None:
        best = third_abreast(s, v, lane, target, others, length_m, is_loop)
    return best


ABREAST_ARRIVE_M = 0.3   # lot AS11 : le troisième est celui qui arrive, au moins 0,3 m en retrait des deux


def third_abreast(s: float, v: float, lane: Lane, target: float, others: Iterable[tuple[float, float, Lane]],
                  length_m: float | None = None, is_loop: bool = False) -> tuple[float, float] | None:
    """Lot AS11 (code de la route, décision du propriétaire du 17 novembre : deux de front au plus) : un vélo qui
    arrive à la hauteur de deux autres déjà de front, sans les doubler (par la gauche, ou plus de PASS_SPEED_MPS plus
    vite qu'eux), est le troisième : il est
    enfermé (écart roue à roue au plus en retrait des deux, négatif à leur hauteur ; vitesse du plus lent) et
    rentre dans leur roue. Voie tenue du Grand Prix (`follow` faux : ses trois voies) et véhicules : rien."""
    if not lane.follow or lane.length != BIKE_LENGTH_M or lane.half_width != RIDER_WIDTH_M / 2.0:
        return None
    beside = []
    for o_s, o_v, o_lane in others:
        if o_lane.length != BIKE_LENGTH_M or o_lane.half_width != RIDER_WIDTH_M / 2.0:
            continue
        d = ahead_distance(s, o_s, length_m, is_loop)
        if -BIKE_LENGTH_M < d < BIKE_LENGTH_M:
            beside.append((d, o_s, o_v, o_lane))
    for i, (d1, s1, v1, l1) in enumerate(beside):
        for d2, s2, v2, l2 in beside[i + 1:]:
            if abs(d1 - d2) >= BIKE_LENGTH_M or min(d1, d2) < ABREAST_ARRIVE_M:
                continue      # pas de front entre eux, ou soi déjà à leur hauteur (départ) : ce n'est pas soi qui arrive
            if target < min(l1.m, l2.m) - SIDE_CLEAR_M + 0.05 or v > max(v1, v2) + PASS_SPEED_MPS:
                continue      # il les double (par la gauche, ou plus vite qu'eux) : troisième le temps de doubler
            return min(d1, d2) - BIKE_LENGTH_M, min(v1, v2)
    return None
