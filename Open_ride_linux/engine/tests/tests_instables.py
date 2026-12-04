"""Liste écrite des tests instables retirés ou en quarantaine (lot TI2, décision du propriétaire du 4/12).

Règle : un test instable qui protège ce qui sert sur le vélo (trainer, séance, ERG, export FIT, profils, ligue) se
répare ; les autres se retirent, avec une ligne ici. Ce qui ne se répare pas vite va en quarantaine, avec un ticket
et une date limite. Rien n'est désactivé en douce : la liste est `tests_instables.toml`, à côté de ce fichier, et
chaque vérification concernée qui échoue s'imprime `[INSTABLE]` avec son statut au lieu de `[ÉCHEC]`, sans faire
échouer le banc. Une quarantaine dont la date limite est passée compte de nouveau comme un échec (et
`core/tests/test_tests_instables.py` le refuse) : il faut alors réparer, retirer ou prolonger par écrit.

Bibliothèque standard seulement (tomllib, Python 3.11).
"""

from __future__ import annotations

import datetime as dt
import tomllib
from dataclasses import dataclass
from pathlib import Path

LISTE = Path(__file__).resolve().parent / "tests_instables.toml"
STATUTS = ("retiré", "quarantaine")


@dataclass(frozen=True)
class Entree:
    id: str
    suite: str
    statut: str
    depuis: str
    raison: str
    usage: str
    ticket: str = ""
    date_limite: str = ""

    def active(self, today: dt.date | None = None) -> bool:
        """Retiré : toujours. Quarantaine : jusqu'à la date limite comprise."""
        if self.statut == "retiré":
            return True
        return (today or dt.date.today()) <= dt.date.fromisoformat(self.date_limite)

    def libelle(self) -> str:
        if self.statut == "retiré":
            return f"retiré le {self.depuis} ({self.raison})"
        return f"en quarantaine jusqu'au {self.date_limite}, ticket {self.ticket} ({self.raison})"


def charger(path: Path = LISTE) -> dict[str, Entree]:
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {e["id"]: Entree(**e) for e in data.get("test", [])}


def erreurs(entrees: dict[str, Entree], today: dt.date | None = None) -> list[str]:
    """Défauts de la liste : statut inconnu, quarantaine sans ticket ni date limite, ou échue."""
    out = []
    today = today or dt.date.today()
    for e in entrees.values():
        if e.statut not in STATUTS:
            out.append(f"{e.id} : statut « {e.statut} » inconnu ({', '.join(STATUTS)})")
            continue
        if not e.raison or not e.usage:
            out.append(f"{e.id} : raison et usage obligatoires")
        if e.statut == "quarantaine":
            if not e.ticket or not e.date_limite:
                out.append(f"{e.id} : une quarantaine a un ticket et une date limite")
            elif today > dt.date.fromisoformat(e.date_limite):
                out.append(f"{e.id} : quarantaine échue le {e.date_limite} (ticket {e.ticket}) : réparer, retirer ou "
                           "prolonger par écrit")
    return out


def visuel(scene: str, name: str) -> str:
    """Identifiant d'une vérification des tests graphiques (toutes résolutions et qualités)."""
    return f"visuel:{scene}:{name}"
