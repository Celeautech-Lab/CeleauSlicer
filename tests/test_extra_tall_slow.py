"""Slower as the part gets taller."""
import unittest

from test_engine import run, shapes


class Tall(unittest.TestCase):
    def test_ramp(self):
        part = shapes.box(20, 20, 60)
        keep = {"slow_layer_time": 0.0, "max_volumetric_speed": 0.0}
        a = run(part, **keep)
        b = run(part, **keep, tall_from=20.0, tall_full=50.0, tall_percent=40.0)

        def speed(r, z, role=1):
            m = r.moves[(r.moves[:, 9] == role) & (abs(r.moves[:, 5] - z) < 0.05)]
            return m[:, 8].max()
        self.assertAlmostEqual(speed(b, 10.0), speed(a, 10.0), places=3)
        self.assertAlmostEqual(speed(b, 35.0), 0.7 * speed(a, 35.0), delta=0.5)
        self.assertAlmostEqual(speed(b, 59.0), 0.4 * speed(a, 59.0), delta=0.5)
        self.assertGreater(b.time_s, a.time_s * 1.2)
        self.assertAlmostEqual(a.filament_mm, b.filament_mm, delta=0.05)
        self.assertIn("ACCEL=600", b.body)          # 40 % of 1500


if __name__ == "__main__":
    unittest.main()
