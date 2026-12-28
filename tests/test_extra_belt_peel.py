"""Parts too flexible to come off a belt."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import eject, engine, job, profiles
from slicer.project import Item, Project

x = extras.ALL["belt_peel"]
box = shapes.box


def project(tri, thinnest="PLA 1.2", axis="y", **process):
    p = Project({"printer": {**profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "eject_enable": True, "belt_min_thickness": thinnest, "belt_axis": axis},
                 "process": {"brim_width": 0, **process}})
    p.plates[0].items = [Item("Part", p.add_mesh(tri), [[110.0, 110.0]])]
    return p


def said(tri, *args, **over):
    p = project(tri, *args, **over)
    return [t for t in p.problems(p.plates[0]) if "belt" in t]


class Stiffness(unittest.TestCase):
    def test_columns(self):
        h = engine.columns(shapes.join(box(20, 10, 3), box(5, 10, 9), box(6, 10, 2, (14, 0, 6))), 1.0)
        self.assertEqual(h.shape, (10, 20))
        self.assertTrue(np.allclose(h[:, :5], 9))                       # overlapping solids
        self.assertTrue(np.allclose(h[:, 5:], 3))                       # what hangs above does not count
        self.assertEqual(engine.columns(box(5, 5, 5, (0, 0, 2)), 1.0).max(), 0)
        self.assertEqual((engine.columns(shapes.tube(10, 5, 4), 1.0) > 0).sum(), (engine.columns(shapes.tube(10, 5, 4), 1.0) == 4).sum())

    def test_a_pad_is_its_own_thickness(self):
        for t, w in ((0.6, 20), (1.2, 60), (3.0, 35)):
            like = x.pad_like(engine.columns(box(w, 60, t), 1.0))
            self.assertTrue(np.allclose(like, t, atol=1e-3))

    def test_a_rib_stiffens(self):
        """T section: second moment by hand."""
        like = x.pad_like(engine.columns(shapes.join(box(20, 60, 1), box(2, 60, 6, (9, 0, 0))), 1.0))
        a1, a2 = 18 * 1.0, 2 * 6.0
        g = (a1 * 0.5 + a2 * 3) / (a1 + a2)
        inertia = 18 / 12 + a1 * (g - 0.5) ** 2 + 2 * 216 / 12 + a2 * (g - 3) ** 2
        self.assertAlmostEqual(like[30, 10], (12 * inertia / 20) ** (1 / 3), delta=0.05)

    def test_sparse_core(self):
        h = engine.columns(box(20, 60, 5), 1.0)
        rho, c = 0.2, 5 - 1.6
        by_hand = (5 ** 3 - (1 - rho) * c ** 3) ** (1 / 3)
        self.assertAlmostEqual(float(np.median(x.pad_like(h, 1.6, rho))), by_hand, 2)

    def test_table(self):
        self.assertEqual(x.table("PLA 1.2 PETG=1,6"), {"PLA": 1.2, "PETG": 1.6})
        self.assertEqual(x.table("1.4"), {"": 1.4})
        self.assertEqual(x.table("pla: 1.2; tpu 3"), {"PLA": 1.2, "TPU": 3})
        self.assertEqual(x.table("abc"), {})
        self.assertEqual(x.table(x.write({"PLA": 1.2, "": 2})), {"PLA": 1.2, "": 2})


class Checks(unittest.TestCase):
    def test_flat_parts(self):
        self.assertIn("as flexible as a pad of 0.8 mm over 60 mm", said(box(40, 60, 0.8))[0])
        self.assertEqual(said(box(40, 60, 1.2)), [])
        self.assertEqual(said(box(40, 60, 20)), [])
        self.assertEqual(said(box(40, 8, 0.8)), [])                     # too short to follow the roller

    def test_a_thin_tongue_on_a_solid_part(self):
        tri = shapes.join(box(40, 30, 15), box(40, 60, 0.8))
        self.assertIn("over 30 mm", said(tri)[0])
        self.assertIn("over", said(tri, axis="x")[0])                   # hangs at the side: goes round on its own
        self.assertEqual(said(shapes.join(box(40, 60, 0.8), box(4, 60, 6), box(4, 60, 6, (18, 0, 0)), box(4, 60, 6, (36, 0, 0)))), [])       # ribs along the belt

    def test_direction_of_the_belt(self):
        """Ribs across the belt do not stiffen it."""
        tri = shapes.join(box(60, 60, 0.8), *(box(60, 3, 6, (0, y, 0)) for y in (0, 28, 57)))
        self.assertEqual(len(said(tri)), 1)
        self.assertEqual(said(tri, axis="x"), [])

    def test_material(self):
        thin = box(40, 60, 0.8)
        unknown = "Thinnest part for the belt not measured with PLA: print the test pads"
        p = project(thin, "PETG 1.6")
        self.assertIn(unknown, eject.risks(p, p.plates[0]))
        self.assertEqual(p.problems(p.plates[0]), [])                    # not asked again at each slicing
        self.assertEqual(said(thin, ""), [])
        self.assertEqual(len(said(thin, "1.0")), 1)
        p = project(thin, "")
        p.transition["gcode"] = "EJECT_PART RELEASE_TEMP=30"
        self.assertIn(unknown, eject.risks(p, p.plates[0]))
        p.config["printer"]["eject_enable"] = False
        self.assertEqual(eject.risks(p, p.plates[0]), [])

    def test_said_before_a_series(self):
        p = project(box(40, 60, 0.8))
        self.assertEqual(sum("go round the roller" in t for t in eject.risks(p, p.plates[0])), 1)

    def test_the_file_does_not_change(self):
        a, b = (project(box(20, 20, 2), t) for t in ("", "PLA 1.2"))
        self.assertEqual(a.slice_key(a.plates[0]).split()[0:0], [])
        ra, rb = (job.slice_plate(p, p.plates[0]) for p in (a, b))
        self.assertEqual(ra.body, rb.body)


class Pads(unittest.TestCase):
    def test_plate(self):
        for axis in "yx":
            p = project(box(5, 5, 5), axis=axis)
            values = x.thicknesses(p.plate_config(p.plates[0]), 0.4, 0.4, 6)
            self.assertEqual(values, [0.4, 0.8, 1.2, 1.6, 2.0, 2.4])
            plate = x.plate_of_pads(p, values, 3, 60, 20, "Pads")
            p.plates = [plate]
            self.assertEqual(p.problems(plate), [])
            self.assertEqual([len(i.copies) for i in plate.items], [3] * 6)
            size = p.size(plate.items[2])
            self.assertTrue(np.allclose(size, (20, 60, 1.4) if axis == "y" else (60, 20, 1.4), atol=1e-3))
            r = job.slice_plate(p, plate)
            self.assertAlmostEqual(r.height, 2.6, 3)
            self.assertEqual(r.damaged, [])
        with self.assertRaisesRegex(ValueError, "do not fit"):
            x.plate_of_pads(p, values, 10, 100, 40, "Pads")

    def test_limit(self):
        v = [0.4, 0.8, 1.2, 1.6]
        self.assertEqual(x.limit(v, [0, 1, 3, 3], [3] * 4)[0], 2)
        self.assertEqual(x.limit(v, [3, 1, 3, 3], [3] * 4)[0], 2)        # a lucky thin one does not count
        self.assertIsNone(x.limit(v, [3, 3, 3, 2], [3] * 4)[0])
        self.assertIn("limit is below", x.limit(v, [3] * 4, [3] * 4)[1])


class PadsWindow(WindowCase):
    def test_whole_way(self):
        ws = self.w.ws
        ws.set_value("series", "eject_enable", True)

        def make(d):
            d.result_key = "ok"

        def answer(d):
            for w, n in zip(d.fields, (0, 1, 3, 3, 3, 3)):
                w.setValue(n)
            self.assertAlmostEqual(d.found, 1.6)
            d.margin.setChecked(False)
            self.assertAlmostEqual(d.found, 1.2)
            d.margin.setChecked(True)
            d.result_key = "ok"
        with mock.patch("ui.dialogs.Dialog.exec", make):
            self.w.belt_pads()
        self.assertEqual(ws.plate.name, "Pads for the belt, PLA")
        self.assertEqual(ws.project.problems(ws.plate), [])
        with mock.patch("ui.dialogs.Dialog.exec", answer):
            self.w.belt_pads()
        self.assertEqual(ws.project.config["printer"]["belt_min_thickness"], "PLA 1.6")
        ws.add_plate()
        self.add(box(40, 60, 1.2), "Sheet")
        self.assertIn("1.6 mm are needed", " ".join(ws.project.problems(ws.plate)))


if __name__ == "__main__":
    unittest.main()
