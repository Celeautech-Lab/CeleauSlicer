"""Filament changes: which system does them, and how much is purged between two filaments."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPlainTextEdit, QScrollArea, QWidget

from slicer import multi
from ui import theme
from ui.dialogs import Dialog
from ui.filaments_box import swatch
from ui.i18n import tr
from ui.planning_page import number_field, parse_number
from ui.settings_panel import _NoWheel
from ui.widgets import Button, Combo, label


class ChangesDialog(Dialog):
    def __init__(self, parent, ws):
        super().__init__(parent, "Filament changes and purge", "brush", width=700)
        self.ws = ws
        self.body.addWidget(label("System that changes the filament", "Strong"))
        row = QHBoxLayout()
        self.system = Combo()
        self.system.setAccessibleName("System that changes the filament")
        for s in multi.SYSTEMS:
            self.system.addItem(s["name"], s["id"])
        self.system.installEventFilter(_NoWheel(self))
        self.system.currentIndexChanged.connect(self._system)
        row.addWidget(self.system, 1)
        self.apply_btn = Button("Use for this printer", "check", "outlined")
        self.apply_btn.setAutoDefault(False)
        self.apply_btn.clicked.connect(self.apply)
        row.addWidget(self.apply_btn)
        self.body.addLayout(row)
        self.about = label("", "Muted", wrap=True)
        self.body.addWidget(self.about)
        self.lines_title = label("Lines to add yourself to the start G-code, and to the end G-code:", "Muted", wrap=True)
        self.body.addWidget(self.lines_title)
        self.lines = QPlainTextEdit()
        self.lines.setReadOnly(True)
        self.lines.setFont(theme.mono_font(12))
        self.lines.setFixedHeight(118)
        self.lines.setAccessibleName("Lines to add to the G-code of the printer")
        self.body.addWidget(self.lines)
        self.copy_btn = Button("Copy", "copy", "text")
        self.copy_btn.setAutoDefault(False)
        self.copy_btn.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.lines.toPlainText()))
        self.body.addWidget(self.copy_btn, 0, Qt.AlignmentFlag.AlignLeft)

        self.body.addWidget(label("Purge volumes (mm³)", "Strong"))
        self.body.addWidget(label("From the line to the column. In grey: estimated from the colors and the materials. "
                                  "Empty a box to go back to the estimate. To calibrate: lower them until the old color shows on the part.", "Muted", wrap=True))
        self.fields: dict[tuple[int, int], object] = {}
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setSpacing(6)
        fil = ws.project.filaments
        for k, f in enumerate(fil):
            for r, c in ((0, k + 1), (k + 1, 0)):
                dot = label("")
                dot.setPixmap(swatch(f["color"], str(k + 1), 24))
                dot.setAccessibleName(f"{tr('Filament')} {k + 1}")
                grid.addWidget(dot, r, c, Qt.AlignmentFlag.AlignCenter)
        for a in range(len(fil)):
            for b in range(len(fil)):
                if a == b:
                    grid.addWidget(label("–", "Muted"), a + 1, b + 1, Qt.AlignmentFlag.AlignCenter)
                    continue
                f = number_field(ws.project.flush.get(f"{a}-{b}"), f"{multi.purge_volume(fil[a], fil[b]):g}", 62)
                f.setAccessibleName(f"{a + 1} → {b + 1}")
                f.editingFinished.connect(lambda i=a, j=b: self._volume(i, j))
                grid.addWidget(f, a + 1, b + 1)
                self.fields[a, b] = f
        grid.setColumnStretch(len(fil) + 1, 1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        area.setFixedHeight(min(290, 47 * (len(fil) + 1) + 8))
        self.body.addWidget(area)
        self.error = label("", "Muted", wrap=True)
        self.body.addWidget(self.error)
        self.add_button("close", "Close", "filled", default=True)
        self._start()

    def _start(self) -> None:
        """Shows the system that matches the printer, if any."""
        c = self.ws.project.config["printer"]
        for k, s in enumerate(multi.SYSTEMS):
            v = multi.system_values(s, c["gcode_flavor"])
            if all(c[key] == v[key] for key in ("filament_system", "change_gcode", "initial_gcode")):
                self.system.setCurrentIndex(k)
                break
        self._system()

    def _system(self, *_args) -> None:
        s = multi.SYSTEMS[self.system.currentIndex()]
        self.about.setText(s["text"])
        lines = "\n\n".join(s[k] for k in ("start", "end") if k in s)
        for w in (self.lines_title, self.lines, self.copy_btn):
            w.setVisible(bool(lines))
        self.lines.setPlainText(lines)
        c = self.ws.project.config["printer"]
        same = all(c[k] == v for k, v in multi.system_values(s, c["gcode_flavor"]).items() if k != "change_time")
        self.apply_btn.setEnabled(not same)
        self.apply_btn.setText("In use" if same else "Use for this printer")

    def apply(self) -> None:
        s = multi.SYSTEMS[self.system.currentIndex()]
        c = self.ws.project.config["printer"]
        c.update(multi.system_values(s, c["gcode_flavor"]))
        self.ws.commit()
        self._system()

    def _volume(self, a: int, b: int) -> None:
        f = self.fields[a, b]
        try:
            v = parse_number(f.text())
            if v is not None and not 0 <= v <= 2000:
                raise ValueError
        except ValueError:
            self.error.setText("A purge volume is between 0 and 2000 mm³")
            return
        self.error.setText("")
        if v != self.ws.project.flush.get(f"{a}-{b}"):
            self.ws.set_flush(a, b, v)


__all__ = ["ChangesDialog"]
