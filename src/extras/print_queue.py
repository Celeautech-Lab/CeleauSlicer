"""Print queue: files that start one after the other, on one or several printers, now or from a given time.

A print never starts on a bed that nobody has declared empty: the user says so after each print, unless the
printer is declared as emptying its bed by itself, and only after a print that went to its end.
The queue only runs while the application is open; it is stopped at every start.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

TITLE = "Print queue"
TIP = "Files that start one after the other, on one or several printers, now or from a given time. Nothing starts before you confirm that the bed is empty, except on a printer that empties it by itself."
ASKED = "Bambu Studio #2485 and #994; print farms"
ORDER = 3
GROUP = "series"
PLUGIN = True

FRENCH = """
Print queue => File d'impression
Files that start one after the other, on one or several printers, now or from a given time. Nothing starts before you confirm that the bed is empty, except on a printer that empties it by itself. => Des fichiers qui partent l'un après l'autre, sur une ou plusieurs imprimantes, tout de suite ou à partir d'une heure donnée. Rien ne démarre avant que vous confirmiez que le plateau est vide, sauf sur une imprimante qui le vide elle-même.
Queue => File d'attente
Printers of the queue => Imprimantes de la file
Connect them on the Printer page. A print only starts on a bed declared empty: say it after each print. => Connectez-les sur la page Imprimante. Une impression ne démarre que sur un plateau déclaré vide : dites-le après chaque impression.
Bed is empty => Le plateau est vide
Bed declared empty => Plateau déclaré vide
Empties its bed by itself => Vide son plateau elle-même
Only if your files eject their last part as well. After a print that stopped or failed, you are always asked. => Seulement si vos fichiers éjectent aussi leur dernière pièce. Après une impression arrêtée ou ratée, on vous le demande toujours.
No printer yet: add one on the Printer page => Aucune imprimante : ajoutez-en une sur la page Imprimante
Files to print => Fichiers à imprimer
In order. The application must stay open and the computer awake. => Dans l'ordre. L'application doit rester ouverte et l'ordinateur éveillé.
Run the queue => Lancer la file
Starts the prints as soon as a printer is free, its bed empty and the time reached. Always off when the application starts. => Démarre les impressions dès qu'une imprimante est libre, son plateau vide et l'heure atteinte. Toujours arrêtée au démarrage de l'application.
Add files… => Ajouter des fichiers…
Add to the queue => Ajouter à la file
The queue is empty => La file est vide
Choose the printer => Choisir l'imprimante
Any printer: only when they are all the same model, with the same nozzle and the same filament. => N'importe quelle imprimante : seulement si elles sont toutes du même modèle, avec la même buse et le même filament.
Any printer => N'importe laquelle
Printer of {0} => Imprimante de {0}
As soon as possible => Dès que possible
From a given time => À partir d'une heure
Start of {0} => Départ de {0}
Up => Monter
Remove from the queue => Retirer de la file
{0} added to the queue => {0} ajouté à la file
{0} print(s) left, {1} => {0} impression(s) restantes, {1}
Queue: {0} started on {1} => File : {0} lancé sur {1}
Queue: {0} finished on {1} => File : {0} terminé sur {1}
Queue: {0} did not go to its end on {1}. It is back in the queue: empty the bed, then say so => File : {0} n'est pas allé au bout sur {1}. Il est remis dans la file : videz le plateau, puis dites-le
File not found => Fichier introuvable
Not started: {0} => Non lancé : {0}
Copies of {0} => Exemplaires de {0}
You have several printers => Vous avez plusieurs imprimantes
"""


def suits(seen: dict) -> str | None:
    return "You have several printers" if seen["printers"] > 1 else None


NAME = "print_queue"
EVERY_MS = 3000


@dataclass
class Entry:
    path: str
    copies: int = 1
    printer: str = ""           # id of a connection, empty: any, "?": still to be chosen
    after: str = ""             # local time, ISO, empty: at once
    note: str = ""
    id: str = ""

    def __post_init__(self):
        self.id = self.id or uuid.uuid4().hex[:8]

    @property
    def name(self) -> str:
        return Path(self.path).name

    def ready(self, now: datetime) -> bool:
        try:
            return not self.after or datetime.fromisoformat(self.after) <= now
        except ValueError:
            return False


class Queue:
    """What to start, and where. Knows nothing of the interface nor of the network."""

    def __init__(self, entries=(), auto=()):
        self.entries: list[Entry] = list(entries)
        self.auto: set[str] = set(auto)         # printers that empty their bed by themselves
        self.empty: set[str] = set()            # beds declared empty: never kept from one start to the next
        self.running: dict[str, Entry] = {}     # printer -> copy of the entry being printed
        self.on = False

    def next(self, printer: str, now: datetime) -> Entry | None:
        if not self.on or printer not in self.empty or printer in self.running:
            return None
        return next((e for e in self.entries if e.copies > 0 and e.printer in ("", printer) and e.ready(now)), None)

    def started(self, printer: str, entry: Entry) -> None:
        self.empty.discard(printer)
        self.running[printer] = Entry(entry.path, 1, entry.printer, id=entry.id)
        entry.copies -= 1
        entry.note = ""
        if entry.copies <= 0 and entry in self.entries:
            self.entries.remove(entry)

    def back(self, printer: str) -> Entry | None:
        """The print did not go to its end, or did not start: it goes back to the top."""
        e = self.running.pop(printer, None)
        if e is not None:
            same = next((q for q in self.entries if q.id == e.id), None)
            if same is not None:
                same.copies += 1
            else:
                self.entries.insert(0, e)
        return e

    def finished(self, printer: str) -> Entry | None:
        e = self.running.pop(printer, None)
        if e is not None and printer in self.auto:
            self.empty.add(printer)
        return e


def seconds(path: Path) -> float | None:
    """Duration of a file: known for those made here, read in the others."""
    import gcode_meta
    import jobs
    try:
        job = jobs.find(path.name, path.stat().st_size)
        return job.times[-1] if job is not None and job.times else gcode_meta.analyze(path).time_s
    except OSError:
        return None


def window(win):
    import extras
    import gcode_meta
    from PySide6.QtCore import QDateTime, Qt, QTimer, Signal
    from PySide6.QtWidgets import QDateTimeEdit, QFileDialog, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget
    from ui.printer_page import STATES
    from ui.widgets import AppBar, Button, Card, Combo, Pill, Stepper, Switch, SwitchRow, label
    import bambu_file

    kept = extras.load(NAME)
    entries = []
    for e in kept.get("entries", []):
        try:
            entries.append(Entry(**e))
        except TypeError:
            pass
    queue = Queue(entries, kept.get("auto", []))
    printer_page = win.printer_page
    times: dict[str, float | None] = {}

    class Page(QWidget):
        message = Signal(str)

        def __init__(self):
            super().__init__()
            self.queue = queue
            root = QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(0)
            bar = AppBar("Print queue")
            self.pill = Pill("")
            bar.actions.addWidget(self.pill)
            root.addWidget(bar)
            inner = QWidget()
            col = QVBoxLayout(inner)
            col.setContentsMargins(24, 20, 24, 24)
            col.setSpacing(16)
            files = Card("Files to print", "In order. The application must stay open and the computer awake.", "sequence")
            self.run = SwitchRow("Run the queue", "Starts the prints as soon as a printer is free, its bed empty and the time reached. Always off when the application starts.", False)
            self.run.switch.toggled.connect(self._run)
            files.body.addWidget(self.run)
            self.rows = QVBoxLayout()
            self.rows.setSpacing(8)
            files.body.addLayout(self.rows)
            row = QHBoxLayout()
            add = Button("Add files…", "plus", "outlined")
            add.clicked.connect(self.choose)
            row.addWidget(add)
            row.addStretch(1)
            files.body.addLayout(row)
            col.addWidget(files)
            machines = Card("Printers of the queue", "Connect them on the Printer page. A print only starts on a bed declared empty: say it after each print.", "printer")
            self.machines = QVBoxLayout()
            self.machines.setSpacing(8)
            machines.body.addLayout(self.machines)
            col.addWidget(machines)
            col.addStretch(1)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(inner)
            root.addWidget(area, 1)
            self._shown = None
            self.timer = QTimer(self)
            self.timer.setInterval(EVERY_MS)
            self.timer.timeout.connect(self.tick)
            self.timer.start()
            self.show_all()

        # -------------------------------------------------------- list
        def add(self, path: Path, printer: str = "") -> None:
            """With several printers, a file made for one could hit the frame of another: never "any" by itself."""
            queue.entries.append(Entry(str(path), printer=printer or ("?" if len(printer_page.sessions) > 1 else "")))
            self.changed()
            self.message.emit(f"{Path(path).name} added to the queue")

        def choose(self) -> None:
            names, _ = QFileDialog.getOpenFileNames(self, "Choose a G-code file", "", "G-code (*.gcode *.gco *.g)")
            for name in names:
                self.add(Path(name))

        def changed(self) -> None:
            try:
                extras.save(NAME, {"entries": [asdict(e) for e in queue.entries], "auto": sorted(queue.auto)})
            except OSError as exc:
                self.message.emit(str(exc))
            self.show_all()

        def _run(self, on: bool) -> None:
            queue.on = on
            self.tick()

        def _set(self, entry: Entry, **values) -> None:
            for k, v in values.items():
                setattr(entry, k, v)
            entry.note = ""
            self.changed()

        def _up(self, entry: Entry) -> None:
            k = queue.entries.index(entry)
            if k:
                queue.entries.insert(k - 1, queue.entries.pop(k))
                self.changed()

        def _row(self, entry: Entry, first: bool) -> QWidget:
            box = QWidget()
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(2)
            row = QHBoxLayout()
            row.setSpacing(8)
            name = label(entry.name, "Strong")
            name.setProperty("raw", True)
            name.setText(entry.name)
            row.addWidget(name, 1)
            where = Combo()
            where.setAccessibleName(f"Printer of {entry.name}")
            if entry.printer == "?":
                where.addItem("Choose the printer", "?")
            where.addItem("Any printer", "")
            where.setToolTip("Any printer: only when they are all the same model, with the same nozzle and the same filament.")
            for key, s in printer_page.sessions.items():
                where.addItem(s.link.name, key)
            where.setCurrentIndex(max(0, where.findData(entry.printer)))
            where.activated.connect(lambda _k: self._set(entry, printer=where.currentData()))
            row.addWidget(where)
            when = Combo()
            when.setAccessibleName(f"Start of {entry.name}")
            when.addItem("As soon as possible", False)
            when.addItem("From a given time", True)
            when.setCurrentIndex(1 if entry.after else 0)
            row.addWidget(when)
            if entry.after:
                clock = QDateTimeEdit(QDateTime.fromString(entry.after, Qt.DateFormat.ISODate))
                clock.setDisplayFormat("ddd dd MMM  HH:mm")
                clock.setCalendarPopup(True)
                clock.setAccessibleName(f"Start of {entry.name}")
                clock.editingFinished.connect(lambda: self._set(entry, after=clock.dateTime().toString(Qt.DateFormat.ISODate)))
                row.addWidget(clock)
            soon = QDateTime.currentDateTime().addSecs(3600)
            when.activated.connect(lambda _k: self._set(entry, after=soon.toString(Qt.DateFormat.ISODate) if when.currentData() else ""))
            copies = Stepper(1, 999, entry.copies)
            copies.setFixedWidth(184)
            copies.spin.setAccessibleName(f"Copies of {entry.name}")
            copies.spin.editingFinished.connect(lambda: entry.copies != copies.value() and self._set(entry, copies=copies.value()))
            for b in (copies.minus, copies.plus):
                b.clicked.connect(lambda: self._set(entry, copies=copies.value()))
            row.addWidget(copies)
            up = Button("Up", None, "text")
            up.setEnabled(not first)
            up.clicked.connect(lambda: self._up(entry))
            row.addWidget(up)
            drop = Button("", "trash", "text")
            drop.setToolTip("Remove from the queue")
            drop.setAccessibleName("Remove from the queue")
            drop.clicked.connect(lambda: (queue.entries.remove(entry), self.changed()))
            row.addWidget(drop)
            col.addLayout(row)
            if entry.note:
                col.addWidget(label(entry.note, "Muted", wrap=True))
            return box

        def _machine(self, key: str, s) -> QWidget:
            box = QWidget()
            row = QHBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(10)
            name = label(s.link.name, "Strong")
            name.setProperty("raw", True)
            name.setText(s.link.name)
            row.addWidget(name)
            row.addWidget(Pill(STATES.get(s.state.state, s.state.state) if s.ready else "Not connected", s.ready))
            now = label("", "Muted")
            now.setProperty("raw", True)
            now.setText(queue.running[key].name if key in queue.running else "")
            row.addWidget(now, 1)
            free = Button("Bed declared empty" if key in queue.empty else "Bed is empty", "check" if key in queue.empty else None, "text" if key in queue.empty else "outlined")
            free.setEnabled(s.ready and key not in queue.empty and s.state.state not in ("printing", "paused"))
            free.clicked.connect(lambda: self.clear(key))
            row.addWidget(free)
            text = label("Empties its bed by itself", "Muted")
            text.setToolTip("Only if your files eject their last part as well. After a print that stopped or failed, you are always asked.")
            row.addWidget(text)
            auto = Switch(key in queue.auto)
            auto.setAccessibleName("Empties its bed by itself")
            auto.setToolTip(text.toolTip())
            auto.toggled.connect(lambda on: ((queue.auto.add if on else queue.auto.discard)(key), self.changed()))
            row.addWidget(auto)
            return box

        def show_all(self) -> None:
            state = ([asdict(e) for e in queue.entries], sorted(queue.empty), sorted(queue.auto), sorted(queue.running),
                     [(k, s.link.name, s.ready, s.state.state if s.ready else "") for k, s in printer_page.sessions.items()])
            if state == self._shown:
                return
            self._shown = state
            for box in (self.rows, self.machines):
                while box.count():
                    w = box.takeAt(0).widget()
                    w.hide()
                    w.deleteLater()
            for k, e in enumerate(queue.entries):
                self.rows.addWidget(self._row(e, k == 0))
            if not queue.entries:
                self.rows.addWidget(label("The queue is empty", "Muted"))
            for key, s in printer_page.sessions.items():
                self.machines.addWidget(self._machine(key, s))
            if not printer_page.sessions:
                self.machines.addWidget(label("No printer yet: add one on the Printer page", "Muted"))
            for e in queue.entries:
                if e.path not in times:
                    times[e.path] = seconds(Path(e.path))
            left, total = sum(e.copies for e in queue.entries), sum((times[e.path] or 0) * e.copies for e in queue.entries)
            self.pill.setVisible(bool(left))
            self.pill.set_state(f"{left} print(s) left, {gcode_meta.format_duration(total)}", queue.on)

        # -------------------------------------------------------- running
        def clear(self, key: str) -> None:
            queue.empty.add(key)
            self.show_all()
            self.tick()

        def tick(self) -> None:
            if queue.on:
                for key, s in printer_page.sessions.items():
                    entry = queue.next(key, datetime.now()) if s.free else None
                    if entry is not None:
                        self.begin(key, s, entry)
            self.show_all()

        def begin(self, key: str, s, entry: Entry) -> None:
            path = Path(entry.path)
            if not path.is_file():
                self.block(entry, "File not found")
                return
            slots = printer_page.route(bambu_file.filaments(path), s.state.slots)
            try:
                doubts = printer_page._doubts(s, slots, path)
            except ValueError as exc:
                doubts = [str(exc)]
            if doubts:                          # nobody is there to answer
                self.block(entry, f"Not started: {doubts[0]}")
                return
            queue.started(key, entry)
            self.changed()

            def then(_name, error) -> None:
                if error is not None:
                    e = queue.back(key)
                    if e is not None:
                        self.block(next(q for q in queue.entries if q.id == e.id), f"Not started: {error}")
                    return
                self.message.emit(f"Queue: {path.name} started on {s.link.name}")
                printer_page.sent.emit(s, path, True, slots)
            s.send(path, True, slots, then)

        def block(self, entry: Entry, why: str) -> None:
            """Stops the whole queue: what comes after may depend on it."""
            entry.note = why
            queue.on = False
            self.run.switch.setChecked(False)
            self.changed()
            self.message.emit(why)

        def stopped(self, s, state) -> None:
            key = s.link.id
            if key not in queue.running:
                queue.empty.discard(key)        # a print that the queue did not start: the bed is no longer known
                self.show_all()
                return
            if state.state == "complete":
                e = queue.finished(key)
                self.message.emit(f"Queue: {e.name} finished on {s.link.name}")
            else:
                e = queue.back(key)
                self.message.emit(f"Queue: {e.name} did not go to its end on {s.link.name}. It is back in the queue: empty the bed, then say so")
            self.changed()
            self.tick()

    page = Page()
    win.add_page(page, "Queue", "storage")
    printer_page.stopped.connect(page.stopped)
    add = Button("Add to the queue", "plus", "text")
    add.clicked.connect(lambda: printer_page.file is not None and page.add(printer_page.file, printer_page.now.link.id if printer_page.now is not None else ""))
    printer_page.send_more.insertWidget(0, add)
    return page
