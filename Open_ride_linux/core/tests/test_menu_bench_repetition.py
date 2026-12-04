"""Banc des menus : répétition de l'essai et recettes (4 décembre).

Relevé des oublis du 4/12 : le scénario de répétition `essai_dimanche` attendait un échauffement que le banc coupe
(`depart.echauffement_min` = 0 dans BASE_CONFIG), l'écran de première ouverture de la Collection, un texte de la Ligue
qui dépend du jour, et le monde ouvert retiré ; les tunnels du Cyber-Rogue n'avaient jamais été vus (aucune salle
Diesel tirée) ; la Ligue n'était jouée qu'au Click."""

import importlib.util
import json
import sys
import tomllib
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / "engine" / "tests"
SCEN = TESTS / "menu_scenarios"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, TESTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mb = _load("menu_bench")


def _doc(name):
    return mb.load_scenario(SCEN / f"{name}.json")


class FakeRun:
    on_screen = mb.Run.on_screen

    def __init__(self, screen):
        self.screen = screen
        self.infos = []
        self.report = type("R", (), {"check": lambda _s, ok, label, measure: self.infos.append((ok, label))})()

    def state(self, timeout=10.0):
        return {"screen": self.screen}


def test_si_ecran_joue_ou_saute_l_etape():
    assert FakeRun("collection_first").on_screen("collection_first")
    assert FakeRun("collection").on_screen(["collection_first", "x"]) is False
    run = FakeRun("collection")
    run.on_screen("collection_first")
    assert run.infos and run.infos[0][0] is None and "sautée" in run.infos[0][1]


def test_echauffement_attendu_seulement_s_il_est_regle():
    """Un scénario qui attend l'échauffement remet `depart.echauffement_min` (le banc le coupe par défaut)."""
    assert mb.BASE_CONFIG["depart.echauffement_min"] == 0
    for path in sorted(SCEN.glob("*.json")):
        doc = mb.load_scenario(path)
        if any("echauffement" in str(e.get("motif", "")) for e in doc["etapes"]):
            assert doc.get("config", {}).get("depart.echauffement_min", 0) > 0, path.name


def test_repetition_essai_sans_monde_ouvert_ni_texte_du_jour():
    doc = _doc("essai_dimanche")
    text = json.dumps(doc["etapes"], ensure_ascii=False)
    assert "depart_monde_ouvert" not in text and "open_world" not in text
    assert "Manche 1 faite" not in text                       # dépend du jour de la répétition
    league = next(e for e in doc["etapes"] if e.get("ecran") == "league")
    assert league["elements"] == ["league_run"]
    conditionnelle = [e for e in doc["etapes"] if e.get("si_ecran") == "collection_first"]
    assert conditionnelle and conditionnelle[0]["choisir"] == "open"
    assert any(e.get("choisir") == "alpe-d-huez" for e in doc["etapes"])
    assert "alpe-d-huez" in doc["description"]


def test_repetition_samedi_passe_l_echauffement_par_z():
    etapes = _doc("repetition_samedi")["etapes"]
    i = next(i for i, e in enumerate(etapes) if e.get("motif") == "-> echauffement")
    assert {"appui": "Z_SHORT"} in etapes[i:i + 5]


def test_ligue_sur_les_trois_voies():
    for name in ("ligue_hiver", "ligue_palmares", "parcours_import"):
        assert _doc(name).get("voies", mb.VOIES) == ["click", "clavier", "souris"], name


def test_rogue_tunnels_premiere_salle_diesel():
    """La surcharge posée par le scénario est acceptée par le core et donne une première salle Diesel à tunnels."""
    from openride_core.rogue.balance import DEFAULT_BALANCE, apply_overrides
    from openride_core.physics import PhysicsParams
    from openride_core.rogue.rooms import RoomRider, generate_room
    from openride_core.rogue.scenario import compose_run

    doc = _doc("rogue_tunnels")
    assert doc["recette"] is True
    b = apply_overrides(DEFAULT_BALANCE, tomllib.loads(doc["fichiers"]["OpenRide/rogue_balance.toml"]))
    assert b.calendars[30][0] == 1.0
    for seed in range(1, 20):
        sc = compose_run("endurance", 30, seed, balance=b)
        rooms = [s for s in sc.steps if s.kind == "room"]
        assert rooms[0].archetype == "diesel"
        assert all(d.archetype == "diesel" for s in sc.steps if s.kind == "corridor" for d in s.doors)
    room = generate_room("diesel", "", "endurance", rooms[0].nominal_s,
                         RoomRider(ftp_w=250.0, params=PhysicsParams(mass_kg=84.0, cda_m2=0.32)), 1, b)
    assert any(m.kind == "tunnel" for m in room.markers)


def test_recettes_hors_de_la_liste_par_defaut():
    """`recette` et `reseau` : jouées seulement nommées par --scenario (CI et lundi ne les lancent pas)."""
    known = mb.scenarios()
    defaut = [n for n, p in known.items() if not mb.load_scenario(p).get("reseau") and not mb.load_scenario(p).get("recette")]
    assert "rogue_tunnels" in known and "rogue_tunnels" not in defaut
    assert "essai_dimanche" not in defaut


def test_run_du_jeu_lit_la_surcharge_de_l_equilibrage(tmp_path, monkeypatch):
    """La run du jeu lit `~/OpenRide/rogue_balance.toml` (lot R7), comme rogue_sim : sinon la recette rogue_tunnels
    tombe sur une salle Diesel une fois sur trois seulement (banc du 4/12 : échauffement de 6 min malgré la surcharge)."""
    from openride_core import session
    from openride_core.rogue import balance

    f = tmp_path / "rogue_balance.toml"
    monkeypatch.setattr(balance, "OVERRIDE_PATH", f)
    assert session.rogue_balance() is balance.DEFAULT_BALANCE        # sans fichier : run à l'identique
    f.write_text(_doc("rogue_tunnels")["fichiers"]["OpenRide/rogue_balance.toml"], encoding="utf-8")
    assert session.rogue_balance().reservoirs["endurance"] == ("diesel", "diesel", "diesel")
    f.write_text("cle_inconnue = 1\n", encoding="utf-8")
    assert session.rogue_balance() == balance.DEFAULT_BALANCE      # illisible : table embarquée, la run part
