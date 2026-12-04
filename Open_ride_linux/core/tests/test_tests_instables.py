"""Tests instables triés selon l'usage (lot TI2, décision du propriétaire du 4/12).

- liste écrite `engine/tests/tests_instables.toml` : statuts connus, raison et usage, quarantaine avec ticket et date
  limite, jamais échue (une quarantaine qui traîne fait échouer ce test) ;
- tests graphiques : une vérification retirée qui échoue s'imprime `[INSTABLE]`, ne fait pas échouer les tests et
  reste dans le rapport ;
- bout en bout (export FIT) : le FIT s'écrit dans un fil à part après FINISHED (revue S1-02) ; l'essai attend la ligne
  du core qui annonce sa fin au lieu de regarder le fichier tout de suite (échec de main du 4/12 02h21).
"""

import datetime as dt
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "engine" / "tests"


def _load(name):
    if str(TESTS) not in sys.path:
        sys.path.insert(0, str(TESTS))
    spec = importlib.util.spec_from_file_location(name, TESTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_liste_des_tests_instables_valide_et_aucune_quarantaine_echue():
    ti = _load("tests_instables")
    entrees = ti.charger()
    assert entrees, "liste vide : retirer aussi ce test"
    assert ti.erreurs(entrees) == []


def test_quarantaine_sans_ticket_ou_echue_refusee():
    ti = _load("tests_instables")
    sans = ti.Entree("x", "s", "quarantaine", "2026-12-04", "r", "u")
    echue = ti.Entree("y", "s", "quarantaine", "2026-12-04", "r", "u", ticket="#1", date_limite="2026-12-10")
    inconnu = ti.Entree("z", "s", "désactivé", "2026-12-04", "r", "u")
    errs = ti.erreurs({e.id: e for e in (sans, echue, inconnu)}, today=dt.date(2026, 12, 11))
    assert any("ticket et une date limite" in e for e in errs)
    assert any("échue le 2026-12-10" in e for e in errs)
    assert any("statut « désactivé » inconnu" in e for e in errs)
    assert echue.active(dt.date(2026, 12, 10)) and not echue.active(dt.date(2026, 12, 11))


def test_verification_retiree_imprimee_instable_sans_faire_echouer(capsys):
    vc = _load("visual_check")
    ti = sys.modules["tests_instables"]
    rep = vc.Report(instables={ti.visuel("decor_vivant", "véhicule croisé en vue"):
                               ti.Entree("visuel:decor_vivant:véhicule croisé en vue", "engine", "retiré", "2026-12-04",
                                         "intermittent", "décor")})
    assert rep.check("1280x720_low", "decor_vivant", "véhicule croisé en vue", False, "0 au plus") is False
    rep.check("1280x720_low", "decor_vivant", "oiseaux en vue", False, "0 au plus")
    out = capsys.readouterr().out
    assert "[INSTABLE] 1280x720_low · decor_vivant · véhicule croisé en vue : 0 au plus — retiré le 2026-12-04" in out
    assert "[ÉCHEC] 1280x720_low · decor_vivant · oiseaux en vue" in out
    assert [c.name for c in rep.failures()] == ["oiseaux en vue"]
    assert any(n.startswith("[INSTABLE]") for n in rep.notes)


def test_vehicule_croise_retire_dans_la_liste():
    ti = _load("tests_instables")
    e = ti.charger()[ti.visuel("decor_vivant", "véhicule croisé en vue")]
    assert e.statut == "retiré" and "ne protège" in e.usage


def test_bout_en_bout_attend_la_fin_de_l_export_fit():
    src = (TESTS / "e2e_check.py").read_text(encoding="utf-8")
    start = src.index('fit = Path(summary.get("fit_path")')
    block = src[start:src.index('r.check(fit_ok, "fichier FIT"', start)]
    assert "core.wait_for(" in block and "FIT_WAIT_S" in block
    pattern = re.search(r'core\.wait_for\(r"([^"]+)"', block).group(1)
    # Le motif attendu suit le message réel du core (recorder.FitExporter) et son échec (FitJob.run).
    recorder = (ROOT / "core" / "src" / "openride_core" / "recorder.py").read_text(encoding="utf-8")
    assert '"FIT écrit en %.1f s hors de la boucle : %s"' in recorder and '"Export FIT impossible : %s"' in recorder
    assert re.search(pattern, "FIT écrit en 0.1 s hors de la boucle : /tmp/x.fit")
    assert re.search(pattern, "Export FIT impossible : disque plein")


class _Proc:
    def poll(self):
        return None


class _Engine:
    p = _Proc()


class _Report:
    def __init__(self):
        self.infos = []

    def check(self, ok, label, measure):
        self.infos.append((ok, label, measure))


def test_geste_simule_renvoye_jusqu_a_l_accuse_meme_identifiant():
    mb = _load("menu_bench")

    class FakeRun:
        send_gesture = mb.Run.send_gesture

        def __init__(self, acks_after):
            self.engine, self.report, self._test_id, self.sent, self.calls = _Engine(), _Report(), 0, [], 0
            self.acks_after = acks_after

        def slowdown(self):
            return 1.0

        def _send(self, msg):
            self.sent.append(msg)

        def wait_engine(self, pattern, delay, after):
            self.calls += 1
            assert delay == mb.TEST_ACK_S and "recu id=" in pattern
            return (0.0, None) if self.calls >= self.acks_after else None

    run = FakeRun(acks_after=3)   # deux datagrammes perdus pendant un gel, le troisième accusé
    run.send_gesture({"type": "_test", "action": "mouse", "kind": "wheel_down", "item": ""})
    assert len(run.sent) == 3 and {m["test_id"] for m in run.sent} == {1}
    assert run.report.infos and run.report.infos[0][1] == "geste simulé renvoyé"
    run2 = FakeRun(acks_after=1)
    run2._test_id = 1
    run2.send_gesture({"type": "_test", "action": "key", "key": "Plus"})
    assert len(run2.sent) == 1 and run2.sent[0]["test_id"] == 2 and not run2.report.infos
