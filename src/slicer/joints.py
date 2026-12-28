"""Cut of a part by a plane, with joints to put the halves back together: plugs, dowels, clips, holes, dovetail.

Everything is in the frame of the cut: its plane is z = 0 (``frame`` gives the rotation)."""

from __future__ import annotations

import math

import numpy as np

from slicer import engine

START = {"plug": (6.0, 5.0), "dowel": (6.0, 8.0), "snap": (6.0, 15.0), "holes": (5.0, 8.0), "dovetail": (10.0, 5.0), "none": (6.0, 5.0)}     # size, depth
WALL = 0.8                  # material left around a hole
FLARE = math.radians(15)    # sides of a dovetail
BEND = 0.015                # bending strain of a clip that goes in
LAP = 0.02                  # the pieces of a dovetail go into each other by this much, so that they are printed as one


def frame(tilt: float, turn: float):
    """Rotation that brings the normal of the plane to z."""
    c, s, a, b = math.cos(math.radians(tilt)), math.sin(math.radians(tilt)), math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]) @ np.array([[a, b, 0], [-b, a, 0], [0, 0, 1]])


def outline(shape: str, r: float):
    """Contour whose flat sides are at ``r`` from the middle."""
    n = {"square": 4, "hexagon": 6}.get(shape, 40)
    a = 2 * np.pi * (np.arange(n) + 0.5) / n
    r = r / math.cos(math.pi / n) if n < 40 else r
    return np.c_[r * np.cos(a), r * np.sin(a)]


def loft(contours) -> "object":
    """[(z, contour)] -> array (rings, points, xyz)."""
    return np.array([np.c_[c, np.full(len(c), z)] for z, c in contours])


def bulge(size: float, depth: float) -> float:
    """How much a clip may swell: a prong is a beam bent by its end, the strain at its foot is 3·t·y / (2·L²)."""
    r = size / 2
    b = 0.2
    for _ in range(20):
        t, length = r - slit(b) / 2, 0.6 * depth + b
        b = min(2 * BEND * length ** 2 / (3 * max(t, 0.1)), 0.15 * size)
    return b


def slit(b: float) -> float:
    return max(0.8, 2.5 * b)


def joints(kind: str, shape: str, size: float, depth: float, gap: float) -> tuple[list, list]:
    """(what is on the lower face, on the upper face) for one joint at the origin."""
    r, edge = size / 2, min(0.4, size / 8)
    if kind == "none" or kind == "dovetail":
        return [], []

    def hole(way: int):
        return loft([(0, outline(shape, r + gap + edge)), (way * edge, outline(shape, r + gap)), (way * (depth + gap), outline(shape, r + gap))])
    if kind == "plug":
        return [loft([(0, outline(shape, r)), (depth - 2 * edge, outline(shape, r)), (depth, outline(shape, r - edge))])], [hole(1)]
    if kind in ("dowel", "holes"):
        return [hole(-1)], [hole(1)]
    b = bulge(size, depth)
    foot, half = 0.6 * depth, slit(b) / 2

    def prong(rho, way):
        a = math.acos(half / rho)
        a = np.linspace(-a, a, 25)
        return way * np.c_[rho * np.cos(a), rho * np.sin(a)]
    rows = ((0, r), (foot, r), (foot + b, r + b), (foot + 2 * b, r + b), (depth, max(r - 0.2 * r, half + 0.2)))
    prongs = [loft([(z, prong(rho, way)) for z, rho in rows]) for way in (1, -1)]
    rows = ((0, r + gap + edge), (edge, r + gap), (foot, r + gap), (foot + b, r + b + gap), (depth + gap + 0.2, r + b + gap))
    return prongs, [loft([(z, outline("round", rho)) for z, rho in rows])]


def widest(kind: str, shape: str, size: float, depth: float, gap: float) -> tuple[float, float, float]:
    """(half size, depth above, depth below) of the holes."""
    b = bulge(size, depth) if kind == "snap" else 0.0
    return size / 2 + gap + b, depth + gap + 0.2, depth + gap if kind in ("dowel", "holes") else 0.0


def fits(tri, points, kind, shape, size, depth, gap, wall=WALL):
    """Joints that keep a wall around their holes, all the way down."""
    points = np.asarray(points, float).reshape(-1, 2)
    if not len(points) or kind in ("none", "dovetail"):
        return np.ones(len(points), bool)
    r, up, down = widest(kind, shape, size, depth, gap)
    ring = outline(shape if kind != "snap" else "round", r)
    ok = engine.fits(tri, ring, points, 0.01, up, wall)
    return ok & engine.fits(tri, ring, points, -0.01, -down, wall) if down else ok


def places(tri, contours, kind, shape, size, depth, gap, count: int = 0, planes=()) -> list[tuple[float, float]]:
    """Joints far from each other and well inside the section, away from ``planes`` (normal, distance) that will be cut later."""
    if not contours:
        return []
    p = np.concatenate(contours)
    lo, hi = p.min(0), p.max(0)
    if kind == "dovetail":
        return [tuple((lo + hi) / 2)]
    step = max(float((hi - lo).max()) / 40, size / 4)
    x, y = (np.arange(a + step / 2, b, step) for a, b in zip(lo, hi))
    if not len(x) or not len(y):
        return []
    grid = np.stack(np.meshgrid(x, y), -1).reshape(-1, 2)
    a, b = np.concatenate(contours), np.concatenate([np.roll(c, -1, 0) for c in contours])
    d = b - a
    room = np.full(len(grid), np.inf)
    for q, v in zip(a, d):
        t = np.clip(((grid - q) @ v) / max(v @ v, 1e-12), 0, 1)
        room = np.minimum(room, np.hypot(*(grid - q - t[:, None] * v).T))
    keep = room > size / 2 + gap + WALL
    for normal, at in planes:
        keep &= abs(grid @ np.asarray(normal)[:2] - at) > size / 2 + gap + WALL
    grid = grid[keep]
    grid = grid[fits(tri, grid, kind, shape, size, depth, gap, WALL + 0.02)] if len(grid) else grid
    if not len(grid):
        return []
    span = float(np.hypot(*(hi - lo)))
    count = count or (1 if span < 5 * size else 2 if span < 14 * size or min(hi - lo) < 4 * size else 4)
    middle = (lo + hi) / 2
    out = [grid[np.argmax(np.hypot(*(grid - middle).T))]] if count > 1 else [grid[np.argmin(np.hypot(*(grid - middle).T))]]
    while len(out) < count:
        far = np.min([np.hypot(*(grid - q).T) for q in out], 0)
        if far.max() < 2 * size:
            break
        out.append(grid[np.argmax(far)])
    return [(round(float(a), 2), round(float(b), 2)) for a, b in out]


def rod(shape: str, size: float, depth: float):
    """Loose dowel, laid flat; a round one has a flat underside to be printed on."""
    r, length, edge = size / 2, 2 * depth, min(0.5, size / 8)

    def ring(x, rho):
        q = outline(shape, rho) @ np.array([[0, 1], [-1, 0]])                # a flat side down
        z = np.maximum(q[:, 1], -0.8 * rho) if shape == "round" else q[:, 1]
        return np.c_[np.full(len(q), x), q[:, 0], z]
    rings = [ring(0, r - edge), ring(edge, r), ring(length - edge, r), ring(length, r - edge)]
    out, n = [], len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            j = (k + 1) % n
            out += [(a[k], a[j], b[j]), (a[k], b[j], b[k])]
    for k in range(1, n - 1):
        out += [(rings[0][0], rings[0][k + 1], rings[0][k]), (rings[-1][0], rings[-1][k], rings[-1][k + 1])]
    out = np.array(out, np.float32)
    keep = np.linalg.norm(np.cross(out[:, 1] - out[:, 0], out[:, 2] - out[:, 0]), axis=1) > 1e-9
    return out[keep]


def halves(tri, normal, at: float):
    """(part with normal·p < at, the rest), both closed."""
    if not len(tri):
        return tri, tri
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    u = np.cross(n, [0, 1, 0] if abs(n[1]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    m = np.array([u, np.cross(n, u), n])
    a, b = engine.cut((tri @ m.T).astype(np.float32), at)
    return tuple((q @ m).astype(np.float32) for q in (a, b))


def dovetail(tri, x: float, width: float, depth: float, gap: float):
    """(lower, upper): a tongue along y, narrow at its foot, stays on the lower half."""
    def tongue(w, d, lap):
        """(tongue, what is on its sides and above) in the upper half."""
        _under, up = halves(tri, (0, 0, 1), -lap)
        slab, over = halves(up, (0, 0, 1), d)
        c, s = math.cos(FLARE), math.sin(FLARE)
        mid, right = halves(slab, (c, 0, -s), (x + w / 2) * c)
        mid, left = halves(mid, (-c, 0, -s), (w / 2 - x) * c)
        return mid, (left, right, over)
    lower, _up = halves(tri, (0, 0, 1), 0)
    male, _rest = tongue(width, depth, LAP)
    # The sides of the groove go up into what is above them, for the same reason.
    _under, up = halves(tri, (0, 0, 1), 0)
    _slab, over = halves(up, (0, 0, 1), depth + gap)
    slab, _over = halves(up, (0, 0, 1), depth + gap + LAP)
    c, s = math.cos(FLARE), math.sin(FLARE)
    rest, right = halves(slab, (c, 0, -s), (x + width / 2) * c + gap)
    _mid, left = halves(rest, (-c, 0, -s), (width / 2 - x) * c + gap)
    if len(male) < 4 or len(over) < 4 or len(left) < 4 or len(right) < 4:
        raise ValueError("The dovetail does not cross the section")
    return np.concatenate([lower, male]), np.concatenate([left, right, over])


def cut(tri, points, kind="none", shape="round", size=6.0, depth=5.0, gap=0.2):
    """(lower, upper) of closed triangles cut by z = 0, joints at ``points``."""
    if kind == "dovetail" and len(points):
        return dovetail(tri, points[0][0], size, depth, gap)
    low, up = joints(kind, shape, size, depth, gap)
    sides = []
    for forms in (low, up):
        sides.append([f + np.array([x, y, 0.0]) for x, y in points for f in forms])
    return engine.cut(tri, 0.0, *sides)
