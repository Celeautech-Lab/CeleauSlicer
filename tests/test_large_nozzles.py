"""Nozzles far from 0.4 mm: everything keeps the proportions of the lines."""
import unittest
from unittest import mock

import numpy as np
from extra_window import WindowCase, shapes
from test_engine import run

from slicer import engine, profiles


def drawn(r) -> dict:
    """Volume of each kind of line."""
    m = r.moves[r.moves[:, 9] < engine.TRAVEL]
    v = np.hypot(m[:, 3] - m[:, 0], m[:, 4] - m[:, 1]) * m[:, 6] * m[:, 7]
    return {int(k): float(v[m[:, 9] == k].sum()) for k in np.unique(m[:, 9])}


class Scale(unittest.TestCase):
    def slice(self, nozzle, **more):
        k = nozzle / 0.4
        part = shapes.join(shapes.box(12 * k, 12 * k, 20 * k), shapes.box(40 * k, 30 * k, 4 * k, (0, 0, 16 * k)))
        r = run(part, at=((1500, 1500),), nozzle_diameter=nozzle, layer_height=nozzle / 2, first_layer_height=nozzle / 2, bed_x=3000.0, bed_y=3000.0, bed_z=3000.0,
                max_volumetric_speed=0.0, top_thickness=0.8 * k, retraction_min_travel=1.5 * k, support_z_gap=0.2 * k, support_xy_gap=0.6 * k, **more)
        return {role: v / k ** 3 for role, v in drawn(r).items()}, r

    def test_same_part_whatever_the_nozzle(self):
        small, _r = self.slice(0.4)
        for nozzle in (1.2, 5.0, 12.0):
            large, r = self.slice(nozzle)
            self.assertEqual(set(large), set(small))
            for role, v in small.items():
                self.assertAlmostEqual(large[role] / v, 1, delta=0.05)
            self.assertEqual(engine.hits(r.moves, 3000, 3000)[0], 0)

    def test_tree_supports_grow_with_the_nozzle(self):
        """Their tips and trunks were drawn in mm: hundreds of branches thinner than a line."""
        support = engine.ROLES.index("Support")
        for nozzle in (1.2, 5.0):
            large, r = self.slice(nozzle, support_enable=True, support_type="tree")
            normal, _r = self.slice(nozzle, support_enable=True, support_type="grid")
            self.assertGreater(large[support], 0)
            self.assertLess(large[support], normal[support])
            self.assertEqual(engine.hits(r.moves, 3000, 3000)[0], 0)


class Window(WindowCase):
    def test_layers_that_suit_the_nozzle(self):
        from ui.printer_dialog import PrinterDialog
        for nozzle, layer, name in ((0.4, 0.2, "0.20 mm Standard"), (0.8, 0.4, "0.40 mm, 0.8 nozzle"), (5.0, 2.5, "2.50 mm, 5 nozzle"), (0.2, 0.1, "0.10 mm, 0.2 nozzle")):
            made = f"N{nozzle:g}"
            profiles.save("printer", made, profiles.printer("klipper", "direct", bed_x=1000, bed_y=1000, bed_z=1000, nozzle_diameter=nozzle))
            self.w.ws.set_preset("process", "0.20 mm Standard")
            with mock.patch.object(PrinterDialog, "exec", lambda dlg, made=made: setattr(dlg, "saved", made)):
                self.assertTrue(self.w.prepare_page.new_printer())
            c = self.w.ws.project.config["process"]
            # 0.2 mm is still a layer that a nozzle of 0.8 mm can print
            self.assertEqual((c["layer_height"], self.w.ws.project.presets["process"]), (0.2, "0.20 mm Standard") if nozzle == 0.8 else (layer, name))
        self.assertEqual(profiles.process_for(0.8), "0.40 mm, 0.8 nozzle")
        # A large part with the profile made for a nozzle of 5 mm: solid lines, supports that it can draw.
        self.w.ws.set_preset("printer", "N5")
        self.w.ws.set_preset("process", "2.50 mm, 5 nozzle")
        self.w.ws.set_value("series", "support_enable", True)
        self.add(shapes.join(shapes.box(150, 150, 300), shapes.box(400, 300, 60, (0, 0, 240))))
        self.slice()
        self.assertEqual(self.w.ws.project.problems(self.w.ws.plate), [])

    def test_a_width_typed_wrong_is_said(self):
        self.add(shapes.box(20, 20, 4))
        said = lambda: [t for t in self.w.ws.project.problems(self.w.ws.plate) if "too wide" in t]
        self.assertEqual(said(), [])
        self.w.ws.set_value("series", "outer_wall_width", 4.0)               # 0.4 mm without its 0
        self.assertEqual(said(), ["Lines of 4 mm are too wide for a nozzle of 0.4 mm"])
        self.w.ws.set_value("series", "outer_wall_width", 0.8)
        self.assertEqual(said(), [])

    def test_a_window_grows_with_its_texts(self):
        from ui.dialogs import Dialog
        from ui.widgets import label
        dlg = Dialog(self.w, "Test", width=300)
        text = label("One line", wrap=True)
        dlg.body.addWidget(text)
        dlg.show()
        self.app.processEvents()
        before = dlg.height()
        text.setText("A much longer text, that needs several lines in such a narrow window. " * 4)
        self.wait(lambda: dlg.height() > before + 40, 5)
        dlg.close()


if __name__ == "__main__":
    unittest.main()
