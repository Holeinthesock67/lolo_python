"""Lot J9-R4 : la copie de `install_paths.py` du compilateur est celle du core, octet pour octet."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_install_paths_copy_identical():
    core = ROOT / "core/src/openride_core/install_paths.py"
    comp = ROOT / "compiler/src/openride_compiler/install_paths.py"
    assert comp.read_bytes() == core.read_bytes(), f"recopier : cp {core} {comp}"
