"""Spools of a Spoolman server."""
import json
import unittest
from unittest import mock

import fake_printers as fake
from extra_window import WindowCase, extras, shapes

spoolman = extras.ALL["spoolman"]
FOUND = [{"id": 3, "remaining_weight": 900.0, "filament": {"name": "Galaxy", "material": "PLA", "color_hex": "111111", "vendor": {"name": "Maker"}}},
         {"id": 4, "remaining_weight": 1.5, "filament": {"name": "Rest", "material": "PLA"}},
         {"id": 5, "filament": {"material": "PETG"}}, {"id": 6, "archived": True, "filament": {}}]


def server(seen, linked=None):
    def answer(method, path, _q, _head, body):
        if path == "/api/v1/spool":
            return 200, {}, FOUND
        if method == "PUT" and path.startswith("/api/v1/spool/") and path.endswith("/use"):
            seen.append((int(path.split("/")[4]), json.loads(body)))
            return 200, {}, {}
        if path == "/server/spoolman/status" and linked is not None:
            return 200, {}, {"result": {"spoolman_connected": linked, "spool_id": None, "pending_reports": []}}
        if path == "/server/spoolman/spool_id":
            seen.append(json.loads(body))
            return 200, {}, {"result": {"spool_id": 3}}
        return 404, {}, {"error": {"message": "no"}}
    return fake.Web(answer)


class Requests(unittest.TestCase):
    def test_server(self):
        seen = []
        web = server(seen)
        self.addCleanup(web.close)
        s = spoolman.Server(f"127.0.0.1:{web.port}")
        self.assertEqual(s.spools(), [
            {"id": 3, "name": "Maker Galaxy", "type": "PLA", "color": "#111111", "left": 900.0},
            {"id": 4, "name": "Rest", "type": "PLA", "color": "", "left": 1.5}, {"id": 5, "name": "#5", "type": "PETG", "color": "", "left": None}])
        s.use(3, 12.3456)
        self.assertEqual(seen, [(3, {"use_weight": 12.35})])

    def test_only_the_local_network(self):
        from printers.net import PrinterError
        with self.assertRaises(PrinterError):
            spoolman.Server("8.8.8.8").spools()

    def test_used(self):
        parts = [{0: 10.0}, {0: 10.0, 1: 4.0}, {0: 10.0}]
        self.assertEqual(spoolman.used(parts, 3, True), {0: 30.0, 1: 4.0})
        self.assertEqual(spoolman.used(parts, 1, False), {0: 15.0, 1: 2.0})
        self.assertEqual(spoolman.used(parts, 0, False), {0: 5.0})


class Page(WindowCase):
    def test_choice_warning_and_count(self):
        seen = []
        web = server(seen)
        self.addCleanup(web.close)
        w = self.w
        action = next(a for a in w.prepare_page.more_menu.actions() if a.text() == "Spools…")
        card = next(c for c in w.settings_page.findChildren(type(w.settings_page.series.parentWidget())) if c.findChildren(type(w.settings_page.startup)) and
                    any(f.placeholderText() == "spoolman.local:7912" for f in c.findChildren(type(w.settings_page.startup))))
        field = next(f for f in card.findChildren(type(w.settings_page.startup)) if f.placeholderText() == "spoolman.local:7912")
        field.setText(f"127.0.0.1:{web.port}")
        field.editingFinished.emit()
        self.add(shapes.box(20, 20, 10))
        w.ws.project.cycles = 3
        self.slice()
        grams = spoolman.plate_grams(w.ws.plate.gcode)[0]

        def pick(ident):
            def run(dlg):
                from ui.widgets import Combo
                box = dlg.findChildren(Combo)[0]
                self.wait(lambda: box.count() > 1)
                self.assertEqual([box.itemData(k) for k in range(box.count())], [None, 3, 4, 5])
                box.setCurrentIndex(box.findData(ident))
                dlg.result_key = "use"
            return run
        from ui.dialogs import Dialog
        with mock.patch.object(Dialog, "exec", pick(4)):
            action.trigger()
        w.show_page(2)
        self.assertEqual([(c.title, c.detail) for c in w.sequence_page.more_warnings()], [("Spool too short", f"Rest: 2 g left, the series needs {3 * grams:.0f} g")])
        with mock.patch.object(Dialog, "exec", pick(3)):
            action.trigger()
        self.assertEqual(w.sequence_page.more_warnings(), [])

        out = self.series()
        size = out.stat().st_size
        session = mock.Mock()
        session.link.kind, session.link.name = "bambu", "X"
        w.printer_page.ended.emit(out.name, size, "complete", 3)        # not started from here: not counted
        w.printer_page.sent.emit(session, out, True, {})
        self.wait(lambda: extras.load("spoolman")["pending"])
        w.printer_page.ended.emit(out.name, size, "cancelled", 1)
        self.wait(lambda: seen)
        w.printer_page.ended.emit(out.name, size, "cancelled", 1)       # once only
        self.wait(lambda: any("taken off" in m for m in self.messages))
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], 3)
        self.assertAlmostEqual(seen[0][1]["use_weight"], 1.5 * grams, delta=0.02)

    def test_moonraker_counts_by_itself(self):
        seen = []
        web = server(seen, linked=True)
        self.addCleanup(web.close)
        import printers
        w = self.w
        self.add(shapes.box(20, 20, 10))
        self.slice()
        key = spoolman.key_of(w.ws.project.filaments[0])
        self.leave(w)
        extras.save("spoolman", {"address": f"127.0.0.1:{web.port}", "spools": {key: 3}})
        _app, self.w = self.start()
        self.add(shapes.box(20, 20, 10))
        self.slice()
        out = self.series()
        session = mock.Mock()
        session.link = printers.Link("1", "moonraker", name="K", host=f"127.0.0.1:{web.port}")
        session.driver = printers.make(session.link)
        self.w.printer_page.sent.emit(session, out, True, {})
        self.wait(lambda: any("announced" in m for m in self.messages))
        self.assertEqual(seen, [{"spool_id": 3}])
        self.assertEqual(extras.load("spoolman").get("pending"), {})


if __name__ == "__main__":
    unittest.main()
