"""Preview: the toolpaths of a plate, layer by layer."""

from __future__ import annotations

import json
import re

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QPlainTextEdit, QScrollArea, QSlider, QVBoxLayout, QWidget

import extras
import gcode_meta
import settings
from slicer import engine, job, multi, schema
from ui import dialogs, theme
from ui.i18n import tr
from ui.plates_bar import PlatesBar
from ui.viewport import ROLE_COLORS, PathView
from ui.widgets import AppBar, Button, Combo, EmptyState, label
from ui.workspace import Workspace

MODES = (("role", "Line type"), ("speed", "Speed"), ("flow", "Volumetric flow"), ("layer_time", "Layer time"),
         ("fan", "Fan"), ("width", "Line width"), ("height", "Layer height"), ("slot", "Filament"))
UNITS = {"speed": "mm/s", "flow": "mm³/s", "layer_time": "s", "fan": "%", "width": "mm", "height": "mm"}


class RangeSlider(QWidget):
    """Vertical slider with two handles: first and last layer shown."""

    changed = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(62)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.n, self.lo, self.hi = 1, 0, 0
        self.texts = ("", "")
        self._grab = None
        self.setAccessibleName("Layers shown")
        theme.manager().changed.connect(lambda *_: self.update())

    def set_range(self, n: int) -> None:
        self.n, self.lo, self.hi = max(1, n), 0, max(0, n - 1)
        self.update()

    def set_values(self, lo: int, hi: int) -> None:
        lo, hi = max(0, min(lo, self.n - 1)), max(0, min(hi, self.n - 1))
        if (lo, hi) != (self.lo, self.hi):
            self.lo, self.hi = min(lo, hi), max(lo, hi)
            self.changed.emit(self.lo, self.hi)
            self.update()

    def _y(self, i: int) -> float:
        return self.height() - 24 - (self.height() - 48) * i / max(1, self.n - 1)

    def _i(self, y: float) -> int:
        return round((self.height() - 24 - y) / max(1, self.height() - 48) * (self.n - 1))

    def paintEvent(self, _event):  # noqa: N802
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = self.width() / 2
        p.setPen(QPen(QColor(t.outline_variant), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(int(x), 24, int(x), self.height() - 24)
        a, b = self._y(self.lo), self._y(self.hi)
        p.setPen(QPen(QColor(t.fg), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(int(x), int(a), int(x), int(b))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.fg))
        for y in (a, b):
            p.drawEllipse(QRectF(x - 8, y - 8, 16, 16))
        p.setPen(QColor(t.fg))
        f = p.font()
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(QRectF(0, b - 25, self.width(), 14), Qt.AlignmentFlag.AlignCenter, self.texts[1])
        p.drawText(QRectF(0, a + 11, self.width(), 14), Qt.AlignmentFlag.AlignCenter, self.texts[0])

    def mousePressEvent(self, event):  # noqa: N802
        y = event.position().y()
        near_lo = abs(y - self._y(self.lo)) < abs(y - self._y(self.hi))
        self._grab = "lo" if near_lo and self.lo != self.hi else "hi"
        if self.lo == self.hi and y > self._y(self.lo):
            self._grab = "lo"
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        i = max(0, min(self.n - 1, self._i(event.position().y())))
        if self._grab == "lo":
            self.set_values(min(i, self.hi), self.hi)
        elif self._grab:
            self.set_values(self.lo, max(i, self.lo))

    def wheelEvent(self, event):  # noqa: N802
        self.step(1 if event.angleDelta().y() > 0 else -1)

    def step(self, d: int) -> None:
        self.set_values(self.lo, max(self.lo, self.hi + d))

    def keyPressEvent(self, event):  # noqa: N802
        d = {Qt.Key.Key_Up: 1, Qt.Key.Key_Down: -1, Qt.Key.Key_PageUp: 10, Qt.Key.Key_PageDown: -10}.get(event.key())
        if d is None:
            super().keyPressEvent(event)
        else:
            self.step(d)


class _Swatch(QWidget):
    def __init__(self, color: str):
        super().__init__()
        self.setFixedSize(14, 14)
        self._c = QColor(color)

    def paintEvent(self, _event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._c)
        p.drawRoundedRect(QRectF(0, 0, 14, 14), 4, 4)


class _Ramp(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(46)
        self.lo = self.hi = 0.0
        self.unit = ""

    def paintEvent(self, _event):  # noqa: N802
        import numpy as np

        from ui.viewport import ramp
        p = QPainter(self)
        w = self.width()
        for x, c in enumerate(ramp(np.linspace(0, 1, w))):
            p.setPen(QColor(*map(int, c)))
            p.drawLine(x, 0, x, 14)
        p.setPen(QColor(theme.tokens().fg))
        for f, al in ((0, Qt.AlignmentFlag.AlignLeft), (.5, Qt.AlignmentFlag.AlignHCenter), (1, Qt.AlignmentFlag.AlignRight)):
            p.drawText(QRectF(0, 20, w, 20), al, f"{self.lo + f * (self.hi - self.lo):.3g} {self.unit}")


class PreviewPage(QWidget):
    message = Signal(str)
    slice_requested = Signal()
    export_requested = Signal()
    series_requested = Signal()
    print_requested = Signal()           # without the series
    shown = Signal(object, object)        # plate, SliceResult or None: what the page shows now

    def __init__(self, ws: Workspace, parent=None):
        super().__init__(parent)
        self.ws = ws
        self._shown = None                    # what the view holds: (plate id, key)
        self._stats = None
        self._times, self._slots = {}, []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.bar = AppBar("Preview")
        root.addWidget(self.bar)
        middle = QHBoxLayout()
        middle.setSpacing(0)
        root.addLayout(middle, 1)
        left = QVBoxLayout()
        left.setSpacing(0)
        middle.addLayout(left, 1)
        zone = QHBoxLayout()
        zone.setSpacing(0)
        left.addLayout(zone, 1)
        self.view = PathView()
        zone.addWidget(self.view, 1)
        self.slider = RangeSlider()
        self.slider.changed.connect(self._layers)
        zone.addWidget(self.slider)
        self.empty = EmptyState("layers", "This plate is not sliced yet", "Slice it to see its toolpaths, its duration and its filament.",
                                self._slice_button())
        zone.addWidget(self.empty, 1)
        self.moves = QSlider(Qt.Orientation.Horizontal)
        self.moves.setAccessibleName("Moves of the last layer")
        self.moves.valueChanged.connect(self._until)
        under = QHBoxLayout()
        under.setContentsMargins(20, 6, 20, 10)
        under.setSpacing(12)
        under.addWidget(self.moves, 1)
        self.position = label("", "Muted")
        self.position.setMinimumWidth(230)
        under.addWidget(self.position)
        self.pause_btn = Button("Pause here", "clock", "text")
        self.pause_btn.setToolTip("Insert a pause, a filament change or custom G-code before the last layer shown, or inside it where the slider is")
        self.pause_btn.clicked.connect(self._edit_pause)
        under.addWidget(self.pause_btn)
        left.addLayout(under)
        self.plates = PlatesBar(ws)
        left.addWidget(self.plates)

        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setFixedWidth(324)
        p = QVBoxLayout(panel)
        p.setContentsMargins(16, 14, 16, 12)
        p.setSpacing(10)
        self.mode = Combo()
        for key, text in MODES:
            self.mode.addItem(text, key)
        self.mode.setAccessibleName("Color scheme")
        self.mode.activated.connect(self._mode)
        p.addWidget(self.mode)
        self.ramp = _Ramp()
        p.addWidget(self.ramp)
        inner = QWidget()
        self.legend = QVBoxLayout(inner)
        self.legend.setContentsMargins(0, 0, 6, 0)
        self.legend.setSpacing(6)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        p.addWidget(area, 1)
        self.facts = label("", wrap=True)
        p.addWidget(self.facts)
        self.more = QVBoxLayout()                 # buttons of the features of src/extras
        self.more.setSpacing(6)
        p.addLayout(self.more)
        middle.addWidget(panel)

        footer = QFrame()
        footer.setObjectName("Footer")
        row = QHBoxLayout(footer)
        row.setContentsMargins(24, 12, 24, 12)
        row.setSpacing(8)
        self.summary = label("", "Strong")
        row.addWidget(self.summary, 1)
        self.export_btn = Button("Export plate", "generate", "outlined")
        self.export_btn.clicked.connect(self.export_requested)
        row.addWidget(self.export_btn)
        self.series_btn = Button("Go to the series", "sequence", "filled")
        self.series_btn.setToolTip("Slice what is missing and open the series")
        self.series_btn.clicked.connect(self.series_requested)
        row.addWidget(self.series_btn)
        self.print_btn = Button("Send to the printer", "printer", "filled")
        self.print_btn.setToolTip("Opens the printer page with this plate")
        self.print_btn.clicked.connect(self.print_requested)
        self.print_btn.hide()
        row.addWidget(self.print_btn)
        root.addWidget(footer)
        for key, d in (("Up", 1), ("Down", -1), ("PgUp", 10), ("PgDown", -10)):
            sc = QShortcut(QKeySequence(key), self.view)
            sc.setContext(Qt.ShortcutContext.WidgetShortcut)
            sc.activated.connect(lambda d=d: self.slider.step(d))
        for signal in (ws.changed, ws.plate_changed):
            signal.connect(self.refresh)
        ws.sliced.connect(self.refresh)
        self.refresh()

    def _slice_button(self) -> Button:
        self.slice_btn = Button("Slice plate", "layers", "filled")
        self.slice_btn.clicked.connect(self.slice_requested)
        return self.slice_btn

    def set_series(self, on: bool) -> None:
        self.series_btn.setVisible(on)
        self.print_btn.setVisible(not on)
        self.plates.set_series(on)

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self.refresh()

    def refresh(self, *_args) -> None:
        if not self.isVisible():
            return
        ws, plate = self.ws, self.ws.plate
        ready = ws.project.is_current(plate)
        for w in (self.view, self.slider):
            w.setVisible(ready)
        self.empty.setVisible(not ready)
        self.slice_btn.setEnabled(bool(plate.items) and not ws.busy)
        self.export_btn.setEnabled(ready)
        self.print_btn.setEnabled(ready)
        self.pause_btn.setVisible(ready and not plate.external)
        if not ready:
            self._shown = None
            self.summary.setText("")
            self.facts.setText("")
            self.position.setText("")
            self._times, self._slots = {}, []
            self._legend({})
            self.ramp.hide()
            self.shown.emit(None, None)
            return
        key = (plate.id, plate.sliced_key, id(plate.gcode))
        if key == self._shown:
            return
        self._shown = key
        cfg = ws.project.plate_config(plate)
        self.view.set_bed(cfg["bed_x"], cfg["bed_y"], cfg["bed_z"], bool(extras.closed(cfg)))
        r = ws.result(plate)
        if r is None:                         # reopened series or imported file: read back from the G-code
            moves, layers = job.read_back(plate.gcode, cfg)
        else:
            moves, layers = r.moves, r.layers
        self.view.set_data(moves, layers)
        self.view.palette = [f["color"] for f in ws.project.filaments]
        printed = moves[moves[:, 9] < engine.TRAVEL]
        if len(printed):
            self.view.frame(printed[:, 3:6].min(0), printed[:, 3:6].max(0))
        self.slider.set_range(len(layers))
        keep, self._keep = getattr(self, "_keep", None), None
        if keep is not None:
            self.slider.hi = min(keep, len(layers) - 1)
        times = {}
        for role in range(len(engine.ROLES)):
            sel = moves[:, 9] == role
            if sel.any():
                times[role] = float(moves[sel, 11].sum())
        self._times, self._slots = times, _filaments(plate.gcode)
        meta = _meta(plate.gcode)
        self._stats = meta
        time_s, mass = meta
        self.summary.setText(" · ".join(x for x in (
            gcode_meta.format_duration(time_s) if time_s else "", gcode_meta.format_mass(mass) if mass else "",
            f"{len(layers)} layers") if x))
        facts = []
        if r is not None:
            facts = [f"Height {r.height:.2f} mm", f"Contact area {r.contact_mm2 / 100:.1f} cm²",
                     f"Release temperature {job.release_temperature(ws.project, plate)} °C"]
            price = settings.load_options()["filament_price_per_kg"]
            if price and mass:
                facts.append(f"Material {mass / 1000 * price:.2f} €")
        if len(self._slots) > 1 or self._slots and self._changes(plate.gcode):
            lost = sum(q["tower_g"] + q["flush_g"] for q in self._slots)
            facts.append(f"{self._changes(plate.gcode)} filament changes")
            facts.append(f"Purge {gcode_meta.format_mass(lost)} of {gcode_meta.format_mass(sum(q['g'] for q in self._slots))}")
        facts += [f"Layer {k}: {v.splitlines()[0]}" for k, v in sorted(plate.pauses.items())]
        facts += [f"In layer {s[0]}: {s[4].splitlines()[0]}" for s in plate.stops]
        facts += [f"From {z:g} mm: " + ", ".join(tr(schema.BY_KEY[k].label) + f" {v:g}" for k, v in values.items() if not k.endswith("_first")) for z, values in plate.steps]
        facts += extras.collect("facts", ws.project, plate, r)
        self.facts.setText("\n".join(facts))
        self._mode()
        self._layers(self.slider.lo, self.slider.hi)
        self.shown.emit(plate, r)

    @staticmethod
    def _changes(gcode: str) -> int:
        found = re.search(r"^; filament_changes = (\d+)$", gcode[:20000], re.M)
        return int(found[1]) if found else 0

    def _legend(self, times: dict[int, float]) -> None:
        while self.legend.count():
            w = self.legend.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        if self.mode.currentData() == "slot":
            for q in self._slots:
                line = QWidget()
                row = QHBoxLayout(line)
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(8)
                row.addWidget(_Swatch(q["color"]))
                name = label(f"{q['filament']} · {q['type']}")
                name.setProperty("raw", True)
                row.addWidget(name, 1)
                row.addWidget(label(gcode_meta.format_mass(q["g"]), "CardSubtitle"))
                self.legend.addWidget(line)
            self.legend.addStretch(1)
            return
        total = sum(times.values()) or 1
        for role, t in times.items():
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            row.addWidget(_Swatch(ROLE_COLORS[role]))
            box = QCheckBox(engine.ROLES[role])
            box.setChecked(role not in self.view.hidden)
            box.toggled.connect(lambda on, k=role: self._toggle(k, on))
            row.addWidget(box, 1)
            row.addWidget(label(f"{gcode_meta.format_seconds(t)}  {100 * t / total:.0f} %", "CardSubtitle"))
            self.legend.addWidget(line)
        self.legend.addStretch(1)

    def _toggle(self, role: int, on: bool) -> None:
        (self.view.hidden.discard if on else self.view.hidden.add)(role)
        self.view.update()

    def _mode(self, *_args) -> None:
        mode = self.mode.currentData()
        self.view.set_mode(mode)
        self.view.colors()
        self._legend(self._times)
        self.ramp.setVisible(mode not in ("role", "slot"))
        self.ramp.lo, self.ramp.hi = self.view.scale
        self.ramp.unit = UNITS.get(mode, "")
        self.ramp.update()

    def _layers(self, lo: int, hi: int) -> None:
        layers = self.view.layers
        if not len(layers):
            return
        self.view.range = (lo, hi)
        n = int(layers[hi][4] - layers[hi][3])
        self.moves.blockSignals(True)
        self.moves.setRange(0, n)
        self.moves.setValue(n)
        self.moves.blockSignals(False)
        self.slider.texts = (f"{lo + 1}", f"{hi + 1}")
        self.slider.update()
        self._until(n)

    def _here(self) -> list | None:
        """[layer, rank of the move, x, y] of the nozzle when the slider of the moves is inside a layer."""
        n, row = self.moves.value(), self.view.layers[self.slider.hi]
        if not 0 < n < self.moves.maximum():
            return None
        x, y = self.view.moves[int(row[3]) + n - 1][3:5]
        return [self.slider.hi + 1, n - 1, round(float(x), 3), round(float(y), 3)]

    def _edit_pause(self) -> None:
        """Custom G-code before the last layer shown, or where the nozzle is in this layer, then slices again."""
        ws, layer, here = self.ws, self.slider.hi + 1, self._here()
        plate = ws.plate
        old = next((s[4] for s in plate.stops if here and s[:2] == here[:2]), None) if here else plate.pauses.get(layer)
        pause = schema.pause(ws.project.config["printer"])
        dlg = dialogs.Dialog(self.window(), f"In layer {layer}, here" if here else f"Before layer {layer}", "clock", width=460)
        dlg.body.addWidget(label("This G-code runs when the nozzle gets where the drawing stops. In a series, a pause stops every part." if here else "This G-code runs before the layer. In a series, a pause stops every part. To stop inside the layer, move the slider under the drawing first.", "Muted", wrap=True))
        edit = QPlainTextEdit(pause if old is None else old)
        edit.setFont(theme.mono_font(13))
        edit.setFixedHeight(110)
        edit.setAccessibleName("G-code before the layer")
        row = QHBoxLayout()
        for text, code in (("Pause", pause), ("Filament change", "M600")):
            b = Button(text, None, "outlined")
            b.clicked.connect(lambda _=False, c=code: edit.setPlainText(c))
            row.addWidget(b)
        row.addStretch(1)
        dlg.body.addLayout(row)
        dlg.body.addWidget(edit)
        dlg.add_button("cancel", "Cancel", "text")
        if old is not None:
            dlg.add_button("remove", "Remove", "outlined")
        elif any(s[0] == layer for s in plate.stops):
            dlg.add_button("clear", "Remove those of this layer", "outlined")
        dlg.add_button("ok", "Insert and slice", "filled", default=True)
        dlg.exec()
        if dlg.result_key == "clear":
            for s in [s for s in plate.stops if s[0] == layer]:
                ws.set_stop(s[:4], None)
            self._keep = self.slider.hi
            self.slice_requested.emit()
        if dlg.result_key in ("ok", "remove"):
            text = edit.toPlainText().strip()
            text = text if dlg.result_key == "ok" and text else None
            if here:
                ws.set_stop(here, text)
            else:
                ws.set_pause(layer, text)
            self._keep = self.slider.hi
            self.slice_requested.emit()

    def _until(self, n: int) -> None:
        self.view.until = n
        self.view.update()
        layers, hi = self.view.layers, self.slider.hi
        if len(layers):
            row = layers[hi]
            text = f"Layer {hi + 1}/{len(layers)} · Z {row[0]:.2f} mm"
            i = int(row[3]) + n - 1
            if 0 <= i < len(self.view.moves) and self.moves.maximum() > n > 0:
                text += f" · {self.view.moves[i][8]:.0f} mm/s"
            self.position.setText(text)


def _filaments(gcode: str) -> list[dict]:
    """What each filament weighs, written at the top of the files made with several ones."""
    found = re.search(r"^; filaments = (\[.*\])$", gcode[:20000], re.M)
    try:
        return [{"filament": int(q["filament"]), "type": str(q["type"]), "color": q["color"] if multi.valid_color(q["color"]) else "#808080",
                 "g": float(q["g"]), "tower_g": float(q["tower_g"]), "flush_g": float(q["flush_g"])} for q in json.loads(found[1])] if found else []
    except (ValueError, KeyError, TypeError):
        return []


def _meta(gcode: str) -> tuple[float | None, float | None]:
    """(seconds, grams) stated by the slicer, looked up in the comments at both ends."""
    text = gcode[:20000] + "\n" + gcode[-200000:]
    time_s = mass = None
    for line in text.splitlines():
        if line.startswith(";"):
            t, g = gcode_meta.comment_estimates(line)
            time_s = time_s or t
            mass = mass or g
    return time_s, mass
