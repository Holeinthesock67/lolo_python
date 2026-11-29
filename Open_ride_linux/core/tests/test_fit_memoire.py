"""Export FIT par blocs (lot FM1) : mêmes octets qu'avant, sans garder toute la séance en objets fit-tool.

Séances fictives uniquement (aucun FIT réel)."""

from __future__ import annotations

import math
import tracemalloc

from fit_tool.fit_file_builder import FitFileBuilder
from garmin_fit_sdk import Decoder, Stream

from openride_core import fit_export

T0 = 1_790_000_000.0


def _seance(n: int) -> tuple[list[dict], list[dict], list[float]]:
    recs, d = [], 0.0
    for i in range(n):
        v = 8 + 2 * math.sin(i / 300)
        d += v
        recs.append({
            "ts": T0 + i,
            # Sans position une seconde sur 40 : la définition du relevé change en cours de bloc.
            "lat": None if i % 40 == 7 else 45.0 + i * 1e-5, "lon": 6.0 + i * 1e-5,
            "alt": 500 + 100 * math.sin(i / 900), "distance": d, "speed": v,
            "power": None if i % 97 == 0 else 200 + 50 * math.sin(i / 40),
            "cadence": 85 + 5 * math.sin(i / 13), "hr": 0 if i % 53 == 0 else 140 + int(10 * math.sin(i / 200)),
        })
    events = [{"event": "start", "ts": T0}, {"event": "pause", "ts": T0 + 300},
              {"event": "resume", "ts": T0 + 330}, {"event": "resume_after_crash", "ts": T0 + 400},
              {"event": "stop", "ts": T0 + n - 1}]
    laps = [T0 + k * 120 for k in range(1, n // 120)]
    return recs, events, laps


class _BuilderEnUnBloc:
    """L'ancien chemin : tout dans `FitFileBuilder`, puis `build().to_bytes()`."""

    def __init__(self) -> None:
        self._b = FitFileBuilder(auto_define=True, min_string_size=50)

    def add(self, message) -> None:
        self._b.add(message)

    def to_bytes(self) -> bytes:
        return self._b.build().to_bytes()


def test_octets_identiques_a_l_ancien_constructeur(tmp_path, monkeypatch):
    recs, events, laps = _seance(900)
    for pz in (0.0, 300.0):
        monkeypatch.setattr(fit_export, "_FitStream", _BuilderEnUnBloc)
        avant = tmp_path / f"avant_{pz}.fit"
        fit_export.write_fit(recs, events, avant, laps, private_start_m=pz)
        monkeypatch.undo()
        monkeypatch.setattr(fit_export._FitStream, "FLUSH_EVERY", 7)   # beaucoup de blocs
        apres = tmp_path / f"apres_{pz}.fit"
        fit_export.write_fit(recs, events, apres, laps, private_start_m=pz)
        monkeypatch.undo()
        assert apres.read_bytes() == avant.read_bytes()


def test_fichier_valide_et_ordre_des_evenements(tmp_path):
    recs, events, laps = _seance(400)
    path = tmp_path / "s.fit"
    fit_export.write_fit(recs, events, path, laps)
    stream = Stream.from_file(str(path))
    dec = Decoder(stream)
    assert dec.is_fit() and dec.check_integrity()
    stream.reset()
    msgs, errors = dec.read()
    assert not errors
    assert len(msgs["record_mesgs"]) == 400
    # À horodatage égal : start avant le relevé, stop après (même règle qu'avant le lot FM1).
    seq = [type(r.message).__name__ for r in fit_export.iter_records(path) if not r.header.is_definition]
    i_start = seq.index("EventMessage")
    assert seq[i_start + 1] == "RecordMessage"
    j_stop = len(seq) - 1 - seq[::-1].index("EventMessage")
    assert seq[j_stop - 1] == "RecordMessage" and seq[j_stop + 1] == "LapMessage"


def test_memoire_bornee(tmp_path):
    """30 min : ~65 Mo avant le lot FM1 (2,2 Mo par minute), une dizaine après, quelle que soit la durée."""
    recs, events, laps = _seance(1800)
    tracemalloc.start()
    try:
        fit_export.write_fit(recs, events, tmp_path / "s.fit", laps)
        _, pic = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pic < 25e6, f"pic {pic / 1e6:.0f} Mo"
