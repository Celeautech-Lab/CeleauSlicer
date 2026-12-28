"""Printers and hosts driven by HTTP: OctoPrint, PrusaLink, Duet, FlashForge."""

from __future__ import annotations

import base64
import hashlib
import os
import re
import zlib
from pathlib import Path
from urllib.parse import quote

from printers import net
from printers.base import Link, Printer, State, number, whole
from printers.net import PrinterError


def _message(raw: bytes, status: int) -> str:
    data = net.read_json(raw)
    text = (data.get("error") or data.get("message") or data.get("title")) if isinstance(data, dict) else None
    return str(text) if isinstance(text, str) and text else f"The printer answered with the error {status}"


class OctoPrint(Printer):
    PORT = 80

    def __init__(self, link: Link, timeout: float = 6.0):
        super().__init__(link, timeout)
        key = link.key.strip()
        self.http = net.Http(self.host, self.port, timeout, lambda: {"X-Api-Key": key} if key else {})

    def call(self, method: str, path: str, body: dict | None = None, empty: tuple[int, ...] = ()):
        status, _h, raw = self.http.ask(method, path, body)
        if status in (401, 403):
            raise PrinterError("The printer refuses the connection: check the API key")
        if status in empty:
            return None
        if status >= 400:
            raise PrinterError(_message(raw, status))
        return net.read_json(raw) if raw else {}

    def status(self) -> State:
        printer = self.call("GET", "/api/printer?history=false&exclude=sd", empty=(409,))
        job = self.call("GET", "/api/job")
        if not isinstance(job, dict) or "progress" not in job:
            raise PrinterError("This address does not answer like OctoPrint")
        if printer is None:                             # 409: OctoPrint runs, the printer is not connected to it
            raise PrinterError("OctoPrint is not connected to the printer: connect it in OctoPrint first")
        state = (printer.get("state") or {})
        flags, heat, p = state.get("flags") or {}, printer.get("temperature") or {}, job["progress"] or {}
        file = (job.get("job") or {}).get("file") or {}
        done = number(p.get("completion"))
        name = ("error" if flags.get("error") or flags.get("closedOrError") else "paused" if flags.get("paused") or flags.get("pausing")
                else "busy" if flags.get("cancelling") else "printing" if flags.get("printing")
                else "complete" if done is not None and done >= 99.99 and file.get("name") else "standby")
        tool, bed = heat.get("tool0") or {}, heat.get("bed") or {}
        return State(name, str(file.get("name") or ""), str(state.get("text") or "") if name == "error" else "",
                     None if done is None else min(1.0, done / 100), whole(p.get("filepos")), whole(file.get("size")),
                     number(p.get("printTime")), number(p.get("printTimeLeft")), None, None,
                     number(tool.get("actual")), number(tool.get("target")), number(bed.get("actual")), number(bed.get("target")))

    def pause(self) -> None:
        self.call("POST", "/api/job", {"command": "pause", "action": "pause"})

    def resume(self) -> None:
        self.call("POST", "/api/job", {"command": "pause", "action": "resume"})

    def cancel(self) -> None:
        self.call("POST", "/api/job", {"command": "cancel"})

    def upload(self, path: Path, progress=None) -> str:
        status, _h, raw = self.http.form("/api/files/local", path, "file", {"select": "false", "print": "false"}, progress=progress)
        if status in (401, 403):
            raise PrinterError("The printer refuses the connection: check the API key")
        if status >= 400:
            raise PrinterError(_message(raw, status))
        data = net.read_json(raw)
        return str((((data or {}).get("files") or {}).get("local") or {}).get("path") or Path(path).name)

    def start(self, name: str, slots=None) -> None:
        self.call("POST", f"/api/files/local/{quote(name)}", {"command": "select", "print": True})

    def cameras(self) -> list[dict]:
        cam = (self.call("GET", "/api/settings", empty=(401, 403, 404)) or {}).get("webcam") or {}
        url = cam.get("snapshotUrl") or ""
        if not url:
            return []
        return [{"name": "OctoPrint", "url": url, "rotation": 270 if cam.get("rotate90") else 0,
                 "flip_horizontal": bool(cam.get("flipH")), "flip_vertical": bool(cam.get("flipV"))}]

    def picture(self, camera: dict) -> bytes:
        return net.picture(camera["url"], self.host, (80, self.port), self.timeout)


class PrusaLink(Printer):
    """MK4, MK3.9, MINI, XL, CORE One, and MK3 behind a Raspberry Pi. HTTP Digest."""
    STATES = {"IDLE": "standby", "READY": "standby", "BUSY": "busy", "PRINTING": "printing", "PAUSED": "paused", "FINISHED": "complete",
              "STOPPED": "cancelled", "ERROR": "error", "ATTENTION": "paused"}

    def __init__(self, link: Link, timeout: float = 6.0):
        super().__init__(link, timeout)
        self.http = net.Http(self.host, self.port, timeout, lambda: {"Accept": "application/json"})
        self._realm: dict = {}
        self._count = 0

    def _digest(self, method: str, path: str) -> dict:
        r = self._realm
        if not r:
            return {}
        fast = hashlib.sha256 if "sha-256" in r.get("algorithm", "").lower() else hashlib.md5

        def h(text):
            return fast(text.encode()).hexdigest()
        user, password = self.link.user.strip() or "maker", self.link.key.strip()
        self._count += 1
        count, nonce = f"{self._count:08x}", os.urandom(8).hex()
        first, second = h(f"{user}:{r['realm']}:{password}"), h(f"{method}:{path}")
        if "qop" in r:
            answer = h(f"{first}:{r['nonce']}:{count}:{nonce}:auth:{second}")
            more = f', qop=auth, nc={count}, cnonce="{nonce}"'
        else:
            answer, more = h(f"{first}:{r['nonce']}:{second}"), ""
        text = f'Digest username="{user}", realm="{r["realm"]}", nonce="{r["nonce"]}", uri="{path}", response="{answer}"{more}'
        for k in ("opaque", "algorithm"):
            if k in r:
                text += f', {k}="{r[k]}"' if k == "opaque" else f", {k}={r[k]}"
        return {"Authorization": text}

    def _learn(self, headers: dict) -> bool:
        text = headers.get("www-authenticate", "")
        if not text.lower().startswith("digest"):
            return False
        self._realm = {k.lower(): a or b for k, a, b in re.findall(r'(\w+)=(?:"([^"]*)"|([^\s,]+))', text)}
        self._count = 0
        return "realm" in self._realm and "nonce" in self._realm

    def call(self, method: str, path: str, empty: tuple[int, ...] = (), headers: dict | None = None) -> tuple[int, bytes]:
        for _attempt in (1, 2):
            status, head, raw = self.http.ask(method, path, None, {**(headers or {}), **self._digest(method, path)})
            if status != 401 or not self._learn(head):
                break
        if status in (401, 403):
            raise PrinterError("The printer refuses the connection: check the user name and the password of PrusaLink")
        if status >= 400 and status not in empty:
            raise PrinterError(_message(raw, status))
        return status, raw

    def status(self) -> State:
        with self.lock:
            data = net.read_json(self.call("GET", "/api/v1/status")[1])
            if not isinstance(data, dict) or "printer" not in data:
                raise PrinterError("This address does not answer like PrusaLink")
            p = data["printer"]
            state = self.STATES.get(p.get("state"), "busy")
            status, raw = self.call("GET", "/api/v1/job", (404,))
            job = (net.read_json(raw) or {}) if status == 200 else {}
        file, done = job.get("file") or {}, number(job.get("progress"))
        note = (p.get("status_printer") or {}).get("message") or ""
        text = "The printer waits for you: look at its screen" if p.get("state") == "ATTENTION" else str(note) if state == "error" else ""
        self._job = job.get("id")
        return State(state, str(file.get("display_name") or file.get("name") or ""), text, None if done is None else done / 100, None, whole(file.get("size")),
                     number(job.get("time_printing")), number(job.get("time_remaining")), None, None,
                     number(p.get("temp_nozzle")), number(p.get("target_nozzle")), number(p.get("temp_bed")), number(p.get("target_bed")))

    def _on_job(self, method: str, action: str) -> None:
        with self.lock:
            status, raw = self.call("GET", "/api/v1/job", (404,))
            ident = (net.read_json(raw) or {}).get("id") if status == 200 else None
            if ident is None:
                raise PrinterError("No print under way")
            self.call(method, f"/api/v1/job/{ident}{action}")

    def pause(self) -> None:
        self._on_job("PUT", "/pause")

    def resume(self) -> None:
        self._on_job("PUT", "/resume")

    def cancel(self) -> None:
        self._on_job("DELETE", "")

    def _storage(self) -> str:
        data = net.read_json(self.call("GET", "/api/v1/storage")[1]) or {}
        found = [s for s in data.get("storage_list") or [] if s.get("available", True) and not s.get("read_only")]
        best = next((s for s in found if "usb" in str(s.get("path")).lower()), found[0] if found else None)
        if best is None:
            raise PrinterError("No storage in the printer: insert its USB drive or its card")
        return "/" + str(best["path"]).strip("/")

    def upload(self, path: Path, progress=None) -> str:
        with self.lock:
            place = f"/api/v1/files{self._storage()}/{quote(net.safe_name(Path(path).name))}"
            head = {"Content-Type": "application/octet-stream", "Overwrite": "?1", "Print-After-Upload": "?0"}
            status, _h, raw = self.http.send("PUT", place, path, {**head, **self._digest("PUT", place)}, progress=progress)
            if status == 401 and self._learn(_h):       # the number given by the printer had expired
                status, _h, raw = self.http.send("PUT", place, path, {**head, **self._digest("PUT", place)}, progress=progress)
        if status >= 400:
            raise PrinterError(_message(raw, status))
        return place

    def start(self, name: str, slots=None) -> None:
        with self.lock:
            self.call("POST", name)

    def cameras(self) -> list[dict]:
        with self.lock:
            status, raw = self.call("GET", "/api/v1/cameras", (404, 503))
        found = (net.read_json(raw) or {}).get("camera_list") if status == 200 else None
        return [{"name": (c.get("config") or {}).get("name") or c.get("camera_id"), "id": c.get("camera_id")} for c in found or [] if c.get("connected", True)]

    def picture(self, camera: dict) -> bytes:
        with self.lock:
            status, raw = self.call("GET", f"/api/v1/cameras/{quote(str(camera['id']), safe='')}/snap", headers={"Accept": "image/png"})
        if status != 200 or not net.is_picture(raw):
            raise PrinterError("The camera did not send a picture")
        return raw


class Duet(Printer):
    """RepRapFirmware 3 and newer, alone or with a Raspberry Pi."""
    STATES = {"idle": "standby", "processing": "printing", "simulating": "printing", "changingTool": "printing", "paused": "paused", "pausing": "paused",
              "halted": "error", "off": "error", "disconnected": "error"}

    def __init__(self, link: Link, timeout: float = 6.0):
        super().__init__(link, timeout)
        self.session = ""
        self.board = None                   # with a Raspberry Pi in front of the board: another set of addresses
        self.http = net.Http(self.host, self.port, timeout, lambda: {"X-Session-Key": self.session} if self.session else {})

    def _login(self) -> None:
        self.session, password = "", quote(self.link.key.strip() or "reprap", safe="")
        status, _h, raw = self.http.ask("GET", f"/rr_connect?password={password}&sessionKey=yes")
        data = net.read_json(raw)
        if status == 200 and isinstance(data, dict) and "err" in data:
            if data["err"] == 1:
                raise PrinterError("The printer refuses the password")
            if data["err"]:
                raise PrinterError("The printer has too many connections open: close one, then try again")
            self.board, self.session = False, str(data.get("sessionKey") or "")
            return
        status, _h, raw = self.http.ask("GET", f"/machine/connect?password={password}")
        if status in (401, 403):
            raise PrinterError("The printer refuses the password")
        data = net.read_json(raw)
        if status != 200 or not isinstance(data, dict):
            raise PrinterError("This address does not answer like a Duet board")
        self.board, self.session = True, str(data.get("sessionKey") or "")

    def _ask(self, method: str, path: str, body: bytes | None = None) -> bytes:
        for attempt in (1, 2):
            if self.board is None:
                self._login()
            status, _h, raw = self.http.ask(method, path, body, {"Content-Type": "text/plain"} if body else None)
            if status in (401, 403) and attempt == 1:
                self.board = None
                continue
            break
        if status >= 400:
            raise PrinterError(_message(raw, status))
        return raw

    def _order(self, text: str) -> None:
        with self.lock:
            if self.board is None:
                self._login()
            if self.board:
                self._ask("POST", "/machine/code?async=true", text.encode())
            else:
                self._ask("GET", f"/rr_gcode?gcode={quote(text, safe='')}")

    def status(self) -> State:
        with self.lock:
            if self.board is None:
                self._login()
            if self.board:
                m = net.read_json(self._ask("GET", "/machine/model")) or {}
            else:
                m = {k: (net.read_json(self._ask("GET", f"/rr_model?key={k}&flags=d99vn")) or {}).get("result") or {} for k in ("state", "job", "heat")}
            if not (m.get("state") or {}).get("status"):
                raise PrinterError("This address does not answer like a Duet board")
        job, heat, native = m.get("job") or {}, m.get("heat") or {}, str((m.get("state") or {}).get("status") or "busy")
        file, heaters, left = job.get("file") or {}, heat.get("heaters") or [], job.get("timesLeft") or {}
        name = str(file.get("fileName") or "").rsplit("/", 1)[-1]
        state = self.STATES.get(native, "busy")
        if state == "standby" and job.get("lastFileName") and not name:         # no state says "finished"
            state = "cancelled" if job.get("lastFileCancelled") or job.get("lastFileAborted") else "complete"
            name = str(job.get("lastFileName") or "").rsplit("/", 1)[-1]

        def heater(k):
            return heaters[k] if isinstance(k, int) and 0 <= k < len(heaters) and isinstance(heaters[k], dict) else {}
        beds = [b for b in heat.get("bedHeaters") or [] if isinstance(b, int) and b >= 0]
        bed = heater(beds[0]) if beds else {}
        nozzle = next((h for k, h in enumerate(heaters) if k not in beds and k not in (heat.get("chamberHeaters") or []) and isinstance(h, dict)), {})
        size, at = whole(file.get("size")), whole(job.get("filePosition"))
        rest = next((number(left.get(k)) for k in ("slicer", "filament", "file") if left.get(k) is not None), None)
        return State(state, name, "", at / size if at is not None and size else None, at, size or None, number(job.get("duration")), rest,
                     whole(job.get("layer")), whole(file.get("numLayers")), number(nozzle.get("current")), number(nozzle.get("active")),
                     number(bed.get("current")), number(bed.get("active")))

    def pause(self) -> None:
        self._order("M25")

    def resume(self) -> None:
        self._order("M24")

    def cancel(self) -> None:
        self._order("M25\nM0" if self.board else "M25 M0")

    def upload(self, path: Path, progress=None) -> str:
        name = net.safe_name(Path(path).name)
        with self.lock:
            if self.board is None:
                self._login()
            if self.board:
                status, _h, raw = self.http.send("PUT", f"/machine/file/{quote('0:/gcodes/' + name, safe='')}", path, {"Content-Type": "application/octet-stream"}, progress=progress)
            else:
                crc = 0
                with open(path, "rb") as handle:
                    while chunk := handle.read(1 << 20):
                        crc = zlib.crc32(chunk, crc)
                status, _h, raw = self.http.send("POST", f"/rr_upload?name={quote('0:/gcodes/' + name, safe='')}&crc32={crc:x}", path,
                                                 {"Content-Type": "application/octet-stream"}, progress=progress)
        data = net.read_json(raw)
        if status >= 400 or isinstance(data, dict) and data.get("err"):
            raise PrinterError(_message(raw, status) if status >= 400 else "The file on the printer is incomplete: send it again")
        return name

    def start(self, name: str, slots=None) -> None:
        self._order(f'M32 "0:/gcodes/{name}"')


class FlashForge(Printer):
    """Adventurer 5M, 5M Pro and AD5X: serial number and check code read on the screen."""
    PORT = 8898
    STATES = {"ready": "standby", "busy": "busy", "calibrate_doing": "busy", "error": "error", "heating": "busy", "printing": "printing", "pausing": "paused",
              "pause": "paused", "canceling": "busy", "cancel": "cancelled", "completed": "complete"}

    def __init__(self, link: Link, timeout: float = 8.0):
        super().__init__(link, timeout)
        if not link.serial.strip() or not link.key.strip():
            raise PrinterError("Type the serial number and the code shown on the screen of the printer")
        self.http = net.Http(self.host, self.port, timeout)

    def call(self, path: str, **more) -> dict:
        status, _h, raw = self.http.ask("POST", path, {"serialNumber": self.link.serial.strip(), "checkCode": self.link.key.strip(), **more})
        data = net.read_json(raw)
        if status >= 400 or not isinstance(data, dict) or "code" not in data:
            raise PrinterError("This address does not answer like a FlashForge printer")
        if data["code"] != 0:
            raise PrinterError(f"The printer refused: {data.get('message')}")
        return data

    def status(self) -> State:
        d = self.call("/detail").get("detail") or {}
        self._detail = d
        done, state = number(d.get("printProgress")), self.STATES.get(str(d.get("status")), "busy")
        return State(state, str(d.get("printFileName") or ""), str(d.get("errorCode") or "") if state == "error" else "", done, None, None,
                     number(d.get("printDuration")), number(d.get("estimatedTime")) if state == "printing" else None,
                     whole(d.get("printLayer")), whole(d.get("targetPrintLayer")) or None, number(d.get("rightTemp")), number(d.get("rightTargetTemp")),
                     number(d.get("platTemp")), number(d.get("platTargetTemp")))

    def _job(self, action: str) -> None:
        self.call("/control", payload={"cmd": "jobCtl_cmd", "args": {"jobID": "", "action": action}})

    def pause(self) -> None:
        self._job("pause")

    def resume(self) -> None:
        self._job("continue")

    def cancel(self) -> None:
        self._job("cancel")

    def upload(self, path: Path, progress=None) -> str:
        name = net.safe_name(Path(path).name)
        head = {"serialNumber": self.link.serial.strip(), "checkCode": self.link.key.strip(), "fileSize": str(Path(path).stat().st_size),
                "printNow": "false", "levelingBeforePrint": "false", "flowCalibration": "false", "useMatlStation": "false", "gcodeToolCnt": "0",
                "materialMappings": base64.b64encode(b"[]").decode()}
        _s, _h, raw = self.http.form("/uploadGcode", path, "gcodeFile", {}, head, progress, name)
        data = net.read_json(raw)
        if not isinstance(data, dict) or data.get("code") != 0:
            raise PrinterError(f"The printer refused the file: {(data or {}).get('message') if isinstance(data, dict) else 'no answer'}")
        return name

    def start(self, name: str, slots=None) -> None:
        self.call("/printGcode", fileName=name, levelingBeforePrint=bool(self.link.options.get("leveling", True)))

    def cameras(self) -> list[dict]:
        url = (self.call("/detail").get("detail") or {}).get("cameraStreamUrl") or ""
        return [{"name": "FlashForge", "url": url}] if url else []

    def picture(self, camera: dict) -> bytes:
        return net.picture(camera["url"], self.host, (80,), self.timeout)
