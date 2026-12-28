"""Closed test solids built without any CAD library (overlapping shells are united by the engine)."""
import numpy as np


def box(x, y, z, at=(0, 0, 0)):
    v = np.array([[i & 1, (i >> 1) & 1, (i >> 2) & 1] for i in range(8)], float) * [x, y, z] + at
    f = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return v[np.array(f)].astype(np.float32)


def lathe(profile, n=64, at=(0, 0, 0)):
    """Solid of revolution; ``profile`` is a list of (radius, z) from the bottom axis to the top axis."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = [np.c_[r * np.cos(a), r * np.sin(a), np.full(n, z)] for r, z in profile]
    out = []
    for lo, hi in zip(ring, ring[1:]):
        for i in range(n):
            j = (i + 1) % n
            for t in ((lo[i], lo[j], hi[j]), (lo[i], hi[j], hi[i])):
                if np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) > 1e-9:
                    out.append(t)
    return (np.array(out) + at).astype(np.float32)


def cylinder(r, h, n=64, at=(0, 0, 0)):
    return lathe([(0, 0), (r, 0), (r, h), (0, h)], n, at)


def tube(r, ri, h, n=64):
    return lathe([(ri, 0), (r, 0), (r, h), (ri, h), (ri, 0)], n)


def sphere(r, n=48):
    t = np.linspace(-np.pi / 2, np.pi / 2, n // 2 + 1)
    return lathe([(r * np.cos(x) if 0 < i < n // 2 else 0, r + r * np.sin(x)) for i, x in enumerate(t)], n)


def join(*parts):
    return np.concatenate(parts)


def volume(tri):
    t = tri.astype(float)
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)
