"""Exact height."""
import unittest

import numpy as np
from test_engine import run, shapes


class Height(unittest.TestCase):
    def test_height(self):
        for tall in (10.0, 10.05, 10.1, 10.13, 9.91, 30.07):
            for more in ({}, {"layer_height": 0.28}, {"adaptive_layers": True}):
                with self.subTest(tall=tall, **more):
                    r = run(shapes.box(20, 20, tall), exact_height=True, infill_density=100.0, **more)
                    self.assertAlmostEqual(r.height, tall, places=3)
                    z, h = r.layers[:, 0], r.layers[:, 1]
                    np.testing.assert_allclose(np.diff(z), h[1:], atol=1e-4)
                    self.assertAlmostEqual(sum(r.volumes.values()) / (400 * tall), 1, delta=0.012)
        self.assertNotAlmostEqual(run(shapes.box(20, 20, 10.07)).height, 10.07, places=2)

    def test_thin_plate(self):
        self.assertAlmostEqual(run(shapes.box(20, 20, 0.5), exact_height=True).height, run(shapes.box(20, 20, 0.5)).height)


if __name__ == "__main__":
    unittest.main()
