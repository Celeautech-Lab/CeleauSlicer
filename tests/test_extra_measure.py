"""Measures on a part."""
import math
import unittest

import numpy as np
from extra_window import WindowCase, extras, shapes

ms = extras.ALL["measure"]


def turned(tri, a=30, b=20):
    a, b = math.radians(a), math.radians(b)
    m = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    return np.asarray(tri, float) @ m.T, m


def at(tri, where, facing=None):
    """The feature of the triangle nearest to a point, turned to a given side."""
    c = tri.mean(1)
    d = np.linalg.norm(c - where, axis=1)
    if facing is not None:
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        d = d + 1000 * (n @ facing < 0.9)
    k = int(np.argmin(d))
    return ms.feature(tri, ms.neighbours(tri), k, c[k])


class Features(unittest.TestCase):
    def test_hole_shaft_and_faces(self):
        for turn in ((0, 0), (30, 20)):
            tri, m = turned(shapes.tube(15, 2.6, 8, 48), *turn)
            hole, shaft = at(tri, m @ [2.6, 0, 4]), at(tri, m @ [15, 0, 4])
            self.assertEqual((hole.kind, round(2 * hole.radius, 2)), ("hole", 5.2))
            self.assertEqual((shaft.kind, round(2 * shaft.radius, 2)), ("shaft", 30.0))
            np.testing.assert_allclose(abs(hole.way @ m[:, 2]), 1, atol=1e-6)
            self.assertEqual(ms.between(hole, shaft)[0], "Between the axes: 0.00 mm")
            top, low = at(tri, m @ [9, 0, 8], m[:, 2]), at(tri, m @ [9, 0, 0], -m[:, 2])
            self.assertEqual((top.kind, low.kind), ("plane", "plane"))
            self.assertEqual(ms.between(top, low)[0], "Between the faces: 8.00 mm")
            self.assertEqual(ms.name(hole), "Hole Ø 5.20 mm")

    def test_box(self):
        tri = np.asarray(shapes.box(30, 20, 10), float)
        a, b, c = at(tri, [15, 10, 10], [0, 0, 1]), at(tri, [0, 10, 5], [-1, 0, 0]), at(tri, [30, 10, 5], [1, 0, 0])
        self.assertEqual(ms.between(b, c)[0], "Between the faces: 30.00 mm")
        self.assertEqual(ms.between(a, b)[0], "Angle: 90.0°")
        self.assertRegex(ms.between(b, c)[-1], r"^Between the points: \d+\.\d\d mm \(X 30\.00, ")
        self.assertEqual(len(a.lines), 4)

    def test_axis_to_face_and_two_holes(self):
        plate = np.concatenate([np.asarray(shapes.tube(6, 2, 5, 40), float), np.asarray(shapes.tube(6, 1.5, 5, 40), float) + [25, 0, 0], np.asarray(shapes.box(3, 20, 5), float) + [40, 0, 0]])
        one, two = at(plate, [2, 0, 2.5]), at(plate, [26.5, 0, 2.5])
        self.assertEqual(ms.between(one, two)[0], "Between the axes: 25.00 mm")
        face = at(plate, [40, 10, 2.5], [-1, 0, 0])
        self.assertEqual(ms.between(one, face)[0], "From the axis to the face: 40.00 mm")
        self.assertEqual(ms.between(face, one)[0], "From the axis to the face: 40.00 mm")

    def test_not_a_cylinder(self):
        ball = np.asarray(shapes.sphere(10, 48), float)
        self.assertEqual(at(ball, [10, 0, 0]).kind, "face")
        cone = np.asarray(shapes.lathe([(0, 0), (10, 0), (5, 10), (0, 10)], 48), float)
        self.assertNotIn(at(cone, [7.5, 0, 5]).kind, ("hole", "shaft"))


class Window(WindowCase):
    def test_clicks(self):
        from PySide6.QtCore import QPointF
        self.add(shapes.tube(15, 4, 8, 48))
        view, box = self.w.prepare_page.view, self.w.measure_box
        self.assertTrue(box.isHidden())
        self.w.measure()
        self.assertEqual(box.text.text(), "Click a face or a hole")
        o = view.objects[0]
        c = o[2].astype(float).mean(1) + o[3:6]
        inner = int(np.argmin(np.hypot(c[:, 0] - o[3], c[:, 1] - o[4]) + 100 * (abs(c[:, 2] - 4) > 2)))
        view.on_click(((o[0], o[1]), None, c[inner], inner), QPointF(-100, -100))
        self.assertEqual(box.text.text(), "Hole Ø 8.00 mm")
        self.assertGreater(len(view.marks), 60)
        outer = int(np.argmax(np.hypot(c[:, 0] - o[3], c[:, 1] - o[4]) - 100 * (abs(c[:, 2] - 4) > 2)))
        view.on_click(((o[0], o[1]), None, c[outer], outer), QPointF(-100, -100))
        self.assertTrue(box.text.text().startswith("Between the axes: 0.00 mm\nBetween the points: "))
        self.w.prepare_page.tool["paint"].click()           # another tool takes over
        self.assertIsNone(view.on_click)
        self.assertEqual((view.marks, box.isHidden()), ([], True))


if __name__ == "__main__":
    unittest.main()
