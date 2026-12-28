"""Tight arrangement on the real outlines."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import engine, job
from slicer.project import Item, Project

nest = extras.ALL["nest"]


def ell(a=50, b=12, h=5):
    return shapes.join(shapes.box(a, b, h), shapes.box(b, a, h))


def project(tri, n=1, **settings):
    p = Project()
    p.config["process"].update({"skirt_loops": 0, **settings})
    p.plates[0].items.append(Item("a", p.add_mesh(tri), [[110, 110]] * n))
    return p


def nearest(p):
    """Smallest distance between two parts, and to the edges of the bed, to 0.3 mm."""
    cell, out, edge = 0.15, 1e9, 1e9
    points = []
    for i in p.plates[0].items:
        s, x0, y0 = engine.shadow(p.geometry(i), cell, whole=False)
        inner = s & ~(np.pad(s, 1)[:-2, 1:-1] & np.pad(s, 1)[2:, 1:-1] & np.pad(s, 1)[1:-1, :-2] & np.pad(s, 1)[1:-1, 2:])       # its border
        ys, xs = np.nonzero(inner)
        for x, y in i.copies:
            points.append(np.c_[(xs + 0.5) * cell + x0 + x, (ys + 0.5) * cell + y0 + y][::2])
    for k, a in enumerate(points):
        edge = min(edge, float(a.min()), 220 - float(a.max()))
        for b in points[k + 1:]:
            if (a.min(0) < b.max(0) + 5).all() and (b.min(0) < a.max(0) + 5).all():
                out = min(out, float(np.sqrt(((a[:, None] - b[None]) ** 2).sum(2).min())))
    return out, edge


class Nest(unittest.TestCase):
    def test_shadow(self):
        s, x, y = engine.shadow(shapes.box(10, 6, 3), 0.5)
        self.assertEqual((s.shape, x, y), ((12, 20), 0, 0))
        self.assertTrue(s.all())
        s, _x, _y = engine.shadow(shapes.cylinder(10, 3, 200), 0.1, whole=False)
        self.assertAlmostEqual(float(s.sum()) * 0.01, np.pi * 100, delta=1)

    def test_more_on_the_bed_and_never_too_close(self):
        for tri, before in ((ell(), 9), (shapes.cylinder(15, 5), 25)):
            p = project(tri)
            n, left = nest.arrange(p, p.plates[0], 3.0, fill=True)
            self.assertEqual(left, 0)
            self.assertGreater(n, 1.6 * before)
            self.assertEqual(n, sum(len(i.copies) for i in p.plates[0].items))
            gap, edge = nearest(p)
            self.assertGreater(gap, 2.9)
            self.assertLess(gap, 4.5)
            self.assertGreater(edge, -0.1)
            self.assertEqual(p.problems(p.plates[0]), [])                       # hollows are not taken for a collision

    def test_real_collision_still_seen(self):
        p = project(ell(), 2)
        p.plates[0].items[0].copies = [[60, 60], [75, 75]]                      # one inside the hollow of the other
        self.assertEqual(p.problems(p.plates[0]), [])
        p.plates[0].items[0].copies = [[60, 60], [70, 70]]
        self.assertEqual(p.problems(p.plates[0]), ["a: overlaps another object"])

    def test_several_parts_none_lost(self):
        p = project(ell(), 6)
        p.plates[0].items[0].overrides["wall_count"] = 5
        p.plates[0].items.append(Item("b", p.add_mesh(shapes.cylinder(9, 4)), [[0, 0]] * 10))
        self.assertEqual(nest.arrange(p, p.plates[0]), (16, 0))
        count = {}
        for i in p.plates[0].items:
            count[i.name] = count.get(i.name, 0) + len(i.copies)
            self.assertEqual(i.overrides, {"wall_count": 5} if i.name == "a" else {})
        self.assertEqual(count, {"a": 6, "b": 10})
        self.assertEqual(len({i.id for i in p.plates[0].items}), len(p.plates[0].items))
        self.assertEqual(p.problems(p.plates[0]), [])
        every = np.concatenate([p.geometry(i).reshape(-1, 3)[:, :2] + c for i in p.plates[0].items for c in i.copies])
        np.testing.assert_allclose((every.min(0) + every.max(0)) / 2, [110, 110], atol=0.6)
        # Again: the turned copies are the same parts, nothing is added nor lost.
        self.assertEqual(nest.arrange(p, p.plates[0]), (16, 0))
        r = job.slice_plate(p, p.plates[0])
        self.assertGreater(r.time_s, 0)

    def test_too_many(self):
        p = project(shapes.box(100, 100, 3), 6)
        self.assertEqual(nest.arrange(p, p.plates[0]), (4, 2))
        self.assertIn("a: outside the bed", p.problems(p.plates[0]))
        self.assertEqual(sum(len(i.copies) for i in p.plates[0].items), 6)

    def test_kept_as_they_are(self):
        p = project(ell(), 3)
        nest.arrange(p, p.plates[0], turn=False)
        self.assertEqual([i.rotation for i in p.plates[0].items], [[0.0, 0.0, 0.0]])
        p = project(shapes.box(30, 10, 5), 2)                                   # with a volume attached to a copy
        p.plates[0].items[0].copies = [[60, 60], [150, 150]]
        p.plates[0].items.append(Item("v", p.add_mesh(shapes.box(4, 4, 4)), [[62, 61]], kind="negative"))
        nest.arrange(p, p.plates[0])
        (x, y), (vx, vy) = p.plates[0].items[0].copies[0], p.plates[0].items[1].copies[0]
        self.assertEqual((round(vx - x, 3), round(vy - y, 3)), (2, 1))

    def test_closed_places_and_brim(self):
        p = project(shapes.box(20, 20, 3), 1, brim_width=5.0)
        p.config["printer"]["bed_exclude"] = "0x0,110x0,110x220,0x220"
        n, _left = nest.arrange(p, p.plates[0], fill=True)
        self.assertGreater(n, 8)
        self.assertGreater(min(x for i in p.plates[0].items for x, _y in i.copies), 119.9)
        self.assertGreater(nearest(p)[0], 10.8)
        self.assertEqual(p.problems(p.plates[0]), [])


    def test_fastest_quantity(self):
        """The search tries plates that the usual arrangement cannot make."""
        from slicer import fill
        p = project(ell(50, 12, 1), infill_density=0.0)
        with mock.patch.object(extras, "active", lambda: []):
            before = max(c.copies for c in fill.choices(p, p.plates[0], 20, 60.0, 0.0))
        found = {c.copies: c for c in fill.choices(p, p.plates[0], 20, 60.0, 0.0)}
        self.assertEqual((before, max(found)), (9, 20))
        self.assertEqual(sum(len(i.copies) for i in found[20].items), 20)
        q = project(ell(50, 12, 1))
        q.plates[0].items = found[20].items
        q.meshes.update(p.meshes)
        self.assertEqual(q.problems(q.plates[0]), [])


class Window(WindowCase):
    def test_dialog(self):
        from ui.dialogs import Dialog
        self.add(ell())

        def use(dlg):
            if dlg.error.text() == "":
                dlg.gap.setText("x")
            else:
                self.assertEqual(dlg.error.text(), "Enter a number")
                dlg.gap.setText("2,5")
                dlg.fill.switch.setChecked(True)
            dlg.result_key = "go"
        with mock.patch.object(Dialog, "exec", use):
            self.w.nest()
        n = sum(len(i.copies) for i in self.w.ws.plate.items)
        self.assertGreater(n, 18)
        self.assertEqual(self.messages[-1], f"{n} part(s) on the plate")
        self.assertEqual(extras.load("nest"), {"gap": 2.5, "turn": True})
        self.w.ws.undo()
        self.assertEqual([len(i.copies) for i in self.w.ws.plate.items], [1])


if __name__ == "__main__":
    unittest.main()
