"""Settings by height."""
import json
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, extras, shapes

from slicer import job
from slicer.project import Item, Project

hr = extras.ALL["height_ranges"]


def sliced(rows, tri=None, **settings):
    p = Project()
    p.config["process"].update({"skirt_loops": 0, **settings})
    item = Item("a", p.add_mesh(shapes.box(30, 30, 12) if tri is None else tri), [[110, 110]])
    if rows:
        item.overrides["height_settings"] = json.dumps(rows)
    p.plates[0].items.append(item)
    return p, job.slice_plate(p, p.plates[0])


def length(r, z, role):
    m = r.moves[(r.moves[:, 9] == role) & (abs(r.moves[:, 5] - z) < 0.05)]
    return float(np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]).sum())


class Ranges(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(hr.parse("nonsense"), [])
        self.assertEqual(hr.parse('[[4, 8, {"wall_count": 6, "support_enable": true, "nothing": 1, "infill_density": 900}]]'), [(4.0, 8.0, {"wall_count": 6})])
        self.assertTrue(hr.sound([(0, 4, {}), (4, 8, {})]))
        self.assertFalse(hr.sound([(0, 5, {}), (4, 8, {})]))
        self.assertFalse(hr.sound([(5, 5, {})]))

    def test_walls_infill_and_speed(self):
        _p, a = sliced(None, infill_density=10.0)
        _p, b = sliced([[4, 8, {"wall_count": 6, "infill_density": 40.0, "infill_speed": 33.0}]], infill_density=10.0)
        for z in (2.0, 10.0):
            self.assertAlmostEqual(length(b, z, 1), length(a, z, 1), delta=0.1)
            self.assertAlmostEqual(length(b, z, 6), length(a, z, 6), delta=0.1)
        self.assertGreater(length(b, 6.0, 1), 2 * length(a, 6.0, 1))
        self.assertGreater(length(b, 6.0, 6), 2 * length(a, 6.0, 6))
        m = b.moves[(b.moves[:, 9] == 6) & (abs(b.moves[:, 5] - 6.0) < 0.05)]
        self.assertAlmostEqual(float(m[:, 8].max()), 33.0, places=3)
        inside = b.moves[(b.moves[:, 9] == 1)]
        zs = np.unique(np.round(inside[:, 5], 3))
        many = [z for z in zs if length(b, z, 1) > 1.5 * length(a, 2.0, 1)]
        self.assertAlmostEqual(min(many), 4.2, places=2)            # the layer that starts at 4 mm
        self.assertAlmostEqual(max(many), 8.0, places=2)

    def test_part_of_the_file_and_of_the_state(self):
        p, _r = sliced([[4, 8, {"wall_count": 6}]])
        self.assertTrue(p.is_current(p.plates[0]))
        p.plates[0].items[0].overrides["height_settings"] = "[]"
        self.assertFalse(p.is_current(p.plates[0]))


class Window(WindowCase):
    def test_dialog(self):
        from ui.dialogs import Dialog
        item = self.add(shapes.box(20, 20, 20))
        self.w.prepare_page.select_all()

        def use(dlg):
            self.assertFalse(dlg.panel.isEnabled())
            dlg.add()
            dlg.panel.edited.emit("wall_count", 7)
            dlg.add()
            dlg.panel.edited.emit("infill_density", 50.0)
            dlg.ends[0].setText("4")
            dlg.ends[0].editingFinished.emit()
            self.assertEqual([r[:2] for r in dlg.rows], [[0.0, 5], [4.0, 10]])
            dlg.result_key = "use"
            if dlg.ends[1].text() == "10" and not getattr(dlg, "again", False):         # refused: they overlap
                dlg.again = True
                Dialog.exec = again
        def again(dlg):
            dlg.ends[0].setText("5")
            dlg.ends[0].editingFinished.emit()
            dlg.result_key = "use"
        with mock.patch.object(Dialog, "exec", use):
            self.w.edit_heights()
        self.assertEqual(json.loads(item.overrides["height_settings"]), [[0.0, 5, {"wall_count": 7}], [5.0, 10, {"infill_density": 50.0}]])
        self.w.ws.undo()
        self.assertNotIn("height_settings", self.w.ws.plate.items[0].overrides)
        self.assertNotIn("height_settings", self.w.prepare_page.editors["object"].rows)


if __name__ == "__main__":
    unittest.main()
