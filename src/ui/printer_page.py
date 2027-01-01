"""Printer page: sends a series to one or several printers and follows its parts."""

from __future__ import annotations

import dataclasses
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import (
    QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QMenu, QProgressBar, QScrollArea, QVBoxLayout, QWidget,
)

import bambu_file
import gcode_meta
import jobs
import printers
import sequencer
import settings
from printers import Link, State
from slicer import multi
from ui import dialogs
from ui.filaments_box import swatch
from ui.i18n import tr
from ui.link_dialog import LinkDialog
from ui.tasks import Task
from ui.widgets import AppBar, Button, Card, Chip, Combo, MetricTile, Pill, Switch, label

STATES = {"standby": "Ready", "printing": "Printing", "paused": "Paused", "complete": "Finished",
          "cancelled": "Cancelled", "error": "Error", "busy": "Busy"}
EVERY_MS = 2000
PICTURE_MS, PICTURE_RETRY_MS = 1000, 10000
CONFIRM = ("is sent, then the printer heats and moves at once.\n\n"
           "Check that the bed is empty and clean, that the ejection path is free and that the right filament is loaded.")


def upright(raw: bytes, camera: dict) -> QImage:
    """Picture turned and mirrored as declared for the camera."""
    image = QImage.fromData(raw)
    if image.isNull():
        raise printers.PrinterError("The camera did not send a picture")
    turn = camera.get("rotation")
    if turn in (90, 180, 270):
        image = image.transformed(QTransform().rotate(turn))
    if camera.get("flip_horizontal") or camera.get("flip_vertical"):
        image = image.transformed(QTransform().scale(-1 if camera.get("flip_horizontal") else 1, -1 if camera.get("flip_vertical") else 1))
    return image


class Picture(QWidget):
    """The last picture, as large as the card allows."""

    def __init__(self):
        super().__init__()
        self.image: QImage | None = None
        self.setAccessibleName("Picture of the camera")

    def show_image(self, image: QImage | None) -> None:
        self.image = image
        self._fit()
        self.update()

    def _fit(self) -> None:
        h = 0 if self.image is None else min(420, round(self.width() * self.image.height() / max(1, self.image.width())))
        if self.height() != h:
            self.setFixedHeight(h)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self.image is None or self.height() < 2:
            return
        ratio = self.devicePixelRatioF()
        pix = QPixmap.fromImage(self.image.scaled(self.size() * ratio, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        pix.setDevicePixelRatio(ratio)
        painter = QPainter(self)
        painter.drawPixmap(round((self.width() - pix.width() / ratio) / 2), 0, pix)
        painter.end()


class Session(QObject):
    """One connected printer: its state is asked again and again, whatever the page shows."""
    changed = Signal()

    def __init__(self, page: "PrinterPage", link: Link):
        super().__init__(page)
        self.link, self.driver = link, None
        self.state: State | None = None
        self.error = ""
        self.sending: Task | None = None
        self.sent = 0.0
        self.cameras: list[dict] | None = None      # None: not asked yet
        self.last_key = self.ended_key = None
        self.waiting = False
        self.working: State | None = None           # last state of the print under way
        self._tasks: list[Task] = []
        self.timer = QTimer(self)
        self.timer.setInterval(EVERY_MS)
        self.timer.timeout.connect(self.poll)

    @property
    def connected(self) -> bool:
        return self.driver is not None

    @property
    def ready(self) -> bool:
        return self.connected and self.state is not None

    @property
    def free(self) -> bool:
        return self.ready and self.sending is None and self.state.state not in printers.BUSY

    def run(self, work, then, progress=None) -> Task:
        task, driver = Task(work, self), self.driver
        self._tasks.append(task)
        if progress:
            task.progress.connect(progress)

        def end(result, error):
            task.wait()
            if task in self._tasks:
                self._tasks.remove(task)
            task.deleteLater()
            if driver is self.driver:               # answers of an earlier connection are ignored
                then(result, error)
            elif not any(True for _t in self._tasks):
                driver.close()
        task.done.connect(end)
        task.start()
        return task

    def open(self) -> None:
        """Raises PrinterError when what was typed cannot be right."""
        self.close()
        self.driver = printers.make(self.link)
        self.state, self.error, self.cameras, self.waiting = None, "", None, False
        self.timer.start()
        self.poll()
        self.changed.emit()

    def close(self) -> None:
        self.timer.stop()
        old, self.driver, self.state, self.error, self.sending = self.driver, None, None, "", None
        if old is not None and not self._tasks:
            old.close()
        self.changed.emit()

    def finish(self) -> None:
        """The window is closing: waits for the requests under way."""
        driver = self.driver
        self.close()
        for t in list(self._tasks):
            t.stop = True
            t.wait()
        if driver is not None:
            driver.close()

    def poll(self) -> None:
        if self.waiting or not self.connected:
            return
        self.waiting = True
        driver = self.driver

        def then(state, error):
            self.waiting = False
            self.state = state
            self.error = "" if error is None else f"{error}. New attempt every {EVERY_MS // 1000} seconds."
            self.changed.emit()
        self.run(lambda _tick: driver.status(), then)

    def part(self) -> tuple[jobs.Job | None, int, bool]:
        """(record of the file, finished parts, exact)."""
        s = self.state
        job = jobs.find(s.file, s.size) if s is not None and s.file else None
        if job is None:
            return None, 0, False
        done, exact = (len(job.numbers), True) if s.state == "complete" else job.reached(s)
        return job, min(done, len(job.numbers)), exact

    def send(self, path: Path, start: bool, slots: dict[int, str], then) -> None:
        driver = self.driver

        def work(tick):
            with tempfile.TemporaryDirectory(prefix="celeauslicer-") as tmp:
                file = path
                if driver.SUFFIX != ".gcode":
                    codes = {k: s.code for k, key in slots.items() for s in (self.state.slots if self.state else []) if s.key == key and s.code}
                    file = bambu_file.write(Path(tmp) / f"{path.stem}{driver.SUFFIX}", path, codes)
                name = driver.upload(file, tick)
            if start:
                driver.start(name, slots)
            return name

        def end(name, error):
            self.sending = None
            then(name, error)
            self.changed.emit()
            self.poll()

        def step(f):
            self.sent = f
            self.changed.emit()
        self.sent = 0.0
        self.sending = self.run(work, end, step)
        self.changed.emit()


class LinkRow(QWidget):
    """A saved printer: a click shows it below."""
    chosen = Signal(str)

    def __init__(self, page: "PrinterPage", session: Session):
        super().__init__()
        self.session = session
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.name = Chip(session.link.name)
        self.name.setProperty("raw", True)
        self.name.setText(session.link.name)
        self.name.clicked.connect(lambda: self.chosen.emit(session.link.id))
        row.addWidget(self.name)
        row.addWidget(label(printers.BY_ID[session.link.kind].name, "Muted"))
        row.addStretch(1)
        self.text = label("", "Muted")
        row.addWidget(self.text)
        self.pill = Pill("Not connected")
        row.addWidget(self.pill)
        self.edit = Button("", "edit", "text")
        self.edit.setToolTip("Change this connection")
        self.edit.setAccessibleName("Change this connection")
        self.edit.clicked.connect(lambda: page.edit_link(session.link))
        row.addWidget(self.edit)
        self.link_btn = Button("Connect", None, "outlined")
        self.link_btn.clicked.connect(lambda: page.toggle(session))
        row.addWidget(self.link_btn)

    def show_state(self, current: bool) -> None:
        s = self.session
        self.name.setChecked(current)
        self.link_btn.setText("Disconnect" if s.connected else "Connect")
        self.edit.setEnabled(not s.connected)
        self.pill.set_state(STATES.get(s.state.state, s.state.state) if s.ready else "Connecting…" if s.connected else "Not connected", s.ready)
        text = ""
        if s.sending is not None:
            text = f"Sending {100 * s.sent:.0f} %"
        elif s.ready and s.state.state in ("printing", "paused"):
            job, done, exact = s.part()
            text = f"{100 * (s.state.progress or 0):.0f} %"
            if job is not None:
                text = f"{'' if exact else '≈ '}{job.numbers[min(done, len(job.numbers) - 1)]}/{job.total} · {text}"
        self.text.setText(text)


class PrinterPage(QWidget):
    message = Signal(str)
    remake_requested = Signal(str)          # part numbers
    ended = Signal(str, object, str, int)   # file, size, state, finished parts
    stopped = Signal(object, object)        # session, its last state: a print is over, whoever sent it
    sent = Signal(object, object, bool, dict)   # session, path, started, loaded filament of each filament

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.file: Path | None = None
        self.filaments: list[dict] = []
        saved, current = settings.load_printers()
        self.sessions: dict[str, Session] = {}
        self.current = current
        for p in saved:
            if p["kind"] in printers.BY_ID:
                self._add(Link(**p))

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        bar = AppBar("Printer")
        self.pill = Pill("Not connected")
        bar.actions.addWidget(self.pill)
        self.stop_btn = Button("Emergency stop", "warning", "filled")
        self.stop_btn.setToolTip("Cuts the motors and the heaters at once. Klipper must then be restarted. It needs the network: the switch of the machine is safer.")
        self.stop_btn.clicked.connect(self.emergency)
        self.stop_btn.hide()
        bar.actions.addWidget(self.stop_btn)
        root.addWidget(bar)
        inner = QWidget()
        col = self.col = QVBoxLayout(inner)
        col.setContentsMargins(24, 20, 24, 24)
        col.setSpacing(16)

        link = Card("Printers", "On your local network, without any cloud. The addresses and the codes stay on this computer: "
                    "they are never written in a series file.", "settings")
        self.rows_box = QVBoxLayout()
        self.rows_box.setSpacing(6)
        self.rows: dict[str, LinkRow] = {}
        link.body.addLayout(self.rows_box)
        row = QHBoxLayout()
        self.add_btn = Button("Add a printer", "plus", "outlined")
        self.add_btn.clicked.connect(lambda: self.edit_link(None))
        row.addWidget(self.add_btn)
        row.addStretch(1)
        self.tools = row                            # room for the features of src/extras
        link.body.addLayout(row)
        self.link_error = label("", "Muted", wrap=True)
        self.link_error.hide()
        link.body.addWidget(self.link_error)
        col.addWidget(link)

        now = Card("Current print", None, "clock")
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.part_tile = MetricTile("check", "Part")
        self.time_tile = MetricTile("clock", "Printing for")
        self.nozzle_tile = MetricTile("transition", "Nozzle")
        self.bed_tile = MetricTile("layers", "Bed")
        for t in (self.part_tile, self.time_tile, self.nozzle_tile, self.bed_tile):
            t.set_value("—")
            tiles.addWidget(t, 1)
        now.body.addLayout(tiles)
        self.file_label = label("No information yet", "Muted", wrap=True)
        now.body.addWidget(self.file_label)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        now.body.addWidget(self.bar)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.pause_btn = Button("Pause", None, "outlined")
        self.pause_btn.clicked.connect(self.pause)
        self.cancel_btn = Button("Stop the print", "close", "outlined")
        self.cancel_btn.clicked.connect(self.cancel)
        row.addWidget(self.pause_btn)
        row.addWidget(self.cancel_btn)
        row.addStretch(1)
        now.body.addLayout(row)
        col.addWidget(now)

        self.camera_card = Card("Camera", None, "camera")
        self.camera_choice = Combo()
        self.camera_choice.setProperty("raw", True)
        self.camera_choice.setAccessibleName("Camera")
        self.camera_choice.currentIndexChanged.connect(self._other_camera)
        self.camera_choice.hide()
        self.camera_card.body.addWidget(self.camera_choice)
        self.picture = Picture()
        self.camera_card.body.addWidget(self.picture)
        self.camera_text = label("", "Muted", wrap=True)
        self.camera_card.body.addWidget(self.camera_text)
        self.camera_card.hide()
        col.addWidget(self.camera_card)

        send = Card("Send a file", "Generate a series first, or choose a G-code file.", "generate")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.chosen = label("No file chosen", "Muted")
        row.addWidget(self.chosen, 1)
        choose = Button("Choose…", "folder", "outlined")
        choose.clicked.connect(self.choose)
        self.send_btn = Button("Send only", None, "outlined")
        self.send_btn.clicked.connect(lambda: self.send(False))
        self.print_btn = Button("Send and print", "generate", "filled")
        self.print_btn.clicked.connect(lambda: self.send(True))
        for b in (choose, self.send_btn, self.print_btn):
            row.addWidget(b)
        send.body.addLayout(row)
        self.routes_box = QWidget()                 # loaded filament for each filament of the file
        self.routes_grid = QGridLayout(self.routes_box)
        self.routes_grid.setContentsMargins(0, 0, 0, 0)
        self.routes_grid.setColumnStretch(2, 1)
        self.routes: list[Combo] = []
        self._routes_key = None
        send.body.addWidget(self.routes_box)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.send_more = row                        # room for the features of src/extras
        self.several_btn = Button("Send and print on several printers…", "copy", "text")
        self.several_btn.clicked.connect(self.send_several)
        row.addWidget(self.several_btn)
        self.bambu_btn = Button("Bambu Lab file…", None, "text")
        self.bambu_btn.setToolTip("To print from Bambu Connect, Bambu Studio, a card or a USB drive, without Developer Mode")
        self.bambu_btn.clicked.connect(self._bambu_menu)
        row.addWidget(self.bambu_btn)
        row.addStretch(1)
        send.body.addLayout(row)
        col.addWidget(send)

        again = Card("Print again", "After a failure or a check: only the parts listed here are generated, with the "
                     "same numbers. Remove from the list what is good, add what is not.", "restore")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.left = QLineEdit()
        self.left.setPlaceholderText("37-100, or 3, 12, 40-45")
        self.left.setAccessibleName("Parts to print again")
        row.addWidget(self.left, 1)
        self.again_btn = Button("Prepare these parts", "sequence", "outlined")
        self.again_btn.clicked.connect(lambda: self.remake_requested.emit(self.left.text().strip()))
        self.left.textChanged.connect(lambda t: self.again_btn.setEnabled(bool(t.strip())))
        self.again_btn.setEnabled(False)
        row.addWidget(self.again_btn)
        again.body.addLayout(row)
        self.left_label = label("", "Muted", wrap=True)
        self.left_label.hide()
        again.body.addWidget(self.left_label)
        col.addWidget(again)
        col.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        root.addWidget(area, 1)

        self._filming = False
        self._camera_of = None                      # driver whose cameras are listed
        self.camera_timer = QTimer(self)
        self.camera_timer.setSingleShot(True)
        self.camera_timer.timeout.connect(self.film)
        self._list_links()
        self._show()

    # ------------------------------------------------------------ connections
    @property
    def now(self) -> Session | None:
        return self.sessions.get(self.current)

    @property
    def ready(self) -> bool:
        return self.now is not None and self.now.ready

    def _add(self, link: Link) -> Session:
        s = self.sessions[link.id] = Session(self, link)
        s.changed.connect(lambda: self._changed(s))
        return s

    def _save(self) -> None:
        try:
            settings.save_printers([dataclasses.asdict(s.link) for s in self.sessions.values()], self.current)
        except OSError as exc:
            self.message.emit(str(exc))

    def _list_links(self) -> None:
        for w in self.rows.values():
            w.hide()
            w.deleteLater()
        self.rows = {}
        for key, s in self.sessions.items():
            w = self.rows[key] = LinkRow(self, s)
            w.chosen.connect(self.select)
            self.rows_box.addWidget(w)

    def set_link(self, link: Link) -> Session:
        """Adds a connection, or replaces the one with the same id, and shows it."""
        old = self.sessions.get(link.id)
        if old is not None:
            old.finish()
            old.link = link
        else:
            self._add(link)
        self.current = link.id
        self._save()
        self._list_links()
        self._show()
        return self.sessions[link.id]

    def edit_link(self, link: Link | None) -> None:
        dlg = LinkDialog(self.window(), link)
        dlg.exec()
        if dlg.result_key == "save":
            s = self.set_link(dlg.link)
            self.toggle(s)
        elif dlg.result_key == "delete" and dialogs.ask(self.window(), "Delete this connection?", f"{link.name}: its address and its code are forgotten.",
                                                        [("no", "Cancel", "outlined"), ("yes", "Delete", "filled")], "warning") == "yes":
            self.sessions.pop(link.id).finish()
            self.current = next(iter(self.sessions), "")
            self._save()
            self._list_links()
            self._show()

    def select(self, ident: str) -> None:
        self.current = ident
        self._save()
        self._no_camera()
        self._show()
        self._film_new()

    def toggle(self, session: Session) -> None:
        self.current = session.link.id
        if session.connected:
            self.disconnect_printer()
        else:
            self.connect_printer()

    def connect_printer(self) -> None:
        if self.now is None:
            return
        self._no_camera()
        try:
            self.now.open()
        except printers.PrinterError as exc:
            self._error(str(exc))
            return
        self._save()
        self._show()

    def disconnect_printer(self) -> None:
        self._no_camera()
        if self.now is not None:
            self.now.close()
        self._show()

    def close_all(self) -> None:
        """The window is closing: waits for the requests under way."""
        self.camera_timer.stop()
        for s in self.sessions.values():
            s.finish()

    def poll(self) -> None:
        if self.now is not None:
            self.now.poll()

    def _changed(self, s: Session) -> None:
        if s.ready and s.driver.link.pins and s.link.pins != getattr(s, "saved_pins", None):
            s.saved_pins = dict(s.link.pins)        # certificate and serial number learnt at the first connection
            self._save()
        self._follow(s)
        if s is self.now:
            self._show()
            if s.ready and not s.error:
                self._film_new()
        else:
            self._rows()

    # ------------------------------------------------------------ camera
    def _no_camera(self) -> None:
        self._filming, self._camera_of = False, None
        self.camera_timer.stop()
        self.camera_card.hide()
        self.picture.show_image(None)

    def _film_new(self) -> None:
        """Lists the cameras of the printer that has just answered."""
        s = self.now
        if s is None or not s.ready or self._camera_of is s.driver:
            return
        driver = self._camera_of = s.driver

        def then(found, error):
            if s is not self.now:
                return
            s.cameras = found or []
            self.camera_choice.blockSignals(True)
            self.camera_choice.clear()
            for k, c in enumerate(s.cameras):
                self.camera_choice.addItem(str(c.get("name") or k + 1))
            self.camera_choice.blockSignals(False)
            self.camera_choice.setVisible(len(s.cameras) > 1)
            self.camera_text.setText(str(error) if error else "" if s.cameras else "No camera is declared on this printer. Add it in Mainsail or Fluidd, then connect again."
                                     if s.link.kind == "moonraker" else "This printer gives no picture on the local network")
            self.camera_text.setVisible(bool(self.camera_text.text()))
            self.camera_card.show()
            self.film()
        s.run(lambda _tick: driver.cameras(), then)

    def _other_camera(self) -> None:
        self.picture.show_image(None)
        self.film()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.film()

    def film(self) -> None:
        """Asks for a picture, only while the page is on screen."""
        s = self.now
        if s is None or not s.connected or self._filming or not s.cameras:
            return
        if not self.isVisible():
            return
        if self.window().isMinimized():
            self.camera_timer.start(PICTURE_MS)     # looks again later
            return
        which = max(0, self.camera_choice.currentIndex())
        self._filming = True
        driver, camera = s.driver, s.cameras[min(which, len(s.cameras) - 1)]

        def then(image, error):
            if s is not self.now:
                return
            self._filming = False
            if which == max(0, self.camera_choice.currentIndex()):
                if error is None:
                    self.picture.show_image(image)
                self.camera_text.setText("" if error is None else str(error))
                self.camera_text.setVisible(error is not None)
                self.camera_timer.start(PICTURE_MS if error is None else PICTURE_RETRY_MS)
            else:
                self.film()
        s.run(lambda _tick: upright(driver.picture(camera), camera), then)

    def _error(self, text: str) -> None:
        self.link_error.setText(text)
        self.link_error.setVisible(bool(text))

    # ------------------------------------------------------------ state
    def _rows(self) -> None:
        for key, w in self.rows.items():
            w.show_state(key == self.current)
        self.several_btn.setVisible(sum(s.connected for s in self.sessions.values()) > 1)
        self.several_btn.setEnabled(self.file is not None and any(s.free for s in self.sessions.values()))

    def _follow(self, s: Session) -> None:
        """Notes the end of a print, and proposes the parts to make again."""
        if not s.ready:
            return
        job, finished, exact = s.part()
        state = s.state.state
        if state in ("printing", "paused"):        # “busy” may be a homing or a macro
            s.working = s.state
        elif s.working is not None and state in ("complete", "cancelled", "error", "standby"):
            last, s.working = s.working, None
            now = s.state
            if state == "standby":                  # some printers forget the print as soon as it is over
                now = dataclasses.replace(last, state="complete" if (last.progress or 0) >= 0.985 else "cancelled")
            self.stopped.emit(s, now)
        if job is None:
            return
        key = (s.state.file, state, finished)
        if state in ("complete", "cancelled", "error") and key != s.ended_key:
            s.ended_key = key
            self.ended.emit(job.file, job.size, state, finished)
        if state in ("paused", "cancelled", "error") and key != s.last_key and s is self.now:
            s.last_key = key
            left = job.numbers[finished:]
            self.left.setText(sequencer.show_parts(left))
            self.left_label.setText(f"Proposed from {job.file}: the part under way and the following ones."
                                    + ("" if exact else " This printer only tells the time: check the first number."))
            self.left_label.show()

    def _show(self) -> None:
        session = self.now
        self._rows()
        ready = session is not None and session.ready
        s = session.state if ready else State(state="")
        self._error(session.error if session is not None else "")
        busy = s.state in ("printing", "paused")
        self.pill.set_state(STATES.get(s.state, s.state) if ready else "Connecting…" if session is not None and session.connected else "Not connected", ready)
        self.stop_btn.setVisible(session is not None and session.connected and bool(getattr(session.driver, "EMERGENCY", False)))
        self.pause_btn.setText("Resume" if s.state == "paused" else "Pause")
        self.pause_btn.setEnabled(ready and busy and (s.state == "printing" or session.driver.CAN_RESUME))
        self.cancel_btn.setEnabled(ready and (busy or s.state == "busy"))
        idle = ready and self.file is not None and session.sending is None
        self.send_btn.setEnabled(idle)
        self.print_btn.setEnabled(idle and session.free)
        self.bambu_btn.setEnabled(self.file is not None)
        self._show_routes(s.slots if ready else [])
        for tile, t, goal in ((self.nozzle_tile, s.nozzle, s.nozzle_target), (self.bed_tile, s.bed, s.bed_target)):
            tile.set_value("—" if t is None else f"{t:.0f} °C", f"Target {goal:.0f} °C" if goal else None)
        self.bar.setValue(int(1000 * (session.sent if session is not None and session.sending is not None else s.progress or 0)))
        text = s.message
        if not s.file:
            self.part_tile.set_value("—")
            self.time_tile.set_value("—")
            self.file_label.setText("\n".join(t for t in (text, "No print under way" if ready else "No information yet") if t))
            return
        self.time_tile.set_value(gcode_meta.format_duration(s.elapsed), f"{gcode_meta.format_duration(s.remaining)} left" if s.remaining else None)
        job, finished, exact = session.part()
        text = s.file + (f"\n{text}" if text else "")
        if job is None:
            self.part_tile.set_value("—", "File not generated here")
        else:
            here = min(finished, len(job.numbers) - 1)
            self.part_tile.set_value(f"{'' if exact else '≈ '}{job.numbers[here]}/{job.total}", f"{finished} finished")
            text += f"\nSeries {job.title}. " + ("The printer reads a little ahead of the nozzle: check the last part." if exact else
                                                 "This printer only tells the time: the number of the part is an estimate.")
        self.file_label.setText(text)

    # ------------------------------------------------------------ filaments
    @staticmethod
    def route(filaments: list[dict], slots: list) -> dict[int, str]:
        """Loaded filament for each filament of the file: same material, then closest color."""
        out: dict[int, str] = {}
        for f in filaments:
            def far(s, f=f):
                known = f["color"] and s.color
                return (multi.family(s.type) != multi.family(f["type"]) if s.type and f["type"] else 1,
                        float(abs(multi.rgb(s.color) - multi.rgb(f["color"])).sum()) if known else 1.5, s.key in out.values())
            if slots:
                out[f["filament"] - 1] = min(slots, key=far).key
        return out

    def _show_routes(self, slots: list) -> None:
        key = ([(s.key, s.name, s.type, s.color) for s in slots], [(f["filament"], f["type"], f["color"]) for f in self.filaments])
        self.routes_box.setVisible(bool(slots) and bool(self.filaments))
        if key == self._routes_key:
            return
        self._routes_key = key
        while self.routes_grid.count():
            w = self.routes_grid.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.routes = []
        chosen = self.route(self.filaments, slots)
        for r, f in enumerate(self.filaments if slots else []):
            dot = label("")
            dot.setPixmap(swatch(f["color"] or "#FFFFFF", str(f["filament"]), 24))
            self.routes_grid.addWidget(dot, r, 0)
            self.routes_grid.addWidget(label(f["type"] or "Filament", "Strong"), r, 1)
            box = Combo()
            box.setProperty("raw", True)
            box.setAccessibleName(f"Filament {f['filament']}")
            for s in slots:
                box.addItem(QIcon(swatch(s.color or "#FFFFFF", "", 20)), " · ".join(t for t in (tr(s.name), s.type, f"{s.left} %" if s.left is not None else "") if t), s.key)
            box.setCurrentIndex(box.findData(chosen[f["filament"] - 1]))
            self.routes_grid.addWidget(box, r, 2)
            self.routes.append(box)

    def _routes(self) -> dict[int, str]:
        return {f["filament"] - 1: box.currentData() for f, box in zip(self.filaments, self.routes)}

    def _doubts(self, s: Session, slots: dict[int, str], file: Path | None = None) -> list[str]:
        """What to read again before the print. Raises ValueError when it must not start."""
        out = []
        filaments = bambu_file.filaments(file) if file else self.filaments
        made_for, model = bambu_file.machine_of(file or self.file).removeprefix("Bambu Lab").strip(), s.state.model
        if s.link.kind == "bambu":
            if made_for and model and made_for.lower() != model.lower():
                raise ValueError(f"This file was made for a {made_for}, this printer is a {model}. Their start sequences are different: it could hit the bed or the frame")
            if not made_for:
                out.append("This file does not say for which model it was made. A Bambu Lab printer needs its own start G-code: "
                           "read the printer in a file of Bambu Studio first (Prepare page, new printer)")
            elif not model:
                out.append(f"This file was made for a {made_for}: the model of the printer is not known, check it")
        loaded = {q.key: q for q in s.state.slots}
        for f in filaments:
            q = loaded.get(slots.get(f["filament"] - 1, ""))
            if q is not None and q.type and f["type"] and multi.family(q.type) != multi.family(f["type"]):
                out.append(f"{q.name} holds {q.type}, the file asks for {f['type']}")
        return out

    # ------------------------------------------------------------ actions
    def _order(self, work, text: str) -> None:
        s = self.now

        def then(_result, error):
            if error is not None:
                dialogs.error(self.window(), "The printer did not obey", str(error))
            else:
                self.message.emit(text)
            s.poll()
        s.run(lambda _tick: work(), then)

    def pause(self) -> None:
        if not self.ready:
            return
        if self.now.state.state == "paused":
            self._order(self.now.driver.resume, "Print resumed")
        else:
            self._order(self.now.driver.pause, "Pause requested")

    def cancel(self) -> None:
        if self.ready and dialogs.ask(self.window(), "Stop the print?", "The part under way will be lost. The list of the parts "
                                      "left to print is kept below.",
                                      [("no", "Keep printing", "filled"), ("stop", "Stop the print", "outlined")], "warning") == "stop":
            self._order(self.now.driver.cancel, "Print stopped")

    def emergency(self) -> None:
        """No question: every second counts."""
        if self.now is not None and self.now.connected:
            self._order(self.now.driver.emergency, "Emergency stop sent")

    def set_file(self, path: Path) -> None:
        self.file = Path(path)
        self.chosen.setText(self.file.name)
        try:
            self.filaments = bambu_file.filaments(self.file)
        except OSError:
            self.filaments = []
        self._show()

    def choose(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Choose a G-code file", str(self.file.parent) if self.file else "",
                                              "G-code (*.gcode *.gco *.g)")
        if name:
            self.set_file(Path(name))

    def _send(self, s: Session, start: bool, slots: dict[int, str], path: Path | None = None) -> None:
        def then(name, error):
            if isinstance(error, printers.Cancelled):
                return
            if error is not None:
                dialogs.error(self.window(), "Not sent", f"{s.link.name}: {error}" if len(self.sessions) > 1 else str(error))
            else:
                self.message.emit(f"{Path(name).name} started" if start else f"{Path(name).name} sent to the printer")
                self.sent.emit(s, path, start, slots)
        path = path or self.file
        s.send(path, start, slots, then)
        self.message.emit(f"Sending {path.name}…")

    def send(self, start: bool) -> None:
        s = self.now
        if self.file is None or s is None or not s.ready or s.sending is not None:
            return
        slots = self._routes()
        if start:
            try:
                doubts = self._doubts(s, slots)
            except ValueError as exc:
                dialogs.error(self.window(), "Not sent", str(exc))
                return
            text = f"{self.file.name} {CONFIRM}" + "".join(f"\n\n{tr(t)}." for t in doubts)
            if dialogs.ask(self.window(), "Start the print?", text,
                           [("cancel", "Cancel", "outlined"), ("start", "Send and print", "filled")], "warning") != "start":
                return
        self._send(s, start, slots)

    def send_several(self) -> None:
        """The same file on every printer that is ready, after one confirmation that names them."""
        dlg = dialogs.Dialog(self.window(), "Send and print on several printers", "copy", width=520)
        dlg.body.addWidget(label(f"{self.file.name} {CONFIRM}", "Muted", wrap=True))
        found = []
        for s in self.sessions.values():
            if not s.connected:
                continue
            slots, notes, good = {}, [], s.free
            if s.ready:
                slots = self.route(self.filaments, s.state.slots)
                try:
                    notes = self._doubts(s, slots)
                except ValueError as exc:
                    notes, good = [str(exc)], False
            line = QHBoxLayout()
            box = Switch(False)
            box.setAccessibleName(s.link.name)
            box.setEnabled(good)
            name = label(s.link.name, "Strong")
            name.setProperty("raw", True)
            line.addWidget(name)
            line.addWidget(label("\n".join(tr(t) for t in notes) if notes else "Ready" if good else "Busy", "Muted", wrap=True), 1)
            line.addWidget(box)
            dlg.body.addLayout(line)
            found.append((s, box, slots))
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("start", "Send and print", "filled", default=True)
        dlg.exec()
        if dlg.result_key == "start":
            for s, box, slots in found:
                if box.isChecked() and s.free:
                    self._send(s, True, slots)

    def _bambu_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Open in Bambu Connect", lambda: self.bambu_package(True))
        menu.addAction("Save as .gcode.3mf…", lambda: self.bambu_package(False))
        menu.exec(self.bambu_btn.mapToGlobal(self.bambu_btn.rect().bottomLeft()))

    def bambu_package(self, connect: bool) -> None:
        """Package for the printers of Bambu Lab, next to the G-code file or where the user says."""
        if self.file is None:
            return
        target = self.file.with_name(self.file.stem + bambu_file.SUFFIX)
        if not connect:
            name, _ = QFileDialog.getSaveFileName(self, "Save as .gcode.3mf", str(target), "Bambu Lab (*.gcode.3mf)")
            if not name:
                return
            target = Path(name if name.endswith(bambu_file.SUFFIX) else name.removesuffix(".3mf").removesuffix(".gcode") + bambu_file.SUFFIX)
        try:
            bambu_file.write(target, self.file)
        except OSError as exc:
            dialogs.error(self.window(), "Not saved", str(exc))
            return
        if not bambu_file.machine_of(self.file):
            dialogs.info(self.window(), "Check the printer", "This file does not say for which model it was made. A Bambu Lab printer needs its own start G-code: "
                         "read the printer in a file of Bambu Studio first (Prepare page, new printer).")
        if connect and not QDesktopServices.openUrl(QUrl(bambu_file.connect_url(target), QUrl.ParsingMode.StrictMode)):
            dialogs.error(self.window(), "Bambu Connect did not open", f"Install Bambu Connect, or open {target.name} in it yourself.")
            return
        self.message.emit(f"{target.name} saved")
