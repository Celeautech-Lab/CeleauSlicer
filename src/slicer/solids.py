"""Simple solids: boxes, cube, cylinder, sphere."""

from __future__ import annotations

import numpy as np


def box(x, y, z, at=(0.0, 0.0, 0.0)) -> np.ndarray:
    v = np.array([[i & 1, (i >> 1) & 1, (i >> 2) & 1] for i in range(8)], float) * [x, y, z] + at
    f = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return v[np.array(f)].astype(np.float32)


def primitive(shape: str) -> np.ndarray:
    """Cube, cylinder or sphere of 1 mm, scaled afterwards."""
    if shape == "cube":
        return box(1, 1, 1)
    n = 64
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    if shape == "cylinder":
        profile = [(0, 0), (0.5, 0), (0.5, 1), (0, 1)]
    else:
        t = np.linspace(-np.pi / 2, np.pi / 2, 33)
        profile = [(0.5 * float(np.cos(v)) if 0 < k < 32 else 0, 0.5 + 0.5 * float(np.sin(v))) for k, v in enumerate(t)]
    out = []
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        lo, hi = np.c_[r0 * np.cos(a), r0 * np.sin(a), np.full(n, z0)], np.c_[r1 * np.cos(a), r1 * np.sin(a), np.full(n, z1)]
        ln, hn = np.roll(lo, -1, 0), np.roll(hi, -1, 0)
        if r0:
            out.append(np.stack([lo, ln, hn], 1))
        if r1:
            out.append(np.stack([lo, hn, hi], 1))
    return np.concatenate(out).astype(np.float32)
