"""Layer height drawn by hand."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job, profiles, schema
from slicer.project import Item, Project

drawn = extras.ALL["drawn_layers"]


def project(tri, own="", **process):
    p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "process": {"skirt_loops": 0, **process}})
    p.plates[0].items = [Item("part", p.add_mesh(tri), [[110.0, 110.0]], overrides={"layer_profile": own} if own else {})]
    return p


def heights(p):
    z = np.array([row[0] for row in job.slice_plate(p, p.plates[0]).layers], float)
    return z, np.diff(z, prepend=0)


class Drawn(unittest.TestCase):
    PROFILE = "0:0.3;8:0.3;12:0.1;20:0.1"

    def test_the_engine_follows_it(self):
        z, h = heights(project(shapes.box(20, 20, 20), self.PROFILE))
        self.assertAlmostEqual(h[0], 0.2, 3)                                  # first layer: its own setting
        self.assertTrue(np.allclose(h[(z > 0.6) & (z < 7.9)], 0.3, atol=2e-3))
        self.assertTrue(np.allclose(h[(z > 12.4) & (z < 19.8)], 0.1, atol=2e-3))
        mid = h[(z > 8.5) & (z < 11.8)]
        self.assertTrue((np.diff(mid) < 0).all())
        self.assertAlmostEqual(z[-1], 20, delta=0.06)

    def test_the_window_counts_the_same_layers(self):
        points = drawn.parse(self.PROFILE)
        at = np.linspace(0, 20, 401)
        z, h = heights(project(shapes.box(20, 20, 20), self.PROFILE))
        mine = drawn.layers(at, np.interp(at, *zip(*points)), 0.2)
        self.assertEqual(len(mine), len(h))
        self.assertTrue(np.allclose(mine, h, atol=2e-3))

    def test_raft_below(self):
        z, h = heights(project(shapes.box(20, 20, 20), self.PROFILE, raft_layers=2))
        up = 0.2 * 2 + 0.2
        self.assertTrue(np.allclose(h[(z > up + 0.4) & (z < up + 7.9)], 0.3, atol=2e-3))
        self.assertTrue(np.allclose(h[(z > up + 12.4)], 0.1, atol=2e-3))
        self.assertAlmostEqual(z[-1], 20 + up, delta=0.06)

    def test_only_this_object(self):
        p = project(shapes.box(10, 10, 6), "0:0.1;6:0.1")
        p.plates[0].items += [Item("b", p.add_mesh(shapes.box(10, 10, 6)), [[60.0, 60.0]])]
        self.assertTrue(p.own_layers(p.plates[0]))
        r = job.slice_plate(p, p.plates[0])
        m = r.moves[r.moves[:, 9] < 8]
        a, b = (np.unique(np.round(m[abs(m[:, 0] - x) < 6][:, 5], 3)) for x in (110, 60))
        self.assertGreater(len(a), 1.8 * len(b))

    def test_several_filaments_share_it(self):
        p = project(shapes.box(10, 10, 6), "0:0.1;6:0.1")
        self.assertEqual(schema.layer_span(p.item_config(p.plates[0], p.plates[0].items[0])), (0.1, 0.1))

    def test_text(self):
        z = np.linspace(0, 30, 401)
        h = 0.2 + 0.1 * np.sin(z / 5)
        text = drawn.text_of(z, h)
        back = np.interp(z, *zip(*drawn.parse(text)))
        self.assertLess(abs(back - h).max(), 0.0022)
        self.assertLess(text.count(";"), 60)
        self.assertEqual(drawn.parse("rubbish"), [])
        self.assertEqual(drawn.parse(""), [])

    def test_slopes(self):
        z, ball = np.linspace(0, 20, 401), shapes.sphere(10)
        ball[:, :, 2] -= ball[:, :, 2].min()
        h = drawn.from_slopes(ball, z, 0.06, 0.32, 0.08)
        self.assertAlmostEqual(h[200], 0.32, 2)
        self.assertLess(h[390], 0.12)

    def test_does_nothing_by_default(self):
        self.assertIn("layer_profile", schema.QUIET_KEYS)
        self.assertEqual(schema.BY_KEY["layer_profile"].default, "")


class DrawnWindow(WindowCase):
    def test_draw(self):
        item = self.add(shapes.box(20, 20, 20))
        self.w.prepare_page.select_all()

        def use(dlg):
            s = dlg.strip
            s.resize(430, 440)
            s.pull(10.0, 190.0)
            dlg.result_key = "use"
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.draw_layers()
        points = drawn.parse(item.overrides["layer_profile"])
        self.assertAlmostEqual(min(h for _, h in points), 0.06, 2)
        self.assertAlmostEqual(points[0][1], 0.2, 2)


if __name__ == "__main__":
    unittest.main()
