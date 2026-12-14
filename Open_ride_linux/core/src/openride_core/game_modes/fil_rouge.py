"""Adaptateur du fil rouge de la séance libre (lot FIL1) : `fil_rouge.FilRouge`.

Le fil rouge n'est pas un mode de l'accueil : il vit dans une séance libre quand le réglage `ride.fil_rouge` est
mis, à côté du mode classique. Il passe par la table des modes pour sa trame, son journal et son bilan, en dernier
(après le Cyber-Rogue), pour ne rien changer à l'ordre des autres modes."""

from __future__ import annotations

import time
from typing import Any

from .base import GameMode, ModeContext


class FilRougeGameMode(GameMode):
    id, attr = "fil_rouge", "fil_rouge"
    summary_key = "fil_rouge"

    def fill_frame(self, ctx: ModeContext) -> None:
        st = ctx.state
        fil = self.obj(ctx)
        if fil is None or not ctx.running:
            st.fil_rouge = None
            return
        st.fil_rouge = fil.frame(ctx.physics.s)

    def end(self, ctx: ModeContext, obj: Any) -> None:
        ctx.state.fil_rouge = None

    def finish(self, ctx: ModeContext, obj: Any, save: bool) -> Any:
        if ctx.recording:
            for line in obj.take_journal():
                ctx.game({**line, "ts": round(time.time(), 3)})
            ctx.game({"kind": "fil_rouge_summary", "ts": round(time.time(), 3), **obj.summary()})
        return None

    def summary(self, obj: Any, result: Any) -> dict | None:
        return obj.summary()
