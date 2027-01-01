"""Everyday control of a Klipper printer, against a simulated Moonraker."""
import time
import unittest
from unittest import mock

import fake_printers as fake
from extra_window import WindowCase, extras

import printers
from printers import net

x = extras.ALL["klipper_control"]
OBJECTS = ["webhooks", "configfile", "print_stats", "toolhead", "gcode_move", "heaters", "extruder", "heater_bed", "temperature_sensor pi", "fan", "fan_generic filter",
           "gcode_macro PARK", "gcode_macro _HIDDEN", "gcode_macro PAUSE", "gcode_macro CELEAU_CHECK"]
HEATERS = {"available_heaters": ["extruder", "heater_bed"], "available_sensors": ["extruder", "heater_bed", "temperature_sensor pi"]}
SETTINGS = {"settings": {"extruder": {"max_temp": 280.0}, "gcode_macro park": {"description": "Parks"}, "gcode_macro pause": {"rename_existing": "BASE_PAUSE"}}}


class Moonraker:
    def __init__(self):
        self.scripts, self.calls, self.info, self.slow, self.state = [], [], "ready", 0, "standby"
        self.check = None
        self.web = fake.Web(self.answer)
        self.port = self.web.port

    def answer(self, method, path, query, _head, body):
        import json
        data = json.loads(body) if body else {}
        self.calls.append((method, path))

        def good(v):
            return 200, {}, {"result": v}
        if path == "/printer/info":
            return good({"state": self.info, "state_message": "Emergency stop"})
        if path == "/printer/emergency_stop":
            self.info = "shutdown"
            return good("ok")
        if path == "/printer/firmware_restart":
            self.info = "ready"
            return good("ok")
        if path == "/server/files/list":
            return good([{"path": "dir/a b.gcode", "size": 2_000_000, "modified": 5}])
        if path == "/server/gcode_store":
            return good({"gcode_store": [{"message": "G28", "type": "command"}, {"message": "// done", "type": "response"}]})
        if path == "/server/temperature_store":
            return good({"extruder": {"temperatures": [20 + k / 10 for k in range(100)]}})
        if path == "/printer/gcode/script":
            time.sleep(self.slow)
            self.scripts.append(data["script"])
            return good("ok")
        if self.info != "ready":
            return 503, {}, {"error": {"message": "Klippy is not ready"}}
        if path == "/printer/objects/list":
            return good({"objects": OBJECTS})
        if path == "/printer/objects/query":
            full = {"heaters": HEATERS, "configfile": SETTINGS, "print_stats": {"state": self.state, "filename": "a.gcode" if self.state != "standby" else ""}, "virtual_sdcard": {},
                    "extruder": {"temperature": 200.4, "target": 210.0}, "heater_bed": {"temperature": 60.0, "target": 60.0}, "temperature_sensor pi": {"temperature": 44.0},
                    "fan": {"speed": 0.5}, "fan_generic filter": {"speed": 0.0}, "toolhead": {"position": [1, 2, 3, 0], "homed_axes": "xyz"},
                    "gcode_move": {"speed_factor": 1.0, "extrude_factor": 0.95, "homing_origin": [0, 0, 0.02, 0]}, "gcode_macro CELEAU_CHECK": self.check}
            return good({"status": {k: full[k] for k in data["objects"] if full.get(k) is not None}})
        return good("ok")


class Alone(unittest.TestCase):
    def test_what_the_printer_has(self):
        has = x.inventory(OBJECTS, HEATERS, SETTINGS)
        self.assertEqual((has["heaters"], has["sensors"], has["fans"]), (["extruder", "heater_bed"], ["temperature_sensor pi"], ["fan", "fan_generic filter"]))
        self.assertEqual(has["macros"], [("PARK", "Parks")])
        self.assertEqual(has["limits"]["extruder"], 280.0)
        self.assertEqual(x.inventory([], {}, {})["macros"], [])

    def test_commands(self):
        self.assertEqual(x.heat("heater_generic chamber", 45), "SET_HEATER_TEMPERATURE HEATER=chamber TARGET=45")
        self.assertEqual((x.fan("fan", 50), x.fan("fan_generic filter", 30)), ("M106 S128", "SET_FAN_SPEED FAN=filter SPEED=0.3"))
        self.assertEqual(x.jog("Z", -0.1).splitlines()[2], "G1 Z-0.1 F600")
        for bad in ("heater_generic a\nM112", "heater_generic a b"):
            with self.assertRaises(ValueError):
                x.heat(bad, 1)


class Driver(unittest.TestCase):
    def setUp(self):
        self.m = Moonraker()
        self.addCleanup(self.m.web.close)
        self.p = printers.make(printers.Link("1", "moonraker", host=f"127.0.0.1:{self.m.port}"))
        self.p.http.timeout = 0.5

    def test_long_command(self):
        self.assertTrue(self.p.script("G28"))
        self.m.slow = 1.2
        self.assertFalse(self.p.script("M109 S200"))
        with self.assertRaises(net.Slow):
            self.p.call("POST", "/printer/gcode/script", {"script": "x"})
        self.m.web.close()
        with self.assertRaises(net.PrinterError) as caught:     # nobody there is not the same as slow
            self.p.script("G28")
        self.assertNotIsInstance(caught.exception, net.Slow)

    def test_camera_and_scale(self):
        self.assertTrue(self.p.bed_seen(3))                     # no scale waits: the print goes on
        self.assertIn(("POST", "/printer/print/resume"), self.m.calls)
        self.m.calls.clear()
        self.m.check = {"waiting": 1, "part": 3}
        self.assertFalse(self.p.bed_seen(3))
        self.assertEqual(self.m.scripts, ["SET_GCODE_VARIABLE MACRO=CELEAU_CHECK VARIABLE=camera VALUE=3"])
        self.assertNotIn(("POST", "/printer/print/resume"), self.m.calls)

    def test_only_klipper_has_it(self):
        for kind in printers.KINDS:
            self.assertEqual(kind.make.EMERGENCY, kind.id == "moonraker", kind.id)


class Window(WindowCase):
    def setUp(self):
        super().setUp()
        self.m = Moonraker()
        self.addCleanup(self.m.web.close)
        self.page = self.w.control_page
        self.pages = self.w.printer_page

    def connect(self):
        self.pages.set_link(printers.Link("k", "moonraker", "Voron", f"127.0.0.1:{self.m.port}"))
        self.pages.connect_printer()
        self.w.go(self.page)
        self.wait(lambda: self.page.has is not None and self.page.files)

    def test_page(self):
        from ui import dialogs
        self.w.go(self.page)
        self.assertTrue(self.page.none.isVisible())
        self.connect()
        self.assertTrue(self.page.body.isVisible())
        self.assertEqual(self.page.temps["extruder"].text(), "200.4 °C / 210")
        self.assertEqual(self.page.macro.count(), 1)
        self.assertIn("> G28", self.page.log.toPlainText())
        self.page.targets["extruder"].setValue(300)
        self.page.set_heat("extruder")
        self.assertIn("280 °C at most", self.messages[-1])
        self.page.targets["extruder"].setValue(220)
        self.page.set_heat("extruder")
        self.wait(lambda: self.m.scripts)
        self.assertEqual(self.m.scripts, ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=220"])
        self.assertTrue(all(b.isEnabled() for b in (*self.page.moves, *self.page.starts)))
        self.page.grab()

        self.m.state = "printing"                               # nothing moves during a print, and a command is asked once
        self.wait(lambda: self.page.printing and not self.page.moves[0].isEnabled())
        self.assertFalse(any(b.isEnabled() for b in (*self.page.moves, *self.page.starts)))
        asked = []
        with mock.patch.object(dialogs, "ask", lambda *a, **k: asked.append(a[1]) or "no"):
            self.page.run_macro()
        self.assertEqual((len(asked), len(self.m.scripts)), (1, 1))
        with mock.patch.object(dialogs, "ask", lambda *a, **k: asked.append(a[1]) or "yes"):
            self.page.params.setText("X=10")
            self.page.run_macro()
            self.page.run_macro()
        self.wait(lambda: len(self.m.scripts) == 3)
        self.assertEqual((len(asked), self.m.scripts[-1]), (2, "PARK X=10"))

    def test_emergency(self):
        self.connect()
        self.w.go(self.pages)
        self.assertTrue(self.pages.stop_btn.isVisible())
        self.pages.stop_btn.click()
        self.wait(lambda: self.m.info == "shutdown")
        self.w.go(self.page)
        self.wait(lambda: self.page.halted.isVisible())
        self.assertFalse(self.page.body.isVisible())
        self.page.restart()
        self.wait(lambda: self.page.body.isVisible())

    def test_connected_while_klipper_is_stopped(self):
        self.m.info = "shutdown"
        self.pages.set_link(printers.Link("k", "moonraker", "Voron", f"127.0.0.1:{self.m.port}"))
        self.pages.connect_printer()
        self.w.go(self.page)
        self.wait(lambda: self.page.halted.isVisible())

    def test_files(self):
        from ui import dialogs
        self.connect()
        with mock.patch.object(dialogs, "ask", lambda *a, **k: "yes"):
            self.page.delete("dir/a b.gcode")
            self.wait(lambda: ("DELETE", "/server/files/gcodes/dir/a b.gcode") in self.m.calls)
            self.wait(lambda: self.pages.ready)
            self.page.start("dir/a b.gcode")
        self.wait(lambda: ("POST", "/printer/print/start") in self.m.calls)

    def test_other_printers_see_nothing(self):
        for kind in ("bambu", "prusalink", "octoprint", "duet"):
            s = self.printer(kind, kind, state="printing", file="a")
            self.pages.select(s.link.id)
            self.w.go(self.pages)
            self.assertFalse(self.pages.stop_btn.isVisible(), kind)
            self.w.go(self.page)
            self.assertTrue(self.page.none.isVisible() and not self.page.body.isVisible(), kind)


if __name__ == "__main__":
    unittest.main()
