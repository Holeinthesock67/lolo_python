"""Banc des menus, scénario ligue_classique : indépendant du jour du banc (fil du 5 décembre).

Le samedi 5 décembre, le banc choisissait la première date proposée (« classic_day:* ») : un samedi, c'est le jour
même, la classique s'ouvrait aussitôt et l'écran de la ligue écrivait « Classique ouverte » au lieu de
« Classique (1 h 30, points × 1,5) : le … ». Le scénario choisit maintenant la dernière date de la saison
(`"dernier": true`), toujours à venir quel que soit le jour."""

import importlib.util
import sys
from datetime import timedelta
from pathlib import Path

import pytest

from openride_core import league

TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"
MON = league.date(2026, 11, 30)   # lundi : la semaine du 5 décembre


def _load(name):
    spec = importlib.util.spec_from_file_location(name, TESTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mb = _load("menu_bench")


def _state(*ids, off=()):
    return {"items": [{"id": i, "enabled": i not in off} for i in ids]}


def test_pick_item_first_or_last():
    st = _state("league_classic_date", "classic_day:2026-12-05", "classic_day:2026-12-06", "classic_day:2027-01-24",
                "classic_day:none", off=("classic_day:2027-01-24",))
    assert mb.pick_item(st, "classic_day:2*") == "classic_day:2026-12-05"
    assert mb.pick_item(st, "classic_day:2*", last=True) == "classic_day:2026-12-06"   # éléments inactifs ignorés
    assert mb.pick_item(st, "nope:*", last=True) is None


@pytest.mark.parametrize("offset", range(7))
def test_last_classic_day_never_opens_on_bench_day(offset):
    """Du lundi au dimanche : la première date peut être le jour même (samedi, dimanche), la dernière jamais."""
    today = MON + timedelta(days=offset)
    season = league.new_season(today, seed=3)
    days = season.classic_days(today)
    assert (days[0] == today) == (today.weekday() >= 5)   # la cause du banc rouge du samedi
    season.choose_classic(days[-1], today)
    assert days[-1] > today and not season.classic_open(today)
    assert league.classic_status(season, today)["day"] == days[-1].isoformat()


def test_scenario_picks_last_day():
    data = mb.load_scenario(TESTS / "menu_scenarios" / "ligue_classique.json")   # clés connues du banc
    picks = [st for st in data["etapes"] if str(st.get("choisir", "")).startswith("classic_day:*")]
    assert picks and all(st.get("dernier") is True for st in picks)
