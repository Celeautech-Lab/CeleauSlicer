"""Bambu Lab printers on the local network: MQTT for the state and the orders, FTPS for the file.

Needs "LAN Only" and "Developer Mode" on the printer: without them, its firmware refuses the
orders of other software. This client never tries to go around that: the other way, which keeps
the printer as it is, hands the file to Bambu Connect (``bambu_file.connect_url``).

The protocol is not published by Bambu Lab: what is used here comes from the community
documentation listed in the README. Never tried on a machine by the author.
"""

from __future__ import annotations

import re
import time
import uuid
from pathlib import Path

from printers import net
from printers.base import Link, Printer, Slot, State, color, number, whole
from printers.net import Cancelled, PrinterError

MQTT, FTPS, CAMERA = 8883, 990, 6000
# First characters of the serial number, as published by Bambu Lab (wiki, "find SN").
MODELS = {"00M": "X1 Carbon", "03W": "X1E", "01P": "P1S", "01S": "P1P", "030": "A1 mini", "039": "A1", "22E": "P2S",
          "093": "H2S", "094": "H2D", "239": "H2D Pro"}
STATES = {"IDLE": "standby", "PREPARE": "busy", "SLICING": "busy", "RUNNING": "printing", "PAUSE": "paused",
          "FINISH": "complete", "FAILED": "error"}
EXTERNAL = "254"
STALE = 60.0            # s without a message: the session is dead even if the socket is not


def merge(old: dict, new: dict) -> None:
    """Adds a partial report to the state: some models only send what changed."""
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(old.get(k), dict):
            merge(old[k], v)
        elif isinstance(v, list) and isinstance(old.get(k), list) and v and all(isinstance(x, dict) and "id" in x for x in v):
            known = {str(x.get("id")): x for x in old[k] if isinstance(x, dict)}
            for x in v:
                if str(x["id"]) in known:
                    if len(x) == 1:                     # an emptied tray only sends its number
                        known[str(x["id"])].clear()
                    merge(known[str(x["id"])], x)
                else:
                    old[k].append(x)
        else:
            old[k] = v


def error_text(code: int) -> str:
    return f"The printer reports the error {code >> 16 & 0xFFFF:04X}-{code & 0xFFFF:04X}" if code else ""


class Ftps:
    """The file server of the printer: TLS from the first byte, and TLS of the data only after the order."""

    def __init__(self, link: Link, host: str, port: int, pins: net.Pins, timeout: float):
        self.host, self.pins, self.timeout = host, pins, timeout
        self.port = port
        self.s = pins.wrap(net.dial(host, port, timeout), port, link.serial, legacy=True)
        self.lines = b""
        self._answer("220")
        self.order("USER bblp", "331", "230")
        try:
            self.order(f"PASS {link.key.strip()}", "230")
        except PrinterError:
            raise PrinterError("The printer refuses the access code") from None
        for text in ("TYPE I", "PBSZ 0", "PROT P"):
            self.order(text, "200")

    def _answer(self, *good: str, timeout: float | None = None) -> str:
        self.s.settimeout(timeout or self.timeout)
        while True:
            line, sep, rest = self.lines.partition(b"\r\n")
            if sep:
                self.lines = rest
                text = line.decode("utf-8", "replace")
                if re.match(r"\d{3} ", text):
                    if not text.startswith(good):
                        raise PrinterError(f"The printer refused the file: {text}")
                    return text
                continue
            try:
                data = self.s.recv(4096)
            except OSError as exc:
                raise PrinterError(f"The file was not sent: {exc or type(exc).__name__}") from None
            if not data:
                raise PrinterError("The file was not sent: connection closed by the printer")
            self.lines += data

    def order(self, text: str, *good: str, timeout: float | None = None) -> str:
        try:
            self.s.sendall(text.encode() + b"\r\n")
        except OSError as exc:
            raise PrinterError(f"The file was not sent: {exc or type(exc).__name__}") from None
        return self._answer(*good, timeout=timeout)

    def store(self, name: str, path: Path, progress=None) -> None:
        m = re.search(r"\(\d+,\d+,\d+,\d+,(\d+),(\d+)\)", self.order("PASV", "227"))
        if not m:
            raise PrinterError("The printer refused the file: PASV")
        # The address in the answer is not reliable: the data goes to the printer itself.
        data = net.dial(self.host, int(m[1]) * 256 + int(m[2]), self.timeout)
        try:
            self.order(f"STOR {name}", "150", "125")
            data = self.pins.wrap(data, self.port, self.pins.name, session=self.s.session, legacy=True)
            data.settimeout(120)
            size, sent = path.stat().st_size, 0
            with open(path, "rb") as handle:
                while chunk := handle.read(64 * 1024):
                    data.sendall(chunk)
                    sent += len(chunk)
                    if progress is not None and progress(0.98 * sent / size):
                        raise Cancelled()
        except OSError as exc:
            raise PrinterError(f"The file was not sent: {exc or type(exc).__name__}") from None
        finally:
            data.close()                # no closing handshake: these printers do not answer it
        self._answer("226", "250", timeout=60 + size / 200_000)     # sent once the card has everything
        try:
            stored = self.order(f"SIZE {name}", "213").split()[-1]
        except PrinterError:
            return                      # this firmware does not know the order
        if stored.isdigit() and int(stored) != size:
            raise PrinterError("The file on the printer is incomplete: send it again")

    def close(self) -> None:
        try:
            self.s.close()
        except OSError:
            pass


class Bambu(Printer):
    PORT = MQTT
    SUFFIX = ".gcode.3mf"
    ftps_port, camera_port = FTPS, CAMERA

    def __init__(self, link: Link, timeout: float = 8.0):
        super().__init__(link, timeout)
        if not link.key.strip():
            raise PrinterError("Type the access code shown on the screen of the printer")
        self.pins = net.Pins(link.pins)
        self.mqtt: net.Mqtt | None = None
        self.data: dict = {}
        self.answers: list[dict] = []
        self._heard = 0.0
        self._camera = None

    # ------------------------------------------------------------ session
    @property
    def model(self) -> str:
        return MODELS.get(self.link.serial[:3], "")

    def _open(self) -> None:
        if self.mqtt is not None:
            return
        s = self.pins.wrap(net.dial(self.host, self.port, self.timeout), self.port, self.link.serial)
        if not self.pins.name:
            s.close()
            raise PrinterError("This address does not answer like a Bambu Lab printer")
        self.link.serial = self.pins.name           # the certificate carries the serial number
        self.link.pins = dict(self.pins.known)
        self.data, self.answers = {}, []
        self.mqtt = net.Mqtt(s, f"celeauslicer-{uuid.uuid4().hex[:10]}", "bblp", self.link.key.strip(), self.timeout)
        self.mqtt.subscribe(f"device/{self.link.serial}/report")
        self._heard = time.monotonic()
        self._send({"pushing": {"command": "pushall", "version": 1, "push_target": 1}})

    def _send(self, message: dict) -> None:
        for body in message.values():
            body.setdefault("sequence_id", "0")
        self.mqtt.publish(f"device/{self.link.serial}/request", message)

    def _listen(self, wait: float) -> None:
        """Takes every report that has arrived, waiting ``wait`` seconds for the first one."""
        while (got := self.mqtt.receive(wait)) is not None:
            self._heard, wait = time.monotonic(), 0.0
            message = net.read_json(got[1])
            if not isinstance(message, dict):
                continue
            body = message.get("print")
            if isinstance(body, dict):
                if body.get("command", "push_status") == "push_status":
                    merge(self.data, body)
                else:
                    self.answers = [*self.answers[-20:], body]

    def _drop(self) -> None:
        if self.mqtt is not None:
            self.mqtt.close()
        self.mqtt = None

    def _session(self, work):
        """Runs ``work`` on the open session; a broken one is dropped so that the next call reopens it."""
        with self.lock:
            try:
                self._open()
                return work()
            except PrinterError:
                self._drop()
                raise
            except (OSError, ValueError) as exc:
                self._drop()
                raise PrinterError(f"Connection lost: {exc or type(exc).__name__}") from None

    def close(self) -> None:
        with self.lock:
            self._drop()
            if self._camera is not None:
                self._camera.close()
                self._camera = None

    # ------------------------------------------------------------ state
    def status(self) -> State:
        def work():
            end = time.monotonic() + self.timeout
            self._listen(0.0 if self.data else 1.0)
            while "gcode_state" not in self.data and time.monotonic() < end:
                self._listen(1.0)
            if "gcode_state" not in self.data:
                raise PrinterError("The printer is connected but says nothing: check the serial number, and that it is awake")
            if time.monotonic() - self._heard > STALE:
                raise PrinterError("The printer stopped answering")
            return self._state()
        return self._session(work)

    def _state(self) -> State:
        d = self.data
        state = STATES.get(str(d.get("gcode_state")), "busy")
        error = whole(d.get("print_error")) or 0
        text = [error_text(error)] if error else []
        percent, layers = number(d.get("mc_percent")), whole(d.get("total_layer_num"))
        minutes = number(d.get("mc_remaining_time"))

        def heat(key):                  # some reports hold the target in the upper half
            v = number(d.get(key))
            return v if v is None or v <= 500 else float(int(v) & 0xFFFF)
        return State(state, str(d.get("subtask_name") or ""), "\n".join(text), None if percent is None else percent / 100,
                     remaining=None if minutes is None else minutes * 60, layer=whole(d.get("layer_num")), layers=layers or None,
                     nozzle=heat("nozzle_temper"), nozzle_target=heat("nozzle_target_temper"),
                     bed=heat("bed_temper"), bed_target=heat("bed_target_temper"), slots=self._slots(), model=self.model)

    def _slots(self) -> list[Slot]:
        def slot(key, name, t):
            left = whole(t.get("remain"))
            return Slot(key, name, str(t.get("tray_type") or ""), color(t.get("tray_color")), left if left is not None and left >= 0 else None,
                        str(t.get("tray_info_idx") or ""))
        out, units = [], (self.data.get("ams") or {}).get("ams")
        for n, unit in enumerate(units if isinstance(units, list) else [], 1):
            ident = whole(unit.get("id")) or 0
            for t in unit.get("tray") or []:
                if isinstance(t, dict) and t.get("tray_type"):
                    k = whole(t.get("id")) or 0
                    out.append(slot(str(ident if ident >= 128 else ident * 4 + k), f"AMS {n}" if ident >= 128 else f"AMS {n} · {k + 1}", t))
        spool = self.data.get("vt_tray")
        out.append(slot(EXTERNAL, "External spool", spool if isinstance(spool, dict) else {}))
        return out

    # ------------------------------------------------------------ orders
    def _order(self, body: dict, wait: float = 5.0) -> dict | None:
        """Sends an order and looks for its answer: most firmwares give one, not all."""
        def work():
            self._listen(0.0)
            self.answers = []
            self._send({"print": body})
            end = time.monotonic() + wait
            while time.monotonic() < end:
                self._listen(0.5)
                for a in self.answers:
                    if a.get("command") == body["command"] and a.get("result"):
                        return a
            return None
        answer = self._session(work)
        if answer and str(answer["result"]).lower() not in ("success", "ok"):
            reason = str(answer.get("reason") or answer["result"])
            if "verif" in reason.lower():
                raise PrinterError("The printer refuses the orders of other software: turn on LAN Only, then Developer Mode, in its settings. "
                                   "To keep the cloud, use “Bambu Lab file…” instead")
            raise PrinterError(f"The printer refused: {reason}")
        return answer

    def pause(self) -> None:
        self._order({"command": "pause", "param": ""}, 2.0)

    def resume(self) -> None:
        self._order({"command": "resume", "param": ""}, 2.0)

    def cancel(self) -> None:
        self._order({"command": "stop", "param": ""}, 2.0)

    def upload(self, path: Path, progress=None) -> str:
        with self.lock:                                 # the serial number comes from the first connection
            self._session(lambda: None)
        name = net.safe_name(Path(path).name)
        ftp = Ftps(self.link, self.host, self.ftps_port, self.pins, self.timeout)
        try:
            try:
                ftp.order(f"DELE {name}", "250")
            except PrinterError as exc:
                if "refused" not in str(exc):
                    raise
            ftp.store(name, Path(path), progress)
        finally:
            ftp.close()
            self.link.pins = dict(self.pins.known)
        return name

    @staticmethod
    def routing(slots: dict[int, str], count: int) -> dict:
        """Which tray feeds each filament of the file, in the two forms the firmwares read."""
        flat, pairs = [-1] * count, [{"ams_id": 255, "slot_id": 255}] * count
        for k, key in slots.items():
            tray = int(key)
            if tray in (254, 255):
                pairs[k] = {"ams_id": tray, "slot_id": 0}
            else:
                flat[k] = tray
                pairs[k] = {"ams_id": tray, "slot_id": 0} if tray >= 128 else {"ams_id": tray // 4, "slot_id": tray % 4}
        return {"use_ams": any(v >= 0 for v in flat), "ams_mapping": flat, "ams_mapping2": pairs}

    def start(self, name: str, slots: dict[int, str] | None = None) -> None:
        slots = slots or {0: EXTERNAL}
        ident = str(int(time.time()) % 2_000_000_000)
        options = self.link.options
        body = {"command": "project_file", "param": "Metadata/plate_1.gcode", "project_id": "0", "profile_id": "0", "task_id": ident,
                "subtask_id": ident, "subtask_name": name.removesuffix(self.SUFFIX), "file": name, "md5": "", "timelapse": False,
                "bed_type": "auto", "bed_leveling": bool(options.get("leveling", True)), "flow_cali": bool(options.get("flow", False)),
                "vibration_cali": bool(options.get("vibration", False)), "layer_inspect": False, **self.routing(slots, max(slots) + 1)}
        refused = None
        # The form of the address depends on the model. Another one is only tried after a clear refusal of the first.
        for url in (f"ftp:///{name}", f"ftp://{name}", f"file:///sdcard/{name}"):
            try:
                self._order({**body, "url": url}, 6.0)
            except PrinterError as exc:
                if not re.search(r"path|url|file", str(exc), re.I) or "Developer" in str(exc):
                    raise
                refused = exc
                continue
            return self._wait(ident)
        raise refused

    def _wait(self, ident: str) -> None:
        """The order has no reliable answer: the start is read in the state."""
        def work():
            before, end = whole(self.data.get("print_error")) or 0, time.monotonic() + 45
            while time.monotonic() < end:
                self._listen(1.0)
                error = whole(self.data.get("print_error")) or 0
                if error and error != before:
                    raise PrinterError(error_text(error))
                if str(self.data.get("subtask_id")) == ident or self.data.get("gcode_state") in ("PREPARE", "RUNNING", "SLICING"):
                    return
            raise PrinterError("The file is on the printer but the print did not start: look at its screen. "
                               "If it asks nothing, check that Developer Mode is on")
        self._session(work)

    # ------------------------------------------------------------ camera
    def cameras(self) -> list[dict]:
        return [{"name": "Bambu"}] if self.model in ("P1S", "P1P", "A1", "A1 mini") else []

    def picture(self, camera: dict) -> bytes:
        """The A1 and P1 send a picture about every second on a connection that stays open."""
        try:
            if self._camera is None:
                s = self.pins.wrap(net.dial(self.host, self.camera_port, self.timeout), self.camera_port, self.link.serial)
                self._camera = net.Stream(s)
                head = b"".join(v.to_bytes(4, "little") for v in (0x40, 0x3000, 0, 0))
                self._camera.send(head + b"bblp".ljust(32, b"\0") + self.link.key.strip().encode()[:32].ljust(32, b"\0"))
            raw = b""
            while True:                                 # the last picture received, not the oldest one
                size = int.from_bytes(self._camera.exactly(16, self.timeout)[:4], "little")
                if not 0 < size <= net.PICTURE_MAX:
                    raise PrinterError("The camera did not send a picture")
                raw = self._camera.exactly(size, self.timeout)
                if not self._camera.buffer and not self._camera.fill(0.0):
                    break
            if not net.is_picture(raw):
                raise PrinterError("The camera did not send a picture")
            return raw
        except PrinterError:
            if self._camera is not None:
                self._camera.close()
            self._camera = None
            raise
