"""The engine, checked on its G-code: deposited volume, position, modes, options."""
import re
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

import shapes  # noqa: E402
from slicer import engine, schema  # noqa: E402


def run(tri, at=((110, 110),), progress=None, pauses=None, **over):
    cfg = schema.defaults() | {"skirt_loops": 0, "elephant_foot": 0.0} | over
    return engine.run(cfg, [engine.MeshInput(tri, cfg, list(at))], progress, pauses)


def replay(body):
    """Independent reading of the G-code: extrusions as (x0, y0, x1, y1, z, e, type)."""
    x = y = z = 0.0
    kind, out, e_total = "", [], 0.0
    for line in body.splitlines():
        if line.startswith(";TYPE:"):
            kind = line[6:]
        if not re.match(r"G[01] ", line):
            continue
        w = {t[0]: float(t[1:]) for t in line.split()[1:]}
        nx, ny, z = w.get("X", x), w.get("Y", y), w.get("Z", z)
        e_total += w.get("E", 0)
        if w.get("E", 0) > 0 and (nx, ny) != (x, y):
            out.append((x, y, nx, ny, z, w["E"], kind))
        x, y = nx, ny
    return out, e_total


class Volume(unittest.TestCase):
    """A 100 % infill part must contain the volume of its model."""

    def check(self, tri, tol, **over):
        r = run(tri, infill_density=100.0, **over)
        got, want = sum(r.volumes.values()), shapes.volume(tri)
        self.assertLess(abs(got / want - 1), tol, f"{got:.0f} mm3 deposited for {want:.0f}")
        return r

    def test_cube(self):
        self.check(shapes.box(30, 20, 10), 0.012)

    def test_cylinder(self):
        self.check(shapes.cylinder(12, 10), 0.02)

    def test_tube(self):
        self.check(shapes.tube(12, 6, 10), 0.025)

    def test_sphere(self):
        self.check(shapes.sphere(12), 0.05)

    def test_large_nozzle(self):
        self.check(shapes.box(40, 40, 12), 0.02, nozzle_diameter=0.8, layer_height=0.4, first_layer_height=0.4)

    def test_overlapping_shells_count_once(self):
        r = run(shapes.join(shapes.box(20, 20, 5), shapes.box(20, 20, 5, (5, 0, 0))), infill_density=100.0)
        self.assertAlmostEqual(sum(r.volumes.values()) / (25 * 20 * 5), 1, delta=0.02)


class Infill(unittest.TestCase):
    def test_density_of_every_pattern(self):
        for pattern, _ in schema.BY_KEY["infill_pattern"].choices:
            if pattern == "adaptive_cubic":                        # denser near the surfaces on purpose: tests/test_patterns.py
                continue
            with self.subTest(pattern=pattern):
                r = run(shapes.box(80, 80, 8), infill_density=20.0, infill_pattern=pattern)
                layers = [i for i in range(len(r.layers)) if 6 <= i < len(r.layers) - 7]
                vol = 0
                for i in layers:
                    m = r.moves[int(r.layers[i][3]):int(r.layers[i][4])]
                    m = m[m[:, 9] == 6]
                    vol += (np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]) * ((m[:, 6] - m[:, 7]) * m[:, 7] + np.pi / 4 * m[:, 7] ** 2)).sum()
                inside = (80 - 2 * (0.42 + 2 * 0.45)) ** 2 * 0.2 * len(layers)
                self.assertAlmostEqual(vol / inside, 0.20, delta=0.03)


class Geometry(unittest.TestCase):
    def test_outside_size_is_the_model_size(self):
        r = run(shapes.box(30, 20, 10), at=[(50, 60)])
        for got, want in zip(r.bounds, (50, 60, 0, 80, 80, 10)):
            self.assertAlmostEqual(got, want, delta=0.02)

    def test_thin_wall_is_one_line(self):
        r = run(shapes.box(30, 0.6, 5))
        self.assertGreater(r.volumes.get("Gap fill", 0) / (30 * .6 * 5), 0.85)
        self.assertNotIn("Gap fill", run(shapes.box(30, 5, 5), thin_walls=False, gap_fill=False).volumes)

    def test_variable_width_walls_fill_every_thickness(self):
        for k in range(12, 61, 3):
            t = k / 20
            r = run(shapes.box(60, t, 4), infill_density=100.0)
            self.assertAlmostEqual(sum(r.volumes.values()) / (60 * t * 4), 0.965, delta=0.05, msg=f"{t} mm")
            self.assertAlmostEqual(r.bounds[4] - r.bounds[1], t, delta=0.03)
            m = r.moves[r.moves[:, 9] < 12]
            self.assertGreater(m[:, 6].min(), 0.2)
        fixed = run(shapes.box(60, 0.7, 4), adaptive_walls=False)
        self.assertGreater(sum(fixed.volumes.values()) / (60 * 0.7 * 4), 1.05)     # what it corrects

    def test_painted_seam(self):
        cfg = schema.defaults() | {"skirt_loops": 0}
        tri = shapes.cylinder(10, 8)
        paint = np.array([[4, 10 * np.cos(2), 10 * np.sin(2), z, 1.5] for z in range(9)], float)
        r = engine.run(cfg, [engine.MeshInput(tri, cfg, [(110, 110)], paint=paint)])
        for a, b in r.layers[:, 3:5].astype(int):
            m = r.moves[a:b]
            start = m[np.argmax(m[:, 9] == 0), :2] - 110
            self.assertLess(np.hypot(*(start - [9.8 * np.cos(2), 9.8 * np.sin(2)])), 0.6)
        self.assertNotIn("Support", r.volumes)

    def test_wedge_stays_inside_the_model(self):
        tri = np.array([[0, 0], [30, 0], [0, 3]], float)
        lo, hi = np.c_[tri, np.zeros(3)], np.c_[tri, np.full(3, 4.0)]
        faces = [lo[[0, 2, 1]], hi]
        for i in range(3):
            j = (i + 1) % 3
            faces += [np.array([lo[i], lo[j], hi[j]]), np.array([lo[i], hi[j], hi[i]])]
        r = run(np.array(faces, np.float32), at=[(50, 50)])
        m = r.moves[r.moves[:, 9] < 12]
        n = np.array([3, 30]) / np.hypot(3, 30)              # outside normal of the slope
        out = np.maximum((m[:, 3:5] - [50, 50]) @ n - 90 / np.hypot(3, 30), 50 - m[:, 4]) + m[:, 6] / 2
        self.assertLess(out.max(), 0.06)
        self.assertGreater(sum(r.volumes.values()) / 180, 0.85 * 0.6)

    def test_bridge_spans_the_short_side(self):
        table = shapes.join(shapes.box(5, 30, 10), shapes.box(5, 30, 10, (25, 0, 0)), shapes.box(30, 30, 3, (0, 0, 10)))
        r = run(table)
        b = r.moves[r.moves[:, 9] == 5]
        d = np.abs(b[:, 3:5] - b[:, :2]).sum(0)
        self.assertGreater(d[0], 10 * d[1])      # lines go from one leg to the other

    def test_supports_only_where_needed(self):
        table = shapes.join(shapes.box(8, 20, 20, (16, 0, 0)), shapes.box(40, 20, 4, (0, 0, 20)))
        self.assertNotIn("Support", run(table).volumes)
        for kind in ("tree", "grid"):
            r = run(table, support_enable=True, support_type=kind)
            self.assertGreater(r.volumes["Support"], 50)
            s = r.moves[np.isin(r.moves[:, 9], (8, 9))]
            leg = (s[:, 0] > 110 + 16) & (s[:, 0] < 110 + 24) & (s[:, 1] > 110) & (s[:, 1] < 130)
            self.assertFalse(leg.any(), "support inside the part")
            self.assertLess(s[:, 5].max(), 20 - 0.19, "no vertical gap")
        self.assertNotIn("Support", run(shapes.box(20, 20, 20), support_enable=True).volumes)

    def test_plate_only_supports_do_not_stand_on_the_part(self):
        c = shapes.join(shapes.box(5, 20, 20), shapes.box(30, 20, 4), shapes.box(30, 20, 4, (0, 0, 20)))
        self.assertIn("Support", run(c, support_enable=True).volumes)
        self.assertNotIn("Support", run(c, support_enable=True, support_plate_only=True).volumes)

    def test_brim_skirt_and_elephant_foot(self):
        a = run(shapes.box(20, 20, 2), brim_width=5.0)
        self.assertAlmostEqual(a.bounds[0], 105, delta=0.5)
        b = run(shapes.box(20, 20, 2), skirt_loops=2, skirt_distance=5.0)
        self.assertLess(b.bounds[0], 105)
        c = run(shapes.box(20, 20, 2), elephant_foot=0.2)
        first = c.moves[:int(c.layers[0][4])]
        self.assertAlmostEqual(first[first[:, 9] == 0][:, 0].min(), 110 + 0.2 + 0.25, delta=0.03)

    def test_xy_compensation(self):
        self.assertAlmostEqual(run(shapes.box(20, 20, 2), xy_compensation=0.1).bounds[0], 109.9, delta=0.02)

    def test_adaptive_layers(self):
        cfg = dict(adaptive_layers=True)
        flat, ball = run(shapes.box(20, 20, 20), **cfg), run(shapes.sphere(10), **cfg)
        self.assertGreater(len(ball.layers), len(flat.layers))
        self.assertAlmostEqual(ball.layers[:, 1].sum(), 20, delta=0.3)
        self.assertLessEqual(ball.layers[:, 1].max(), 0.281)

    def test_spiral_vase_rises_continuously(self):
        r = run(shapes.cylinder(15, 10), spiral_vase=True)
        m = r.moves[(r.moves[:, 9] == 0) & (r.moves[:, 5] > 1.5)]
        self.assertGreater(len(np.unique(np.round(m[:, 5], 3))), 500)
        self.assertTrue((np.diff(m[:, 5]) >= -1e-4).all())
        self.assertNotIn("Top surface", r.volumes)

    def test_damaged_mesh_is_reported_and_still_sliced(self):
        tri = np.delete(shapes.box(20, 20, 10), 4, axis=0)
        r = run(tri)
        self.assertEqual(r.damaged, [0])
        self.assertGreater(sum(r.volumes.values()), 1000)
        self.assertEqual(run(shapes.box(20, 20, 10)).damaged, [])

    def test_seam_is_aligned(self):
        r = run(shapes.cylinder(10, 8), seam_position="aligned")
        starts = []
        for z, _h, _t, a, b in r.layers:
            m = r.moves[int(a):int(b)]
            i = np.argmax(m[:, 9] == 0)
            starts.append(m[i, :2])
        self.assertLess(np.ptp(np.array(starts[1:]), axis=0).max(), 0.6)


class Tools(unittest.TestCase):
    def test_cut_keeps_the_volume_and_gives_closed_parts(self):
        for tri, z in ((shapes.tube(12, 6, 10), 4.0), (shapes.sphere(9), 7.3), (shapes.box(20, 20, 10), 5.0)):
            low, up = engine.cut(tri, z)
            self.assertAlmostEqual((shapes.volume(low) + shapes.volume(up)) / shapes.volume(tri), 1, delta=1e-3)
            self.assertGreater(shapes.volume(low), 0)
            self.assertLessEqual(low[..., 2].max(), z + 1e-3)
            up = up - np.array([0, 0, z], np.float32)
            for part in (low, up):
                self.assertEqual(run(part).damaged, [])

    def test_picture(self):
        png = engine.picture(shapes.sphere(9), 32)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")

    def test_pressure_advance(self):
        self.assertIn("SET_PRESSURE_ADVANCE ADVANCE=0.035\n", run(shapes.box(9, 9, 1), pressure_advance=0.035).body)
        self.assertIn("M900 K0.4\n", run(shapes.box(9, 9, 1), pressure_advance=0.4, gcode_flavor="marlin").body)
        self.assertNotIn("PRESSURE", run(shapes.box(9, 9, 1)).body)


class Output(unittest.TestCase):
    def test_gcode_matches_the_statistics(self):
        r = run(shapes.sphere(8), at=[(40, 40), (80, 40)])
        moves, e = replay(r.body)
        deposited = sum(m[5] for m in moves)
        self.assertAlmostEqual(deposited / r.filament_mm, 1, delta=0.002)
        # The body ends retracted: the header retracts once, so a series stays balanced.
        self.assertAlmostEqual(e - deposited, 0, delta=0.05)
        for x0, y0, x1, y1, *_ in moves:
            self.assertTrue(30 < x1 < 90 and 30 < y1 < 50)

    def test_reading_the_gcode_back_gives_the_same_moves(self):
        r = run(shapes.sphere(8), support_enable=True)
        moves, layers = engine.view(r.body)
        self.assertEqual(len(layers), len(r.layers))
        a, b = r.moves[r.moves[:, 9] < 12], moves[moves[:, 9] < 12]
        self.assertAlmostEqual(len(a), len(b), delta=len(a) * 0.002)
        self.assertEqual(set(a[:, 9]), set(b[:, 9]))
        la, lb = (np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]).sum() for m in (a, b))
        self.assertAlmostEqual(la / lb, 1, delta=0.002)

    def test_body_is_self_contained(self):
        head = run(shapes.box(10, 10, 2)).body.split(";LAYER_CHANGE")[0].split()
        for word in ("G90", "M83", "M107", "S215", "S60", "RESET=1"):
            self.assertIn(word, head)

    def test_first_move_lifts_then_travels_then_lowers(self):
        moves = [x for x in run(shapes.box(10, 10, 2)).body.splitlines() if x.startswith(("G0", "G1"))]
        self.assertRegex(moves[0], r"^G0 Z2 ")
        self.assertRegex(moves[1], r"^G0 X[\d.]+ Y[\d.]+")
        self.assertRegex(moves[2], r"^G0 Z0\.2 ")

    def test_volumetric_limit(self):
        r = run(shapes.box(30, 30, 4), max_volumetric_speed=3.0, slow_layer_time=0.0)
        m = r.moves[r.moves[:, 9] < 12]
        self.assertLessEqual((((m[:, 6] - m[:, 7]) * m[:, 7] + np.pi / 4 * m[:, 7] ** 2) * m[:, 8]).max(), 3.02)

    def test_minimum_layer_time(self):
        r = run(shapes.box(8, 8, 4), slow_layer_time=10.0)
        self.assertGreater(r.layers[2:-1, 2].min(), 9)

    def test_marlin_has_no_klipper_command(self):
        body = run(shapes.box(10, 10, 2), gcode_flavor="marlin").body
        for word in ("EXCLUDE_OBJECT", "SET_VELOCITY_LIMIT", "SET_PRINT_STATS_INFO"):
            self.assertNotIn(word, body)
        self.assertIn("M204 S", body)

    def test_pause_and_cancel_and_errors(self):
        self.assertIn(";Z:0.6\n;HEIGHT:0.2\n; custom G-code\nPAUSE", run(
            shapes.box(10, 10, 2), pauses={3: "PAUSE"}, gcode_flavor="marlin").body)
        with self.assertRaises(engine.Cancelled):
            run(shapes.box(30, 30, 30), progress=lambda f: True)
        with self.assertRaises(engine.EngineError):
            run(shapes.box(30, 30, 30), layer_height=0.9)

    def test_same_input_same_output(self):
        a, b = (run(shapes.sphere(8), support_enable=True, fuzzy_skin=True).body for _ in range(2))
        self.assertEqual(a, b)


class Brim(unittest.TestCase):
    def test_stays_on_the_bed(self):
        part = shapes.box(20, 20, 2)
        far = run(part, brim_width=8.0)
        near = run(part, at=((1, 100),), brim_width=8.0)
        self.assertGreater(near.bounds[0], -0.01)
        self.assertLess(near.volumes["Skirt / brim"], 0.85 * far.volumes["Skirt / brim"])
        corner = run(part, at=((199.5, 199.5),), brim_width=8.0, bed_x=220.0, bed_y=220.0)
        self.assertLess(max(corner.bounds[3:5]), 220.01)


class Inside(unittest.TestCase):
    """G-code between two moves of a layer."""

    def of(self, stops, **over):
        cfg = schema.defaults() | over
        return engine.run(cfg, [engine.MeshInput(shapes.cylinder(10, 3), cfg, [(110, 110)])], stops=stops)

    def test_after_this_move(self):
        for over in ({}, {"arc_fitting": True}):
            plain = self.of([], **over)
            row = plain.layers[6]
            rank = int(row[4] - row[3]) // 2
            x, y = map(float, plain.moves[int(row[3]) + rank][3:5])
            r = self.of([[7, rank, x, y, "PAUSE"]], **over)
            lines, at = r.body.splitlines(), None
            for k, line in enumerate(lines):
                if line == "PAUSE":
                    at = k
            self.assertEqual(lines.count("PAUSE"), 1)
            self.assertEqual(lines[at - 1], "; custom G-code")
            self.assertEqual(sum(line == ";LAYER_CHANGE" for line in lines[:at]), 7)
            back = re.match(r"G0 X([\d.]+) Y([\d.]+) F", lines[at + 3])
            self.assertAlmostEqual(float(back[1]), x, 2)
            self.assertAlmostEqual(float(back[2]), y, 2)
            before = next(line for line in reversed(lines[:at]) if line[:2] in ("G0", "G1", "G2", "G3") and "X" in line)
            self.assertAlmostEqual(float(re.search(r"X([\d.]+)", before)[1]), x, 2)
            e = [sum(float(v) for v in re.findall(r"^G[123] .*?E(-?[\d.]+)", q.body, re.M)) for q in (plain, r)]
            self.assertAlmostEqual(*e, 2)

    def test_the_layer_changed_since(self):
        r = self.of([[7, 5, 115.0, 110.0, "PAUSE"], [900, 0, 0.0, 0.0, "PAUSE"]], wall_count=4)
        self.assertEqual(r.body.count("PAUSE"), 1)


if __name__ == "__main__":
    unittest.main()
