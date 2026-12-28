"""Filament of any diameter, or pellets."""
import json
import math
import re
import unittest
from unittest import mock

from extra_window import WindowCase, extras, shapes

from slicer import job, machine_file, multi, profiles, schema
from slicer.project import Item, Project

feed = extras.ALL["feed"]


def pushed(text: str) -> float:
    """Units of E of the printed body, retractions left out."""
    body = text.split("; BODYSTART", 1)[-1].split("; BODYEND")[0]
    return sum(float(e) for e in re.findall(r"^G1 (?:X\S+ ?|Y\S+ ?|Z\S+ ?)+E(\d[\d.]*)", body, re.M))


def part(p, tri, at, slot=0):
    p.plates[0].items.append(Item("part", p.add_mesh(tri), slot=slot, copies=[list(at)]))


def made(printer=None, filament=None):
    p = Project({"printer": {**profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), **(printer or {})}, "filament": filament or {}})
    part(p, shapes.box(20, 20, 6), (110.0, 110.0))
    return p, p.plates[0], job.slice_plate(p, p.plates[0])


class Feed(unittest.TestCase):
    def test_which_diameter(self):
        for printer, own, used in ((0.0, 1.75, 1.75), (0.0, 2.85, 2.85), (2.85, 1.75, 2.85), (2.85, 2.9, 2.9), (1.75, 1.72, 1.72), (1.75, 2.85, 1.75), (4.0, 1.75, 4.0)):
            self.assertEqual(feed.settled({"feed": "filament", "feed_diameter": printer, "filament_diameter": own})["filament_diameter"], used)
        c = feed.settled({"feed": "pellets", "feed_volume": 1.0, "filament_diameter": 1.75, "feed_diameter": 1.75})
        self.assertAlmostEqual(feed.area(c["filament_diameter"]), 1.0)
        self.assertAlmostEqual(feed.area(1.75), feed.LIKE_175, 3)

    def test_same_matter_for_every_head(self):
        """The volume printed and the mass never depend on what feeds the head."""
        p, plate, r = made()
        volume, grams = pushed(plate.gcode) * feed.area(1.75), job.total_grams(p, plate, p.plate_config(plate), r)
        self.assertGreater(volume, 500)
        for printer, unit in (({"feed_diameter": 2.85}, feed.area(2.85)), ({"feed_diameter": 6.0}, feed.area(6)), ({"feed": "pellets", "feed_volume": 1.0}, 1.0), ({"feed": "pellets", "feed_volume": 12.5}, 12.5)):
            q, other, r = made(printer)
            self.assertAlmostEqual(pushed(other.gcode) * unit / volume, 1, 2)
            self.assertAlmostEqual(job.total_grams(q, other, q.plate_config(other), r) / grams, 1, 2)
            self.assertAlmostEqual(float(re.search(r"^; filament_diameter = (\S+)", other.gcode, re.M)[1]), feed.diameter(unit), 3)
            self.assertAlmostEqual(float(re.search(r"^; filament used \[g\] = (\S+)", other.gcode, re.M)[1]) / grams, 1, 2)

    def test_what_is_said(self):
        p, plate, _r = made({"feed": "pellets", "feed_volume": 1.0})
        self.assertEqual(feed.problems(p, plate), [])
        said = feed.facts(p, plate, None)
        self.assertIn("Pellets: 1 mm³ per unit of E, counted like a filament of 1.128 mm", said)
        self.assertIn("Klipper: filament_diameter must be 1.128 in [extruder]", said)
        self.assertTrue(any(s.startswith("Flow limited to 11 mm³/s") for s in said))
        p.config["filament"]["max_volumetric_speed"] = 180.0
        self.assertFalse(any(s.startswith("Flow limited") for s in feed.facts(p, plate, None)))
        p, plate, _r = made({"feed_diameter": 1.75}, {"filament_diameter": 2.85})
        self.assertEqual(len(feed.problems(p, plate)), 1)
        p, plate, _r = made()
        self.assertEqual((feed.problems(p, plate), feed.facts(p, plate, None)), ([], []))

    def test_several_filaments(self):
        """On one nozzle, filaments of different diameters are only said when the printer does not decide."""
        p, plate, _r = made()
        p.extra.append({**json.loads(json.dumps(p.filaments[0])), "color": "#ff0000"})
        p.extra[0]["config"]["filament_diameter"] = 2.85
        part(p, shapes.box(10, 10, 6), (60.0, 60.0), 1)
        text = "The filaments do not have the same diameter"
        self.assertIn(text, multi.problems(p, plate))
        p.config["printer"]["feed_diameter"] = 1.75
        self.assertNotIn(text, multi.problems(p, plate))

    def test_weighing(self):
        # 500 units of 2.405 mm³ of a material of 1.25 g/cm³
        self.assertAlmostEqual(feed.weighed(500, 500 * 2.405 * 1.25 / 1000, 1.25), 2.405)
        for bad in ((0, 1, 1), (1, 0, 1), (1, 1, 0)):
            self.assertRaises(ValueError, feed.weighed, *bad)
        c = {**schema.defaults(), "filament_diameter": feed.diameter(2.0), "bed_z": 300.0}
        text = feed.test_file(c, 250, 20.0)
        first, second = text.split("PAUSE")
        steps = [float(e) for e in re.findall(r"^G1 E(\S+)", second, re.M)]
        self.assertEqual((sum(steps), max(steps)), (250, 40))
        self.assertEqual(sum(float(e) for e in re.findall(r"^G1 E(\S+)", first, re.M)), 25)
        self.assertEqual({float(f) for f in re.findall(r"^G1 E\S+ F(\S+)", text, re.M)}, {600.0})           # 20 mm³/s, 2 mm³ each
        self.assertLess(text.index("M109"), text.index("G1 E"))
        self.assertIn("M104 S0", second)

    def test_read_in_a_file(self):
        base = {"printable_area": ["0x0", "200x0", "200x200", "0x200"], "printable_height": "200", "nozzle_diameter": ["1.2"], "machine_start_gcode": "G28", "gcode_flavor": "klipper"}
        for more, expected in (({"filament_diameter": ["2.85"]}, {"feed_diameter": 2.85}), ({"filament_diameter": ["1.75", "1.75"]}, {"feed_diameter": 1.75}), ({}, {}),
                               ({"pellet_modded_printer": "1", "pellet_flow_coefficient": ["0.4157"], "filament_diameter": ["0.7275"]}, {"feed": "pellets", "feed_volume": 0.4157})):
            with mock.patch.object(machine_file, "settings_of", lambda _p, more=more: {**base, **more}):
                got = machine_file.read("x.3mf").values
            self.assertEqual({k: v for k, v in got.items() if k.startswith("feed")}, expected)
        self.assertAlmostEqual(feed.diameter(0.4157), 0.7275, 3)                    # the same count as OrcaSlicer


class Window(WindowCase):
    def describe(self, kind, value=None, name="Q"):
        from ui.printer_dialog import PrinterDialog
        dlg = PrinterDialog(self.w)
        dlg.name.setText(name)
        dlg.firmware._buttons["klipper"].setChecked(True)
        if kind != "pellets":
            dlg.drive._buttons["direct"].setChecked(True)
        for key, v in (("bed_x", 200), ("bed_y", 200), ("bed_z", 300), ("nozzle_diameter", 5)):
            dlg.fields[key].setText(str(v))
        dlg.fed._buttons[kind].click()
        if value is not None:
            dlg.fed_fields[kind].setText(value)
        dlg.save()
        return dlg, profiles.get("printer", name) if dlg.saved else None

    def test_describe(self):
        dlg, got = self.describe("2.85", name="A")
        self.assertEqual((got["feed"], got["feed_diameter"], got["retraction_length"]), ("filament", 2.85, 0.8))
        dlg, got = self.describe("other", name="B")
        self.assertEqual((got, dlg.error.text()), (None, "Enter the diameter of the filament"))
        dlg, got = self.describe("other", "4", name="C")
        self.assertEqual(got["feed_diameter"], 4)
        dlg, got = self.describe("pellets", "1,8", name="D")
        self.assertEqual((got["feed"], got["feed_volume"], got["retraction_length"], got["nozzle_diameter"]), ("pellets", 1.8, 0, 5))
        dlg.filled[-1]({"feed_diameter": 3.0})
        self.assertEqual(dlg.fed.value(), "2.85")
        dlg.filled[-1]({"feed_diameter": 5.0})
        self.assertEqual((dlg.fed.value(), dlg.fed_fields["other"].text()), ("other", "5"))

    def test_calibration(self):
        from ui.dialogs import Dialog
        ws = self.w.ws
        seen = []

        def filled_in(dlg):
            seen.append(dlg)
            self.assertRegex(dlg.answer.text(), r"^About \d+\.\d g in ")
            dlg.fields["asked"].setText("500")
            dlg.fields["density"].setText("1,25")
            self.assertIsNone(dlg.found)
            dlg.fields["grams"].setText("2,5")
            dlg.result_key = "use"
        with mock.patch.object(Dialog, "exec", filled_in):
            self.w.weigh_flow()                                                     # a filament: nothing to write here
            self.assertIn("multiply rotation_distance by 1.6630", seen[-1].answer.text())
            self.assertEqual(ws.project.config["printer"]["feed_volume"], feed.LIKE_175)
            entry = next(a for a in self.w.prepare_page.more_menu.actions() if a.text() == "Weigh what the head pushes…")
            self.assertFalse(entry.isVisible())                                     # 1.75 mm: the calibration of the flow ratio does it
            ws.set_value("series", "feed", "pellets")
            self.assertTrue(entry.isVisible())
            self.w.weigh_flow()
        self.assertEqual(ws.project.config["printer"]["feed_volume"], 4.0)
        with mock.patch("PySide6.QtWidgets.QFileDialog.getSaveFileName", return_value=(str(self.dir / "t.gcode"), "")):
            seen[-1].save_file()
        self.assertIn("G1 E40", (self.dir / "t.gcode").read_text())
        self.add(shapes.box(20, 20, 4))
        self.slice()
        self.assertIn("4 mm³ per unit of E", self.w.preview_page.facts.text())


if __name__ == "__main__":
    unittest.main()
