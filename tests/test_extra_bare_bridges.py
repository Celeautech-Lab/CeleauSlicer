"""No support under the bridges."""
import unittest

from test_engine import run, shapes


def table(span, one_leg=False):
    legs = [shapes.box(5, 20, 10)] + ([] if one_leg else [shapes.box(5, 20, 10, (5 + span, 0, 0))])
    return shapes.join(*legs, shapes.box(10 + span, 20, 3, (0, 0, 10)))


def support(tri, **over):
    r = run(tri, support_enable=True, support_xy_gap=0.4, **over)
    return r.volumes.get("Support", 0) + r.volumes.get("Support interface", 0)


class Bridges(unittest.TestCase):
    def test_table(self):
        for kind in ("tree", "grid"):
            with self.subTest(kind):
                full = support(table(12), support_type=kind)
                self.assertGreater(full, 20)
                self.assertLess(support(table(12), support_type=kind, support_skip_bridges=True), 0.03 * full)
                long_ = support(table(30), support_type=kind)
                self.assertAlmostEqual(support(table(30), support_type=kind, support_skip_bridges=True), long_, delta=0.02 * long_)

    def test_cantilever_keeps_its_support(self):
        full = support(table(12, True))
        self.assertGreater(full, 20)
        self.assertGreater(support(table(12, True), support_skip_bridges=True), 0.95 * full)


if __name__ == "__main__":
    unittest.main()
