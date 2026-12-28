"""What a plugin written by someone else can do in the window: the inside of celeau_plugin.App."""

from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QGridLayout, QLineEdit

import extras
import plugins
from celeau_plugin import App, Part, Plate, Setting
from slicer import schema
from slicer.project import Item
from ui import dialogs
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.widgets import Combo, NumberBox, Switch, label


class FormDialog(Dialog):
    def __init__(self, parent, title: str, fields: list[Setting], ok: str):
        super().__init__(parent, title, "plugin", width=440)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        self._read = {}
        for r, s in enumerate(fields):
            if s.choices:
                box = Combo()
                for value, text in s.choices:
                    box.addItem(text, value)
                box.setCurrentIndex(max(0, box.findData(s.default)))
                self._read[s.key] = box.currentData
            elif isinstance(s.default, bool):
                box = Switch(s.default)
                self._read[s.key] = box.isChecked
            elif isinstance(s.default, (int, float)):
                box, integer = NumberBox(), isinstance(s.default, int)
                box.setDecimals(0 if integer else 2)
                box.setRange(s.low, s.high)
                box.setSuffix(f" {tr(s.unit)}" if s.unit else "")
                box.setValue(s.default)
                box.setMinimumWidth(120)
                self._read[s.key] = (lambda b=box: int(b.value())) if integer else box.value
            else:
                box = QLineEdit(str(s.default))
                box.setProperty("raw", True)
                self._read[s.key] = box.text
            name = label(s.label, "Strong", wrap=True)
            for w in (name, box):
                w.setToolTip(s.tip)
            box.setAccessibleName(s.label)
            grid.addWidget(name, r, 0)
            grid.addWidget(box, r, 1)
        grid.setColumnStretch(0, 1)
        self.body.addLayout(grid)
        self.add_button("cancel", "Cancel", "outlined")
        self.add_button("ok", ok, "filled", "check", default=True)

    def values(self) -> dict:
        return {k: read() for k, read in self._read.items()}


class PluginApp(App):
    def __init__(self, win, ext):
        self._win, self._ext, self._id = win, ext, ext.info.id

    def _safe(self, run):
        def call(*_args) -> None:
            try:
                run()
            except (Exception, SystemExit) as exc:  # noqa: BLE001 - its author's mistake: the slicer goes on
                dialogs.error(self._win, f"The plugin “{self._ext.info.title}” failed", plugins._why(exc))
        return call

    @property
    def window(self):
        return self._win

    @property
    def plate(self) -> Plate:
        return plugins._plate(self._id, self._win.ws.project, self._win.ws.plate)[0]

    @property
    def selected(self) -> tuple[Part, ...]:
        wanted = {i.id for i in self._win.ws.selected_items()}
        return tuple(p for p in self.plate.parts if p._id in wanted)

    def add_tool(self, text, run, tip="") -> None:
        self._win.prepare_page.add_tool(str(text), self._safe(run), str(tip))

    def add_page(self, text, widget, icon="plugin") -> None:
        self._win.add_page(widget, str(text), str(icon))

    def add_part(self, name, triangles) -> None:
        tri = np.ascontiguousarray(np.asarray(triangles, np.float32))
        if tri.ndim != 3 or tri.shape[1:] != (3, 3) or not 4 <= len(tri) <= 5_000_000 or not np.isfinite(tri).all():
            raise ValueError("add_part wants numbers in an array (n, 3, 3), four triangles at least")
        ws = self._win.ws
        if ws.plate.external:
            ws.add_plate()
        item = Item(" ".join(str(name).split())[:80] or "Part", ws.project.add_mesh(tri))
        ws.plate.items.append(item)
        if not ws.project.arrange(ws.plate):
            self.message("Some objects do not fit on the bed")
        ws.selection = {(item.id, 0)}
        ws.commit()
        ws.selection_changed.emit()

    def set(self, key, value, part=None) -> None:
        own = plugins._key(self._id, str(key))
        key = own if own in schema.BY_KEY else str(key)
        value, ws = schema.coerce(key, value), self._win.ws
        s = schema.BY_KEY[key]
        if s.scope == schema.PRINTER:
            raise ValueError(f"{key} belongs to the printer: only the user changes it")
        if part is None:
            ws.config_of(s.scope)[key] = value
        elif not s.per_object:
            raise ValueError(f"{key} cannot be different for one part")
        elif item := ws.item(getattr(part, "_id", "")):
            item.overrides[key] = value
        ws.commit()

    def form(self, title, fields, ok="OK"):
        d = FormDialog(self._win, str(title), list(fields), str(ok))
        d.exec()
        return d.values() if d.result_key == "ok" else None

    def ask(self, title, question) -> bool:
        return dialogs.ask(self._win, str(title), str(question), [("no", "Cancel", "outlined"), ("yes", "Continue", "filled")], "plugin") == "yes"

    def message(self, text) -> None:
        self._win.snackbar.show_message(str(text))

    def load(self) -> dict:
        return extras.load(f"user_{self._id}")

    def save(self, data) -> None:
        extras.save(f"user_{self._id}", dict(data))

    def tr(self, text) -> str:
        return tr(str(text))
