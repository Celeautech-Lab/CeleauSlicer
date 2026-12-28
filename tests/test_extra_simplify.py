"""Fewer triangles for the same shape."""
import time
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import engine
from slicer.project import Item, Project

simplify = extras.ALL["simplify"].simplify


def finer(tri, times):
    for _ in range(times):
        m = [(tri[:, i] + tri[:, (i + 1) % 3]) / 2 for i in range(3)]
        tri = np.concatenate([np.stack(x, 1) for x in ((tri[:, 0], m[0], m[2]), (m[0], tri[:, 1], m[1]), (m[2], m[1], tri[:, 2]), (m[0], m[1], m[2]))])
    return tri.astype(np.float32)


def open_edges(tri):
    _p, idx = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0, return_inverse=True)
    idx = idx.reshape(-1, 3)
    n = int(idx.max()) + 1
    e = np.concatenate([idx[:, [0, 1]], idx[:, [1, 2]], idx[:, [2, 0]]])
    return int((np.sort(e[:, 0] * n + e[:, 1]) != np.sort(e[:, 1] * n + e[:, 0])).sum())


class Simplify(unittest.TestCase):
    def test_flat_faces_cost_nothing(self):
        out = engine.simplify(finer(shapes.box(20, 30, 10), 4), 0.001)
        self.assertLess(len(out), 40)
        self.assertAlmostEqual(shapes.volume(out), 6000, 1)
        self.assertEqual(open_edges(out), 0)
        p = out.reshape(-1, 3)
        self.assertTrue(np.allclose([p.min(0), p.max(0)], [[0, 0, 0], [20, 30, 10]]))

    @staticmethod
    def off(tri, middle):
        """Largest distance between points of the surface and the sphere."""
        w = np.random.default_rng(1).dirichlet((1, 1, 1), len(tri) * 4)
        return abs(np.linalg.norm((np.repeat(tri, 4, 0) * w[:, :, None]).sum(1) - middle, axis=1) - 20).max()

    def test_the_difference_is_bounded(self):
        ball = shapes.sphere(20, 160)
        ball -= ball.reshape(-1, 3).mean(0).astype(np.float32)
        middle = (ball.reshape(-1, 3).min(0) + ball.reshape(-1, 3).max(0)) / 2
        last = len(ball)
        for tolerance in (0.01, 0.05, 0.2):
            out = engine.simplify(ball, tolerance)
            self.assertLess(len(out), last)
            last = len(out)
            self.assertEqual(open_edges(out), 0)
            self.assertLess(self.off(out, middle), 1.3 * tolerance + self.off(ball, middle))

    def test_holes_and_separate_shells(self):
        two = np.concatenate([finer(shapes.tube(10, 5, 20), 2), finer(shapes.box(5, 5, 5, (40, 0, 0)), 3)])
        out = engine.simplify(two, 0.01)
        self.assertLess(len(out), 0.1 * len(two))
        self.assertAlmostEqual(shapes.volume(out) / shapes.volume(two), 1, 3)
        self.assertEqual(open_edges(out), 0)

    def test_number_of_triangles(self):
        self.assertAlmostEqual(len(engine.simplify(shapes.sphere(20, 100), 3.0, 600)), 600, delta=2)

    def test_open_mesh_keeps_its_edge(self):
        sheet = finer(shapes.box(20, 20, 1)[:2], 4)
        out = engine.simplify(sheet, 0.01)
        a, b = sheet.reshape(-1, 3), out.reshape(-1, 3)
        self.assertTrue(np.allclose([a.min(0), a.max(0)], [b.min(0), b.max(0)]))

    def test_scale_and_bodies(self):
        p = Project()
        ball = shapes.sphere(20, 100)
        item = Item("a", p.add_mesh(np.concatenate([ball, ball + np.float32([60, 0, 0])])), [[100, 100]], bodies=[["x", len(ball), 0], ["y", len(ball), 1]])
        tri, bodies = simplify(p, item, 0.05)
        self.assertEqual([b[0] for b in bodies], ["x", "y"])
        self.assertEqual(sum(b[1] for b in bodies), len(tri))
        item.scale = [10.0] * 3                                  # larger: the same difference asks for more triangles
        self.assertGreater(len(simplify(p, item, 0.05)[0]), 1.5 * len(tri))


class SimplifyWindow(WindowCase):
    def test_dialog(self):
        item = self.add(finer(shapes.box(20, 20, 20), 4))
        size = self.w.ws.project.size(item)
        self.w.prepare_page.select_all()

        def use(d):
            end = time.time() + 20
            while not any(b.text() == "Simplify" and b.isEnabled() for b in d.findChildren(type(d.buttons.itemAt(1).widget()))):
                self.app.processEvents()
                time.sleep(0.01)
                self.assertLess(time.time(), end)
            d.result_key = "simplify"
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.simplify_mesh()
        self.assertLess(len(self.w.ws.project.meshes[item.mesh]), 40)
        self.assertTrue(np.allclose(self.w.ws.project.size(item), size))


if __name__ == "__main__":
    unittest.main()
