"""Infill that only grows under the ceilings."""
import unittest

import numpy as np
from extra_window import extras, shapes  # noqa: F401

from slicer import job
from slicer.project import Item, Project

SPARSE = 6


def sliced(tri, plate=None, **settings):
    p = Project()
    p.config["process"].update({"skirt_loops": 0, "tree_infill": True, **settings})
    p.plates[0].items.append(Item("a", p.add_mesh(tri), [[110, 110]]))
    for more in plate or ():
        p.plates[0].items.append(more(p))
    return job.slice_plate(p, p.plates[0])


def points(m, step=0.25):
    out = [np.zeros((0, 2))]
    for a, b in zip(m[:, 0:2].astype(float), m[:, 3:5].astype(float)):
        n = max(1, int(np.hypot(*(b - a)) / step))
        out.append(a + (b - a) * np.linspace(0, 1, n + 1)[:, None])
    return np.concatenate(out)


def apart(p, q):
    """Distance of each point of p to the nearest of q."""
    return np.concatenate([np.sqrt(((c[:, None] - q[None]) ** 2).sum(2).min(1)) for c in np.array_split(p, max(1, len(p) // 400))]) if len(p) else np.zeros(1)


def layers(r):
    for z, _h, _t, a, b in r.layers:
        m = r.moves[int(a):int(b)]
        yield float(z), m[m[:, 9] < 8]


class Trees(unittest.TestCase):
    def test_hangs_from_what_is_below(self):
        """Every branch lies on the layer below, every ceiling on a branch that is near enough."""
        for tri in (shapes.box(30, 24, 10), shapes.lathe([(0, 0), (6, 0), (6, 5), (16, 12), (16, 15), (0, 15)], 60)):
            r = sliced(tri)
            below, seen = None, 0
            for z, m in layers(r):
                here = points(m)
                branch, solid = points(m[m[:, 9] == SPARSE]), points(m[np.isin(m[:, 9], (3, 4, 5))])
                if below is not None:
                    seen += len(branch)
                    self.assertLess(float(apart(branch, below).max()), 0.95, z)          # no more than the gyroid
                    self.assertLess(float((apart(branch, below) > 0.45).mean()), 0.06, z)
                    if len(solid):
                        self.assertLess(float(apart(solid, below).max()), 1.9, z)
                below = here
            self.assertGreater(seen, 100)

    def test_saves(self):
        plain, trees = sliced(shapes.box(60, 60, 30), tree_infill=False), sliced(shapes.box(60, 60, 30))
        self.assertLess(trees.volumes["Sparse infill"], 0.4 * plain.volumes["Sparse infill"])
        for role in ("Outer wall", "Inner wall", "Solid infill", "Top surface"):
            self.assertAlmostEqual(trees.volumes[role], plain.volumes[role], delta=0.03 * plain.volumes[role], msg=role)
        by_z = {round(z, 2): float(np.hypot(*(m[m[:, 9] == SPARSE][:, 3:5] - m[m[:, 9] == SPARSE][:, 0:2]).T).sum()) for z, m in layers(trees)}
        self.assertGreater(by_z[28.8], 3 * by_z[5.0])                                  # the lower, the less

    def test_inside_the_part(self):
        r = sliced(shapes.sphere(12))
        for z, m in layers(r):
            branch = m[m[:, 9] == SPARSE]
            if len(branch):
                room = np.sqrt(max(0.0, 12 ** 2 - (z - 12) ** 2))
                self.assertLess(float(np.hypot(branch[:, 3] - 110, branch[:, 4] - 110).max()), room)

    def test_density_and_angle(self):
        def used(**s):
            return sliced(shapes.box(40, 40, 16), **s).volumes["Sparse infill"]
        self.assertGreater(used(infill_density=30.0), 1.3 * used(infill_density=15.0))
        self.assertGreater(used(tree_infill_angle=15.0), 1.3 * used(tree_infill_angle=50.0))
        self.assertNotIn("Sparse infill", sliced(shapes.box(40, 40, 16), infill_density=0.0).volumes)

    def test_same_every_time(self):
        self.assertEqual(sliced(shapes.box(40, 40, 16)).body, sliced(shapes.box(40, 40, 16)).body)


if __name__ == "__main__":
    unittest.main()
