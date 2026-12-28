"""Real print times."""
import unittest
from types import SimpleNamespace

from extra_window import WindowCase, extras, shapes

import jobs
import printers
from printers import State

tt = extras.ALL["true_times"]


class Rules(unittest.TestCase):
    def test_median(self):
        self.assertEqual(tt.factor([1.4, 1.4]), 1)
        self.assertEqual(tt.factor([1.1, 1.2, 2.9]), 1.2)
        data = {}
        self.assertTrue(tt.learn(data, "P", 1000, 1200))
        self.assertFalse(tt.learn(data, "P", 1000, 100))
        self.assertFalse(tt.learn(data, "P", 1000, 9000))
        self.assertEqual(data["ratios"], {"P": [1.2]})
        for _k in range(30):
            tt.learn(data, "P", 1000, 1300)
        self.assertEqual(len(data["ratios"]["P"]), tt.KEEP)


class Page(WindowCase):
    def test_learns_and_corrects(self):
        w = self.w
        self.add(shapes.box(25, 25, 12))
        self.slice()
        w.show_page(2)
        plain = w.sequence_page.series_parts()[0][0].time_s
        s = w.printer_page._add(printers.Link("1", "moonraker", name="K", host="printer.local"))
        s.driver, s.state = SimpleNamespace(link=s.link, CAN_RESUME=True, close=lambda: None), State()
        s.timer.stop()

        def printed(name, ratio, paused=False):
            out = self.series(name)
            job = jobs.find(name, out.stat().st_size)
            told = job.times[-1]
            for state, more in (("printing", {"progress": 0.0}), ("paused" if paused else "printing", {"progress": 0.5}), ("complete", {"progress": 1.0, "elapsed": ratio * plain})):
                s.state = State(state=state, file=name, size=job.size, **more)
                s.changed.emit()
            return told
        for k, r in enumerate((1.2, 1.25, 1.3)):
            self.assertAlmostEqual(printed(f"{k}.gcode", r), plain, delta=1)
        self.assertEqual(extras.load("true_times")["ratios"], {"P": [1.2, 1.25, 1.3]})
        self.assertAlmostEqual(w.sequence_page.series_parts()[0][0].time_s, 1.25 * plain, delta=1)
        # The next file tells the corrected duration, and is still compared with the plain one.
        self.assertAlmostEqual(printed("3.gcode", 1.25), 1.25 * plain, delta=1)
        printed("4.gcode", 1.9, paused=True)
        self.assertEqual(extras.load("true_times")["ratios"], {"P": [1.2, 1.25, 1.3, 1.25]})
        self.assertIn("measured over 4 prints", tt.facts(w.ws.project, w.ws.plate, w.ws.result(w.ws.plate))[0])


if __name__ == "__main__":
    unittest.main()
