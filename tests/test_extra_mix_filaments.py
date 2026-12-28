"""Layers of two filaments in turn."""
import unittest

import numpy as np
from several import box, cut, tools

from slicer import job


class InTurn(unittest.TestCase):
    def test_layers(self):
        m, _v = cut((box(20, 20, 5), 0), mix_filament=2, mix_own_layers=2)
        order = [set(m[abs(m[:, 5] - z) < 0.01][:, 12]) for z in np.arange(0.2, 5.01, 0.2)]
        self.assertEqual(order[:6], [{0}, {0}, {1}, {0}, {0}, {1}])

    def test_the_tower_is_large_enough(self):
        p = tools.project()
        item = tools.part(p, (box(20, 20, 5), 0))
        item.overrides["mix_filament"] = 2
        self.assertEqual(p.used_slots(p.plates[0]), {0, 1})
        self.assertTrue(p.arrange(p.plates[0]))
        job.slice_plate(p, p.plates[0])
        p.remove_filament(1)
        self.assertEqual(item.overrides["mix_filament"], 0)


if __name__ == "__main__":
    unittest.main()
