"""Strip of plates: one card per plate, with its quantity in the series."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMenu, QScrollArea, QSpinBox, QVBoxLayout, QWidget

import gcode_meta
from ui.widgets import Button, label, repolish
from ui.workspace import Workspace


class PlateCard(QFrame):
    clicked = Signal(int)

    def __init__(self, index: int, ws: Workspace):
        super().__init__()
        self.setObjectName("PlateCard")
        self.setFixedSize(212, 76)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.index, self.ws = index, ws
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 10, 8)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.name = label("", "Strong")
        self.name.setProperty("raw", True)      # typed by the user
        self.setProperty("raw", True)
        self.state = label("", "CardSubtitle")
        texts.addWidget(self.name)
        texts.addWidget(self.state)
        row.addLayout(texts, 1)
        self.times = label("×", "Muted")
        row.addWidget(self.times)
        self.count = QSpinBox()
        self.count.setObjectName("CellSpin")
        self.count.setRange(0, 999)
        self.count.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count.setFixedSize(46, 30)
        self.count.setKeyboardTracking(False)
        self.count.setToolTip("Number of prints of this plate in one cycle of the series")
        self.count.setAccessibleName("Quantity in the series")
        self.count.valueChanged.connect(self._set_count)
        row.addWidget(self.count)

    def _set_count(self, value: int) -> None:
        self.ws.project.plates[self.index].count = value
        self.ws.commit()

    def refresh(self, busy: bool) -> None:
        plate = self.ws.project.plates[self.index]
        fm = self.name.fontMetrics()
        self.name.setText(fm.elidedText(plate.name, Qt.TextElideMode.ElideMiddle, 118))
        self.setToolTip(plate.name)
        if plate.external:
            text = "Imported G-code"
        elif not plate.items:
            text = "Empty"
        elif self.ws.project.is_current(plate):
            seconds = self.ws.duration(plate)
            text = f"Sliced · {gcode_meta.format_duration(seconds)}" if seconds else "Sliced"
        else:
            text = "To slice"
        self.state.setText(text)
        self.count.blockSignals(True)
        self.count.setValue(plate.count)
        self.count.blockSignals(False)
        current = "true" if self.index == self.ws.current else "false"
        if self.property("current") != current:
            self.setProperty("current", current)
            repolish(self)

    def mousePressEvent(self, _event):  # noqa: N802
        self.clicked.emit(self.index)


class PlatesBar(QFrame):
    rename = Signal()
    bench = Signal()                          # test benches
    best = Signal()
    fill = Signal()

    def __init__(self, ws: Workspace, parent=None):
        super().__init__(parent)
        self.setObjectName("PlatesBar")
        self.setFixedHeight(100)
        self.ws = ws
        self.series = True
        self.cards: list[PlateCard] = []
        self._shown = (0, 0)
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 8, 16, 8)
        row.setSpacing(8)
        inner = QWidget()
        self._row = QHBoxLayout(inner)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(8)
        self._row.addStretch(1)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setWidget(inner)
        self.area.horizontalScrollBar().rangeChanged.connect(lambda *_: self._show_current())     # once the new card has its place
        row.addWidget(self.area, 1)
        add = Button("Plate", "plus", "outlined")
        add.setToolTip("Add an empty plate")
        add.clicked.connect(lambda: ws.add_plate())
        row.addWidget(add)
        more = Button("", "down", "outlined")
        more.setFixedWidth(44)
        more.setStyleSheet("padding: 0;")
        more.setAccessibleName("Plate actions")
        menu = QMenu(more)
        menu.addAction("Rename…", self.rename.emit)
        menu.addAction("Duplicate", ws.duplicate_plate)
        menu.addAction("Delete", ws.remove_plate)
        menu.addSeparator()
        self.fill_action = menu.addAction("Fastest way to make a quantity…", self.fill.emit)
        menu.addSeparator()
        self.bench_action = menu.addAction("Test benches…", self.bench.emit)
        self.best_action = menu.addAction("Best of the bench…", self.best.emit)
        more.setMenu(menu)
        row.addWidget(more)
        for signal in (ws.changed, ws.plate_changed, ws.selection_changed):
            signal.connect(self.refresh)
        ws.sliced.connect(self.refresh)
        self.refresh()

    def set_series(self, on: bool) -> None:
        self.series = on
        self.fill_action.setVisible(on)
        self.refresh()

    def refresh(self, *_args) -> None:
        n = len(self.ws.project.plates)
        while len(self.cards) > n:
            card = self.cards.pop()
            self._row.removeWidget(card)
            card.deleteLater()
        while len(self.cards) < n:
            card = PlateCard(len(self.cards), self.ws)
            card.clicked.connect(self.ws.set_current)
            self._row.insertWidget(len(self.cards), card)
            self.cards.append(card)
        for card in self.cards:
            card.refresh(self.ws.busy)
            for w in (card.times, card.count):
                w.setVisible(self.series)
        if (now := (self.ws.current, n)) != self._shown:       # another plate: its card comes in sight
            self._shown = now
            QTimer.singleShot(0, self, self._show_current)

    def _show_current(self) -> None:
        if 0 <= self.ws.current < len(self.cards):
            self.area.ensureWidgetVisible(self.cards[self.ws.current], 12, 0)
