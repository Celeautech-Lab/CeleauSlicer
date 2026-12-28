"""Ejection by the print head."""
import re
import unittest
from unittest import mock

from extra_window import WindowCase, extras, shapes

from slicer import eject, profiles
from slicer.project import Item, Project

po = extras.ALL["push_off"]


def play(text, top):
    """Moves of the transition: [(x, y, z)], starting at the top of the part."""
    x, y, z, rel, out = 50.0, 50.0, top, False, []
    for line in text.splitlines():
        line = line.split(";")[0].strip()
        if line in ("G90", "G91"):
            rel = line == "G91"
        if line.startswith("G1 "):
            w = {t[0]: float(t[1:]) for t in line.split()[1:]}
            x, y = w.get("X", x), w.get("Y", y)
            z = z + w["Z"] if rel and "Z" in w else w.get("Z", z)
            out.append((x, y, z))
    return out


class Text(unittest.TestCase):
    def printer(self, **more):
        return {**profiles.defaults("printer"), **profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), **more}

    def test_path(self):
        moves = play(po.transition(self.printer(), po.Push(height=3, step=25)), 40.0)
        low = [m for m in moves if m[2] < 40]
        self.assertGreaterEqual(moves[0][2], 50.0)                  # up first
        self.assertEqual(low[0][1], 219.0)                          # comes down behind the parts
        for (x0, y0, z0), (x1, y1, z1) in zip(low, low[1:]):
            if x0 != x1:                                            # changes lane only at the back
                self.assertEqual((y0, y1), (219.0, 219.0))
        xs = sorted({x for x, y, z in low if y == 1.0})
        self.assertLessEqual(xs[0], 20)
        self.assertGreaterEqual(xs[-1], 200)
        self.assertTrue(all(b - a <= 25.01 for a, b in zip(xs, xs[1:])))
        self.assertTrue(all(z >= 3 for *_xy, z in moves))
        self.assertFalse(eject.homes_z(po.transition(self.printer(), po.Push())))

    def test_waits_for_the_cold(self):
        klipper = po.transition(self.printer(), po.Push(wait=2))
        self.assertIn("TEMPERATURE_WAIT SENSOR=heater_bed MAXIMUM={RELEASE_TEMP}", klipper)
        self.assertIn("G4 P120000", klipper)
        marlin = po.transition(self.printer(gcode_flavor="marlin"), po.Push())
        self.assertEqual(marlin.count("M190 R{RELEASE_TEMP}"), 10)
        bambu = po.transition(self.printer(gcode_flavor="marlin", printer_model="Bambu Lab A1"), po.Push())
        self.assertEqual(bambu.count("M190 S{RELEASE_TEMP}"), 10)
        for text in (klipper, marlin, bambu):
            wait = max(i for i, t in enumerate(text.splitlines()) if "RELEASE_TEMP" in t)
            down = next(i for i, t in enumerate(text.splitlines()) if t == "G1 Z2 F600")
            self.assertLess(wait, down)

    def test_lanes(self):
        self.assertEqual(po.lanes(100, 30), [35.0, 65.0, 5.0, 95.0])
        self.assertEqual(po.lanes(20, 100), [10.0])

    def test_checks(self):
        p = Project({"printer": self.printer()})
        text = po.transition(p.config["printer"], po.Push(height=3, step=20))
        plate = p.plates[0]
        plate.items.append(Item("Low", p.add_mesh(shapes.box(10, 30, 4)), [[110, 205]]))
        found = po.checks(p, text)
        self.assertEqual(len(found), 4)
        p.config["process"]["skirt_loops"] = 0
        plate.items[0] = Item("Good", p.add_mesh(shapes.box(30, 30, 20)), [[110, 110]])
        self.assertEqual(po.checks(p, text), [])
        self.assertEqual(po.checks(p, "PAUSE"), [])


class Window(WindowCase):
    def test_used_in_a_series(self):
        from ui.dialogs import Dialog
        w = self.w
        self.add(shapes.box(30, 30, 10))
        w.ws.project.cycles = 3
        self.slice()

        def use(dlg):
            dlg.fields["step"].setText("40")
            dlg.fields["step"].editingFinished.emit()
            self.assertIn("less than the 40 mm", dlg.state.text())
            dlg.result_key = "use"
        with mock.patch.object(Dialog, "exec", use):
            w.push_assistant()
        w.show_page(2)
        self.assertEqual(len([c for c in w.sequence_page.more_warnings() if "head" in c.title]), 2)
        text = self.series().read_text()
        self.assertEqual(text.count("; pushed off by the print head"), 3)
        self.assertIn("MAXIMUM=30", text)
        self.assertNotIn("{RELEASE_TEMP}", text)
        # Between two parts: the bed is heated again by the next body before it prints.
        after = text.split("; pushed off by the print head")[1]
        self.assertLess(after.index("G28 X Y"), after.index("M190 S60"))
        self.assertLess(after.index("M190 S60"), re.search(r"G1 X[\d.]+ Y[\d.]+ E[\d.]+", after).start())


if __name__ == "__main__":
    unittest.main()
