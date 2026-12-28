"""Only the changed settings."""
import unittest

from extra_window import WindowCase


class Changed(WindowCase):
    def rows(self, panel):
        return {k for k, (_s, line, _box, _undo) in panel.rows.items() if not line.isHidden()}

    def test_button(self):
        page, ws = self.w.prepare_page, self.w.ws
        panel = page.editors["series:process"]
        many = self.rows(panel)
        panel.changed_only.setChecked(True)
        self.assertEqual(self.rows(panel), set())
        ws.set_value("series", "infill_density", 42.0)
        ws.set_value("series", "solid_infill_speed", 61.0)
        self.assertEqual(self.rows(panel), {"infill_density", "solid_infill_speed"})        # two tabs
        self.assertEqual(panel.rows["infill_density"][3].toolTip(), "Back to 15 %")
        panel.search.setText("wall")
        self.assertFalse(panel.changed_only.isChecked())
        self.assertIn("wall_count", self.rows(panel))
        panel.search.clear()
        self.assertEqual(self.rows(panel), many)

    def test_other_levels(self):
        page, ws = self.w.prepare_page, self.w.ws
        ws.set_value("series", "wall_count", 5)
        page.show_level("plate")
        panel = page.editors["plate"]
        panel.changed_only.setChecked(True)
        self.assertEqual(self.rows(panel), set())
        ws.set_value("plate", "wall_count", 2)
        self.assertEqual(self.rows(panel), {"wall_count"})
        self.assertEqual(panel.rows["wall_count"][3].toolTip(), "Back to 5")


if __name__ == "__main__":
    unittest.main()
