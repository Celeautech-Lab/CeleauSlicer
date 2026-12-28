"""The extruder stops before the end of a line."""
import unittest

import numpy as np
from extra_window import extras, shapes  # noqa: F401
from test_engine import run

from slicer import bench, engine, job, profiles, schema
from slicer.project import Project

AREA = np.pi / 4 * 1.75 ** 2


def lines(body: str) -> list[tuple[bool, float, float]]:
    """(printed, length, E) of every move of the body in the plane."""
    x = y = 0.0
    out = []
    for text in body.splitlines():
        if not text.startswith(("G0 ", "G1 ")):
            continue
        w = {t[0]: float(t[1:]) for t in text.split()[1:]}
        nx, ny = w.get("X", x), w.get("Y", y)
        if (nx, ny) != (x, y):
            out.append((text.startswith("G1"), float(np.hypot(nx - x, ny - y)), w.get("E", 0.0)))
        x, y = nx, ny
    return out


def ends(body: str) -> list[float]:
    """Lengths drawn without filament just before each travel."""
    out, run_ = [], 0.0
    for printed, length, e in lines(body):
        if printed and e == 0:
            run_ += length
        else:
            if run_:
                out.append(run_)
            run_ = 0.0
    return out


class Coast(unittest.TestCase):
    PART = shapes.join(shapes.box(8, 8, 3), shapes.box(8, 8, 3, (40, 0, 0)))
    FLAT = {"infill_density": 0.0, "top_layers": 0, "bottom_layers": 0, "top_thickness": 0.0, "wall_count": 1, "wipe_distance": 0.0, "z_hop": 0.0}

    def test_volume_left_before_each_travel(self):
        plain, less = (run(self.PART, coast_volume=v, **self.FLAT) for v in (0.0, 0.2))
        self.assertEqual(ends(plain.body), [])
        got, line = ends(less.body), engine_area(0.42, 0.2)
        self.assertEqual(len(got), len(less.layers))        # the next layer starts on the part where the last one ended: a single travel for each
        self.assertTrue(all(abs(v - 0.2 / line) < 0.02 for v in got[1:]), got)          # the first layer has wider lines
        self.assertAlmostEqual((plain.filament_mm - less.filament_mm) * AREA, 0.2 * len(got), delta=0.2)
        # The head draws the same lines at the same speed.
        self.assertAlmostEqual(sum(q[1] for q in lines(plain.body)), sum(q[1] for q in lines(less.body)), 1)
        self.assertAlmostEqual(less.time_s / plain.time_s, 1, 2)
        self.assertEqual(engine.hits(less.moves, 220, 220)[0], 0)

    def test_never_more_than_a_quarter_of_a_line(self):
        plain, much = (run(self.PART, coast_volume=v, **self.FLAT) for v in (0.0, 50.0))
        share = 2 * (1 - much.filament_mm / plain.filament_mm)                       # one part out of two at each layer
        self.assertGreater(share, 0.23)
        self.assertLess(share, 0.28)
        self.assertLessEqual(max(ends(much.body)), 0.25 * 4 * 8)

    def test_travels_inside_the_part_keep_everything(self):
        """Without leaving the part, nothing shows: the lines stay whole."""
        full = {"skirt_loops": 0, "infill_density": 30.0, "coast_volume": 0.2}
        r = run(shapes.box(30, 30, 3), **full)
        self.assertLess(len(ends(r.body)), 4 * len(r.layers))
        plain = run(shapes.box(30, 30, 3), **{**full, "coast_volume": 0.0})
        self.assertLess(1 - r.filament_mm / plain.filament_mm, 0.03)

    def test_without_retraction(self):
        r = run(self.PART, coast_volume=0.2, retraction_length=0.0, **self.FLAT)
        self.assertGreaterEqual(len(ends(r.body)), len(r.layers) - 1)

    def test_nothing_changes_without_it(self):
        self.assertEqual(run(self.PART).body, run(self.PART, coast_volume=0.0).body)

    def test_layers_stay_in_order(self):
        """The last line of a layer is cut before the next one starts."""
        r = run(self.PART, coast_volume=0.3)
        for layer in r.layers:
            m = r.moves[int(layer[3]):int(layer[4])]
            printed = m[m[:, 9] < engine.TRAVEL]
            self.assertLess(np.ptp(printed[:, 5]), 1e-3)


class Bench(unittest.TestCase):
    def test_each_floor_has_its_own(self):
        p = Project({"printer": {**profiles.printer("klipper", "direct", bed_x=250, bed_y=220, bed_z=250, nozzle_diameter=0.4), "retraction_length": 0.0}})
        a, b, n = bench.suggested(p, "coast_volume", "tubes")
        self.assertEqual(a, 0)
        self.assertIn(n, range(5, 9))
        values = bench.spread(a, b, n, bench.digits("coast_volume"))
        plate, = bench.build(p, "coast", bench.Axis("coast_volume", values))
        r = job.slice_plate(p, plate)
        self.assertEqual((engine.hits(r.moves, 250, 220)[0], r.damaged), (0, []))
        self.assertGreater(len(ends(r.body)), 50)
        self.assertEqual(schema.BY_KEY["coast_volume"].default, 0.0)


def engine_area(w: float, h: float) -> float:
    return (w - h) * h + np.pi / 4 * h * h


if __name__ == "__main__":
    unittest.main()
