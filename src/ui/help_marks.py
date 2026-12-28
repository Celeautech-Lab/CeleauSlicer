"""Help from anywhere: a small “?” where there is room; elsewhere, a frame when the mouse stays, and Ctrl + click.

``mark(widget, place)`` ties a control to a page of the documentation. ``place``: a page, ``feature:NAME``, ``plugin:ID`` or
``setting:KEY`` (manual.find). The window says how a page is opened: ``opener``.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QFrame, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from ui import theme

PROPERTY = "help"
HINT = "Ctrl + click: help"
opener = None                       # (place) -> None, set by the main window


def open_help(place: str) -> None:
    tip().hide()
    if opener is not None and place:
        opener(place)


class HelpTip(QFrame):
    """What a control does, half transparent, with how to reach its page."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setObjectName("HelpTip")
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 8, 12, 9)
        col.setSpacing(3)
        self.text, self.hint = QLabel(), QLabel(HINT)
        self.text.setProperty("raw", True)          # it was translated for the control
        self.text.setWordWrap(True)
        self.text.setObjectName("HelpTipText")
        self.hint.setObjectName("HelpTipHint")
        col.addWidget(self.text)
        col.addWidget(self.hint)
        self._away = QTimer(self)
        self._away.setSingleShot(True)
        self._away.timeout.connect(self.hide)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(theme.tokens().fg)
        color.setAlpha(222)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(self.rect(), 10, 10)
        p.end()

    def say(self, text: str, at: QPoint) -> None:
        self.text.setVisible(bool(text))
        self.text.setText(text)
        self.text.setMinimumWidth(0)
        self.text.setWordWrap(False)
        wide = min(self.text.sizeHint().width() + 2, 340)
        self.text.setWordWrap(True)
        self.text.setFixedWidth(max(wide, self.hint.sizeHint().width()))
        self.adjustSize()
        screen = QGuiApplication.screenAt(at) or QGuiApplication.primaryScreen()
        room = screen.availableGeometry()
        x = min(at.x() + 14, room.right() - self.width() - 4)
        y = at.y() + 20 if at.y() + 20 + self.height() < room.bottom() else at.y() - self.height() - 8
        self.move(max(room.left() + 4, x), max(room.top() + 4, y))
        self.show()
        self.raise_()
        self._away.start(4000 + 45 * len(text))


_tip: HelpTip | None = None


def tip() -> HelpTip:
    global _tip
    from shiboken6 import isValid
    if _tip is None or not isValid(_tip):
        _tip = HelpTip()
    return _tip


class _Watch(QObject):
    """On the controls that are marked only: the others keep the usual behavior."""

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.ToolTip:
            text, place = self._under(obj, event.pos())
            if place and (text or not isinstance(obj.window(), QDialog)):       # “Cancel” does not need a frame
                tip().say(text, event.globalPos())
                return True
        elif kind in (QEvent.Type.Leave, QEvent.Type.Hide, QEvent.Type.Wheel):
            if _tip is not None:
                tip().hide()
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick):
            if event.button() == Qt.MouseButton.LeftButton and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                _text, place = self._under(obj, event.position().toPoint())
                if place:
                    if kind == QEvent.Type.MouseButtonRelease:      # a menu is still open at the press
                        if isinstance(obj, QMenu):
                            for w in QApplication.topLevelWidgets():
                                if isinstance(w, QMenu) and w.isVisible():
                                    w.close()
                        QTimer.singleShot(0, lambda: open_help(place))
                    return True
            elif _tip is not None:
                tip().hide()
        return False

    @staticmethod
    def _under(obj, pos) -> tuple[str, str]:
        if isinstance(obj, QMenu):
            action = obj.actionAt(pos)
            if action is None or action.isSeparator():
                return "", ""
            text = action.toolTip()
            return ("" if text == action.text().replace("&", "") else text), action.property(PROPERTY) or obj.property(PROPERTY) or ""
        return obj.toolTip(), obj.property(PROPERTY) or ""


_watch: _Watch | None = None


def mark(widget, place: str):
    """Ties a control to its page. For a menu: the page of the entries that have none of their own."""
    global _watch
    from shiboken6 import isValid
    if _watch is None or not isValid(_watch):
        _watch = _Watch(QApplication.instance())
    if place:
        if not widget.property(PROPERTY):
            widget.installEventFilter(_watch)
        widget.setProperty(PROPERTY, place)
    return widget


class HelpMark(QPushButton):
    """The small “?” beside a title."""

    def __init__(self, place: str, parent: QWidget | None = None):
        super().__init__("?", parent)
        self.setObjectName("HelpMark")
        self.setProperty("raw", True)
        self.setProperty(PROPERTY, place)
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName("Help")
        self.setToolTip("Open the help")
        self.clicked.connect(lambda: open_help(self.property(PROPERTY)))


def under_mouse() -> str:
    """Page of what is under the mouse, or of what holds it; "" when nothing says."""
    w = QApplication.widgetAt(QCursor.pos())
    while w is not None:
        if place := w.property(PROPERTY):
            return place
        w = w.parentWidget()
    return ""
