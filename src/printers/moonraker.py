"""Klipper printers through Moonraker: Voron, Creality with root access, QIDI, Sovol, Elegoo Neptune 4, Snapmaker U1..."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from printers import net
from printers.base import Link, Printer, State, number
from printers.net import PrinterError, Slow

OBJECTS = {"print_stats": ["state", "filename", "message", "print_duration", "info"],
           "virtual_sdcard": ["file_position", "file_size", "progress"],
           "heater_bed": ["temperature", "target"], "extruder": ["temperature", "target"]}


CHECK = "gcode_macro CELEAU_CHECK"         # pause of CeleauGuard, while a part is being weighed


class Moonraker(Printer):
    PORT = 7125
    EMERGENCY = True

    def __init__(self, link: Link, timeout: float = 6.0):
        super().__init__(link, timeout)
        key = link.key.strip()
        self.http = net.Http(self.host, self.port, timeout, lambda: {"X-Api-Key": key} if key else {})

    @staticmethod
    def _answer(status: int, raw: bytes):
        data = net.read_json(raw)
        if status in (401, 403):
            raise PrinterError("The printer refuses the connection: check the API key")
        if status >= 400:
            error = data.get("error") if isinstance(data, dict) else None
            text = error.get("message") if isinstance(error, dict) else None
            raise PrinterError(str(text or f"The printer answered with the error {status}"))
        if data is None:
            raise PrinterError("This address does not answer like Moonraker")
        return data["result"] if isinstance(data, dict) and "result" in data else data

    def call(self, method: str, path: str, body: dict | None = None):
        status, _h, raw = self.http.ask(method, path, body)
        return self._answer(status, raw)

    def status(self) -> State:
        data = self.call("POST", "/printer/objects/query", {"objects": OBJECTS})
        if not isinstance(data, dict) or not isinstance(data.get("status"), dict):
            raise PrinterError("This address does not answer like Moonraker")
        s = data["status"]
        stats, card, nozzle, bed = (s.get(k) or {} for k in ("print_stats", "virtual_sdcard", "extruder", "heater_bed"))
        info = stats.get("info") or {}
        return State(stats.get("state") or "standby", stats.get("filename") or "", stats.get("message") or "",
                     progress=number(card.get("progress")), position=card.get("file_position") or 0, size=card.get("file_size"),
                     elapsed=number(stats.get("print_duration")), layer=info.get("current_layer"), layers=info.get("total_layer"),
                     nozzle=number(nozzle.get("temperature")), nozzle_target=number(nozzle.get("target")),
                     bed=number(bed.get("temperature")), bed_target=number(bed.get("target")))

    def patient(self, path: str) -> None:
        """These run a macro of the user, that may park the head or heat for longer than a request waits: the state tells the rest."""
        try:
            self.call("POST", path)
        except Slow:
            pass

    def pause(self) -> None:
        self.patient("/printer/print/pause")

    def resume(self) -> None:
        self.patient("/printer/print/resume")

    def cancel(self) -> None:
        self.patient("/printer/print/cancel")

    def emergency(self) -> None:
        self.patient("/printer/emergency_stop")

    def objects(self) -> list[str]:
        data = self.call("GET", "/printer/objects/list")
        return [str(o) for o in (data.get("objects") if isinstance(data, dict) else None) or []]

    def query(self, objects: dict) -> dict:
        data = self.call("POST", "/printer/objects/query", {"objects": objects})
        return (data.get("status") if isinstance(data, dict) else None) or {}

    def script(self, text: str) -> bool:
        """G-code typed or chosen by the user. False: still running. Klipper only answers once it is done, which may take minutes."""
        try:
            self.call("POST", "/printer/gcode/script", {"script": text})
        except Slow:
            return False
        return True

    def bed_seen(self, part: int) -> bool:
        """The camera saw the bed empty after this part: goes on, unless CeleauGuard waits for its scale. Then it is told, and decides."""
        check = self.query({CHECK: None}).get(CHECK) if CHECK in self.objects() else None
        if check and check.get("waiting") and int(check.get("part") or 0) == part:
            self.script(f"SET_GCODE_VARIABLE MACRO=CELEAU_CHECK VARIABLE=camera VALUE={int(part)}")
            return False
        self.resume()
        return True

    def start(self, name: str, slots=None) -> None:
        self.call("POST", f"/printer/print/start?filename={quote(name)}")

    def cameras(self) -> list[dict]:
        """Cameras declared in Moonraker (by Mainsail, Fluidd or moonraker.conf) and switched on."""
        data = self.call("GET", "/server/webcams/list")
        found = data.get("webcams") if isinstance(data, dict) else None
        return [c for c in found or [] if isinstance(c, dict) and c.get("enabled", True)]

    def picture(self, camera: dict) -> bytes:
        """One picture. The API key is never sent to a camera."""
        still, stream = camera.get("snapshot_url") or "", camera.get("stream_url") or ""
        if not still and not (stream and "mjpeg" in str(camera.get("service") or "").lower()):
            raise PrinterError("This camera gives no still picture: add its snapshot address in Mainsail or Fluidd")
        # A relative address is served by the web interface (80), sometimes by Moonraker's own port.
        return net.picture(still or stream, self.host, (80, self.port), self.timeout)

    def upload(self, path: Path, progress=None) -> str:
        status, _h, raw = self.http.form("/server/files/upload", path, "file", {"root": "gcodes"}, progress=progress)
        data = self._answer(status, raw)
        item = data.get("item") if isinstance(data, dict) else None
        return item.get("path", Path(path).name) if isinstance(item, dict) else Path(path).name
