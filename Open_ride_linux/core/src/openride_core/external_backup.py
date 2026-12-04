"""Grosse sauvegarde sur le disque externe lancée depuis le menu du jeu (lot J9-R6, cahier J9 §5.7).

Le travail est fait par le programme « Réinstaller OpenRide » (`~/OpenRide/Outils/Reinstaller-OpenRide`, sinon
`scripts/Reinstaller-OpenRide` du dépôt), lancé à part avec `--sauvegarder --depuis-le-jeu ETAT` : sans fenêtre
(le jeu est souvent en plein écran), réponses sûres par défaut (rien n'est effacé sans accord : une vieille copie
n'est jamais effacée depuis le jeu), disque déjà choisi une fois depuis l'icône du bureau. Il écrit son état en
mots dans le fichier ETAT (`{"etat": "en cours" | "fini" | "echec", "texte": …}`), que la séance relaie à
l'engine par le message `external_backup`. Une seule sauvegarde à la fois.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import config as config_mod

PROGRAM = "Reinstaller-OpenRide"
STATE_FILE = ".sauvegarde-disque.json"   # dans ~/OpenRide/Sauvegardes/
STATES = {"en cours": "running", "fini": "done", "echec": "failed"}
TEXT_MAX = 300


class ExternalBackupError(Exception):
    pass


def program() -> Path | None:
    """Programme « Réinstaller OpenRide » : la copie de ~/OpenRide/Outils, sinon celle du dépôt."""
    env = os.environ.get("OPENRIDE_REINSTALLER")
    for p in ([Path(env)] if env else []) + [config_mod.OPENRIDE_HOME / "Outils" / PROGRAM,
                                             Path(__file__).resolve().parents[3] / "scripts" / PROGRAM]:
        if p.is_file():
            return p
    return None


@dataclass
class Job:
    process: subprocess.Popen
    state_path: Path
    last: tuple[str, str] = ("running", "")

    def poll(self) -> tuple[str, str] | None:
        """Nouvel état (`running`, `done`, `failed`) et son texte, ou None s'il n'a pas changé."""
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            now = (STATES.get(str(data.get("etat")), "running"), str(data.get("texte", ""))[:TEXT_MAX])
        except (OSError, ValueError, AttributeError):
            now = ("running", self.last[1])
        if self.process.poll() is not None and now[0] == "running":
            now = ("failed", "La sauvegarde s'est arrêtée sans bilan (voir ~/OpenRide/Journaux/).")
        if now == self.last:
            return None
        self.last = now
        return now

    @property
    def finished(self) -> bool:
        return self.last[0] in ("done", "failed")


def start() -> Job:
    """Lance la sauvegarde à part (session à elle : elle continue si le jeu se ferme)."""
    prog = program()
    if prog is None:
        raise ExternalBackupError("programme « Réinstaller OpenRide » introuvable : relancez scripts/install.sh.")
    python = shutil.which("python3") or sys.executable
    state = config_mod.OPENRIDE_HOME / "Sauvegardes" / STATE_FILE
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.unlink(missing_ok=True)
        proc = subprocess.Popen([python, str(prog), "--sauvegarder", "--depuis-le-jeu", str(state)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
    except OSError as exc:
        raise ExternalBackupError(f"lancement impossible : {exc}") from None
    return Job(proc, state, ("running", "Sauvegarde lancée : recherche du disque externe…"))
