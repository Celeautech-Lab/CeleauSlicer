"""Part numbers, parts to print again, pauses, costs, ejection, quantities, printer."""
import contextlib
import json
import re
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
from test_project import Base

import costs
import gcode_meta
import jobs
import marking
import planning
import sequencer
import settings
import shapes
from plan import ExecutionPlan, PlanItem
from printers import Cancelled, Link, PrinterError
from printers.moonraker import Moonraker
from slicer import eject, fill, job, profiles, schema
from slicer.project import Item, Plate, Project


PICTURE = b"\xff\xd8picture\xff\xd9"


class FakePrinter(BaseHTTPRequestHandler):
    """The few answers of Moonraker used by the client."""
    key = "secret"

    def _send(self, code, data):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        self.server.calls.append((self.path, dict(self.headers), b""))
        if self.path == "/server/webcams/list":
            self._send(200, {"result": {"webcams": self.server.webcams}})
        elif self.path in ("/webcam/?action=snapshot", "/webcam/?action=stream"):
            stream = "stream" in self.path
            raw = PICTURE
            if stream:
                raw = b"--b\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%s\r\n--b\r\n" % (len(raw), raw)
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace;boundary=b" if stream else "image/jpeg")
            self.end_headers()
            self.wfile.write(raw)
        else:
            self._send(404, {})

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.calls.append((self.path, dict(self.headers), body))
        if self.headers.get("X-Api-Key") != self.key:
            self._send(401, {"error": {"code": 401, "message": "Unauthorized"}})
        elif self.path == "/printer/objects/query":
            self._send(200, {"result": {"eventtime": 1.0, "status": self.server.status}})
        elif self.path == "/server/files/upload":
            self._send(201, {"item": {"path": re.search(rb'filename="([^"]*)"', body)[1].decode(), "root": "gcodes"}, "action": "create_file"})
        elif self.path.startswith("/printer/print/start?filename=missing"):
            self._send(400, {"error": {"code": 400, "message": "File not found"}})
        else:
            self._send(200, {"result": "ok"})

    def log_message(self, *_a):
        pass


@contextlib.contextmanager
def fake_printer(status=None):
    server = HTTPServer(("127.0.0.1", 0), FakePrinter)
    server.handle_error = lambda *_a: None      # a cancelled upload closes the connection
    server.webcams = []
    server.calls, server.status = [], status or {"print_stats": {"state": "standby", "filename": ""}}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def moonraker(port, key="secret"):
    return Moonraker(Link("1", "moonraker", host=f"127.0.0.1:{port}", key=key))


class Cameras(unittest.TestCase):
    def test_pictures(self):
        with fake_printer() as server:
            port = server.server_address[1]
            server.webcams = [{"name": "off", "enabled": False}, {"name": "a", "enabled": True, "snapshot_url": "/webcam/?action=snapshot"}]
            printer = moonraker(port)
            cameras = printer.cameras()
            self.assertEqual([c["name"] for c in cameras], ["a"])
            full = {"snapshot_url": f"http://localhost:{port}/webcam/?action=snapshot"}
            for camera in (cameras[0], full, {"service": "mjpegstreamer", "stream_url": f"http://127.0.0.1:{port}/webcam/?action=stream"}):
                self.assertEqual(printer.picture(camera), PICTURE)
            for path, headers, _b in server.calls:
                self.assertEqual("X-Api-Key" in headers, path.startswith("/server/"))      # never given to a camera
            for bad in ({}, {"service": "webrtc-go2rtc", "stream_url": "/x"}, {"snapshot_url": "https://localhost/x"},
                        {"snapshot_url": "http://8.8.8.8/x.jpg"}, {"snapshot_url": f"http://localhost:{port}/nothing"},
                        {"snapshot_url": f"http://localhost:{port}/server/webcams/list"}):
                with self.assertRaises(PrinterError, msg=bad):
                    printer.picture(bad)


class SafeEnd(Base):
    def test_first_default_transition_is_retired(self):
        old = settings._FIRST_TRANSITION
        settings.save_presets([("Default", old + "\n"), ("Mine", "PAUSE\n" + old)], "Default")
        presets = dict(settings.load_presets()[0])
        self.assertEqual(presets["Default"], settings.DEFAULT_TRANSITION)
        self.assertIn("convoyeur", presets["Mine"])         # what the user wrote is kept
        self.assertTrue(eject.homes_z(old))
        for safe in ("G28 X Y", "; G28", settings.DEFAULT_TRANSITION):
            self.assertFalse(eject.homes_z(safe))

    def test_one_part_stays_on_the_bed(self):
        path = self.dir / "one.gcode"
        path.write_text("G28\n; BODYSTART\nG1 X1\n; BODYEND\nM84\n")
        text = sequencer.compose(ExecutionPlan("normal", 1, [PlanItem(path, 1)]), settings.DEFAULT_TRANSITION)
        self.assertNotIn("<SET_", text)
        self.assertIn("; one part: no transition\n; BODYEND", text)
        self.assertIn("EJECT", sequencer.compose(ExecutionPlan("normal", 1, [PlanItem(path, 1)]), "EJECT"))


class Materials(unittest.TestCase):
    def test_library(self):
        for name in profiles.names("filament"):
            values = profiles.get("filament", name)
            self.assertEqual(profiles.clean("filament", values), values, name)
            self.assertLessEqual(values["fan_min"], values["fan_max"])
        self.assertLessEqual(set(profiles.NEEDS), {v.get("filament_type") for v in profiles.BUILTIN["filament"].values()})


class Numbers(Base):
    def test_parse_and_show(self):
        self.assertEqual(sequencer.parse_parts("", 3), [1, 2, 3])
        self.assertEqual(sequencer.parse_parts("37-", 40), [37, 38, 39, 40])
        self.assertEqual(sequencer.parse_parts("12, 3; 5–6", 40), [3, 5, 6, 12])
        self.assertEqual(sequencer.show_parts([1, 2, 3, 7, 9, 10]), "1-3, 7, 9-10")
        for bad in ("0", "41", "5-3", "a", "1,,2", "-4"):
            with self.assertRaises(ValueError, msg=bad):
                sequencer.parse_parts(bad, 40)

    def numbered(self, copies=2):
        p = Project()
        p.config["process"]["part_numbers"] = True
        p.plates = [Plate("Plaque", [Item("Plaque", p.add_mesh(shapes.box(40, 20, 3)), copies=[[0, 0]] * copies)], count=2)]
        p.arrange(p.plates[0])
        job.slice_plate(p, p.plates[0])
        path = self.dir / "Plaque.gcode"
        path.write_text(p.plates[0].gcode)
        return p, path

    def test_every_piece_has_its_own_number(self):
        p, path = self.numbered()
        self.assertEqual(gcode_meta.analyze(path).pieces, 2)
        plan = ExecutionPlan("normal", 1, [PlanItem(path, 3)])
        text = sequencer.compose(plan, "G92 E0", sequencer.ComposeOptions())
        label = marking.parse(path.read_text().splitlines())
        self.assertEqual(label["digits"], 4)
        blocks = ["\n".join(marking.gcode(label, n)) for n in (1, 3, 5)]
        self.assertEqual(len(set(blocks)), 3)
        for b in blocks:
            self.assertEqual(text.count(b), 1)
        # Printed again alone, a part keeps its number.
        again = sequencer.compose(plan, "G92 E0", sequencer.ComposeOptions(parts=[2]))
        self.assertIn(blocks[1], again)
        self.assertNotIn(blocks[0], again)

    def test_number_stays_on_the_part_and_above_it(self):
        p, path = self.numbered()
        label = marking.parse(path.read_text().splitlines())
        boxes = [(x - 20, x + 20, y - 10, y + 10) for x, y in p.plates[0].items[0].copies]
        z = e = 0.0
        for line in marking.gcode(label, 1888):
            if line.startswith(("G0", "G1")):
                v = {k: float(n) for k, n in re.findall(r"([XYZE])(-?[\d.]+)", line)}
                z, e = v.get("Z", z), e + v.get("E", 0)
                self.assertGreater(z, 3.0)
                if "X" in v and "E" in v:
                    self.assertTrue(any(a < v["X"] < b and c < v["Y"] < d for a, b, c, d in boxes))
        self.assertGreater(e, 1)            # material is laid, retractions balance out

    def test_no_flat_place_is_refused(self):
        p = Project()
        p.config["process"]["part_numbers"] = True
        p.plates = [Plate("Ball", [Item("Ball", p.add_mesh(shapes.sphere(10)), copies=[[100, 100]])])]
        with self.assertRaisesRegex(Exception, "no flat place"):
            job.slice_plate(p, p.plates[0])

    def test_place_avoids_a_hole(self):
        p = Project()
        item = Item("Ring", p.add_mesh(shapes.tube(30, 12, 5)), copies=[[100, 100]])
        x, y, digits = p.label_place(item, 5)
        self.assertGreater(np.hypot(x, y), 12)
        self.assertGreaterEqual(digits, 1)


class Again(Base):
    def series(self):
        p = self.project()
        paths = []
        for plate in p.plates:
            job.slice_plate(p, plate)
            paths.append(self.dir / f"{plate.name}.gcode")
            paths[-1].write_text(plate.gcode)
        return ExecutionPlan("normal", 4, [PlanItem(q, n.count) for q, n in zip(paths, p.plates)])

    def test_selected_parts_pauses_and_places(self):
        plan = self.series()                                    # 5 parts per cycle, 20 in all
        options = sequencer.ComposeOptions(parts=[3, 4, 9, 10, 11], pause_every=5)
        ends = []
        out = sequencer.write_series([self.dir / "a.gcode", self.dir / "b.gcode"], [(1, 9), (10, 20)], plan, "; T {PART_INDEX}", options, ends=ends)
        texts = [q.read_bytes() for q in out]
        self.assertEqual([re.findall(rb"^; T (\d+)", t, re.M) for t in texts], [[b"3", b"4", b"9"], [b"10", b"11"]])
        self.assertEqual([len(e) for e in ends], [3, 2])
        for t, e in zip(texts, ends):                           # each place falls right after a transition
            for place in e:
                self.assertRegex(t[:place], rb"(; T \d+|PAUSE)\n$")
        self.assertEqual(texts[1].count(b"; quality check after part 10\nPAUSE\n"), 1)       # after part 10, not after the last one
        record = jobs.Job("a.gcode", len(texts[0]), "S", 20, [3, 4, 9], ends[0])
        jobs.add([record])
        self.assertEqual(jobs.find("sub/a.gcode", len(texts[0])).left(ends[0][0] + 5), [4, 9])
        self.assertIsNone(jobs.find("a.gcode", 12))
        self.assertEqual(record.done(0), 0)

    def test_schedule_of_selected_parts(self):
        meta = gcode_meta.FileMeta(self.dir / "x.gcode", time_s=10.0, filament_g=1.0)
        s = planning.build([(meta, 1)] * 6, 5.0, None, numbers=[2, 5])
        self.assertEqual(([x.number for x in s.slots], s.total_s), ([2, 5], 30.0))

    def test_pause_every_is_saved(self):
        p = self.project()
        p.pause_every = 7
        p.save(self.dir / "s.celeau")
        self.assertEqual(Project.load(self.dir / "s.celeau").pause_every, 7)


class Money(unittest.TestCase):
    def test_every_line(self):
        v = {"filament_price_per_kg": 20, "machine_rate_per_h": 1, "machine_power_w": 100, "electricity_price": 0.25,
             "labor_rate_per_h": 30, "labor_setup_min": 10, "labor_piece_min": 1, "failure_pct": 10, "margin_pct": 50}
        c = costs.compute(20, 36000, 1000, v)
        self.assertEqual(dict(c.lines)["Material"], 20)
        self.assertEqual(dict(c.lines)["Machine"], 10)
        self.assertAlmostEqual(dict(c.lines)["Electricity"], 0.25)
        self.assertAlmostEqual(dict(c.lines)["Labour"], 15)
        self.assertAlmostEqual(dict(c.lines)["Failures"], 30.25 / 9)
        self.assertAlmostEqual(c.price, 2 * c.per_piece)

    def test_unknown_values_are_listed_not_guessed(self):
        c = costs.compute(2, None, 100, {"filament_price_per_kg": 20, "machine_rate_per_h": 1})
        self.assertEqual((c.lines, c.price), ([("Material", 2.0)], None))
        self.assertEqual(c.missing, ["Machine", "Electricity", "Labour"])


class Ejection(Base):
    def test_risks(self):
        p = Project()
        p.config["printer"] = {**p.config["printer"], "eject_enable": True, "eject_slenderness": 3.0, "eject_max_contact": 5.0}
        tower = Item("Tower", p.add_mesh(shapes.box(5, 20, 40)), copies=[[50, 50]])
        slab = Item("Slab", p.add_mesh(shapes.box(30, 30, 3)), copies=[[120, 50]], overrides={"brim_width": 4.0})
        area, width = eject.footprint(p, tower)
        self.assertAlmostEqual(area, 100, 3)
        self.assertAlmostEqual(width, 5, 3)
        text = "\n".join(eject.risks(p, Plate("A", [tower, slab])))
        for words in ("Tower: 8.0 times higher", "Slab: the brim", "10.0 cm² in contact"):
            self.assertIn(words, text)
        self.assertNotIn("Slab: 0", text)
        p.config["printer"]["eject_enable"] = False
        self.assertEqual(eject.risks(p, Plate("A", [tower, slab])), [])

    def test_macro_is_complete_and_bounded(self):
        printer = schema.defaults(schema.PRINTER)
        text = eject.macro({**printer, "belt_stepper": "tapis", "belt_steps": 2})
        body = text[text.index("[gcode_macro"):]
        self.assertNotIn("<SET_", body)
        self.assertEqual(body.count("{%"), body.count("%}"))
        for words in ("STEPPER=tapis MOVE=400 SPEED=20 STOP_ON_ENDSTOP=probe", "axis_maximum.z", "MAXIMUM={release}", "range(2)"):
            self.assertIn(words, body)
        self.assertLess(body.index("G1 Z{z}"), body.index("MANUAL_STEPPER"))        # clear of the part first
        self.assertLess(body.index("TEMPERATURE_WAIT"), body.index("MANUAL_STEPPER"))
        self.assertLess(body.index("MANUAL_STEPPER"), body.index("G28 Z"))
        self.assertEqual(eject.problems(printer), [])
        self.assertTrue(eject.problems({**printer, "belt_stepper": "x y"}))

    def test_ejection_settings_do_not_ask_to_slice_again(self):
        p = self.project()
        before = p.slice_key(p.plates[0])
        p.config["printer"]["belt_speed"] = 33.0
        self.assertEqual(p.slice_key(p.plates[0]), before)


class Quantity(Base):
    def test_long_transitions_favour_full_plates(self):
        p = Project()
        p.plates = [Plate("Cube", [Item("Cube", p.add_mesh(shapes.box(20, 20, 2)), copies=[[100, 100]])])]
        slow = fill.choices(p, p.plates[0], 12, 600, 0)
        self.assertEqual((slow[0].copies, slow[0].plates), (12, 1))
        self.assertTrue(all(c.pieces >= 12 for c in slow))
        one = next(c for c in slow if c.copies == 1)
        self.assertAlmostEqual(one.total_s, 12 * (one.plate_s + 600), 3)
        self.assertEqual(len(p.plates[0].items[0].copies), 1)   # the series itself is untouched
        with self.assertRaises(fill.Cancelled):
            fill.choices(p, p.plates[0], 12, 0, 0, lambda _f: True)


class Network(Base):
    def test_addresses(self):
        for text, expected in (("printer.local", ("printer.local", 7125)), ("http://printer:80/", ("printer", 80))):
            p = Moonraker(Link("1", "moonraker", host=text))
            self.assertEqual((p.host, p.port), expected)
        for bad in ("", "https://x", "a:b:c", "http://"):
            with self.assertRaises(PrinterError, msg=bad):
                Moonraker(Link("1", "moonraker", host=bad))

    def test_public_address_is_refused(self):
        with self.assertRaisesRegex(PrinterError, "not on the local network"):
            Moonraker(Link("1", "moonraker", host="8.8.8.8")).status()

    def test_talks_to_the_printer(self):
        with fake_printer({"print_stats": {"state": "printing"}}) as server:
            printer = moonraker(server.server_port)
            self.assertEqual(printer.status().state, "printing")
            data = bytes(range(256)) * 3000
            (self.dir / "Série 1.gcode").write_bytes(data)
            seen = []
            name = printer.upload(self.dir / "Série 1.gcode", lambda f: seen.append(f))
            self.assertEqual((name, seen[-1]), ("Série 1.gcode", 1.0))
            self.assertIn(data, server.calls[-1][2])
            self.assertNotIn(b'name="print"', server.calls[-1][2])      # sending never starts a print
            printer.start(name)
            self.assertEqual(server.calls[-1][0], "/printer/print/start?filename=S%C3%A9rie%201.gcode")
            with self.assertRaisesRegex(PrinterError, "File not found"):
                printer.start("missing.gcode")
            with self.assertRaises(Cancelled):
                printer.upload(self.dir / "Série 1.gcode", lambda f: True)
            with self.assertRaisesRegex(PrinterError, "API key"):
                moonraker(server.server_port, "wrong").status()
        with self.assertRaisesRegex(PrinterError, "No answer"):
            printer.status()

    def test_address_and_key_never_reach_the_series_file(self):
        settings.save_printers([{**dict.fromkeys(settings.LINK_FIELDS, ""), "id": "1", "kind": "moonraker", "host": "printer.local", "key": "k-123456"}], "1")
        self.assertEqual(settings.load_printers()[0][0]["key"], "k-123456")
        p = self.project()
        p.save(self.dir / "s.celeau")
        import zipfile
        with zipfile.ZipFile(self.dir / "s.celeau") as z:
            raw = b"".join(z.read(n) for n in z.namelist())
        self.assertNotIn(b"k-123456", raw)
        self.assertNotIn(b"printer.local", raw)


if __name__ == "__main__":
    unittest.main()
