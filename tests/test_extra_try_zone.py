"""A box of a part, alone on a plate."""
import json
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

x = extras.ALL["try_zone"]


class Crop(unittest.TestCase):
    def test_box(self):
        out = x.crop(shapes.box(40, 30, 20), (10, 5, 4), (20, 25, 10))
        self.assertAlmostEqual(shapes.volume(out), 10 * 20 * 6, 1)
        p = out.reshape(-1, 3)
        self.assertTrue(np.allclose([p.min(0), p.max(0)], [[10, 5, 4], [20, 25, 10]], atol=1e-3))
        self.assertEqual(len(x.crop(shapes.tube(20, 15, 10), (-5, -5, 0), (5, 5, 10))), 0)
        self.assertAlmostEqual(shapes.volume(x.crop(shapes.box(10, 10, 10), (0, 0, 0), (10, 10, 10))), 1000, 2)

    def test_settings_by_height(self):
        o = x.shifted({"wall_count": 4, "layer_profile": "0:0.2;10:0.2;20:0.1", "height_settings": json.dumps([[0, 5, {"wall_count": 2}], [12, 30, {"wall_count": 6}]])}, 15)
        self.assertEqual(o["wall_count"], 4)
        self.assertEqual(o["layer_profile"], "0.000:0.1500;5.000:0.1000")
        self.assertEqual(json.loads(o["height_settings"]), [[0.0, 15, {"wall_count": 6}]])
        self.assertEqual(x.shifted({"height_settings": json.dumps([[0, 5, {}]])}, 10), {})


class Zone(WindowCase):
    def test_new_plate(self):
        ws = self.w.ws
        item = self.add(shapes.box(60, 40, 30), "Block")
        item.overrides["wall_count"] = 5
        self.w.prepare_page.add_volume("cube", "negative")
        ws.select({(item.id, 0)})

        def use(d):
            for v, a, b in ((d.above, (-5, -5), (25, 15)), (d.front, (-5, 10), (25, 30))):
                v.a, v.b = np.array(a, float), np.array(b, float)
            d.look()
            self.assertEqual(d.said.text(), "30 × 20 × 20 mm, 17 % of the part")
            d.result_key = "ok"
        with mock.patch("ui.dialogs.Dialog.exec", use):
            self.w.try_zone()
        self.assertEqual(len(ws.project.plates), 2)
        plate = ws.project.plates[1]
        self.assertEqual((plate.count, plate.name), (0, "Block trial"))
        self.assertTrue(np.allclose(ws.project.size(plate.items[0]), [30, 20, 20], atol=1e-2))
        self.assertEqual(plate.items[0].overrides["wall_count"], 5)
        self.assertEqual([i.kind for i in plate.items], ["part", "negative"])
        old, new = ws.project.plates[0].items, plate.items
        for a in (0, 1):                                            # the volume kept its place in the part
            self.assertAlmostEqual(new[1].copies[0][a] - new[0].copies[0][a], old[1].copies[0][a] - old[0].copies[0][a] - (10, 5)[a], 2)
        self.assertAlmostEqual(new[1].z, old[1].z - 10, 2)
        self.slice()
        self.assertGreater(len(ws.result(plate).layers), 90)


if __name__ == "__main__":
    unittest.main()
