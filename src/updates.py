"""Is there a newer version? Asked to GitHub, once a day at most, and only when the user said yes.

The question holds nothing about the user nor their parts, and the answer is only an address that ends with a number: nothing is
downloaded, nothing is installed. GitHub sees an address on the Internet, like any site. Its programming interface would give the same
answer, but it only takes 60 questions an hour for a whole school or company.
"""

from __future__ import annotations

import re
import time

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

import app_info
import settings

ADDRESS = f"{app_info.SOURCE_URL}/releases/latest"       # leads to the page of the last version, neither a draft nor a trial
EVERY_S = 24 * 3600
MOST_STEPS = 3                   # the repository can have been renamed


def _kept() -> dict:
    raw = settings._read(settings.settings_path()).get("updates")
    return raw if isinstance(raw, dict) else {}


def _keep(**values) -> None:
    settings._write({"updates": {**_kept(), **values}})


def allowed() -> bool | None:
    """None: the user was not asked yet."""
    on = _kept().get("on")
    return on if isinstance(on, bool) else None


def allow(on: bool) -> None:
    _keep(on=on)


def skip(version: str) -> None:
    """Not this one: the next one will be said."""
    _keep(skip=version)


def due(now: float | None = None) -> bool:
    last, now = _kept().get("looked"), time.time() if now is None else now
    return not isinstance(last, (int, float)) or not 0 <= now - last < EVERY_S          # a clock set back does not stop it


def numbers(version: str) -> tuple[int, ...] | None:
    """v1.10.0 -> (1, 10, 0); None for anything else, such as a trial version."""
    m = re.fullmatch(r"v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})", version) if isinstance(version, str) else None
    return tuple(map(int, m.groups())) if m else None


def page(version: str) -> str:
    """Written here, never taken from the answer."""
    return f"{app_info.SOURCE_URL}/releases/tag/v{version}"


class Updates(QObject):
    found = Signal(str)          # a newer version
    latest = Signal()            # this one is the latest
    failed = Signal(str)         # said only when the user asked

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.address = ADDRESS
        self._net = QNetworkAccessManager(self)
        self._reply: QNetworkReply | None = None
        self._asked = False
        self._clock = QTimer(self)               # the application can stay open for days
        self._clock.setInterval(3600 * 1000)
        self._clock.timeout.connect(self.look_if_due)

    def start(self) -> None:
        self._clock.start()
        QTimer.singleShot(3000, self, self.look_if_due)          # the window first

    def look_if_due(self) -> None:
        if allowed() and due():
            self.look()

    def look(self, asked: bool = False) -> None:
        """``asked``: by the button, so that every answer is said, even about a version that was left out."""
        self._asked = self._asked or asked
        if self._reply is None:
            self._steps = MOST_STEPS
            self._ask(QUrl(self.address))

    def _ask(self, address: QUrl) -> None:
        self._steps -= 1
        request = QNetworkRequest(address)
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, app_info.NAME)          # GitHub wants one
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setAttribute(QNetworkRequest.Attribute.CookieLoadControlAttribute, QNetworkRequest.LoadControl.Manual)
        request.setAttribute(QNetworkRequest.Attribute.CookieSaveControlAttribute, QNetworkRequest.LoadControl.Manual)
        request.setTransferTimeout(15_000)
        self._reply = self._net.head(request)                    # the address only, not the page
        self._reply.finished.connect(self._answered)

    def _answered(self) -> None:
        reply, self._reply = self._reply, None
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        target = reply.attribute(QNetworkRequest.Attribute.RedirectionTargetAttribute)
        target = reply.url().resolved(target) if isinstance(target, QUrl) else QUrl()
        reply.deleteLater()
        path = target.path()
        if path.endswith("/releases/latest") and self._steps > 0 and (target.scheme(), target.authority()) == (reply.url().scheme(), reply.url().authority()):
            self._ask(target)
            return
        asked, self._asked = self._asked, False
        there = numbers(path.rpartition("/")[2]) if "/releases/tag/" in path else None
        if there is None:
            if asked:
                self.failed.emit("GitHub refuses for now: too many questions from your network. Try again later" if status in (403, 429)
                                 else "GitHub does not answer. Check the connection of this computer" if status is None else "GitHub gave no version number")
            return
        try:
            _keep(looked=time.time())
        except OSError:
            pass                                 # asked again next time
        version = ".".join(map(str, there))
        if there <= numbers(app_info.VERSION):
            if asked:
                self.latest.emit()
        elif asked or version != _kept().get("skip"):
            self.found.emit(version)
