"""Simple mode: what is this part for? The settings follow (slicer/usage.py), each one with its reason."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QButtonGroup, QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QScrollArea, QVBoxLayout, QWidget

import extras
from slicer import eject, profiles, split, usage
from ui.i18n import tr
from ui.tasks import Task
from ui.widgets import Button, label

ICONS = {"display": "star", "draft": "bolt", "daily": "cube", "strong": "hook", "fit": "gear", "container": "cup", "full": "full"}
MARKS = ("Quality", "Strength", "Speed")


def _measure(project, items: list) -> dict:
    """{key: (shape, shape once turned or None)}, outside the interface thread."""
    out = {}
    for key, item in items:
        shape = usage.look(project.geometry(item), *eject.footprint(project, item))
        better = None
        if shape.needs_support:
            other = usage.turned(project, item)
            better = usage.look(project.geometry(other), *eject.footprint(project, other))
        out[key] = (shape, better)
    return out


class SimplePanel(QWidget):
    message = Signal(str)
    fit_wanted = Signal(str)                 # id of an object that the bed cannot take

    def __init__(self, ws, parent=None):
        super().__init__(parent)
        self.ws, self.on = ws, False
        self.shapes: dict[str, tuple] = {}
        self.decisions: dict[str, usage.Decision] = {}
        self._seen: set[str] = set()
        self._last = "daily"
        self._task: Task | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self.update_all)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(8)
        self.target = label("", "Strong", wrap=True)
        col.addWidget(self.target)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list.setAccessibleName("Objects of the plate")
        self.list.itemSelectionChanged.connect(self._list_selected)
        col.addWidget(self.list)
        self.sizes = QWidget()
        row = QHBoxLayout(self.sizes)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.scale, self.longest = QLineEdit(), QLineEdit()
        for f, name, unit, kind in ((self.scale, "Scale", "%", "scale"), (self.longest, "Longest side", "mm", "size")):
            f.setFixedWidth(68)
            f.setAlignment(Qt.AlignmentFlag.AlignRight)
            f.setAccessibleName(name)
            f.setToolTip("The whole part grows or shrinks, its proportions stay the same")
            f.editingFinished.connect(lambda k=kind, f=f: self._resize(k, f))
            row.addWidget(label(name))
            row.addWidget(f)
            row.addWidget(label(unit, "CardSubtitle"))
        row.addStretch(1)
        col.addWidget(self.sizes)
        self.whole = label("", "CardSubtitle", wrap=True)
        col.addWidget(self.whole)
        self.large = Button("Too large for the bed: make it fit…", None, "outlined")
        self.large.clicked.connect(lambda: self.fit_wanted.emit(self.large.property("item")))
        self.large.hide()
        col.addWidget(self.large)
        self.grid = QGridLayout()
        self.grid.setSpacing(6)
        col.addLayout(self.grid)
        self.cards: dict[str, Button] = {}
        self.group = QButtonGroup(self)
        self.group.setExclusive(False)
        inner = QWidget()
        self.detail = QVBoxLayout(inner)
        self.detail.setContentsMargins(0, 4, 8, 0)
        self.detail.setSpacing(6)
        self.detail.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(inner)
        area.setMinimumHeight(110)
        col.addWidget(area, 1)
        ws.changed.connect(self._changed)
        ws.plate_changed.connect(self._changed)
        ws.selection_changed.connect(self.refresh)
        ws.opened.connect(self._opened)
        self._fill_cards()

    # ------------------------------------------------------------ on and off
    def set_on(self, on: bool) -> None:
        self.on = on
        if on:
            self._opened()
            self.update_all()
        else:
            self._timer.stop()

    def _opened(self) -> None:
        """What is already there keeps its settings until a use is chosen."""
        self._seen = {i.id for p in self.ws.project.plates for i in p.items}
        self.decisions.clear()

    def _changed(self, *_args) -> None:
        if self.on:
            self._timer.start()

    # ------------------------------------------------------------ deciding
    def _parts(self, plates=None):
        return [(p, i) for p in (plates or self.ws.project.plates) if not p.external and not extras.is_test(p) for i in p.items if i.kind == "part"]

    def targets(self) -> list:
        """The selected parts, or all those of the plate. None on a test plate, whose settings are the test."""
        if extras.is_test(self.ws.plate):
            return []
        chosen = [i for i in self.ws.selected_items() if i.kind == "part"]
        return chosen or [i for i in self.ws.plate.items if i.kind == "part"]

    def pick(self, use: str) -> None:
        todo = self.targets()
        self._last = use
        for item in todo:
            usage.clear(item)
            item.use = use
        if todo:
            self._settle([i for i in todo])
            self.ws.commit()
        self.refresh()

    def _resize(self, kind: str, field) -> None:
        """Same factor along the three axes, for every chosen part."""
        if not field.isModified():
            return
        field.setModified(False)
        try:
            v = float(field.text().replace(",", "."))
            if not 0 < v < 1e5:
                raise ValueError
        except ValueError:
            self.message.emit("Invalid value")
            self.refresh()
            return
        for item in self.targets():
            now = max(abs(s) for s in item.scale) * 100 if kind == "scale" else float(max(self.ws.project.size(item)))
            item.scale = [s * v / max(now, 1e-9) for s in item.scale]
        self.ws.commit()

    def _show_size(self, todo: list) -> None:
        self.sizes.setVisible(bool(todo))
        self.whole.setVisible(len(todo) == 1)
        project = self.ws.project
        for f, values in ((self.scale, [max(abs(s) for s in i.scale) * 100 for i in todo]), (self.longest, [float(max(project.size(i))) for i in todo])):
            if not (f.hasFocus() and f.isModified()):
                f.setText(f"{values[0]:.2f}".rstrip("0").rstrip(".") if values and max(values) - min(values) < 0.005 else "")
        if len(todo) == 1:
            self.whole.setText(" × ".join(f"{v:.1f}" for v in project.size(todo[0])) + " mm")
        limits = split.room(project.plate_config(self.ws.plate), 0.0)
        large = [i for i in todo if not split.fits(project.size(i), limits)]
        self.large.setVisible(bool(large))
        self.large.setProperty("item", large[0].id if large else "")

    def _settle(self, only=None) -> bool:
        """Writes what can be decided now. True when a setting changed."""
        moved, wanted = False, None if only is None else {i.id for i in only}
        for plate, item in self._parts():
            if not item.use or wanted is not None and item.id not in wanted:
                continue
            seen = self.shapes.get(usage.key_of(self.ws.project, item))
            if seen is None or not usage.known(item.use) or item.auto and usage.changed(item):
                self.decisions.pop(item.id, None)
                continue
            d = usage.decide(self.ws.project, plate, item, item.use, *seen)
            self.decisions[item.id] = d
            if d.values != item.auto:
                usage.apply(item, d, item.use)
                moved = True
        return moved

    def update_all(self) -> None:
        """New parts get the last use chosen; what is not measured yet is measured in the background."""
        self._timer.stop()
        if not self.on:
            return
        given = False
        for _plate, item in self._parts():
            if item.id not in self._seen:
                self._seen.add(item.id)
                if not item.use and not item.overrides:
                    item.use, given = self._last if usage.known(self._last) else "daily", True
        if self._settle() or given:
            self.ws.amend()
            self._timer.stop()
        if self._task is None and (todo := self._missing()):
            project = self.ws.project.snapshot()
            self._task = Task(lambda _tick, p=project, t=todo: _measure(p, t), self)
            self._task.done.connect(self._measured)
            self._task.start()
        self.refresh()

    def _missing(self) -> list:
        out = {}
        for _plate, item in self._parts():
            if item.use and (key := usage.key_of(self.ws.project, item)) not in self.shapes:
                out.setdefault(key, copy.deepcopy(item))
        return list(out.items())

    def _measured(self, found: dict | None, error) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.wait()
            task.deleteLater()
        if error is not None:
            self.message.emit(f"This part could not be measured: {error}")
            return
        self.shapes.update(found)
        self.update_all()

    def finish(self) -> None:
        """Before slicing: everything is measured and written."""
        if not self.on:
            return
        self.update_all()
        while self._task is not None:
            self._task.wait()
            QApplication.sendPostedEvents(self)
            QApplication.processEvents()

    # ------------------------------------------------------------ showing
    def _fill_cards(self) -> None:
        for b in self.cards.values():
            self.group.removeButton(b)
            self.grid.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.cards = {}
        uses = [(k, u["title"], ICONS[k], u["text"]) for k, u in usage.USES.items()] + [
            (usage.PROFILE + n, n, "tag", "One of your own profiles") for n in profiles.names(profiles.OBJECT)]
        for k, (use, title, icon, text) in enumerate(uses):
            b = Button(title, icon, "use")
            b.setProperty("raw", use.startswith(usage.PROFILE))
            b.setCheckable(True)
            b.setToolTip(text)
            b.clicked.connect(lambda _=False, u=use: self.pick(u))
            self.group.addButton(b)
            self.grid.addWidget(b, k // 2, k % 2)
            self.cards[use] = b
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)

    def refresh(self, *_args) -> None:
        if not self.on:
            return
        parts = [i for i in self.ws.plate.items if i.kind == "part"]
        todo, chosen = self.targets(), {i.id for i in self.ws.selected_items()}
        if [n for n in self.cards if n.startswith(usage.PROFILE)] != [usage.PROFILE + n for n in profiles.names(profiles.OBJECT)]:
            self._fill_cards()
        some = [i for i in parts if i.id in chosen]
        self.target.setText("Test plate: its settings belong to the test." if extras.is_test(self.ws.plate) else "Add a model: its use is chosen here." if not parts else f"What is {todo[0].name} for?" if len(todo) == 1
                            else f"What are these {len(todo)} parts for?" if some else f"What are the {len(todo)} parts of the plate for?")
        self.list.setVisible(len(parts) > 1)
        self.list.blockSignals(True)
        self.list.clear()
        for i in parts:
            row = QListWidgetItem(f"{i.name}  ·  {self._use_name(i)}")
            row.setData(Qt.ItemDataRole.UserRole, i.id)
            self.list.addItem(row)
            row.setSelected(i.id in chosen)
        self.list.blockSignals(False)
        self.list.setFixedHeight(min(4, max(2, len(parts))) * 31 + 12)
        self._show_size(todo)
        uses = {i.use for i in todo}
        for use, b in self.cards.items():
            b.setChecked(uses == {use})
            b.setEnabled(bool(todo))
        self._explain(todo)

    @staticmethod
    def _use_name(item) -> str:
        if item.use and item.auto and usage.changed(item):
            return tr("changed by hand")
        if item.use.startswith(usage.PROFILE):
            return usage.title(item.use)
        return tr(usage.title(item.use)) if item.use else tr("own settings" if item.overrides else "to choose")

    def _explain(self, todo: list) -> None:
        while self.detail.count() > 1:
            w = self.detail.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()

        def add(w) -> None:
            self.detail.insertWidget(self.detail.count() - 1, w)
        if not todo:
            return
        uses = {i.use for i in todo}
        if any(i.use and i.auto and usage.changed(i) for i in todo):
            add(label("Settings were changed by hand. Click the use again to go back to what it decides.", "Muted", wrap=True))
            return
        if len(uses) == 1 and (use := next(iter(uses))) in usage.USES:
            u = usage.USES[use]
            add(label(u["text"], "Muted", wrap=True))
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            for name, mark in zip(MARKS, u["marks"]):
                row.addWidget(label(name, "CardSubtitle"))
                dots = label("●" * mark + "○" * (5 - mark), "Dots")
                dots.setProperty("raw", True)
                dots.setAccessibleName(f"{tr(name)} {mark}/5")
                row.addWidget(dots)
                row.addStretch(1)
            add(line)
        elif uses == {""}:
            add(label("Click a use: the software sets the rest. Until then, these parts keep the settings of the series.", "Muted", wrap=True))
            return
        waiting = [i for i in todo if i.use and i.id not in self.decisions]
        if waiting and self._task is not None:
            add(label("Looking at the shape of the part…", "Muted", wrap=True))
        known = [(i, self.decisions[i.id]) for i in todo if i.id in self.decisions]
        if not known:
            return
        add(label("What the software decided", "GroupTitle"))
        for what, reason, names in self._merged(known, lambda d: d.why):
            text = label("", wrap=True)
            text.setProperty("raw", True)
            who = f" ({', '.join(names)})" if names else ""
            text.setText(f"<b>{_html(tr(what) + who)}</b><br>{_html(tr(reason))}")
            add(text)
        turn = [i for i, d in known if d.turn]
        if turn:
            add(label("Turned another way, it needs no support." if len(todo) == 1 else f"Turned another way, {len(turn)} of them need no support.", wrap=True))
            b = Button("Turn it" if len(todo) == 1 else "Turn them", "rotate", "outlined")
            b.clicked.connect(lambda: self._turn(turn))
            add(b)
        advice = self._merged(known, lambda d: [(a, "") for a in d.advice])
        if advice:
            add(label("To know", "GroupTitle"))
        for what, _none, _names in advice:
            add(label(what, "Muted", wrap=True))
        if len(self.ws.plate.items) > 1 and self.ws.project.own_layers(self.ws.plate):
            add(label("Parts with different layers on one plate: the thin ones slow the others down. Two plates are often faster.", "Muted", wrap=True))

    @staticmethod
    def _merged(known: list, rows) -> list[tuple[str, str, list[str]]]:
        """The same choice for all the parts is written once; otherwise with the names of those that it is for."""
        out: dict[tuple, list] = {}
        for item, d in known:
            for row in rows(d):
                out.setdefault(tuple(row), []).append(item.name)
        return [(*row, [] if len(names) == len(known) else names) for row, names in out.items()]

    def _turn(self, items: list) -> None:
        ids = {i.id for i in items}
        for item in self.ws.plate.items:
            if item.id in ids:
                self.ws.project.auto_orient(item)
        self.ws.project.arrange(self.ws.plate)
        self.ws.commit()

    def _list_selected(self) -> None:
        ids = {row.data(Qt.ItemDataRole.UserRole) for row in self.list.selectedItems()}
        self.ws.select({(i.id, k) for i in self.ws.plate.items if i.id in ids for k in range(len(i.copies))})


def _html(text: str) -> str:
    import html
    return html.escape(text)
