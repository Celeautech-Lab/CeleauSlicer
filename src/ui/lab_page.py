"""Lab page (engineer mode): measured materials, print history, tests of real parts."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import QDateTime, QLocale, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemDelegate, QAbstractItemView, QCheckBox, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit, QScrollArea, QStackedWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

import lab
import sequencer
from slicer import schema, specimens
from ui import dialogs, i18n
from ui.dialogs import Dialog
from ui.planning_page import parse_number
from ui.plans_view import PlansView
from ui.widgets import AppBar, Button, Card, Combo, EmptyState, MetricTile, Segmented, Stepper, label

STATES = {"generated": "Generated", "complete": "Printed", "cancelled": "Cancelled", "error": "Error"}


def group_title(key: str) -> str:
    g = specimens.BY_KEY.get(key)
    return g.title if g else key


def _num(value: float | None, digits: int = 1) -> str:
    return "" if value is None else f"{value:.{digits}f}"


def _setting(key: str, value) -> str:
    s = schema.BY_KEY[key]
    return f"{i18n.tr(s.label)} {value if isinstance(value, str) else format(value, 'g')} {s.unit or ''}".strip()


def _when(iso: str) -> str:
    return QLocale().toString(QDateTime.fromString(iso, Qt.DateFormat.ISODate), "d MMM yyyy HH:mm")


class EntryTable(QTableWidget):
    """Enter goes to the line below, as in a spreadsheet: a column of results is typed in one go."""

    def closeEditor(self, editor, hint) -> None:  # noqa: N802
        row, column = self.currentRow(), self.currentColumn()
        super().closeEditor(editor, hint)
        if hint == QAbstractItemDelegate.EndEditHint.SubmitModelCache and row + 1 < self.rowCount():
            self.setCurrentCell(row + 1, column)


def _table(columns: list[str], stretch: int = 0) -> QTableWidget:
    t = EntryTable(0, len(columns))
    t.setHorizontalHeaderLabels(columns)
    t.verticalHeader().hide()
    t.setShowGrid(False)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    return t


def _cell(text: str, editable: bool = False, left: bool = False) -> QTableWidgetItem:
    c = QTableWidgetItem(text)
    c.setTextAlignment((Qt.AlignmentFlag.AlignLeft if left else Qt.AlignmentFlag.AlignRight) | Qt.AlignmentFlag.AlignVCenter)
    if not editable:
        c.setFlags(c.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return c


class BarsDialog(Dialog):
    """Which test bars to print for a material."""

    def __init__(self, parent, name: str):
        super().__init__(parent, "Test bars of a material", "lab", width=600)
        self.body.addWidget(label(
            "The bars are sliced with the current printer, filament and process profiles. The sheet will only hold for these settings.",
            "Muted", wrap=True))
        self.body.addWidget(label("Material", "Strong"))
        self.name = QLineEdit(name)
        self.name.setPlaceholderText("Brand, type, color, batch of the spool")
        self.name.setAccessibleName("Material")
        self.body.addWidget(self.name)
        self.body.addWidget(label("Bars", "Strong"))
        self.checks = {}
        for g in specimens.GROUPS:
            box = QCheckBox(g.title)
            box.setChecked(g.key in ("tension_XY", "tension_ZX", "bending_XY"))
            box.toggled.connect(self._refresh)
            self.checks[g.key] = box
            self.body.addWidget(box)
        self.body.addWidget(label("Tension bars", "Strong"))
        self.size_choice = Segmented([("small", "Small, 75 mm"), ("standard", "ISO 527-2 type 1A, 170 mm")], "small")
        self.size_choice.changed.connect(self._refresh)
        self.body.addWidget(self.size_choice)
        row = QHBoxLayout()
        row.addWidget(label("Bars of each kind", "Strong"), 1)
        self.copies = Stepper(1, 20, 5)
        self.copies.valueChanged.connect(self._refresh)
        row.addWidget(self.copies)
        self.body.addLayout(row)
        self.summary = label("", "Muted", wrap=True)
        self.body.addWidget(self.summary)
        self.add_button("cancel", "Cancel", "outlined")
        self._ok = self.add_button("add", "Add the plates", "filled", "check")
        self.name.textChanged.connect(self._refresh)
        self._refresh()

    def keys(self) -> list[str]:
        return [k for k, box in self.checks.items() if box.isChecked()]

    def _refresh(self, *_args) -> None:
        groups = [specimens.BY_KEY[k] for k in self.keys()]
        self._ok.setEnabled(bool(groups) and bool(self.name.text().strip()))
        if not groups:
            self.summary.setText("Choose at least one kind of bar.")
            return
        n = sum(self.copies.value() * (len(specimens.INFILL_CASES) if g.infill else 1) for g in groups)
        top = max(specimens.expected_force(g, self.size_choice.value()) for g in groups)
        lines = [f"{n} bars. For a strength of 60 MPa, the machine must reach {top:.0f} N."]
        if self.copies.value() < 5:
            lines.append("Fewer than 5 bars: the value to design with will be very low, or missing.")
        if any(g.key == "tension_XZ" for g in groups):
            lines.append("Tension on edge: remove the supports, then sand the marked face lengthwise. A mark there makes the bar break too early.")
        if self.size_choice.value() == "standard" and any(g.key == "tension_ZX" for g in groups):
            lines.append("Upright 170 mm bars wobble and often fail: the small ones are safer.")
        self.summary.setText("\n".join(lines))


class PartTestDialog(Dialog):
    def __init__(self, parent, record: dict):
        super().__init__(parent, "Test of a part", "lab", width=480)
        self.record, self.values = record, None
        self.fields = {}
        for key, title, hint in (("number", "Part number", sequencer.show_parts(record["numbers"])), ("load", "Load", "Bending on the arm, 40 mm from the wall"),
                                 ("force", "Highest force", "85 N or 8.5 kg"), ("place", "Where it broke", "Root of the arm, between two layers"),
                                 ("note", "Note", "")):
            self.body.addWidget(label(title, "Strong"))
            f = QLineEdit()
            f.setPlaceholderText(hint)
            f.setAccessibleName(title)
            self.fields[key] = f
            self.body.addWidget(f)
        self.broke = QCheckBox("The part broke")
        self.broke.setChecked(True)
        self.body.addWidget(self.broke)
        self.error = label("", "Muted", wrap=True)
        self.body.addWidget(self.error)
        self.add_button("cancel", "Cancel", "outlined")
        self.add_button("add", "Add the test", "filled", "check", closes=False, on_click=self._add)

    def _add(self) -> None:
        text = {k: f.text() for k, f in self.fields.items()}
        try:
            number = int(text["number"]) if text["number"].strip().isdigit() else 0
            lab.add_part_test(self.record["id"], number, text["load"], lab.parse_force(text["force"]), self.broke.isChecked(), text["place"], text["note"])
        except ValueError as exc:
            self.error.setText(str(exc)[0].upper() + str(exc)[1:])
            return
        self.result_key = "add"
        self.accept()


class LabPage(QWidget):
    message = Signal(str)
    plates_added = Signal()
    bench_wanted = Signal()

    def __init__(self, workspace, parent: QWidget | None = None):
        super().__init__(parent)
        self.ws = workspace
        self._bars: list[dict] = []
        self._prints: list[dict] = []
        self._filling = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        bar = AppBar("Lab")
        self.view = Segmented([("materials", "Materials"), ("plans", "Experiments"), ("history", "History")], "materials")
        self.view.changed.connect(lambda k: self.pages.setCurrentIndex(("materials", "plans", "history").index(k)))
        benches = Button("Test benches…", "bench", "text")
        benches.clicked.connect(self.bench_wanted)
        bar.actions.addWidget(benches)
        bar.actions.addWidget(self.view)
        root.addWidget(bar)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)
        self.pages.addWidget(self._materials_view())
        self.plans = PlansView(workspace, _table, _cell, self._fit)
        self.plans.message.connect(self.message)
        self.plans.plates_added.connect(self.plates_added)
        self.pages.addWidget(self.plans)
        self.pages.addWidget(self._history_view())

    @staticmethod
    def _scroll(inner: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        return area

    # ------------------------------------------------------------ materials
    def _materials_view(self) -> QWidget:
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(24, 20, 24, 24)
        col.setSpacing(16)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.choice = Combo()
        self.choice.setProperty("raw", True)
        self.choice.setMinimumWidth(320)
        self.choice.setAccessibleName("Material")
        self.choice.currentIndexChanged.connect(self._show_material)
        row.addWidget(self.choice)
        add = Button("New test bars…", "plus", "filled")
        add.clicked.connect(self.new_bars)
        row.addWidget(add)
        row.addStretch(1)
        self.export_btn = Button("Export (CSV)…", "save", "outlined")
        self.export_btn.clicked.connect(self.export)
        self.delete_btn = Button("Delete", "close", "outlined")
        self.delete_btn.clicked.connect(self.delete_material)
        row.addWidget(self.export_btn)
        row.addWidget(self.delete_btn)
        col.addLayout(row)

        self.empty = EmptyState("lab", "No measured material", "Print test bars, break them, then enter the forces here. "
                                "The sheet gives the strength of your own prints, in each direction.")
        col.addWidget(self.empty, 1)
        self.sheet = QWidget()
        inside = QVBoxLayout(self.sheet)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(16)
        card = Card("Material sheet", None, "check")
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.flat_tile = MetricTile("check", "Design, in the layers")
        self.up_tile = MetricTile("layers", "Design, between layers")
        self.ratio_tile = MetricTile("transition", "Between / in the layers")
        self.mod_tile = MetricTile("lab", "Modulus, flat")
        for t in (self.flat_tile, self.up_tile, self.ratio_tile, self.mod_tile):
            tiles.addWidget(t, 1)
        card.body.addLayout(tiles)
        self.summary = _table(["Bars", "Walls", "Infill", "Tested", "Mean (MPa)", "Deviation (MPa)", "Design (MPa)", "Modulus (MPa)"])
        self.summary.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        card.body.addWidget(self.summary)
        self.note = label("", "Muted", wrap=True)
        self.note.setProperty("raw", True)      # translated piece by piece
        card.body.addWidget(self.note)
        inside.addWidget(card)
        card = Card("Bars", "Measure the width and the thickness of each bar, then enter its highest force (N, or kg from a hanging scale). "
                    "On a plate, bars are numbered from front to back, then from left to right.", "sequence")
        self.import_btn = Button("Machine files…", "folder", "outlined")
        self.import_btn.setToolTip("One file per bar, in the order of the table, from the selected row")
        self.import_btn.clicked.connect(self.import_files)
        card.trailing.addWidget(self.import_btn)
        self.table = _table(["Bars", "Batch", "No.", "Width (mm)", "Thickness (mm)", "Span (mm)", "Max force (N)", "Stress (MPa)", "Modulus (MPa)", "Keep"])
        self.table.itemChanged.connect(self._edited)
        card.body.addWidget(self.table)
        inside.addWidget(card)
        inside.addStretch(1)
        col.addWidget(self.sheet)
        return self._scroll(inner)

    def refresh(self) -> None:
        """Reads the lab again; called when the page is shown."""
        try:
            self._materials = lab.materials()
            self._prints = lab.prints()
            self.plans.refresh()
        except (OSError, sqlite3.Error) as exc:
            dialogs.error(self.window(), "Lab not available", str(exc))
            return
        kept = self.choice.currentData()
        self.choice.blockSignals(True)
        self.choice.clear()
        for m in self._materials:
            self.choice.addItem(m["name"], m["id"])
        if kept is not None:
            self.choice.setCurrentIndex(max(0, self.choice.findData(kept)))
        self.choice.blockSignals(False)
        self._show_material()
        self._show_history()

    def material(self) -> dict | None:
        i = self.choice.currentIndex()
        return self._materials[i] if 0 <= i < len(self._materials) else None

    def _show_material(self, *_args) -> None:
        m = self.material()
        for w in (self.sheet, self.export_btn, self.delete_btn, self.choice):
            w.setVisible(m is not None)
        self.empty.setVisible(m is None)
        if m is None:
            return
        self._bars = lab.bars(m["id"])
        self._filling = True
        self.table.setRowCount(len(self._bars))
        for r, b in enumerate(self._bars):
            title = i18n.tr(group_title(b["grp"])) + (f" {b['walls']}/{b['infill']:g} %" if b["grp"] == "infill" else "")
            values = [(title, False), (str(b["batch"]), False), (str(b["number"]), False), (_num(b["width"], 2), True), (_num(b["thickness"], 2), True),
                      (_num(b["span"]) or "—", b["kind"] == "bending"), (_num(b["force"]), True), (_num(lab.stress(b)), False),
                      (_num(lab.modulus(b), 0), False)]
            for c, (text, editable) in enumerate(values):
                self.table.setItem(r, c, _cell(text, editable, c == 0))
            keep = _cell("")
            keep.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsSelectable)
            keep.setCheckState(Qt.CheckState.Unchecked if b["excluded"] else Qt.CheckState.Checked)
            self.table.setItem(r, 9, keep)
        self._filling = False
        self._fit(self.table, 14)
        self._show_results(m)

    @staticmethod
    def _fit(table: QTableWidget, most: int) -> None:
        rows = min(max(table.rowCount(), 1), most)
        table.setFixedHeight(table.horizontalHeader().sizeHint().height() + 8 + sum(table.rowHeight(r) for r in range(rows)) if table.rowCount() else 60)

    def _show_results(self, m: dict) -> None:
        found = lab.results(self._bars)
        self.summary.setRowCount(len(found))
        for r, x in enumerate(found):
            values = [i18n.tr(group_title(x.group)), str(x.walls), f"{x.infill:g} %", f"{x.tested}/{x.planned}", _num(x.mean), _num(x.deviation),
                      _num(x.low), _num(x.modulus, 0)]
            for c, text in enumerate(values):
                self.summary.setItem(r, c, _cell(text or "—", False, c == 0))
        self._fit(self.summary, 12)
        first = {}
        for x in found:
            if x.mean is not None and x.group != "infill":
                first.setdefault(x.group, x)

        def show(tile, orientation):
            x = first.get(f"tension_{orientation}") or first.get(f"bending_{orientation}")
            kind = "" if x is None else "Tension" if x.group.startswith("tension") else "Bending"
            tile.set_value("—" if x is None or x.low is None else f"{x.low:.1f} MPa",
                           None if x is None else kind if x.low is not None else "At least 3 bars needed")
        show(self.flat_tile, "XY")
        show(self.up_tile, "ZX")
        ratio = lab.layer_ratio(found)
        self.ratio_tile.set_value("—" if ratio is None else f"{100 * ratio:.0f} %")
        flat = [x for x in found if x.group in ("tension_XY", "bending_XY") and x.modulus]
        self.mod_tile.set_value(f"{flat[0].modulus:.0f} MPa" if flat else "—")
        kept = ", ".join(_setting(k, v) for k, v in m["conditions"].items() if k in schema.BY_KEY)
        self.note.setText(i18n.tr("Design value: 9 bars out of 10 are stronger, with 95 % confidence. Short static load, at the temperature of the test: "
                                  "no fatigue, creep, shock or heat. With infill, the stress is an average over the outside section.")
                          + "\n" + i18n.tr("Printed with:") + " " + kept)

    def _edited(self, cell: QTableWidgetItem) -> None:
        if self._filling:
            return
        bar = self._bars[cell.row()]
        try:
            if cell.column() == 9:
                lab.set_bar(bar["id"], excluded=int(cell.checkState() == Qt.CheckState.Unchecked))
            elif cell.column() == 6:
                # A force typed by hand replaces the values read from a file.
                lab.set_bar(bar["id"], force=lab.parse_force(cell.text()), slope=None, modulus=None)
            else:
                lab.set_bar(bar["id"], **{{3: "width", 4: "thickness", 5: "span"}[cell.column()]: parse_number(cell.text())})
        except ValueError as exc:
            text = str(exc) if "force" in str(exc) or "positive" in str(exc) else "Invalid value"
            self.message.emit(text[0].upper() + text[1:])
        self._show_material()

    def new_bars(self) -> None:
        m = self.material()
        dlg = BarsDialog(self.window(), m["name"] if m else i18n.tr(self.ws.project.presets["filament"]))
        dlg.exec()
        if dlg.result_key != "add":
            return
        p = self.ws.project
        try:
            plates, bars = specimens.build(p, dlg.keys(), dlg.copies.value(), dlg.size_choice.value())
            config = {**p.config["printer"], **p.config["filament"], **p.config["process"]}
            mid = lab.add_bars(dlg.name.text(), lab.conditions(config, more=False), bars)
        except (ValueError, OSError, sqlite3.Error) as exc:
            dialogs.error(self.window(), "Not added", str(exc)[0].upper() + str(exc)[1:])
            return
        for q in plates:
            q.name = i18n.tr(q.name)
        self.ws.add_plates(plates)
        self.refresh()
        self.choice.setCurrentIndex(self.choice.findData(mid))
        self.message.emit(f"{len(bars)} bars added: number each one with a pen when you take it off the bed")
        self.plates_added.emit()

    def import_files(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, "Files of the testing machine", "", "Text tables (*.csv *.txt *.tsv);;All files (*)")
        if names:
            self.load_files([Path(n) for n in sorted(names)])

    def load_files(self, files: list[Path]) -> None:
        start = max(0, self.table.currentRow())
        done, failed = 0, []
        for file, bar in zip(files, self._bars[start:]):
            try:
                lab.set_bar(bar["id"], **lab.measures(bar, lab.read_curve(file)))
                done += 1
            except (OSError, ValueError) as exc:
                failed.append(f"{file.name}: {i18n.tr(str(exc))}")
        failed += [f"{f.name}: {i18n.tr('no bar left in the table')}" for f in files[len(self._bars) - start:]]
        self._show_material()
        if failed:
            dialogs.error(self.window(), "Some files were not read", "\n".join(failed))
        if done:
            self.message.emit(f"{done} file(s) read: check that each one is on the right bar")

    def export(self) -> None:
        m = self.material()
        stem = "".join(c if c.isalnum() or c in " ._-" else "_" for c in m["name"]).strip() or "material"
        name, _ = QFileDialog.getSaveFileName(self, "Export the material sheet", str(Path.home() / f"{stem}.csv"), "CSV (*.csv)")
        if name:
            try:
                lab.export_material(m, Path(name), i18n.tr, group_title)
                self.message.emit(f"{Path(name).name} saved")
            except OSError as exc:
                dialogs.error(self.window(), "Not saved", str(exc))

    def delete_material(self) -> None:
        m = self.material()
        if dialogs.ask(self.window(), "Delete this material?", f"{m['name']} and all its measurements will be deleted. This cannot be undone.",
                       [("cancel", "Cancel", "outlined"), ("delete", "Delete", "filled")], "warning") == "delete":
            lab.delete_material(m["id"])
            self.refresh()

    # ------------------------------------------------------------ history
    def _history_view(self) -> QWidget:
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(24, 20, 24, 24)
        col.setSpacing(16)
        self.no_print = EmptyState("clock", "No print yet", "Every series you generate is listed here, with the settings of each part.")
        col.addWidget(self.no_print, 1)
        self.history = QWidget()
        inside = QVBoxLayout(self.history)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(16)
        card = Card("Prints", "A generated file is marked as printed when the Printer page sees it end.", "clock")
        self.print_table = _table(["Series", "Date", "File", "Parts", "State", "Tests"])
        self.print_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.print_table.itemSelectionChanged.connect(self._show_print)
        card.body.addWidget(self.print_table)
        inside.addWidget(card)
        card = Card("Tests on the parts", "Pull, bend or load a real part, then enter what happened. These results will correct the strength "
                    "prediction when it exists.", "lab")
        self.test_btn = Button("Add a test…", "plus", "outlined")
        self.test_btn.clicked.connect(self.add_test)
        self.drop_btn = Button("Delete the test", None, "outlined")
        self.drop_btn.clicked.connect(self.delete_test)
        card.trailing.addWidget(self.drop_btn)
        card.trailing.addWidget(self.test_btn)
        self.made = label("", "Muted", wrap=True)
        self.made.setProperty("raw", True)
        card.body.addWidget(self.made)
        self.test_table = _table(["Load", "Part", "Force (N)", "Result", "Where", "Note"])
        self.test_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        card.body.addWidget(self.test_table)
        inside.addWidget(card)
        inside.addStretch(1)
        col.addWidget(self.history)
        return self._scroll(inner)

    def record(self) -> dict | None:
        r = self.print_table.currentRow()
        return self._prints[r] if 0 <= r < len(self._prints) else None

    def _show_history(self) -> None:
        kept = self.record()
        self.no_print.setVisible(not self._prints)
        self.history.setVisible(bool(self._prints))
        self.print_table.blockSignals(True)
        self.print_table.setRowCount(len(self._prints))
        for r, p in enumerate(self._prints):
            state = i18n.tr(STATES.get(p["state"], p["state"]))
            if p["done"] is not None and p["state"] != "complete":
                state += f" ({p['done']}/{len(p['numbers'])})"
            for c, text in enumerate((p["title"], _when(p["date"]), p["file"], sequencer.show_parts(p["numbers"]), state, str(p["tests"] or "—"))):
                self.print_table.setItem(r, c, _cell(text, False, True))
        self._fit(self.print_table, 9)
        if self._prints:
            ids = [p["id"] for p in self._prints]
            self.print_table.selectRow(ids.index(kept["id"]) if kept and kept["id"] in ids else 0)
        self.print_table.blockSignals(False)
        self._show_print()

    def _show_print(self) -> None:
        p = self.record()
        if p is None:
            return
        lines, first = [], 1
        for q in p["plates"]:
            s = q["settings"]
            text = f"{q['name']} — " + i18n.tr("parts") + f" {first}-{first + q['count'] - 1}" if q["count"] > 1 else f"{q['name']} — " + i18n.tr("part") + f" {first}"
            if s:
                text += " · " + q.get("filament", "") + " · " + ", ".join(
                    _setting(k, s[k])
                    for k in ("layer_height", "wall_count", "infill_density", "nozzle_temperature") if k in s)
            lines.append(text)
            if any(o.get("changes") for o in q.get("objects", ())):
                text += " · " + i18n.tr("some objects have their own settings")
                lines[-1] = text
            first += q["count"]
        self.made.setText("\n".join(lines[:12]) + (f"\n{i18n.tr('The same order repeats at each cycle.')}" if p["total"] >= first else ""))
        self._tests = lab.part_tests(p["id"])
        self.test_table.setRowCount(len(self._tests))
        for r, t in enumerate(self._tests):
            for c, text in enumerate((t["load"] or "—", str(t["number"]), _num(t["force"]), i18n.tr("Broken" if t["broke"] else "Held"), t["place"], t["note"])):
                self.test_table.setItem(r, c, _cell(text, False, True))
        self._fit(self.test_table, 10)
        self.drop_btn.setEnabled(bool(self._tests))

    def add_test(self) -> None:
        dlg = PartTestDialog(self.window(), self.record())
        dlg.exec()
        if dlg.result_key == "add":
            self.refresh()

    def delete_test(self) -> None:
        r = self.test_table.currentRow()
        if not 0 <= r < len(self._tests):
            self.message.emit("Select a test first")
            return
        if dialogs.ask(self.window(), "Delete this test?", "This cannot be undone.",
                       [("cancel", "Cancel", "outlined"), ("delete", "Delete", "filled")], "warning") == "delete":
            lab.delete_part_test(self._tests[r]["id"])
            self.refresh()
