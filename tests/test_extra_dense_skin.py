"""Denser infill near the surfaces."""
import unittest

import numpy as np
from test_engine import run, shapes


def infill(r, z, inside, size=80):
    """Sparse infill length per mm2 at height z, in a square centred on the part."""
    m = r.moves[(r.moves[:, 9] == 6) & (abs(r.moves[:, 5] - z) < 0.05)]
    x, y = (m[:, 0] + m[:, 3]) / 2 - 110 - size / 2, (m[:, 1] + m[:, 4]) / 2 - 110 - size / 2
    a, b = inside
    far = np.maximum(abs(x), abs(y))
    ok = (far >= a) & (far < b)
    return np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])[ok].sum() / (4 * (b * b - a * a))


class Dense(unittest.TestCase):
    def test_walls(self):
        part = shapes.box(80, 80, 12)
        for pattern in ("grid", "gyroid"):
            with self.subTest(pattern):
                keep = {"infill_density": 10.0, "infill_pattern": pattern}
                a = run(part, **keep)
                b = run(part, **keep, dense_walls=10.0, dense_density=30.0)
                z = [5.0, 5.2, 5.4, 5.6, 5.8, 6.0]
                if pattern == "gyroid":              # made of short segments: each one counted where its middle is
                    core = [np.mean([infill(r, q, (0, 24)) for q in z]) for r in (a, b)]
                    skin = [np.mean([infill(r, q, (31, 37)) for q in z]) for r in (a, b)]
                    self.assertAlmostEqual(core[1] / core[0], 1, delta=0.15)
                    self.assertGreater(skin[1] / skin[0], 2.2)
                self.assertGreater(b.volumes["Sparse infill"], a.volumes["Sparse infill"] * 1.5)
                self.assertLess(b.volumes["Sparse infill"], a.volumes["Sparse infill"] * 2.4)

    def test_top(self):
        part = shapes.box(60, 60, 20)
        keep = {"infill_density": 10.0, "infill_pattern": "gyroid"}
        a, b = run(part, **keep), run(part, **keep, dense_top=4.0, dense_density=30.0)
        self.assertAlmostEqual(infill(b, 10.0, (0, 25), 60), infill(a, 10.0, (0, 25), 60), places=3)
        self.assertGreater(infill(b, 17.0, (0, 25), 60), 2 * infill(a, 17.0, (0, 25), 60))
        self.assertGreater(infill(b, 15.4, (0, 25), 60), 2 * infill(a, 15.4, (0, 25), 60))
        self.assertAlmostEqual(infill(b, 14.4, (0, 25), 60), infill(a, 14.4, (0, 25), 60), places=3)


if __name__ == "__main__":
    unittest.main()
