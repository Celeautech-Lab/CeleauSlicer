"""Guide in the real window: one thing at a time, shown where it is, on the user's own part. Nothing is blocked meanwhile."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from slicer import mesh_io, solids
from slicer.schema import FILAMENT, PRINTER
from ui import theme
from ui.widgets import Button, label


@dataclass
class Step:
    page: QWidget
    target: Callable[[], list]                          # what is lit
    title: str
    text: str
    action: tuple[str, Callable] | None = None          # done from the bubble
    done: Callable[[], bool] | None = None              # the user did it: the next step comes by itself
    prepare: Callable[[], None] | None = None


class Veil(QWidget):
    """Darkens the window a little, but not what the step is about. The mouse goes through."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setStyleSheet("background: transparent;")
        self.hole = QRect()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self.hole.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        whole, light = QPainterPath(), QPainterPath()
        whole.addRect(QRectF(self.rect()))
        light.addRoundedRect(QRectF(self.hole), 12, 12)
        p.fillPath(whole.subtracted(light), QColor(0, 0, 0, 110 if theme.tokens().dark else 70))
        p.setPen(QPen(QColor(theme.tokens().fg), 2.5))
        p.drawPath(light)
        p.end()


class Bubble(QFrame):
    WIDE = 340

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Bubble")
        self.setFixedWidth(self.WIDE)
        col = QVBoxLayout(self)
        col.setContentsMargins(18, 16, 18, 14)
        col.setSpacing(8)
        head = QHBoxLayout()
        self.title = label("", "CardTitle", wrap=True)
        self.count = label("", "Muted")
        self.count.setProperty("raw", True)
        head.addWidget(self.title, 1)
        head.addWidget(self.count, 0, Qt.AlignmentFlag.AlignTop)
        col.addLayout(head)
        self.text = label("", wrap=True)
        col.addWidget(self.text)
        self.action = Button("", None, "filled")
        col.addWidget(self.action)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.stop, self.back, self.next = Button("Stop the guide", None, "small"), Button("Back", None, "small"), Button("Next", None, "outlined")
        self.next.setObjectName("BubbleNext")
        row.addWidget(self.stop)
        row.addStretch(1)
        row.addWidget(self.back)
        row.addWidget(self.next)
        col.addLayout(row)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        """Enter presses the button that has the keyboard: outside a dialog, Qt only does it for Space."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            next((b for b in (self.action, self.stop, self.back) if b.hasFocus()), self.next).click()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.stop.click()
            return
        super().keyPressEvent(event)


class Tour(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.w = window
        self.steps: list[Step] = []
        self.at = -1
        self._begun_done = False
        self.veil: Veil | None = None
        self.bubble: Bubble | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._look)

    @property
    def running(self) -> bool:
        return self.at >= 0

    # ------------------------------------------------------------ what it says
    def _make(self) -> list[Step]:
        w, prepare, preview = self.w, self.w.prepare_page, self.w.preview_page
        ws, simple = w.ws, prepare.simple.on
        steps = [
            Step(prepare, lambda: [prepare.presets[PRINTER]], "Describe your printer",
                 "Nothing is preset, so that nothing is wrong. The best way: open a G-code or a project that another slicer made for this printer. Its sizes and its start and end codes are read in it.",
                 ("Describe my printer", prepare.new_printer), lambda: ws.has_printer, prepare.unfold),
            Step(prepare, lambda: [prepare.presets[FILAMENT]], "Choose the filament",
                 "The one that is on the spool holder. The generic profiles are a starting point: the temperatures written on the spool win.", prepare=prepare.unfold),
            Step(prepare, lambda: [prepare.empty if prepare.empty.isVisible() else prepare.tool["add"]], "Add a part",
                 "Drop a file on the plate: STL, 3MF, OBJ or STEP. Or take a plain cube of 20 mm: a good first print, quick and easy to measure.",
                 ("Use the 20 mm cube", self.add_cube), lambda: bool(ws.plate.items)),
        ]
        if simple:
            steps.append(Step(prepare, lambda: list(prepare.simple.cards.values()), "What is this part for?",
                              "Click a use. The software chooses the settings, and gives its reasons under the buttons."))
        else:
            steps.append(Step(prepare, lambda: [prepare.scope_line, prepare.stack], "The settings",
                              "The Favorites tab holds those that change most often; the star of any setting adds it there. The line above says what you are changing: everything, or only the part that you clicked."))
        steps += [
            Step(prepare, lambda: [prepare.view], "Place the part",
                 "Drag the part to move it. The rings turn it, the squares at its corners resize it. Drag beside it to turn the view; the wheel zooms.", prepare=self._select),
            Step(prepare, lambda: [prepare.slice_btn], "Slice",
                 "The software computes every move of the head. A small part takes less than a second.", ("Slice now", w.slice_current), lambda: ws.project.is_current(ws.plate)),
            Step(preview, lambda: [preview.slider], "Read the layers",
                 "Slide from the bottom to the top: this is what the printer will do. Look at the first layer, and at what is printed above nothing."),
            Step(preview, lambda: [preview.export_btn, preview.print_btn], "Print",
                 "Export the plate for a memory card, or send it to the printer of your network. For a first print, stay beside the machine, a hand near the switch."),
        ]
        if not w.sidebar.buttons[w.stack.indexOf(w.sequence_page)].isHidden():
            steps.append(Step(preview, lambda: [w.sidebar.buttons[w.stack.indexOf(w.sequence_page)]], "Several parts in a row",
                              "The Series page chains the plates in one file: order, quantities, and how each part leaves the bed. The Transition page holds that last point: read it before the first series."))
        steps.append(Step(preview, lambda: [w.sidebar.buttons[w.stack.indexOf(w.help_page)]], "You know the essentials",
                          "A “?” or the F1 key opens the page about what you are looking at. This guide can be started again from the Help tab."))
        return steps

    def add_cube(self) -> None:
        folder = self.w._work.parent / f"{self.w._work.name}-guide"
        try:
            folder.mkdir(exist_ok=True)
            path = folder / "Cube 20 mm.stl"
            mesh_io.write_stl(path, solids.box(20.0, 20.0, 20.0))
        except OSError as exc:
            self.w.snackbar.show_message(str(exc))
            return
        self.w.prepare_page.add_files([path])

    def _select(self) -> None:
        ws = self.w.ws
        if ws.plate.items and not ws.selection:
            ws.select({(ws.plate.items[0].id, 0)})

    # ------------------------------------------------------------ moving on
    def start(self) -> None:
        self.stop()
        self.steps = self._make()
        inside = self.w.centralWidget()
        self.veil, self.bubble = Veil(inside), Bubble(inside)
        self.bubble.stop.clicked.connect(self.stop)
        self.bubble.back.clicked.connect(lambda: self.go(self.at - 1))
        self.bubble.next.clicked.connect(lambda: self.go(self.at + 1))
        self.bubble.action.clicked.connect(self._act)
        self.go(0)
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.at = -1
        for part in (self.veil, self.bubble):
            if part is not None:
                part.hide()
                part.deleteLater()
        self.veil = self.bubble = None

    def go(self, index: int) -> None:
        if index >= len(self.steps):
            self.stop()
            return
        self.at = max(0, index)
        s, b, last = self.steps[self.at], self.bubble, self.at == len(self.steps) - 1
        self._show_page(s)
        self._begun_done = bool(s.done and s.done())
        b.title.setText(s.title)
        b.text.setText(s.text)
        b.count.setText(f"{self.at + 1} / {len(self.steps)}")
        b.back.setVisible(self.at > 0)
        b.stop.setVisible(not last)
        b.next.setText("Finish" if last else "Next")
        b.next.setFocus()                        # Enter goes on, see Bubble
        self._look()

    def _show_page(self, s: Step) -> None:
        if self.w.stack.currentWidget() is not s.page:
            self.w.go_to(s.page)
        if s.prepare is not None:
            s.prepare()

    def _act(self) -> None:
        s = self.steps[self.at]
        if self.w.stack.currentWidget() is not s.page:
            self._show_page(s)
            self._look()
        elif s.action is not None:
            s.action[1]()

    def _look(self) -> None:
        """Follows what is lit, and what the user does by himself."""
        if not self.running or self.bubble is None:
            return
        s, b = self.steps[self.at], self.bubble
        if s.done is not None and not self._begun_done and s.done():
            self.go(self.at + 1)
            return
        layers = next(i for i, x in enumerate(self.steps) if x.page is self.w.preview_page)
        if self.at < layers and self.w.stack.currentWidget() is self.w.preview_page and self.w.ws.project.is_current(self.w.ws.plate):
            self.go(layers)                      # sliced without waiting for the guide, or sliced before
            return
        here = self.w.stack.currentWidget() is s.page
        lit = [x for x in s.target() if x.isVisible()] if here else []
        inside = self.w.centralWidget()
        hole = QRect()
        for x in lit:
            hole = hole.united(QRect(x.mapTo(inside, QPoint(0, 0)), x.size()))
        hole = hole.adjusted(-6, -6, 6, 6).intersected(inside.rect().adjusted(2, 2, -2, -2)) if lit else hole
        text = "Show me where" if not here else s.action[0] if s.action and not (s.done and s.done()) else ""
        b.action.setVisible(bool(text))
        if text and b.action.property("said") != text:
            b.action.setProperty("said", text)
            b.action.setText(text)
        b.layout().activate()
        b.setFixedHeight(b.layout().totalHeightForWidth(b.WIDE))     # adjustSize() cuts texts on several lines
        if self.veil.geometry() != inside.rect() or self.veil.hole != hole:
            self.veil.setGeometry(inside.rect())
            self.veil.hole = hole
            self.veil.update()
        self.veil.show()
        self.veil.raise_()
        b.move(self._place(hole, b, inside.rect()))
        b.show()
        b.raise_()
        self.w.snackbar.raise_()

    @staticmethod
    def _place(hole: QRect, b: QWidget, room: QRect) -> QPoint:
        """Beside what is lit, where there is the most room; over it, in a corner, when it fills the window."""
        w, h, gap = b.width(), b.height(), 14
        if hole.isNull():
            return QPoint(room.right() - w - 24, room.bottom() - h - 90)
        y = min(max(room.top() + 12, hole.center().y() - h // 2), room.bottom() - h - 12)
        x = min(max(room.left() + 12, hole.center().x() - w // 2), room.right() - w - 12)
        for at in (QPoint(hole.right() + gap, y), QPoint(hole.left() - gap - w, y), QPoint(x, hole.bottom() + gap), QPoint(x, hole.top() - gap - h)):
            if room.adjusted(8, 8, -8, -8).contains(QRect(at, b.size())):
                return at
        return QPoint(hole.right() - w - 16, hole.top() + 16)


