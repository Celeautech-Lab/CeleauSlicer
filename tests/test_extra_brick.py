"""Brick layers."""
import unittest

import numpy as np
from test_engine import run, shapes


def walls(r, role=1):
    return r.moves[r.moves[:, 9] == role]


class Brick(unittest.TestCase):
    keep = {"wall_count": 4, "infill_density": 10.0, "layer_height": 0.2, "first_layer_height": 0.2}

    def test_heights_and_volume(self):
        for name, part in (("box", shapes.box(30, 30, 6)), ("tube", shapes.tube(15, 9, 6)), ("cone", shapes.lathe([(20, 0), (18.5, 6)], 96))):
            with self.subTest(name):
                a, b = run(part, **self.keep), run(part, **self.keep, brick_layers=True)
                self.assertAlmostEqual(b.filament_mm / a.filament_mm, 1, delta=0.004)
                self.assertAlmostEqual(b.height, a.height)
                self.assertLessEqual(b.moves[b.moves[:, 9] != 13][:, 5].max(), a.height + 1e-4)
                half = np.round(walls(b)[:, 5] / 0.1).astype(int) % 2 == 1
                self.assertGreater(half.mean(), 0.35)
                self.assertLess(half.mean(), 0.7)
                outer = np.round(walls(b, 0)[:, 5] / 0.1).astype(int) % 2 == 1
                self.assertFalse(outer.any())
                first = walls(b)[walls(b)[:, 5] < 0.25]
                self.assertTrue(np.allclose(first[:, 7], 0.2, atol=1e-4))       # the first layer is not touched

    def test_every_height_is_filled_once(self):
        """The thicknesses of one raised wall, bottom to top, add up to the height of the part."""
        b = run(shapes.box(30, 30, 6), **self.keep, brick_layers=True)
        m = walls(b)
        # Second wall of the side x = 110; the lines of the first layer are wider, hence elsewhere.
        near = m[(abs(m[:, 0] - m[:, 3]) < 1e-3) & (abs(m[:, 4] - m[:, 1]) > 10)]
        x = np.unique(np.round(near[near[:, 5] > 0.25][:, 0], 2))[0]
        lines = near[abs(near[:, 0] - x) < 0.02]
        order = np.argsort(lines[:, 5])
        z, t = lines[order, 5], lines[order, 7]
        np.testing.assert_allclose(z - t, np.concatenate([[0.2], z[:-1]]), atol=1e-3)
        self.assertAlmostEqual(float(z[-1]), 6.0, places=3)
        self.assertAlmostEqual(float(t[0]), 0.3, places=3)
        self.assertAlmostEqual(float(t[-1]), 0.1, places=3)

    def test_the_nozzle_never_goes_through_a_raised_wall(self):
        b = run(shapes.box(30, 30, 3), at=((60, 60), (130, 60)), **self.keep, brick_layers=True)
        for first, last in b.layers[:, 3:5].astype(int):
            z = b.moves[first:last, 5][b.moves[first:last, 9] != 13]
            self.assertTrue((np.diff(z) > -1e-4).all())         # the raised walls come last

    def test_step_in_the_part(self):
        part = shapes.join(shapes.box(30, 30, 4), shapes.box(20, 20, 4, (5, 5, 4)))
        a, b = run(part, **self.keep), run(part, **self.keep, brick_layers=True)
        self.assertAlmostEqual(b.filament_mm / a.filament_mm, 1, delta=0.004)

    def test_other_layer_heights(self):
        part = shapes.sphere(12)
        a, b = (run(part, wall_count=3, adaptive_layers=True, brick_layers=on) for on in (False, True))
        self.assertAlmostEqual(b.filament_mm / a.filament_mm, 1, delta=0.006)


if __name__ == "__main__":
    unittest.main()
