"""Stabilisation des trois tests instables de la CI (29 novembre).

- tests graphiques, scène `decor_vivant` : « véhicule croisé en vue : 0 au plus » dans quatre runs du 29/11 ; le
  délai de 30 s partait du chargement, sans attendre le décor prêt ni tenir compte du Vulkan logiciel ;
- garde-fou de qualité (`--garde-qualite`, parfois en high) : démarrage et chargement attendus 20 s fixes ;
- banc des menus, « profils (souris) » : écran « Qui roule ? » resté affiché après le choix d'un profil (27/11) ;
  cause non trouvée sans l'archive du banc : l'échec dit désormais ce qui a suivi le choix.
"""

import importlib.util
import re
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, TESTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _source_of(func_name: str) -> str:
    text = (TESTS / "visual_check.py").read_text(encoding="utf-8")
    start = text.index(f"def {func_name}(")
    end = text.index("\ndef ", start + 1)
    return text[start:end]


def test_decor_vivant_attend_le_decor_pret_et_le_rendu_logiciel():
    src = _source_of("_decor_vivant_scene")
    assert "s.slowdown()" in src and "DECOR_WAIT_MAX_FACTOR" in src
    assert 'dec.get("prepared")' in src   # délai compté depuis le décor prêt
    assert not re.search(r"while now\(\) - t0 < DECOR_WAIT_S:", src)


def test_garde_qualite_delais_allonges_sous_vulkan_logiciel():
    src = _source_of("_quality_guard_scenes")
    assert "source=(\\w+)\", 20.0 * s.slowdown())" in src
    assert "ROUTE_TIMEOUT_S * s.slowdown()" in src


class _Proc:
    def __init__(self, lines):
        self.lines = lines

    def matching(self, pattern):
        rx = re.compile(pattern)
        return [(t, m) for t, line in self.lines if (m := rx.search(line))]


class _Run:
    pass


def test_ecran_manque_apres_un_choix_dit_ce_qui_a_suivi():
    mb = _load("menu_bench")
    run = _Run()
    run._chose_t = 10.0
    run.engine = _Proc([(9.0, 'menu_action {"action":"list"}'), (10.5, "Souris : clic sur p:cycliste-b"),
                        (10.6, 'menu_action {"action":"select_profile","id":"cycliste-b"}'),
                        (11.0, "banner text=Erreur du core [busy] : Profils modifiables seulement hors séance")])
    run.core = _Proc([(10.7, "WARNING core: Profils modifiables seulement hors séance")])
    out = mb.after_choose(run)
    assert "select_profile" in out and "clic sur p:cycliste-b" in out and "core : Profils modifiables" in out
    assert '"list"' not in out   # avant le choix : pas repris
    run.engine, run.core = _Proc([]), None
    assert mb.after_choose(run).endswith("aucune action ni erreur notée")
    assert mb.after_choose(_Run()) == ""   # aucun choix encore
