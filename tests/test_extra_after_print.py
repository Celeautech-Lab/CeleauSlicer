"""When a print is over."""
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import fake_printers as fake
from extra_window import WindowCase, extras

import printers
from printers import State

ap = extras.ALL["after_print"]


@unittest.skipUnless(fake.shutil.which("openssl"), "openssl not found")
class Light(unittest.TestCase):
    def test_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            machine = fake.FakeBambu(Path(tmp))
            self.addCleanup(machine.close)
            seen, answer = [], machine.answer

            def spy(topic, message):
                if "system" in message:
                    seen.append((topic, message["system"]))
                    return []
                return answer(topic, message)
            machine.mqtt.on_message = spy
            p = printers.make(printers.Link("1", "bambu", host=f"127.0.0.1:{machine.mqtt.port}", key="12345678"))
            self.addCleanup(p.close)
            p.status()
            ap.light_off(p)
            end = time.time() + 5
            while not seen and time.time() < end:
                time.sleep(0.01)
            self.assertEqual(seen, [(f"device/{machine.serial}/request", {"command": "ledctrl", "led_node": "chamber_light", "led_mode": "off", "led_on_time": 500,
                                                                         "led_off_time": 500, "loop_times": 0, "interval_time": 0, "sequence_id": "0"})])


class Page(WindowCase):
    KEEP = {"after_print": {"message": True, "light": True, "command": "RELAY_OFF"}}

    def test_only_after_a_complete_print(self):
        calls = []

        def run(work, then):
            try:
                then(work(None), None)
            except Exception as exc:  # noqa: BLE001
                then(None, exc)
        driver = SimpleNamespace(call=lambda *a: calls.append(a))
        s = SimpleNamespace(link=SimpleNamespace(name="K", kind="moonraker", id="k"), driver=driver, run=run)
        self.w.printer_page.stopped.emit(s, State(state="cancelled"))
        self.assertEqual(calls, [])
        self.assertIn("K: print stopped before its end", self.messages)
        self.w.printer_page.stopped.emit(s, State(state="complete"))
        self.assertEqual(calls, [("POST", "/printer/gcode/script", {"script": "RELAY_OFF"})])

        def broken():
            raise printers.PrinterError("no answer")
        lamp = SimpleNamespace(_session=lambda work: work(), _send=lambda _m: broken())
        self.w.printer_page.stopped.emit(SimpleNamespace(link=SimpleNamespace(name="P", kind="bambu", id="p"), driver=lamp, run=run), State(state="complete"))
        self.assertIn("P: light not done, no answer", self.messages)


if __name__ == "__main__":
    unittest.main()
