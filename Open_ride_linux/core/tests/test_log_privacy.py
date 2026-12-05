"""Lot A1 : journal sans adresse Bluetooth complète ni nom d'appareil (audit de l'instrumentation du 5/12)."""

import io
import logging

from openride_core import log_privacy
from openride_core.tools.log_report import PATTERNS as REPORT_PATTERNS


def _logger(name: str = "essai_a1") -> tuple[logging.Logger, io.StringIO]:
    out = io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    lg = logging.getLogger(name)
    lg.handlers[:] = [handler]
    lg.propagate = False
    lg.setLevel(logging.DEBUG)
    log_privacy.install(lg)
    return lg, out


def test_shorten_addresses_keeps_three_last_bytes():
    assert log_privacy.shorten_addresses("Device with address d1:22:33:44:55:66 was not found.") == \
        "Device with address …:44:55:66 was not found."
    assert log_privacy.shorten_addresses("/org/bluez/hci0/dev_AA_BB_CC_DD_EE_0F") == "/org/bluez/hci0/dev_…:DD:EE:0F"
    assert log_privacy.shorten_addresses("déjà court …:44:55:66, horodatage 12:34:56") == \
        "déjà court …:44:55:66, horodatage 12:34:56"
    assert log_privacy.shorten_addresses("7 octets AA:BB:CC:DD:EE:FF:00") == "7 octets AA:BB:CC:DD:EE:FF:00"


def test_bleak_error_from_any_module_is_shortened():
    lg, out = _logger()
    exc = RuntimeError("Device with address AA:BB:CC:DD:EE:FF was not found.")
    lg.warning("Click : %s", exc)
    logging.getLogger("essai_a1.bleak").info("connexion à %s", "11-22-33-44-55-66")
    text = out.getvalue()
    assert "AA:BB:CC" not in text and "11-22-33" not in text
    assert "Click : Device with address …:DD:EE:FF was not found." in text


def test_traceback_is_shortened():
    lg, out = _logger("essai_a1_tb")
    try:
        raise OSError("dev_AA_BB_CC_DD_EE_FF absent")
    except OSError:
        lg.exception("échec")
    text = out.getvalue()
    assert "Traceback" in text and "AA_BB_CC" not in text and "…:DD:EE:FF" in text


def test_device_names_are_masked_and_still_read_by_log_report():
    lg, out = _logger("essai_a1_nom")
    lg.info("Trainer connecté (%s)", "Modèle 1234")
    lg.info("Ceinture cardio connectée (%s)", "HRM-Exemple:567")
    lines = out.getvalue().splitlines()
    assert lines == ["INFO Trainer connecté (nom masqué)", "INFO Ceinture cardio connectée (nom masqué)"]
    assert REPORT_PATTERNS["trainer_connected"].match(lines[0].removeprefix("INFO "))


def test_install_is_idempotent_and_bad_args_do_not_raise():
    lg, out = _logger("essai_a1_double")
    log_privacy.install(lg)
    assert sum(isinstance(f, log_privacy.PrivacyFilter) for f in lg.handlers[0].filters) == 1
    assert log_privacy.PrivacyFilter().filter(logging.LogRecord("x", 20, "f", 1, "%d", ("a",), None))


def test_main_installs_the_filter_on_the_root_logger():
    import pathlib
    src = (pathlib.Path(log_privacy.__file__).parent / "__main__.py").read_text(encoding="utf-8")
    assert 0 < src.index("logging.basicConfig(") < src.index("log_privacy.install()")
