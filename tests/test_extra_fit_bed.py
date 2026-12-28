"""Parts larger than the bed, and the size of a part in simple mode."""
import time
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, shapes

from slicer import joints, split

LIMITS = (214.0, 214.0, 249.0)


def volume(tri):
    t = tri.astype(float)
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


class Split(unittest.TestCase):
    def cut(self, tri, **over):
        o = {"kind": "dowel", "size": 6.0, "depth": 8.0, "gap": 0.2, **over}
        return split.split(tri, split.plan(tri, LIMITS, **o))

    def test_every_piece_fits(self):
        for name, tri in (("beam", shapes.box(500, 60, 40)), ("plate", shapes.box(400, 300, 12)), ("tube", shapes.tube(140, 125, 300)), ("ball", shapes.sphere(130, 60))):
            with self.subTest(name=name):
                p = self.cut(tri)
                size = np.ptp(tri.reshape(-1, 3), 0)
                self.assertEqual(len(p.pieces), int(np.prod(split.counts(size, LIMITS))))
                for _rank, t in p.pieces:
                    self.assertTrue(split.fits(np.ptp(t.reshape(-1, 3), 0), LIMITS))
                hole = 2 * np.pi * 3.2 ** 2 * 8.2
                self.assertGreater(p.pins, 0)
                self.assertAlmostEqual(sum(volume(t) for _r, t in p.pieces), volume(tri) - p.pins * hole, delta=0.0005 * volume(tri) + 6 * p.pins)

    def test_pins_face_each_other_and_stay_out_of_the_other_cuts(self):
        p = self.cut(shapes.box(400, 400, 30))
        self.assertEqual(p.cuts[2], [])
        self.assertGreaterEqual(p.pins, 6)
        for t in (t for _r, t in p.pieces):                       # closed, so nothing was cut through a hole
            _q, idx = np.unique(np.round(t.reshape(-1, 3), 3), axis=0, return_inverse=True)
            idx = idx.reshape(-1, 3)
            n = int(idx.max()) + 1
            e = np.concatenate([idx[:, [0, 1]], idx[:, [1, 2]], idx[:, [2, 0]]])
            e = e[e[:, 0] != e[:, 1]]
            self.assertTrue(np.array_equal(np.sort(e[:, 0] * n + e[:, 1]), np.sort(e[:, 1] * n + e[:, 0])))

    def test_too_thin_for_a_pin(self):
        p = self.cut(shapes.box(400, 60, 3))
        self.assertEqual((p.pins, p.bare, len(p.pieces)), (0, 1, 2))

    def test_the_cut_goes_where_the_pins_hold(self):
        """Thick at the middle but for a slot of 6 mm: the plane slides beside it."""
        tri = shapes.join(shapes.box(147, 40, 30), shapes.box(147, 40, 30, (153, 0, 0)), shapes.box(300, 40, 4))
        p = self.cut(tri)
        self.assertGreater(abs(p.cuts[0][0] - 150), 3)
        self.assertEqual(p.pins, 2)

    def test_turned(self):
        self.assertEqual(split.turned(shapes.box(200, 100, 20), LIMITS), 0)
        self.assertEqual(split.turned(shapes.box(100, 230, 20), (240, 200, 200)), 90)
        a = split.turned(shapes.box(270, 20, 20), LIMITS)
        self.assertTrue(30 < a < 60)
        self.assertIsNone(split.turned(shapes.box(330, 20, 20), LIMITS))
        self.assertIsNone(split.turned(shapes.box(20, 20, 300), LIMITS))

    def test_kinds(self):
        beam = shapes.box(300, 40, 40)
        self.assertGreater(sum(volume(t) for _r, t in self.cut(beam, kind="plug").pieces), 0.999 * volume(beam) - 200)
        self.assertEqual(self.cut(beam, kind="none").pins, 0)
        self.assertEqual(len(split.split(beam, split.plan(beam, LIMITS, wanted=(4, 1, 1))).pieces), 4)
        self.assertAlmostEqual(np.ptp(joints.rod("round", 6, 8)[:, :, 0]), 16, 3)


class Bed(WindowCase):
    def answer(self, key, seen):
        def use(d):
            seen.append(d)
            end = time.time() + 30
            while d.plan is None:
                self.app.processEvents()
                time.sleep(0.005)
                self.assertLess(time.time(), end)
            d.result_key = key
            d.done(0)
        return mock.patch("ui.dialogs.Dialog.exec", use)

    def add_large(self, key, tri):
        seen = []
        with self.answer(key, seen):
            self.add(tri, "Arm")
            self.wait(lambda: seen)
            self.app.processEvents()
        return seen[0]

    def test_cut_when_added(self):
        self.add_large("cut", shapes.box(500, 60, 40))
        ws = self.w.ws
        found = [(i.name, len(i.copies)) for p in ws.project.plates for i in p.items]
        self.assertEqual(sorted(n for n, _c in found), ["Arm 1/3", "Arm 2/3", "Arm 3/3", "Arm dowel"])
        self.assertEqual(dict(found)["Arm dowel"], 4)
        for p in ws.project.plates:
            self.assertEqual(ws.project.problems(p), [])
        ids = [i.id for p in ws.project.plates for i in p.items]
        self.assertEqual(len(ids), len(set(ids)))
        ws.undo()
        self.assertEqual([i.name for p in ws.project.plates for i in p.items], ["Arm"])

    def test_shrink_turn_leave(self):
        d = self.add_large("shrink", shapes.box(500, 60, 40))
        ws = self.w.ws
        self.assertAlmostEqual(d.scale, 42.8, 1)
        self.assertEqual(ws.project.problems(ws.plate), [])
        self.add_large("leave", shapes.box(500, 60, 40))
        self.assertEqual(len(ws.plate.items), 2)

    def test_turn(self):
        self.add_large("turn", shapes.box(270, 20, 20))
        ws = self.w.ws
        self.assertEqual(ws.project.problems(ws.plate), [])
        self.assertEqual(len(ws.plate.items), 1)

    def test_size_in_simple_mode(self):
        self.w.settings_page.set_level("simple")
        item = self.add(shapes.box(40, 20, 10))
        panel, ws = self.w.prepare_page.simple, self.w.ws
        panel.refresh()
        self.assertEqual((panel.scale.text(), panel.longest.text(), panel.whole.text()), ("100", "40", "40.0 × 20.0 × 10.0 mm"))

        def write(field, text):
            field.setText(text)
            field.setModified(True)
            field.editingFinished.emit()
            panel.refresh()
        write(panel.scale, "150")
        self.assertTrue(np.allclose(ws.project.size(item), [60, 30, 15]))
        write(panel.longest, "80")
        self.assertTrue(np.allclose(ws.project.size(item), [80, 40, 20]))
        self.assertEqual(panel.scale.text(), "200")
        write(panel.scale, "abc")
        self.assertEqual((panel.scale.text(), self.messages[-1]), ("200", "Invalid value"))
        self.assertTrue(panel.large.isHidden())
        write(panel.longest, "300")
        self.assertFalse(panel.large.isHidden())
        seen = []
        with self.answer("shrink", seen):
            panel.large.click()
        self.assertEqual(ws.project.problems(ws.plate), [])
        self.assertTrue(panel.large.isHidden() or not panel.refresh())


if __name__ == "__main__":
    unittest.main()
