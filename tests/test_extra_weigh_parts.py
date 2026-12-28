"""Masses of printed parts."""
import math
import unittest
from unittest import mock

from extra_window import WindowCase, extras, shapes

from slicer import job
from slicer.project import Item, Project

x = extras.ALL["weigh_parts"]


class Weigh(unittest.TestCase):
    def test_predicted(self):
        """A solid cube weighs its volume; supports, brim and flow ratio."""
        for flow in (1.0, 0.95):
            p = Project({"process": {"infill_density": 100, "brim_width": 5}, "filament": {"flow_ratio": flow, "filament_density": 1.24}})
            p.plates[0].items = [Item("a", p.add_mesh(shapes.box(20, 20, 20)), [[60, 60], [120, 120]])]
            r = job.slice_plate(p, p.plates[0])
            self.assertAlmostEqual(x.predicted(p, p.plates[0], r) / (2 * 8 * 1.24), 1, delta=0.02)
            self.assertLess(x.predicted(p, p.plates[0], r) * flow, job.total_grams(p, p.plates[0], p.plate_config(p.plates[0]), r))

    def test_flow(self):
        true, ratio = 1.04, 0.98                                 # the head pushes 4 % too much
        for _ in range(3):                                       # weighing again changes nothing more
            ratio = x.flow(ratio, 10.0, 10.0 * ratio * true)
            self.assertAlmostEqual(ratio * true, 1.0)

    def test_study(self):
        s = x.study([12.3, 12.31, 12.29, 11.2, 12.3, 12.32])
        self.assertEqual([k for k, _d in s["odd"]], [4])
        self.assertAlmostEqual(s["odd"][0][1], -0.09, 2)
        self.assertEqual(s["drift"], 0)
        s = x.study([12.0 - 0.03 * k for k in range(10)])
        self.assertAlmostEqual(s["drift"], -0.27 / 11.865, 3)
        self.assertEqual(x.study([5.0])["spread"], 0)
        self.assertEqual(x.study([12.3, 12.33, 12.28, 12.31, 12.29])["drift"], 0)          # noise of the scale

    def test_text(self):
        self.assertEqual(x.parse("12,31 12.35\n12.28; 12,4, abc -2"), [12.31, 12.35, 12.28, 12.4])


class WeighWindow(WindowCase):
    def test_flow_ratio(self):
        item = self.add(shapes.box(20, 20, 20))
        self.w.weigh_parts()
        self.assertEqual(self.messages[-1], "Slice the plate first")
        self.w.ws.set_copies(item, 2)
        self.slice()
        whole = x.predicted(self.w.ws.project, self.w.ws.plate, self.w.ws.result(self.w.ws.plate))

        def use(d):
            d.edit.setPlainText(f"{whole:.3f}")                    # one part cannot weigh as much as two
            self.assertIsNone(d.found)
            self.assertIn("not a matter of flow ratio", d.said.text())
            d.edit.setPlainText(f"{whole / 2 * 1.05:.3f}")
            self.assertAlmostEqual(d.found, 1 / 1.05, 2)
            d.result_key = "use"
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.weigh_parts()
        self.assertTrue(math.isclose(self.w.ws.project.config["filament"]["flow_ratio"], 1 / 1.05, abs_tol=0.002))
        self.assertIn(self.w.ws.plate.id, extras.load("weigh_parts"))


if __name__ == "__main__":
    unittest.main()
