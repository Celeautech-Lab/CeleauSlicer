"""Infill printed once for several layers."""
import unittest

import numpy as np
from extra_window import extras, shapes  # noqa: F401

from slicer import engine, job, profiles
from slicer.project import Item, Project

SPARSE = 6


def sliced(tri, nozzle=0.4, more=None, **settings):
    p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=nozzle),
                 "process": {"skirt_loops": 0, "layer_height": 0.1, "first_layer_height": 0.2, "infill_every": 3, **settings}})
    p.plates[0].items.append(Item("a", p.add_mesh(tri), [[110, 110]], overrides=dict(more or {})))
    return p, job.slice_plate(p, p.plates[0])


def heights(r, role=SPARSE):
    """Layer by layer: the heights of the infill lines, longest first."""
    out = {}
    for z, _h, _t, a, b in r.layers:
        m = r.moves[int(a):int(b)]
        m = m[m[:, 9] == role]
        if len(m):
            n = np.hypot(*(m[:, 3:5] - m[:, 0:2]).T)
            out[round(float(z), 3)] = {round(float(h), 3): float(n[np.isclose(m[:, 7], h)].sum()) for h in np.unique(m[:, 7])}
    return out


class Thick(unittest.TestCase):
    def test_one_pass_for_three_layers(self):
        _p, r = sliced(shapes.box(40, 40, 10))
        seen = heights(r)
        self.assertEqual({h for one in seen.values() for h in one}, {0.3})
        zs = sorted(seen)
        self.assertTrue(np.allclose(np.diff(zs)[1:-1], 0.3, atol=1e-3), zs)
        self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)

    def test_same_plastic_less_time(self):
        for nozzle, h in ((0.4, 0.1), (0.4, 0.15), (0.6, 0.2)):
            (_, one), (_, many) = (sliced(shapes.box(60, 50, 20), nozzle, infill_every=n, layer_height=h) for n in (1, 3))
            for role in ("Outer wall", "Inner wall", "Solid infill", "Top surface", "Sparse infill"):
                self.assertAlmostEqual(many.volumes[role], one.volumes[role], delta=0.015 * one.volumes[role], msg=(nozzle, h, role))
            self.assertLess(many.time_s, 0.85 * one.time_s)

    def test_never_thicker_than_asked(self):
        for share in (45.0, 60.0, 80.0, 100.0):
            _p, r = sliced(shapes.sphere(12), infill_every=10, infill_thickest=share)
            self.assertLessEqual(max(h for one in heights(r).values() for h in one), share / 100 * 0.4 + 1e-3)
            self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)

    def test_uneven_layers(self):
        """Adaptive layers: grouped by their thickness, not by their number."""
        _p, r = sliced(shapes.sphere(14), layer_height=0.2, adaptive_layers=True, adaptive_min_height=0.06, adaptive_max_height=0.28)
        seen = {h for one in heights(r).values() for h in one}
        self.assertLessEqual(max(seen), 0.321)
        self.assertGreater(len(seen), 3)
        self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)

    def test_nothing_left_empty(self):
        """On a slope, the layers that lose their thick lines keep their own."""
        tri = shapes.lathe([(0, 0), (18, 0), (6, 14), (0, 14)], 60)
        (_, one), (_, many) = (sliced(tri, infill_every=n) for n in (1, 3))
        self.assertAlmostEqual(many.volumes["Sparse infill"], one.volumes["Sparse infill"], delta=0.05 * one.volumes["Sparse infill"])
        self.assertGreater(len({h for o in heights(many).values() for h in o}), 1)

    def test_says_what_it_does(self):
        def told(**s):
            p, r = sliced(shapes.box(20, 20, 4), **s)
            return [f for f in extras.collect("facts", p, p.plates[0], r) if f.startswith("Infill every")]
        self.assertEqual(told(infill_every=1), [])
        self.assertEqual(told(infill_every=3), [])
        self.assertIn("not combined", told(infill_every=2, layer_height=0.2)[0])
        self.assertIn("only 3 at once", told(infill_every=6)[0])

    def test_off_and_per_part(self):
        (_, off), (_, plain) = sliced(shapes.box(20, 20, 6), infill_every=1), sliced(shapes.box(20, 20, 6), infill_every=1, infill_thickest=40.0)
        self.assertEqual(off.body, plain.body)
        _p, r = sliced(shapes.box(20, 20, 6), infill_every=1, more={"infill_every": 3})
        self.assertIn(0.3, {h for o in heights(r).values() for h in o})


if __name__ == "__main__":
    unittest.main()
