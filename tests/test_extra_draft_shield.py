"""Draft shield: the skirt goes up with the parts."""
import unittest

import numpy as np
from extra_window import extras, shapes

from slicer import job
from slicer.project import Item, Project

shield = extras.ALL["draft_shield"]


def project(tri=None, at=((110, 110),), **settings):
    p = Project()
    p.config["process"].update({"draft_shield": True, "skirt_loops": 0, "skirt_distance": 3.0, "infill_density": 10.0, **settings})
    p.plates[0].items.append(Item("a", p.add_mesh(shapes.box(20, 20, 8) if tri is None else tri), [list(a) for a in at]))
    return p


def line(r):
    return r.moves[r.moves[:, 9] == 10]


class Shield(unittest.TestCase):
    def test_every_layer_closed_and_first(self):
        p = project()
        r = job.slice_plate(p, p.plates[0])
        s = line(r)
        self.assertEqual(len(np.unique(np.round(s[:, 5], 3))), len(r.layers))
        for z, _h, _t, a, b in r.layers[1:]:
            m = r.moves[int(a):int(b)]
            m = m[m[:, 9] < 13]
            mine = m[m[:, 9] == 10]
            self.assertTrue((m[:len(mine), 9] == 10).all())                     # before the part, like a skirt
            np.testing.assert_allclose(mine[0, :2], mine[-1, 3:5], atol=0.01)
        self.assertAlmostEqual(float(s[:, 3].max()) - 120, 3.2, delta=0.1)
        self.assertEqual(shield.facts(p, p.plates[0], r), [])

    def test_around_what_is_wider_above(self):
        """A mushroom: the shield clears the cap, not only the foot; and the supports."""
        cap = shapes.lathe([(0, 0), (6, 0), (6, 5), (25, 5), (25, 8), (0, 8)], 96)
        for more in ({}, {"support_enable": True}):
            p = project(cap, **more)
            r = job.slice_plate(p, p.plates[0])
            m = r.moves[r.moves[:, 9] < 13]
            part = m[m[:, 9] != 10]
            ring = line(r)
            ring = ring[ring[:, 5] < 0.25][:, 3:5]
            dense = np.concatenate([a + (b - a) * np.linspace(0, 1, 9)[:, None] for a, b in zip(ring, np.roll(ring, -1, 0))])
            far = part[np.hypot(part[:, 3] - 110, part[:, 4] - 110) > 20][:, 3:5]
            near = min(float(np.hypot(*(dense - q).T).min()) for q in far)
            self.assertGreater(near, 2.9)

    def test_height(self):
        p = project(draft_shield_height=3.0)
        r = job.slice_plate(p, p.plates[0])
        self.assertAlmostEqual(float(line(r)[:, 5].max()), 3.0, delta=0.21)

    def test_off(self):
        p = project(draft_shield=False)
        self.assertEqual(len(line(job.slice_plate(p, p.plates[0]))), 0)
        self.assertEqual(shield.problems(p, p.plates[0]), [])

    def test_said(self):
        p = project(shapes.box(218, 218, 2))
        self.assertIn("no room", shield.facts(p, p.plates[0], job.slice_plate(p, p.plates[0]))[0])
        p = project()
        p.config["printer"]["eject_enable"] = True
        self.assertIn("ejected", shield.problems(p, p.plates[0])[0])
        p = project(at=((60, 60), (140, 140)), one_by_one=True)
        self.assertIn("one after the other", shield.problems(p, p.plates[0])[0])


if __name__ == "__main__":
    unittest.main()
