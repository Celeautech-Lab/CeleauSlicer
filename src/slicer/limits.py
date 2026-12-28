"""How far and how hot a G-code goes, to compare what a program changed with what it was given."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import extras
from validator import BODYEND_TAG, BODYSTART_TAG

_LINE = re.compile(r"^[ \t]*(?:(G0?[0-3]|G9[01]|G28)\b([^;\n]*)|(M10[49]|M1[49]0)\b([^;\n]*))", re.M)
_WORD = re.compile(r"([XYZSR])\s*(-?\d*\.?\d+)")
SLACK = 0.05            # mm, roundings


@dataclass
class Reach:
    low: dict = field(default_factory=dict)         # {"X": lowest absolute position…}
    high: dict = field(default_factory=dict)
    nozzle: float = 0.0
    bed: float = 0.0
    tags: tuple = (0, 0)                            # start and end of the body: the series is cut there
    homes: int = 0

    @classmethod
    def of(cls, text: str) -> "Reach":
        """Relative moves are followed from the last absolute place; what a macro of the printer does is not seen."""
        r, at, relative = cls(tags=(text.count(BODYSTART_TAG), text.count(BODYEND_TAG))), {}, False
        for code, words, heat, more in _LINE.findall(text):
            if heat:
                hot = max((float(v) for k, v in _WORD.findall(more) if k in "SR"), default=0.0)
                if heat in ("M104", "M109"):
                    r.nozzle = max(r.nozzle, hot)
                else:
                    r.bed = max(r.bed, hot)
            elif code == "G28":
                r.homes += 1
            elif code in ("G90", "G91"):
                relative = code == "G91"
            else:
                for k, v in _WORD.findall(words):
                    if k in "XYZ":
                        v = float(v)
                        if relative:
                            if k not in at:
                                continue
                            v += at[k]
                        at[k] = v
                        r.low[k], r.high[k] = min(r.low.get(k, v), v), max(r.high.get(k, v), v)
        return r

    def widen(self, c: dict) -> "Reach":
        """Everything that these settings allow is allowed as well."""
        left, front = extras.corner(c)
        for k, a, b in (("X", left, left + c["bed_x"]), ("Y", front, front + c["bed_y"]), ("Z", 0.0, c["bed_z"])):
            self.low[k], self.high[k] = min(self.low.get(k, a), a), max(self.high.get(k, b), b)
        self.nozzle = max(self.nozzle, c["nozzle_temperature_first"], c["nozzle_temperature"])
        self.bed = max(self.bed, c["bed_temperature_first"], c["bed_temperature"])
        return self

    def check(self, text: str) -> None:
        """Raises ValueError when the text goes further, or hotter."""
        new = Reach.of(text)
        if new.tags != self.tags:
            raise ValueError("it changes the marks that separate the part from the start and the end of the file")
        if new.homes > self.homes:
            raise ValueError("it homes the printer (G28): the nozzle could come down on the part")
        for name, had, has in (("nozzle", self.nozzle, new.nozzle), ("bed", self.bed, new.bed)):
            if has > had + 0.5:
                raise ValueError(f"it heats the {name} to {has:g} °C, above the {had:g} °C of this plate")
        for k in new.low:
            if new.low[k] < self.low[k] - SLACK or new.high[k] > self.high[k] + SLACK:
                raise ValueError(f"it moves to {k} {new.low[k] if new.low[k] < self.low[k] - SLACK else new.high[k]:g} mm, out of what the printer can reach")
