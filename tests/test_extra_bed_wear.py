"""Wear of the bed."""
import re
import unittest

import numpy as np
from extra_window import WindowCase, extras, shapes

bw = extras.ALL["bed_wear"]


class Rules(unittest.TestCase):
    def test_best(self):
        wear = np.zeros((10, 10), int)
        used = np.array([[4, 4], [4, 5], [5, 4], [5, 5]])
        box, bed = (20, 20, 30, 30), (50, 50)
        self.assertEqual(bw.best(wear, used, box, bed), (0.0, 0.0))
        wear[4:6, 4:6] = 3
        dx, dy = bw.best(wear, used, box, bed)
        self.assertEqual(abs(dx) + abs(dy), 10.0)               # as close as possible
        wear[:, :] = 5
        wear[0:2, 8:10] = 0
        self.assertEqual(bw.best(wear, used, box, bed), (20.0, -20.0))
        self.assertNotEqual(bw.best(wear, used, box, bed, [(40, 0, 50, 10)]), (20.0, -20.0))

    def test_moved(self):
        body = ["G21", "G1 X10 Y20.5 E0.1 F600", "G0 Z0.4", ";X10", "EXCLUDE_OBJECT_DEFINE NAME=a_0 CENTER=10,20 POLYGON=[[5,5],[15,5]]", "EXCLUDE_OBJECT_DEFINE RESET=1"]
        self.assertEqual(bw.moved(body, 5, -10), ["G21", "G1 X15 Y10.5 E0.1 F600", "G0 Z0.4", ";X10", "EXCLUDE_OBJECT_DEFINE NAME=a_0 CENTER=15.000,10.000 POLYGON=[[10.000,-5.000],[20.000,-5.000]]",
                                                  "EXCLUDE_OBJECT_DEFINE RESET=1"])
        self.assertIs(bw.moved(body, 0, 0), body)


class Page(WindowCase):
    KEEP = {"bed_wear": {"roam": True}}

    def boxes(self, path):
        """Box printed by each part."""
        out, x, y = [], 0.0, 0.0
        for line in path.read_text().splitlines():
            if line.startswith("; PART "):
                out.append([999, 999, -999, -999])
            if m := re.match(r"G[01] (?:X([\d.-]+))? ?(?:Y([\d.-]+))?", line):
                x, y = float(m[1] or x), float(m[2] or y)
                if out and " E" in line and "E-" not in line:
                    b = out[-1]
                    out[-1] = [min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)]
        return np.array(out)

    def test_series(self):
        w = self.w
        self.add(shapes.box(40, 40, 2))
        w.ws.project.cycles = 9
        self.slice()
        one = w.ws.plate.gcode
        out = self.series()
        boxes = self.boxes(out)
        self.assertEqual(len(boxes), 9)
        self.assertEqual(len({tuple(b) for b in boxes.round(1)}), 9)             # nine places
        self.assertTrue((boxes[:, :2] > 0).all() and (boxes[:, 2:] < 220).all())
        self.assertLess(np.ptp(boxes[:, 2] - boxes[:, 0]), 0.01)
        # Same moves, elsewhere: the extrusion does not change.
        total = sum(float(e) for e in re.findall(r" E(-?[\d.]+)", out.read_text().split("; BODYSTART")[1].split("; BODYEND")[0]))
        self.assertAlmostEqual(total, 9 * sum(float(e) for e in re.findall(r" E(-?[\d.]+)", one.split("; BODYSTART")[1].split("; BODYEND")[0])), delta=0.01)

        w.printer_page.sent.emit(None, out, True, {})
        kept = extras.load("bed_wear")["maps"]["P"]
        self.assertEqual(kept["parts"], 9)
        self.assertLessEqual(max(n for _k, n in kept["cells"]), 3)
        before = [list(c) for c in w.ws.plate.items[0].copies]
        w.place_on_fresh_bed()
        self.assertNotEqual(before, w.ws.plate.items[0].copies)
        self.assertEqual(w.ws.project.problems(w.ws.plate), [])

    def test_not_moved(self):
        w = self.w
        self.add(shapes.box(40, 40, 2))
        w.ws.project.cycles = 3
        w.ws.set_value("series", "layer_gcode", "TIMELAPSE_TAKE_FRAME")
        self.slice()
        boxes = self.boxes(self.series())
        self.assertEqual(len({tuple(b) for b in boxes.round(1)}), 1)

    def test_window(self):
        from unittest import mock

        from ui.dialogs import Dialog
        with mock.patch.object(Dialog, "exec", lambda d: d.roam.switch.setChecked(False)):
            self.w.show_wear()
        self.assertFalse(extras.load("bed_wear")["roam"])


if __name__ == "__main__":
    unittest.main()
