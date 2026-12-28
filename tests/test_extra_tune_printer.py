"""The tests of a printer, one after the other."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras

from slicer import job, profiles
from slicer.project import Project

x = extras.ALL["tune_printer"]


class Plates(unittest.TestCase):
    def project(self, **printer):
        return Project({"printer": {**profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), **printer}})

    def test_every_step_slices(self):
        for size in (220, 120):
            p = self.project(bed_x=size, bed_y=size)
            for step, recipe, _why in x.STEPS:
                with self.subTest(step=step, bed=size):
                    plate = x.first_layer(p, "First") if step == "first" else x.bench_plate(p, recipe)
                    p.plates = [plate]
                    self.assertEqual(p.problems(plate), [])
                    self.assertTrue(extras.is_test(plate))
                    r = job.slice_plate(p, plate)
                    self.assertGreater(len(r.layers), 0)
                    if step == "first":
                        self.assertEqual(len(r.layers), 1)

    def test_first_layer_fills_the_bed(self):
        p = self.project()
        spots = np.array(x.first_layer(p, "First").items[0].copies)
        self.assertEqual(len(spots), 5)
        self.assertTrue(np.allclose(np.ptp(spots, 0), 175))


class Way(WindowCase):
    def open(self, act):
        """Opens the list and does something in it, once; a second list is closed."""
        shown = []

        def use(d):
            if hasattr(d, "steps"):
                shown.append({k: b.text() for k, b in d.steps.items()})
                if len(shown) == 1 and act:
                    d.steps[act].click()
            elif hasattr(d, "cells"):
                d.choose(2, 0)
                d.result_key = "write"
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.tune_printer()
        return shown

    def test_whole_way(self):
        ws = self.w.ws
        self.w.settings_page.set_level("simple")
        self.assertEqual(set(self.open(None)[0].values()), {"Make the test"})
        self.open("first")
        self.assertTrue(ws.plate.overrides["first_layer_test"])
        self.w.prepare_page.simple.update_all()
        self.assertEqual(ws.plate.items[0].use, "")                 # the simple mode leaves it alone
        seen = self.open("first")
        self.assertEqual([s["first"] for s in seen], ["It is good", "Do it again"])
        self.assertFalse(any(extras.is_test(p) for p in ws.project.plates))
        self.open("temperature")
        self.assertEqual(ws.plate.bench["recipe"], "temperature")
        self.w.prepare_page.simple.finish()
        self.assertEqual([i.overrides.get("wall_count") for i in ws.plate.items], [None])
        value = ws.plate.bench["a"][1][2]
        seen = self.open("temperature")
        self.assertEqual(seen[1]["temperature"], "Do it again")
        self.assertEqual(seen[1]["first"], "Do it again")           # kept although the profile got a name
        self.assertEqual(ws.project.config["filament"]["nozzle_temperature"], value)
        self.assertEqual(ws.project.presets["filament"], "Generic PLA for P")
        self.assertEqual(profiles.get("filament", "Generic PLA for P")["nozzle_temperature"], value)
        self.assertEqual(ws.modified("filament"), [])

    def test_the_belt_has_its_step(self):
        self.assertNotIn("belt", self.open(None)[0])
        self.w.ws.set_value("series", "eject_enable", True)
        self.assertIn("belt", self.open(None)[0])


if __name__ == "__main__":
    unittest.main()
