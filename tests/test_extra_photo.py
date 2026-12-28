"""A photo turned into a part."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job
from slicer.project import Item, Project

photo = extras.ALL["photo"]


class Photo(WindowCase):
    def picture(self, gray, name="a.png"):
        from PySide6.QtGui import QImage
        g = np.ascontiguousarray(np.asarray(gray, np.uint8))
        QImage(g.data, g.shape[1], g.shape[0], g.shape[1], QImage.Format.Format_Grayscale8).save(str(self.dir / name))
        return self.dir / name

    def half(self):
        """Black on the left, white on the right, and a black band at the bottom."""
        g = np.full((60, 80), 255)
        g[:, :40] = 0
        g[50:] = 0
        return self.picture(g)

    def test_closed(self):
        rng = np.random.default_rng(0)
        t = 1 + rng.random((7, 9))
        tri = photo.plate(t, 0.5)
        edges = {}
        for a, b, c in np.round(tri, 5).tolist():
            for p, q in ((a, b), (b, c), (c, a)):
                key = tuple(p), tuple(q)
                edges[key] = edges.get(key, 0) + 1
        self.assertTrue(all(n == 1 and edges.get((q, p)) == 1 for (p, q), n in edges.items()))
        t = t[::-1]
        cells = (t[:-1, :-1] + t[1:, 1:]) / 3 + (t[1:, :-1] + t[:-1, 1:]) / 6
        self.assertAlmostEqual(shapes.volume(tri), float(cells.sum()) * 0.25, places=4)        # faces turned outwards

    def test_thickness(self):
        s = photo.Style(thin=0.6, thick=3.0, frame=0.0)
        t = photo.thickness(np.array([[1.0, 0.0, 0.02 ** 0.5]]), s)
        np.testing.assert_allclose(t, [[0.6, 3.0, 1.8]])                           # half the way in light absorbed
        s.lithophane = False
        np.testing.assert_allclose(photo.thickness(np.array([[1.0, 0.0]]), s), [[3.0, 0.6]])

    def test_lithophane_the_right_way(self):
        tri = photo.make(self.half(), photo.Style(width=44, frame=2.0))
        p = tri.reshape(-1, 3)
        size = p.max(0) - p.min(0)
        self.assertAlmostEqual(float(size[0]), 44, delta=0.4)
        self.assertAlmostEqual(float(size[2]), 34, delta=0.6)
        self.assertAlmostEqual(float(size[1]), 3.0, delta=0.01)
        self.assertGreater(shapes.volume(tri), 0)
        flat = p[:, 1].max()                                                       # the back; the picture is in front, y going down
        depth = flat - p[:, 1]
        x, z = p[:, 0] - p[:, 0].min(), p[:, 2] - p[:, 2].min()
        up = (z > 12) & (z < 28)
        self.assertGreater(float(depth[up & (x > 5) & (x < 18)].max()), 2.9)       # black on the left, seen from the front
        front = up & (x > 25) & (x < 40) & (depth > 0.01)
        self.assertLess(float(depth[front].max()), 0.7)
        band = (z > 3) & (z < 6) & (x > 25) & (x < 40) & (depth > 0.01)
        self.assertGreater(float(depth[band].min()), 2.9)                          # its bottom is at the bottom

    def test_printed(self):
        p = Project()
        tri = photo.make(self.half(), photo.Style(width=44, frame=2.0, detail=0.5))
        p.plates[0].items.append(Item("a", p.add_mesh(tri), [[110, 110]], overrides={"infill_density": 100.0}))
        r = job.slice_plate(p, p.plates[0])
        self.assertAlmostEqual(sum(v for k, v in r.volumes.items() if k != "Skirt / brim"), shapes.volume(tri), delta=0.06 * shapes.volume(tri))
        self.assertEqual(r.damaged, [])

    def test_dialog(self):
        from ui.dialogs import Dialog
        path = self.half()

        def use(dlg):
            if not hasattr(dlg, "again"):
                dlg.again = True
                dlg.result_key = "add"
                return
            self.assertEqual(dlg.error.text(), "Choose a photo first")
            dlg.path = path
            dlg.fields["width"].setText("50")
            dlg.fields["detail"].setText("1")
            dlg.result_key = "add"
        with mock.patch.object(Dialog, "exec", use):
            self.w.photo_part()
        item = self.w.ws.plate.items[0]
        self.assertEqual((item.name, item.overrides), ("a", {"infill_density": 100.0}))
        self.assertAlmostEqual(float(self.w.ws.project.size(item)[0]), 50, delta=1.1)


if __name__ == "__main__":
    unittest.main()
