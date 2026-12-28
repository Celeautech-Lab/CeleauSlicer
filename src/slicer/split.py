"""Parts larger than the bed: does a turn make them fit, and otherwise where to cut them, with pins to put them together."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from slicer import engine, joints

AXES = ((90.0, 0.0), (90.0, 90.0), (0.0, 0.0))        # (tilt, turn) of a plane square to x, y, z


def room(cfg: dict, margin: float = 3.0) -> tuple[float, float, float]:
    """Largest box that the bed takes, brim included."""
    import extras
    edge = 2 * (margin + cfg.get("brim_width", 0.0))
    x, y = cfg["bed_x"], cfg["bed_y"]
    if extras.closed(cfg):                              # round bed: the square inside
        x, y = x / math.sqrt(2), y / math.sqrt(2)
    return max(x - edge, 10.0), max(y - edge, 10.0), max(float(cfg["bed_z"]) - 1.0, 10.0)


def fits(size, limits) -> bool:
    return all(a <= b + 1e-6 for a, b in zip(size, limits))


def turned(tri, limits) -> float | None:
    """Angle around z that makes the part fit, None when there is none; 0 when it already does."""
    p = np.unique(np.round(tri.reshape(-1, 3), 3), axis=0)
    if float(np.ptp(p[:, 2])) > limits[2] + 1e-6:
        return None
    if len(p) > 3:
        from slicer.project import convex_hull
        p = convex_hull(p[:, :2])
    for a in sorted(range(0, 180), key=lambda a: (a % 90, a) if a % 90 == 0 else (90, min(a % 90, 90 - a % 90), a)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        q = p[:, :2] @ np.array([[c, s], [-s, c]])
        if np.ptp(q[:, 0]) <= limits[0] and np.ptp(q[:, 1]) <= limits[1]:
            return float(a)
    return None


@dataclass
class Plan:
    cuts: tuple[list[float], list[float], list[float]]                  # heights of the planes along x, y, z
    kind: str = "dowel"
    size: float = 6.0
    depth: float = 8.0
    gap: float = 0.2
    pieces: list = field(default_factory=list)                          # (rank along x, y, z, triangles)
    pins: int = 0
    bare: int = 0                                                       # cuts too small for a joint


def counts(size, limits) -> list[int]:
    return [max(1, math.ceil(a / b - 1e-6)) for a, b in zip(size, limits)]


def _turn(axis: int):
    return joints.frame(*AXES[axis])


def _spots(tri, axis: int, at: float, o: dict, others=()) -> tuple[list, int]:
    """(where joints fit in this section, how many separate surfaces)."""
    m = _turn(axis)
    q = (tri @ m.T - [0, 0, at]).astype(np.float32)
    contours = engine.section(q, 0.0)
    around = [c for c in contours if (c[:, 0] * np.roll(c[:, 1], -1) - c[:, 1] * np.roll(c[:, 0], -1)).sum() > 0]
    return (joints.places(q, contours, **o, planes=[(m @ np.eye(3)[a], v) for a, v in others]) if contours else []), len(around)


def plan(tri, limits, kind: str = "dowel", size: float = 6.0, depth: float = 8.0, gap: float = 0.2, wanted=(0, 0, 0)) -> Plan:
    """Where to cut: evenly, then each plane slides to where the joints fit best."""
    p = tri.reshape(-1, 3)
    lo, hi = p.min(0).astype(float), p.max(0).astype(float)
    out, o = Plan(([], [], []), kind, size, depth, gap), {"kind": kind, "shape": "round", "size": size, "depth": depth, "gap": gap}
    for axis, n in enumerate(counts(hi - lo, limits)):
        n = max(n, wanted[axis] or 1)
        long = float(hi[axis] - lo[axis])
        slide = max(0.0, min((limits[axis] - long / n) / 2, long / n / 4))
        for k in range(1, n):
            middle, best = float(lo[axis]) + long * k / n, None
            for d in np.linspace(-slide, slide, 5) if slide > 0.5 else [0.0]:
                spots, surfaces = _spots(tri, axis, middle + d, o) if kind != "none" else ([], 1)
                score = (min(len(spots), 2), -surfaces, -abs(round(float(d), 3)))
                if best is None or score > best[0]:
                    best = (score, middle + float(d))
            out.cuts[axis].append(round(best[1], 2))
    return out


def split(tri, plan_: Plan) -> Plan:
    """Makes the pieces."""
    o = {"kind": plan_.kind, "shape": "round", "size": plan_.size, "depth": plan_.depth, "gap": plan_.gap}
    pieces = [((0, 0, 0), np.asarray(tri, np.float32))]
    plan_.pins = plan_.bare = 0
    for axis in range(3):
        m = _turn(axis)
        for k, at in enumerate(plan_.cuts[axis]):
            later = []
            for rank, one in pieces:
                if rank[axis] != k:
                    later.append((rank, one))
                    continue
                q = (one @ m.T - [0, 0, at]).astype(np.float32)
                spots = []
                if plan_.kind != "none":
                    planes = [(a, v) for a in range(axis + 1, 3) for v in plan_.cuts[a]]
                    spots, _n = _spots(one, axis, at, o, planes)
                low, up = joints.cut(q, spots, **o)
                plan_.pins += len(spots)
                plan_.bare += not spots and len(low) >= 4 and len(up) >= 4
                above = tuple(r + (i == axis) for i, r in enumerate(rank))
                later += [(r, ((t + [0, 0, at]) @ m).astype(np.float32)) for r, t in ((rank, low), (above, up)) if len(t) >= 4]
            pieces = later
    plan_.pieces = sorted(pieces, key=lambda p: p[0][::-1])
    return plan_


def shrink(size, limits) -> float:
    """Scale that makes it fit."""
    return min(b / a for a, b in zip(size, limits))
