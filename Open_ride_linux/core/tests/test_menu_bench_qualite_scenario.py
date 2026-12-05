"""Banc des menus : un scénario qui écrit `render.quality` dans son en-tête la garde malgré `--qualite` (lot BD1).

Bancs menus-medium rCM1 (#1301, 5/12) et rMENUS1224 (30/11) : le scénario `qualite` (high dans son en-tête) recevait
la qualité medium imposée par `--qualite medium` et échouait trois fois. L'attente du décor du départ, l'autre cause
de ces bancs, est traitée par la PR #1319 (`DECOR_DEPART_S`)."""

import json
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"


def test_en_tete_du_scenario_passe_apres_qualite_imposee():
    src = (TESTS / "menu_bench.py").read_text(encoding="utf-8")
    assert '**imposed, **doc.get("config", {})}' in src


def test_seul_qualite_ecrit_la_qualite_dans_son_en_tete():
    heads = {p.stem: json.loads(p.read_text(encoding="utf-8")).get("config", {})
             for p in (TESTS / "menu_scenarios").glob("*.json")}
    assert [n for n, c in heads.items() if "render.quality" in c] == ["qualite"]
    assert heads["qualite"]["render.quality"] == "high"
