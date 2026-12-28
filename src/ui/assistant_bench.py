"""Carries out the tools of an AI in the open window, so that the user sees everything on the screen.

The tools run in the threads of the server; whatever touches the project or the window is done by ``ui()``, in the thread of the
interface. Nothing here can do more than the buttons: same checks before slicing, same doubts before a print.
"""

from __future__ import annotations

import base64
import concurrent.futures
import copy
import datetime
import json
import secrets
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication

import app_info
import assistant
import extras
import gcode_meta
import printers
import settings
from assistant import drawing, guide, server
from slicer import eject, engine, job, mesh_io, profiles, schema, split, usage
from slicer.mesh_io import EXTENSIONS
from slicer.project import Item
from ui import i18n
from ui.dialogs import Dialog
from ui.widgets import label

WAIT_S = 25                 # a client may give up after a minute: a longer work is followed with check_print
AGREE_S = 600
MANY = 20_000               # files looked at in the folders
BLOCKING = ("outside the bed", "overlaps another object", "the printer stops at", "above the ejection limit", "nothing would be printed", "in the zone where nothing is printed",
            "keep a single object")
WORKING = ("measuring", "slicing", "sending")


class Say(Exception):
    """Something to tell the AI: what is missing, or why not."""


@dataclass
class Print:
    """What an AI prepared."""
    id: str
    plate: str = ""                         # id of the plate
    client: str = ""
    phase: str = "measuring"                # then slicing, ready, problem, failed, waiting_for_user, refused, sending, sent, not_sent
    text: str = ""                          # what went wrong
    key: str = ""                           # what was sliced: a plate changed since then is not started
    parts: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    link: str = ""
    file: str = ""                          # its name on the printer
    sent: float = 0.0
    lost: list = field(default_factory=list)    # prints prepared before that this one threw away
    gone: str = ""                          # why its plate is not there any more, when it is not the user


def words(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


class Bench(QObject):
    _post = Signal(object)
    acted = Signal(str, str)                # client, tool
    message = Signal(str)

    def __init__(self, window):
        super().__init__(window)
        self.w = window
        self.one = threading.Lock()         # one change of the plates at a time
        self.prints: dict[str, Print] = {}
        self.upload_link = None             # set by the page: () -> address
        self.closing = False
        self._dialog: Dialog | None = None
        self._post.connect(self._do, Qt.ConnectionType.QueuedConnection)
        window.ws.failed.connect(self._failed)

    # ------------------------------------------------------------ between the threads
    def _do(self, order) -> None:
        work, answer = order
        if not answer.set_running_or_notify_cancel():
            return
        try:
            answer.set_result(work())
        except BaseException as exc:        # noqa: BLE001 - given back to the thread that asked
            answer.set_exception(exc)

    def ui(self, work, wait: float = 40.0):
        """Result of ``work()``, done by the interface."""
        if self.closing:
            raise Say("CeleauSlicer is closing")
        if threading.current_thread() is threading.main_thread():
            return work()
        answer = concurrent.futures.Future()
        self._post.emit((work, answer))
        try:
            return answer.result(wait)
        except concurrent.futures.TimeoutError:
            answer.cancel()
            raise Say("CeleauSlicer is busy: try again in a moment") from None

    def until(self, done, seconds: float = WAIT_S) -> bool:
        end = time.monotonic() + seconds
        while not (ok := self.ui(done)) and time.monotonic() < end and not self.closing:
            time.sleep(0.12)
        return ok

    def call(self, name: str, arguments: dict, client: str = "", files: dict[str, Path] | None = None) -> dict:
        """Result of a tool in the form of the protocol. ``files``: models that the user pointed at himself."""
        client = assistant.known_as(client)
        self.acted.emit(client, name)
        try:
            work = getattr(self, f"_t_{name}")
            out = work(arguments, client, files) if name == "prepare_print" else work(arguments, client)
        except (Say, drawing.DrawingError) as exc:
            return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        except Exception as exc:            # noqa: BLE001 - the AI must know that it failed, whatever it is
            return {"content": [{"type": "text", "text": f"CeleauSlicer stopped on an internal error ({type(exc).__name__}). Call get_status before trying again."}], "isError": True}
        if isinstance(out, dict) and "image" in out:
            return {"content": [{"type": "image", "data": base64.b64encode(out["image"]).decode(), "mimeType": out["mime"]}, {"type": "text", "text": out["text"]}]}
        return {"content": [{"type": "text", "text": out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)}]}

    def _ready_to_change(self) -> None:
        window = QApplication.activeModalWidget()
        if window is not None and getattr(window, "YIELDS", False):
            window.reject()
        elif window is not None and window is not self._dialog:
            raise Say("A window is open in CeleauSlicer and waits for the user. Ask them to finish with it or close it, then try again")

    # ------------------------------------------------------------ what there is
    def _t_get_guide(self, _a, _c) -> str:
        return guide.context(tools=True)

    def status(self) -> dict:
        ws, level = self.w.ws, assistant.load().level
        c, sessions = ws.project.config["printer"], self.w.printer_page.sessions.values()
        return {
            "application": f"{app_info.NAME} {app_info.VERSION}", "language_of_the_window": i18n.language,
            "you_may": {"prepare": "prepare and slice. The user starts the prints on the Printer page.",
                        "ask": "prepare and slice, and ask for a start: the user agrees in a window on the computer.",
                        "direct": "prepare, slice and start, after the user said yes in the conversation."}[level],
            "printer": {"profile": ws.project.presets["printer"], "bed_mm": [c["bed_x"], c["bed_y"], c["bed_z"]], "nozzle_mm": c["nozzle_diameter"],
                        "profiles": profiles.names("printer")},
            "filament": ws.project.presets["filament"],
            "filaments": [{"name": n, "material": profiles.get("filament", n)["filament_type"]} for n in profiles.names("filament")],
            "connected_printers": [self._machine(s) for s in sessions if s.connected],
            "saved_printers_not_connected": [s.link.name for s in sessions if not s.connected],
        }

    @staticmethod
    def _clean(s, text: str) -> str:
        """Messages of the printers may hold their address."""
        for secret in (s.link.host, s.link.key, s.link.serial, s.driver.host if s.driver else ""):
            if secret and len(secret) > 3:
                text = text.replace(secret, "…")
        return text[:300]

    def _machine(self, s) -> dict:
        if not s.ready:
            return {"name": s.link.name, "state": "not answering" if s.error else "connecting", "message": self._clean(s, s.error)}
        q = s.state
        out = {"name": s.link.name, "state": q.state, "nozzle_c": q.nozzle, "bed_c": q.bed}
        if q.state in printers.BUSY and q.file:
            out |= {"file": q.file, "progress_percent": round(100 * q.progress) if q.progress is not None else None,
                    "time_left": gcode_meta.format_duration(q.remaining) if q.remaining else None}
        if q.message:
            out["message_of_the_printer"] = self._clean(s, q.message)
        if q.slots:
            out["loaded_filaments"] = [{"place": k.name, "material": k.type, "color": k.color, "left_percent": k.left} for k in q.slots]
        return out

    def _t_get_status(self, _a, _c) -> dict:
        return self.ui(self.status)

    # ------------------------------------------------------------ models
    @staticmethod
    def folders() -> list[Path]:
        return assistant.folders(assistant.load())

    def _t_find_models(self, a, _c) -> dict:
        wanted, found, seen, end = words(a.get("search", "")).split(), [], 0, time.monotonic() + 8
        for root in self.folders():
            todo = [(root, 0)]
            while todo and seen < MANY and time.monotonic() < end:
                folder, depth = todo.pop()
                try:
                    entries = list(folder.iterdir())
                except OSError:
                    continue
                for p in entries:
                    seen += 1
                    if p.name.startswith(".") or p.is_symlink():
                        continue
                    if p.is_dir():
                        if depth < 6:
                            todo.append((p, depth + 1))
                    elif p.suffix.lower() in EXTENSIONS and all(w in words(p.relative_to(root).as_posix()) for w in wanted):
                        try:
                            st = p.stat()
                        except OSError:
                            continue
                        found.append((st.st_mtime, {"model": p.relative_to(root).as_posix(), "folder": root.name, "size_mb": round(st.st_size / 1e6, 2),
                                                    "modified": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")}))
        found.sort(key=lambda f: -f[0])
        out = {"models": [f for _t, f in found[:30]], "found": len(found)}
        if not found:
            out["message"] = (f"Nothing in the folders allowed ({', '.join(f.name for f in self.folders())}). The user can put the file there, or allow another folder in Settings, "
                              "“Print by talking to an AI”.")
        return out

    def _resolve(self, name: str) -> Path:
        """File of a model, never outside the folders that the user allowed."""
        p, found = Path(name), []
        for root in self.folders():
            q = (p if p.is_absolute() else root / p).resolve()
            if q.is_relative_to(root.resolve()) and q.suffix.lower() in EXTENSIONS and q.is_file():
                found.append(q)
        if not found:
            raise Say(f"“{name}” is not in the folders that the user allowed. Call find_models to see what is there")
        return found[0]

    def _t_draw_model(self, a, _c) -> dict:
        if not mesh_io.step_available():
            raise Say("This installation cannot draw parts: the STEP library is missing")
        folder = assistant.home_folder()
        folder.mkdir(parents=True, exist_ok=True)
        path = server.free_path(folder / (server.safe_name(f"{a['name']}.step") or "part.step"))
        size, low, volume, n = drawing.make(a["solids"], path)
        out = {"model": path.name, "size_mm": size, "volume_cm3": round(volume / 1000, 2), "lowest_point_z_mm": low}
        if n > 1:
            out["warning"] = f"It is made of {n} separate pieces: they do not hold together. Let the solids overlap"
        out["next"] = "Tell the user these dimensions, then prepare_print. 'see' shows the prepared plate."
        return out

    def _t_get_upload_link(self, _a, _c) -> dict:
        if self.upload_link is None:
            raise Say("Not available")
        address = self.upload_link()
        here = address.startswith("http://")
        return {"link": address, "minutes": 30, "next": "Give this link to the user. " + (
            "It only opens on the computer where CeleauSlicer runs: no public address is set in its settings." if here else "It opens on their phone.") +
            f" The file goes into the folder {assistant.home_folder().name}, then find_models shows it."}

    # ------------------------------------------------------------ settings
    def _t_find_settings(self, a, _c) -> dict:
        wanted, out, more, others = words(a["search"]).split(), [], 0, []
        config = self.ui(lambda: {k: dict(v) for k, v in self.w.ws.project.config.items()})
        for s in schema.SETTINGS:
            if not all(w in words(f"{s.key} {s.label} {s.tip} {s.group}") for w in wanted):
                continue
            if not self._allowed(s.key):
                others.append(f"{s.label} ({s.group})")
                continue
            if len(out) == 15:
                more += 1
                continue
            one = {"name": s.key, "label": s.label, "about": s.tip, "now": config[s.scope][s.key]}
            if s.choices:
                one["choices"] = [c[0] for c in s.choices]
            elif s.kind in ("int", "float"):
                one |= {"unit": s.unit, "from": s.lo, "to": s.hi}
            out.append(one)
        if others and not out:
            return {"settings": [], "message": f"These belong to the printer, the filament or the whole series, not to a part: only the user changes them, in CeleauSlicer. {'; '.join(dict.fromkeys(others[:12]))}"}
        return {"settings": out, "more": more} if out else {"settings": [], "message": "Nothing with these words. Use one or two English words"}

    @staticmethod
    def _allowed(key: str) -> bool:
        """Settings of an object about the way it is printed: never the machine, its G-codes, nor the temperatures of the filament."""
        s = schema.BY_KEY.get(key)
        return s is not None and s.per_object and s.scope == schema.PROCESS and s.kind != "text"

    # ------------------------------------------------------------ preparing
    def _t_prepare_print(self, a, client, files=None) -> dict:
        read, given = {}, []
        for k, part in enumerate(a["parts"]):
            path = (files or {}).get(part["model"]) or self._resolve(part["model"])
            values = {}
            for key, value in part.get("settings", {}).items():
                if not self._allowed(key):
                    raise Say(f"parts[{k}].settings: “{key}” is not a setting that can be given to a part. find_settings lists them")
                try:
                    values[key] = schema.coerce(key, value)
                except ValueError as exc:
                    raise Say(f"parts[{k}].settings.{key}: {exc}") from None
            if path not in read:
                try:
                    read[path] = mesh_io.read(path)
                except mesh_io.ModelError as exc:
                    raise Say(f"{path.name}: {exc}") from None
            given.append((part, path, values))
        if not self.one.acquire(timeout=WAIT_S):
            raise Say("Another print is being prepared: try again in a moment")
        try:
            p = Print(secrets.token_hex(4), client=client)
            items = self.ui(lambda: self._place(a, p, given, read))
            self.message.emit(f"{client or 'An AI'} prepares a print")
            threading.Thread(target=self._work, args=(p, items), daemon=True).start()
        except BaseException:
            self.one.release()
            raise
        end = time.monotonic() + WAIT_S
        while p.phase in ("measuring", "slicing") and time.monotonic() < end:
            time.sleep(0.1)
        return self.ui(lambda: self.report(p))

    def _place(self, a, p: Print, given, read) -> list[tuple[str, dict, dict]]:
        """New plate with the parts, in the interface."""
        w, ws = self.w, self.w.ws
        self._ready_to_change()
        if ws.busy:
            raise Say("CeleauSlicer is slicing: try again in a moment")
        if not ws.has_printer:
            raise Say("No printer is described in CeleauSlicer yet. The user has to do it once, on the Prepare page")
        if (old := self.prints.get(a.get("replaces", ""))) is not None and old.phase in ("waiting_for_user", "sending"):
            raise Say("This print is being started: it cannot be replaced")
        if a.get("replaces") and old is None:
            raise Say("replaces: unknown print_id")
        wanted = {"printer": a.get("printer_profile"), "filament": a.get("filament")}
        for scope, name in wanted.items():
            if name and name not in profiles.names(scope):
                raise Say(f"No {scope} profile is called “{name}”. There are: {', '.join(profiles.names(scope))}")
        change = {s: n for s, n in wanted.items() if n and n != ws.project.presets[s]}
        mine = {q.plate for q in self.prints.values()}
        others = [q for q in ws.project.plates if (q.items or q.external) and q.id not in mine]
        if change and others:
            raise Say(f"The series open in CeleauSlicer is printed with {ws.project.presets['printer']} and {ws.project.presets['filament']}, and holds plates of the user. "
                      "Ask the user to save it and to open a new one, then try again")
        if change and any(q.items for q in ws.project.plates):
            p.lost = [q.id for q in self.prints.values() if q is not old and q.phase != "sent" and self._plate(q) is not None and self._plate(q).items]
            for ident in p.lost:
                self.prints[ident].gone = "It was removed when another print was prepared with another filament or printer. Prepare it again if it is still wanted"
            ws.new()                                # only plates that an AI had prepared
        for scope, name in change.items():
            ws.set_preset(scope, name)
        if old is not None:
            at = next((k for k, q in enumerate(ws.project.plates) if q.id == old.plate), None)
            if at is not None:
                ws.set_current(at)
                ws.plate.items, ws.plate.gcode, ws.plate.sliced_key = [], None, None
                ws.selection = set()
            self.prints.pop(old.id)
        if ws.plate.items or ws.plate.external or ws.plate.overrides:
            free = next((k for k, q in enumerate(ws.project.plates) if not q.items and not q.external and not q.overrides), None)
            ws.set_current(free) if free is not None else ws.add_plate()
        plate, out = ws.plate, []
        for part, path, values in given:
            for m in read[path]:
                box = m.triangles.reshape(-1, 3)
                item = Item(m.name, ws.project.add_mesh(m.triangles), [[0.0, 0.0]] * part.get("copies", 1), origin=[round(float(v), 4) for v in (box.min(0) + box.max(0)) / 2])
                item.scale = [part.get("scale_percent", 100) / 100] * 3
                item.rotation = [float(v) for v in part.get("turn", (0, 0, 0))]
                item.use = part["use"]
                plate.items.append(item)
                out.append((item.id, part, values))
        plate.name, first = "", plate.items[0].name
        plate.name = ws._free_name(first if len(plate.items) == 1 else i18n.tr(f"{first} and {len(plate.items) - 1} more"))
        p.plate = plate.id
        self.prints[p.id] = p
        w.prepare_page.simple._seen |= {i.id for i in plate.items}
        ws.project.arrange(plate)
        ws.commit()
        w.show_page(0)
        w.prepare_page.view.home()
        return out

    def _plate(self, p: Print):
        return next((q for q in self.w.ws.project.plates if q.id == p.plate), None)

    def _work(self, p: Print, wanted) -> None:
        """Measures the parts, decides, slices. In its own thread; ``one`` is held until the end."""
        try:
            project = self.ui(lambda: self.w.ws.project.snapshot())
            items = {i.id: i for q in project.plates if q.id == p.plate for i in q.items}
            found = {}
            for ident, part, _values in wanted:
                item = items[ident]
                if part.get("lay_down"):
                    project.auto_orient(item)
                shape = usage.look(project.geometry(item), *eject.footprint(project, item))
                better = None
                if shape.needs_support:
                    other = usage.turned(project, item)
                    better = usage.look(project.geometry(other), *eject.footprint(project, other))
                found[ident] = (shape, better, copy.deepcopy(item.base), list(item.rotation))
            self.ui(lambda: self._decide(p, wanted, found))
            if p.phase == "slicing":
                while self.ui(lambda: self.w.ws.busy) and not self.closing:
                    time.sleep(0.1)
                self.ui(lambda: self._sliced(p))
        except Say as exc:
            p.phase, p.text = "failed", str(exc)
        except Exception as exc:                    # noqa: BLE001 - told to the AI
            p.phase, p.text = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            self.one.release()

    def _decide(self, p: Print, wanted, found) -> None:
        ws, plate = self.w.ws, self._plate(p)
        if plate is None or {i.id for i in plate.items} != {w[0] for w in wanted}:
            p.phase, p.text = "failed", "The plate was changed on the computer meanwhile"
            return
        by_id = {i.id: i for i in plate.items}
        for ident, part, _values in wanted:
            by_id[ident].base, by_id[ident].rotation = found[ident][2], found[ident][3]
        rows = []
        for ident, part, values in wanted:
            item, shape, better = by_id[ident], *found[ident][:2]
            d = usage.decide(ws.project, plate, item, part["use"], shape, better)
            usage.apply(item, d, part["use"])
            item.overrides.update(values)
            rows.append((ident, part["use"], d, values))
        p.parts = rows
        if not ws.project.arrange(plate):
            large = [i.name for i in plate.items if not split.fits(ws.project.size(i), split.room(ws.project.plate_config(plate), 0.0))]
            p.problems = [f"{large[0]} is larger than the bed: a smaller scale_percent, or the user cuts it on the computer (page Prepare, menu More, “Cut to fit the bed…”)" if large else
                          "The parts do not fit on the bed: fewer copies, or two prints"]
        ws.commit()
        p.problems = list(dict.fromkeys(p.problems + ws.project.problems(plate)))
        if any(b in t for t in p.problems for b in (*BLOCKING, "do not fit on the bed", "larger than the bed")):
            p.phase = "problem"
            return
        p.phase = "slicing"
        ws.slice([plate])

    def _failed(self, _title: str, text: str) -> None:
        for p in self.prints.values():
            if p.phase == "slicing":
                p.text = text

    def _sliced(self, p: Print) -> None:
        plate = self._plate(p)
        if plate is not None and plate.gcode is not None and self.w.ws.project.is_current(plate):
            p.phase, p.key = "ready", plate.sliced_key
            if self.w.ws.plate is plate:
                self.w.show_page(1)
        else:
            p.phase, p.text = "failed", p.text or "The slicing was stopped on the computer"

    # ------------------------------------------------------------ saying where it is
    def report(self, p: Print) -> dict:
        ws, plate = self.w.ws, self._plate(p)
        if plate is None and p.phase != "sent":     # what the printer does is told even without the plate
            return {"print_id": p.id, "state": "gone", "message": p.gone or "This plate was removed on the computer. Prepare it again if it is still wanted"}
        out = {"print_id": p.id, "state": "working" if p.phase in WORKING else p.phase, "printer_profile": ws.project.presets["printer"], "filament": ws.project.presets["filament"]}
        if p.phase in ("ready", "refused", "not_sent") and (not ws.project.is_current(plate) or plate.sliced_key != p.key):
            return out | {"state": "changed", "message": "The plate was changed on the computer since it was prepared. Prepare it again, or let the user start it"}
        by_id, started = {i.id: i for i in plate.items} if plate is not None else {}, p.phase in ("sent", "sending", "waiting_for_user")
        out["parts"] = []
        for ident, use, d, asked in [] if started else p.parts:
            if (item := by_id.get(ident)) is None:
                continue
            c = ws.project.item_config(plate, item)
            one = {"name": item.name, "use": use, "copies": len(item.copies), "size_mm": [round(float(v), 1) for v in ws.project.size(item)], "layer_mm": c["layer_height"],
                   "supports": bool(c["support_enable"]), "decided": [f"{a}: {b}" for key, (a, b) in zip(d.about, d.why) if key not in asked], "tell_the_user": list(d.advice)}
            if asked:
                one["as_asked"] = {k: c[k] for k in asked}
            if d.turn:
                one["needs_no_support_if_turned"] = True
            out["parts"].append(one)
        if started:                                  # already said: only what changes
            out["parts"] = [i.name for i in by_id.values()]
        r = ws.result(plate) if plate is not None else None
        if r is not None and p.phase not in ("measuring", "slicing", "problem", "failed"):
            c = ws.project.plate_config(plate)
            out |= {"time": gcode_meta.format_duration(r.time_s), "filament_g": round(job.grams(c, r.filament_mm), 1), "layers": len(r.layers)}
            if not started:
                out["ends_if_started_now"] = (datetime.datetime.now() + datetime.timedelta(seconds=r.time_s)).strftime("%Y-%m-%d %H:%M")
            price = settings.load_options().get("filament_price_per_kg")
            if price:
                out["filament_cost_eur"] = round(out["filament_g"] / 1000 * price, 2)
            warnings = [t for t in p.problems]
            if extras.on("print_check"):
                warnings += [t for t, _z in extras.ALL["print_check"].findings(ws.project, plate, r)][:8]
            if r.damaged:
                warnings.append(f"{', '.join(r.damaged)}: damaged model, repaired while slicing. The user should look at the preview")
            out["warnings"] = warnings
        if p.lost and not started:
            out["removed_prints"] = p.lost
            out["about_them"] = "A series has one printer and one set of filaments: these prints, prepared before with others, are gone. Save or start a print before preparing the next one with another filament"
        if p.phase == "problem":
            out["problems"] = p.problems
        if p.phase in ("failed", "not_sent") and p.text:
            out["message"] = p.text
        out["next"] = {
            "measuring": "Call check_print again in a few seconds", "slicing": "Call check_print again in a few seconds", "sending": "Call check_print again in a few seconds",
            "problem": "Not sliced. Tell the user, then prepare it again with 'replaces'", "failed": "Tell the user what happened",
            "ready": "Tell the user the time, the grams and the warnings. Before start_print, ask whether the bed is empty and clean and whether this filament is loaded",
            "waiting_for_user": "A window on the computer waits for the agreement of the user. Tell them, then call check_print",
            "refused": "The user refused on the computer. Ask what to change", "not_sent": "Nothing was started. Tell the user", "sent": ""}[p.phase]
        if p.phase == "sent":
            s = self.w.printer_page.sessions.get(p.link)
            if s is not None and s.connected:
                out["printer"], ours = self._machine(s), s.ready and Path(s.state.file).stem == Path(p.file).stem
                out["state"] = out["printer"]["state"]
                if not ours and time.monotonic() - p.sent < 90:      # it takes a moment to say so
                    out["state"], out["next"] = "starting", "Call check_print again in ten seconds"
                elif not ours:
                    out["message"] = "The printer does not show this file: its state may be about something else"
            else:
                out["message"] = "It was started. The printer is not connected any more: its state is not known"
        return out

    def _known(self, a) -> Print:
        p = self.prints.get(a.get("print_id", ""))
        if p is None:
            raise Say("Unknown print_id: CeleauSlicer was closed since, or it was replaced. Prepare the print again")
        return p

    def _t_check_print(self, a, _c) -> dict:
        p = self._known(a)
        end = time.monotonic() + (WAIT_S if p.phase in WORKING else 6 if p.phase == "waiting_for_user" else 0)
        before = p.phase
        while p.phase == before and time.monotonic() < end:
            time.sleep(0.15)
        return self.ui(lambda: self.report(p))

    # ------------------------------------------------------------ pictures
    def _t_see(self, a, _c) -> dict:
        if a["what"] == "camera":
            s = self._session(a, connect=False)
            driver, cameras = s.driver, s.cameras
            try:
                if cameras is None:
                    cameras = driver.cameras()
                if not cameras:
                    raise Say(f"{s.link.name} gives no picture")
                from ui.printer_page import upright
                raw = driver.picture(cameras[0])
                return {"image": self.ui(lambda: _jpeg(upright(raw, cameras[0]))), "mime": "image/jpeg",
                        "text": f"Camera of {s.link.name}, now. It does not replace the answer of the user about the bed."}
            except printers.PrinterError as exc:
                raise Say(self._clean(s, str(exc))) from None
        if not a.get("print_id"):
            if not self.prints:
                raise Say("No print is prepared")
            a = {"print_id": list(self.prints)[-1]}         # the last one
        p = self._known(a)

        def parts():
            plate = self._plate(p)
            if plate is None or not plate.items:
                raise Say("This plate was removed on the computer")
            import numpy as np
            project = self.w.ws.project
            return np.concatenate([project.geometry(i) + np.array([x, y, 0], np.float32) for i in plate.items if i.kind == "part" for x, y in i.copies])
        return {"image": engine.picture(self.ui(parts), 720), "mime": "image/png", "text": "The parts as they will be laid on the bed, seen from the front, above."}

    # ------------------------------------------------------------ the printer
    def _session(self, a, connect: bool = True):
        """The printer that is meant, connected if the user had saved it."""
        page = self.w.printer_page

        def choose():
            every = list(page.sessions.values())
            if not every:
                raise Say("No printer is connected to CeleauSlicer. The user adds it on the Printer page; or save_print writes the G-code for a card")
            wanted = a.get("printer")
            if wanted:
                every = [s for s in every if s.link.name == wanted]
                if not every:
                    raise Say(f"No printer is called “{wanted}”. There are: {', '.join(s.link.name for s in page.sessions.values())}")
            on = [s for s in every if s.connected] or every
            if len(on) > 1:
                raise Say(f"Several printers: ask the user which one, and give its name. {', '.join(s.link.name for s in on)}")
            s = on[0]
            if not s.connected:
                if not connect:
                    raise Say(f"{s.link.name} is not connected. The user connects it on the Printer page")
                try:
                    s.open()
                except printers.PrinterError as exc:
                    raise Say(self._clean(s, str(exc))) from None
            return s
        s = self.ui(choose)
        if not self.until(lambda: s.ready or bool(s.error), 12) or not s.ready:
            raise Say(f"{s.link.name} does not answer. {self._clean(s, s.error)}")
        return s

    def _t_start_print(self, a, client) -> dict:
        p, config = self._known(a), assistant.load()
        if not (a["user_says_bed_is_empty"] and a["user_says_filament_is_loaded"]):
            raise Say("Ask the user, for this print: is the bed empty and clean, and is the right filament loaded? Start only after a yes to both")
        if p.phase in ("sent", "sending", "waiting_for_user"):
            return self.ui(lambda: self.report(p))
        state = self.ui(lambda: self.report(p))["state"]
        if state not in ("ready", "refused", "not_sent"):
            raise Say(f"This print cannot start: its state is “{state}”")
        if config.level == "prepare":
            self.ui(lambda: self.w._to_printer(self._file(p)))
            return {"print_id": p.id, "state": "ready", "message": "The user chose to start the prints on the computer: it waits on the Printer page of CeleauSlicer. Tell them"}
        s = self._session(a)
        self.ui(lambda: self._begin(p, s, client, config))
        end = time.monotonic() + WAIT_S
        while p.phase in ("sending", "waiting_for_user") and time.monotonic() < end:
            time.sleep(0.15)
        return self.ui(lambda: self.report(p))

    def _file(self, p: Print) -> Path:
        plate, w = self._plate(p), self.w
        folder = w._work.parent / f"{w._work.name}-plate"
        folder.mkdir(exist_ok=True)
        path = folder / f"{server.safe_name(plate.name + '.stl')[:-4] or 'print'}.gcode"
        path.write_text(plate.gcode, encoding="utf-8", newline="\n")
        return path

    def _begin(self, p: Print, s, client: str, config) -> None:
        import bambu_file
        page = self.w.printer_page
        self._ready_to_change()
        if not s.free:
            raise Say(f"{s.link.name} is not free: {s.state.state if s.ready else 'it does not answer'}")
        if self._dialog is not None:
            raise Say("Another start is waiting for the user on the computer")
        if not s.driver.CAN_START:
            raise Say(f"{s.link.name} cannot be started from here")
        path = self._file(p)
        try:
            slots = page.route(bambu_file.filaments(path), s.state.slots)
            doubts = page._doubts(s, slots, path)
        except ValueError as exc:
            raise Say(str(exc)) from None
        pair = [self.w.ws.project.presets["printer"], s.link.id]
        p.link, p.file = s.link.id, path.name
        if config.level == "direct" and not doubts and pair in config.pairs:
            self._go(p, s, path, slots)
            return
        r = self.report(p)
        dlg = self._dialog = Dialog(self.w, "Start this print?", "printer", width=520)
        dlg.body.addWidget(label(f"{client or 'An AI'} asks to start a print", "Muted", wrap=True))
        name = label(path.stem, "Strong", wrap=True)
        name.setProperty("raw", True)
        dlg.body.addWidget(name)
        for text in (f"On {s.link.name}, sliced for {pair[0]}", f"{r.get('time', '—')}, {r.get('filament_g', 0):g} g of {self.w.ws.project.presets['filament']}",
                     *r.get("warnings", []), *doubts):
            dlg.body.addWidget(label(text, wrap=True))
        dlg.body.addWidget(label("The printer heats and moves at once. Check that the bed is empty and clean and that the right filament is loaded.", "Muted", wrap=True))
        dlg.add_button("no", "Refuse", "outlined")
        dlg.add_button("start", "Send and print", "filled")
        QTimer.singleShot(AGREE_S * 1000, dlg, dlg.reject)

        def end(_result) -> None:
            self._dialog = None
            if dlg.result_key != "start":
                p.phase = "refused"
                return
            now = assistant.load()
            if pair not in now.pairs:               # this file for this machine: seen once by the user
                now.pairs.append(pair)
                assistant.save(now)
            if not s.free or self.report(p)["state"] in ("changed", "gone"):
                p.phase, p.text = "not_sent", "The printer or the plate changed meanwhile"
                return
            self._go(p, s, path, slots)
        dlg.finished.connect(end)
        p.phase = "waiting_for_user"
        self.w.showNormal() if self.w.isMinimized() else None
        self.w.raise_()
        self.w.activateWindow()
        QApplication.alert(self.w)
        dlg.open()

    def _go(self, p: Print, s, path: Path, slots) -> None:
        page = self.w.printer_page
        p.phase, p.text = "sending", ""

        def then(name, error) -> None:
            if error is not None:
                p.phase, p.text = "not_sent", self._clean(s, str(error) or type(error).__name__)
                return
            p.phase, p.file, p.sent = "sent", Path(str(name)).name or p.file, time.monotonic()
            page.message.emit(f"{path.name} started")
            page.sent.emit(s, path, True, slots)
        page.set_file(path)
        s.send(path, True, slots, then)

    def _t_control_print(self, a, _c) -> dict:
        config, action = assistant.load(), a["action"]
        if config.level == "prepare":
            raise Say("The user keeps the printer for himself: he acts on the Printer page")
        s = self._session(a)
        state = self.ui(lambda: s.state.state)
        if state not in printers.BUSY:
            raise Say(f"Nothing is being printed on {s.link.name}: {state}")
        if action == "resume" and (state != "paused" or not s.driver.CAN_RESUME):
            raise Say(f"{s.link.name} cannot be resumed from here: {state}")
        if action == "resume" and config.level != "direct":
            raise Say("The user resumes the print on the computer or on the printer, after looking at it")
        if action == "pause" and state == "paused":
            return self.ui(lambda: self._machine(s))
        answer = {}

        def start():
            s.run(lambda _tick: {"pause": s.driver.pause, "resume": s.driver.resume, "stop": s.driver.cancel}[action](), lambda _r, e: answer.update(done=True, error=e))
        self.ui(start)
        self.until(lambda: "done" in answer)
        if answer.get("error") is not None:
            raise Say(f"The printer did not obey: {self._clean(s, str(answer['error']))}. Tell the user to act on the printer itself")
        time.sleep(1.0)
        self.ui(s.poll)
        self.until(lambda: not s.waiting, 6)
        return self.ui(lambda: {"asked": action, "printer": self._machine(s)})

    def _t_save_print(self, a, _c) -> dict:
        p = self._known(a)

        def save():
            state = self.report(p)["state"]
            if self._plate(p) is None or not p.key or state == "changed":
                raise Say(f"Nothing to save: the state is “{state}”")
            folder = assistant.home_folder()
            folder.mkdir(parents=True, exist_ok=True)
            target = server.free_path(folder / self._file(p).name)
            target.write_text(self._plate(p).gcode, encoding="utf-8", newline="\n")
            return target
        path = self.ui(save)
        return {"file": path.name, "folder": f"Documents/{path.parent.name}" if path.parent.parent.name == "Documents" else path.parent.name,
                "message": f"Made for {self.ui(lambda: self.w.ws.project.presets['printer'])} only: another machine could hit something with it"}

    # ------------------------------------------------------------
    def close(self) -> None:
        self.closing = True
        if self._dialog is not None:
            self._dialog.reject()


def _jpeg(image) -> bytes:
    if max(image.width(), image.height()) > 1024:
        image = image.scaled(1024, 1024, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "JPEG", 80)
    return bytes(buffer.data())
