"""Filament added after a retraction."""
import re
import unittest

import numpy as np
from extra_window import extras, shapes  # noqa: F401
from test_engine import run

from slicer import bench, engine, job, profiles
from slicer.project import Project

BACK = re.compile(r"^G1 E(\d[\d.]*) F", re.M)


def refills(r):
    return [float(v) for v in BACK.findall(r.body)]


class Restart(unittest.TestCase):
    PART = shapes.join(shapes.box(8, 8, 3), shapes.box(8, 8, 3, (12, 0, 0)), shapes.box(8, 8, 3, (62, 0, 0)))

    def test_added_after_each_travel(self):
        plain, more, less = (run(self.PART, retraction_length=0.8, restart_extra=v) for v in (0.0, 0.25, -0.25))
        self.assertEqual(set(refills(plain)), {0.8})
        self.assertEqual(set(refills(more)[1:]), {1.05})
        self.assertEqual(refills(more)[0], 0.8)          # the start G-code pulled it back: nothing leaked on the way
        self.assertEqual(set(refills(less)[1:]), {0.55})
        self.assertEqual(len(refills(more)), len(refills(plain)))
        self.assertEqual(engine.hits(more.moves, 220, 220)[0], 0)

    def test_never_pulls_instead(self):
        self.assertGreaterEqual(min(refills(run(self.PART, retraction_length=0.8, restart_extra=-2.0))[1:], default=0.0), 0.0)
        r = run(self.PART, retraction_length=0.0, restart_extra=0.3)                # no retraction: nothing to complete
        self.assertEqual(refills(r), [])

    def test_a_short_travel_gets_its_share(self):
        r = run(self.PART, retraction_length=0.8, restart_extra=0.4, restart_extra_from=40.0, z_hop=0.0, wipe_distance=0.0)
        got = refills(r)[1:]
        self.assertGreater(len(set(got)), 3)
        self.assertLessEqual(max(got), 1.2 + 1e-9)
        self.assertGreaterEqual(min(got), 0.8)
        self.assertIn(1.2, got)                          # more than 40 mm: all of it
        self.assertLess(min(got), 0.95)

    def test_nothing_changes_without_it(self):
        self.assertEqual(run(self.PART).body, run(self.PART, restart_extra=0.0, restart_extra_from=30.0).body)


class Bench(unittest.TestCase):
    def test_far_and_near_tubes(self):
        """The lone tube is always reached from far, the middle one of the three from near; each floor has its own length."""
        for nozzle in (0.4, 0.8, 1.2):
            with self.subTest(nozzle=nozzle):
                p = Project({"printer": profiles.printer("klipper", "direct", bed_x=250, bed_y=220, bed_z=250, nozzle_diameter=nozzle),
                             "process": {"layer_height": nozzle / 2, "first_layer_height": nozzle / 2}})
                a, b, n = bench.suggested(p, "restart_extra", "tubes")
                self.assertLess(a, 0)
                values = bench.spread(a, b, n, bench.digits("restart_extra"))
                plate, = bench.build(p, "restart", bench.Axis("restart_extra", values))
                r = job.slice_plate(p, plate)
                self.assertEqual((engine.hits(r.moves, 250, 220)[0], r.damaged), (0, []))
                m, length = r.moves, p.config["printer"]["retraction_length"]
                printed = m[:, 9] < engine.TRAVEL
                x0 = plate.items[0].copies[0][0] - np.ptp(p.geometry(plate.items[0])[..., 0]) / 2
                post = max(11.0, max(bench._width(t, max(1.0, nozzle / 0.4)) for t in bench.Axis("", values).labels) + 1.4)
                centre = [x0 + 2 + post + 36, x0 + 2 + post + 78, x0 + 2 + post + 95, x0 + 2 + post + 112]
                far, near = [], []
                for i in np.nonzero(printed[1:] & ~printed[:-1])[0] + 1:
                    if m[i, 5] < 2.5:
                        continue
                    j, run_ = i - 1, 0.0
                    while j >= 0 and not printed[j]:
                        run_ += float(np.hypot(m[j, 3] - m[j, 0], m[j, 4] - m[j, 1]))
                        j -= 1
                    tube = int(np.argmin([abs(m[i, 0] - c) for c in centre])) if min(abs(m[i, 0] - c) for c in centre) < 7 else -1
                    (far if tube == 0 else near if tube == 2 else []).append(run_)
                self.assertGreater(len(far), 20)
                self.assertGreater(min(far), 33)
                self.assertGreater(len(near), 20)
                self.assertLess(max(near), 25)
                layers = [(float(re.match(r";Z:([\d.]+)", t)[1]), t) for t in r.body.split(";LAYER_CHANGE\n")[1:]]
                for (z0, step), z1 in zip(plate.steps, [s[0] for s in plate.steps[1:]] + [99.0]):
                    inside = {float(v) for z, t in layers if z0 + nozzle < z <= z1 for v in BACK.findall(t)}
                    self.assertEqual({round(v - length, 4) for v in inside}, {round(max(step["restart_extra"], -length), 4)})


if __name__ == "__main__":
    unittest.main()
