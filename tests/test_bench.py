"""Test benches: steps by height, pieces, layout, choice of the best one, interface."""
import collections
import re
import unittest

import numpy as np
from extra_window import WindowCase, shapes

from slicer import bench, engine, job, profiles, schema
from slicer.project import Item, Project

AREA = np.pi * 1.75 ** 2 / 4


def project(nozzle=0.4, bed=220, flavor="klipper", **printer):
    return Project({"printer": {**profiles.printer(flavor, "direct", bed_x=bed, bed_y=bed, bed_z=250, nozzle_diameter=nozzle), **printer}})


def axis(p, key, shape, first=True, short=False):
    every = bench.options(key) if key else None
    if every:
        return bench.Axis(key, every)
    a, b, n = bench.suggested(p, key, shape, first, short)
    return bench.Axis(key, bench.spread(a, b, n, bench.digits(key, shape)))


def by_layer(body):
    """[(z of the layer, its lines)]"""
    out = []
    for text in body.split(";LAYER_CHANGE\n")[1:]:
        out.append((float(re.match(r";Z:([\d.]+)", text)[1]), text))
    return out


class Steps(unittest.TestCase):
    def sliced(self, steps, tri=None, p=None, **process):
        p = p or project()
        p.config["process"].update(process)
        p.plates[0].items = [Item("a", p.add_mesh(shapes.box(20, 20, 12) if tri is None else tri), [[110, 110]])]
        p.plates[0].steps = steps
        return p, job.slice_plate(p, p.plates[0])

    def test_each_value_at_its_height(self):
        for flavor, word in (("klipper", "SET_PRESSURE_ADVANCE ADVANCE="), ("marlin", "M900 K")):
            _p, r = self.sliced([[0, {}], [4, {"nozzle_temperature": 205.0, "pressure_advance": 0.04}], [8, {"nozzle_temperature": 195.0, "bed_temperature": 50.0}]], p=project(flavor=flavor))
            seen = [(z, line) for z, text in by_layer(r.body) for line in text.split("\n") if re.match(r"M104|M140|SET_PRESS|M900", line)]
            self.assertEqual(seen, [(0.4, "M104 S210"), (4.2, "M104 S205"), (4.2, f"{word}0.04"), (8.2, "M104 S195"), (8.2, "M140 S50"), (8.2, f"{word}0")])

    def test_flow_fan_speed_and_flow_limit(self):
        _p, r = self.sliced([[0, {}], [4, {"flow_ratio": 0.9, "outer_wall_speed": 30.0}], [8, {"max_volumetric_speed": 3.0, "fan_min": 20.0, "fan_max": 20.0}]], tri=shapes.box(40, 40, 12), slow_layer_time=0.0)
        m = r.moves
        parts = [m[(m[:, 5] > a + 0.1) & (m[:, 5] < b + 0.01)] for a, b in ((2, 4), (4, 8), (8, 11))]
        walls = [p[p[:, 9] == 0] for p in parts]
        self.assertEqual([round(float(np.median(w[:, 8]))) for w in walls], [50, 30, 40])
        self.assertEqual(set(parts[2][parts[2][:, 9] < engine.TRAVEL][:, 10]), {20})
        _p, plain = self.sliced([[0, {}]], tri=shapes.box(40, 40, 12), slow_layer_time=0.0)

        def used(result, a, b):
            return sum(float(x) for z, text in by_layer(result.body) if a < z < b for x in re.findall(r"^G1 [XY].* E([\d.]+)", text, re.M))
        self.assertAlmostEqual(used(r, 1.1, 4.1), used(plain, 1.1, 4.1), places=3)
        self.assertAlmostEqual(used(r, 4.1, 8.1) / used(plain, 4.1, 8.1), 0.9, delta=0.001)

    def test_what_is_pulled_back_is_given_back(self):
        """Another retraction from one floor to the next: never a gap, never a blob."""
        p, r = self.sliced([[z, {"retraction_length": v}] for z, v in ((0, 0.8), (2, 0.0), (4, 3.0), (6, 0.5), (8, 5.0), (10, 1.0))], tri=shapes.join(shapes.box(8, 8, 12), shapes.box(8, 8, 12, (20, 0, 0))))
        level, least, most = 0.0, 0.0, 0.0
        for line in r.body.split("\n"):
            e = re.match(r"G1( .*)? E(-?[\d.]+)", line)
            if e and (float(e[2]) < 0 or not re.search(r" [XY]", line)):
                level -= float(e[2])
                least, most = min(least, level), max(most, level)
        self.assertAlmostEqual(level, 0.0, places=3)
        self.assertAlmostEqual(least, -p.config["printer"]["retraction_length"], places=3)
        self.assertAlmostEqual(most, 4.2, places=3)

    def test_saved_and_part_of_the_result(self):
        p, _r = self.sliced([[0, {}], [4, {"nozzle_temperature": 205.0}]])
        plate = p.plates[0]
        self.assertTrue(p.is_current(plate))
        plate.steps[1][1]["nozzle_temperature"] = 200.0
        self.assertFalse(p.is_current(plate))
        import tempfile
        from pathlib import Path
        path = Path(tempfile.mkdtemp()) / "a.celeau"
        plate.bench = {"recipe": "temperature"}
        p.save(path)
        q = Project.load(path)
        self.assertEqual((q.plates[0].steps, q.plates[0].bench), (plate.steps, plate.bench))


class Pieces(unittest.TestCase):
    def test_closed_and_turned_outwards(self):
        texts = ["1", "0.25", "210", "-9.5"]
        for name, s in bench.SHAPES.items():
            for k in (1.0, 2.0):
                with self.subTest(name, k=k):
                    tri = {"height": lambda: s.make(texts, "33", k)[0], "tile": lambda: s.make("1.5", "0.2", k),
                           "drawn": lambda: s.make([0.1, 0.2, 0.3] if name == "fit" else [20.0, 45.0, 60.0], texts[:3], "33", k)}[s.kind]()
                    v, inv = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0, return_inverse=True)
                    f, root = inv.reshape(-1, 3), np.arange(len(v))
                    edges = collections.Counter((int(a), int(b)) for t in f for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
                    self.assertTrue(all(edges[b, a] == n for (a, b), n in edges.items()))

                    def find(a):
                        while root[a] != a:
                            a = root[a]
                        return a
                    for t in f:
                        for q in t[1:]:
                            root[find(q)] = find(t[0])
                    body = np.array([find(t[0]) for t in f])
                    volume = np.einsum("ij,ij->i", tri[:, 0].astype(float), np.cross(tri[:, 1], tri[:, 2])) / 6
                    for b in np.unique(body):
                        self.assertGreater(volume[body == b].sum(), 0)
                    self.assertGreaterEqual(float(tri[..., 2].min()), -1e-6)

    def test_the_slopes_have_their_angle(self):
        tri = bench._overhangs([60.0, 45.0, 20.0], ["60", "45", "20"], "", 1.0)
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]).astype(float)
        n /= np.linalg.norm(n, axis=1)[:, None]
        under = n[(n[:, 2] < -0.05) & (n[:, 2] > -0.999)]
        self.assertEqual({round(float(np.degrees(np.arccos(-z)))) for z in under[:, 2]}, {60, 45, 20})

    def test_pins_are_free_in_their_holes(self):
        """Nothing printed joins a pin to its plate, at the gap asked."""
        p = project()
        plate, = bench.build(p, "fit", bench.Axis("", [0.3, 0.5]))
        r = job.slice_plate(p, plate)
        x, y = plate.items[0].copies[0]
        cell = 17.0
        m = r.moves[(r.moves[:, 9] < 9) & (r.moves[:, 5] < 7.5)]
        mid, r_line = (m[:, 0:2] + m[:, 3:5]) / 2, m[:, 6] / 2
        for n, gap in enumerate((0.3, 0.5)):
            c = np.array([x - cell / 2 + n * cell, y + (bench._width("0.3", 1.0) * 0 + 7.4 / 2)])
            d = np.hypot(*(mid - c).T)
            low = m[:, 5] > 1.5
            pin, hole = d[low & (d < 5.0 + gap / 2)] + r_line[low & (d < 5.0 + gap / 2)], d[low & (d > 5.0 + gap / 2)] - r_line[low & (d > 5.0 + gap / 2)]
            self.assertLess(float(pin.max()), 5.05)
            self.assertGreater(float(hole.min()), 5.0 + gap - 0.05)


class Benches(unittest.TestCase):
    def test_every_recipe_prints(self):
        for nozzle in (0.4, 0.8):
            for r in bench.RECIPES:
                with self.subTest(r.key, nozzle=nozzle):
                    p = project(nozzle)
                    a, b = axis(p, r.a, r.shape, short=bool(r.b)), axis(p, r.b, r.shape, first=False) if r.b else None
                    plate, = bench.build(p, r.key, a, b)
                    self.assertEqual(p.problems(plate), [])
                    out = job.slice_plate(p, plate)
                    self.assertEqual(engine.hits(out.moves, 220, 220)[0], 0)
                    self.assertEqual(out.damaged, [])
                    if bench.place(a.key, r.shape, True) == "height":
                        self.assertEqual([s[1][a.key] for s in plate.steps], a.values)
                        self.assertEqual(len(plate.items), len(b.values) if b else 1)
                    elif a.key:
                        self.assertEqual(len(plate.items), len(a.values) * (len(b.values) if b else 1))

    def test_the_flow_asked_is_reached(self):
        """Highest flow: each floor really runs at its own flow on the straight lines."""
        p = project()
        p.config["process"].update(default_acceleration=5000.0, outer_wall_acceleration=5000.0)
        plate, = bench.build(p, "max_flow", bench.Axis("max_volumetric_speed", [5.0, 10.0, 20.0]))
        r = job.slice_plate(p, plate)
        zs = [s[0] for s in plate.steps] + [99]
        for want, z0, z1 in zip((5.0, 10.0, 20.0), zs, zs[1:]):
            m = r.moves[(r.moves[:, 9] == 0) & (r.moves[:, 5] > z0 + 0.6) & (r.moves[:, 5] < z1 - 0.3)]
            long = np.hypot(*(m[:, 3:5] - m[:, 0:2]).T) > 100
            self.assertTrue(long.any())
            got = m[long][:, 8] * (m[long][:, 7] * (m[long][:, 6] - m[long][:, 7] * (1 - np.pi / 4)))
            self.assertAlmostEqual(float(np.median(got)), want, delta=0.02 * want)

    def test_layout_like_on_the_bed(self):
        p = project()
        plate, = bench.build(p, "grid", bench.Axis("outer_wall_speed", [20.0, 40.0, 60.0]), bench.Axis("layer_height", [0.12, 0.2]))
        got = {(i.overrides["outer_wall_speed"], i.overrides["layer_height"]): i.copies[0] for i in plate.items}
        self.assertLess(got[20.0, 0.12][0], got[40.0, 0.12][0])
        self.assertLess(got[20.0, 0.12][1], got[20.0, 0.2][1])
        r = job.slice_plate(p, plate)
        self.assertEqual({round(float(h), 2) for h in np.unique(r.moves[(r.moves[:, 9] == 0) & (r.moves[:, 5] > 0.35), 7])}, {0.12, 0.2})

    def test_a_plate_for_each_value(self):
        p = project()
        plates = bench.build(p, "temperature", bench.Axis("nozzle_temperature", [220.0, 200.0]), bench.Axis("fan_max", [40.0, 100.0]))
        self.assertEqual([q.overrides["fan_max"] for q in plates], [40.0, 100.0])
        self.assertEqual([q.bench["plate"] for q in plates], [0, 1])
        self.assertEqual(len(plates[0].steps), 2)

    def test_refused(self):
        p = project()
        A = bench.Axis
        for args, why in ((("temperature", A("nozzle_temperature", [])), "at least one"), (("temperature", A("nozzle_temperature", [600.0])), "between"),
                          (("grid", A("layer_height", [0.1, 0.2]), None, "tower"), "cannot change with the height"), (("flow", A("flow_ratio", [1 + k / 100 for k in range(50)])), "bench needs"),
                          (("grid", A("outer_wall_speed", [20.0]), A("outer_wall_speed", [30.0])), "two different"), (("grid", A("z_hop", [0.1]), A("fan_max", [30.0])), "whole plate"),
                          (("overhang", A("outer_wall_speed", [20.0])), "another kind"), (("temperature", A("nozzle_temperature", [200.0 + k for k in range(40)])), "at most"),
                          (("bridge", A("", [140.0, 145.0, 150.0]), A("bridge_speed", [10.0 + 5 * k for k in range(9)])), "bench needs")):
            with self.subTest(why), self.assertRaises(ValueError) as e:
                bench.build(p, *args)
            self.assertIn(why, str(e.exception))
        self.assertEqual(len(p.plates), 1)

    def test_the_best_one_goes_in_the_profile(self):
        p = project()
        p.config["filament"].update(nozzle_temperature=210.0, nozzle_temperature_first=215.0)
        plate, = bench.build(p, "temperature", bench.Axis("nozzle_temperature", [220.0, 205.0, 190.0]))
        self.assertEqual(bench.apply(p, plate, 1), [("nozzle_temperature", 210.0, 205), ("nozzle_temperature_first", 215.0, 210)])
        self.assertEqual((p.config["filament"]["nozzle_temperature"], p.config["filament"]["nozzle_temperature_first"], plate.bench["best"]), (205, 210, [1, 0]))
        plate, = bench.build(p, "max_flow", bench.Axis("max_volumetric_speed", [10.0, 20.0]))
        self.assertEqual(bench.chosen(p, plate, 1), [("max_volumetric_speed", 18.0)])
        plate, = bench.build(p, "overhang", bench.Axis("", [60.0, 35.0]))
        self.assertEqual(bench.chosen(p, plate, 1), [("support_threshold", 35.0)])
        plate, = bench.build(p, "top", bench.Axis("flow_ratio", [0.96, 1.0]), bench.Axis("top_surface_speed", [20.0, 40.0]))
        self.assertEqual(bench.chosen(p, plate, 0, 1), [("flow_ratio", 0.96), ("top_surface_speed", 40.0)])
        plate, = bench.build(p, "fit", bench.Axis("", [0.1, 0.2]))
        self.assertEqual(bench.chosen(p, plate, 0), [])

    def test_any_setting_can_be_an_axis(self):
        """Every setting of the list builds something with the values suggested, on the tile and up the tower."""
        p = project()
        for s in schema.SETTINGS:
            if not bench.usable(s):
                continue
            for shape in ("tile", "tower"):
                with self.subTest(s.key, shape=shape):
                    try:
                        plates = bench.build(p, "grid", axis(p, s.key, shape), None, shape)
                    except ValueError as exc:
                        self.assertIn("cannot change with the height", str(exc))
                        continue
                    self.assertTrue(all(q.items for q in plates))


class Interface(WindowCase):
    def test_make_and_choose(self):
        from ui.bench_dialog import BenchDialog, ResultDialog
        w, page = self.w, self.w.prepare_page
        w.settings_page.set_level("complete")
        d = BenchDialog(w, w.ws.project)
        for n in range(len(bench.RECIPES)):
            d.list.setCurrentRow(n)
            d._timer.stop()
            d._draw()
            while d._task is not None:
                self.app.processEvents()
            self.assertTrue(d.ok.isEnabled(), (bench.RECIPES[n].key, d.facts.text()))
        d.list.setCurrentRow(0)
        d.a.count.setValue(4)
        d._timer.stop()
        d._draw()
        while d._task is not None:
            self.app.processEvents()
        d.ok.click()
        w.ws.add_plates(d.make(w.ws.project))
        self.assertEqual(len(w.ws.plate.steps), 4)
        self.assertTrue(page.best_btn.isVisibleTo(page))
        r = ResultDialog(w, w.ws.project, w.ws.plate)
        self.assertFalse(r.ok.isEnabled())
        r.cells[2, 0].click()
        self.assertTrue(r.ok.isEnabled())
        self.assertIn("→", r.what.text())
        r.close()
        w.settings_page.set_level("simple")
        self.assertFalse(page.tool["bench"].isVisibleTo(page))
        self.assertFalse(page.plates.bench_action.isVisible())
        w.settings_page.set_level("complete")

    def test_a_small_bed_gets_fewer_values(self):
        from ui.bench_dialog import BenchDialog
        w = self.w
        w.ws.project.config["printer"].update(bed_x=120.0, bed_y=120.0, bed_z=120.0)
        d = BenchDialog(w, w.ws.project)
        for n, r in enumerate(bench.RECIPES):
            d.list.setCurrentRow(n)
            bench.build(d.snapshot, r.key, d.a.axis(), d.b.axis(), d._shape())
        d.reject()


if __name__ == "__main__":
    unittest.main()
