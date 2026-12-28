"""Sloped Z hop."""
import unittest

import numpy as np
from test_engine import run, shapes


class Slope(unittest.TestCase):
    def test_slope(self):
        part = shapes.join(shapes.box(8, 8, 3), shapes.box(8, 8, 3, (40, 0, 0)))
        a = run(part, z_hop=0.4)
        b = run(part, z_hop=0.4, z_hop_type="slope")
        m = b.moves[1:]
        up = (m[:, 9] == 13) & (m[:, 5] > m[:, 2] + 1e-4)
        flat = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])
        slope = up & (flat > 0.1)
        self.assertGreater(slope.sum(), 10)
        rate = (m[slope, 5] - m[slope, 2]) / np.hypot(flat[slope], m[slope, 5] - m[slope, 2]) * m[slope, 8]
        self.assertLess(rate.max(), 10.05)              # travel_speed_z
        self.assertFalse(((m[:, 5] < m[:, 2] - 1e-4) & (flat > 1e-3)).any())        # never down while moving
        self.assertLess(b.time_s, a.time_s)
        self.assertAlmostEqual(a.filament_mm, b.filament_mm, delta=0.01)


if __name__ == "__main__":
    unittest.main()
