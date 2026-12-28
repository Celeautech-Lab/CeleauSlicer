"""Two materials crossed around their border."""
import unittest

import numpy as np
from several import box, cut


def of(sliced, tool, lo, hi):
    m, v = sliced
    return float(v[(m[:, 12] == tool) & (m[:, 5] > lo) & (m[:, 5] < hi)].sum())


STACKED = (box(24, 24, 6), 0), (box(24, 24, 6, (0, 0, 6)), 1)


class Interlock(unittest.TestCase):
    def test_stacked(self):
        plain, on = (cut(*STACKED, interlock=k, infill_density=100) for k in (False, True))
        self.assertEqual(of(plain, 1, 0, 5.95), 0)
        whole = of(plain, 0, 4.5, 5.95)
        for v in (of(on, 1, 4.5, 5.95), of(on, 0, 6.05, 7.5)):
            self.assertGreater(v, 0.3 * whole)
            self.assertLess(v, 0.6 * whole)
        self.assertEqual(of(on, 1, 0, 4.2), 0)                                 # no further than the depth
        self.assertEqual(of(on, 0, 7.9, 13), 0)
        self.assertAlmostEqual(on[1].sum() / plain[1].sum(), 1, delta=0.06)

    def test_the_bars_cross(self):
        m, _v = cut(*STACKED, interlock=True)
        ways = []
        for z in (4.8, 5.6):
            k = m[(m[:, 12] == 1) & (abs(m[:, 5] - z) < 0.01)]
            d = k[:, 3:5] - k[:, 0:2]
            d = d[np.hypot(*d.T) > 5]
            self.assertTrue(np.allclose(abs(d[:, 0]), abs(d[:, 1]), rtol=0.05))
            ways.append(set(np.sign(d[:, 0] * d[:, 1])))
        self.assertEqual(sorted(map(tuple, ways)), [(-1.0,), (1.0,)])

    def test_nothing_is_visible(self):
        m, _v = cut(*STACKED, interlock=True)
        x0, x1 = m[:, 0].min(), m[:, 0].max()
        side = (np.minimum(m[:, 0], m[:, 3]) < x0 + 0.5) | (np.maximum(m[:, 0], m[:, 3]) > x1 - 0.5)
        self.assertEqual(set(m[side & (m[:, 5] < 5.95)][:, 12]), {0})
        self.assertEqual(set(m[side & (m[:, 5] > 6.05)][:, 12]), {1})

    def test_side_by_side(self):
        bodies = (box(12, 24, 6), 0), (box(12, 24, 6, (12, 0, 0)), 1)
        for on in (False, True):
            m, _v = cut(*bodies, interlock=on)
            mid = (m[:, 0].min() + m[:, 0].max()) / 2
            k = m[abs(m[:, 5] - 3) < 0.01]
            reach = k[k[:, 12] == 0][:, [0, 3]].max() - mid, mid - k[k[:, 12] == 1][:, [0, 3]].min()
            for r in reach:
                self.assertAlmostEqual(r, 1.4 if on else -0.2, delta=0.35)

    def test_apart(self):
        bodies = (box(12, 24, 6), 0), (box(12, 24, 6, (13, 0, 0)), 1)
        (a, va), (b, vb) = (cut(*bodies, interlock=on) for on in (False, True))
        self.assertAlmostEqual(va.sum(), vb.sum(), 2)

    def test_only_one_filament(self):
        a, b = (cut((box(20, 20, 5), 0), interlock=on)[1].sum() for on in (False, True))
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
