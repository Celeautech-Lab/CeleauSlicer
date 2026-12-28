"""Experiments: a plan of doe.py turned into numbered parts on plates, then read with their results."""

from __future__ import annotations

import csv
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import doe
import numpy as np

from slicer import bench, job, schema, specimens
from slicer.project import Item, Plate, Project
from slicer.solids import box

OWN = "own"
MOST_RUNS = 200


@dataclass(frozen=True)
class Piece:
    title: str
    result: str                              # what is usually measured on it
    unit: str = ""
    goal: str = "max"


PIECES = {
    "bending_XY": Piece("Bending bar, flat", "Breaking force", "N"),
    "bending_ZX": Piece("Bending bar, upright", "Breaking force", "N"),
    "tension_XY": Piece("Tension bar, flat", "Breaking force", "N"),
    "tension_ZX": Piece("Tension bar, upright", "Breaking force", "N"),
    "tile": Piece("Tile: top face", "Mark out of 10"),
    "cube": Piece("Cube: walls and size", "Error of size", "mm", "min"),
    OWN: Piece("The selected object", "Result"),
}
AUTO = {"time": ("Print time", "min"), "mass": ("Mass", "g")}           # calculated by the slicer


@dataclass
class Factor:
    key: str                                 # setting, or empty for something changed by hand
    name: str                                # only without a setting
    values: list
    choice: bool = False
    unit: str = ""

    def title(self, say=str) -> str:
        return bench.name(self.key, say) if self.key else self.name

    @property
    def by_plate(self) -> bool:
        """Changes the whole plate, or is changed by hand between two prints."""
        return not self.key or not schema.BY_KEY[self.key].per_object


@dataclass
class Response:
    name: str
    unit: str = ""
    goal: str = "max"                        # max, min, target, or empty: only looked at
    low: float | None = None
    high: float | None = None
    target: float | None = None
    weight: float = 1.0
    auto: str = ""                           # time, mass


@dataclass
class Run:
    number: int
    plate: int
    values: list
    results: dict = field(default_factory=dict)
    out: bool = False                        # left out of the analysis
    check: bool = False                      # confirmation: compared, never used to build the model


@dataclass
class Experiment:
    name: str
    factors: list[Factor]
    responses: list[Response]
    design: str
    piece: str = "bending_XY"
    alone: bool = False                      # one plate per part
    centers: int = 0
    repeats: int = 1
    budget: int = 0
    seed: int = 1
    generators: str = ""                      # of a fraction, typed by hand: D = ABC
    runs: list[Run] = field(default_factory=list)
    terms: dict = field(default_factory=dict)              # {result: terms chosen by hand}
    id: int | None = None

    # ------------------------------------------------------------ plan
    def model(self) -> list[doe.Factor]:
        return [doe.Factor(f.title(), f.values, f.choice) for f in self.factors]

    @property
    def pairs(self) -> bool:
        """Can two settings that act together be seen?"""
        if self.design.startswith("fraction") and self.levels > 2:
            return doe.resolution(self.levels, np.array(self.columns(), int)) >= 5
        return not self.design.startswith("pb")

    @property
    def levels(self) -> int:
        return len(self.factors[0].values)

    def columns(self) -> tuple:
        """Generators of a fraction: those typed, or the best ones."""
        n, k = len(self.factors), int(self.design[8:])
        return doe.read_generators(self.levels, n, k, self.generators) if self.generators else doe.best_generators(self.levels, n, k)

    def plan(self) -> None:
        """Makes the runs, in a random order. Those that need another plate are kept together."""
        rows = doe.build(self.model(), self.design, self.centers, self.repeats, self.budget, self.seed, self.generators)
        if len(rows) > MOST_RUNS:
            raise ValueError(f"{len(rows)} runs: at most {MOST_RUNS}")
        rng = np.random.default_rng(self.seed)
        rows = [rows[i] for i in rng.permutation(len(rows))]
        whole = [j for j, f in enumerate(self.factors) if f.by_plate]
        groups: dict[tuple, list] = {}
        for n, r in enumerate(rows):
            groups.setdefault((n,) if self.alone else tuple(map(str, (r[j] for j in whole))), []).append(r)
        order = [list(groups.values())[i] for i in rng.permutation(len(groups))]
        self.runs, self.terms = [], {}
        for p, group in enumerate(order, 1):
            for r in group:
                self.runs.append(Run(len(self.runs) + 1, p, r))

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("id")
        d.pop("name")
        d["terms"] = {k: [list(t) for t in v] for k, v in self.terms.items()}
        return d

    # ------------------------------------------------------------ results
    def table(self, response: str, check: bool = False) -> tuple[list[Run], list[float]]:
        """Runs that have this result."""
        used = [r for r in self.runs if r.check == check and not r.out and isinstance(r.results.get(response), (int, float))]
        return used, [float(r.results[response]) for r in used]

    def analyse(self, response: str) -> doe.Analysis:
        used, y = self.table(response)
        if len(used) < 2:
            raise ValueError("enter at least two results")
        if max(y) - min(y) < 1e-12 * max(1.0, abs(max(y))):
            raise ValueError("every result is the same: nothing to explain")
        return doe.analyse(self.model(), [r.values for r in used], y, self.pairs, self.terms.get(response))

    def goals(self) -> list[Response]:
        return [r for r in self.responses if r.goal]

    def goal(self, r: Response) -> doe.Goal:
        """Limits left empty: the worst and the best result obtained."""
        _runs, y = self.table(r.name)
        lo, hi = (min(y), max(y)) if y else (0.0, 1.0)
        low, high = r.low if r.low is not None else lo, r.high if r.high is not None else hi
        if high <= low:
            raise ValueError(f"{r.name}: the limits are in the wrong order")
        middle = r.target if r.target is not None else (low + high) / 2
        if r.goal == "target" and not low < middle < high:
            raise ValueError(f"{r.name}: the target must be between its limits")
        return doe.Goal(r.goal, low, high, middle, r.weight)

    def best(self, confirm: int = 3) -> tuple[list[Response], doe.Best]:
        wanted = [r for r in self.goals() if len(self.table(r.name)[1]) > 1]
        if not wanted:
            raise ValueError("enter results, and choose what is wanted from them")
        fits = [self.analyse(r.name).kept for r in wanted]
        return wanted, doe.optimize(self.model(), fits, [self.goal(r) for r in wanted], self.seed, confirm)

    def settings(self, row: list) -> list[tuple[str, object]]:
        return [(f.key, round(v, 6) if isinstance(v, float) else v) for f, v in zip(self.factors, row) if f.key]


def rounded(factor: Factor, value):
    """A value that can be typed: two more digits than the range needs are of no use."""
    if factor.choice:
        return value
    if factor.key and bench.digits(factor.key) == 0:
        return float(round(value))
    span = max(factor.values) - min(factor.values)
    return round(float(value), max(0, 2 - math.floor(math.log10(span))))


def read(name: str, d: dict, eid: int | None = None) -> Experiment:
    """An experiment from the lab or from a file: raises ValueError, KeyError or TypeError when it makes no sense."""
    factors = []
    for f in d["factors"][:26]:
        key = str(f.get("key") or "")
        if key and (key not in schema.BY_KEY or not bench.usable(schema.BY_KEY[key])):
            raise ValueError(f"unknown setting: {key}")
        choice = bool(f.get("choice"))
        values = [schema.coerce(key, v) if key else str(v)[:60] if choice else float(v) for v in f["values"][:12]]
        if len(set(map(str, values))) < 2:
            raise ValueError("a factor needs two values")
        factors.append(Factor(key, str(f.get("name") or "")[:80], values, choice, str(f.get("unit") or "")[:20]))

    def number(v):
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None
    design = str(d["design"])[:20]
    if design.startswith("fraction") and not (design[8:].isdigit() and 0 < int(design[8:]) < len(factors) - 1 and len({len(f.values) for f in factors}) == 1):
        raise ValueError("this fraction does not suit its factors")
    responses = [Response(str(r["name"])[:80], str(r.get("unit") or "")[:20], r.get("goal") if r.get("goal") in ("max", "min", "target") else "", number(r.get("low")),
                          number(r.get("high")), number(r.get("target")), min(100.0, max(0.01, number(r.get("weight")) or 1.0)), r.get("auto") if r.get("auto") in AUTO else "")
                 for r in d["responses"][:20]]
    names = {r.name for r in responses}
    runs = []
    for r in d["runs"][:2000]:
        values = [v if f.choice and v in f.values else float(v) if not f.choice else f.values[f.values.index(v)] for f, v in zip(factors, r["values"], strict=True)]
        runs.append(Run(int(r["number"]), int(r["plate"]), values, {str(k): n for k, v in dict(r.get("results") or {}).items() if k in names and (n := number(v)) is not None},
                        bool(r.get("out")), bool(r.get("check"))))
    terms = {str(k): [tuple(int(j) for j in t) for t in v if all(0 <= int(j) < len(factors) for j in t) and (1 <= len(t) <= 2 or 3 <= len(t) <= 4 and len(set(t)) == 1)] for k, v in dict(d.get("terms") or {}).items() if k in names}
    return Experiment(name, factors, responses, design, d["piece"] if d.get("piece") in PIECES else OWN, bool(d.get("alone")), int(d.get("centers") or 0),
                      int(d.get("repeats") or 1), int(d.get("budget") or 0), int(d.get("seed") or 1), str(d.get("generators") or "")[:400], runs, terms, eid)


# ---------------------------------------------------------------- parts
def _piece(kind: str, number: str, k: float) -> tuple[np.ndarray, dict]:
    """The part of a run with its number in relief, where it disturbs nothing. The point says where the bottom is: 6 and 9, 16 and 91."""
    number += "."
    if kind in ("tile", "cube"):
        return bench.SHAPES[kind].make(number, "", k), {}
    g = specimens.BY_KEY[kind]
    if g.kind == "tension":
        length, _narrow, width, ends, _r, thick = specimens.SIZES["small"]
        flat = specimens.tension_bar("small")
    else:
        length, ends, thick, _span = specimens.BEND
        flat = specimens._prism(np.array([-length / 2, length / 2]), np.array([ends / 2, ends / 2]), thick)
    tri = specimens._turn(flat, g.orientation)
    size = min(k, 0.85 * ends / 5)                       # the number stays inside the end of the bar
    if g.orientation != "ZX":
        size = min(size, (ends - 0.8) / bench._width(number, 1.0))
    boxes, wide = bench._strokes(number, size)
    if g.orientation == "ZX":                            # on the face turned to the front, at the foot
        y, z = float(tri[..., 1].min()), float(tri[..., 2].min())
        scale = min(1.0, (float(np.ptp(tri[..., 0])) - 0.8) / max(wide, 0.1))
        marks = [box((c - a) * scale, 0.6, (d - b) * scale, ((a - wide / 2) * scale, y - 0.4, z + 1.5 + b * scale)) for a, b, c, d in boxes]
    else:                                                # flat on the end, read from the side of the bar
        x = -length / 2 + 1.2
        marks = [box(d - b, c - a, 0.6, (x + 5 * size - d, a - wide / 2, thick - 0.2)) for a, b, c, d in boxes]
    own = {"wall_count": 2, "infill_density": 100.0, **({"brim_width": 5.0, "brim_gap": 0.0} if g.orientation == "ZX" else {})}
    return np.concatenate([tri, *marks]).astype(np.float32), own


def _item(project: Project, e: Experiment, run: Run, own) -> Item:
    if e.piece == OWN:
        if own is None:
            raise ValueError("select an object on the plate first: it is the part of this plan")
        tri, extra = own
    else:
        tri, extra = _piece(e.piece, str(run.number), max(1.0, project.config["printer"]["nozzle_diameter"] / 0.4))
    values = dict(extra)
    for f, v in zip(e.factors, run.values):
        if not f.by_plate:
            values.update(bench._with(f.key, v))
    return Item(f"n° {run.number}", project.add_mesh(tri), [[0.0, 0.0]], overrides=values)


def _overrides(e: Experiment, run: Run) -> dict:
    out = {k: v for k, v in {**specimens.PLAIN, **bench.CLEAN}.items() if k in schema.BY_KEY}
    if e.piece == OWN:                                   # printed as it is, supports included
        out = {k: v for k, v in out.items() if k in ("part_numbers", "one_by_one")}
    for f, v in zip(e.factors, run.values):
        if f.by_plate and f.key:
            out.update(bench._with(f.key, v))
    return out


def plates(project: Project, e: Experiment, own=None, check: bool = False, say=str) -> list[Plate]:
    """The plates of an experiment, not yet in the project. ``own``: (triangles, settings) of the part, for a plan on an object."""
    runs = [r for r in e.runs if r.check == check]
    groups: dict[int, list[Run]] = {}
    for r in runs:
        groups.setdefault(r.plate, []).append(r)
    parts = []
    for group in groups.values():
        left = list(group)
        while left:
            plate = Plate("", overrides=_overrides(e, left[0]))
            plate.items = [_item(project, e, r, own) for r in left]
            while not project.arrange(plate, 4.0):
                if len(plate.items) == 1:
                    raise ValueError("the part does not fit on the bed")
                plate.items = plate.items[:max(1, min(len(plate.items) - 1, int(len(plate.items) * 0.85)))]
            bad = [p for p in project.problems(plate) if p.startswith("n° ")]
            if bad:
                raise ValueError(bad[0])
            parts.append((plate, left[:len(plate.items)]))
            left = left[len(plate.items):]
    for n, (plate, inside) in enumerate(parts, 1):
        plate.name = f"{e.name} {n}/{len(parts)}" if len(parts) > 1 else e.name
        by_hand = [f"{f.name} {v:g}" if isinstance(v, float) else f"{f.name} {v}" for f, v in zip(e.factors, inside[0].values) if not f.key]
        if by_hand:
            plate.name += " · " + ", ".join(by_hand)
        for r in inside:
            r.plate = n
    return [p for p, _r in parts]


def measure(project: Project, e: Experiment, own=None, tick=None) -> None:
    """Time and mass of each run, sliced alone."""
    todo = [r for r in e.runs if any(a.auto and a.name not in r.results for a in e.responses)]
    seen: dict[str, tuple[float, float]] = {}
    for n, r in enumerate(todo):
        key = str(r.values)
        if key not in seen:
            plate = Plate("x", overrides=_overrides(e, r))
            plate.items = [_item(project, e, r, own)]
            project.arrange(plate)
            result = job.slice_plate(project, plate, lambda f, n=n: bool(tick and tick((n + f) / len(todo))))
            seen[key] = result.time_s / 60, job.total_grams(project, plate, project.plate_config(plate), result)
        for a in e.responses:
            if a.auto:
                r.results[a.name] = round(seen[key][0 if a.auto == "time" else 1], 3)


def confirmation(e: Experiment, row: list, copies: int) -> None:
    """Adds parts to print with the best values found, numbered after the others."""
    e.runs = [r for r in e.runs if not r.check or r.results]
    first, plate = max(r.number for r in e.runs) + 1, max(r.plate for r in e.runs) + 1
    for n in range(copies):
        e.runs.append(Run(first + n, plate + (n if e.alone else 0), list(row), check=True))


# ---------------------------------------------------------------- spreadsheet
def _text(v) -> str:
    return "" if v is None else f"{v:.10g}" if isinstance(v, float) else str(int(v) if isinstance(v, bool) else v)


def export(e: Experiment, path: Path, say=str) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        w = csv.writer(handle, delimiter=";")
        w.writerow([say("No."), say("Plate"), *[f.title(say) + (f" ({f.unit})" if f.unit else "") for f in e.factors], *[r.name for r in e.responses]])
        for r in e.runs:
            w.writerow([r.number, r.plate, *map(_text, r.values), *[_text(r.results.get(a.name)) for a in e.responses]])


def load_results(e: Experiment, text: str) -> int:
    """Reads the results in a table with the numbers of the parts in its first column and the names of the results in its first line."""
    lines = [ln for ln in text.replace("\r", "").split("\n") if ln.strip()]
    if not lines:
        raise ValueError("this file holds no table")
    sep = max(";\t,", key=lines[0].count)
    rows = list(csv.reader(lines, delimiter=sep))
    head = [c.strip().lstrip("\ufeff") for c in rows[0]]
    known = {r.name: r for r in e.responses if not r.auto}
    columns = {c: n for c, n in enumerate(head) if n in known}
    if not columns:
        raise ValueError("no column has the name of a result of this plan")
    by_number, done = {r.number: r for r in e.runs}, 0
    for row in rows[1:]:
        try:
            run = by_number[int(float(row[0]))]
        except (ValueError, KeyError, IndexError):
            continue
        for c, name in columns.items():
            value = parse(row[c]) if c < len(row) else None
            if value is not None:
                run.results[name] = value
                done += 1
    return done


def parse(text: str) -> float | None:
    """``12,5`` or ``12.5``; empty: None; anything else: ValueError."""
    text = text.strip().replace("\u202f", "").replace("\xa0", "").replace(" ", "").replace(",", ".")
    if not text:
        return None
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Invalid value")
    return value
