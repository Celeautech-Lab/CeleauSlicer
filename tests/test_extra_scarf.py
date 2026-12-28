"""Bevelled seam."""
import unittest

import numpy as np
from test_engine import run, shapes


class Bevel(unittest.TestCase):
    def test_round_wall(self):
        for more in ({}, {"wall_count": 1, "infill_density": 0.0}, {"adaptive_walls": False}):
            with self.subTest(**more):
                part = shapes.cylinder(15, 5, 96)
                a, b = run(part, **more), run(part, scarf_seam=True, **more)
                self.assertAlmostEqual(b.volumes["Outer wall"] / a.volumes["Outer wall"], 1, delta=0.004)
                self.assertAlmostEqual(b.height, a.height)
                k = 10
                first, last = b.layers[k, 3:5].astype(int)
                m = b.moves[first:last]
                m = m[m[:, 9] == 0]
                z, h = b.layers[k, 0], b.layers[k, 1]
                self.assertTrue((m[:, 5] <= z + 1e-4).all() and (m[:, 5] > z - h + 0.01).all())
                length = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1])
                self.assertAlmostEqual(length.sum(), 2 * np.pi * (15 - 0.21) + 12, delta=0.3)
                slope = m[:, 5] < z - 1e-4
                self.assertAlmostEqual(length[slope].sum(), 12, delta=0.8)
                self.assertTrue((np.diff(m[:, 5]) > -1e-4).all())
                thin = m[:, 7] < h - 1e-4
                self.assertAlmostEqual(length[thin].sum(), 24, delta=0.8)
                # Seen from above, the two slopes fill the whole thickness everywhere.
                angle = np.degrees(np.arctan2((m[:, 1] + m[:, 4]) / 2 - 110, (m[:, 0] + m[:, 3]) / 2 - 110))
                fill = np.histogram(angle, 18, (-180, 180), weights=length * m[:, 7])[0]
                even = np.histogram(np.linspace(-180, 180, 100000), 18, (-180, 180))[0] / 100000 * 2 * np.pi * 14.79 * h
                np.testing.assert_allclose(fill, even, rtol=0.2)

    def test_corners_keep_the_seam(self):
        part = shapes.box(30, 30, 3)
        a, b = run(part), run(part, scarf_seam=True)
        self.assertEqual(a.body, b.body)

    def test_small_loop(self):
        part = shapes.cylinder(3, 3, 48)
        self.assertEqual(run(part).body, run(part, scarf_seam=True).body)


if __name__ == "__main__":
    unittest.main()
