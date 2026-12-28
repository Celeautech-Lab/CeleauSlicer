"""Filaments of the series: one line each, with its color, and the way to add another one."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QColorDialog, QGridLayout, QHBoxLayout, QMenu, QScrollArea, QVBoxLayout, QWidget, QWidgetAction

from slicer import multi, profiles, schema
from slicer.project import COLORS
from slicer.schema import FILAMENT
from ui import theme
from ui.i18n import tr
from ui.settings_panel import _NoWheel
from ui.widgets import Button, Combo

LIBRARY = "\0library"


def swatch(color: str, text: str = "", size: int = 24, ring: bool = False) -> QPixmap:
    """Round color sample with the number of its filament, readable on any color."""
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QColor(theme.tokens().fg if ring else theme.tokens().outline))
    p.setBrush(QColor(color))
    m = 1.5
    p.drawEllipse(m, m, size - 2 * m, size - 2 * m)
    if text:
        f = p.font()
        f.setPixelSize(int(size * 0.5))
        f.setBold(True)
        p.setFont(f)
        light = float(multi.rgb(color) @ (0.299, 0.587, 0.114)) > 0.55
        p.setPen(QColor("#111111" if light else "#FFFFFF"))
        p.drawText(0, 0, size, size, Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return pix


class Swatch(QAbstractButton):
    """Numbered color of a filament; a click changes or chooses it."""

    def __init__(self, color: str, number: int, size: int = 28, checkable: bool = False):
        super().__init__()
        self.color, self.number, self._size = color, number, size
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(size, size)
        self.setAccessibleName(f"{tr('Color of the filament')} {number}" if not checkable else f"{tr('Filament')} {number}")

    def set(self, color: str) -> None:
        self.color = color
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._size, self._size)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.isChecked() or self.hasFocus():
            pen = QPen(QColor(theme.tokens().fg), 2 if self.isChecked() else 1)     # chosen: thick ring; keyboard focus: dots
            pen.setStyle(Qt.PenStyle.SolidLine if self.isChecked() else Qt.PenStyle.DotLine)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(1, 1, self._size - 2, self._size - 2)
        p.drawPixmap(3, 3, self._size - 6, self._size - 6, swatch(self.color, str(self.number), self._size - 6))
        p.end()


def color_menu(parent: QWidget, current: str, chosen) -> QMenu:
    """Ready colors, then the dialog of the system. ``chosen(color)``."""
    menu = QMenu(parent)
    box = QWidget()
    grid = QGridLayout(box)
    grid.setContentsMargins(10, 8, 10, 8)
    grid.setSpacing(4)
    for k, c in enumerate(COLORS):
        b = Button("", None, "mini")
        b.setIcon(QIcon(swatch(c, size=22)))
        b.setIconSize(QSize(22, 22))
        b.setFixedSize(32, 32)
        b.setAccessibleName(c)
        b.setToolTip(c)
        b.clicked.connect(lambda _=False, v=c: (menu.close(), chosen(v)))
        grid.addWidget(b, k // 8, k % 8)
    action = QWidgetAction(menu)
    action.setDefaultWidget(box)
    menu.addAction(action)

    def other():
        c = QColorDialog.getColor(QColor(current), parent.window(), tr("Color of the filament"))
        if c.isValid():
            chosen(c.name().upper())
    menu.addAction("Other color…", other)
    return menu


def fill_combo(box: Combo, filaments: list[dict], current: int, own: str = "") -> None:
    """List of the filaments of the series; ``own``: first entry with the value -1."""
    box.blockSignals(True)
    box.clear()
    if own:
        box.addItem(own, -1)
    for k, f in enumerate(filaments):
        box.addItem(QIcon(swatch(f["color"], str(k + 1), 20)), tr(f["preset"]), k)
    box.setPlaceholderText(tr("Several"))        # shown when the bodies have different filaments
    box.setCurrentIndex(box.findData(current))
    box.blockSignals(False)


class FilamentsBox(QWidget):
    """Filaments after the first one, whose line is the one of the filament profile."""

    edit = Signal(int)                       # settings of this filament
    library = Signal(int)
    changer = Signal()

    def __init__(self, ws, parent=None):
        super().__init__(parent)
        self.ws = ws
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        self.rows = QVBoxLayout(inner)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(4)
        self.area.setWidget(inner)
        col.addWidget(self.area)
        foot = QHBoxLayout()
        foot.setSpacing(4)
        self.add_btn = Button("Add a filament", "plus", "text")
        self.add_btn.setToolTip("Several colors or materials in the same series, or in the same part (AMS, CFS, MMU, tool changer, or by hand)")
        self.add_btn.clicked.connect(self._add)
        foot.addWidget(self.add_btn)
        foot.addStretch(1)
        self.changer_btn = Button("Changes…", None, "text")
        self.changer_btn.clicked.connect(self.changer)
        foot.addWidget(self.changer_btn)
        col.addLayout(foot)
        self._key = None
        self._wheel = _NoWheel(self)

    def _add(self) -> None:
        self.ws.add_filament()

    def refresh(self) -> None:
        filaments = self.ws.project.filaments
        many = len(filaments) > 1
        self.changer_btn.setVisible(many)
        self.add_btn.setEnabled(len(filaments) < schema.MAX_FILAMENTS)
        names = profiles.names(FILAMENT)
        changed = []
        for f in filaments[1:]:
            base = profiles.get(FILAMENT, f["preset"]) if f["preset"] in names else None
            changed.append(base != f["config"])
        key = repr([(f["preset"], f["color"]) for f in filaments[1:]]) + repr((names, changed, self.ws.slot, theme.tokens().dark))
        if key == self._key:
            return
        self._key = key
        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        for k, f in enumerate(filaments[1:], 1):
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            dot = Swatch(f["color"], k + 1)
            dot.setToolTip("Color of the filament")
            dot.clicked.connect(lambda _=False, n=k, b=dot: self.pick_color(n, b))
            row.addWidget(dot)
            box = Combo()
            box.setAccessibleName(f"{tr('Filament')} {k + 1}")
            box.setMinimumWidth(80)
            box.setMaxVisibleItems(24)
            box.installEventFilter(self._wheel)
            for n in names + ([f["preset"]] if f["preset"] not in names else []):
                box.addItem(n + (" (modified)" if n == f["preset"] and changed[k - 1] else ""), n)
            box.addItem("Material library…", LIBRARY)
            box.setCurrentIndex(box.findData(f["preset"]))
            box.activated.connect(lambda _i, n=k, b=box: self._chosen(n, b.currentData()))
            row.addWidget(box, 1)
            for icon, tip, slot in (("edit", "Edit the settings of this filament", lambda n=k: self.edit.emit(n)),
                                    ("trash", "Remove this filament", lambda n=k: self.ws.remove_filament(n))):
                b = Button("", icon, "mini")
                b.setToolTip(tip)
                b.setAccessibleName(tip)
                b.clicked.connect(lambda _=False, s=slot: s())
                row.addWidget(b)
            self.rows.addWidget(line)
        self.area.setVisible(many)
        self.area.setFixedHeight(min(4, max(1, len(filaments) - 1)) * 38)

    def _chosen(self, slot: int, name: str) -> None:
        if name == LIBRARY:
            self._key = None
            self.library.emit(slot)
            self.refresh()
        else:
            self.ws.set_filament(slot, name)

    def pick_color(self, slot: int, button: QWidget) -> None:
        menu = color_menu(button, self.ws.project.filaments[slot]["color"], lambda c: self.ws.set_color(slot, c))
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))



