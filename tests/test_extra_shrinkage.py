"""Compensation of the shrinkage."""
import json
import unittest

import numpy as np
from extra_window import extras, shapes

from slicer import job, schema
from slicer.project import Item, Project

shrink = extras.ALL["shrinkage"]


def project(tri=None, size=100.0, **filament):
    p = Project()
    p.config["filament"].update(filament)
    p.config["process"].update({"skirt_loops": 0, "layer_height": 0.2, "infill_density": 5.0, "wall_count": 2})
    p.plates[0].items.append(Item("a", p.add_mesh(shapes.box(size, 20, 10) if tri is None else tri), [[110, 110]]))
    return p


def width(r):
    return r.bounds[3] - r.bounds[0]


class Shrinkage(unittest.TestCase):
    def test_size(self):
        a, b = project(), project(shrink_xy=1.0, shrink_z=2.0)
        ra, rb = job.slice_plate(a, a.plates[0]), job.slice_plate(b, b.plates[0])
        self.assertAlmostEqual(width(ra), 100.0, delta=0.02)
        self.assertAlmostEqual(width(rb) * 0.99, 100.0, delta=0.02)          # once cold, the size of the model
        self.assertAlmostEqual(rb.height * 0.98, 10.0, delta=0.11)
        self.assertGreater(len(rb.layers), len(ra.layers))
        self.assertEqual(shrink.factors({}), (1.0, 1.0))

    def test_zero_changes_nothing(self):
        from slicer.engine import MeshInput
        tri = shapes.box(10, 10, 10)
        m = MeshInput(tri, schema.defaults(), [(0, 0)])
        extras.prepare(m)
        self.assertIs(m.triangles, tri)

    def test_what_goes_with_the_part(self):
        """Volumes, brushes, height ranges and colors follow it."""
        from slicer.engine import MeshInput
        c = {"shrink_xy": 10.0, "shrink_z": 5.0}
        xy, z = 1 / 0.9, 1 / 0.95
        tri = shapes.box(10, 10, 10)
        m = MeshInput(tri, c, [(0, 0)], volumes=[(1, tri, 0.5, "grid")], paint=np.array([[2, 1.0, 2.0, 3.0, 4.0]]), bodies=[(1, tri)], faces=[(1, tri)],
                      colors=np.array([[1, 1.0, 2.0, 3.0, 4.0, 0.0, 0.0, 1.0]]), bands=[(1, 2.0, 4.0)], ranges=[(1.0, 2.0, {})])
        extras.prepare(m)
        for t in (m.triangles, m.volumes[0][1], m.bodies[0][1], m.faces[0][1]):
            np.testing.assert_allclose(t, tri * [xy, xy, z], rtol=1e-5)
        self.assertEqual(m.volumes[0][2:], (0.5, "grid"))
        np.testing.assert_allclose(m.paint, [[2, xy, 2 * xy, 3 * z, 4 * xy]])
        np.testing.assert_allclose(m.colors, [[1, xy, 2 * xy, 3 * z, 4 * xy, 0, 0, 1]])
        np.testing.assert_allclose(m.bands, [(1, 2 * z, 4 * z)])
        np.testing.assert_allclose([r[:2] for r in m.ranges], [(z, 2 * z)])

    def test_problems_and_facts(self):
        p = project(size=219.0, shrink_xy=1.0, shrink_z=0.5)
        self.assertEqual(shrink.problems(p, p.plates[0]), ["a: enlarged for the shrinkage, it leaves the bed"])
        self.assertIn("1.01 % in X and Y and by 0.50 % in Z", shrink.facts(p, p.plates[0], None)[0])
        p = project(size=100.0, shrink_xy=1.0)
        self.assertEqual(shrink.problems(p, p.plates[0]), [])
        self.assertEqual(shrink.facts(project(), project().plates[0], None), [])

    def test_numbered_pieces(self):
        p = project(shapes.box(40, 20, 60), shrink_xy=1.0, shrink_z=2.0)
        p.config["process"]["part_numbers"] = True
        r = job.slice_plate(p, p.plates[0])
        label = job.part_label(p, p.plates[0], schema.resolve(p.plate_config(p.plates[0])), r.height)
        self.assertAlmostEqual(label["z"], 60 / 0.98, delta=0.11)
        self.assertTrue(json.dumps(label))


if __name__ == "__main__":
    unittest.main()
