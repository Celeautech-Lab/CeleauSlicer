"""Connections to printers, all on the local network.

A new type of printer is a class derived from ``Printer`` and a line in ``KINDS``.
"""

from __future__ import annotations

import ssl
from dataclasses import dataclass

from printers import net
from printers.bambu import Bambu
from printers.base import BUSY, Link, Printer, Slot, State
from printers.moonraker import Moonraker
from printers.net import Cancelled, PrinterError
from printers.sockets import Centauri, Centauri2, Creality
from printers.web import Duet, FlashForge, OctoPrint, PrusaLink


@dataclass(frozen=True)
class Kind:
    id: str
    name: str
    make: type
    key: str = ""               # what the user types as a key, empty: nothing
    help: str = ""
    user: str = ""
    serial: str = ""
    options: tuple = ()         # ((key, label, default), ...)


KINDS = (
    Kind("moonraker", "Klipper (Moonraker)", Moonraker, "API key (if required)",
         "Voron, QIDI, Sovol, Elegoo Neptune 4, Snapmaker U1, Creality with root access, and any printer with Mainsail or Fluidd."),
    Kind("bambu", "Bambu Lab", Bambu, "Access code",
         "On the printer: Settings, LAN Only, then Developer Mode. The access code is on the same page. In this mode the printer leaves the cloud and "
         "the Handy app. To keep them, do not connect it here: use “Bambu Lab file…” below instead.", serial="Serial number (found by itself)",
         options=(("leveling", "Level the bed before the print", True), ("flow", "Calibrate the flow before the print", False),
                  ("vibration", "Measure the vibrations before the print", False))),
    Kind("prusalink", "Prusa (PrusaLink)", PrusaLink, "Password",
         "MK4, MK3.9, MINI, XL, CORE One. The user name and the password are on the printer: Settings, Network, PrusaLink.", user="maker"),
    Kind("creality", "Creality (original firmware)", Creality, "",
         "K1, K2, Hi, Ender-3 V3 and KE, without root access. The Ender-3 V3 SE has no network connection.",
         options=(("leveling", "Level the bed before the print", False),)),
    Kind("octoprint", "OctoPrint", OctoPrint, "API key", "Any USB printer behind OctoPrint. The key is in its settings, Application Keys."),
    Kind("centauri", "Elegoo Centauri Carbon", Centauri, "", "The first Centauri Carbon. For a Neptune 4, choose Klipper.",
         options=(("leveling", "Level the bed before the print", False),)),
    Kind("centauri2", "Elegoo Centauri Carbon 2", Centauri2, "Access code", "Turn on LAN mode in the network settings of the printer: the access code is there.",
         serial="Serial number (found by itself)", options=(("leveling", "Level the bed before the print", False),)),
    Kind("flashforge", "FlashForge 5M, AD5X", FlashForge, "Check code",
         "The serial number and the check code are on the network page of the printer, with the local mode turned on.", serial="Serial number",
         options=(("leveling", "Level the bed before the print", True),)),
    Kind("duet", "Duet (RepRapFirmware)", Duet, "Password (if any)", "RepRapFirmware 3 or newer."),
)
BY_ID = {k.id: k for k in KINDS}


def make(link: Link) -> Printer:
    if link.kind not in BY_ID:
        raise PrinterError("Unknown type of printer")
    return BY_ID[link.kind].make(link)


def _open(host: str, port: int) -> bool:
    try:
        net.dial(host, port, 1.2).close()
        return True
    except PrinterError:
        return False


def detect(host: str) -> str:
    """Type of the printer at this address, or an empty text. Only looks at which services answer."""
    host, _port = net.address(host)
    net.resolve(host, 80)               # says clearly when the name does not exist or is not local
    if _open(host, 8883):
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
            with context.wrap_socket(net.dial(host, 8883, 3)) as s:
                if len(net.common_name(s.getpeercert(True) or b"")) == 15:
                    return "bambu"
        except (OSError, PrinterError):
            pass
    for port, kind in ((7125, "moonraker"), (3030, "centauri"), (8898, "flashforge"), (9999, "creality")):
        if _open(host, port):
            return kind
    web = net.Http(host, 80, 3)
    for path, kind in (("/api/v1/info", "prusalink"), ("/rr_connect?password=", "duet"), ("/api/version", "octoprint")):
        try:
            status, head, raw = web.ask("GET", path)
        except PrinterError:
            break
        if kind == "prusalink" and (status == 200 and b"serial" in raw or status == 401 and "digest" in head.get("www-authenticate", "").lower()):
            return kind
        if kind == "duet" and status == 200 and b'"err"' in raw:
            return kind
        if kind == "octoprint" and status in (200, 401, 403) and (b"api" in raw or b"OctoPrint" in raw or status != 200):
            return kind
    return "centauri2" if _open(host, 1883) else ""


__all__ = ["BUSY", "BY_ID", "Cancelled", "KINDS", "Kind", "Link", "Printer", "PrinterError", "Slot", "State", "detect", "make"]
