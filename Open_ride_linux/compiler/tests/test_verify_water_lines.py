"""Contrôle du tronçon d'une ligne d'eau quand la route repasse près d'elle-même (Camargue, 10/12)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from openride_compiler import verify as V


def _route(poly: list[tuple[float, float]], ds: float = 10.0) -> dict:
    p = np.array(poly, dtype=float)
    seg = np.hypot(*np.diff(p, axis=0).T)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.arange(0.0, s[-1], ds)
    x, z = np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])
    return {"x": x.tolist(), "z": z.tolist(), "alt_m": [0.0] * len(t), "n": len(t), "ds_m": ds,
            "length_m": float(t[-1])}


def _check(tmp_path: Path, k: int, points: list[list[float]]) -> list[str]:
    # Aller vers l'est sur z = 0, grand détour, puis retour qui s'arrête à 50 m environ
    # au nord du milieu de la ligne.
    route = _route([(0, 0), (1500, 0), (1500, 1000), (600, 1000), (600, 40)])
    (tmp_path / "water").mkdir()
    line = {"id": "w1", "kind": "canal", "width_m": 5.0, "points": points}
    (tmp_path / "water" / f"chunk_{k}.json").write_text(json.dumps({"version": "1.10", "lines": [line], "areas": []}))
    problems: list[str] = []
    V._check_water(tmp_path, {"water": {"present": True}}, route, problems)
    return problems


def test_line_kept_in_the_chunk_of_its_vertices(tmp_path: Path) -> None:
    # Les deux sommets sont à 30 m du premier passage (tronçon 0) ; leur milieu est à 20 m du retour (tronçon 4).
    assert _check(tmp_path, 0, [[400.0, 30.0, 0.0], [800.0, 30.0, 0.0]]) == []


def test_line_in_a_wrong_chunk_is_still_refused(tmp_path: Path) -> None:
    problems = _check(tmp_path, 2, [[400.0, 30.0, 0.0], [800.0, 30.0, 0.0]])
    assert len(problems) == 1 and "tronçon 2 incohérent avec la position (attendu 0)" in problems[0]
