"""Curved top surfaces: true to the shape, no lost plastic, and never where the nozzle has no room."""
import ctypes as C
import math
import re
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import extras  # noqa: E402
import shapes  # noqa: E402
from slicer import engine, job, profiles, schema  # noqa: E402
from slicer.project import Item, Project  # noqa: E402

ON = {"curved_tops": True, "nozzle_angle": 40.0, "nozzle_reach": 6.0}
AT = 110.0


def field(f, w, d, n=60, m=1):
    """Closed solid under z = f(x, y), a rectangle centred on 0."""
    x, y = np.meshgrid(np.linspace(-w / 2, w / 2, n + 1), np.linspace(-d / 2, d / 2, m + 1))
    p, q, out = np.stack([x, y, f(x, y)], -1), np.stack([x, y, 0 * x], -1), []

    def quads(a, b, c, e):
        out.extend((np.stack([a, b, c], -2).reshape(-1, 3, 3), np.stack([a, c, e], -2).reshape(-1, 3, 3)))
    quads(p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1])
    quads(q[:-1, :-1], q[1:, :-1], q[1:, 1:], q[:-1, 1:])
    quads(q[0, :-1], q[0, 1:], p[0, 1:], p[0, :-1])
    quads(p[-1, :-1], p[-1, 1:], q[-1, 1:], q[-1, :-1])
    quads(p[:-1, 0], p[1:, 0], q[1:, 0], q[:-1, 0])
    quads(q[:-1, -1], q[1:, -1], p[1:, -1], p[:-1, -1])
    return np.concatenate(out).astype(np.float32)


def slope(angle, w=40, d=30, low=4.0):
    return lambda x, y: low + (x + w / 2) * math.tan(math.radians(angle)) + 0 * y


def cut(tri, at=((AT, AT),), **more):
    cfg = {**schema.defaults(), **ON, **more}
    return engine.run(cfg, [engine.MeshInput(tri, cfg, list(at), "part")]), cfg


def meeting(r, cfg):
    """Depth of the worst meeting of the nozzle with something printed, more than one sheet above its line."""
    m, k = np.ascontiguousarray(r.moves, np.float32), C.c_int64()
    f = engine.library().csl_cone_hits
    f.restype = C.c_double
    return f(C.c_void_p(m.ctypes.data), C.c_int64(len(m)), *(C.c_double(v) for v in (
        cfg["bed_x"], cfg["bed_y"], cfg["nozzle_flat"] / 2, math.tan(math.radians(cfg["nozzle_angle"])), cfg["nozzle_reach"],
        math.tan(math.radians(min(cfg["curved_slope"], cfg["nozzle_angle"]))), 2 * cfg["layer_height"])), C.byref(k))


def surface(r, f, w, d):
    """Gaps between the top of the lines and the shape, in the middle of the last lines."""
    m = r.moves[r.moves[:, 9] < engine.TRAVEL]
    x, y, z = (m[:, 0] + m[:, 3]) / 2 - AT, (m[:, 1] + m[:, 4]) / 2 - AT, (m[:, 2] + m[:, 5]) / 2
    top = engine.ROLES.index("Top surface")
    ok = (m[:, 9] == top) & (abs(x) < w / 2 - 1) & (abs(y) < d / 2 - 1)
    return z[ok] - f(x[ok], y[ok])


def notes(r, kind="curved"):
    return [n for n in r.notes if n[0] == kind]


class CurvedTops(unittest.TestCase):
    def test_off_or_not_measured_changes_nothing(self):
        t = field(slope(6), 40, 30)
        plain = cut(t, curved_tops=False)[0].body
        for missing in ("nozzle_angle", "nozzle_reach"):
            self.assertEqual(cut(t, **{missing: 0.0})[0].body, plain)
        self.assertEqual(cut(t, top_layers=0)[0].body, cut(t, top_layers=0, curved_tops=False)[0].body)      # open on purpose
        self.assertEqual(cut(t, spiral_vase=True)[0].body, cut(t, spiral_vase=True, curved_tops=False)[0].body)
        box = shapes.box(30, 30, 10.07)
        self.assertEqual(cut(box)[0].body, cut(box, curved_tops=False)[0].body)

    def test_follows_the_shape_with_the_same_plastic(self):
        wave = lambda x, y: 6 + 1.2 * np.sin(x / 6) + 0 * y  # noqa: E731
        for name, f, w, d in (("slope", slope(6), 40, 30), ("wave", wave, 60, 30)):
            t = field(f, w, d)
            (a, _), (b, cfg) = cut(t, curved_tops=False, infill_density=100.0), cut(t, infill_density=100.0)
            self.assertAlmostEqual(b.filament_mm / a.filament_mm, 1, delta=0.01, msg=name)
            self.assertGreater(notes(b)[0][2], 0.95 * w * d)
            light, heavy = cut(t, curved_tops=False)[0].filament_mm, cut(t)[0].filament_mm         # usual infill: hardly more plastic
            self.assertLess(heavy, 1.04 * light, name)
            gap = surface(b, f, w, d)
            self.assertLess(np.percentile(abs(gap), 99), 0.05, name)
            self.assertGreater(np.percentile(abs(surface(a, f, w, d)), 90), 0.07)         # what the steps leave
            self.assertEqual(meeting(b, cfg), 0)

    def test_a_long_slope_is_made_in_bands(self):
        t = field(slope(12, 60), 60, 20)                # 12.7 mm high, the nozzle reaches 3 mm
        r, cfg = cut(t, nozzle_reach=3.0)
        self.assertGreater(notes(r)[0][2], 0.9 * 60 * 20)
        self.assertEqual(meeting(r, cfg), 0)
        sloped = [k for k, (a, b) in enumerate(r.layers[:, 3:5].astype(int)) if (abs(r.moves[a:b, 5] - r.moves[a:b, 2])[r.moves[a:b, 9] < engine.TRAVEL] > 1e-3).any()]
        self.assertGreater(len(sloped), 5)

    def test_a_hollow_part(self):
        dome = lambda low: lambda x, y: low + 6 * np.exp(-(x * x + y * y) / 250)  # noqa: E731
        inside = field(dome(4.8), 40, 40, 40, 40)[:, ::-1]      # turned inside out: a hollow, open below
        r, cfg = cut(np.concatenate([field(dome(6), 50, 50, 50, 50), inside]), nozzle_reach=2.5, curved_slope=30.0)
        self.assertEqual(notes(r, "curved_hit"), [])
        self.assertGreater(notes(r)[0][2], 2300)
        self.assertEqual(meeting(r, cfg), 0)
        for z, _h, _t, a, b in r.layers:                         # nothing above its own layer
            e = r.moves[int(a):int(b)]
            e = e[e[:, 9] < engine.TRAVEL]
            self.assertTrue(not len(e) or e[:, 5].max() < z + 0.12)

    def test_stays_away_from_what_is_higher(self):
        f = slope(5, 60, 50)
        t = shapes.join(field(f, 60, 50), shapes.box(6, 6, 25, (-3, -3, 0)))
        r, cfg = cut(t, nozzle_reach=20.0)
        self.assertEqual(meeting(r, cfg), 0)
        done, left = notes(r)[0][2:]
        self.assertGreater(done, 2000)
        self.assertGreater(left, 100)
        near = cut(t, nozzle_angle=15.0, nozzle_reach=20.0)[0]             # a flatter cone needs more room
        self.assertGreater(notes(near)[0][3], 1.5 * left)
        m = r.moves[r.moves[:, 9] < engine.TRAVEL]
        s = m[abs(m[:, 5] - m[:, 2]) > 1e-3]
        away = np.maximum(abs(s[:, 3] - AT), abs(s[:, 4] - AT)) - 3
        self.assertGreater(away.min(), 1.0)
        self.assertEqual(meeting(*cut(t)), 0)           # in bands: the tower is no higher than the slope beside it

    def test_copies_side_by_side(self):
        t = shapes.join(field(slope(5, 20, 30), 20, 30), shapes.box(4, 30, 20, (10, -15, 0)))
        close, cfg = cut(t, at=((60, AT), (86, AT)), nozzle_angle=20.0)      # the high wall of the first one is beside the slope of the second
        alone, _ = cut(t, nozzle_angle=20.0)
        self.assertEqual(meeting(close, cfg), 0)
        self.assertLess(notes(close)[0][2], notes(alone)[0][2] - 20)

    def test_the_last_look_refuses_a_collision(self):
        up = lambda x, z: [x, 100, z, x, 120, z, 0.45, 0.2, 50, 0, 0, 1, 0]  # noqa: E731
        moves = np.array([up(100, 0.2 * k) for k in range(1, 60)] + [up(103, 6.0)], np.float32)
        r, cfg = type("R", (), {"moves": moves})(), {**schema.defaults(), **ON}
        self.assertGreater(meeting(r, cfg), 1.0)          # 6 mm lower, 3 mm beside
        moves[-1] = up(112, 6.0)
        self.assertEqual(meeting(r, cfg), 0)
        t = field(slope(5), 40, 30)
        flat, _ = cut(t, draft_shield=True, skirt_loops=1, skirt_distance=2.0, nozzle_angle=20.0)
        self.assertTrue(notes(flat, "curved_hit"))        # a shield close to the part: everything flat
        self.assertLess(abs(np.diff(flat.moves[flat.moves[:, 9] < engine.TRAVEL][:, [2, 5]], axis=1)).max(), 1e-4)

    def test_speed_of_z_and_heights(self):
        r, cfg = cut(field(slope(18, 30, 30), 30, 30), curved_speed=200.0, travel_speed_z=4.0)
        m = r.moves[1:]
        way = np.sqrt(((m[:, 3:6] - m[:, :3]) ** 2).sum(1))
        self.assertLess((m[:, 8] * abs(m[:, 5] - m[:, 2]) / np.maximum(way, 1e-9)).max(), 4.1)
        self.assertAlmostEqual(r.height, 4 + 30 * math.tan(math.radians(18)), delta=0.25)
        self.assertLessEqual(m[m[:, 9] < engine.TRAVEL][:, 5].max(), r.height + 1e-3)
        seen, layers = engine.view(r.body)
        self.assertEqual(len(layers), sum(b > a for a, b in r.layers[:, 3:5]))       # the last flat layers may be all replaced
        self.assertAlmostEqual(seen[seen[:, 9] < engine.TRAVEL][:, 5].max(), r.height, delta=0.01)

    def test_messages(self):
        p = Project({"printer": profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), "process": {}})
        plate = p.plates[0]
        plate.items.append(Item("Wing", p.add_mesh(field(slope(6), 40, 30)), [[0.0, 0.0]]))
        p.arrange(plate)
        m = extras.ALL["curved_tops"]
        self.assertEqual(m.problems(p, plate), [])
        p.config["process"]["curved_tops"] = True
        self.assertIn("enter the free angle", m.problems(p, plate)[0])
        p.config["printer"].update(nozzle_angle=40.0, nozzle_reach=6.0)
        self.assertEqual(m.problems(p, plate), [])
        r = job.slice_plate(p, plate)
        self.assertEqual(m.facts(p, plate, r), ["Curved surfaces: Wing, 12.0 cm² follow the slope"])
        self.assertTrue(re.search(r"^G1 X\S+ Y\S+ Z\S+ E", plate.gcode, re.M))
        p.config["process"]["spiral_vase"] = True
        self.assertIn("spiral vase", m.problems(p, plate)[0])


if __name__ == "__main__":
    unittest.main()
