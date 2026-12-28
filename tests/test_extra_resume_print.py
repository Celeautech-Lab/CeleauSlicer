"""The rest of a print that stopped."""
import re
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job, profiles
from slicer.project import Item, Project

x = extras.ALL["resume_print"]


def sliced(firmware="klipper", **printer):
    p = Project({"printer": {**profiles.printer(firmware, "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), **printer}, "process": {"brim_width": 4}})
    p.plates[0].items = [Item("a", p.add_mesh(shapes.box(15, 15, 10)), [[60, 60], [140, 140]])]
    job.slice_plate(p, p.plates[0])
    return p.plates[0].gcode, p.plate_config(p.plates[0])


def moves(lines):
    """(x, y, z, e) after every move, absolute, starting nowhere."""
    at, relative, out = {"X": np.nan, "Y": np.nan, "Z": np.nan}, False, []
    for line in lines:
        if line in ("G90", "G91"):
            relative = line == "G91"
        if m := re.match(r"(?:G92|SET_KINEMATIC_POSITION) Z=?([\d.]+)", line):
            at["Z"] = float(m[1])
        if line[:3] in ("G0 ", "G1 "):
            v = {a: float(b) for a, b in x.AXIS.findall(line)}
            for k in "XYZ":
                if k in v:
                    at[k] = at[k] + v[k] if relative else v[k]
            out.append((at["X"], at["Y"], at["Z"], v.get("E", 0.0)))
    return np.array(out)


class Rest(unittest.TestCase):
    def test_layers(self):
        g, _c = sliced()
        rows = x.layers(g)
        self.assertEqual(len(rows), 50)
        self.assertEqual(rows[10][1:], (2.0, 2.2))
        self.assertEqual([x.first_layer(rows, h) for h in (2.0, 2.05, 1.92, 2.12, 9.75, 9.95, 0.02)], [10, 10, 10, 11, 49, None, 0])

    def test_goes_on_in_place(self):
        for firmware in ("klipper", "marlin"):
            for lost in (False, True):
                with self.subTest(firmware=firmware, lost=lost):
                    g, c = sliced(firmware)
                    text = x.rest(g, 4.03, c, lost)
                    lines, old = text.splitlines(), g.splitlines()
                    start = x.layers(g)[20][0]
                    self.assertEqual(lines[lines.index("; BODYSTART") + 1:], old[start:])
                    head = lines[:lines.index("; BODYSTART")]
                    self.assertEqual("G28 X Y" in head, lost)
                    self.assertFalse(any(re.fullmatch(r"G28( Z)?", line) for line in head))
                    self.assertEqual(sum(line.startswith(("SET_KINEMATIC_POSITION", "G92 Z")) for line in head), int(lost))
                    if lost:
                        self.assertLess(head.index("G1 Z5 F300"), head.index("G28 X Y"))
                        self.assertIn("SET_KINEMATIC_POSITION Z=4.000" if firmware == "klipper" else "G92 Z4.000", head)
                    self.assertTrue(any(line.startswith("M106") for line in head))
                    m = moves(lines)
                    low = m[~np.isnan(m[:, 2])]
                    self.assertGreaterEqual(low[:, 2].min(), 4.199 if not lost else 4.0)
                    if firmware == "klipper":
                        self.assertEqual(sum(line.startswith("EXCLUDE_OBJECT_DEFINE NAME") for line in head), 2)
                    # The filament is where the rest of the file expects it: what is pushed after is the same.
                    a, b = (sum(float(e) for e in re.findall(r"^G[01] .*?E(-?[\d.]+)", "\n".join(t), re.M)) for t in (head[head.index("G92 E0") + 2:], old[old.index("; BODYSTART"):start]))
                    self.assertAlmostEqual(a, min(0, self.balance(old, start, c)), 3)
                    self.assertLessEqual(a, 0)
                    self.assertGreater(b, 0)

    @staticmethod
    def balance(old, start, c):
        e, body = -c["retraction_length"], old.index("; BODYSTART")
        for line in old[body:start]:
            if line[:3] in ("G0 ", "G1 ") and (m := re.search(r"E(-?[\d.]+)", line)):
                v = float(m[1])
                e = min(0.0, e + v) if v < 0 or e < 0 else 0.0
        return e

    def test_nothing_left(self):
        g, c = sliced()
        with self.assertRaisesRegex(ValueError, "Nothing is left"):
            x.rest(g, 9.98, c, False)


class ResumeWindow(WindowCase):
    def test_both_ways(self):
        from PySide6.QtWidgets import QFileDialog
        self.add(shapes.cylinder(10, 20), "Post")
        self.w.resume_print()
        self.assertEqual(self.messages[-1], "Slice the plate first")
        self.slice()

        def glue(d):
            d.field.setValue(8)
            self.assertIn("The safest way", d.more.text())
            d.result_key = "ok"

        def lost(d):
            d.field.setValue(8.05)
            d.ways["lost"].setChecked(True)
            self.assertIn("Starts with layer 41 of 100, from 8 to 8.2 mm.", d.said.text())
            self.assertIn("enable_force_move", d.more.text())
            d.result_key = "ok"
        with mock.patch("ui.dialogs.Dialog.exec", lost), mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.dir / "rest.gcode"), "")):
            self.w.resume_print()
        self.assertIn("; resumed at 8 mm, layer 41 of 100", (self.dir / "rest.gcode").read_text())
        with mock.patch("ui.dialogs.Dialog.exec", glue):
            self.w.resume_print()
        ws = self.w.ws
        self.assertEqual(len(ws.project.plates), 2)
        self.assertAlmostEqual(float(ws.project.size(ws.project.plates[1].items[0])[2]), 12, 3)
        self.assertEqual(ws.project.problems(ws.project.plates[1]), [])


if __name__ == "__main__":
    unittest.main()
