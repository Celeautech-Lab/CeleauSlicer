"""Save time and material."""
import unittest
from unittest import mock

from extra_window import WindowCase, extras, shapes

from slicer import schema

wi = extras.ALL["what_if"]


class Ideas(unittest.TestCase):
    def test_they_fit_the_settings(self):
        cfg = schema.defaults()
        found = {what: values for what, _cost, values in wi.ideas(cfg)}
        self.assertEqual(found["Layers of 0.24 mm"], {"layer_height": 0.24})
        self.assertEqual(found["2 walls"], {"wall_count": 2})
        self.assertEqual(found["Infill at 10 %"], {"infill_density": 10.0})
        self.assertNotIn("No brim", found)
        self.assertNotIn("Bridges without support", found)
        cfg |= {"layer_height": 0.28, "wall_count": 2, "infill_density": 0.0, "top_layers": 3, "brim_width": 5.0, "support_enable": True, "z_hop": 0.0}
        found = {what for what, *_ in wi.ideas(cfg)}
        self.assertEqual(found, {"Speeds up by 20 %", "Accelerations up by 50 %", "Inner lines 15 % wider", "No brim", "Bridges without support"})
        for what, cost, _v in wi.ideas(schema.defaults() | {"brim_width": 5.0, "support_enable": True}):
            from ui import i18n
            i18n.set_language("fr")
            self.assertNotEqual(i18n.tr(what), what)
            self.assertNotEqual(i18n.tr(cost), cost)
            i18n.set_language("en")


class Window(WindowCase):
    def test_tick_and_use(self):
        from ui.dialogs import Dialog
        ws = self.w.ws
        self.add(shapes.box(40, 40, 15))
        ws.project.cycles = 10
        self.slice()
        before, ident = dict(ws.project.config["process"]), ws.plate.sliced_key

        def use(dlg):
            self.wait(lambda: dlg.rows, 60)
            self.assertEqual(dlg.total.text(), "Nothing ticked")
            for _k, on in dlg.rows[:2]:
                on.click()
            self.wait(lambda: "saved on the plate" in dlg.total.text(), 30)
            self.assertEqual(ws.plate.sliced_key, ident)            # nothing changed yet
            self.assertEqual(ws.project.config["process"], before)
            dlg.result_key = "use"
        with mock.patch.object(Dialog, "exec", use):
            self.w.save_time()
        after = ws.project.config["process"]
        self.assertNotEqual(after, before)
        self.assertFalse(ws.project.is_current(ws.plate))
        ws.undo()
        self.assertEqual(ws.project.config["process"], before)

    def test_closed_at_once(self):
        from ui.dialogs import Dialog
        self.add(shapes.box(40, 40, 15))
        self.slice()
        with mock.patch.object(Dialog, "exec", lambda d: None):
            self.w.save_time()


if __name__ == "__main__":
    unittest.main()
