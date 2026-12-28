"""Pauses at a height, pockets that the print closes."""
import re
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import engine, job, profiles
from slicer.project import Item, Project

x = extras.ALL["inserts"]


def hollow(outer, *holes):
    """Box with boxes taken away: their triangles turned inside out."""
    return np.concatenate([outer, *(h[:, ::-1] for h in holes)])


NUT = hollow(shapes.box(30, 20, 12), shapes.box(6, 6, 3, (5, 7, 4)), shapes.box(8, 8, 2, (18, 6, 6)))


def project(tri, **process):
    p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "process": {"skirt_loops": 0, **process}})
    p.plates[0].items = [Item("Holder", p.add_mesh(tri), [[110.0, 110.0]])]
    return p


def stops(p):
    """Heights printed just before each pause."""
    r = job.slice_plate(p, p.plates[0])
    return [round(float(re.findall(r";Z:([\d.]+)", part)[-1]) - 0.2, 2) for part in r.body.split("\nPAUSE")[:-1]]


class Inserts(unittest.TestCase):
    def test_heights(self):
        self.assertEqual(x.parse("12.4 20"), [12.4, 20])
        self.assertEqual(x.parse("12,4;20"), [12.4, 20])
        self.assertEqual(x.parse("20, 12.4, 20"), [12.4, 20])
        self.assertEqual(x.parse("abc -3 0"), [])

    def test_pause_before_the_first_layer_above(self):
        self.assertEqual(stops(project(shapes.box(20, 20, 10), pause_heights="4 7.05")), [4.0, 7.0])
        self.assertEqual(stops(project(shapes.box(20, 20, 10), pause_heights="50")), [])
        up = 0.2 * 2 + 0.2
        self.assertEqual(stops(project(shapes.box(20, 20, 10), pause_heights="4", raft_layers=2)), [round(4 + up, 2)])

    def test_every_object_one_by_one(self):
        p = project(shapes.box(10, 10, 6), pause_heights="3", one_by_one=True)
        p.config["printer"].update(head_radius=20.0, head_height=30.0)
        p.plates[0].items[0].copies = [[60.0, 60.0], [160.0, 160.0]]
        self.assertEqual(stops(p), [3.0, 3.0])

    def test_pockets(self):
        found = x.pockets(p := project(NUT), p.plates[0])
        self.assertEqual([(n, w, d) for n, w, d, _h, _z in found], [("Holder", 6, 6), ("Holder", 8, 8)])
        for (_n, _w, _d, deep, z), (deep_, z_) in zip(found, ((3, 7), (2, 8))):
            self.assertAlmostEqual(deep, deep_, delta=0.11)
            self.assertAlmostEqual(z, z_, delta=0.06)

    def test_what_is_not_a_pocket(self):
        for name, tri in (("through hole", shapes.tube(10, 5, 8)), ("ledge", shapes.join(shapes.box(30, 20, 3), shapes.box(5, 20, 12), shapes.box(30, 20, 3, (0, 0, 9)))),
                          ("bridge over the bed", hollow(shapes.box(30, 20, 12), shapes.box(10, 10, 4, (10, 5, 0)))), ("ball", shapes.sphere(12))):
            with self.subTest(name=name):
                self.assertEqual(len(engine.pockets(tri)), 0)

    def test_facts(self):
        p = project(NUT, pause_heights="7")
        self.assertEqual(x.facts(p, p.plates[0], None), ["Pause at 7 mm"])


class InsertsWindow(WindowCase):
    def test_choose(self):
        self.add(NUT, "Holder")

        def use(d):
            self.assertEqual(len(d.boxes), 2)
            self.assertTrue(all(b.isChecked() for _z, b in d.boxes))
            d.boxes[1][1].setChecked(False)
            d.result_key = "ok"
        ws = self.w.ws
        ws.set_value("plate", "pause_heights", "")
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.pause_for_inserts()
        self.assertEqual(len(x.parse(ws.plate.overrides["pause_heights"])), 1)
        self.assertAlmostEqual(x.parse(ws.plate.overrides["pause_heights"])[0], 7, delta=0.06)


if __name__ == "__main__":
    unittest.main()
