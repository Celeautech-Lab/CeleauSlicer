"""Connections to the printers, against fake ones written from the documentation of each protocol."""
import json
import os
import re
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import fake_printers as fake
from test_project import Base

import bambu_file
import printers
import settings
from printers import net
from printers.bambu import merge


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.file = self.dir / "My part.gcode"
        self.file.write_bytes(os.urandom(300_000))

    def link(self, kind, port, **more):
        return printers.Link("1", kind, host=f"127.0.0.1:{port}", **more)

    def open(self, kind, port, **more):
        p = printers.make(self.link(kind, port, **more))
        self.addCleanup(p.close)
        return p


class Safety(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(net.address("printer.local", 7125), ("printer.local", 7125))
        self.assertEqual(net.address("http://10.0.0.5:81/x", 7125), ("10.0.0.5", 81))
        for bad in ("", "https://printer", "ftp://x"):
            with self.assertRaises(net.PrinterError):
                net.address(bad)
        for ip, good in (("10.0.0.4", True), ("100.64.0.1", True), ("::1", True), ("fe80::1%eth0", True), ("8.8.8.8", False), ("::ffff:8.8.8.8", False)):
            self.assertEqual(net.is_local(ip), good, ip)
        with self.assertRaisesRegex(net.PrinterError, "not on the local network"):
            net.resolve("8.8.8.8", 80)

    def test_every_type_is_complete(self):
        for kind in printers.KINDS:
            for method in ("status", "pause", "resume", "cancel", "upload", "start"):
                self.assertIsNot(getattr(kind.make, method), getattr(printers.Printer, method), (kind.id, method))

    def test_names(self):
        self.assertEqual(net.safe_name("Pièce n°1 & co.gcode"), "Pi_ce_n_1___co.gcode")
        self.assertEqual(net.safe_name("../../x"), "_.._x")


class Bambu(Case):
    def setUp(self):
        super().setUp()
        self.fake = fake.FakeBambu(self.dir) if fake.shutil.which("openssl") else self.skipTest("openssl not found")
        self.addCleanup(self.fake.close)

    def printer(self, key="12345678", **more):
        p = self.open("bambu", self.fake.mqtt.port, key=key, **more)
        p.ftps_port, p.camera_port = self.fake.ftp.port, self.fake.camera.port
        return p

    def test_state_and_trays(self):
        p = self.printer()
        s = p.status()
        self.assertEqual((s.state, s.nozzle, s.model, p.link.serial), ("standby", 25.0, "P1S", self.fake.serial))
        self.assertEqual([(t.key, t.name, t.type, t.color, t.left) for t in s.slots],
                         [("0", "AMS 1 · 1", "PLA", "#FF0000", 43), ("2", "AMS 1 · 3", "PETG", "#00FF00", None), ("254", "External spool", "TPU", "#0000FF", None)])
        self.assertEqual(set(p.link.pins), {str(self.fake.mqtt.port)})
        with self.assertRaisesRegex(printers.PrinterError, "access code"):
            self.printer("00000000").status()

    def test_another_certificate_is_refused(self):
        p = self.printer()
        p.status()
        bad = printers.make(self.link("bambu", self.fake.mqtt.port, key="12345678", pins={str(self.fake.mqtt.port): "0" * 64}))
        with self.assertRaisesRegex(printers.PrinterError, "certificate"):
            bad.status()
        self.assertFalse(any(t for t, _m in self.fake.mqtt.seen if "bad" in t))

    def test_send_and_print(self):
        p = self.printer()
        seen = []
        name = p.upload(self.file, lambda f: seen.append(f))
        self.assertEqual(self.fake.ftp.files[name], self.file.read_bytes())
        self.assertTrue(seen and seen[-1] <= 1)
        self.assertEqual(self.fake.ftp.orders[:6], ["USER", "PASS", "TYPE", "PBSZ", "PROT", "DELE"])
        p.start(name, {0: "2", 2: "0", 3: "254"})
        body = next(m["print"] for _t, m in self.fake.mqtt.seen if m.get("print", {}).get("command") == "project_file")
        self.assertEqual((body["param"], body["url"], body["md5"]), ("Metadata/plate_1.gcode", f"ftp:///{name}", ""))
        self.assertEqual((body["use_ams"], body["ams_mapping"]), (True, [2, -1, 0, -1]))
        self.assertEqual(body["ams_mapping2"], [{"ams_id": 0, "slot_id": 2}, {"ams_id": 255, "slot_id": 255}, {"ams_id": 0, "slot_id": 0}, {"ams_id": 254, "slot_id": 0}])
        self.assertEqual(p.status().state, "busy")
        p.pause()
        end = time.time() + 5                       # the printer answers when it wants
        while p.status().state != "paused" and time.time() < end:
            time.sleep(0.01)
        self.assertEqual(p.status().state, "paused")
        p.resume()
        p.cancel()
        self.assertEqual(self.fake.mqtt.errors + self.fake.ftp.errors, [])

    def test_one_spool_and_other_address(self):
        self.fake.refuse_url = "ftp:"
        p = self.printer()
        p.start("a.gcode.3mf")
        urls = [m["print"]["url"] for _t, m in self.fake.mqtt.seen if m.get("print", {}).get("command") == "project_file"]
        self.assertEqual(urls, ["ftp:///a.gcode.3mf", "ftp://a.gcode.3mf", "file:///sdcard/a.gcode.3mf"])
        body = self.fake.mqtt.seen[-1][1]["print"]
        self.assertEqual((body["use_ams"], body["ams_mapping"]), (False, [-1]))

    def test_locked_printer_says_what_to_do(self):
        self.fake.locked = True
        with self.assertRaisesRegex(printers.PrinterError, "Developer Mode"):
            self.printer().start("a.gcode.3mf")
        sent = [m for _t, m in self.fake.mqtt.seen if "print" in m]
        self.assertEqual(len(sent), 1)              # no second try behind the refusal

    def test_incomplete_file(self):
        self.fake.ftp.short = True
        with self.assertRaisesRegex(printers.PrinterError, "incomplete"):
            self.printer().upload(self.file)

    def test_camera(self):
        p = self.printer()
        p.status()
        self.assertEqual(p.picture(p.cameras()[0]), fake.PICTURE)
        self.assertEqual(p.picture(p.cameras()[0]), fake.PICTURE)

    def test_partial_reports(self):
        data = {"ams": {"ams": [{"id": "0", "tray": [{"id": "0", "tray_type": "PLA", "remain": 5}, {"id": "1", "tray_type": "ABS"}]}]}, "x": 1}
        merge(data, {"ams": {"ams": [{"id": "0", "tray": [{"id": "0", "remain": 4}, {"id": "1"}]}]}})
        self.assertEqual(data["ams"]["ams"][0]["tray"], [{"id": "0", "tray_type": "PLA", "remain": 4}, {"id": "1"}])
        self.assertEqual(data["x"], 1)


class Package(Base):
    def test_content(self):
        import hashlib
        from slicer import job
        p = self.project()
        p.arrange(p.plates[0])
        job.slice_plate(p, p.plates[0])
        path = self.dir / "a.gcode"
        path.write_text(p.plates[0].gcode, encoding="utf-8")
        out = bambu_file.write(self.dir / "a.gcode.3mf", path, {0: "GFA00"})
        with zipfile.ZipFile(out) as z:
            self.assertIsNone(z.testzip())
            g = z.read("Metadata/plate_1.gcode")
            self.assertEqual(z.read("Metadata/plate_1.gcode.md5").decode(), hashlib.md5(g).hexdigest().upper())
            info = z.read("Metadata/slice_info.config").decode()
            self.assertTrue(z.read("Metadata/plate_1.png").startswith(b"\x89PNG"))
        self.assertIn('tray_info_idx="GFA00" type="PLA"', info)
        self.assertRegex(g.decode(), r"; total layer number: [1-9]\d*\n")
        self.assertIn(p.plates[0].gcode, g.decode())
        self.assertNotIn("Bambu", g.decode())
        url = bambu_file.connect_url(Path("/tmp/é a.gcode.3mf"))
        self.assertRegex(url, r"^bambu-connect://import-file\?path=[^&]*%2F%C3%A9%20a\.gcode\.3mf&name=%C3%A9%20a&version=1\.0\.0$")


class Hosts(Case):
    def test_octoprint(self):
        state = {"flags": {"operational": True, "printing": True}, "text": "Printing"}

        def answer(method, path, _q, head, body):
            if head.get("X-Api-Key") != "k":
                return 403, {}, {"error": "no"}
            if path == "/api/printer":
                return 200, {}, {"state": state, "temperature": {"tool0": {"actual": 200.5, "target": 210}, "bed": {"actual": 60, "target": 60}}}
            if path == "/api/job" and method == "GET":
                return 200, {}, {"job": {"file": {"name": "a.gcode", "size": 1000}}, "progress": {"completion": 25.0, "filepos": 250, "printTime": 60, "printTimeLeft": 180}}
            if path == "/api/files/local":
                name = re.search(rb'filename="([^"]*)"', body)[1].decode()
                return 201, {}, {"files": {"local": {"name": name, "path": name}}, "done": True}
            return 204, {}, None
        web = fake.Web(answer)
        self.addCleanup(web.close)
        p = self.open("octoprint", web.port, key="k")
        s = p.status()
        self.assertEqual((s.state, s.position, s.size, s.progress, s.nozzle, s.bed_target), ("printing", 250, 1000, 0.25, 200.5, 60))
        p.start(p.upload(self.file))
        p.pause()
        p.resume()
        p.cancel()
        sent = [(m, u, json.loads(b)) for m, u, _h, b in web.seen if m == "POST" and "local" not in u.split("?")[0][-5:]]
        self.assertEqual(sent, [("POST", "/api/files/local/My%20part.gcode", {"command": "select", "print": True}), ("POST", "/api/job", {"command": "pause", "action": "pause"}),
                                ("POST", "/api/job", {"command": "pause", "action": "resume"}), ("POST", "/api/job", {"command": "cancel"})])
        with self.assertRaisesRegex(printers.PrinterError, "API key"):
            self.open("octoprint", web.port, key="bad").status()

    def test_prusalink(self):
        from hashlib import md5
        files = {}

        def answer(method, path, _q, head, body):
            text = head.get("Authorization", "")
            f = dict(re.findall(r'(\w+)="?([^",]+)"?', text))
            a, b = (md5(t.encode()).hexdigest() for t in ("maker:Printer API:pw", f"{method}:{f.get('uri')}"))
            if f.get("response") != md5(f"{a}:{f.get('nonce')}:{f.get('nc')}:{f.get('cnonce')}:auth:{b}".encode()).hexdigest() or f.get("nonce") != "n1":
                return 401, {"WWW-Authenticate": 'Digest realm="Printer API", nonce="n1", qop="auth"'}, {"title": "no"}
            if path == "/api/v1/status":
                return 200, {}, {"printer": {"state": "PRINTING", "temp_nozzle": 215.1, "target_nozzle": 215, "temp_bed": 60, "target_bed": 60}}
            if path == "/api/v1/job":
                return 200, {}, {"id": 42, "progress": 50, "time_printing": 100, "time_remaining": 90, "file": {"display_name": "a.gcode"}}
            if path == "/api/v1/storage":
                return 200, {}, {"storage_list": [{"path": "/local", "available": True, "read_only": True}, {"path": "/usb", "available": True}]}
            if method == "PUT" and path.startswith("/api/v1/files/usb/"):
                files[path] = body
                return 201, {}, {}
            return 204, {}, None
        web = fake.Web(answer)
        self.addCleanup(web.close)
        p = self.open("prusalink", web.port, key="pw")
        s = p.status()
        self.assertEqual((s.state, s.progress, s.remaining, s.file), ("printing", 0.5, 90, "a.gcode"))
        place = p.upload(self.file)
        self.assertEqual(files, {"/api/v1/files/usb/My_part.gcode": self.file.read_bytes()})
        p.start(place)
        p.pause()
        p.cancel()
        self.assertEqual([(m, u) for m, u, _h, _b in web.seen if m in ("POST", "DELETE")],
                         [("POST", "/api/v1/files/usb/My_part.gcode"), ("DELETE", "/api/v1/job/42")])
        self.assertIn(("PUT", "/api/v1/job/42/pause"), [(m, u) for m, u, _h, _b in web.seen])
        with self.assertRaisesRegex(printers.PrinterError, "password"):
            self.open("prusalink", web.port, key="bad").status()

    def duet(self, board):
        files, orders = {}, []

        def answer(method, path, q, head, body):
            if path == ("/machine/connect" if board else "/rr_connect"):
                return 200, {}, {"sessionKey": "s1"} if board else {"err": 0, "sessionKey": 7, "apiLevel": 1}
            if path in ("/rr_connect", "/machine/connect"):
                return 404, {}, b"nothing"
            if head.get("X-Session-Key") != ("s1" if board else "7"):
                return 401, {}, None
            model = {"state": {"status": "processing"}, "job": {"file": {"fileName": "0:/gcodes/a.gcode", "size": 400}, "filePosition": 100, "duration": 5, "timesLeft": {"file": 15}},
                     "heat": {"bedHeaters": [0], "heaters": [{"current": 60, "active": 60}, {"current": 210, "active": 215}]}}
            if path == "/machine/model":
                return 200, {}, model
            if path == "/rr_model":
                return 200, {}, {"key": q["key"][0], "result": model[q["key"][0]]}
            if path == "/rr_upload":
                files[q["name"][0]] = body
                return 200, {}, {"err": int(q["crc32"][0] != fake.crc(body))}
            if path.startswith("/machine/file/"):
                files[path[14:]] = body
                return 201, {}, None
            orders.append(body.decode() if board else q["gcode"][0])
            return 200, {}, {} if board else {"bufferSpace": 200}
        web = fake.Web(answer)
        self.addCleanup(web.close)
        p = self.open("duet", web.port)
        s = p.status()
        self.assertEqual((s.state, s.file, s.position, s.size, s.nozzle, s.bed, s.remaining), ("printing", "a.gcode", 100, 400, 210, 60, 15))
        p.start(p.upload(self.file))
        p.pause()
        self.assertEqual(files, {"0:/gcodes/My_part.gcode": self.file.read_bytes()})
        self.assertEqual(orders, ['M32 "0:/gcodes/My_part.gcode"', "M25"])

    def test_duet_alone(self):
        self.duet(False)

    def test_duet_with_a_computer(self):
        self.duet(True)

    def test_flashforge(self):
        def answer(_m, path, _q, head, body):
            data = json.loads(body) if path != "/uploadGcode" else {"serialNumber": head.get("serialNumber"), "checkCode": head.get("checkCode")}
            if (data["serialNumber"], data["checkCode"]) != ("SN1", "c1"):
                return 200, {}, {"code": 1, "message": "Access code is different"}
            return 200, {}, {"code": 0, "detail": {"status": "pause", "printProgress": 0.4, "printFileName": "a", "rightTemp": 210, "platTemp": 50, "printLayer": 4, "targetPrintLayer": 9}}
        web = fake.Web(answer)
        self.addCleanup(web.close)
        p = self.open("flashforge", web.port, key="c1", serial="SN1", options={"leveling": False})
        s = p.status()
        self.assertEqual((s.state, s.progress, s.layer, s.layers, s.remaining), ("paused", 0.4, 4, 9, None))
        p.start(p.upload(self.file))
        self.assertEqual(json.loads(web.seen[-1][3])["fileName"], "My_part.gcode")
        self.assertIn(self.file.read_bytes(), web.seen[-2][3])
        with self.assertRaisesRegex(printers.PrinterError, "Access code"):
            self.open("flashforge", web.port, key="bad", serial="SN1").status()


class Live(Case):
    def test_creality(self):
        files, state = {}, {"state": 0, "nozzleTemp": 25.5, "nozzleTemp2": 0, "bedTemp0": 24, "printProgress": 0, "printFileName": ""}

        def message(text):
            if text == "ok":
                return []
            body = json.loads(text)
            if body["method"] == "get":
                return [json.dumps({"retGcodeFileInfo": [{"path": "/mnt/UDISK/printer_data/gcodes/My_part.gcode"}]})] if "reqGcodeFile" in body["params"] else [json.dumps(state)]
            if "opGcodeFile" in body["params"]:
                state.update(state=1, printFileName=body["params"]["opGcodeFile"])
            for k, v in (("pause", {1: 5, 0: 1}), ("stop", {1: 4})):
                if k in body["params"]:
                    state["state"] = v[body["params"][k]]
            return [json.dumps(state)]
        ws = fake.Sockets(message, ['{"ModeCode":"heart_beat"}', json.dumps(state)])
        web = fake.Web(lambda _m, path, _q, _h, body: (200, {}, files.update({path: body}) or {}))
        self.addCleanup(ws.close)
        self.addCleanup(web.close)
        p = self.open("creality", ws.port)
        p.http_port = web.port
        self.assertEqual((p.status().state, p.status().nozzle), ("standby", 25.5))
        name = p.upload(self.file)
        self.assertIn(self.file.read_bytes(), files["/upload/My_part.gcode"])
        p.start(name)
        self.assertIn('"opGcodeFile":"printprt:/mnt/UDISK/printer_data/gcodes/My_part.gcode"', " ".join(ws.seen))
        p.pause()
        self.assertTrue(p._session(lambda: p._until(lambda: p.data["state"] == 5, 3)))
        self.assertEqual(p.status().state, "paused")
        self.assertIn("ok", ws.seen)
        self.assertEqual(ws.errors, [])

    def test_centauri(self):
        parts, info = [], {"Status": 0, "Progress": 0, "CurrentTicks": 0, "TotalTicks": 0}
        report = {"CurrentStatus": [0], "TempOfNozzle": 24, "PrintInfo": info}

        def message(text):
            m = json.loads(text)
            d = m["Data"]
            if d["Cmd"] == 128:
                assert set(d["Data"]) == {"Filename", "StartLayer", "Calibration_switch", "PrintPlatformType", "Tlp_Switch", "slot_map"}
                info.update(Status=13, Progress=10, CurrentTicks=60, TotalTicks=600)
            ack = {"Id": m["Id"], "Data": {"Cmd": d["Cmd"], "Data": {"Ack": 0}, "RequestID": d["RequestID"], "MainboardID": "B1"}, "Topic": "sdcp/response/B1"}
            return [json.dumps(ack), json.dumps({"Id": "", "Status": report, "MainboardID": "B1", "Topic": "sdcp/status/B1"})]

        def http(head, body):
            assert "POST /uploadFile/upload" in head
            at = int(re.search(rb'name="Offset"\r\n\r\n(\d+)', body)[1])
            raw = body.partition(b"octet-stream\r\n\r\n")[2].rpartition(b"\r\n--")[0]
            parts.append((at, raw))
            return {"code": "000000", "success": True}
        ws = fake.Sockets(message, on_http=http)
        self.addCleanup(ws.close)
        big = self.dir / "b.gcode"
        big.write_bytes(os.urandom(2_500_000))
        p = self.open("centauri", ws.port)
        self.assertEqual(p.status().state, "standby")
        name = p.upload(big)
        self.assertEqual(([a for a, _r in parts], b"".join(r for _a, r in parts)), ([0, 1 << 20, 2 << 20], big.read_bytes()))
        p.start(name)
        s = p.status()
        self.assertEqual((s.state, s.progress, s.remaining), ("printing", 0.1, 540))
        with self.assertRaisesRegex(printers.PrinterError, "busy"):
            p.start(name)
        self.assertEqual(ws.errors, [])

    def test_centauri2(self):
        got = {}

        def message(topic, m):
            base = "elegoo/S1"
            if topic == f"{base}/api_register":
                return [(f"{base}/{m['client_id']}/register_response", {"client_id": m["client_id"], "error": "ok"})]
            if m.get("type") == "PING":
                return []
            answer = topic.replace("api_request", "api_response")
            if m["method"] == 1002:
                r = {"machine_status": {"status": 2, "sub_status": 2075}, "print_status": {"progress": 30, "remaining_time_sec": 70, "filename": "a.gcode"},
                     "extruder": {"temperature": 210, "target": 210}, "heater_bed": {"temperature": 60, "target": 60}}
            elif m["method"] == 2005:
                r = {"canvas_info": {"canvas_list": [{"canvas_id": 0, "tray_list": [{"tray_id": 1, "status": 1, "filament_type": "PLA", "filament_color": "#FF0000"},
                                                                                    {"tray_id": 2, "status": 0}]}]}}
            else:
                got[m["method"]] = m["params"]
                r = {"error_code": 0}
            return [(answer, {"id": m["id"], "result": r})]
        pieces = []

        def upload(_m, _p, _q, head, body):
            pieces.append((head["Content-Range"], body))
            return 200, {}, {"error_code": 0 if head["X-Token"] == "code" else 1000}
        broker, web = fake.Broker("elegoo", "code", message), fake.Web(upload)
        self.addCleanup(broker.close)
        self.addCleanup(web.close)
        p = self.open("centauri2", broker.port, key="code", serial="S1")
        p.http_port = web.port
        s = p.status()
        self.assertEqual((s.state, s.progress, s.remaining, s.nozzle), ("printing", 0.3, 70, 210))
        self.assertEqual([(t.key, t.type, t.color) for t in s.slots], [("0:1", "PLA", "#FF0000")])
        p.start(p.upload(self.file), {0: "0:1"})
        self.assertEqual(pieces, [("bytes 0-299999/300000", self.file.read_bytes())])
        self.assertEqual(got[1020]["config"]["slot_map"], [{"t": 0, "canvas_id": 0, "tray_id": 1}])
        p.pause()
        self.assertIn(1021, got)
        self.assertFalse(p.CAN_RESUME)

    def test_wrong_service(self):
        web = fake.Web(lambda *_a: (200, {}, {"hello": 1}))
        self.addCleanup(web.close)
        for kind in ("moonraker", "octoprint", "prusalink", "duet", "creality", "centauri", "flashforge"):
            p = printers.make(self.link(kind, web.port, key="k", serial="s"))
            p.timeout = 1.0
            with self.assertRaises(printers.PrinterError, msg=kind):
                p.status()
            p.close()


class Page(Base):
    def test_two_bambu_printers(self):
        """A series sent to two printers from the page, with the tray of each one."""
        import time
        from unittest import mock
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6.QtWidgets import QApplication  # noqa: F401
        except ImportError:
            self.skipTest("PySide6 not installed")
        if not fake.shutil.which("openssl"):
            self.skipTest("openssl not found")
        from slicer import job, profiles
        profiles.save("printer", "P", profiles.printer("klipper", "direct"))
        from gui import create_app
        from ui import dialogs
        app, w = create_app(["test"])
        self.addCleanup(w.close)
        w.show()
        page = w.printer_page
        w.go(page)
        one, two = fake.FakeBambu(self.dir), fake.FakeBambu(self.dir, serial="03900A000000001")
        two.data["ams"]["ams"][0]["tray"][0]["tray_type"] = "ABS"
        two.data["vt_tray"]["tray_type"] = "PLA"
        self.addCleanup(one.close)
        self.addCleanup(two.close)
        p = self.project()
        p.config["printer"]["printer_model"] = "Bambu Lab P1S"
        p.arrange(p.plates[0])
        job.slice_plate(p, p.plates[0])
        path = self.dir / "part.gcode"
        path.write_text(p.plates[0].gcode, encoding="utf-8")

        def until(test):
            end = time.time() + 30
            while not test() and time.time() < end:
                app.processEvents()
            self.assertTrue(test())
        for k, f in enumerate((one, two)):
            page.set_link(printers.Link(str(k), "bambu", f"Printer {k}", f"127.0.0.1:{f.mqtt.port}", "12345678"))
            page.connect_printer()
            until(lambda: page.ready)
            page.now.driver.ftps_port, page.now.driver.camera_port = f.ftp.port, f.camera.port
        self.assertEqual(settings.load_printers()[0][0]["serial"], one.serial)      # learnt and kept
        self.assertEqual(set(settings.load_printers()[0][0]["pins"]), {str(one.mqtt.port)})
        page.set_file(path)
        until(lambda: len(page.routes) == 1)
        self.assertEqual(page._routes(), {0: "254"})                # the PLA is on its external spool
        shown = []
        with mock.patch.object(dialogs, "error", lambda _p, _t, text: shown.append(text)):
            page.send(True)                                         # made for a P1S, sent to an A1
        self.assertIn("P1S", shown[0])
        self.assertEqual(two.ftp.files, {})
        page.select("0")
        until(lambda: page._routes() == {0: "0"})
        with mock.patch.object(dialogs, "ask", return_value="start"):
            page.send(True)
        until(lambda: page.now.sending is None and one.data["gcode_state"] == "PREPARE")
        self.assertEqual(list(one.ftp.files), ["part.gcode.3mf"])
        sent = next(m["print"] for _t, m in one.mqtt.seen if m.get("print", {}).get("command") == "project_file")
        self.assertEqual(sent["ams_mapping"], [0])
        until(lambda: page.now.state is not None and page.now.state.state == "busy")
        self.assertFalse(page.print_btn.isEnabled())

        def several(dlg):
            from ui.widgets import Switch
            boxes = dlg.findChildren(Switch)
            self.assertEqual([b.isEnabled() for b in boxes], [False, False])        # one is busy, the other is another model
            dlg.result_key = "cancel"
        with mock.patch.object(dialogs.Dialog, "exec", several):
            page.send_several()
        page.close_all()
        self.assertEqual(one.mqtt.errors + one.ftp.errors + two.mqtt.errors, [])
        w.ws._saved = w.ws._state()[0]


class Saved(Base):
    def test_connections(self):
        settings._write({"printer": {"host": "printer.local", "api_key": "k-123456"}})
        found, current = settings.load_printers()
        self.assertEqual((found[0]["kind"], found[0]["host"], found[0]["key"], current), ("moonraker", "printer.local", "k-123456", "1"))
        found.append({**found[0], "id": "2", "kind": "bambu", "pins": {"8883": "ab"}, "options": {"leveling": False}})
        settings.save_printers(found, "2")
        self.assertEqual(settings.load_printers(), (found, "2"))


if __name__ == "__main__":
    unittest.main()
