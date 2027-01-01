"""Scales page, against a simulated CeleauGuard."""
import json
import unittest
from unittest import mock

import fake_printers as fake
from extra_window import WindowCase, extras, shapes

x = extras.ALL["scales"]
SCALE = {"id": "0123abcd", "name": "Bac", "note": "sous le tapis", "role": "parts", "cell": "load_cell parts", "capacity_g": 1000.0, "offset_g": 0.0, "resolution_g": 0.2,
         "error_low": None, "warn_low": None, "warn_high": 900.0, "error_high": None, "hold_s": 10.0, "on_warning": "notify", "on_error": "pause", "proved": False, "counts_per_gram": None,
         "stall_min": 0.0, "stall_g": 2.0, "warn_pct": 5.0, "error_pct": 12.0, "mass": 41.25, "stable": True, "level": "ok", "why": ""}


class FakeGuard:
    def __init__(self):
        self.status = {"api": 1, "version": "0", "link": "", "state": "printing", "file": "a.gcode", "macro": True, "cells": ["load_cell parts", "load_cell pellets"], "gate": {"camera": False},
                       "trial": None, "calibrating": "", "scales": [dict(SCALE)], "events": [{"id": 1, "t": 1, "text": "old"}],
                       "series": {"state": "running", "text": "", "file": "a.gcode", "part": 3, "count": 12, "expected": 20.0, "measured": 19.8, "good": 3, "doubtful": 0, "checked": 3}}
        self.orders, self.refuse = [], ""
        self.web = fake.Web(self.answer)

    def answer(self, method, path, query, head, body):
        if head.get("X-Api-Key") != "good":
            return 401, {}, {"error": "wrong key"}
        data = json.loads(body) if body else None
        if (method, path) == ("GET", "/api/status"):
            return 200, {}, self.status
        if path.endswith("/history"):
            return 200, {}, {"masses": [[1000.0 + 60 * k, 20.0 * k] for k in range(20)]}
        if path == "/api/parts":
            return 200, {}, {"parts": [{"t": 1e9, "file": f, "part": k, "count": 2, "expected": 20.0, "measured": m, "result": r, "note": "=x", "by": "checked", "fed": None, "purge": 1.0}
                                       for f, k, m, r in (("old", 1, 9.0, "ok"), ("a", 1, 20.5, "ok"), ("a", 2, 0.0, "missing"), ("a", 3, 21.5, "warning"))]}
        self.orders.append((method, path, data))
        if self.refuse:
            return 400, {}, {"error": self.refuse}
        if path.endswith("/tare"):
            return 200, {}, {**SCALE, "resolution_g": 0.3}
        if path.endswith("/trial"):
            self.status["trial"] = {"scale": SCALE["id"], "state": "waiting", "grams": data["grams"], "measured": None, "text": ""}
        return 200, {}, {"ok": True}


class Alone(unittest.TestCase):
    def test_amount(self):
        self.assertEqual((x.amount("12,5"), x.amount(" "), x.amount("", 0.0)), (12.5, None, 0.0))
        for bad in ("a", "nan", "1e9"):
            with self.assertRaises(ValueError):
                x.amount(bad)

    def test_needed(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.gcode"
            path.write_text("G1 X1\n; CELEAU_CHECK PART=9 MASS=99\nCELEAU_CHECK PART=1 COUNT=2 MASS=12.5\nG1 X2\nCELEAU_CHECK PART=2 COUNT=2 MASS=12.5\n", encoding="utf-8")
            self.assertEqual(x.needed(path), 25.0)
            path.write_text("G1 X1\n", encoding="utf-8")
            self.assertIsNone(x.needed(path))

    def test_table(self):
        self.assertIn("'=x", x.table([{"t": 0, "note": "=x"}], ("note",)))


class Window(WindowCase):
    def setUp(self):
        super().setUp()
        self.g = FakeGuard()
        self.addCleanup(self.g.web.close)
        self.page = self.w.scales_page
        self.s = self.printer(state="standby")
        self.s.driver.host = "127.0.0.1"
        self.w.printer_page.select("1")
        self.w.go(self.page)

    def connect(self, key="good"):
        self.page.key.setText(key)
        self.page.port.setText(str(self.g.web.port))
        self.page.use_key()
        self.wait(lambda: not self.page.waiting)

    def dialog(self, act):
        from ui.dialogs import Dialog
        return mock.patch.object(Dialog, "exec", act)

    def test_key(self):
        self.assertFalse(self.page.add.isEnabled())
        self.connect("bad")
        self.assertIn("refuses this key", self.page.about.text())
        self.connect()
        self.assertTrue(self.page.add.isEnabled())
        self.assertEqual(extras.load("scales")["1"]["key"], "good")
        self.g.status = {"api": 99}
        self.page.tick()
        self.wait(lambda: "another generation" in self.page.about.text())

    def test_shown(self):
        self.connect()
        card = self.page.cards[SCALE["id"]]
        self.assertEqual((card.title_label.text(), card.tile.value.text(), self.page.part.value.text()), ("Bac", "41.2 g", "3/12"))
        self.assertIn("Not tried yet", card.note.text())
        self.wait(lambda: len(card.curve.points) > 1)
        self.page.grab()
        self.assertFalse(self.page.go_on.isVisible())
        self.g.status["events"].append({"id": 2, "t": 2, "text": "Part 4: nothing came onto the scale: the part may still be on the bed. The printer stays paused"})
        self.g.status["series"].update(state="stopped", text="nothing came onto the scale: the part may still be on the bed", part=4)
        self.page.tick()
        self.wait(lambda: self.page.go_on.isVisible())
        self.assertEqual(sum("Part 4" in m for m in self.messages), 1)
        self.assertFalse(any("old" in m for m in self.messages))
        with mock.patch("ui.dialogs.ask", lambda *a, **k: "no"):
            self.page.accept_part()
        self.assertEqual(self.g.orders, [])
        with mock.patch("ui.dialogs.ask", lambda *a, **k: "yes"):
            self.page.accept_part()
        self.wait(lambda: self.g.orders)
        self.assertEqual(self.g.orders[0][1], "/api/series/accept")

    def test_new_scale(self):
        self.connect()
        seen = []

        def use(d):
            self.assertEqual([d.cell.itemData(k) for k in range(d.cell.count())], ["load_cell pellets"])
            d.fields["name"].setText("Trémie")
            d.role.setCurrentIndex(d.role.findData("pellets"))
            d.fields["warn_low"].setText("abc")
            d.save()
            self.assertIn("is not a number", d.wrong.text())
            d.fields["warn_low"].setText("500,5")
            self.g.refuse = "another scale has this name"
            d.save()
            self.wait(lambda: d.wrong.text() == "another scale has this name")
            self.g.refuse = ""
            d.save()
            self.wait(lambda: d.result_key == "save")
            seen.append(1)
        with self.dialog(use):
            self.page.edit("")
        self.assertTrue(seen)
        method, path, body = self.g.orders[-1]
        self.assertEqual((method, path, body["name"], body["warn_low"], body["error_low"], body["role"]), ("POST", "/api/scales", "Trémie", 500.5, None, "pellets"))

    def test_edit_and_delete(self):
        self.connect()

        def use(d):
            d.result_key = "delete"
        with self.dialog(use), mock.patch("ui.dialogs.ask", lambda *a, **k: "yes"):
            self.page.edit(SCALE["id"])
        self.wait(lambda: self.g.orders)
        self.assertEqual(self.g.orders[-1][:2], ("DELETE", f"/api/scales/{SCALE['id']}"))

    def test_tare_and_calibration(self):
        self.connect()
        self.page.tare(SCALE["id"])
        self.wait(lambda: any("trembles by 0.3 g" in m for m in self.messages))

        def use(d):
            self.assertEqual([b.isEnabled() for b in d.steps], [True, False, False])
            d.steps[0].click()
            self.wait(lambda: d.steps[1].isEnabled())
            d.mass.setText("500")
            d.steps[1].click()
            self.wait(lambda: d.steps[2].isEnabled())
            d.steps[2].click()
            self.wait(lambda: d.step == 3)
        with self.dialog(use):
            self.page.calibrate(SCALE["id"])
        self.assertEqual([o[2].get("step") for o in self.g.orders[1:]], ["start", "weigh", "save"])
        self.g.orders.clear()

        def leave(d):
            d.steps[0].click()
            self.wait(lambda: d.steps[1].isEnabled())
        with self.dialog(leave):
            self.page.calibrate(SCALE["id"])
        self.wait(lambda: len(self.g.orders) == 2)
        self.assertEqual(self.g.orders[-1][2]["step"], "abort")

    def test_trial(self):
        self.connect()

        def use(d):
            d.start.click()
            self.wait(lambda: "now" in d.said.text())
            self.page.tick()
            self.wait(lambda: not d.stale)
            self.g.status["trial"] = {"scale": SCALE["id"], "state": "good", "grams": None, "measured": 20.1, "text": ""}
            self.page.tick()
            self.wait(lambda: "Seen: 20.1 g" in d.said.text())
        with self.dialog(use):
            self.page.attempt(SCALE["id"])

    def test_not_enough_pellets(self):
        self.connect()
        path = self.dir / "s.gcode"
        path.write_text("CELEAU_CHECK PART=1 COUNT=1 MASS=300\n", encoding="utf-8")
        self.assertEqual(self.w.printer_page._doubts(self.s, {}, path), [])
        self.g.status["scales"][0].update(role="pellets", mass=250.0, error_low=50.0)
        self.page.tick()
        self.wait(lambda: self.page.status["scales"][0]["role"] == "pellets")
        self.assertEqual(self.w.printer_page._doubts(self.s, {}, path), ["Bac holds 200 g, this series needs about 300 g"])

    def test_read_by_weigh_the_parts(self):
        self.connect()
        self.add(shapes.box(20, 20, 10))
        self.slice()
        seen = []

        def use(d):
            d.read.click()
            self.wait(lambda: d.edit.toPlainText())
            seen.extend(float(v) for v in d.edit.toPlainText().split())
        with self.dialog(use):
            self.w.weigh_parts()
        self.assertEqual(len(seen), 2)                          # only the last series, without the missing part
        r = self.w.ws.result(self.w.ws.plate)
        more = extras.ALL["weigh_parts"].beside(self.w.ws.project, self.w.ws.plate, r)
        self.assertAlmostEqual(seen[0], 20.5 - more, places=1)

    def test_export(self):
        self.connect()
        with mock.patch("extras.scales.QFileDialog", create=True), mock.patch("PySide6.QtWidgets.QFileDialog.getSaveFileName", return_value=(str(self.dir / "p.csv"), "")):
            self.page.export_parts()
            self.wait(lambda: (self.dir / "p.csv").exists())
        self.assertIn("missing", (self.dir / "p.csv").read_text(encoding="utf-8-sig"))

    def test_other_printers(self):
        self.connect()
        b = self.printer("bambu", "b", state="standby")
        self.w.printer_page.select(b.link.id)
        self.page.tick()
        self.assertIsNone(self.page.status)
        self.assertFalse(self.page.series.isVisible())


class Transition(WindowCase):
    def test_mass_in_the_series(self):
        import re

        import settings
        settings.save_transition("CELEAU_CHECK PART={PART_INDEX} COUNT={PART_COUNT} MASS={PART_MASS}")
        self.w.transition_page.reload()
        self.add(shapes.box(20, 20, 10))
        self.w.ws.plate.count = 3
        self.w.ws.commit()
        self.slice()
        text = self.series().read_text(encoding="utf-8")
        found = re.findall(r"^CELEAU_CHECK PART=(\d) COUNT=3 MASS=([\d.]+)$", text, re.M)
        self.assertEqual([f[0] for f in found], ["1", "2", "3"])
        self.assertEqual(found[0][1], re.search(r"filament used \[g\] = ([\d.]+)", text)[1])
        self.assertGreater(x.needed(self.dir / "out.gcode"), 3)


if __name__ == "__main__":
    unittest.main()
