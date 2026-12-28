"""Gradual slow-down on overhangs."""
import unittest

import numpy as np
from test_engine import run, shapes


class Steps(unittest.TestCase):
    def test_cone(self):
        # Cone that opens upwards: every layer hangs by the same width.
        keep = {"slow_layer_time": 0.0, "fan_layer_time": 0.0, "fan_min": 20, "fan_bridge": 100, "wall_count": 2, "infill_density": 0.0}

        def outer(slope, **more):               # mm of overhang per layer of 0.2 mm
            r = run(shapes.lathe([(20, 0), (20 + slope * 50, 10)], 128), **keep, **more)
            m = r.moves[(r.moves[:, 5] > 4) & (r.moves[:, 5] < 8) & ((r.moves[:, 9] == 0) | (r.moves[:, 9] == 2))]
            return np.median(m[:, 8]), np.median(m[:, 10])
        # Outer wall 50 mm/s, overhang 20 mm/s; line of 0.42 mm whose middle is 0.21 mm inside the contour.
        self.assertEqual(outer(0.05, overhang_gradual=True), (50, 20))
        self.assertEqual(outer(0.15, overhang_gradual=True), (40, 47))      # 36 % in the air
        self.assertEqual(outer(0.25, overhang_gradual=True), (30, 74))      # 60 %
        self.assertEqual(outer(0.36, overhang_gradual=True), (20, 100))     # 86 %
        self.assertEqual(outer(0.15), (50, 20))                             # without it: only past the middle
        self.assertEqual(outer(0.25), (20, 100))


if __name__ == "__main__":
    unittest.main()
