"""Flat drawings put on the top of a part, engraved or in relief. Used by several features."""

from __future__ import annotations


def solid(contours: list, depth: float):
    """Triangles of the contours pulled up from z = 0 to ``depth``."""
    import numpy as np
    contours = [np.round(p, 4) for p in contours]
    a = np.concatenate(contours)
    b = np.concatenate([np.roll(p, -1, 0) for p in contours])
    keep = np.any(a != b, 1)
    a, b = a[keep], b[keep]
    n = len(a)
    z0, z1 = np.zeros((n, 1)), np.full((n, 1), depth)
    al, bl, ah, bh = np.hstack([a, z0]), np.hstack([b, z0]), np.hstack([a, z1]), np.hstack([b, z1])
    out = [np.stack([al, bl, bh], 1), np.stack([al, bh, ah], 1)]
    # Caps: horizontal slices between two consecutive corners, filled where the outline turns around.
    ys = np.unique(np.concatenate([a[:, 1], b[:, 1]]))
    up = b[:, 1] > a[:, 1]
    lo, hi = np.where(up[:, None], a, b), np.where(up[:, None], b, a)
    caps = []
    for y0, y1 in zip(ys, ys[1:]):
        on = (lo[:, 1] <= y0) & (hi[:, 1] >= y1)
        p, q, turn = lo[on], hi[on], np.where(up[on], -1, 1)
        slope = (q[:, 0] - p[:, 0]) / (q[:, 1] - p[:, 1])
        xa, xb = p[:, 0] + slope * (y0 - p[:, 1]), p[:, 0] + slope * (y1 - p[:, 1])
        order = np.argsort(xa + xb, kind="stable")
        inside, start = 0, None
        for k in order:
            before, inside = inside, inside + turn[k]
            if not before:
                start = k
            elif not inside:
                caps.append(((xa[start], y0), (xa[k], y0), (xb[k], y1)))
                caps.append(((xa[start], y0), (xb[k], y1), (xb[start], y1)))
    c = np.array(caps, float).reshape(-1, 3, 2)
    c = c[np.abs((c[:, 1, 0] - c[:, 0, 0]) * (c[:, 2, 1] - c[:, 0, 1]) - (c[:, 1, 1] - c[:, 0, 1]) * (c[:, 2, 0] - c[:, 0, 0])) > 1e-9]
    top = np.concatenate([c, np.full((len(c), 3, 1), depth)], 2)
    low = np.concatenate([c, np.zeros((len(c), 3, 1))], 2)[:, ::-1]
    return np.ascontiguousarray(np.concatenate([*out, top, low]), np.float32)


def top_of(project, item) -> tuple[float, float, float] | None:
    """Middle of the flat face at the top of a part, from its centre; None when it is not flat."""
    import numpy as np
    tri = project.geometry(item).astype(float)
    z = tri[:, :, 2].max()
    flat = tri[(tri[:, :, 2] > z - 0.005).all(1)][:, :, :2]
    if not len(flat):
        return None
    low, high = flat.reshape(-1, 2).min(0), flat.reshape(-1, 2).max(0)
    return float((low[0] + high[0]) / 2), float((low[1] + high[1]) / 2), float(z)


def within(points, contours) -> "np.ndarray":
    """Points (n, 2) that the contours turn around: a hole turns the other way."""
    import numpy as np
    turns = np.zeros(len(points), int)
    for c in contours:
        a, b = np.asarray(c, float), np.roll(np.asarray(c, float), -1, 0)
        for (x0, y0), (x1, y1) in zip(a, b):
            if y0 != y1:
                on = (points[:, 1] >= min(y0, y1)) & (points[:, 1] < max(y0, y1))
                turns[on] += np.where(points[on, 0] < x0 + (points[on, 1] - y0) * (x1 - x0) / (y1 - y0), 1 if y1 > y0 else -1, 0)
    return turns != 0


def held(tri, contours, z: float) -> float:
    """Share of the drawing that has material under it, at a height of the part."""
    import numpy as np

    from slicer import engine
    p = np.concatenate(contours)
    lo, hi = p.min(0), p.max(0)
    grid = np.stack(np.meshgrid(*(np.linspace(a, b, 66)[1:-1] for a, b in zip(lo, hi))), -1).reshape(-1, 2)
    grid = grid[within(grid, contours)]
    return float(within(grid, engine.section(tri, z)).mean()) if len(grid) else 1.0


def put(project, plate, item, name: str, contours: list, depth: float, relief: bool, x: float = 0.0, y: float = 0.0, slot: int = 0) -> bool:
    """Adds the contours to ``item``, from the middle of its top; True when they stay inside the part.

    Raises ValueError, in words for the user."""
    import numpy as np

    from slicer.project import Item
    at = top_of(project, item)
    if at is None:
        raise ValueError("The top of this part is not flat: turn it, or lay it on another face")
    every = np.concatenate(contours)
    middle = (every.min(0) + every.max(0)) / 2
    x0, y0, z = at[0] + x + middle[0], at[1] + y + middle[1], at[2]
    half, size = (every.max(0) - every.min(0)) / 2, project.size(item) / 2
    inside = bool(abs(x0) + half[0] <= size[0] + 1e-6 and abs(y0) + half[1] <= size[1] + 1e-6)
    share = held(project.geometry(item), [np.asarray(c) + [at[0] + x, at[1] + y] for c in contours], z - min(depth, z) / 2 if not relief else z - min(0.05, z / 2))
    if share < 0.03:
        raise ValueError("There is nothing under it: it falls in a hole, or beside the top face. Move it, or lay the part on another face.")
    inside = inside and share > 0.9
    if not relief:
        tri = solid(contours, depth + 0.5)            # comes out of the top, for a clean cut
        plate.items.append(Item(name, project.add_mesh(tri), [[round(a + x0, 3), round(b + y0, 3)] for a, b in item.copies], kind="negative", z=round(z - depth, 4)))
        return inside
    if item.paint or item.colors or item.faces or item.bands:
        raise ValueError("This part is painted: put the text first, then paint. Or choose an engraved text.")
    base = project.geometry(item)
    sink = min(0.3, z / 2)                            # goes into the part, so that they are one
    tri = solid(contours, depth + sink) + np.array([at[0] + x, at[1] + y, z - sink], np.float32)
    whole = np.concatenate([base, tri])
    p = whole.reshape(-1, 3)
    c = (p.min(0) + p.max(0)) / 2
    new = Item(item.name, project.add_mesh(whole), [[round(a + float(c[0]), 3), round(b + float(c[1]), 3)] for a, b in item.copies], slot=item.slot,
               bodies=([list(b) for b in item.bodies] or [[item.name, len(base), item.slot]]) + [[name, len(tri), slot]], overrides=dict(item.overrides))
    plate.items[plate.items.index(item)] = new
    return inside
