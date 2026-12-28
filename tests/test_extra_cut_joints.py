"""Cut along any plane, with joints."""
import math
import unittest

import numpy as np
from extra_window import WindowCase, shapes

from slicer import engine, job
from slicer import joints as J
from slicer.project import Item, Project

BLOCK = shapes.box(40, 30, 40, (-20, -15, -20))


def volume(tri):
    t = tri.astype(float)
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


def area(tri, z):
    """Section of a model, holes taken away."""
    return sum(float((c[:, 0] * np.roll(c[:, 1], -1) - c[:, 1] * np.roll(c[:, 0], -1)).sum() / 2) for c in engine.section(tri, z))


class Joints(unittest.TestCase):
    def options(self, kind, **over):
        size, depth = J.START[kind]
        return {"kind": kind, "shape": "round", "size": size, "depth": depth, "gap": 0.2, **over}

    @staticmethod
    def open_edges(tri):
        _p, idx = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0, return_inverse=True)
        idx = idx.reshape(-1, 3)
        e = np.concatenate([idx[:, [0, 1]], idx[:, [1, 2]], idx[:, [2, 0]]])
        n = int(idx.max()) + 1
        a, b = np.sort(e[:, 0] * n + e[:, 1]), np.sort(e[:, 1] * n + e[:, 0])
        return int((a != b).sum())

    def test_sections(self):
        c = engine.section(shapes.tube(10, 5, 4), 2)
        self.assertEqual(len(c), 2)
        self.assertAlmostEqual(area(shapes.tube(10, 5, 4), 2), math.pi * 75, delta=1)
        self.assertEqual(engine.section(BLOCK, 100), [])

    def test_halves_go_into_each_other(self):
        """At every height, both halves put together leave the clearance and never share anything."""
        for kind, shape in (("plug", "round"), ("plug", "square"), ("plug", "hexagon"), ("snap", "round"), ("dovetail", "round")):
            with self.subTest(kind=kind, shape=shape):
                o = self.options(kind, shape=shape)
                points = J.places(BLOCK, engine.section(BLOCK, 0.0), **o)
                self.assertGreater(len(points), 0)
                low, up = J.cut(BLOCK, points, **o)
                self.assertLess(volume(low) + volume(up), 48000)
                self.assertEqual(self.open_edges(low) + self.open_edges(up), 0)
                self.assertGreater(volume(low), 24000)
                for z in np.arange(0.35, o["depth"] - 0.1, 0.7):
                    a, b = area(low, z), area(up, z)
                    self.assertGreater(a, 1)
                    self.assertLess(a + b, 1200)
                    r = 2 * math.sqrt(len(points) * math.pi * a)                                  # clearance: about the outline by 0.2 mm
                    if kind == "plug" and 0.5 < z < o["depth"] - 1:
                        self.assertAlmostEqual((1200 - a - b) / r, 0.2 * (1.13 if shape == "square" else 1.05 if shape == "hexagon" else 1), delta=0.12)
                self.assertAlmostEqual(area(up, o["depth"] + 3), 1200, 1)
                self.assertAlmostEqual(area(low, -3), 1200, 1)

    def test_dowels(self):
        o = self.options("dowel")
        points = J.places(BLOCK, engine.section(BLOCK, 0.0), **o)
        low, up = J.cut(BLOCK, points, **o)
        hole = math.pi * 3.2 ** 2
        for tri, z in ((low, -4), (up, 4)):
            self.assertAlmostEqual(area(tri, z), 1200 - len(points) * hole, delta=0.6)
        self.assertEqual(self.open_edges(low) + self.open_edges(up), 0)
        for shape in ("round", "square", "hexagon"):
            rod = J.rod(shape, 6, 8)
            size = rod.reshape(-1, 3).max(0) - rod.reshape(-1, 3).min(0)
            self.assertAlmostEqual(size[0], 16, 3)
            self.assertAlmostEqual(size[1], 6, delta=1)
            self.assertLessEqual(size[2], 6.01)
            self.assertGreater(volume(rod), 0.7 * 16 * math.pi * 9)
            low = rod.reshape(-1, 3)
            self.assertGreater((abs(low[:, 2] - low[:, 2].min()) < 1e-4).sum(), 5)         # a flat side to be printed on

    def test_the_clip_bends_little(self):
        for size, depth in ((6, 15), (4, 12), (8, 25)):
            b = J.bulge(size, depth)
            t, length = size / 2 - J.slit(b) / 2, 0.6 * depth + b
            self.assertLessEqual(3 * t * b / (2 * length ** 2), J.BEND * 1.02)
            self.assertGreater(J.slit(b), 2 * b)                                           # both prongs can come together
        self.assertLess(J.bulge(6, 5), 0.2)

    def test_joints_stay_inside(self):
        cone = shapes.lathe([(0, -20), (20, -20), (4, 20), (0, 20)])
        o = self.options("plug", depth=10.0)
        good = J.fits(cone, [(0, 0), (7, 0), (30, 0)], **o)
        self.assertEqual(good.tolist(), [True, False, False])
        self.assertTrue(all(J.fits(cone, J.places(cone, engine.section(cone, 0.0), **o), **o)))

    def test_frame(self):
        for tilt, turn in ((0, 0), (30, 40), (90, 200)):
            m = J.frame(tilt, turn)
            t, d = math.radians(tilt), math.radians(turn)
            self.assertTrue(np.allclose(m @ [math.sin(t) * math.cos(d), math.sin(t) * math.sin(d), math.cos(t)], [0, 0, 1]))
            self.assertAlmostEqual(np.linalg.det(m), 1)

    def test_it_slices(self):
        for kind in ("plug", "snap", "dovetail"):
            o = self.options(kind)
            low, up = J.cut(BLOCK, J.places(BLOCK, engine.section(BLOCK, 0.0), **o), **o)
            p = Project()
            p.plates[0].items = [Item("low", p.add_mesh(low), [[60.0, 60.0]]), Item("up", p.add_mesh(up), [[130.0, 60.0]])]
            r = job.slice_plate(p, p.plates[0])
            self.assertEqual(r.damaged, [])
            tongue = r.moves[(r.moves[:, 5] > 20.3) & (r.moves[:, 0] < 95) & (r.moves[:, 9] < engine.TRAVEL)]
            self.assertGreater(len(tongue), 20)


class CutWindow(WindowCase):
    def test_dowels_on_a_slope(self):
        from unittest import mock
        item = self.add(shapes.cylinder(15, 50), "Post")
        self.w.ws.set_copies(item, 2)
        self.w.prepare_page.select_all()

        def use(d):
            f = d.fields
            f["kind"].setCurrentIndex(f["kind"].findData("dowel"))
            f["tilt"].setValue(25)
            d.compute()
            n = len(d.points)
            self.assertEqual(n, 2)
            d.toggle(*d.points[0])
            self.assertEqual(len(d.points), 1)
            d.toggle(14.5, 0)                                      # too near the side: refused, said in red
            self.assertEqual(list(d.section.good), [True, False])
            self.assertFalse(d.ok.isEnabled())
            d.place()
            self.assertTrue(d.ok.isEnabled())
            f["height"].setValue(500)
            d.compute()
            self.assertFalse(d.ok.isEnabled())
            f["height"].setValue(25)
            d.compute()
            d.result_key = "cut"
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.cut_with_joints()
        items = self.w.ws.plate.items
        self.assertEqual([(i.name, len(i.copies)) for i in items], [("Post lower", 2), ("Post upper", 2), ("Post dowel", 4)])
        z = self.w.ws.project.geometry(items[1])
        flat = z[(abs(z[:, :, 2]) < 1e-3).all(1)]                  # the upper half lies on its cut
        self.assertGreater(np.linalg.norm(np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]), axis=1).sum() / 2, 600)
        self.assertEqual(self.w.ws.project.problems(self.w.ws.plate), [])


if __name__ == "__main__":
    unittest.main()
