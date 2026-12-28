"""Settings that a filament profile decides."""
import json
import re
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import engine, job, profiles
from slicer.project import Item, Project

own = extras.ALL["material_own"]


def project(first=None, second=None):
    p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "filament": {own.KEY: json.dumps(first or {})}})
    if second is not None:
        p.extra = [{"preset": "Soft", "config": {**profiles.get("filament", "Generic PLA"), own.KEY: json.dumps(second)}, "color": "#ff0000"}]
    return p


def add(p, tri, at, slot=0):
    p.plates[0].items.append(Item("part", p.add_mesh(tri), slot=slot, copies=[list(at)]))
    return p.plates[0].items[-1]


class Own(unittest.TestCase):
    def test_in_place_of_the_printer_and_the_process(self):
        p = project({"retraction_length": 0.3, "outer_wall_speed": 12.0, "wall_count": 5, "bed_x": 10, "nonsense": 1, "infill_density": 900})
        item = add(p, shapes.box(20, 20, 4), (110, 110))
        c = p.plate_config(p.plates[0])
        self.assertEqual((c["retraction_length"], c["outer_wall_speed"], c["wall_count"], c["bed_x"], c["infill_density"]), (0.3, 12.0, 5, 220, 15.0))
        p.plates[0].overrides["wall_count"] = 2                  # the plate, then the object, still win
        self.assertEqual(p.item_config(p.plates[0], item)["wall_count"], 2)
        item.overrides["outer_wall_speed"] = 33.0
        self.assertEqual(p.item_config(p.plates[0], item)["outer_wall_speed"], 33.0)
        r = job.slice_plate(p, p.plates[0])
        self.assertEqual({float(v) for v in re.findall(r"^G1 E(\d\S*) F", r.body, re.M)}, {0.3})
        self.assertIn("G1 E-0.3 F", p.plates[0].gcode.split("; BODYSTART")[0])

    def test_broken_text(self):
        for text in ("", "[]", "{", "null", '{"a":'):
            self.assertEqual(own.parse(text), {})

    def test_each_filament_its_own(self):
        """One part for each filament: retraction, hop and speeds of each, and the first and last retraction match."""
        p = project({}, {"retraction_length": 2.5, "z_hop": 0.9, "outer_wall_speed": 9.0, "inner_wall_speed": 11.0})
        for x, slot in ((60, 0), (90, 0), (130, 1), (160, 1)):
            add(p, shapes.box(12, 12, 3), (x, 150), slot)
        r = job.slice_plate(p, p.plates[0])
        text, m = p.plates[0].gcode, r.moves
        self.assertGreater(r.changes, 5)
        wall = (m[:, 9] == 0) & (m[:, 5] > 0.25)
        self.assertLessEqual(m[wall & (m[:, 12] == 1), 8].max(), 9.0)
        self.assertGreater(m[wall & (m[:, 12] == 0), 8].max(), 20.0)
        # What is pushed back is always what the same filament had pulled.
        length = {0: 0.8, 1: 2.5}
        first = float(re.search(r"^G1 E-(\S+) F", text.split("; BODYSTART")[0], re.M)[1])
        self.assertEqual(first, length[r.first_slot])
        slot, pulled = r.first_slot, dict(length)
        for line in r.body.splitlines():
            if t := re.match(r"T(\d)", line):
                self.assertAlmostEqual(pulled[slot], length[slot], 3)
                slot = int(t[1])
            elif e := re.search(r" E(-?[\d.]+)", line):
                v = float(e[1])
                if v < 0:
                    pulled[slot] -= v
                elif v > 0.01 and " X" not in line and " Y" not in line:
                    self.assertAlmostEqual(v, pulled[slot], 3)
                    pulled[slot] = 0.0
        hop = np.diff(np.unique(np.round(m[m[:, 12] == 1, 5], 3)))
        self.assertGreater(hop.max(), 0)
        self.assertEqual(engine.hits(m, 220, 220)[0], 0)

    def test_read_from_another_slicer(self):
        read = extras.ALL["foreign_settings"].translate
        _print, material, _notes = read({"filament_retraction_length": ["0.5", "nil"], "filament_z_hop": ["nil"], "filament_wipe_distance": "2", "filament_type": "TPU"})
        self.assertEqual(own.parse(material[own.KEY]), {"retraction_length": 0.5, "wipe_distance": 2.0})
        self.assertNotIn(own.KEY, read({"filament_type": "PLA", "filament_retract_length": "nil"})[1])


class Window(WindowCase):
    def test_dialog(self):
        from ui.dialogs import Dialog

        def fill(dlg):
            self.assertIn("retraction_length", dlg.panel.rows)
            dlg.panel.edited.emit("retraction_length", 0.4)
            dlg.panel.edited.emit("outer_wall_speed", 15.0)
            dlg.panel.reset.emit("outer_wall_speed")
            dlg.result_key = "use"
        with mock.patch.object(Dialog, "exec", fill):
            self.w.edit_material()
        c = self.w.ws.project.config["filament"]
        self.assertEqual(own.parse(c[own.KEY]), {"retraction_length": 0.4})
        self.add(shapes.box(20, 20, 4))
        self.slice()
        self.assertIn("decides: Retraction · Length 0.4 mm", self.w.preview_page.facts.text())
        profiles.save("filament", "Mine", c)                      # it travels with the profile
        self.w.ws.set_preset("filament", "Generic PETG")
        self.assertEqual(self.w.ws.project.plate_config(self.w.ws.plate)["retraction_length"], 0.8)
        self.w.ws.set_preset("filament", "Mine")
        self.assertEqual(self.w.ws.project.plate_config(self.w.ws.plate)["retraction_length"], 0.4)


if __name__ == "__main__":
    unittest.main()
