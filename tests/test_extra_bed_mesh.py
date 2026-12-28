"""Flatness of the bed."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras

bm = extras.ALL["bed_mesh"]
Y, X = np.mgrid[0:1:5j, 0:1:7j]


class Judge(unittest.TestCase):
    def test_tilt_and_warp(self):
        q = bm.judge(0.4 * X)
        self.assertAlmostEqual(q["tilt"], 0.4)
        self.assertAlmostEqual(q["rest"], 0.0)
        self.assertTrue(q["high"].endswith("right") and q["low"].endswith("left"))
        q = bm.judge(0.3 * (4 * (X - 0.5) ** 2 + 4 * (Y - 0.5) ** 2) / 2)
        self.assertLess(q["tilt"], 0.01)
        self.assertGreater(q["rest"], 0.25)
        self.assertEqual(q["low"], "middle centre")
        self.assertEqual(bm.judge(-Y)["high"][:5], "front")

    def test_read(self):
        good = {"status": {"bed_mesh": {"mesh_min": [10, 10], "mesh_max": [200, 210], "probed_matrix": (0.1 * X).tolist()}}}
        self.assertEqual(bm.read(good)[1:], (10.0, 10.0, 200.0, 210.0))
        for bad in (None, {}, {"status": {"bed_mesh": {"probed_matrix": [[]]}}}, {"status": {"bed_mesh": {"probed_matrix": [[1, 2], [3]], "mesh_min": [0, 0], "mesh_max": [1, 1]}}}):
            self.assertIsNone(bm.read(bad))


class Window(WindowCase):
    def test_dialog(self):
        from PySide6.QtWidgets import QLabel
        from ui.dialogs import Dialog
        seen = []
        with mock.patch.object(Dialog, "exec", lambda d: seen.append([x.text() for x in d.findChildren(QLabel)])):
            self.w.show_mesh((0.4 * X, 10.0, 10.0, 200.0, 210.0))
            self.w.show_mesh(None)
        self.assertIn("0.400 mm between the highest and the lowest point", seen[0])
        self.assertTrue(any("Mostly tilted" in t for t in seen[0]))
        self.assertTrue(any("no bed mesh" in t for t in seen[1]))


if __name__ == "__main__":
    unittest.main()
