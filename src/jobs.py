"""Files generated on this computer: which part is being printed, what is left.

Each record holds the name and size of a G-code file and where each part ends
in it. The place read by the printer then tells the number of the part.
"""

from __future__ import annotations

import bisect
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import settings

KEEP = 60


@dataclass
class Job:
    file: str                   # name only, never a folder
    size: int                   # bytes
    title: str                  # series
    total: int                  # parts of the whole series
    numbers: list[int]          # parts in this file, in order
    ends: list[int]             # position in the file after each part
    date: str = ""
    times: list[float] = field(default_factory=list)    # seconds after each part, transitions included
    layers: list[int] = field(default_factory=list)     # layers after each part, when the printer counts them

    def reached(self, state) -> tuple[int, bool]:
        """(finished parts, exact) from what the printer says: its place in the file, else its layer, else the time."""
        if state.position is not None and (state.size or state.position):
            return self.done(state.position), True
        if self.layers and state.layer and state.layers == self.layers[-1]:
            return bisect.bisect_left(self.layers, state.layer), True
        if self.times and state.progress is not None:
            past = self.times[-1] - state.remaining if state.remaining and state.remaining <= self.times[-1] else state.progress * self.times[-1]
            return min(len(self.times) - 1, bisect.bisect_right(self.times, past)), False
        return 0, False

    def done(self, position: int) -> int:
        """Parts finished when the printer has read the file up to ``position``."""
        return bisect.bisect_right(self.ends, position)

    def left(self, position: int) -> list[int]:
        return self.numbers[self.done(position):]


def _path() -> Path:
    return settings.user_config_dir() / "jobs.json"


def load() -> list[Job]:
    try:
        return [Job(**j) for j in json.loads(_path().read_text(encoding="utf-8"))["jobs"]]
    except (OSError, ValueError, TypeError, KeyError):
        return []


def add(new: list[Job]) -> None:
    names = {j.file for j in new}
    jobs = (new + [j for j in load() if j.file not in names])[:KEEP]
    _path().parent.mkdir(parents=True, exist_ok=True)
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps({"jobs": [asdict(j) for j in jobs]}, separators=(",", ":")), encoding="utf-8")
    tmp.replace(_path())


def _stem(name: str) -> str:
    """Name without its folder and extensions, as the printers write it."""
    from printers.net import safe_name
    name = safe_name(name.replace("\\", "/").rsplit("/", 1)[-1])
    return re.sub(r"(\.gcode)?(\.3mf|\.gcode|\.gco|\.g)$", "", name, flags=re.I)


def find(name: str, size: int | None = None) -> Job | None:
    """Record of a file of the printer; another file with the same name does not match."""
    if not name:
        return None
    stem = _stem(name)
    return next((j for j in load() if _stem(j.file) == stem and (not size or j.size == size)), None)
