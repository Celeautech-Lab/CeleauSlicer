"""One line at the top of the window: a question or a piece of news that does not stop the work."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QProgressBar, QWidget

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
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedSize(160, 6)
        self._row.addWidget(self.bar)
        self.buttons: dict[str, Button] = {}
        self.hide()

    def say(self, icon: str, text: str, buttons, stay=(), bar: bool = False) -> None:
        """``buttons``: (key, text, look, what it does). Each one closes the line, except those of ``stay``."""
        for w in (*self.buttons.values(), *([self._icon] if self._icon else [])):
            self._row.removeWidget(w)
            w.hide()
            w.deleteLater()
        self._icon = IconLabel(icon, 22)
        self._row.insertWidget(0, self._icon)
        self.text.setText(text)
        self.bar.setVisible(bar)
        self.bar.setRange(0, 0)
        self.buttons = {}
        for key, title, look, slot in buttons:
            btn = self.buttons[key] = Button(title, None, look)
            btn.clicked.connect(lambda _=False, k=key, s=slot: (None if k in stay else self.hide(), s() if s else None))
            self._row.addWidget(btn)
        self.show()


class NewVersions:
    """Asks once whether to look, then says what was found, downloads it and, on Windows, has it installed.

    ``install(path, version)``: closes the application for the installer; False when the user stays.
    """

    def __init__(self, notice: Notice, looker: updates.Updates, allowed_changed, install):
        self.notice, self.looker, self._changed, self._install = notice, looker, allowed_changed, install
        self.download = updates.Download(notice)
        looker.found.connect(self.found)
        self.download.moved.connect(self._moved)
        self.download.ready.connect(self._ready)
        self.download.failed.connect(self._failed)

    def start(self, ask: bool) -> None:
        """``ask``: not at the very first opening, which has questions enough."""
        try:
            updates.tidy()
            was = updates.installed()
        except OSError:
            was = None
        if was:
            version, there = was
            self.notice.say(*(("check", f"{app_info.NAME} is now {version}.") if there else ("warning", f"{app_info.NAME} {version} was not installed. This is still {app_info.VERSION}.")),
                            (("see", "See what is new" if there else "Open its page", "filled", lambda: dialogs.open_url(updates.page(version))), ("close", "Close", "outlined", None)))
        elif updates.allowed() is None and ask:
            self.notice.say("restore", f"Shall {app_info.NAME} look once a day for a newer version? It asks GitHub for its number. Nothing is sent about you or your parts, and nothing is installed without you.",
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
        if self.download.busy():
            return                               # its line is there
        get = updates.file_name()
        self.notice.say("restore", f"{app_info.NAME} {version} is available. You have {app_info.VERSION}.",
                        (*((("get", "Download and install" if updates.installs_itself() else "Download", "filled", lambda: self._get(version)),) if get else ()),
                         ("see", "See what is new", "outlined" if get else "filled", lambda: dialogs.open_url(updates.page(version))),
                         ("skip", "Not this one", "outlined", lambda: self._skip(version)), ("later", "Later", "outlined", None)), stay=("get", "see"))

    # ---------------------------------------------------------------- the file
    def _get(self, version: str) -> None:
        self.notice.say("save", f"Downloading {app_info.NAME} {version}…", (("cancel", "Cancel", "outlined", self.download.cancel),), bar=True)
        self.download.start(version)

    def _moved(self, there: int, size: int) -> None:
        self.notice.bar.setRange(0, 1000)
        self.notice.bar.setValue(there * 1000 // size)
        self.notice.text.setText(f"Downloading {app_info.NAME} {self.download.version}: {there / 1e6:.0f} of {size / 1e6:.0f} MB")

    def _failed(self, why: str) -> None:
        version = self.download.version
        self.notice.say("warning", f"{app_info.NAME} {version} was not downloaded. {why}.",
                        (("again", "Try again", "filled", lambda: self._get(version)), ("see", "Open its page", "outlined", lambda: dialogs.open_url(updates.page(version))),
                         ("later", "Later", "outlined", None)), stay=("again", "see"))

    def _ready(self, path: Path) -> None:
        version, later = self.download.version, ("later", "Later", "outlined", None)
        if updates.installs_itself():
            self.notice.say("check", f"{app_info.NAME} {version} is ready. The application closes for about a minute, then opens again with your series.",
                            (("install", "Install now", "filled", lambda: self._go(path, version)), later), stay=("install",))
        elif path.suffix == ".dmg":
            self.notice.say("check", f"{app_info.NAME} {version} is in your downloads. Open it, close this one, then drag the new one into Applications, over the old one.",
                            (("open", "Open it", "filled", lambda: dialogs.open_file(path)), later), stay=("open",))
        else:
            self.notice.say("check", f"{app_info.NAME} {version} is in your downloads. Close this one, then extract the new one in its place.",
                            (("open", "Show the folder", "filled", lambda: dialogs.open_file(path.parent)), later), stay=("open",))

    def _go(self, path: Path, version: str) -> None:
        try:
            same = updates.digest(path) == self.download.sha             # it may have waited for days
        except OSError:
            same = False
        if not same:
            self._failed("The file is not the one that GitHub describes")
        elif self._install(path, version):
            self.notice.hide()

    @staticmethod
    def _skip(version: str) -> None:
        try:
            updates.skip(version)
        except OSError:
            pass
