"""Size of the holes."""
import unittest

import numpy as np
from test_engine import run, shapes


def plate_with(*holes):
    """60 x 30 x 3 plate drilled with (x, diameter): two halves of walls would do, a join of tubes and a frame is simpler to check."""
    return shapes.join(*(shapes.tube(12, d / 2, 3) + np.array([x, 0, 0], np.float32) for x, d in holes))


def walls(r, x):
    """Radii of the outer walls around the axis x."""
    m = r.moves[(r.moves[:, 9] == 0) & (abs(r.moves[:, 5] - 2.0) < 0.05)]
    d = np.hypot(m[:, 3] - 110 - x, m[:, 4] - 110)
    d = d[d < 13]
    return float(d[d < 9].mean()), float(d[d > 9].mean())


class Holes(unittest.TestCase):
    def test_holes_alone(self):
        part = plate_with((0, 5), (40, 14))
        a = run(part)
        b = run(part, hole_compensation=0.3)
        c = run(part, hole_compensation=0.3, hole_max=6.0)
        for x in (0, 40):
            (ia, oa), (ib, ob) = walls(a, x), walls(b, x)
            self.assertAlmostEqual(ib - ia, 0.15, delta=0.01)
            self.assertAlmostEqual(ob, oa, delta=0.002)
        self.assertAlmostEqual(walls(c, 0)[0] - walls(a, 0)[0], 0.15, delta=0.01)
        self.assertAlmostEqual(walls(c, 40)[0], walls(a, 40)[0], delta=0.002)


if __name__ == "__main__":
    unittest.main()
