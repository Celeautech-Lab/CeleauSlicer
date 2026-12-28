"""Print log."""
import unittest
from types import SimpleNamespace
from unittest import mock

from extra_window import WindowCase, extras, shapes

import settings
from printers import State

pl = extras.ALL["print_log"]


class Log(WindowCase):
    def test_rows_totals_and_export(self):
        w = self.w
        settings.save_options(filament_price_per_kg=20.0)
        self.add(shapes.box(30, 30, 10))
        w.ws.project.cycles = 4
        self.slice()
        out = self.series()
        one = pl.grams_of(w.ws.plate.gcode)
        s = SimpleNamespace(link=SimpleNamespace(name="K", kind="moonraker", id="k"), driver=None)
        size = out.stat().st_size
        w.printer_page.stopped.emit(s, State(state="complete", file=out.name, size=size, elapsed=7200))
        w.printer_page.stopped.emit(s, State(state="cancelled", file=out.name, size=size, elapsed=1000, position=0))
        w.printer_page.stopped.emit(s, State(state="error", file="other.gcode"))
        rows = extras.load("print_log")["rows"]
        self.assertEqual([(r["result"], r["parts"], r["total"]) for r in rows], [("complete", 4, 4), ("cancelled", 0, 4), ("error", None, None)])
        self.assertAlmostEqual(rows[0]["grams"], 4 * one, delta=0.1)
        self.assertAlmostEqual(rows[0]["cost"], 4 * one / 1000 * 20, delta=0.02)
        self.assertAlmostEqual(rows[1]["grams"], 0.5 * one, delta=0.1)

        def look(dlg):
            self.assertEqual(dlg.table.rowCount(), 3)
            self.assertIn("3 print(s), 33 %", dlg.summary.text())
            dlg.result_key = "export"
        from PySide6.QtWidgets import QFileDialog
        from ui.dialogs import Dialog
        with mock.patch.object(Dialog, "exec", look), mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.dir / "j.csv"), "")):
            w.show_print_log()
        lines = (self.dir / "j.csv").read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(lines[0], "date;printer;file;result;parts;total;seconds;grams;cost")
        self.assertEqual(len(lines), 4)
        self.assertRegex(lines[1], r";K;out.gcode;complete;4;4;7200;[\d,]+;[\d,]+$")

    def test_empty(self):
        from ui.dialogs import Dialog
        with mock.patch.object(Dialog, "exec", lambda d: self.assertTrue(d.table.isHidden())):
            self.w.show_print_log()


if __name__ == "__main__":
    unittest.main()
