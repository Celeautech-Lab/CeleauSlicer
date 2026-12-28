"""Layers printed under the object."""
import unittest

import numpy as np
from extra_window import extras, shapes

from slicer import engine, job, profiles
from slicer.project import Item, Project

SUPPORT, IFACE = engine.ROLES.index("Support"), engine.ROLES.index("Support interface")
OVERHANG, BRIDGE, SKIRT = (engine.ROLES.index(n) for n in ("Overhang", "Bridge", "Skirt / brim"))
raft = extras.ALL["raft"]


def project(tri, printer=None, extra=(), **process):
    p = Project({"printer": {**profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4), **(printer or {})}, "process": {"skirt_loops": 0, **process}})
    p.plates[0].items = [Item("part", p.add_mesh(tri), [[110.0, 110.0]]), *(Item(f"o{k}", p.add_mesh(t), [list(at)]) for k, (t, at) in enumerate(extra))]
    return p


def cut(p):
    return job.slice_plate(p, p.plates[0])


def part_of(r):
    m = r.moves
    return m[(m[:, 9] < engine.TRAVEL) & (m[:, 9] != SUPPORT) & (m[:, 9] != IFACE) & (m[:, 9] != SKIRT)]


class Raft(unittest.TestCase):
    def test_same_part_higher(self):
        tri = shapes.box(20, 20, 4)
        plain, on = cut(project(tri, elephant_foot=0.0)), cut(project(tri, elephant_foot=0.0, raft_layers=3))
        up = 0.2 * 3 + 0.2
        a, b = part_of(plain), part_of(on)
        self.assertAlmostEqual(b[:, 5].min(), up + 0.2, 4)
        self.assertAlmostEqual(on.height - plain.height, up, 4)
        self.assertEqual(len(on.layers), len(plain.layers) + 3)
        self.assertFalse(((b[:, 9] == OVERHANG) | (b[:, 9] == BRIDGE)).any())         # the raft counts as the bed
        for z in (1.0, 3.8):                                                          # above the first layer, the same walls
            u, v = (m[(np.abs(m[:, 5] - q) < 1e-3) & (m[:, 9] < 2)] for m, q in ((a, z), (b, z + up)))
            self.assertAlmostEqual(np.hypot(u[:, 3] - u[:, 0], u[:, 4] - u[:, 1]).sum(), np.hypot(v[:, 3] - v[:, 0], v[:, 4] - v[:, 1]).sum(), -1)
        r = on.moves[(on.moves[:, 9] == SUPPORT) | (on.moves[:, 9] == IFACE)]
        self.assertEqual(sorted({round(float(z), 2) for z in r[:, 5]}), [0.2, 0.4, 0.6])
        self.assertAlmostEqual(np.ptp(r[:, 3]), 20 + 2 * 3 - 0.4, 0)
        self.assertAlmostEqual(on.contact_mm2, 26 * 26 - (4 - np.pi) * 9, -1)
        self.assertEqual(engine.hits(on.moves, 220, 220)[0], 0)

    def test_under_the_supports_as_well(self):
        tri = shapes.join(shapes.box(8, 8, 12), shapes.box(40, 20, 4, (0, 0, 8)))
        for kind in ("tree", "grid"):
            r = cut(project(tri, support_enable=True, support_type=kind, raft_layers=2))
            m = r.moves
            top = m[(m[:, 9] == IFACE) & (np.abs(m[:, 5] - 0.4) < 1e-3)]
            feet = m[(m[:, 9] == SUPPORT) & (np.abs(m[:, 5] - 0.8) < 1e-3)]
            self.assertGreater(len(feet), 0)
            self.assertLess(top[:, 3].min(), feet[:, 3].min() - 1)
            self.assertGreater(top[:, 3].max(), feet[:, 3].max() + 1)
            self.assertEqual(engine.hits(m, 220, 220)[0], 0)

    def test_with_everything_that_has_a_height(self):
        """Paint, volumes, heights and test benches follow the object."""
        p = project(shapes.box(20, 20, 6), raft_layers=2)
        item = p.plates[0].items[0]
        item.overrides["height_settings"] = '[[3, 5, {"wall_count": 6}]]'
        p.plates[0].items.append(Item("hole", p.add_mesh(shapes.box(6, 6, 2)), [[110.0, 110.0]], kind="negative", z=2.0))
        p.plates[0].steps = [[0, {"retraction_length": 0.8}], [2.0, {"retraction_length": 1.5}]]
        r = cut(p)
        up = 0.6
        m = part_of(r)

        def lines(z, role):
            q = m[(np.abs(m[:, 5] - z - up) < 1e-3) & (m[:, 9] == role)]
            return np.hypot(q[:, 3] - q[:, 0], q[:, 4] - q[:, 1]).sum()
        self.assertGreater(lines(4.0, 1), 1.8 * lines(5.6, 1))
        self.assertLess(lines(2.0, 1), 1.2 * lines(5.6, 1))
        self.assertGreater(lines(3.0, 0), lines(5.0, 0) + 20)                          # walls of the hole
        z, first = 0.0, None
        for line in r.body.splitlines():
            if line.startswith(";Z:"):
                z = float(line[3:])
            elif first is None and line.startswith("G1 E1.5 "):
                first = z
        self.assertGreater(first, 2.0 + up)

    def test_objects_and_problems(self):
        p = project(shapes.box(20, 20, 4), extra=[(shapes.box(15, 15, 9), (60, 60))], raft_layers=3)
        p.plates[0].items[1].overrides["layer_height"] = 0.3
        r = cut(p)
        self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)
        m = part_of(r)
        low = {k: m[(m[:, 3] < 85) == k][:, 5].min() for k in (True, False)}
        self.assertAlmostEqual(low[False], 0.8 + 0.2, 3)
        self.assertAlmostEqual(low[True], 0.2 + 0.3 * 2 + 0.2 + 0.3, 3)
        tall = project(shapes.box(20, 20, 250), raft_layers=3)
        self.assertEqual(tall.problems(tall.plates[0]), ["part: 250.8 mm high with its raft, the printer stops at 250 mm"])
        self.assertEqual(cut(project(shapes.box(20, 20, 2))).body, cut(project(shapes.box(20, 20, 2), raft_gap=1.0, raft_expansion=9.0)).body)

    def test_two_filaments(self):
        p = project(shapes.box(20, 20, 4), extra=[(shapes.box(15, 15, 5), (60, 110))], raft_layers=2)
        p.extra = [{"preset": "Generic PLA", "config": profiles.get("filament", "Generic PLA"), "color": "#ff0000"}]
        p.plates[0].items[1].slot = 1
        r = cut(p)
        self.assertEqual(engine.hits(r.moves, 220, 220)[0], 0)
        self.assertAlmostEqual(part_of(r)[part_of(r)[:, 9] < 5][:, 5].min(), 0.8, 3)


if __name__ == "__main__":
    unittest.main()
