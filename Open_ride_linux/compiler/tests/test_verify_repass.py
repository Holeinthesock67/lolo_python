"""MR24 : deux passages de la même chaussée ont la même altitude dans le monde fini (`verify.repass_problems`)."""

import numpy as np

from openride_compiler import verify as V

DS = 10.0


def _out_and_back(gap_m: float, lateral_m: float = 5.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """500 m vers l'est, demi-tour, 500 m de retour à `lateral_m` de l'aller, `gap_m` plus haut."""
    out_x = np.arange(0.0, 500.0, DS)
    x = np.concatenate((out_x, out_x[::-1]))
    z = np.concatenate((np.zeros(len(out_x)), np.full(len(out_x), lateral_m)))
    alt = np.concatenate((np.full(len(out_x), 100.0), np.full(len(out_x), 100.0 + gap_m)))
    return x, z, alt


def test_two_passes_of_one_road_at_two_altitudes_are_a_problem():
    """Varèse, 12/12 : retour 4,6 m au-dessus de l'aller, masse noire à l'écran."""
    problems = V.repass_problems(*_out_and_back(4.6), DS)
    assert len(problems) == 1 and "4.6 m" in problems[0] and "repasse" in problems[0]


def test_same_altitude_stacked_roads_and_crossings_are_fine():
    assert V.repass_problems(*_out_and_back(0.4), DS) == []          # même chaussée, même altitude
    assert V.repass_problems(*_out_and_back(15.0), DS) == []         # corniche au-dessus d'une autre route
    s = np.arange(0.0, 400.0, DS)                                      # croisement à angle droit, pont 6 m plus haut
    x = np.concatenate((s - 200.0, np.zeros(len(s))))
    z = np.concatenate((np.zeros(len(s)), s - 200.0))
    alt = np.concatenate((np.full(len(s), 100.0), np.full(len(s), 106.0)))
    assert V.repass_problems(x, z, alt, DS) == []
    line = np.arange(0.0, 2000.0, DS)
    assert V.repass_problems(line, np.zeros(len(line)), line * 0.1, DS) == []   # montée droite à 10 %
