"""Pic mémoire de fin de séance (29/11) : FIT d'une séance qui a son journal jamais décodé, un seul calcul des
séances à la fois, mémoire rendue après un calcul (`power_curve.session_entries`)."""

from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from openride_core.tools import power_curve as pc

from test_power_curve import LIVE, NOW, write_journal

DAY = 86400.0


def fit_name(start_ts: float, route: str = "village") -> str:
    return f"{datetime.fromtimestamp(start_ts).strftime('%Y-%m-%d_%H-%M')}_{route}.fit"


def fake_fit(folder: Path, name: str) -> Path:
    """FIT illisible : s'il était décodé, son entrée serait en erreur."""
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    p.write_bytes(b"pas un vrai FIT")
    return p


def counting(monkeypatch) -> list[str]:
    seen: list[str] = []
    real = pc._compute_entry

    def spy(path, st):
        seen.append(path.name)
        return real(path, st)
    monkeypatch.setattr(pc, "_compute_entry", spy)
    return seen


def test_fit_of_a_journal_is_never_decoded(tmp_path, monkeypatch):
    act = tmp_path / "Activities"
    start = NOW - DAY + 7.0
    write_journal(act / ".journal", "village", start, [(300, 250.0)])
    fit = fake_fit(act, fit_name(start))
    seen = counting(monkeypatch)
    found = dict(pc.session_entries(act, tmp_path / "cache.json"))
    assert seen == ["village.jsonl"]                       # le FIT n'est pas lu
    e = found[fit]
    assert e["twin"] == "village.jsonl" and e["start_ts"] == start and not e.get("error")
    kept = pc.kept_sessions(list(found.items()), LIVE)
    assert [p.name for p, _ in kept] == ["village.jsonl"]   # écarté comme avant : même début que son journal
    # au lancement suivant, tout vient du cache
    seen.clear()
    assert dict(pc.session_entries(act, tmp_path / "cache.json")) == found and seen == []


def test_fit_alone_is_still_read(tmp_path, monkeypatch):
    act = tmp_path / "Activities"
    write_journal(act / ".journal", "village", NOW - DAY, [(300, 250.0)])
    other = fake_fit(act, fit_name(NOW - 3 * DAY))         # autre séance, sans journal
    odd = fake_fit(act, "sortie_garmin.fit")               # nom qui n'est pas celui d'OpenRide
    seen = counting(monkeypatch)
    found = dict(pc.session_entries(act, tmp_path / "cache.json"))
    assert sorted(seen) == sorted(["village.jsonl", other.name, odd.name])
    assert found[other].get("error") and "twin" not in found[other]


def test_fit_is_read_again_when_its_journal_is_gone(tmp_path, monkeypatch):
    act = tmp_path / "Activities"
    start = NOW - DAY
    journal = write_journal(act / ".journal", "village", start, [(300, 250.0)])
    fit = fake_fit(act, fit_name(start))
    pc.session_entries(act, tmp_path / "cache.json")
    journal.unlink()
    seen = counting(monkeypatch)
    found = dict(pc.session_entries(act, tmp_path / "cache.json"))
    assert seen == [fit.name] and "twin" not in found[fit]


def test_one_computation_at_a_time(tmp_path, monkeypatch):
    act = tmp_path / "Activities"
    write_journal(act / ".journal", "village", NOW - DAY, [(300, 250.0)])
    real = pc._compute_entry
    seen: list[str] = []
    inside = [0, 0]                                        # en cours, maximum

    def slow(path, st):
        inside[0] += 1
        inside[1] = max(inside)
        time.sleep(0.2)
        seen.append(path.name)
        inside[0] -= 1
        return real(path, st)
    monkeypatch.setattr(pc, "_compute_entry", slow)
    results: list = []
    threads = [threading.Thread(target=lambda: results.append(pc.session_entries(act, tmp_path / "cache.json")))
               for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert seen == ["village.jsonl"] and inside[1] == 1   # le second lit le cache écrit par le premier
    assert results[0] == results[1]


def test_memory_is_given_back_after_a_computation(tmp_path, monkeypatch):
    from openride_core import recorder

    calls: list[int] = []
    monkeypatch.setattr(recorder, "release_heap", lambda: calls.append(1))
    act = tmp_path / "Activities"
    write_journal(act / ".journal", "village", NOW - DAY, [(300, 250.0)])
    pc.session_entries(act, tmp_path / "cache.json")
    assert calls == [1]
    pc.session_entries(act, tmp_path / "cache.json")       # tout depuis le cache : rien à rendre
    assert calls == [1]
