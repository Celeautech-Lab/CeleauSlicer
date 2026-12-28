"""How many copies per plate make a quantity the fastest, by slicing each choice."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

import extras
from slicer import engine, job
from slicer.project import Plate, Project

COUNTS = (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 20, 25, 30, 36, 42, 49, 56, 64, 72, 81, 100)


@dataclass
class Choice:
    copies: int
    plates: int                 # prints needed
    total_s: float
    plate_s: float
    grams: float
    items: list = field(default_factory=list, repr=False)      # the plate as it was arranged

    @property
    def pieces(self) -> int:
        return self.copies * self.plates


def check(plate: Plate) -> str | None:
    """Why the plate cannot be optimised, or None."""
    if plate.external or len(plate.items) != 1 or plate.items[0].kind != "part":
        return "Keep a single model on the plate, without volumes"
    return None


def choices(project: Project, plate: Plate, wanted: int, transition_s: float, startup_s: float,
            progress=None) -> list[Choice]:
    """Every arrangement that fits, fastest first. ``progress(0..1)`` may return True to cancel."""
    reason = check(plate)
    if reason:
        raise ValueError(reason)
    if wanted < 1:
        raise ValueError("The quantity must be at least 1")
    todo = []
    for n in sorted({c for c in COUNTS if c <= wanted} | {wanted if wanted <= COUNTS[-1] else 1}):
        trial = copy.deepcopy(plate)
        trial.gcode = None
        trial.items[0].copies = [[0.0, 0.0]] * n
        if not project.arrange(trial) and not extras.pack(project, trial):
            break
        todo.append((n, trial))
    if not todo:
        raise ValueError("The model does not fit on the bed")
    weight = [n for n, _t in todo]
    out, done = [], 0
    for n, trial in todo:
        def tick(f, base=done, n=n):
            return bool(progress and progress((base + f * n) / sum(weight)))
        r = job.slice_plate(project, trial, tick)
        done += n
        prints = math.ceil(wanted / n)
        out.append(Choice(n, prints, startup_s + prints * (r.time_s + transition_s), r.time_s,
                          prints * job.total_grams(project, trial, project.plate_config(trial), r), trial.items))
    return sorted(out, key=lambda c: (round(c.total_s), c.pieces))


Cancelled = engine.Cancelled
