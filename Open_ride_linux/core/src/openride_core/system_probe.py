"""Sonde système du lanceur (lot RS1) : carte graphique utilisée par Godot, mémoire du PC, pilote NVIDIA.

Origine : essai du 2 décembre 2026. Deux lancements de suite ont rendu l'image avec le processeur (Vulkan
logiciel de Mesa, « llvmpipe ») au lieu de la GTX 1060 : environ une image par seconde, gels de 1 à 17 s
au fil principal (« rendu de l'image »), mémoire du PC très chargée (lavapipe garde ses images et ses
textures en mémoire vive). Un redémarrage du PC a rendu la carte graphique, et les gels ont disparu. Le
journal le disait dans une seule ligne de Godot, noyée dans le reste : personne ne l'a vue.

Ce module, sans effet de bord hors lecture de `/proc` et de `/sys` :
- `software_device(line)` reconnaît la ligne de Godot qui annonce un rendu logiciel ;
- `memory_line()` résume la mémoire du PC et celle des programmes d'OpenRide (une ligne par minute au journal) ;
- `nvidia_mismatch()` repère un pilote NVIDIA mis à jour sans redémarrage (module du noyau et bibliothèques
  de versions différentes : la carte graphique ne répond plus jusqu'au redémarrage).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# Ligne de Godot au démarrage du rendu, par exemple :
#   Vulkan 1.4.335 - Forward+ - Using Device #0: Unknown - llvmpipe (LLVM 21.1.8, 256 bits)
#   OpenGL API 4.5 (Core Profile) Mesa 25.0.7 - Compatibility - Using Device: Mesa - llvmpipe (LLVM 19.1.7, 256 bits)
DEVICE_LINE_RE = re.compile(r"^(?:Vulkan|OpenGL API) .* - Using Device(?: #\d+)?: (?P<device>.+?)\s*$")
SOFTWARE_DEVICE_RE = re.compile(r"llvmpipe|lavapipe|softpipe|swiftshader|software rasterizer", re.I)

# Variables qui imposent un rendu logiciel voulu (bancs `rendu_jeu.py`, CI) : pas d'alerte alors.
SOFTWARE_ENV = ("VK_DRIVER_FILES", "VK_ICD_FILENAMES", "LIBGL_ALWAYS_SOFTWARE")

PROC_MEMINFO = Path("/proc/meminfo")
NVIDIA_PROC_VERSION = Path("/proc/driver/nvidia/version")
NVIDIA_SYS_VERSION = Path("/sys/module/nvidia/version")
NVIDIA_LIB_DIRS = (Path("/usr/lib/x86_64-linux-gnu"), Path("/usr/lib64"), Path("/usr/lib"))
NVIDIA_LIB_RE = re.compile(r"^libnvidia-glcore\.so\.(\d+\.\d+(?:\.\d+)?)$")
KERNEL_VERSION_RE = re.compile(r"Kernel Module(?: for x86_64)?\s+(\d+\.\d+(?:\.\d+)?)")

MSG_SOFTWARE_RENDER = (
    "OpenRide dessine l'image avec le processeur (pilote « {device} ») et non avec la carte graphique : "
    "le jeu va saccader, avec environ une image par seconde et de longs gels.\n\n"
    "Le pilote de la carte graphique ne répond pas, souvent après une mise à jour du système. "
    "Fermez OpenRide et redémarrez le PC, puis relancez OpenRide.")


def software_device(line: str) -> str | None:
    """Nom du périphérique si `line` est la ligne de Godot qui annonce un rendu logiciel ; None sinon."""
    m = DEVICE_LINE_RE.match(line.strip())
    if m is None:
        return None
    device = m.group("device")
    return device if SOFTWARE_DEVICE_RE.search(device) else None


def device_name(line: str) -> str | None:
    """Périphérique de rendu annoncé par Godot (carte graphique ou rendu logiciel) ; None hors de cette ligne."""
    m = DEVICE_LINE_RE.match(line.strip())
    return m.group("device") if m else None


def software_render_expected(env: dict[str, str] | None = None) -> bool:
    """Vrai si l'environnement impose déjà un rendu logiciel (banc, CI) : rien à signaler."""
    env = os.environ if env is None else env
    return any(env.get(name) for name in SOFTWARE_ENV) or bool(env.get("CI"))


def read_meminfo(path: Path = PROC_MEMINFO) -> dict[str, int]:
    """Champs de `/proc/meminfo` en Kio ; vide si illisible."""
    out: dict[str, int] = {}
    try:
        text = path.read_text()
    except OSError:
        return out
    for row in text.splitlines():
        name, _, rest = row.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            out[name.strip()] = int(parts[0])
    return out


def process_rss_kib(pid: int, proc: Path = Path("/proc")) -> int | None:
    """Mémoire résidente d'un processus (VmRSS, Kio) ; None s'il n'existe plus."""
    try:
        for row in (proc / str(pid) / "status").read_text().splitlines():
            if row.startswith("VmRSS:"):
                return int(row.split()[1])
    except (OSError, ValueError, IndexError):
        return None
    return None


def _gio(kib: int) -> str:
    return f"{kib / (1024 * 1024):.1f}".replace(".", ",")


def _mio(kib: int) -> str:
    return f"{kib / 1024:.0f}"


def memory_line(pids: dict[str, int | None] | None = None, meminfo: dict[str, int] | None = None,
                rss: dict[str, int | None] | None = None) -> str | None:
    """Ligne `[mémoire]` du journal : mémoire disponible du PC, échange utilisé, mémoire des programmes.

    `pids` : nom → pid (core, engine) ; `rss` remplace la lecture de `/proc` (tests). None si `/proc/meminfo`
    est illisible.
    """
    info = read_meminfo() if meminfo is None else meminfo
    total, avail = info.get("MemTotal"), info.get("MemAvailable")
    if not total or avail is None:
        return None
    swap_used = max(0, info.get("SwapTotal", 0) - info.get("SwapFree", 0))
    pct = 100.0 * avail / total
    parts = [f"[mémoire] disponible {_gio(avail)} Go sur {_gio(total)} Go ({pct:.0f} %)",
             f"échange utilisé {_gio(swap_used)} Go"]
    sizes = rss if rss is not None else {name: (process_rss_kib(pid) if pid else None)
                                         for name, pid in (pids or {}).items()}
    for name, kib in sizes.items():
        if kib is not None:
            parts.append(f"{name} {_mio(kib)} Mo")
    line = " ; ".join(parts)
    if pct < 10.0:
        line += " ; MÉMOIRE PRESQUE PLEINE"
    return line


def nvidia_kernel_version(proc_version: Path = NVIDIA_PROC_VERSION, sys_version: Path = NVIDIA_SYS_VERSION) -> str | None:
    """Version du module NVIDIA chargé dans le noyau ; None sans pilote NVIDIA chargé."""
    try:
        return sys_version.read_text().strip() or None
    except OSError:
        pass
    try:
        m = KERNEL_VERSION_RE.search(proc_version.read_text())
    except OSError:
        return None
    return m.group(1) if m else None


def nvidia_library_versions(dirs: tuple[Path, ...] = NVIDIA_LIB_DIRS) -> list[str]:
    """Versions des bibliothèques NVIDIA installées (libnvidia-glcore.so.X), triées, sans doublon."""
    found: set[str] = set()
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for name in names:
            m = NVIDIA_LIB_RE.match(name)
            if m:
                found.add(m.group(1))
    return sorted(found)


def nvidia_line(kernel: str | None = None, libs: list[str] | None = None, *, probe: bool = True) -> str | None:
    """Ligne `[gpu]` sur le pilote NVIDIA ; None sans pilote NVIDIA (ni module, ni bibliothèque)."""
    if probe:
        kernel = nvidia_kernel_version() if kernel is None else kernel
        libs = nvidia_library_versions() if libs is None else libs
    libs = libs or []
    if kernel is None and not libs:
        return None
    line = (f"[gpu] pilote NVIDIA : module du noyau {kernel or 'non chargé'}, "
            f"bibliothèques {', '.join(libs) if libs else 'introuvables'}")
    if nvidia_mismatch(kernel, libs):
        line += (" ; VERSIONS DIFFÉRENTES : pilote mis à jour sans redémarrage, la carte graphique ne "
                 "répondra qu'après un redémarrage du PC")
    return line


def nvidia_mismatch(kernel: str | None, libs: list[str]) -> bool:
    """Vrai si le module du noyau et les bibliothèques NVIDIA n'ont pas la même version (ou module absent)."""
    if not libs:
        return False
    if kernel is None:
        return True
    return kernel not in libs
