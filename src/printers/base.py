"""What the application needs from a printer, whatever its protocol."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

from printers.net import PrinterError

BUSY = ("printing", "paused", "busy")


@dataclass
class Slot:
    """A filament loaded in the printer."""
    key: str                        # what the driver sends back to the printer
    name: str                       # shown: "AMS 1 · 2"
    type: str = ""
    color: str = ""                 # "#RRGGBB"
    left: int | None = None         # percent
    code: str = ""                  # filament code of the maker


@dataclass
class State:
    state: str = "standby"          # standby, printing, paused, complete, cancelled, error, busy
    file: str = ""
    message: str = ""
    progress: float | None = None   # 0..1
    position: int | None = None     # bytes read in the file: tells the part exactly
    size: int | None = None         # bytes
    elapsed: float | None = None    # s
    remaining: float | None = None  # s
    layer: int | None = None
    layers: int | None = None
    nozzle: float | None = None
    nozzle_target: float | None = None
    bed: float | None = None
    bed_target: float | None = None
    slots: list[Slot] = field(default_factory=list)
    model: str = ""


@dataclass
class Link:
    """A saved connection. ``id`` never changes; the rest is what the user typed, or what was learnt."""
    id: str
    kind: str
    name: str = ""
    host: str = ""
    key: str = ""                   # API key, access code or password
    user: str = ""
    serial: str = ""
    options: dict = field(default_factory=dict)
    pins: dict = field(default_factory=dict)        # certificates learnt at the first connection


class Printer:
    """One printer. Calls come from worker threads: the ones that share a connection take ``lock``."""
    PORT = 80
    CAN_START = True            # an uploaded file can be started from here
    CAN_RESUME = True
    SUFFIX = ".gcode"
    EMERGENCY = False           # can be stopped at once, motors and heaters cut

    def __init__(self, link: Link, timeout: float = 6.0):
        from printers.net import address
        self.link, self.timeout = link, timeout
        self.host, self.port = address(link.host, self.PORT)
        self.lock = threading.RLock()

    def status(self) -> State:
        raise NotImplementedError

    def pause(self) -> None:
        raise NotImplementedError

    def resume(self) -> None:
        raise NotImplementedError

    def cancel(self) -> None:
        raise NotImplementedError

    def emergency(self) -> None:
        raise NotImplementedError

    def upload(self, path: Path, progress=None) -> str:
        """Sends a file; ``progress(0..1)`` may return True to stop. Returns its name on the printer."""
        raise NotImplementedError

    def start(self, name: str, slots: dict[int, str] | None = None) -> None:
        """``slots``: loaded filament (``Slot.key``) for each filament of the file (from 0)."""
        raise NotImplementedError

    def cameras(self) -> list[dict]:
        return []

    def picture(self, camera: dict) -> bytes:
        raise PrinterError("This camera gives no still picture")

    def close(self) -> None:
        pass


def number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def whole(value) -> int | None:
    v = number(value)
    return None if v is None else int(v)


def color(text) -> str:
    """``RRGGBBAA``, ``#RRGGBB`` or ``0xRRGGBB`` -> ``#RRGGBB``, or an empty text."""
    t = str(text or "").strip().removeprefix("#").removeprefix("0x")
    ok = len(t) in (6, 8) and all(c in "0123456789abcdefABCDEF" for c in t) and not (len(t) == 8 and t[6:] == "00")
    return f"#{t[:6].upper()}" if ok else ""
