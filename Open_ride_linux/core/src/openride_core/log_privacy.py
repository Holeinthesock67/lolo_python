"""Journal sans adresse Bluetooth complète ni nom d'appareil (lot A1, audit de l'instrumentation du 5/12/2026).

Les journaux de `~/OpenRide/Logs/` se collent dans les conversations et finissent dans des archives
d'essai. `ble_util.short_address` y gardait déjà les trois derniers octets des adresses écrites par
OpenRide, mais les messages d'erreur de bleak repris tels quels (« Device with address … was not
found ») écrivaient l'adresse entière, et « Trainer connecté (…) » le nom annoncé par l'appareil
(modèle et numéro).

`PrivacyFilter`, posé sur les gestionnaires du journal racine par `install()`, réécrit chaque ligne,
d'où qu'elle vienne (core, bleak, asyncio) : toute adresse Bluetooth complète devient sa forme
courte `…:XX:XX:XX`, traceback compris, et le nom d'appareil des messages de `DEVICE_NAME_MESSAGES`
est remplacé par `NAME_MASK`. Le format de ces messages ne change pas : `tools/log_report.py` et
`tools/log_scenario.py` les lisent toujours.
"""

from __future__ import annotations

import logging
import re

# Six octets séparés par « : », « - » ou « _ » (forme BlueZ dev_XX_XX_…), le même séparateur partout.
MAC = re.compile(r"(?<![0-9A-Fa-f])(?<![0-9A-Fa-f]{2}[:_-])"
                 r"([0-9A-Fa-f]{2})([:_-])(?:[0-9A-Fa-f]{2}\2){2}"
                 r"((?:[0-9A-Fa-f]{2}\2){2}[0-9A-Fa-f]{2})"
                 r"(?![0-9A-Fa-f])(?![:_-][0-9A-Fa-f])")

NAME_MASK = "nom masqué"
# Messages dont le seul argument est le nom (ou l'objet) de l'appareil connecté.
DEVICE_NAME_MESSAGES = frozenset({
    "Trainer connecté (%s)",
    "Ceinture cardio connectée (%s)",
})


def shorten_addresses(text: str) -> str:
    """Remplace chaque adresse Bluetooth complète par ses trois derniers octets, en majuscules
    séparés par « : », comme `ble_util.short_address`."""
    return MAC.sub(lambda m: "…:" + m.group(3).replace(m.group(2), ":").upper(), text)


class PrivacyFilter(logging.Filter):
    """Filtre de gestionnaire : réécrit le message (et le traceback) avant sa mise en forme."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.msg in DEVICE_NAME_MESSAGES and record.args:
            record.args = (NAME_MASK,)
        try:
            message = record.getMessage()
        except Exception:   # arguments qui ne collent pas au format : laissés à logging, qui le signale
            return True
        record.msg, record.args = shorten_addresses(message), None
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = shorten_addresses(record.exc_text)
        return True


def install(logger: logging.Logger | None = None) -> None:
    """Pose le filtre sur chaque gestionnaire du journal (racine par défaut), une seule fois."""
    target = logger or logging.getLogger()
    for handler in target.handlers:
        if not any(isinstance(f, PrivacyFilter) for f in handler.filters):
            handler.addFilter(PrivacyFilter())
