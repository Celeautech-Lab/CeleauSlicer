"""Objects one after the other."""
import re
import unittest

import numpy as np
from test_engine import run, shapes

from extras import one_by_one
from slicer import engine, job, schema
from slicer.project import Item, Project

HEAD = {"one_by_one": True, "head_radius": 30.0, "head_height": 25.0}


def objects(*parts, **over):
    cfg = schema.defaults() | {"elephant_foot": 0.0} | over
    return engine.run(cfg, [engine.MeshInput(t, cfg, list(at), f"p{k}") for k, (t, at) in enumerate(parts)])


class Order(unittest.TestCase):
    def test_low_first_and_over_the_others(self):
        tall, low = shapes.box(20, 20, 40), shapes.box(20, 20, 10)
        r = objects((tall, [(20, 20)]), (low, [(100, 20), (20, 100)]), brim_width=3.0, brick_layers=True, **HEAD)
        z = r.layers[:, 0]
        starts = np.flatnonzero(np.diff(z) < 0) + 1
        self.assertEqual(len(starts), 2)
        self.assertAlmostEqual(r.height, 40.0, places=3)
        blocks = np.split(r.layers, starts)
        self.assertEqual([round(float(b[-1][0]), 2) for b in blocks], [10.0, 10.0, 40.0])
        done, top = [], 0.0
        for b in blocks:
            m = r.moves[int(b[0][3]):int(b[-1][4])]
            e = m[(m[:, 9] < 13) & (m[:, 2] > 0.25)]
            box = [e[:, [0, 3]].min(), e[:, [1, 4]].min(), e[:, [0, 3]].max(), e[:, [1, 4]].max()]
            self.assertLess(box[2] - box[0], 21)
            # Whatever is above a finished object passes over it.
            for x0, y0, x1, y1, h in done:
                near = (np.maximum(m[:, 0], m[:, 3]) > x0) & (np.minimum(m[:, 0], m[:, 3]) < x1) & (np.maximum(m[:, 1], m[:, 4]) > y0) & (np.minimum(m[:, 1], m[:, 4]) < y1)
                self.assertTrue((np.maximum(m[near, 2], m[near, 5]) >= h).all())
            done.append((*box, float(b[-1][0])))
            top = max(top, float(b[-1][0]))
        together = objects((tall, [(20, 20)]), (low, [(100, 20), (20, 100)]), brim_width=3.0, brick_layers=True)
        self.assertAlmostEqual(sum(r.volumes.values()) / sum(together.volumes.values()), 1, delta=0.002)

    def test_temperature_and_fan_of_each_first_layer(self):
        r = objects((shapes.box(15, 15, 5), [(20, 20), (100, 20)]), nozzle_temperature_first=220, nozzle_temperature=205, fan_off_layers=2, **HEAD)
        self.assertEqual(re.findall(r"M104 S(\d+)", r.body), ["220", "205", "220", "205"])
        half = len(r.layers) // 2
        for first in (0, half):
            for k, on in ((0, False), (1, False), (3, True)):
                a, b = r.layers[first + k, 3:5].astype(int)
                m = r.moves[a:b]
                self.assertEqual(bool((m[m[:, 9] < 13][:, 10] > 0).any()), on)

    def test_first_layers_first(self):
        parts = (shapes.box(20, 20, 20), [(20, 20)]), (shapes.box(20, 20, 10), [(100, 20), (20, 100)])
        plain, r = (objects(*parts, brim_width=3.0, nozzle_temperature_first=220, nozzle_temperature=205, first_layers_first=on, **HEAD) for on in (False, True))
        z = r.layers[:, 0]
        self.assertEqual(len(np.flatnonzero(np.diff(z) < 0)), 2)
        self.assertEqual(len(np.flatnonzero(z < 0.21)), 1)
        self.assertEqual(re.findall(r"M104 S(\d+)", r.body), ["220", "205"])
        self.assertAlmostEqual(sum(r.volumes.values()) / sum(plain.volumes.values()), 1, delta=0.002)
        first = r.moves[int(r.layers[0][3]):int(r.layers[0][4])]
        first = first[first[:, 9] < 13]
        for x, y in ((20, 20), (100, 20), (20, 100)):
            self.assertTrue((np.hypot(first[:, 0] - x, first[:, 1] - y) < 15).any())
        top = 0.0
        for a, b in zip(r.layers, r.layers[1:]):                    # to the next object: above everything
            top = max(top, float(a[0]))
            if b[0] < a[0] or a[0] == r.layers[0][0]:
                m = r.moves[int(b[3]) - 1:int(b[4])]
                far = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]) > 40
                self.assertTrue((m[far, 2] > top).all())

    def test_refusals(self):
        box = shapes.box(20, 20, 30)
        for parts, over, text in (([(shapes.box(20, 20, 10), [(20, 20), (60, 20)])], HEAD, "too close"), ([(box, [(20, 20), (100, 20)])], HEAD, "too high"),
                                  ([(box, [(20, 20), (100, 20)])], {"one_by_one": True}, "not known"),
                                  ([(shapes.box(20, 20, 10), [(20, 20), (71, 20)])], {**HEAD, "brim_width": 5.0}, "too close")):
            with self.assertRaisesRegex(engine.EngineError, text):
                objects(*parts, **over)

    def test_one_object_does_not_change(self):
        part = shapes.box(20, 20, 5)
        self.assertEqual(run(part).body, run(part, **HEAD).body)

    def test_said_before_the_slicing(self):
        p = Project({"printer": {"head_radius": 30.0, "head_height": 25.0}})
        p.config["process"]["one_by_one"] = True
        plate = p.plates[0]
        plate.items.append(Item("A", p.add_mesh(shapes.box(20, 20, 30)), [[50, 50], [90, 50]]))
        self.assertEqual(one_by_one.problems(p, plate), ["One after the other: A is 30.0 mm high, only the last object may be above 25 mm",
                                                         "One after the other: A and A are 20.0 mm apart, the head needs 30 mm"])
        plate.items[0].scale[2] = 0.5
        p.arrange(plate, 30.5)
        self.assertEqual(one_by_one.problems(p, plate), [])
        job.slice_plate(p, plate)
        p.config["printer"]["head_radius"] = 0.0
        self.assertIn("enter the clearance", one_by_one.problems(p, plate)[0])


if __name__ == "__main__":
    unittest.main()
