"""Small contours slower."""
import unittest

import numpy as np
from extra_window import extras, shapes  # noqa: F401

from slicer import job
from slicer.project import Item, Project


def speeds(**settings):
    """{contour: speed of its outer wall} on a tube of 40 mm with a hole of 8 mm."""
    p = Project()
    p.config["process"].update({"skirt_loops": 0, "outer_wall_speed": 40.0, "inner_wall_speed": 80.0, **settings})
    p.config["filament"].update({"slow_layer_time": 0.0, "max_volumetric_speed": 0.0})
    p.plates[0].items.append(Item("a", p.add_mesh(shapes.tube(20, 4, 3, 96)), [[110, 110]]))
    r = job.slice_plate(p, p.plates[0])
    m = r.moves[(r.moves[:, 5] > 0.5) & (r.moves[:, 9] < 2)]
    d = np.hypot(m[:, 3] - 110, m[:, 4] - 110)
    return {name: {round(float(v), 2) for v in m[(m[:, 9] == role) & keep, 8]} for name, role, keep in (("hole", 0, d < 6), ("outside", 0, d > 18), ("hole inside", 1, d < 6))}, r


class Small(unittest.TestCase):
    def test_only_the_hole(self):
        s, r = speeds(small_speed=50.0)
        self.assertEqual(s, {"hole": {20.0}, "outside": {40.0}, "hole inside": {40.0}})
        _s, plain = speeds()
        self.assertGreater(r.time_s, plain.time_s)
        self.assertAlmostEqual(r.filament_mm, plain.filament_mm, places=3)

    def test_radius(self):
        self.assertEqual(speeds(small_speed=50.0, small_radius=3.0)[0]["hole"], {40.0})
        self.assertEqual(speeds(small_speed=50.0, small_radius=30.0)[0]["outside"], {20.0})

    def test_off(self):
        self.assertEqual(speeds()[1].body, speeds(small_radius=50.0)[1].body)


if __name__ == "__main__":
    unittest.main()
