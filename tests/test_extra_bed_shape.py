"""Round beds, and printers whose origin is not in the front left corner."""
import math
import re
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job, machine_file, multi, project as projects
from slicer.project import Item, Project

bed = extras.ALL["bed_shape"]
MIDDLE = {"bed_left": -110.0, "bed_front": -100.0}


def project(printer=None, tri=None, at=((110, 100),), **settings):
    p = Project()
    p.config["printer"].update({"bed_x": 220.0, "bed_y": 200.0, **(printer or {})})
    p.config["process"].update(settings)
    p.plates[0].items.append(Item("a", p.add_mesh(shapes.box(30, 20, 4) if tri is None else tri), [list(a) for a in at]))
    return p


def sliced(p):
    r = job.slice_plate(p, p.plates[0])
    return r, p.plates[0].gcode


def xy(gcode, letter):
    return [float(v) for line in gcode.splitlines() if line[:3] in ("G0 ", "G1 ") for v in re.findall(rf"{letter}(-?[\d.]+)", line)]


class Origin(unittest.TestCase):
    def test_same_part_half_a_bed_away(self):
        for flavor in ("klipper", "marlin"):
            a, b = project({"gcode_flavor": flavor}, brim_width=4.0), project({"gcode_flavor": flavor, **MIDDLE}, brim_width=4.0)
            (ra, ga), (rb, gb) = sliced(a), sliced(b)
            np.testing.assert_allclose(ra.moves, rb.moves)              # the application counts from the corner of the bed
            self.assertEqual(ra.bounds, rb.bounds)
            self.assertLess(abs(np.mean(xy(gb, "X"))), 5)
            for letter, shift in (("X", 110), ("Y", 100)):
                np.testing.assert_allclose(np.array(xy(ga, letter)) - shift, xy(gb, letter), atol=1.1e-3)
            strip = re.compile(r" [XY]-?[\d.]+|CENTER=\S+|POLYGON=\S+|bed_(left|front).*")
            self.assertEqual(strip.sub("", ga).split("; BODYSTART")[1].split("; BODYEND")[0], strip.sub("", gb).split("; BODYSTART")[1].split("; BODYEND")[0])

    def test_objects_named_for_klipper(self):
        _r, g = sliced(project({"gcode_flavor": "klipper", "exclude_objects": True, **MIDDLE}, at=((60, 100),)))
        line = next(x for x in g.splitlines() if x.startswith("EXCLUDE_OBJECT_DEFINE NAME"))
        center = re.search(r"CENTER=(-?[\d.]+),(-?[\d.]+)", line)
        self.assertEqual((float(center[1]), float(center[2])), (-50, 0))
        self.assertIn("[[-64.9,-9.9],[-35.1,-9.9]", line)

    def test_read_back(self):
        p = project(MIDDLE)
        r, g = sliced(p)
        moves, _layers = job.read_back(g, p.plate_config(p.plates[0]))
        a, b = moves[moves[:, 9] < 13], r.moves[r.moves[:, 9] < 13]
        np.testing.assert_allclose(a[:, 3:5].min(0), b[:, 3:5].min(0), atol=2e-3)
        np.testing.assert_allclose(a[:, 3:5].max(0), b[:, 3:5].max(0), atol=2e-3)

    def test_limits_zones_numbers_and_macros(self):
        p = project({**MIDDLE, "bed_exclude": "-110x-100,-90x-100,-90x-70,-110x-70"})
        c = p.plate_config(p.plates[0])
        self.assertEqual(job.limits(c)["x_min"], -110)
        self.assertEqual(job.limits(c)["y_max"], 100)
        self.assertEqual(projects.zones(c), [(0, 0, 20, 30)])
        r, _g = sliced(p)
        v = job.macro_values(p, p.plates[0], r)
        self.assertEqual((v["print_bed_min"], v["print_bed_max"], v["print_bed_size"]), ([-110, -100], [110, 100], [220, 200]))
        self.assertAlmostEqual(v["first_layer_print_min"][0], -v["first_layer_print_max"][0], delta=0.5)
        label = job.part_label(p, p.plates[0], p.plate_config(p.plates[0]), 4.0)
        self.assertLess(max(abs(a) for m in label["marks"] for a in m), 20)


class Round(unittest.TestCase):
    ROUND = {"bed_x": 200.0, "bed_y": 200.0, "bed_round": True, "bed_left": -100.0, "bed_front": -100.0}

    def test_what_fits(self):
        def said(tri, at):
            p = project(self.ROUND, tri, [at])
            return [x for x in p.problems(p.plates[0]) if "bed" in x]
        self.assertEqual(said(shapes.cylinder(98, 3), (100, 100)), [])             # its square would not fit
        self.assertEqual(said(shapes.box(140, 140, 3), (100, 100)), [])
        self.assertEqual(said(shapes.box(143, 143, 3), (100, 100)), ["a: outside the bed"])
        self.assertEqual(said(shapes.box(20, 20, 3), (20, 20)), ["a: outside the bed"])
        self.assertEqual(said(shapes.box(20, 20, 3), (100, 15)), [])

    def test_arrange(self):
        p = project(self.ROUND, shapes.box(30, 30, 3), [(0, 0)] * 19)
        self.assertTrue(p.arrange(p.plates[0]))
        for x, y in p.plates[0].items[0].copies:
            self.assertLess(max(math.hypot(x + a - 100, y + b - 100) for a in (-15, 15) for b in (-15, 15)), 100.01)
        p = project(self.ROUND, shapes.box(30, 30, 3), [(0, 0)] * 25)              # they fit on the square, not on the disc
        self.assertFalse(p.arrange(p.plates[0]))
        p.config["printer"]["bed_round"] = False
        self.assertTrue(p.arrange(p.plates[0]))

    def test_brim_and_skirt_stay_on_the_disc(self):
        r, _g = sliced(project(self.ROUND, shapes.cylinder(98, 1), [(100, 100)], brim_width=6.0))
        m = r.moves[r.moves[:, 9] < 13]
        self.assertLess(float(np.hypot(m[:, 3] - 100, m[:, 4] - 100).max()), 100.0)
        self.assertTrue(r.no_skirt)
        r, _g = sliced(project(self.ROUND, shapes.box(136, 136, 1), [(100, 100)], brim_width=6.0))
        m = r.moves[r.moves[:, 9] < 13]
        self.assertLess(float(np.hypot(m[:, 3] - 100, m[:, 4] - 100).max()), 100.0)
        self.assertGreater(float(m[:, 3].max()), 171)                               # the sides still have theirs

    def test_closed_places(self):
        strips = bed.closed(self.ROUND)
        area = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in strips)
        self.assertAlmostEqual(area, 200 * 200 - math.pi * 100 ** 2, delta=1300)
        for x0, y0, x1, y1 in strips:                                               # nothing of the bed is lost by more than a strip
            self.assertGreater(math.hypot((x0 + x1) / 2 - 100, (y0 + y1) / 2 - 100), 95)

    def test_purge_tower(self):
        p = project(self.ROUND, shapes.box(40, 40, 6), [(100, 100)], tower_enable=True)
        p.extra.append({**p.filaments[0], "color": "#FF0000"}) if isinstance(p.extra, list) else self.skipTest("no second filament")
        p.plates[0].items[0].colors = []
        p.plates[0].items.append(Item("b", p.add_mesh(shapes.box(20, 20, 6)), [[60, 60]], slot=1))
        spot = multi.tower_spot(p, p.plates[0])
        self.assertIsNotNone(spot)
        x, y, w, d = spot
        self.assertFalse(bed.off_bed(self.ROUND, [(x, y), (x + w, y), (x + w, y + d), (x, y + d)]))


class File(unittest.TestCase):
    def read(self, area):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "x.gcode"
            f.write_text(f"G28\n; bed_shape = {area}\n; max_print_height = 220\n; nozzle_diameter = 0.4\n; gcode_flavor = marlin2\n; start_gcode = G28\n; end_gcode = M84\n")
            return machine_file.read(f).values

    def test_middle(self):
        v = self.read("-110x-110,110x-110,110x110,-110x110")
        self.assertEqual((v["bed_x"], v["bed_y"], v["bed_left"], v["bed_front"], v.get("bed_round")), (220, 220, -110, -110, None))

    def test_round(self):
        v = self.read(",".join(f"{90 * math.cos(math.radians(a)):.4f}x{90 * math.sin(math.radians(a)):.4f}" for a in range(0, 360, 5)))
        self.assertEqual((v["bed_x"], v["bed_y"], v["bed_left"], v["bed_front"], v["bed_round"]), (180, 180, -90, -90, True))


class Window(WindowCase):
    def test_described_by_hand(self):
        from slicer import profiles
        from ui.printer_dialog import PrinterDialog
        dlg = PrinterDialog(self.w)
        dlg.name.setText("Delta")
        dlg.firmware._buttons["marlin"].setChecked(True)
        dlg.drive._buttons["bowden"].setChecked(True)
        for key, v in (("bed_x", 200), ("bed_y", 200), ("bed_z", 300), ("nozzle_diameter", 0.4)):
            dlg.fields[key].setText(str(v))
        dlg.bed_circle.click()
        self.assertEqual(dlg.bed_place.value(), "middle")                           # proposed with a round bed
        dlg.save()
        self.assertEqual(dlg.saved, "Delta", dlg.error.text())
        got = profiles.get("printer", "Delta")
        self.assertEqual((got["bed_round"], got["bed_left"], got["bed_front"]), (True, -100, -100))
        self.w.ws.set_preset("printer", "Delta")
        self.add(shapes.box(20, 20, 4))
        self.slice()
        text = self.w.ws.plate.gcode
        self.assertLess(abs(np.mean(xy(text, "X"))), 5)
        # The series is checked against the limits of the printer.
        self.w.ws.project.plates[0].count = 2
        self.assertTrue(self.series().is_file())
        self.assertFalse([w for w in self.w.sequence_page.series_warnings() if "limit" in w.title.lower() or "outside" in w.title.lower()])

    def test_without_the_feature(self):
        from ui.printer_dialog import PrinterDialog
        with mock.patch.object(extras, "active", lambda: []):
            dlg = PrinterDialog(self.w)
        self.assertFalse(hasattr(dlg, "bed_place"))


if __name__ == "__main__":
    unittest.main()
