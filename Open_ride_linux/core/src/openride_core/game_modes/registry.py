"""Table des modes de jeu (série IM) : un adaptateur par mode, dans l'ordre fixe d'appel.

L'ordre (classique, WTF, survivant, Grand Prix, piste, Cyber-Rogue) est celui des lignes de `session.py` avant la
série : mêmes calculs, même décoration de la liste `bots` de la trame, même ordre des lignes du journal. Ne pas le
changer sans relancer `scripts/modes_identique.py`. Le fil rouge de la séance libre (lot FIL1) vient en dernier :
il ne change rien à l'ordre des autres.
"""

from __future__ import annotations

from .base import GameMode
from .classic import ClassicMode
from .fil_rouge import FilRougeGameMode
from .grandprix import GrandPrixGameMode
from .rogue import RogueGameMode
from .survivor import SurvivorMode
from .track import TrackMode
from .wtf import WtfGameMode

MODES: tuple[GameMode, ...] = (ClassicMode(), WtfGameMode(), SurvivorMode(), GrandPrixGameMode(), TrackMode(),
                               RogueGameMode(), FilRougeGameMode())
BY_ID: dict[str, GameMode] = {m.id: m for m in MODES}
# Modes posés sur la route, que la fin de séance parcourt (lot IM2) ; le Cyber-Rogue, mode exclusif, garde sa propre
# fin dans la séance jusqu'au lot IM7.
ROAD_MODES: tuple[GameMode, ...] = tuple(m for m in MODES if m.id != "rogue")
