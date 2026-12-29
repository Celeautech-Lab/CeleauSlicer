"""Describes a printer: nothing is chosen for the user, every value is asked."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QVBoxLayout

import extras
import settings
from slicer import machine_file, profiles, schema
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.planning_page import number_field, parse_number
from ui.widgets import Button, Segmented, SwitchRow, label


class PrinterDialog(Dialog):
    def __init__(self, parent):
        super().__init__(parent, "Your printer", "printer", width=620)
        self.saved: str | None = None
        self.body.addWidget(label(
            "Nothing is preset: enter the values of your machine. They stay on this computer and can be changed later.", "Muted", wrap=True))
        asked = [m.describe for m in extras.active() if hasattr(m, "describe")]
        if not asked:
            self.body.addWidget(label("Rectangular beds with the origin at the front left corner only: delta printers are not supported yet.", "Muted", wrap=True))
        self.machine: machine_file.Machine | None = None
        row = QHBoxLayout()
        self.read_btn = Button("Read a file made for this printer…", "folder", "outlined")
        self.read_btn.setAutoDefault(False)
        self.read_btn.clicked.connect(self.read_file)
        row.addWidget(self.read_btn)
        row.addStretch(1)
        self.body.addLayout(row)
        self.read_note = label("The simplest way for Bambu Lab, Prusa, Creality…: slice anything with the slicer you already use for this printer, "
                               "and open the G-code or the project here. Its start, end and change G-codes are taken with it.", "Muted", wrap=True)
        self.body.addWidget(self.read_note)
        self.body.addWidget(label("Name", "Strong"))
        self.name = QLineEdit()
        self.name.setAccessibleName("Name")
        self.body.addWidget(self.name)
        self.body.addWidget(label("Firmware", "Strong"))
        self.firmware = Segmented([("klipper", "Klipper"), ("marlin", "Marlin"), ("reprap", "RepRap (Duet)"), ("smoothie", "Smoothie"), ("repetier", "Repetier")], "")
        self.body.addWidget(self.firmware)
        self.body.addWidget(label("Extruder", "Strong"))
        self.drive = Segmented([("direct", "On the head (direct)"), ("bowden", "Remote, with a tube (Bowden)")], "")
        self.body.addWidget(self.drive)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.fields = {}
        for r, (key, text) in enumerate((("bed_x", "Bed width (X)"), ("bed_y", "Bed depth (Y)"), ("bed_z", "Printing height (Z)"),
                                         ("nozzle_diameter", "Nozzle diameter"))):
            f = number_field(None, "")
            f.setAccessibleName(text)
            grid.addWidget(label(text, "Strong"), r, 0)
            grid.addWidget(f, r, 1)
            grid.addWidget(label("mm", "Muted"), r, 2)
            self.fields[key] = f
        grid.setColumnStretch(0, 1)
        self.body.addLayout(grid)
        self.ejects = SwitchRow("It takes its parts off by itself", "Belt, arm, push by the head… Shows the pages to print in series. "
                                "Can be changed in the settings.", False)
        self.body.addWidget(self.ejects)
        self.more_rows = QVBoxLayout()              # lines of the features of src/extras
        self.more_rows.setSpacing(8)
        self.filled, self.given = [], []            # called with the values of a file, and to get those of the lines
        self.body.addLayout(self.more_rows)
        for m in asked:
            m(self)
        self.body.addWidget(label(
            "The start and end G-code is a plain heating and homing sequence, and the retraction a usual starting value. "
            "Read them in the printer settings before the first print.", "Muted", wrap=True))
        self.error = label("", "Muted", wrap=True)
        self.body.addWidget(self.error)
        self.add_button("later", "Later", "outlined")
        self.add_button("save", "Save the printer", "filled", "check", closes=False, on_click=self.save, default=True)

    def read_file(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "File made for this printer", "", "G-code or project (*.gcode *.bgcode *.3mf *.gco *.g);;All files (*)")
        if name:
            self.use_file(Path(name))

    def use_file(self, path: Path) -> None:
        try:
            m = machine_file.read(path)
        except (machine_file.MachineError, OSError, ValueError) as exc:
            self.error.setText(str(exc))
            return
        self.machine = m
        self.error.setText("")
        self.name.setText(self.name.text().strip() or m.name)
        self.firmware._buttons[m.values["gcode_flavor"]].setChecked(True)
        self.drive._buttons["bowden" if m.values.get("retraction_length", 0) > 2.5 else "direct"].setChecked(True)
        for key, f in self.fields.items():
            f.setText(f"{m.values[key]:g}")
        for told in self.filled:
            told(m.values)
        notes = [f"Read in {path.name}", *m.notes]
        if m.missing:
            notes.append(f"Values its G-codes may ask for and that are not known here: {', '.join(m.missing)}")
        self.read_note.setText("\n".join(tr(n) + "." for n in notes))

    def save(self) -> None:
        try:
            values = {}
            for key, f in self.fields.items():
                try:
                    values[key] = parse_number(f.text())
                except ValueError:
                    raise ValueError("Enter numbers for the sizes and the nozzle") from None
            if not self.name.text().strip() or None in values.values() or not self.firmware.value() or not self.drive.value():
                raise ValueError("Fill in every line")
            name = self.name.text().strip()
            if name in profiles.names(schema.PRINTER):
                raise ValueError("A printer with this name already exists")
            made = profiles.printer(self.firmware.value(), self.drive.value(), **values)
            if self.machine is not None:            # what was typed afterwards wins
                made = {**made, **self.machine.values, **{k: made[k] for k in ("gcode_flavor", *values)}}
            for told in self.given:
                made.update(told(values))
            if self.ejects.isChecked():
                made["eject_enable"] = True
                settings.save_options(series_mode=True)
            profiles.save(schema.PRINTER, name, made)
        except (ValueError, OSError) as exc:
            self.error.setText(str(exc))
            return
        self.saved = name
        self.result_key = "save"
        self.accept()
