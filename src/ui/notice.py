"""One line at the top of the window: a question or a piece of news that does not stop the work."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QWidget

import app_info
import updates
from ui import dialogs
from ui.widgets import Button, IconLabel, label


class Notice(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Banner")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(20, 8, 12, 8)
        self._row.setSpacing(10)
        self._icon: QWidget | None = None
        self.text = label("", wrap=True)
        self._row.addWidget(self.text, 1)
        self.buttons: dict[str, Button] = {}
        self.hide()

    def say(self, icon: str, text: str, buttons) -> None:
        """``buttons``: (key, text, look, what it does). Each one closes the line."""
        for w in (*self.buttons.values(), *([self._icon] if self._icon else [])):
            self._row.removeWidget(w)
            w.hide()
            w.deleteLater()
        self._icon = IconLabel(icon, 22)
        self._row.insertWidget(0, self._icon)
        self.text.setText(text)
        self.buttons = {}
        for key, title, look, slot in buttons:
            btn = self.buttons[key] = Button(title, None, look)
            btn.clicked.connect(lambda _=False, s=slot: (self.hide(), s() if s else None))
            self._row.addWidget(btn)
        self.show()


class NewVersions:
    """Asks once whether to look, then says what was found."""

    def __init__(self, notice: Notice, looker: updates.Updates, allowed_changed):
        self.notice, self.looker, self._changed = notice, looker, allowed_changed
        looker.found.connect(self.found)

    def start(self, ask: bool) -> None:
        """``ask``: not at the very first opening, which has questions enough."""
        if updates.allowed() is None and ask:
            self.notice.say("restore", f"Shall {app_info.NAME} look once a day for a newer version? It asks GitHub for its number. Nothing is sent about you or your parts, and nothing is installed.",
                            (("yes", "Yes", "filled", lambda: self._answer(True)), ("no", "No", "outlined", lambda: self._answer(False))))
        self.looker.start()

    def _answer(self, on: bool) -> None:
        try:
            updates.allow(on)
        except OSError as exc:
            dialogs.error(self.notice.window(), "Settings not saved", str(exc))
            return
        self._changed(on)
        if on:
            self.looker.look()

    def found(self, version: str) -> None:
        self.notice.say("restore", f"{app_info.NAME} {version} is available. You have {app_info.VERSION}.",
                        (("see", "See what is new", "filled", lambda: dialogs.open_url(updates.page(version))),
                         ("skip", "Not this one", "outlined", lambda: self._skip(version)), ("later", "Later", "outlined", None)))

    @staticmethod
    def _skip(version: str) -> None:
        try:
            updates.skip(version)
        except OSError:
            pass
