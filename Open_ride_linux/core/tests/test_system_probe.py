"""Sonde système du lanceur (lot RS1) : rendu logiciel, mémoire, pilote NVIDIA."""

from pathlib import Path

from openride_core import system_probe as sp

LLVMPIPE = "Vulkan 1.4.335 - Forward+ - Using Device #0: Unknown - llvmpipe (LLVM 21.1.8, 256 bits)"
NVIDIA = "Vulkan 1.4.312 - Forward+ - Using Device #0: NVIDIA - NVIDIA GeForce GTX 1060 6GB"
GL_SOFT = ("OpenGL API 4.5 (Core Profile) Mesa 25.0.7 - Compatibility - Using Device: Mesa - "
           "llvmpipe (LLVM 19.1.7, 256 bits)")


def test_software_device_is_recognised_from_godot_lines():
    # Lignes réelles du journal de l'essai du 2 décembre 2026.
    assert sp.software_device(LLVMPIPE) == "Unknown - llvmpipe (LLVM 21.1.8, 256 bits)"
    assert sp.software_device(GL_SOFT).endswith("256 bits)")
    assert sp.software_device(NVIDIA) is None
    assert sp.device_name(NVIDIA) == "NVIDIA - NVIDIA GeForce GTX 1060 6GB"
    assert sp.software_device("[gel] fil principal bloqué depuis 1019 ms : étape « rendu de l'image »") is None


def test_wanted_software_render_is_not_reported():
    assert sp.software_render_expected({"VK_DRIVER_FILES": "/usr/share/vulkan/icd.d/lvp_icd.x86_64.json"})
    assert sp.software_render_expected({"CI": "true"})
    assert not sp.software_render_expected({"HOME": "/home/x"})


MEMINFO = {"MemTotal": 16 * 1024 * 1024, "MemAvailable": 1024 * 1024, "SwapTotal": 2 * 1024 * 1024,
           "SwapFree": 512 * 1024}


def test_memory_line_names_free_memory_swap_and_programs():
    line = sp.memory_line(meminfo=MEMINFO, rss={"core": 300 * 1024, "engine": 2500 * 1024, "absent": None})
    assert line == ("[mémoire] disponible 1,0 Go sur 16,0 Go (6 %) ; échange utilisé 1,5 Go ; core 300 Mo ; "
                    "engine 2500 Mo ; MÉMOIRE PRESQUE PLEINE")
    roomy = dict(MEMINFO, MemAvailable=8 * 1024 * 1024)
    assert "PRESQUE PLEINE" not in sp.memory_line(meminfo=roomy, rss={})
    assert sp.memory_line(meminfo={}, rss={}) is None


def test_meminfo_and_rss_are_read_from_proc_files(tmp_path: Path):
    f = tmp_path / "meminfo"
    f.write_text("MemTotal:       16303364 kB\nMemAvailable:    9876543 kB\nHugePages_Total:       0\n")
    assert sp.read_meminfo(f) == {"MemTotal": 16303364, "MemAvailable": 9876543, "HugePages_Total": 0}
    assert sp.read_meminfo(tmp_path / "absent") == {}
    (tmp_path / "42").mkdir()
    (tmp_path / "42" / "status").write_text("Name:\tgodot\nVmRSS:\t  123456 kB\n")
    assert sp.process_rss_kib(42, proc=tmp_path) == 123456
    assert sp.process_rss_kib(43, proc=tmp_path) is None


def test_nvidia_driver_updated_without_reboot_is_reported(tmp_path: Path):
    proc = tmp_path / "version"
    proc.write_text("NVRM version: NVIDIA UNIX x86_64 Kernel Module  580.95.05  Thu Sep 25 2025\n")
    assert sp.nvidia_kernel_version(proc, tmp_path / "absent") == "580.95.05"
    lib = tmp_path / "lib"
    lib.mkdir()
    (lib / "libnvidia-glcore.so.580.105.08").write_text("")
    (lib / "libnvidia-glcore.so").write_text("")
    assert sp.nvidia_library_versions((lib, tmp_path / "rien")) == ["580.105.08"]
    line = sp.nvidia_line("580.95.05", ["580.105.08"])
    assert "VERSIONS DIFFÉRENTES" in line and "redémarrage" in line
    assert "VERSIONS DIFFÉRENTES" not in sp.nvidia_line("580.95.05", ["580.95.05"])
    assert sp.nvidia_line(None, [], probe=False) is None
    assert sp.nvidia_mismatch(None, ["580.95.05"])   # bibliothèques sans module chargé
