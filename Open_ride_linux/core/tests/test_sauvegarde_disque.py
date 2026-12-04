"""Grosse sauvegarde sur le disque externe lancée depuis le menu (lot J9-R6) et sauvegardes rapides de
« Réinstaller OpenRide » listées et restaurables comme les copies du profil.

Le vrai programme n'est jamais lancé ici : un faux programme écrit son état dans le fichier ETAT. Tout se passe
dans des dossiers temporaires."""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import jsonschema
import pytest

from openride_core import external_backup as eb
from openride_core import profile_backups as pb
from openride_core import profiles

from test_contract_ipc import make_session, schema
from test_profil_remise_a_zero import player_b
from test_profils_joueurs import base, home  # noqa: F401  (fixture `home`)

T1 = datetime(2026, 11, 8, 13, 5, 0)
FAUX = """import json, os, sys, time
etat = sys.argv[sys.argv.index("--depuis-le-jeu") + 1]
def dire(e, t):
    open(etat + ".tmp", "w").write(json.dumps({"etat": e, "texte": t})); os.replace(etat + ".tmp", etat)
dire("en cours", "Copie des parcours…")
time.sleep(0.3)
dire(%r, %r)
"""


def faux_programme(tmp_path, monkeypatch, fin="fini", texte="Tout est sauvegardé (3 fichiers)."):
    prog = tmp_path / "Reinstaller-OpenRide"
    prog.write_text(FAUX % (fin, texte), encoding="utf-8")
    monkeypatch.setenv("OPENRIDE_REINSTALLER", str(prog))
    monkeypatch.setattr(eb.shutil, "which", lambda name: sys.executable)
    monkeypatch.setattr(eb.config_mod, "OPENRIDE_HOME", tmp_path / "OpenRide")
    return prog


def attendre(job, limite=10.0):
    vus = []
    fin = time.monotonic() + limite
    while not job.finished and time.monotonic() < fin:
        now = job.poll()
        if now:
            vus.append(now)
        time.sleep(0.05)
    return vus


def test_program_found_in_tools_then_in_the_repository(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENRIDE_REINSTALLER", raising=False)
    monkeypatch.setattr(eb.config_mod, "OPENRIDE_HOME", tmp_path / "OpenRide")
    depot = eb.program()
    assert depot is not None and depot.name == eb.PROGRAM and depot.parent.name == "scripts"
    outil = tmp_path / "OpenRide" / "Outils" / eb.PROGRAM
    outil.parent.mkdir(parents=True)
    outil.write_text("#", encoding="utf-8")
    assert eb.program() == outil


def test_job_relays_the_state_in_words_until_the_summary(tmp_path, monkeypatch):
    faux_programme(tmp_path, monkeypatch)
    job = eb.start()
    assert job.last[0] == "running" and "disque externe" in job.last[1]
    vus = attendre(job)
    assert vus[-1] == ("done", "Tout est sauvegardé (3 fichiers).")
    assert job.state_path == tmp_path / "OpenRide" / "Sauvegardes" / eb.STATE_FILE
    job.process.wait(5)


def test_job_that_stops_without_summary_is_a_failure(tmp_path, monkeypatch):
    prog = faux_programme(tmp_path, monkeypatch)
    prog.write_text("import sys; sys.exit(3)\n", encoding="utf-8")
    job = eb.start()
    vus = attendre(job)
    assert vus[-1][0] == "failed" and "Journaux" in vus[-1][1]


def test_menu_command_sends_valid_messages_and_refuses_twice_or_during_a_ride(tmp_path, monkeypatch):
    faux_programme(tmp_path, monkeypatch, fin="echec", texte="Aucun disque externe branché.")
    s, cap = make_session(tmp_path, monkeypatch)
    sch = schema("external_backup")

    async def scenario():
        s._on_command("start_external_backup", {}, 3)
        s._on_command("start_external_backup", {}, 4)   # déjà en cours : refus en mots
        for _ in range(100):
            await asyncio.sleep(0.05)
            if s._external_backup.finished:
                break
        await asyncio.sleep(1.2)

    asyncio.run(scenario())
    msgs = cap.of("external_backup")
    for m in msgs:
        jsonschema.validate(m, sch)
    assert msgs[0]["request_cmd_id"] == 3 and msgs[0]["state"] == "running"
    assert any(m["request_cmd_id"] == 4 and m["state"] == "failed" and "déjà en cours" in m["text"] for m in msgs)
    assert msgs[-1]["state"] == "failed" and msgs[-1]["text"] == "Aucun disque externe branché."
    s._external_backup.process.wait(5)
    s._on_command("select_route", {}, 7)
    s._on_command("start", {}, 8)
    s.state.session_state = "RUNNING"
    s._on_command("start_external_backup", {}, 9)
    assert cap.of("external_backup")[-1]["request_cmd_id"] == 9
    assert "Pas pendant une séance" in cap.of("external_backup")[-1]["text"]


def test_missing_program_is_said_in_words(tmp_path, monkeypatch):
    monkeypatch.setattr(eb, "program", lambda: None)
    s, cap = make_session(tmp_path, monkeypatch)
    s._on_command("start_external_backup", {}, 5)
    [m] = cap.of("external_backup")
    jsonschema.validate(m, schema("external_backup"))
    assert m["state"] == "failed" and "introuvable" in m["text"]


def rapide(home, ctx, stamp, raison, elo):
    """Sauvegarde rapide comme celle de Réinstaller OpenRide : Sauvegardes/rapides/<stamp>_<raison>/Profils/<id>/."""
    d = home / "Sauvegardes" / pb.QUICK_DIRNAME / f"{stamp}_{raison}"
    shutil.copytree(ctx.root, d / profiles.PROFILES_DIRNAME / str(ctx.id))
    (d / profiles.PROFILES_DIRNAME / str(ctx.id) / "elo.json").write_text(elo, encoding="utf-8")
    return d


def test_quick_backups_are_listed_and_restored_like_profile_copies(home):
    ctx = player_b(home)
    pb.create(ctx, "semaine", base(home), now=T1)
    rapide(home, ctx, "20261109-080000", "lancement", '{"rating": 1111}')
    rapide(home, ctx, "20261107-080000", "mise-a-jour", '{"rating": 2222}')
    rows = pb.entries(ctx, base(home))
    assert [r["id"] for r in rows] == ["20261109-080000_rapide-lancement", "20261108-130500_semaine",
                                       "20261107-080000_rapide-mise-a-jour"]
    assert rows[0] == {"id": "20261109-080000_rapide-lancement", "reason": "rapide", "date": "2026-11-09",
                       "time": "08:00", "sessions": rows[0]["sessions"]}
    msg = {"type": "profile_backups", "v": 1, "request_cmd_id": 1, "profile": "cycliste-b", "items": rows}
    jsonschema.validate(msg, schema("profile_backups"))
    saved = pb.restore(ctx, "20261107-080000_rapide-mise-a-jour", base(home), now=T1 + timedelta(days=2))
    assert json.loads((ctx.root / "elo.json").read_text(encoding="utf-8")) == {"rating": 2222}
    assert saved.name.endswith("_restauration")
    src = home / "Sauvegardes" / pb.QUICK_DIRNAME / "20261107-080000_mise-a-jour"
    assert (src / profiles.PROFILES_DIRNAME / "cycliste-b" / "elo.json").read_text() == '{"rating": 2222}'


def test_only_the_five_latest_quick_backups_of_this_profile_are_listed(home):
    ctx = player_b(home)
    for i in range(7):
        rapide(home, ctx, f"2026110{i + 1}-080000", "lancement", "{}")
    other = home / "Sauvegardes" / pb.QUICK_DIRNAME / "20261109-090000_lancement" / profiles.PROFILES_DIRNAME / "x"
    other.mkdir(parents=True)
    ids = [r["id"] for r in pb.entries(ctx, base(home))]
    assert len(ids) == pb.QUICK_SHOWN and ids[0] == "20261107-080000_rapide-lancement"
    for bad in ("20261109-090000_rapide-lancement", "20261101-080000_rapide-../x", "rapide-lancement"):
        with pytest.raises(pb.BackupError, match="introuvable"):
            pb.restore(ctx, bad, base(home))
