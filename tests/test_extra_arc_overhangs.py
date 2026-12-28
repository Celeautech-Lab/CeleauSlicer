"""Overhangs printed in the air by arcs."""
import unittest

import numpy as np
from test_engine import shapes

from slicer import engine, schema

BRIDGE, SUPPORT, IFACE, OVERHANG = (engine.ROLES.index(n) for n in ("Bridge", "Support", "Support interface", "Overhang"))
box = shapes.box
BEAM = shapes.join(box(10, 30, 10), box(40, 30, 4, (0, 0, 10)))                # held on the left
MUSHROOM = shapes.join(shapes.cylinder(6, 10), shapes.cylinder(18, 4, at=(0, 0, 10)))
SPAN = shapes.join(box(10, 30, 10), box(10, 30, 10, (40, 0, 0)), box(50, 30, 4, (0, 0, 10)))


def cut(tri, **over):
    cfg = schema.defaults() | {"arc_overhangs": True, "infill_density": 15.0} | over
    return engine.run(cfg, [engine.MeshInput(tri, cfg, [(110, 110)])])


def layer(r, z):
    m = r.moves
    return m[(abs(m[:, 5] - z) < 0.01) & (m[:, 9] < engine.TRAVEL)]


class Arcs(unittest.TestCase):
    def leaning(self, m, held):
        """Every piece of arc touches what is below or what was printed just before."""
        done = np.zeros((0, 2))
        for k in m:
            n = max(2, int(np.hypot(k[3] - k[0], k[4] - k[1]) / 0.2) + 1)
            p = k[:2] + np.linspace(0, 1, n)[:, None] * (k[3:5] - k[:2])
            air = p[~held(p)]
            if len(air):
                self.assertGreater(len(done), 0)
                d = np.sqrt(((air[:, None] - done[None]) ** 2).sum(2)).min(1)
                self.assertLess(d.max(), 0.45)
            done = np.concatenate([done, p])
        return done

    def test_beam_held_on_one_side(self):
        r = cut(BEAM)
        m = layer(r, 10.2)
        arcs = m[m[:, 9] == BRIDGE]
        self.assertTrue(np.allclose(arcs[:, 8], 5.0))
        x0 = m[:, [0, 3]].min() - 0.21
        done = self.leaning(arcs, lambda p: p[:, 0] < x0 + 10.2)
        self.assertGreater(done[:, 0].max(), x0 + 38)
        first_wall = np.flatnonzero(m[:, 9] <= OVERHANG)[0]
        self.assertGreater(first_wall, np.flatnonzero(m[:, 9] == BRIDGE)[-1])           # the walls come after

    def test_around_a_column(self):
        r = cut(MUSHROOM)
        m = layer(r, 10.2)
        arcs = m[m[:, 9] == BRIDGE]
        c = np.array([110.0, 110.0])
        self.leaning(arcs, lambda p: np.hypot(*(p - c).T) < 6.1)
        radius = np.hypot(*(arcs[:, :2] - c).T)
        self.assertGreater(np.corrcoef(np.arange(len(arcs)), radius)[0, 1], 0.99)       # rings, from the inside to the outside

    def test_a_bridge_stays_a_bridge(self):
        a, b = (layer(cut(SPAN, arc_overhangs=on), 10.2) for on in (False, True))
        self.assertTrue(np.allclose(a, b, atol=1e-4))

    def test_no_support_under_the_arcs(self):
        for tri in (BEAM, MUSHROOM):
            with_, without = (cut(tri, support_enable=True, arc_overhangs=on) for on in (True, False))
            a, b = (sum(v for k, v in r.volumes.items() if k.startswith("Support")) for r in (with_, without))
            self.assertGreater(b, 50)
            self.assertLess(a, 0.02 * b)

    def test_too_far(self):
        r = cut(BEAM, support_enable=True, arc_reach=15.0)
        plain = cut(BEAM, support_enable=True, arc_overhangs=False)
        self.assertEqual(r.body, plain.body)

    def test_no_seat_no_arc(self):
        air = shapes.join(box(10, 10, 4), box(10, 10, 4, (20, 0, 6)))
        a, b = (layer(cut(air, arc_overhangs=on), 6.2) for on in (False, True))
        self.assertEqual(len(a), len(b))

    def test_same_material(self):
        plain, r = (sum(cut(BEAM, arc_overhangs=on).volumes.values()) for on in (False, True))
        self.assertAlmostEqual(plain / r, 1, delta=0.05)


if __name__ == "__main__":
    unittest.main()
