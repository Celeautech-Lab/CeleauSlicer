"""Drop one object during a print."""
import unittest
from types import SimpleNamespace
from unittest import mock

from extra_window import WindowCase, extras

so = extras.ALL["skip_object"]
ANSWER = {"status": {"exclude_object": {"objects": [
    {"name": "A_0", "center": [50, 50], "polygon": [[40, 40], [60, 40], [60, 60], [40, 60]]}, {"name": "B_1", "center": [150, 50]}, {"center": [1, 1]}],
    "excluded_objects": ["B_1"], "current_object": "A_0"}}}


class Read(unittest.TestCase):
    def test_answer(self):
        objects, dropped, now = so.read(ANSWER)
        self.assertEqual([(o["name"], o["x"], o["y"], len(o["shape"])) for o in objects], [("A_0", 50.0, 50.0, 4), ("B_1", 150.0, 50.0, 4)])
        self.assertEqual((dropped, now), ({"B_1"}, "A_0"))
        self.assertEqual(so.read({}), ([], set(), ""))

    def test_only_a_name(self):
        self.assertEqual(so.order_for("A_0"), "EXCLUDE_OBJECT NAME=A_0")
        for bad in ("", "A\nM112", "A B", "A;G28"):
            with self.assertRaises(ValueError):
                so.order_for(bad)


class Window(WindowCase):
    def test_pick_and_drop(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from ui.dialogs import Dialog
        calls = []
        s = SimpleNamespace(driver=SimpleNamespace(call=lambda *a: calls.append(a)), run=lambda work, then: then(work(None), None))

        def click(x, y):
            return lambda dlg: self.press(dlg, x, y)

        def press(dlg, x, y):
            k = dlg.plan.width() / 220
            QTest.mouseClick(dlg.plan, Qt.MouseButton.LeftButton, pos=QPoint(round(x * k), round(dlg.plan.height() - y * k)))
            dlg.result_key = "drop"
        self.press = press
        for at, count in (((100, 100), 0), ((150, 50), 0), ((50, 50), 1)):          # nothing there, already dropped, good
            with mock.patch.object(Dialog, "exec", click(*at)):
                self.w.show_objects(s, so.read(ANSWER))
            self.assertEqual(len(calls), count, at)
        self.assertEqual(calls, [("POST", "/printer/gcode/script", {"script": "EXCLUDE_OBJECT NAME=A_0"})])


if __name__ == "__main__":
    unittest.main()
