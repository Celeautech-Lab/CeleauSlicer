"""Test bars that measure a printed material: tension, bending, direction of the layers, infill.

Orientations use the usual letters: XY lies flat, XZ stands on its edge, ZX stands upright, so
that the load pulls the layers apart. A tension bar on its edge needs supports under its narrow
middle: they mark the face where a crack can start, so it must be smoothed before the test.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from slicer.project import Item, Plate, Project

# (length, narrow length, narrow width, end width, radius, thickness) in mm
SIZES = {"small": (75.0, 30.0, 5.0, 10.0, 40.0, 4.0),      # reduced bar, close to the type 1BA of ISO 527-2
         "standard": (170.0, 80.0, 10.0, 20.0, 24.0, 4.0)}   # type 1A of ISO 527-2
BEND = (80.0, 10.0, 4.0, 64.0)                              # length, width, thickness, span (ISO 178)
INFILL_BAR = (110.0, 15.0, 8.0, 96.0)                       # thick enough to hold real infill
INFILL_CASES = ((2, 15), (2, 40), (2, 70), (4, 15), (4, 40))

SOLID = {"infill_density": 100.0, "wall_count": 2}
PLAIN = {"adaptive_layers": False, "spiral_vase": False, "support_enable": False, "part_numbers": False, "fuzzy_skin": False,
         "ironing": False}


@dataclass(frozen=True)
class Group:
    key: str
    title: str
    kind: str               # tension, bending
    orientation: str        # XY, XZ, ZX
    infill: bool = False


GROUPS = (
    Group("tension_XY", "Tension, flat", "tension", "XY"),
    Group("tension_XZ", "Tension, on edge", "tension", "XZ"),
    Group("tension_ZX", "Tension, upright", "tension", "ZX"),
    Group("bending_XY", "Bending, flat", "bending", "XY"),
    Group("bending_XZ", "Bending, on edge", "bending", "XZ"),
    Group("bending_ZX", "Bending, upright", "bending", "ZX"),
    Group("infill", "Bending, walls and infill", "bending", "XY", True),
)
BY_KEY = {g.key: g for g in GROUPS}


@dataclass
class Bar:
    """One bar to test, as printed: ``thickness`` is measured along the bending load."""
    group: str
    kind: str
    orientation: str
    number: int
    width: float
    thickness: float
    span: float | None
    walls: int
    infill: float
    pattern: str


def _prism(x: np.ndarray, half: np.ndarray, thickness: float) -> np.ndarray:
    """Closed solid between the curves ±half(x), extruded along Z."""
    n = len(x)
    lo, hi = np.c_[x, -half], np.c_[x, half]

    def at(p, z):
        return np.c_[p, np.full(n, z)]
    a, b, c, d = at(lo, 0), at(hi, 0), at(lo, thickness), at(hi, thickness)
    out = []

    def quad(p, q, r, s):               # p, q, r, s turn counter-clockwise seen from outside
        out.extend((np.stack([p, q, r], 1), np.stack([p, r, s], 1)))
    quad(a[:-1], b[:-1], b[1:], a[1:])                  # bottom
    quad(c[:-1], c[1:], d[1:], d[:-1])                  # top
    quad(a[:-1], a[1:], c[1:], c[:-1])                  # -Y side
    quad(b[1:], b[:-1], d[:-1], d[1:])                  # +Y side
    quad(a[:1], c[:1], d[:1], b[:1])                    # -X end
    quad(a[-1:], b[-1:], d[-1:], c[-1:])                # +X end
    return np.concatenate(out)


def tension_bar(size: str) -> np.ndarray:
    length, narrow, width, ends, radius, thickness = SIZES[size]
    rise = (ends - width) / 2
    run = float(np.sqrt(radius ** 2 - (radius - rise) ** 2))
    s = np.linspace(0, run, 25)
    right = np.r_[narrow / 2 + s, length / 2]
    half = np.r_[width / 2 + radius - np.sqrt(radius ** 2 - s ** 2), ends / 2]
    return _prism(np.r_[-right[::-1], right], np.r_[half[::-1], half], thickness)


def _turn(tri: np.ndarray, orientation: str) -> np.ndarray:
    """Turns a flat bar (length X, width Y, thickness Z); every turn keeps the faces outward."""
    if orientation == "XZ":
        tri = np.stack([tri[..., 0], -tri[..., 2], tri[..., 1]], -1)
    elif orientation == "ZX":
        tri = np.stack([tri[..., 1], tri[..., 2], tri[..., 0]], -1)
    return tri.astype(np.float32)


def expected_force(group: Group, size: str, stress: float = 60.0) -> float:
    """Force in N that gives ``stress`` MPa in a solid bar: is the machine strong enough?"""
    if group.kind == "tension":
        return stress * SIZES[size][2] * SIZES[size][5]
    _l, b, h, span = INFILL_BAR if group.infill else BEND
    return 2 * stress * b * h * h / (3 * span)


def build(project: Project, keys: list[str], copies: int, size: str) -> tuple[list[Plate], list[Bar]]:
    """One plate per kind of bar, and the bars numbered from 1 in each group.

    On a plate, bars are numbered from the front to the back, then from left to right.
    """
    if not keys:
        raise ValueError("choose at least one kind of bar")
    if not 1 <= copies <= 20:
        raise ValueError("choose between 1 and 20 bars of each kind")
    plates, bars = [], []
    pattern = project.config["process"]["infill_pattern"]
    for key in keys:
        g = BY_KEY[key]
        if g.kind == "tension":
            tri, b, h, span = tension_bar(size), SIZES[size][2], SIZES[size][5], None
        else:
            length, b, h, span = INFILL_BAR if g.infill else BEND
            tri = _prism(np.array([-length / 2, length / 2]), np.array([b / 2, b / 2]), h)
        mesh = project.add_mesh(_turn(tri, g.orientation))
        own = {**PLAIN, **({"brim_width": 5.0, "brim_gap": 0.0} if g.orientation == "ZX" else {}),
               **({"support_enable": True, "support_type": "grid"} if key == "tension_XZ" else {})}
        number = 0
        # One plate per case: a full bed of mixed bars would not fit, nor cool the same way.
        for walls, density in INFILL_CASES if g.infill else ((SOLID["wall_count"], 100),):
            name = f"Infill {walls} walls {density} %, bars {number + 1}-{number + copies}" if g.infill else g.title
            plate = Plate(name, overrides=dict(own))
            plate.items.append(Item(g.title, mesh, copies=[[0.0, 0.0]] * copies,
                                    overrides={"wall_count": walls, "infill_density": float(density)}))
            if not project.arrange(plate):
                raise ValueError(f"{g.title}: the bars do not fit on the bed, choose fewer bars or the small ones")
            plate.items[0].copies.sort(key=lambda c: (round(c[0]), c[1]))
            plates.append(plate)
            for _ in range(copies):
                number += 1
                bars.append(Bar(key, g.kind, g.orientation, number, b, h, span, walls, float(density),
                                "solid" if density >= 100 else pattern))
    return plates, bars
