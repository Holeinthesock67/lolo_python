#!/usr/bin/env python3
"""Contrôle de confidentialité d'un paquet du jeu (lot A4, audit de l'instrumentation du 5/12/2026).

Le scanner du dépôt (`privacy_scan.py`) saute les fichiers binaires. Or le paquet du jeu (`openride.pck`
de `scripts/export_engine.sh`, plus tard le contenu extrait de l'AppImage de J9) est un binaire qui
contient, sans compression, les scripts, les JSON et les TOML embarqués. Ce script applique les mêmes
règles (mots et motifs interdits de la liste privée, zones GPS, adresses Bluetooth réelles, clés et
jetons, fichiers d'activité) à :

- un fichier texte : tel quel ;
- un fichier binaire : ses suites de caractères lisibles d'au moins MIN_RUN octets (comme `strings`) ;
- une archive `.zip` : chacun de ses membres ;
- un dossier : chacun de ses fichiers, récursivement.

    python3 scripts/privacy/scan_paquet.py build/engine/openride.pck [--require-denylist]

Codes de sortie : 0 rien trouvé, 1 constat, 2 appel invalide (chemin absent, liste exigée absente).
Les constats ne citent jamais la valeur trouvée. Bibliothèque standard seulement.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("privacy_scan", HERE / "privacy_scan.py")
ps = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("privacy_scan", ps)
_spec.loader.exec_module(ps)

MIN_RUN = 6   # longueur minimale d'une suite lisible extraite d'un binaire
# Octets ASCII imprimables, tabulation et fin de ligne, et octets d'un caractère UTF-8 multi-octets (accents).
_RUN = re.compile(rb"(?:[\t\n\r\x20-\x7e]|[\xc2-\xf4][\x80-\xbf]{1,3}){%d,}" % MIN_RUN)


def text_of(data: bytes) -> str:
    """Texte à contrôler : le fichier entier s'il est texte, sinon ses suites lisibles, une par ligne."""
    text = ps.read_blob(data)
    if text is not None:
        return text
    return "\n".join(m.group(0).decode("utf-8", errors="replace") for m in _RUN.finditer(data))


def scan_bytes(where: str, data: bytes, dl) -> list:
    return ps.scan_path_name(where) + ps.scan_text(where, text_of(data), dl)


def scan_target(path: Path, dl) -> list:
    out: list = []
    if path.is_dir():
        for f in sorted(p for p in path.rglob("*") if p.is_file()):
            out += scan_target(f, dl)
        return out
    if zipfile.is_zipfile(path):
        out += ps.scan_path_name(str(path))
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith("/"):
                    out += scan_bytes(f"{path}!{name}", z.read(name), dl)
        return out
    return scan_bytes(str(path), path.read_bytes(), dl)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("chemins", nargs="+", type=Path, help="paquet (.pck, .zip), fichier ou dossier")
    ap.add_argument("--denylist", type=Path, help=f"liste locale (défaut : {ps.DEFAULT_DENYLIST})")
    ap.add_argument("--require-denylist", action="store_true",
                    help="échoue si aucune liste de mots n'est disponible")
    args = ap.parse_args(argv)
    missing = [str(p) for p in args.chemins if not p.exists()]
    if missing:
        print(f"scan_paquet : introuvable : {', '.join(missing)}", file=sys.stderr)
        return 2
    try:
        dl = ps.load_denylist(args.denylist)
    except ps.DenylistError as exc:
        print(f"scan_paquet : {exc}", file=sys.stderr)
        return 2
    if dl.empty:
        print("scan_paquet : aucune liste de mots interdits (fichier local ou PRIVACY_DENYLIST) ; "
              "seuls les contrôles génériques tournent", file=sys.stderr)
        if args.require_denylist:
            return 2
    findings: list = []
    for p in args.chemins:
        findings += scan_target(p, dl)
    for f in findings:
        print(f)
    if findings:
        print(f"scan_paquet : {len(findings)} constat(s) dans le paquet.", file=sys.stderr)
        return 1
    print("scan_paquet : rien trouvé dans le paquet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
