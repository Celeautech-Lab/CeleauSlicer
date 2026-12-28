"""Printers driven through a WebSocket or their own MQTT broker: Creality, Elegoo Centauri Carbon."""

from __future__ import annotations

import hashlib
import json
import random
import socket
import time
import uuid
from pathlib import Path
from urllib.parse import quote

from printers import net
from printers.base import Link, Printer, Slot, State, color, number, whole
from printers.net import Cancelled, PrinterError


class _Live(Printer):
    """A session that stays open between two readings of the state."""

    def __init__(self, link: Link, timeout: float = 6.0):
        super().__init__(link, timeout)
        self.link_io = None
        self.data: dict = {}
        self._heard = 0.0

    def _open(self):
        raise NotImplementedError

    def _message(self, message: dict) -> None:
        raise NotImplementedError

    def _receive(self, wait: float) -> dict | None:
        text = self.link_io.receive(wait)
        return None if text is None else net.read_json(text.encode()) or {}

    def _listen(self, wait: float) -> None:
        while (message := self._receive(wait)) is not None:
            self._heard, wait = time.monotonic(), 0.0
            if isinstance(message, dict):
                self._message(message)

    def _session(self, work):
        with self.lock:
            try:
                if self.link_io is None:
                    self.data = {}
                    self.link_io = self._open()
                    self._heard = time.monotonic()
                return work()
            except PrinterError:
                self._drop()
                raise

    def _drop(self) -> None:
        if self.link_io is not None:
            self.link_io.close()
        self.link_io = None

    def close(self) -> None:
        with self.lock:
            self._drop()

    def _until(self, test, wait: float) -> bool:
        end = time.monotonic() + wait
        while not test():
            if time.monotonic() >= end:
                return False
            self._listen(min(0.5, max(0.05, end - time.monotonic())))
        return True


class Creality(_Live):
    """K1, K2, Hi, Ender-3 V3 and KE with the firmware of the maker (no root access). Port 9999."""
    PORT = 9999
    http_port = 80
    STATES = {0: "standby", 1: "printing", 2: "complete", 3: "error", 4: "cancelled", 5: "paused", 6: "paused", 7: "busy", 8: "printing"}

    def _open(self):
        return net.WebSocket(self.host, self.port, "/", self.timeout)

    def _message(self, message: dict) -> None:
        if message.get("ModeCode") == "heart_beat":
            self.link_io.send("ok")
            return
        inner = message.get("params") if isinstance(message.get("params"), dict) else message
        self.data.update(inner)

    def _send(self, method: str, **params) -> None:
        self.link_io.send(json.dumps({"method": method, "params": params}, separators=(",", ":")))

    def status(self) -> State:
        def work():
            if time.monotonic() - self._heard > 8 or not self.data:
                self._send("get", ReqPrinterPara=1)
            self._listen(0.0)
            if not self._until(lambda: "state" in self.data or "nozzleTemp" in self.data, self.timeout):
                raise PrinterError("This address does not answer like a Creality printer")
            d = self.data
            state = self.STATES.get(whole(d.get("state")) or 0, "busy")
            fault = d.get("err") if isinstance(d.get("err"), dict) else {}
            done = number(d.get("printProgress", d.get("dProgress")))
            return State(state, str(d.get("printFileName") or "").rsplit("/", 1)[-1], f"The printer reports the error {fault.get('key')}" if fault.get("errcode") else "",
                         None if done is None else done / 100, None, None, number(d.get("printJobTime")), number(d.get("printLeftTime")),
                         whole(d.get("layer")), whole(d.get("TotalLayer")) or None, number(d.get("nozzleTemp")),
                         number(d.get("targetNozzleTemp", d.get("nozzleTemp2"))), number(d.get("bedTemp0", d.get("bedTemp"))),
                         number(d.get("targetBedTemp0", d.get("bedTemp2"))), model=str(d.get("model") or ""))
        return self._session(work)

    def pause(self) -> None:
        self._session(lambda: self._send("set", pause=1))

    def resume(self) -> None:
        self._session(lambda: self._send("set", pause=0))

    def cancel(self) -> None:
        self._session(lambda: self._send("set", stop=1))

    def upload(self, path: Path, progress=None) -> str:
        name = net.safe_name(Path(path).name)
        web = net.Http(self.host, self.http_port, self.timeout)
        status, _h, raw = web.form(f"/upload/{quote(name)}", path, "file", {}, progress=progress, name=name)
        if status >= 400:
            raise PrinterError(f"The printer answered with the error {status}")
        return name

    def start(self, name: str, slots=None) -> None:
        def work():
            self._send("get", reqGcodeFile=1)
            self._until(lambda: f"/{name}" in json.dumps(self.data), 2.0)
            # The folder depends on the model: read it in the list of files when the printer gives it.
            text = json.dumps(self.data)
            at = text.find(f"/{name}")
            begin = max(text.rfind('"', 0, at), text.rfind(":", 0, at), text.rfind(";", 0, at)) + 1 if at > 0 else 0
            place = text[begin:at + len(name) + 1] if at > 0 and text[begin:begin + 1] == "/" else f"/usr/data/printer_data/gcodes/{name}"
            self.data.pop("state", None)
            self._send("set", opGcodeFile=f"printprt:{place}", enableSelfTest=int(bool(self.link.options.get("leveling"))))

            def begun():
                return self.STATES.get(whole(self.data.get("state"))) in ("printing", "busy")
            if not self._until(begun, 40):
                raise PrinterError("The file is on the printer but the print did not start: start it on its screen")
        self._session(work)

    def cameras(self) -> list[dict]:
        return [{"name": "Creality", "url": f"http://{self.host}:8080/?action=snapshot"}]

    def picture(self, camera: dict) -> bytes:
        return net.picture(camera["url"], self.host, (8080,), self.timeout)


class Centauri(_Live):
    """Elegoo Centauri Carbon (first model): SDCP on port 3030.

    An unknown or incomplete order can crash the firmware in the middle of a print: only the
    documented orders are sent, always complete, and a start only when the machine is idle."""
    PORT = 3030
    JOB = {0: "standby", 5: "paused", 6: "paused", 7: "busy", 8: "cancelled", 9: "complete", 12: "printing", 13: "printing", 14: "error"}
    ACK = {1: "busy", 2: "file not found", 3: "damaged file", 4: "the file cannot be read", 5: "wrong format", 6: "file made for another machine"}

    def _open(self):
        self.board = self.link.options.get("board") or ""
        self.replies: dict = {}
        io = net.WebSocket(self.host, self.port, "/websocket", self.timeout)
        self.link_io = io
        self._send(0)
        return io

    def _message(self, message: dict) -> None:
        self.board = message.get("MainboardID") or (message.get("Data") or {}).get("MainboardID") or self.board
        if isinstance(message.get("Status"), dict):
            self.data = message["Status"]
        inner = message.get("Data")
        if isinstance(inner, dict) and "RequestID" in inner:
            self.replies[inner["RequestID"]] = inner.get("Data") or {}
            if isinstance((inner.get("Data") or {}).get("Status"), dict):
                self.data = inner["Data"]["Status"]

    def _send(self, order: int, data: dict | None = None) -> str:
        ident = uuid.uuid4().hex
        self.link_io.send(json.dumps({"Id": uuid.uuid4().hex, "Data": {"Cmd": order, "Data": data or {}, "RequestID": ident, "MainboardID": self.board,
                                                                       "TimeStamp": int(time.time() * 1000), "From": 1}, "Topic": f"sdcp/request/{self.board}"}))
        return ident

    def status(self) -> State:
        def work():
            if time.monotonic() - self._heard > 5:
                self._send(0)
            self._listen(0.0)
            if not self._until(lambda: bool(self.data), self.timeout):
                raise PrinterError("This address does not answer like an Elegoo Centauri Carbon")
            d = self.data
            job = d.get("PrintInfo") or {}
            now = d.get("CurrentStatus")
            now = now[0] if isinstance(now, list) and now else now
            state = self.JOB.get(whole(job.get("Status")) or 0, "busy")
            if state == "standby" and now not in (0, None):
                state = "busy"
            ticks, total = number(job.get("CurrentTicks")), number(job.get("TotalTicks"))
            done = number(job.get("Progress"))
            return State(state, str(job.get("Filename") or "").rsplit("/", 1)[-1], f"The printer reports the error {job.get('ErrorNumber')}" if job.get("ErrorNumber") else "",
                         None if done is None else done / 100, None, None, ticks, max(0.0, total - ticks) if total and ticks is not None else None,
                         whole(job.get("CurrentLayer")), whole(job.get("TotalLayer")) or None, number(d.get("TempOfNozzle")), number(d.get("TempTargetNozzle")),
                         number(d.get("TempOfHotbed")), number(d.get("TempTargetHotbed")))
        return self._session(work)

    def _order(self, order: int, data: dict | None = None) -> None:
        def work():
            ident = self._send(order, data)
            if self._until(lambda: ident in self.replies, 8):
                ack = whole(self.replies.pop(ident).get("Ack"))
                if ack:
                    raise PrinterError(f"The printer refused: {self.ACK.get(ack, ack)}")
        self._session(work)

    def pause(self) -> None:
        self._order(129)

    def resume(self) -> None:
        self._order(131)

    def cancel(self) -> None:
        self._order(130)

    def upload(self, path: Path, progress=None) -> str:
        path, name = Path(path), net.safe_name(Path(path).name)
        digest, size, ident = hashlib.md5(), path.stat().st_size, uuid.uuid4().hex
        with open(path, "rb") as handle:
            while chunk := handle.read(1 << 20):
                digest.update(chunk)
        web, at = net.Http(self.host, self.port, 60), 0
        with open(path, "rb") as handle:
            while chunk := handle.read(1 << 20):
                mark = uuid.uuid4().hex
                head = "".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in (
                    ("TotalSize", size), ("Uuid", ident), ("Offset", at), ("Check", 1), ("S-File-MD5", digest.hexdigest())))
                head += f'--{mark}\r\nContent-Disposition: form-data; name="File"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
                status, _h, raw = web.ask("POST", "/uploadFile/upload", head.encode() + chunk + f"\r\n--{mark}--\r\n".encode(),
                                          {"Content-Type": f"multipart/form-data; boundary={mark}"})
                answer = net.read_json(raw)
                if status >= 400 or not isinstance(answer, dict) or str(answer.get("code")) != "000000":
                    raise PrinterError(f"The printer answered with the error {status if status >= 400 else (answer or {}).get('code')}")
                at += len(chunk)
                if progress is not None and progress(at / size):
                    raise Cancelled()
        time.sleep(1.2)                 # the firmware closes the file: a start sent earlier does not find it
        return name

    def start(self, name: str, slots=None) -> None:
        if self.status().state not in ("standby", "complete", "cancelled"):
            raise PrinterError("The printer is busy")
        self._order(128, {"Filename": name, "StartLayer": 0, "Calibration_switch": int(bool(self.link.options.get("leveling"))), "PrintPlatformType": 0,
                          "Tlp_Switch": 0, "slot_map": []})

        def work():
            if not self._until(lambda: whole((self.data.get("PrintInfo") or {}).get("Status")) not in (0, 8, 9, None), 40):
                raise PrinterError("The file is on the printer but the print did not start: start it on its screen")
        self._session(work)


class Centauri2(_Live):
    """Elegoo Centauri Carbon 2: the printer runs its own MQTT broker (LAN mode, access code)."""
    PORT = 1883
    http_port, find_port = 80, 52700
    CAN_RESUME = False              # the maker does not offer it on the local network
    SUB = {2077: "complete", 2501: "paused", 2502: "paused", 2505: "paused", 2503: "cancelled", 2504: "cancelled"}

    def _find(self) -> str:
        """Serial number, asked to the printer itself."""
        ip = net.resolve(self.host, self.port)
        with socket.socket(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(1.5)
            for _ in range(3):
                try:
                    s.sendto(b'{"id":0,"method":7000}', (ip, self.find_port))
                    found = (net.read_json(s.recvfrom(8192)[0]) or {}).get("result") or {}
                    if found.get("sn"):
                        return str(found["sn"])
                except (OSError, AttributeError):
                    continue
        raise PrinterError("The printer does not give its serial number: type it, and check that LAN mode is on")

    def _open(self):
        serial = self.link.serial.strip() or self._find()
        self.client, self.replies, self._n = f"1_PC_{random.randint(1000, 9999)}", {}, 0
        io = net.Mqtt(net.dial(self.host, self.port, self.timeout), self.client, "elegoo", self.link.key.strip(), self.timeout)
        self.link_io, self.link.serial = io, serial
        self.base = f"elegoo/{serial}"
        io.subscribe(f"{self.base}/api_status", f"{self.base}/{self.client}/api_response", f"{self.base}/{self.client}/register_response")
        io.publish(f"{self.base}/api_register", {"client_id": self.client, "request_id": self.client})
        if not self._until(lambda: "register" in self.replies, self.timeout):
            raise PrinterError("This address does not answer like an Elegoo Centauri Carbon 2")
        if self.replies.pop("register") != "ok":
            raise PrinterError("The printer has too many connections open: close one, then try again")
        self._ping = time.monotonic()
        return io

    def _receive(self, wait: float) -> dict | None:
        got = self.link_io.receive(wait)
        return None if got is None else {"topic": got[0], "body": net.read_json(got[1]) or {}}

    def _message(self, message: dict) -> None:
        body = message["body"]
        if message["topic"].endswith("register_response"):
            self.replies["register"] = str(body.get("error"))
        elif isinstance(body.get("result"), dict):
            if "machine_status" in body["result"] or "print_status" in body["result"]:
                for k, v in body["result"].items():
                    self.data[k] = {**self.data[k], **v} if isinstance(v, dict) and isinstance(self.data.get(k), dict) else v
            self.replies[body.get("id")] = body["result"]

    def _call(self, method: int, params: dict | None = None, wait: float = 8.0) -> dict:
        self._n += 1
        ident = self._n
        self.link_io.publish(f"{self.base}/{self.client}/api_request", {"id": ident, "method": method, "params": params or {}})
        if not self._until(lambda: ident in self.replies, wait):
            raise PrinterError("The printer stopped answering")
        answer = self.replies.pop(ident)
        if answer.get("error_code"):
            raise PrinterError(f"The printer refused: {answer['error_code']}")
        return answer

    def status(self) -> State:
        def work():
            if time.monotonic() - self._ping > 10:
                self.link_io.publish(f"{self.base}/{self.client}/api_request", {"type": "PING"})
                self._ping = time.monotonic()
            self._listen(0.0)
            if not self.data or time.monotonic() - self._heard > 5:
                self._call(1002)
            machine, job = self.data.get("machine_status") or {}, self.data.get("print_status") or {}
            main, sub = whole(machine.get("status")), whole(machine.get("sub_status")) or 0
            state = self.SUB.get(sub) or {1: "standby", 2: "printing", 14: "error", 15: "paused"}.get(main, "busy")
            nozzle, bed = self.data.get("extruder") or {}, self.data.get("heater_bed") or {}
            done, faults = number(job.get("progress", machine.get("progress"))), machine.get("exception_status")
            return State(state, str(job.get("filename") or "").rsplit("/", 1)[-1], f"The printer reports the error {faults}" if faults else "",
                         None if done is None else done / 100, None, None, number(job.get("print_duration")), number(job.get("remaining_time_sec")),
                         whole(job.get("current_layer")), whole(job.get("total_layer")) or None, number(nozzle.get("temperature")), number(nozzle.get("target")),
                         number(bed.get("temperature")), number(bed.get("target")), slots=self._slots())
        return self._session(work)

    def _slots(self) -> list[Slot]:
        """Slots of the CANVAS changer, asked once per session."""
        if not hasattr(self, "_canvas"):
            self._canvas = []
            try:
                info = self._call(2005, wait=3.0)
                info = info.get("canvas_info") or info
                for unit in info.get("canvas_list") or []:
                    for t in unit.get("tray_list") or []:
                        if t.get("status"):
                            self._canvas.append(Slot(f"{unit.get('canvas_id')}:{t.get('tray_id')}", f"CANVAS {unit.get('canvas_id')} · {t.get('tray_id')}",
                                                     str(t.get("filament_type") or ""), color(t.get("filament_color"))))
            except PrinterError:
                pass
        return self._canvas

    def pause(self) -> None:
        self._session(lambda: self._call(1021))

    def resume(self) -> None:
        raise PrinterError("This printer does not accept to resume from the network: use its screen")

    def cancel(self) -> None:
        self._session(lambda: self._call(1022))

    def upload(self, path: Path, progress=None) -> str:
        path, name = Path(path), net.safe_name(Path(path).name)
        digest, size, at = hashlib.md5(), path.stat().st_size, 0
        with open(path, "rb") as handle:
            while chunk := handle.read(1 << 20):
                digest.update(chunk)
        connection = net.Http(self.host, self.http_port, 60).connect()      # one connection for all the pieces
        try:
            with open(path, "rb") as handle:
                while chunk := handle.read(1 << 20):
                    connection.request("PUT", "/upload", chunk, {
                        "Content-Type": "application/octet-stream", "Content-Range": f"bytes {at}-{at + len(chunk) - 1}/{size}", "X-File-Name": name,
                        "X-File-MD5": digest.hexdigest(), "X-Token": self.link.key.strip()})
                    answer = net.read_json(connection.getresponse().read(100_000))
                    if not isinstance(answer, dict) or answer.get("error_code") != 0:
                        code = (answer or {}).get("error_code") if isinstance(answer, dict) else None
                        raise PrinterError("The printer refuses the access code" if code == 1000 else f"The printer answered with the error {code}")
                    at += len(chunk)
                    if progress is not None and progress(at / size):
                        raise Cancelled()
        except (OSError, net.http.client.HTTPException) as exc:
            raise PrinterError(f"The file was not sent: {exc or type(exc).__name__}") from None
        finally:
            connection.close()
        return name

    def start(self, name: str, slots: dict[int, str] | None = None) -> None:
        routes = [{"t": t, "canvas_id": int(k.split(":")[0]), "tray_id": int(k.split(":")[1])} for t, k in (slots or {}).items() if ":" in k]
        self._session(lambda: self._call(1020, {"storage_media": "local", "filename": name, "config": {
            "delay_video": False, "printer_check": False, "print_layout": "A", "bedlevel_force": bool(self.link.options.get("leveling")), "slot_map": routes}}, 20))
