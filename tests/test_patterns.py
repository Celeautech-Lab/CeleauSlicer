"""Patterns of the infill and of the visible surfaces."""
import unittest

import numpy as np
from extra_window import extras, shapes
from test_engine import run

from slicer import engine, schema

INFILL, TOP, SOLID = (engine.ROLES.index(n) for n in ("Sparse infill", "Top surface", "Solid infill"))
ALL = [c[0] for c in schema.BY_KEY["infill_pattern"].choices]
SURFACE = [c[0] for c in schema.SURFACES]


def volume(m):
    w, h = m[:, 6], m[:, 7]
    return float((np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]) * ((w - h) * h + np.pi / 4 * h * h)).sum())


class Infill(unittest.TestCase):
    def test_density_and_place(self):
        """Every pattern has about the density asked, stays inside the walls and never crosses what is printed."""
        side = 50.0
        for pattern in ALL:
            for density in (10.0, 35.0):
                with self.subTest(pattern=pattern, density=density):
                    r = run(shapes.box(side, side, 24), infill_pattern=pattern, infill_density=density, wall_count=1, top_layers=0, top_thickness=0.0, bottom_layers=0)
                    m = r.moves[r.moves[:, 9] == INFILL]
                    got = 100 * volume(m) / ((side - 0.8) ** 2 * 24)
                    self.assertGreater(got, (0.2 if "_cubic" in pattern else 0.85) * density)
                    self.assertLess(got, 1.5 * density + 2)
                    self.assertTrue((m[:, [0, 3]] > 110).all() and (m[:, [0, 3]] < 110 + side).all())
                    self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)

    def test_denser_near_the_surfaces(self):
        """Cubes that shrink near the walls and the top: a middle almost empty, for less material."""
        tri = shapes.box(100, 100, 60)
        usual, near, under = (run(tri, infill_pattern=p, infill_density=20.0, wall_count=1, top_layers=3, bottom_layers=3) for p in ("cubic", "adaptive_cubic", "support_cubic"))
        self.assertLess(near.filament_mm, 0.85 * usual.filament_mm)
        self.assertLess(under.filament_mm, 0.75 * usual.filament_mm)

        def share(r, low, high, middle):
            m = r.moves[(r.moves[:, 9] == INFILL) & (r.moves[:, 5] > low) & (r.moves[:, 5] < high)]
            x, y = (m[:, 0] + m[:, 3]) / 2 - 160, (m[:, 1] + m[:, 4]) / 2 - 160
            return volume(m[np.maximum(abs(x), abs(y)) < middle])
        self.assertLess(share(near, 25, 35, 15), 0.6 * share(usual, 25, 35, 15))
        self.assertGreater(share(under, 52, 58, 15), 1.5 * share(under, 25, 31, 15))

    def test_with_the_features_that_draw_infill(self):
        for pattern in ALL:
            for more in ({"infill_every": 3, "layer_height": 0.1}, {"dense_walls": 3.0, "dense_density": 60.0}, {"tree_infill": True}):
                with self.subTest(pattern=pattern, more=more):
                    self.assertGreater(len(run(shapes.box(25, 25, 6), infill_pattern=pattern, **more).moves), 100)


class Surfaces(unittest.TestCase):
    def test_every_pattern_fills_the_top(self):
        for part, area in ((shapes.box(40, 30, 1.2), 39.16 * 29.16), (shapes.tube(20, 8, 1.2), np.pi * (19.58 ** 2 - 8.42 ** 2))):
            for pattern in SURFACE:
                with self.subTest(pattern=pattern, area=area):
                    r = run(part, top_pattern=pattern, bottom_pattern=pattern, wall_count=1, top_layers=2, bottom_layers=2)
                    m = r.moves
                    self.assertAlmostEqual(volume(m[m[:, 9] == TOP]) / (area * 0.2), 1, delta=0.08)
                    first = m[(m[:, 9] == SOLID) & (m[:, 5] < 0.21)]
                    self.assertAlmostEqual(volume(first) / (area * 0.2), 1, delta=0.08)
                    self.assertEqual(engine.hits(m, 220, 220)[0], 0)

    def test_in_order(self):
        """Around a hole, a line is only drawn once those it leans on are there."""
        r = run(shapes.tube(20, 8, 1.2), top_pattern="monotonic_lines", wall_count=1)
        m = r.moves[(r.moves[:, 9] == TOP)]
        long_ = m[np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]) > 1.0]
        d = long_[:, 3:5] - long_[:, 0:2]
        u = d[0] / np.hypot(*d[0])
        across = np.c_[-u[1] * long_[:, 0] + u[0] * long_[:, 1], np.minimum(long_[:, :2] @ u, long_[:, 3:5] @ u), np.maximum(long_[:, :2] @ u, long_[:, 3:5] @ u)]
        for k in range(1, len(across)):
            y, a, b = across[k]
            later = across[k + 1:]
            side = np.sign(across[-1, 0] - across[0, 0])
            behind = (side * (y - later[:, 0]) > 0.1) & (side * (y - later[:, 0]) < 0.6) & (later[:, 1] < b - 0.3) & (later[:, 2] > a + 0.3)
            self.assertFalse(behind.any(), k)

    def test_nothing_changes_by_default(self):
        self.assertEqual(run(shapes.box(20, 20, 2)).body, run(shapes.box(20, 20, 2), top_pattern="zigzag", bottom_pattern="zigzag").body)

    def test_read_from_another_slicer(self):
        got = extras.ALL["foreign_settings"].translate({"sparse_infill_pattern": "adaptivecubic", "top_surface_pattern": "monotonicline", "bottom_fill_pattern": "hilbertcurve"})[0]
        self.assertEqual((got["infill_pattern"], got["top_pattern"], got["bottom_pattern"]), ("adaptive_cubic", "monotonic_lines", "hilbert"))


if __name__ == "__main__":
    unittest.main()
