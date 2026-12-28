"""Print queue."""
import unittest
from datetime import datetime
from types import SimpleNamespace

from extra_window import WindowCase, extras

import printers
from printers import State

pq = extras.ALL["print_queue"]
NOW = datetime(2026, 12, 27, 22, 0)


class Rules(unittest.TestCase):
    def test_bed_must_be_declared_empty(self):
        q = pq.Queue([pq.Entry("/x/a.gcode", 2), pq.Entry("/x/b.gcode")])
        self.assertIsNone(q.next("1", NOW))
        q.on = True
        self.assertIsNone(q.next("1", NOW))
        q.empty.add("1")
        a = q.next("1", NOW)
        q.started("1", a)
        self.assertEqual((a.copies, q.next("1", NOW)), (1, None))
        q.finished("1")
        self.assertIsNone(q.next("1", NOW))             # not before the user says so
        q.empty.add("1")
        q.started("1", q.next("1", NOW))
        self.assertEqual([e.name for e in q.entries], ["b.gcode"])
        q.back("1")                                     # it failed: back at the top, bed unknown
        self.assertEqual([(e.name, e.copies) for e in q.entries], [("a.gcode", 1), ("b.gcode", 1)])
        self.assertIsNone(q.next("1", NOW))

    def test_automatic_bed(self):
        q = pq.Queue([pq.Entry("/x/a.gcode", 3)], ["1"])
        q.on = True
        self.assertIsNone(q.next("1", NOW))             # the first one is confirmed as well
        q.empty.add("1")
        q.started("1", q.next("1", NOW))
        q.finished("1")
        self.assertIsNotNone(q.next("1", NOW))
        q.started("1", q.next("1", NOW))
        q.back("1")
        self.assertIsNone(q.next("1", NOW))

    def test_time_and_printer(self):
        q = pq.Queue([pq.Entry("/x/a.gcode", after="2026-12-27T23:00:00"), pq.Entry("/x/b.gcode", printer="2"), pq.Entry("/x/c.gcode")])
        q.on, q.empty = True, {"1", "2"}
        self.assertEqual(q.next("1", NOW).name, "c.gcode")
        self.assertEqual(q.next("2", NOW).name, "b.gcode")
        self.assertEqual(q.next("1", datetime(2026, 12, 27, 23, 0)).name, "a.gcode")


class Page(WindowCase):
    def test_two_prints(self):
        w = self.w
        page = next(w.stack.widget(k) for k in range(w.stack.count()) if hasattr(w.stack.widget(k), "queue"))
        s = w.printer_page._add(printers.Link("1", "moonraker", name="K", host="printer.local"))
        file = self.dir / "a.gcode"
        file.write_text("; filament_type = PLA\n; filament used [g] = 3\nG28\n")
        s.driver, s.state = SimpleNamespace(link=s.link, CAN_RESUME=True, close=lambda: None), State(state="standby")
        s.timer.stop()
        starts = []

        def send(path, start, slots, then):
            starts.append((path, start))
            s.state = State(state="printing", file=path.name)
            then(path.name, None)
            s.changed.emit()
        s.send = send
        page.add(file)
        page._set(page.queue.entries[0], copies=2)
        w.go(page)
        page.run.switch.setChecked(True)
        page.tick()
        self.assertEqual(starts, [])
        page.clear("1")
        self.assertEqual(starts, [(file, True)])
        page.tick()
        self.assertEqual(len(starts), 1)
        s.state = State(state="complete", file="a.gcode")
        s.changed.emit()
        page.tick()
        self.assertEqual(len(starts), 1)
        page.clear("1")
        self.assertEqual(len(starts), 2)
        self.assertEqual(page.queue.entries, [])
        s.state = State(state="cancelled", file="a.gcode")
        s.changed.emit()
        self.assertEqual([e.copies for e in page.queue.entries], [1])
        self.assertTrue(any("did not go to its end" in m for m in self.messages))
        self.assertEqual(len(extras.load("print_queue")["entries"]), 1)

        file.unlink()
        page.clear("1")
        self.assertEqual(len(starts), 2)
        self.assertFalse(page.run.isChecked())          # nobody is there to answer: everything stops
        self.assertEqual(page.queue.entries[0].note, "File not found")

    def test_several_printers_one_must_be_chosen(self):
        """A file made for one machine could hit the frame of another."""
        w = self.w
        page = next(w.stack.widget(k) for k in range(w.stack.count()) if hasattr(w.stack.widget(k), "queue"))
        a, b = self.printer(ident="1", state="standby"), self.printer(ident="2", state="standby")
        starts = []
        for s in (a, b):
            s.send = lambda path, start, slots, then, s=s: starts.append(s.link.id)
        file = self.dir / "a.gcode"
        file.write_text("; filament_type = PLA\nG28\n")
        page.add(file)
        self.assertEqual(page.queue.entries[0].printer, "?")
        page.run.switch.setChecked(True)
        page.clear("1")
        page.clear("2")
        self.assertEqual(starts, [])
        page._set(page.queue.entries[0], printer="2")
        page.tick()
        self.assertEqual(starts, ["2"])

    def test_never_running_at_the_start(self):
        extras.save("print_queue", {"entries": [{"path": "/x/a.gcode", "copies": 2}, {"wrong": 1}], "auto": ["1"]})
        self.leave(self.w)
        _app, w = self.start()
        page = next(w.stack.widget(k) for k in range(w.stack.count()) if hasattr(w.stack.widget(k), "queue"))
        self.assertEqual((page.queue.on, page.queue.empty, len(page.queue.entries)), (False, set(), 1))


if __name__ == "__main__":
    unittest.main()
