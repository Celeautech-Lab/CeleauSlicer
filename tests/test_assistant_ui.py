"""An AI in front of the open window and of a simulated printer: what it can do, and what it cannot."""
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
try:
    from PySide6.QtWidgets import QApplication, QFileDialog
except ImportError:
    raise unittest.SkipTest("PySide6 not installed") from None

import assistant  # noqa: E402
import shapes  # noqa: E402
from assistant import guide  # noqa: E402
from printers import Link  # noqa: E402
from slicer import mesh_io, profiles  # noqa: E402
from test_series_tools import fake_printer  # noqa: E402
from ui import dialogs  # noqa: E402

READY = {"print_stats": {"state": "standby", "filename": ""}, "virtual_sdcard": {}, "extruder": {"temperature": 25, "target": 0}, "heater_bed": {"temperature": 24, "target": 0}}
YES = {"user_says_bed_is_empty": True, "user_says_filament_is_loaded": True}


class AssistantInTheWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        cls._env = mock.patch.dict(os.environ, {k: str(cls.dir) for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME", "USERPROFILE")})
        cls._env.start()
        cls.models = cls.dir / "CeleauSlicer"
        cls.models.mkdir()
        mesh_io.write_stl(cls.models / "Crochet été.stl", shapes.box(30, 20, 4))
        mesh_io.write_stl(cls.models / "Pin.stl", shapes.cylinder(4, 10))
        mesh_io.write_stl(cls.dir / "Private.stl", shapes.box(9, 9, 9))
        profiles.save("printer", "Bench", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
        cls._busy = socket.create_server(("127.0.0.1", 0))               # a port that is already taken: the window says it and goes on
        assistant.save(assistant.Config(on=True, port=cls._busy.getsockname()[1]))
        from gui import create_app
        cls.app, cls.w = create_app(["test"])
        cls.w.show()
        cls.a = cls.w.assistant

    @classmethod
    def tearDownClass(cls):
        cls.w.ws._saved = cls.w.ws._state()[0]
        cls.w.close()
        cls._busy.close()
        cls._env.stop()
        cls._tmp.cleanup()

    def setUp(self):
        self.level("ask")
        self.w.ws.new()
        self.w.ws.set_preset("filament", "Generic PLA")
        self.a.bench.prints.clear()
        self.asked = []
        patches = [mock.patch.object(dialogs, "ask", lambda _p, title, text, *_a, **_k: self.asked.append((title, text))),
                   mock.patch.object(dialogs, "error", lambda _p, title, text: self.asked.append((title, text)))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def level(self, level, pairs=()):
        self.a.config = assistant.Config(on=True, level=level, pairs=[list(p) for p in pairs])
        assistant.save(self.a.config)

    def wait(self, done, seconds=30):
        end = time.time() + seconds
        while not done() and time.time() < end:
            self.app.processEvents()
        self.assertTrue(done())

    def call(self, name, meanwhile=None, **arguments):
        """(True when it worked, what it says), asked from another thread as the server does."""
        out = []
        t = threading.Thread(target=lambda: out.append(self.a.bench.call(name, arguments, "Claude")), daemon=True)
        t.start()
        end = time.time() + 60
        while t.is_alive() and time.time() < end:
            self.app.processEvents()
            if meanwhile is not None:
                meanwhile()
        r = out[0]
        text = r["content"][-1]["text"]
        try:
            text = json.loads(text)
        except ValueError:
            pass
        return not r.get("isError"), text

    def answer(self, start):
        """The user, in front of the window that asks."""
        def look():
            d = self.a.bench._dialog
            if d is not None and d.isVisible():
                d.buttons.itemAt(d.buttons.count() - (1 if start else 2)).widget().click()
        return look

    def prepared(self, **more):
        good, r = self.call("prepare_print", parts=[{"model": "Crochet été.stl", "use": "strong", **more}])
        self.assertTrue(good, r)
        while r["state"] == "working":
            good, r = self.call("check_print", print_id=r["print_id"])
        self.assertEqual(r["state"], "ready", r)
        return r

    def printer(self, server, **more):
        page = self.w.printer_page
        page.set_link(Link("1", "moonraker", "Garage", f"127.0.0.1:{server.server_port}", "secret", **more))
        self.addCleanup(self._forget)
        return page

    def _forget(self):
        page = self.w.printer_page
        for s in page.sessions.values():
            s.finish()
        page.sessions.clear()
        page.current = ""

    # ------------------------------------------------------------ preparing
    def test_from_a_need_to_a_sliced_plate(self):
        self.assertIn("port", self.a.error)
        good, r = self.call("find_models", search="ete crochet")
        self.assertEqual([m["model"] for m in r["models"]], ["Crochet été.stl"])
        r = self.prepared(copies=2, settings={"infill_density": 60})
        part = r["parts"][0]
        self.assertEqual((part["use"], part["copies"], part["size_mm"]), ("strong", 2, [30.0, 20.0, 4.0]))
        self.assertEqual(part["as_asked"], {"infill_density": 60.0})
        self.assertFalse([t for t in part["decided"] if "Infill" in t])                  # what was asked, not what the use would have given
        self.assertTrue(part["decided"] and r["filament_g"] > 0 and r["time"] and r["layers"] == 20)
        plate = self.w.ws.plate
        self.assertEqual((plate.name, plate.items[0].overrides["infill_density"], plate.items[0].overrides["wall_count"]), ("Crochet été", 60.0, 5))
        self.assertIs(self.w.stack.currentWidget(), self.w.preview_page)                  # the user sees it
        good, r = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "fit"}, {"model": "Crochet été.stl", "use": "draft", "scale_percent": 50}], filament="Generic PETG", replaces=r["print_id"])
        self.assertEqual((good, r["filament"], len(r["parts"]), len([p for p in self.w.ws.project.plates if p.items])), (True, "Generic PETG", 2, 1))
        good, text = self.call("see", what="plate", print_id=r["print_id"])
        self.assertTrue(good)

    def test_what_it_cannot_reach(self):
        for name in ("../Private.stl", str(self.dir / "Private.stl"), "nothing.stl", "settings.json", "/etc/passwd"):
            good, text = self.call("prepare_print", parts=[{"model": name, "use": "draft"}])
            self.assertFalse(good)
            self.assertIn("allowed", text)
        for key in ("nozzle_temperature", "start_gcode", "bed_x", "travel_speed", "nonsense"):
            good, text = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "draft", "settings": {key: 1}}])
            self.assertFalse(good, key)
        good, text = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "draft", "settings": {"wall_count": -3}}])
        self.assertIn("between", text)
        good, text = self.call("find_settings", search="nozzle temperature")
        self.assertEqual(text["settings"], [])
        self.assertIn("Nozzle (", text["message"])                                       # it exists, and is not for an AI
        self.assertIn("Nothing with", self.call("find_settings", search="zzz")[1]["message"])
        if hasattr(os, "symlink") and sys.platform != "win32":
            (self.models / "link.stl").symlink_to(self.dir / "Private.stl")
            self.addCleanup((self.models / "link.stl").unlink)
            self.assertFalse(self.call("prepare_print", parts=[{"model": "link.stl", "use": "draft"}])[0])

    def test_the_plates_of_the_user_are_not_touched(self):
        self.w.prepare_page.add_files([self.models / "Pin.stl"])
        mine = self.w.ws.plate
        before = json.dumps(mine.items[0].overrides), mine.items[0].copies
        r = self.prepared()
        self.assertEqual((json.dumps(mine.items[0].overrides), mine.items[0].copies), before)
        self.assertEqual(len(self.w.ws.project.plates), 2)
        good, text = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "draft"}], filament="Generic PETG")
        self.assertFalse(good)                                                           # it would change the material of his plate
        self.assertIn("plates of the user", text)
        self.assertEqual(self.w.ws.project.presets["filament"], "Generic PLA")
        self.w.ws.plate.items[0].overrides["wall_count"] = 9                             # changed by the user afterwards
        self.w.ws.commit()
        self.assertEqual(self.call("check_print", print_id=r["print_id"])[1]["state"], "changed")
        self.assertFalse(self.call("start_print", print_id=r["print_id"], **YES)[0])

    def test_problems_are_said_and_not_sliced(self):
        good, r = self.call("prepare_print", parts=[{"model": "Crochet été.stl", "use": "draft", "scale_percent": 3000}])
        self.assertEqual((good, r["state"]), (True, "problem"))
        self.assertTrue(r["problems"])
        self.assertIsNone(self.w.ws.plate.gcode)
        self.assertFalse(self.call("save_print", print_id=r["print_id"])[0])
        self.assertFalse(self.call("check_print", print_id="x")[0])

    def test_a_window_waits_for_the_user(self):
        d = dialogs.Dialog(self.w, "Something else")
        d.open()
        good, text = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "draft"}])
        d.reject()
        self.assertFalse(good)
        self.assertIn("window is open", text)

    def test_the_window_that_connects_it_does_not_stop_it(self):
        from ui.assistant_page import ConnectDialog
        d = ConnectDialog(self.w, self.a)
        d.open()
        good, r = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "draft"}])
        self.assertTrue(good, r)
        self.assertFalse(d.isVisible())

    def test_another_filament_removes_the_first_print_and_says_it(self):
        first = self.prepared()["print_id"]
        good, r = self.call("prepare_print", parts=[{"model": "Pin.stl", "use": "draft"}], filament="Generic PETG")
        self.assertEqual((good, r["removed_prints"]), (True, [first]))
        good, r = self.call("check_print", print_id=first)
        self.assertEqual(r["state"], "gone")
        self.assertIn("another filament", r["message"])
        self.assertTrue(self.call("see", what="plate")[0])                               # the last one
        self.assertNotIn("Without the tools", self.call("get_guide")[1])

    def test_names_that_people_know(self):
        self.assertEqual([assistant.known_as(n) for n in ("local-agent-mode-CeleauSlicer", "claude-ai", "codex-mcp-client", "Bob")], ["Claude", "Claude", "Codex", "Bob"])

    # ------------------------------------------------------------ the printer
    def test_start_with_the_agreement_on_the_screen(self):
        r = self.prepared()
        status = json.loads(json.dumps(READY))
        with fake_printer(status) as server:
            self.printer(server)
            ident = r["print_id"]
            for no in ({"user_says_bed_is_empty": False}, {"user_says_filament_is_loaded": False}):
                self.assertFalse(self.call("start_print", print_id=ident, **{**YES, **no})[0])
            good, r = self.call("start_print", self.answer(False), print_id=ident, **YES)
            self.assertEqual(r["state"], "refused")
            self.assertFalse(any("upload" in c[0] or "start" in c[0] for c in server.calls))
            good, r = self.call("start_print", self.answer(True), print_id=ident, **YES)
            self.assertIn(r["state"], ("starting", "working"))                           # sent; this printer has not begun to say so
            self.wait(lambda: any("print/start" in c[0] for c in server.calls))
            self.assertEqual(assistant.load().pairs, [["Bench", "1"]])                   # this printer was confirmed on the screen
            status["print_stats"].update(state="printing", filename="Crochet été.gcode", print_duration=10.0)
            s = self.w.printer_page.sessions["1"]
            s.poll()
            self.wait(lambda: s.ready and s.state.state == "printing")
            good, r = self.call("check_print", print_id=ident)
            self.assertEqual(r["state"], "printing")
            text = json.dumps(self.call("get_status"))
            for secret in ("127.0.0.1", "secret", str(server.server_port)):
                self.assertNotIn(secret, text)
            other = self.prepared()
            good, text = self.call("start_print", self.answer(True), print_id=other["print_id"], **YES)
            self.assertFalse(good)                                                       # never over a running print
            self.assertIn("not free", text)
            self.assertFalse(self.call("control_print", action="resume")[0])
            self.assertTrue(self.call("control_print", action="pause")[0])
            self.assertTrue(any(c[0].endswith("/pause") for c in server.calls))

    def test_start_from_the_chat(self):
        r = self.prepared()
        with fake_printer(json.loads(json.dumps(READY))) as server:
            self.printer(server)
            self.level("direct")
            seen = []

            def look():
                if self.a.bench._dialog is not None and self.a.bench._dialog.isVisible():
                    seen.append(1)
                    self.answer(True)()
            self.call("start_print", look, print_id=r["print_id"], **YES)
            self.assertTrue(seen)                                                        # a printer never confirmed: asked once here
            self.wait(lambda: any("print/start" in c[0] for c in server.calls))
            r, seen[:] = self.prepared(), []
            count = len([c for c in server.calls if "print/start" in c[0]])
            self.call("start_print", look, print_id=r["print_id"], **YES)
            self.wait(lambda: len([c for c in server.calls if "print/start" in c[0]]) == count + 1)
            self.assertEqual(seen, [])

    def test_prepare_only(self):
        r = self.prepared()
        self.level("prepare")
        with fake_printer(json.loads(json.dumps(READY))) as server:
            page = self.printer(server)
            page.connect_printer()
            self.wait(lambda: page.ready)
            good, r = self.call("start_print", print_id=r["print_id"], **YES)
            self.assertEqual((good, r["state"]), (True, "ready"))
            self.assertFalse(self.call("control_print", action="stop")[0])
            self.assertEqual(page.file.name, "Crochet été.gcode")                        # ready for the user, on the printer page
            self.assertFalse(any("upload" in c[0] or "start" in c[0] or "cancel" in c[0] for c in server.calls))

    def test_without_a_printer(self):
        r = self.prepared()
        good, text = self.call("start_print", print_id=r["print_id"], **YES)
        self.assertFalse(good)
        self.assertIn("save_print", text)
        for wanted in ("Crochet été.gcode", "Crochet été (2).gcode"):
            good, saved = self.call("save_print", print_id=r["print_id"])
            self.assertEqual((good, saved["file"]), (True, wanted))
            self.assertIn("; BODYSTART", (self.models / wanted).read_text(encoding="utf-8"))
            self.assertNotIn(str(self.dir), json.dumps(saved))

    # ------------------------------------------------------------ order pasted
    def test_an_order_from_a_chat(self):
        if not mesh_io.step_available():
            self.skipTest("STEP library not installed")
        text = guide._EXAMPLE.replace("hook.stl", "C:/somewhere/pin.stl")
        QApplication.clipboard().setText(f"Here it is:\n{text}")
        self.w.paste_order()
        self.wait(lambda: self.a._task is None)
        self.wait(lambda: self.w.ws.plate.gcode is not None)
        self.assertEqual([(i.use, len(i.copies)) for i in self.w.ws.plate.items], [("strong", 2), ("fit", 1)])
        self.assertEqual(self.w.ws.project.presets["filament"], "Generic PETG")
        self.assertEqual(self.asked, [])
        with mock.patch.object(QFileDialog, "getOpenFileName", return_value=(str(self.dir / "Private.stl"), "")) as asked:
            self.a.paste('{"celeau_order": 1, "parts": [{"model": "unknown.stl", "use": "draft"}]}')       # the user shows the file himself
            asked.assert_called_once()
            self.wait(lambda: self.a._task is None)
        self.assertIn("Private", [i.name for i in self.w.ws.plate.items])
        self.a.paste('{"celeau_order": 1, "parts": 3}')
        self.assertEqual(self.asked[-1][0], "No order to read")
        QApplication.clipboard().setText("only words")
        before = len(self.asked)
        self.w.paste_order()                                                             # Ctrl+V of something else says nothing
        self.assertEqual(len(self.asked), before)


if __name__ == "__main__":
    unittest.main()
