"""Slicing in the background."""
import unittest

from extra_window import WindowCase, extras, shapes


class Background(WindowCase):
    def test_after_the_last_change(self):
        ws = self.w.ws
        self.add(shapes.box(20, 20, 5))
        self.w.background.setChecked(True)
        self.assertTrue(extras.load("background")["on"])
        self.wait(lambda: ws.project.is_current(ws.plate), 10)
        self.assertEqual(self.w.stack.currentIndex(), 0)            # the page does not change
        ws.set_value("series", "wall_count", 4)
        self.assertFalse(ws.project.is_current(ws.plate))
        self.wait(lambda: ws.project.is_current(ws.plate), 10)
        ws.plate.items[0].copies = [[500.0, 0.0]]                  # outside the bed: left alone
        ws.commit()
        self.wait_for(2.5)
        self.assertFalse(ws.project.is_current(ws.plate) or ws.busy)

    def wait_for(self, seconds):
        import time
        end = time.time() + seconds
        self.wait(lambda: time.time() > end)


if __name__ == "__main__":
    unittest.main()
