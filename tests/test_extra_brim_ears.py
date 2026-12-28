"""Brim at the corners only."""
import math
import unittest

import numpy as np
from extra_window import extras, shapes

from slicer import job
from slicer.project import Item, Project

ears = extras.ALL["brim_ears"]
SKIRT = 10


def sliced(tri, **settings):
    p = Project()
    p.config["process"].update({"skirt_loops": 0, "brim_width": 6.0, "infill_density": 10.0, **settings})
    p.plates[0].items.append(Item("a", p.add_mesh(tri), [[110, 110]]))
    r = job.slice_plate(p, p.plates[0])
    m = r.moves[r.moves[:, 9] == SKIRT]
    return p, r, (m[:, [0, 1, 3, 4]] - 110).astype(float)


def length(m):
    return float(np.hypot(m[:, 2] - m[:, 0], m[:, 3] - m[:, 1]).sum())


class Ears(unittest.TestCase):
    def test_box(self):
        _p, _r, whole = sliced(shapes.box(60, 40, 2))
        _p, _r, m = sliced(shapes.box(60, 40, 2), brim_ears=True)
        self.assertGreater(length(m), 100)
        self.assertLess(length(m), 0.5 * length(whole))
        for x, y in m[:, 2:]:
            self.assertLess(min(math.hypot(abs(x) - 30, abs(y) - 20), 99), 6.2)
        for sx in (-1, 1):                               # one on each corner
            for sy in (-1, 1):
                self.assertTrue(((m[:, 2] * sx > 28) & (m[:, 3] * sy > 18)).any())

    def test_round_part(self):
        p, r, m = sliced(shapes.cylinder(20, 2, 200), brim_ears=True)
        self.assertEqual(len(m), 0)
        self.assertIn("No sharp corner", ears.facts(p, p.plates[0], r)[0])
        p, r, m = sliced(shapes.box(20, 20, 2), brim_ears=True)
        self.assertEqual(ears.facts(p, p.plates[0], r), [])

    def test_rounded_corners_and_angle(self):
        """A rounding of 2 mm is still a corner; a hexagon only when obtuse corners are asked."""
        a = [(x + 2 * math.cos(t), y + 2 * math.sin(t)) for x, y, q in ((18, 18, 0), (-18, 18, 1), (-18, -18, 2), (18, -18, 3))
             for t in np.linspace(q * math.pi / 2, (q + 1) * math.pi / 2, 9)]
        n = len(a)
        tri = [t for i in range(n) for p, q in [(a[i], a[(i + 1) % n])] for t in (
            [(0, 0, 0), (*q, 0), (*p, 0)], [(0, 0, 2), (*p, 2), (*q, 2)], [(*p, 0), (*q, 0), (*q, 2)], [(*p, 0), (*q, 2), (*p, 2)])]
        _p, _r, m = sliced(np.array(tri, np.float32), brim_ears=True)
        self.assertGreater(length(m), 60)
        self.assertGreater(float(np.abs(m).min(1).min()), 8)
        hexagon = shapes.cylinder(20, 2, 6)
        self.assertGreater(length(sliced(hexagon, brim_ears=True)[2]), 60)
        self.assertEqual(length(sliced(hexagon, brim_ears=True, brim_ears_angle=100.0)[2]), 0)

    def test_inner_corners_have_none(self):
        ell = shapes.join(shapes.box(40, 10, 2), shapes.box(10, 40, 2, at=(-15, 15, 0)))
        _p, _r, m = sliced(ell, brim_ears=True)
        x, y = m[:, 2], m[:, 3]
        w = np.array([ell[..., 0].min() + ell[..., 0].max(), ell[..., 1].min() + ell[..., 1].max()]) / 2
        inner = np.array([-10, 5]) - w
        self.assertGreater(float(np.hypot(x - inner[0], y - inner[1]).min()), 3.5)

    def test_problems(self):
        p, _r, _m = sliced(shapes.box(20, 20, 2), brim_ears=True)
        self.assertEqual(ears.problems(p, p.plates[0]), [])
        p.config["process"]["brim_width"] = 0.0
        self.assertIn("brim width is 0", ears.problems(p, p.plates[0])[0])


if __name__ == "__main__":
    unittest.main()
