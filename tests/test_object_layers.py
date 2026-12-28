"""Objects of one plate with layers of their own."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import shapes  # noqa: E402
from slicer import engine, job, profiles  # noqa: E402
from slicer.project import Item, Project  # noqa: E402

PRINTED = ("Outer wall", "Inner wall", "Overhang", "Solid infill", "Top surface", "Bridge", "Sparse infill", "Gap fill")


def plate_of(*heights, **process):
    p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "process": process})
    plate = p.plates[0]
    for n, (tri, h) in enumerate(heights):
        plate.items.append(Item(f"P{n}", p.add_mesh(tri), [[0.0, 0.0]], overrides={"layer_height": h} if h else {}))
    p.arrange(plate)
    return p, plate


def plastic(r):
    return sum(r.volumes.get(k, 0) for k in PRINTED)


class ObjectLayers(unittest.TestCase):
    def test_each_object_keeps_its_layers(self):
        a, b = shapes.box(20, 20, 10), shapes.cylinder(8, 12)
        p, plate = plate_of((a, 0.28), (b, 0.12))
        self.assertTrue(p.own_layers(plate))
        r = job.slice_plate(p, plate)
        self.assertTrue((np.diff(r.layers[:, 0]) > 0).all())                    # the lowest first: nothing in the way
        self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)
        alone = sum(plastic(job.slice_plate(q, q.plates[0])) for q in (plate_of((a, 0.28))[0], plate_of((b, 0.12))[0]))
        self.assertAlmostEqual(plastic(r) / alone, 1, delta=0.002)
        x = p.plates[0].items[0].copies[0][0]
        m = r.moves[(r.moves[:, 9] < engine.TRAVEL) & (abs(r.moves[:, 3] - x) < 10.5) & (r.moves[:, 5] > 0.3) & (r.moves[:, 9] != 10)]
        self.assertAlmostEqual(float(np.median(m[:, 7])), 0.28, delta=0.001)     # the box is made of thick lines
        self.assertEqual(len(engine.view(r.body)[1]), len(r.layers))

    def test_the_same_layers_for_all_is_the_usual_way(self):
        a = shapes.box(20, 20, 10)
        p, plate = plate_of((a, 0.12), (a, 0.12))
        q, other = plate_of((a, None), (a, None), layer_height=0.12)
        self.assertFalse(p.own_layers(plate))
        self.assertEqual(job.slice_plate(p, plate).body, job.slice_plate(q, other).body)
        self.assertEqual(p.plate_config(plate)["layer_height"], 0.12)            # what the G-codes of the printer read
        self.assertEqual(p.config["process"]["layer_height"], 0.2)

    def test_minimum_time_follows_the_thickness(self):
        a = shapes.box(6, 6, 6)
        fine = job.slice_plate(*(lambda t: (t[0], t[1]))(plate_of((a, 0.12), (a, 0.12)))).time_s
        both = job.slice_plate(*plate_of((a, 0.12), (a, 0.28))).time_s
        self.assertLess(both, 1.25 * fine)                                       # the extra layers do not cost 8 s each

    def test_several_filaments_share_the_thinnest(self):
        a = shapes.box(20, 20, 6)
        p, plate = plate_of((a, 0.28), (a, 0.16))
        p.extra.append({"preset": "Generic PLA", "config": profiles.get("filament", "Generic PLA"), "color": "#FF0000"})
        plate.items[1].slot = 1
        self.assertEqual({p.item_config(plate, i)["layer_height"] for i in plate.items}, {0.16})
        self.assertIn("Several filaments: the thinnest layers asked for are used for the whole plate", p.problems(plate))
        r = job.slice_plate(p, plate)
        self.assertAlmostEqual(float(np.median(r.layers[:, 1])), 0.16, delta=0.001)

    def test_file(self):
        import tempfile
        p, plate = plate_of((shapes.box(9, 9, 5), 0.28), (shapes.box(9, 9, 5), 0.12))
        with tempfile.TemporaryDirectory() as tmp:
            p.save(Path(tmp) / "a.celeau")
            q = Project.load(Path(tmp) / "a.celeau")
        self.assertEqual([i.overrides for i in q.plates[0].items], [{"layer_height": 0.28}, {"layer_height": 0.12}])


if __name__ == "__main__":
    unittest.main()
