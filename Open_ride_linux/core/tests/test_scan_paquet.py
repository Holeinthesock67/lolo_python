"""Lot A4 : contrôle de confidentialité du paquet du jeu (scripts/privacy/scan_paquet.py)."""

import importlib.util
import sys
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "privacy" / "scan_paquet.py"
spec = importlib.util.spec_from_file_location("scan_paquet", SCRIPT)
sp = importlib.util.module_from_spec(spec)
sys.modules["scan_paquet"] = sp
spec.loader.exec_module(sp)

DL = sp.ps.parse_denylist("dupont\n")   # adresses réelles fictives coupées en deux littéraux : le scanner du dépôt ne les voit pas


def rules(path: Path) -> list[str]:
    return [f.rule for f in sp.scan_target(path, DL)]


def test_binary_pack_is_read_through_its_printable_runs(tmp_path):
    pck = tmp_path / "openride.pck"
    pck.write_bytes(b"GDPC\0\0\x01\x02" + b'{"auteur": "Dupont"}' + b"\0\xff\xfe" + b"mac = E4:5F:01" + b":23:45:67\n\0")
    assert sorted(rules(pck)) == ["adresse Bluetooth réelle ?", "mot interdit"]


def test_clean_pack_and_test_addresses_pass(tmp_path):
    pck = tmp_path / "openride.pck"
    pck.write_bytes(b"GDPC\0\0" + b"gauche C1:1C:00:00:00:01, droit C1:1C:00:00:00:03" + b"\0" * 8)
    assert rules(pck) == []


def test_zip_members_and_directories(tmp_path):
    z = tmp_path / "paquet.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("data/a.json", '{"nom": "dupont"}')
        f.writestr("seance.fit", b"\0")
    assert sorted(rules(z)) == ["fichier d'activité", "mot interdit"]
    d = tmp_path / "AppDir"
    (d / "sub").mkdir(parents=True)
    (d / "sub" / "x.txt").write_text("rien", encoding="utf-8")
    assert rules(d) == []


def test_main_codes(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("PRIVACY_DENYLIST", raising=False)
    ok = tmp_path / "ok.pck"
    ok.write_bytes(b"\0propre\0")
    empty = tmp_path / "vide.txt"
    empty.write_text("", encoding="utf-8")
    assert sp.main([str(ok), "--denylist", str(empty)]) == 0
    assert sp.main([str(ok), "--denylist", str(empty), "--require-denylist"]) == 2
    assert sp.main([str(tmp_path / "absent.pck")]) == 2
    bad = tmp_path / "bad.pck"
    bad.write_bytes(b"\0E4:5F:01" + b":23:45:67\0")
    out_rule = sp.main([str(bad), "--denylist", str(empty)])
    assert out_rule == 1 and "23:45:67" not in capsys.readouterr().out
