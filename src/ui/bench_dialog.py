"""Test benches: choose what to test and its values, then, once printed, the best cell (slicer/bench.py)."""

from __future__ import annotations

import copy

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QListWidget, QVBoxLayout, QWidget

import gcode_meta
from slicer import bench, engine, job, schema
from slicer.project import Project
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.settings_panel import _NoWheel
from ui.tasks import Task
from ui.widgets import Button, Combo, NumberBox, label

PICTURE = 300


def value_text(key: str, value) -> str:
    """A value with its unit, or the name of a choice."""
    s = schema.BY_KEY.get(key)
    if isinstance(value, bool):
        return tr("Yes") if value else tr("No")
    if isinstance(value, str):
        return tr(next((c[1] for c in s.choices if c[0] == value), value))
    return f"{value:g}" + (f" {tr(s.unit)}" if s and s.unit else "")


class AxisBox(QWidget):
    """A setting, its two ends and how many values."""

    def __init__(self, title: str, changed, parent=None):
        super().__init__(parent)
        self._changed, self._quiet = changed, False
        self.first, self.shape = title == "Values", "tile"
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        head = label(title, "Strong")
        head.setMinimumWidth(130)
        grid.addWidget(head, 0, 0)
        self.setting = Combo()
        self.setting.setAccessibleName(title)
        self.setting.setProperty("raw", True)             # filled with names already translated
        self.setting.setMaxVisibleItems(26)
        self.setting.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)       # its long names must not push the title
        self.setting.setMinimumContentsLength(12)
        self.setting.installEventFilter(_NoWheel(self))
        self.setting.activated.connect(self._chosen)
        grid.addWidget(self.setting, 0, 1, 1, 5)
        self.fixed = label("", "Strong")
        self.fixed.setProperty("raw", True)
        grid.addWidget(self.fixed, 0, 1, 1, 5)
        self.low, self.high, self.count = NumberBox(), NumberBox(), NumberBox()
        self.count.setDecimals(0)
        self.count.setRange(2, 16)
        self._row = []
        for c, (text, w) in enumerate((("From", self.low), ("To", self.high), ("Number", self.count))):
            name = label(text, "CardSubtitle")
            name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(name, 1, 2 * c)
            grid.addWidget(w, 1, 2 * c + 1)
            w.setAccessibleName(text)
            w.setMinimumWidth(84)
            w.valueChanged.connect(self._edited)
            self._row += [name, w]
        self.list = label("", "Muted", wrap=True)
        self.list.setProperty("raw", True)
        grid.addWidget(self.list, 2, 0, 1, 6)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        grid.setColumnStretch(5, 1)

    def fill(self, choices: list[tuple[str, str]]) -> None:
        self.setting.clear()
        for key, text in choices:
            self.setting.addItem(text, key)

    def show_axis(self, project: Project, key: str | None, shape: str, free: bool, short: bool = False) -> None:
        """``key``: a setting, "" when the values are drawn in the piece, None for no axis."""
        self._project, self.shape, self._short = project, shape, short
        self.setting.setVisible(free)
        self.fixed.setVisible(not free)
        if free:
            self.setting.setCurrentIndex(max(0, self.setting.findData(key)))
        elif key is not None:
            self.fixed.setText(bench.name(key, tr) if key else tr(bench.DRAWN[shape][0]))
        self._show(key)

    def _show(self, key: str | None) -> None:
        self.key, self._choices = key, bench.options(key) if key else None
        numbers = key is not None and self._choices is None
        for w in self._row:
            w.setVisible(numbers)
        self.list.setVisible(key is not None)
        if numbers:
            self._quiet = True
            unit = schema.BY_KEY[key].unit if key else bench.DRAWN[self.shape][1]
            lo, hi = (schema.BY_KEY[key].lo, schema.BY_KEY[key].hi) if key else bench.DRAWN[self.shape][2:4]
            d = bench.digits(key, self.shape)
            a, b, n = bench.suggested(self._project, key, self.shape, self.first, self._short)
            for w, v in ((self.low, a), (self.high, b)):
                w.setDecimals(d)
                w.setRange(lo, min(hi, 1e6))
                w.setSingleStep(max(10 ** -d, round(abs(b - a) / max(1, n - 1), d)))
                w.setSuffix(f" {tr(unit)}" if unit else "")
                w.setValue(v)
            self.count.setValue(n)
            self._quiet = False
        self._write()

    def _chosen(self, *_args) -> None:
        self._show(self.setting.currentData())
        self._changed()

    def _edited(self, *_args) -> None:
        if not self._quiet:
            self._write()
            self._changed()

    def _write(self) -> None:
        try:
            axis = self.axis()
        except ValueError as exc:
            self.list.setText(tr(str(exc).capitalize()))
            return
        if axis is not None:
            self.list.setText("   ".join(f"{n}: {value_text(axis.key, v)}" for n, v in zip(axis.labels, axis.values)) if self._choices else " · ".join(axis.labels))

    def rows(self) -> int:
        return int(self.count.value()) if self.key is not None and not self._choices else 0

    def fewer(self) -> None:
        self._quiet = True
        self.count.setValue(self.count.value() - 1)
        self._quiet = False
        self._write()

    def axis(self) -> bench.Axis | None:
        if self.key is None:
            return None
        if self._choices:
            return bench.Axis(self.key, list(self._choices))
        return bench.Axis(self.key, bench.spread(self.low.value(), self.high.value(), int(self.count.value()), bench.digits(self.key, self.shape)))


class BenchDialog(Dialog):
    """``project``: only read. ``make`` holds what to add once accepted."""

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)                        # the widths of the texts are only known with the style of the window
        self.list.setFixedWidth(max(200, self.list.sizeHintForColumn(0) + 2 * self.list.frameWidth() + self.list.verticalScrollBar().sizeHint().width() + 12))

    def __init__(self, parent, project: Project, recipe: str = "temperature"):
        super().__init__(parent, "Test benches", "bench", width=930)
        self.snapshot = Project()
        self.snapshot.config, self.snapshot.extra = copy.deepcopy(project.config), copy.deepcopy(project.extra)
        self.make = None
        self._task: Task | None = None
        self._late = False
        row = QHBoxLayout()
        row.setSpacing(18)
        self.body.addLayout(row)
        self.list = QListWidget()
        self.list.setAccessibleName("Benches")
        for r in bench.RECIPES:
            self.list.addItem(tr(r.title))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFixedWidth(200)
        row.addWidget(self.list)
        col = QVBoxLayout()
        col.setSpacing(12)
        row.addLayout(col, 1)
        self.tip = label("", "Muted", wrap=True)
        self.tip.setMinimumHeight(56)
        self.tip.setAlignment(Qt.AlignmentFlag.AlignTop)
        col.addWidget(self.tip)
        self.piece = QWidget()
        line = QHBoxLayout(self.piece)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(label("Piece", "Strong"))
        self.shape = Combo()
        self.shape.setAccessibleName("Piece")
        for key, s in bench.SHAPES.items():
            if s.kind != "drawn":
                self.shape.addItem(s.title, key)
        self.shape.setCurrentIndex(self.shape.findData("tile"))
        self.shape.activated.connect(self._piece)
        line.addWidget(self.shape, 1)
        col.addWidget(self.piece)
        usable = sorted(((s.key, bench.name(s.key, tr)) for s in schema.SETTINGS if bench.usable(s)), key=lambda q: q[1].lower())
        self.a = AxisBox("Values", self._soon)
        self.a.fill(usable)
        self.b = AxisBox("Second setting", self._soon)
        self.b.fill([(None, tr("None")), *usable])
        self.b.setting.activated.connect(self._second)
        col.addWidget(self.a)
        col.addWidget(self.b)
        col.addStretch(1)
        side = QVBoxLayout()
        row.addLayout(side)
        self.picture = label("")
        self.picture.setFixedSize(PICTURE, PICTURE)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(self.picture)
        self.facts = label("", "Muted", wrap=True)
        self.facts.setProperty("raw", True)
        self.facts.setFixedWidth(PICTURE)
        self.facts.setMinimumHeight(96)
        self.facts.setAlignment(Qt.AlignmentFlag.AlignTop)
        side.addWidget(self.facts)
        side.addStretch(1)
        self.add_button("cancel", "Cancel", "outlined")
        self.ok = self.add_button("add", "Add to the bed", "filled", "check", default=True)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._draw)
        self.finished.connect(self._stop)
        self.list.currentRowChanged.connect(self._recipe)
        self.list.setCurrentRow([r.key for r in bench.RECIPES].index(recipe))

    # ------------------------------------------------------------ choices
    @property
    def recipe(self) -> bench.Recipe:
        return bench.RECIPES[self.list.currentRow()]

    def _shape(self) -> str:
        return self.shape.currentData() if self.recipe.key == "grid" else self.recipe.shape

    def _recipe(self, *_args) -> None:
        r = self.recipe
        self.tip.setText(r.tip)
        self.piece.setVisible(r.key == "grid")
        self.a.show_axis(self.snapshot, r.a, self._shape(), r.key == "grid", bool(r.b))
        self.b.show_axis(self.snapshot, r.b or None, self._shape(), True)
        self._shrink()
        self._soon()

    def _shrink(self) -> None:
        """Fewer values than suggested when the bed is small."""
        while max(self.a.rows(), self.b.rows()) > 2:
            try:
                bench.build(self.snapshot, self.recipe.key, self.a.axis(), self.b.axis(), self._shape())
                return
            except ValueError:
                box = self.a if self.a.rows() >= self.b.rows() else self.b
                box.fewer()

    def _piece(self, *_args) -> None:
        self.a.show_axis(self.snapshot, self.a.key, self._shape(), True, self.b.key is not None)
        self.b.shape = self._shape()
        self._soon()

    def _second(self, *_args) -> None:
        """A second row of values: fewer of the first ones, so that they fit."""
        if self.a.key == "flow_ratio":
            self.a.show_axis(self.snapshot, self.a.key, self._shape(), self.recipe.key == "grid", self.b.key is not None)

    # ------------------------------------------------------------ preview
    def _soon(self) -> None:
        self.ok.setEnabled(False)
        self._timer.start()

    def _draw(self) -> None:
        """Built and sliced outside the interface, to show its size and its time."""
        if self._task is not None:
            self._task.stop, self._late = True, True
            return
        try:
            wanted = self.recipe.key, self.a.axis(), self.b.axis(), self._shape()
        except ValueError as exc:
            self._wrong(exc)
            return
        self.facts.setText(tr("Calculating…"))
        project = Project()
        project.config, project.extra = copy.deepcopy(self.snapshot.config), copy.deepcopy(self.snapshot.extra)

        def work(tick):
            plates = bench.build(project, *wanted)
            parts = [project.geometry(i) + np.array([*i.copies[0], 0], np.float32) for i in plates[0].items]
            size = np.ptp(np.concatenate(parts).reshape(-1, 3), axis=0)
            results = [job.slice_plate(project, p, lambda f: tick(f)) for p in plates]
            return (wanted, engine.picture(np.concatenate(parts), 2 * PICTURE), size, len(plates), sum(len(p.items) for p in plates),
                    sum(r.time_s for r in results), sum(job.total_grams(project, p, project.plate_config(p), r) for p, r in zip(plates, results)))
        self._task = Task(work, self)
        self._task.done.connect(self._drawn)
        self._task.start()

    def _drawn(self, result, error) -> None:
        self._task.wait()
        self._task = None
        if self._late:
            self._late = False
            self._draw()
            return
        if error is not None:
            self._wrong(error)
            return
        wanted, picture, size, plates, pieces, seconds, grams = result
        pm = QPixmap()
        pm.loadFromData(picture)
        pm.setDevicePixelRatio(2.0)
        self.picture.setPixmap(pm)
        lines = [tr(f"{size[0]:.0f} × {size[1]:.0f} × {size[2]:.0f} mm"), f"{gcode_meta.format_duration(seconds)} · {gcode_meta.format_mass(grams)}"]
        if plates > 1:
            lines.insert(0, tr(f"{plates} plates: this setting changes the whole plate"))
        elif pieces > 1:
            lines.insert(0, tr(f"{pieces} pieces"))
        lines += [tr(t) for t in self._warnings(wanted)]
        self.facts.setText("\n".join(lines))
        self._ready = wanted
        self.ok.setEnabled(True)

    def _warnings(self, wanted) -> list[str]:
        recipe, a, _b, shape = wanted
        out = []
        c = self.snapshot.config
        if a.key == "nozzle_temperature":
            out.append("Stay within the range printed on the spool.")
        if a.key == "retraction_length":
            out.append("Direct drive: 0 to 2 mm. Bowden: up to 6 mm.")
        if a.key == "pressure_advance":
            out.append("Direct drive: 0 to 0.1. Bowden: 0 to 1.")
        if shape == "wall" and a.key == "max_volumetric_speed":
            n = c["printer"]["nozzle_diameter"]
            cfg = {**c["process"], "nozzle_diameter": n, "layer_height": round(0.6 * n, 2), "outer_wall_width": round(1.3 * n, 2)}
            asked, reached = bench.reach(cfg, max(a.values))
            if asked > reached:
                out.append(f"The acceleration of the profile stops at {reached:.0f} mm/s here, the last value asks for {asked:.0f}: raise it, or lower the last value.")
        return out

    def _wrong(self, exc) -> None:
        text = str(exc)
        self.facts.setText(tr(text[:1].upper() + text[1:]))
        self.picture.setPixmap(QPixmap())
        self.ok.setEnabled(False)

    def _stop(self, code: int) -> None:
        self._timer.stop()
        if self._task is not None:
            self._task.stop = True
            self._task.wait()
        if code and self.result_key == "add":
            recipe, a, b, shape = self._ready
            self.make = lambda p: bench.build(p, recipe, a, b, shape, tr)


class ResultDialog(Dialog):
    """The bench as it stands on the bed: click the best one."""

    def __init__(self, parent, project: Project, plate):
        super().__init__(parent, "Best of the bench", "bench", width=560)
        self.project, self.plate, self.pick = project, plate, None
        b = plate.bench
        self.recipe = bench.BY_KEY[b["recipe"]]
        (ka, va), second = b["a"], b["b"]
        self.body.addWidget(label(self.recipe.tip, "Muted", wrap=True))
        kind = bench.SHAPES[b["shape"]].kind
        first = bench.place(ka, b["shape"], True)
        texts_a = [value_text(ka, v) if ka else f"{v:g} {bench.DRAWN[b['shape']][1]}" for v in va]
        texts_b = [value_text(second[0], v) for v in second[1]] if second else [""]
        alone = b["plate"]                                  # rank of the value that this plate is made for
        grid = QGridLayout()
        grid.setSpacing(6)
        self.cells: dict[tuple[int, int], Button] = {}

        def cell(i, j, row, column, text):
            w = Button(text, None, "outlined")
            w.setCheckable(True)
            w.setObjectName("Cell")
            w.setProperty("raw", True)
            w.clicked.connect(lambda _=False: self.choose(i, j))
            grid.addWidget(w, row, column)
            self.cells[i, j] = w
        if first == "plate":
            for j, text in enumerate(texts_b):
                cell(alone, j, len(texts_b) - j, 0, " · ".join(t for t in (texts_a[alone], text) if t))
        else:
            js = [alone] if alone is not None else list(range(len(texts_b)))
            if kind == "tile" and not second:               # laid out like on the bed
                xs = sorted({round(i.copies[0][0], 1) for i in plate.items})
                ys = sorted({round(i.copies[0][1], 1) for i in plate.items}, reverse=True)
                for n, item in enumerate(plate.items[:len(va)]):
                    cell(n, 0, 1 + ys.index(round(item.copies[0][1], 1)), xs.index(round(item.copies[0][0], 1)), texts_a[n])
            elif kind == "tile":
                for j in js:
                    for i in range(len(va)):
                        cell(i, j, 1 + len(texts_b) - j, i, f"{texts_a[i]}\n{texts_b[j]}")
            else:
                for c, j in enumerate(js):
                    if texts_b[j]:
                        head = label(texts_b[j], "Strong")
                        head.setProperty("raw", True)
                        head.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        grid.addWidget(head, 0, c)
                    for i in range(len(va)):
                        up = kind == "height"
                        cell(i, j, 1 + (len(va) - 1 - i if up else i), c, texts_a[i])
        self.body.addLayout(grid)
        self.where = label({"tile": "Seen from above, the front of the bed at the bottom.", "height": "From the top of the tower to its foot."}.get(kind, ""), "CardSubtitle")
        self.body.addWidget(self.where)
        self.what = label("Click the best one.", "Strong", wrap=True)
        self.what.setProperty("raw", True)
        self.what.setText(tr("Click the best one."))
        self.body.addWidget(self.what)
        self.add_button("cancel", "Cancel", "outlined")
        self.ok = self.add_button("write", "Write in the profiles", "filled", "check", default=True)
        self.ok.setEnabled(False)
        best = b.get("best")
        if best and tuple(best) in self.cells:
            self.choose(*best)

    def choose(self, i: int, j: int) -> None:
        for key, w in self.cells.items():
            w.setChecked(key == (i, j))
        self.pick = i, j
        found = bench.chosen(self.project, self.plate, i, j)
        lines = []
        for key, value in found:
            s = schema.BY_KEY[key]
            old = self.project.config[s.scope][key]
            lines.append(f"{bench.name(key, tr)}  {value_text(key, old)} → {value_text(key, value)}" if old != value else f"{bench.name(key, tr)}  {value_text(key, value)}")
        if self.recipe.key == "fit":
            gap = self.plate.bench["a"][1][i]
            lines.append(tr(f"In your drawings: holes {2 * gap:g} mm wider than what goes in them. Nothing to write in the profiles."))
        self.what.setText("\n".join(lines))
        self.ok.setEnabled(bool(found))
