"""Test bars, measured materials, machine files and print history."""
import math
import unittest

import numpy as np
from test_project import Base

import lab
from slicer import job, schema, specimens
from slicer.project import Project


def closed(tri):
    """Every edge is shared by two triangles, in opposite directions."""
    count = {}
    for t in np.round(tri.astype(float), 4):
        p = [tuple(v) for v in t]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            count[p[a], p[b]] = count.get((p[a], p[b]), 0) + 1
    return all(n == 1 and count.get((b, a)) == 1 for (a, b), n in count.items())


def volume(tri):
    t = tri.astype(float)
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


class Bars(Base):
    def test_shapes(self):
        for size, (length, _n, width, ends, _r, thick) in specimens.SIZES.items():
            bar = specimens.tension_bar(size)
            for way in ("XY", "XZ", "ZX"):
                tri = specimens._turn(bar, way)
                self.assertTrue(closed(tri), (size, way))
                self.assertAlmostEqual(volume(tri), volume(bar), 1)
                self.assertGreater(volume(tri), length * width * thick)     # outward faces
            self.assertAlmostEqual(np.ptp(bar[..., 0]), length, 3)
            self.assertAlmostEqual(np.ptp(bar[..., 1]), ends, 3)
        x = np.abs(specimens.tension_bar("standard")[..., 0])
        self.assertAlmostEqual(2 * sorted(set(np.round(x, 2).ravel()))[-2], 109.3, 1)   # broad parallel distance of type 1A
        up = specimens._turn(specimens.tension_bar("small"), "ZX")
        self.assertAlmostEqual(np.ptp(up[..., 2]), 75, 3)

    def test_plates_are_solid_numbered_and_sliceable(self):
        p = Project()
        plates, bars = specimens.build(p, [g.key for g in specimens.GROUPS], 3, "small")
        self.assertEqual(len(plates), 11)
        self.assertEqual(len(bars), 6 * 3 + 5 * 3)
        self.assertEqual([b.number for b in bars if b.group == "infill"], list(range(1, 16)))
        for q in plates:                                            # only values that the settings know
            for k, v in {**q.overrides, **q.items[0].overrides}.items():
                if schema.BY_KEY[k].choices:
                    self.assertIn(v, [c for c, _t in schema.BY_KEY[k].choices], k)
        self.assertEqual({(b.walls, b.infill) for b in bars if b.group == "infill"}, set(specimens.INFILL_CASES))
        for plate in plates:
            self.assertEqual(p.problems(plate), [], plate.name)
        flat = plates[0]
        r = job.slice_plate(p, flat)
        area = p.config["filament"]["filament_diameter"] ** 2 * math.pi / 4
        model = 3 * volume(p.geometry(flat.items[0]))
        self.assertAlmostEqual(r.filament_mm * area / model, 1, delta=0.08)      # full, not hollow
        up = next(q for q in plates if q.name == "Tension, upright")
        self.assertAlmostEqual(job.slice_plate(p, up).height, 75, delta=0.2)
        specimens.build(p, [g.key for g in specimens.GROUPS], 5, "standard")     # the default count fits a 220 mm bed
        with self.assertRaises(ValueError):
            specimens.build(p, [], 5, "small")

    def test_tension_on_edge_is_supported(self):
        p = Project()
        for size in specimens.SIZES:
            (plate,), _bars = specimens.build(p, ["tension_XZ"], 1, size)
            job.slice_plate(p, plate)
            text, z, seen = plate.gcode, 0.0, []
            for line in text.splitlines():
                if line.startswith(";Z:"):
                    z = float(line[3:])
                elif line == ";TYPE:Support" or line == ";TYPE:Support material" or line.startswith(";TYPE:Support"):
                    seen.append(z)
            under = (specimens.SIZES[size][3] - specimens.SIZES[size][2]) / 2
            self.assertTrue(seen, size)
            self.assertLess(max(seen), under + 0.01)            # only under the narrow middle
            self.assertGreater(max(seen), under - 0.8)

    def test_expected_force(self):
        self.assertAlmostEqual(specimens.expected_force(specimens.BY_KEY["tension_XY"], "standard", 50), 2000)
        self.assertAlmostEqual(specimens.expected_force(specimens.BY_KEY["bending_XY"], "small", 60), 100)


class Results(Base):
    def material(self, name="PLA grey", copies=5):
        _plates, bars = specimens.build(Project(), ["tension_XY", "tension_ZX", "bending_XY"], copies, "small")
        return lab.add_bars(name, {"layer_height": 0.2}, bars)

    def test_strength_spread_and_direction(self):
        mid = self.material()
        rows = lab.bars(mid)
        for b, f in zip(rows, [1000, 1020, 980, 1010, 990, 500, 510, 490, 505, 495]):
            lab.set_bar(b["id"], force=float(f))
        flat, up, bend = lab.results(lab.bars(mid))
        self.assertAlmostEqual(flat.mean, 50)                       # 1000 N on 5 x 4 mm
        self.assertAlmostEqual(flat.deviation, math.sqrt(0.625), 6)
        self.assertAlmostEqual(flat.low, 50 - 3.407 * math.sqrt(0.625), 6)
        self.assertEqual((bend.tested, bend.planned, bend.mean), (0, 5, None))
        self.assertAlmostEqual(lab.layer_ratio([flat, up, bend]), 0.5)
        lab.set_bar(rows[0]["id"], excluded=1)
        self.assertEqual(lab.results(lab.bars(mid))[0].tested, 4)

    def test_too_few_bars_give_no_design_value(self):
        mid = self.material(copies=2)
        for b in lab.bars(mid):
            lab.set_bar(b["id"], force=100.0)
        self.assertIsNone(lab.results(lab.bars(mid))[0].low)
        self.assertEqual(lab.factor(17), lab.factor(15))            # never the factor of a larger batch

    def test_same_name_needs_the_same_settings(self):
        mid = self.material()
        self.assertEqual(self.material(), mid)
        self.assertEqual({b["batch"] for b in lab.bars(mid)}, {1, 2})
        with self.assertRaisesRegex(ValueError, "layer_height"):
            lab.add_bars("PLA grey", {"layer_height": 0.3}, [])
        lab.delete_material(mid)
        self.assertEqual((lab.materials(), lab.bars(mid)), ([], []))

    def test_forces_typed_by_hand(self):
        self.assertEqual(lab.parse_force("85,5"), 85.5)
        self.assertAlmostEqual(lab.parse_force("8.5 kg"), 83.3565, 3)
        self.assertEqual(lab.parse_force("1.2 kN"), 1200)
        self.assertIsNone(lab.parse_force(" "))
        for bad in ("-3", "abc", "0", "5 lb"):
            with self.assertRaises(ValueError):
                lab.parse_force(bad)


class MachineFiles(Base):
    BEND = {"kind": "bending", "width": 10.0, "thickness": 4.0, "span": 64.0, "slope": None, "modulus": None}
    PULL = {"kind": "tension", "width": 5.0, "thickness": 4.0, "span": None, "slope": None, "modulus": None}

    def test_bending_modulus_in_a_french_export(self):
        slope = 4 * 10 * 4 ** 3 * 3000 / 64 ** 3                    # 3000 MPa
        text = "Essai;flexion\n\nTemps;Déplacement;Force\ns;mm;N\n"
        text += "\n".join(f"{k / 10};{k * 0.02:.3f};{slope * max(0, k * 0.02 - 0.3):.4f}".replace(".", ",") for k in range(200))
        (self.dir / "a.csv").write_bytes(text.encode("cp1252"))
        m = lab.measures(self.BEND, lab.read_curve(self.dir / "a.csv"))
        self.assertAlmostEqual(lab.modulus({**self.BEND, **m}) / 3000, 1, delta=0.01)   # the slack at the start is removed
        self.assertAlmostEqual(m["force"], slope * (199 * 0.02 - 0.3), 2)

    def test_tension_modulus_needs_the_extensometer(self):
        head = "Time (s)\tCrosshead (mm)\tLoad (kN)\tStrain (%)\n"
        rows = [f"{k}\t{k * 0.05}\t{2500 * 20 * k * 1e-4 / 1000}\t{k * 1e-2}" for k in range(100)]
        (self.dir / "b.txt").write_text(head + "\n".join(rows))
        m = lab.measures(self.PULL, lab.read_curve(self.dir / "b.txt"))
        self.assertAlmostEqual(m["modulus"], 2500, 0)
        self.assertAlmostEqual(m["force"], 495, 3)
        (self.dir / "c.csv").write_text("Load,Extension\n0,0\n100,1\n-5,2\n")
        c = lab.read_curve(self.dir / "c.csv")
        self.assertIsNone(lab.measures(self.PULL, c)["modulus"])    # the crosshead also bends the machine
        self.assertEqual(max(c.force), 100)

    def test_compression_sign_and_unreadable_files(self):
        (self.dir / "a.csv").write_text("Force;Travel mm displacement\n0;0\n-50;-1\n-80;-2\n")
        c = lab.read_curve(self.dir / "a.csv")
        self.assertEqual((max(c.force), c.move[-1]), (80, 2))
        for text, words in (("hello", "no table"), ("a;b\n1;2\n", "force column"), ("Force;x\n0;1\n0;2\n", "zero")):
            (self.dir / "x.csv").write_text(text)
            with self.assertRaisesRegex(ValueError, words):
                lab.read_curve(self.dir / "x.csv")


class History(Base):
    def test_a_number_leads_to_its_plate(self):
        plates = [{"name": "A", "count": 3, "settings": {}}, {"name": "B", "count": 2, "settings": {}}]
        pid = lab.add_print("s.gcode", 100, "S", 10, list(range(1, 11)), plates)
        r = lab.prints()[0]
        self.assertEqual([lab.plate_of(r, n)["name"] for n in (1, 3, 4, 5, 6, 10)], ["A", "A", "B", "B", "A", "B"])
        lab.outcome("folder/s.gcode", 100, "cancelled", 6)
        self.assertEqual((lab.prints()[0]["state"], lab.prints()[0]["done"]), ("cancelled", 6))
        tid = lab.add_part_test(pid, 4, "Pull", 85.0, True, "Hook", "")
        self.assertEqual(lab.prints()[0]["tests"], 1)
        with self.assertRaises(ValueError):
            lab.add_part_test(pid, 11, "Pull", 85.0, True, "", "")
        lab.delete_part_test(tid)
        lab.delete_print(pid)
        self.assertEqual(lab.prints(), [])


if __name__ == "__main__":
    unittest.main()
