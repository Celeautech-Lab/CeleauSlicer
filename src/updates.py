"""Is there a newer version? Asked to GitHub, once a day at most, and only when the user said yes.

The question holds nothing about the user nor their parts, and the answer is only an address that ends with a number. GitHub sees an
address on the Internet, like any site. Its programming interface would give the same answer, but it only takes 60 questions an hour
for a whole school or company: it is only asked when a file is wanted, for its size and its SHA-256.

A file is downloaded when the user asks for it (``Download``), and kept only if it is the one that GitHub describes. That finds a
damaged file, not a stolen GitHub account: only a signature would. On Windows its installer then runs by itself (``install``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QStandardPaths, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

import app_info
import resources
import settings

ADDRESS = f"{app_info.SOURCE_URL}/releases/latest"       # leads to the page of the last version, neither a draft nor a trial
EVERY_S = 24 * 3600
MOST_STEPS = 3                   # the repository can have been renamed
RELEASES = app_info.SOURCE_URL.replace("https://github.com/", "https://api.github.com/repos/") + "/releases/tags/v{version}"
FILES = f"{app_info.SOURCE_URL}/releases/download/v{{version}}/{{name}}"
MOST_BYTES = 1 << 30
TOO_MANY = "GitHub refuses for now: too many questions from your network. Try again later"
NO_ANSWER = "GitHub does not answer. Check the connection of this computer"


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


def _request(address: QUrl, redirects: QNetworkRequest.RedirectPolicy) -> QNetworkRequest:
    request = QNetworkRequest(address)
    request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, app_info.NAME)          # GitHub wants one
    request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, redirects)
    request.setAttribute(QNetworkRequest.Attribute.CookieLoadControlAttribute, QNetworkRequest.LoadControl.Manual)
    request.setAttribute(QNetworkRequest.Attribute.CookieSaveControlAttribute, QNetworkRequest.LoadControl.Manual)
    request.setTransferTimeout(15_000)           # without a single byte
    return request


# ---------------------------------------------------------------- the file
def file_name() -> str | None:
    """The one of this computer. None: started from its source code, there is nothing to replace."""
    if not resources.is_frozen():
        return None
    return {"win32": "CeleauSlicer-Windows-x64-setup.exe", "darwin": "CeleauSlicer-macOS-AppleSilicon.dmg", "linux": "CeleauSlicer-Linux-x64.tar.gz"}.get(sys.platform)


def installs_itself() -> bool:
    """Only over what the Windows installer put there. Elsewhere, the file goes to the downloads of the user."""
    return sys.platform == "win32" and resources.is_frozen() and Path(sys.executable).with_name("unins000.exe").is_file()


def _own_folder() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)) / "update"


def target(version: str) -> Path:
    name = file_name() or ""
    if installs_itself():
        return _own_folder() / f"{version}-{name}"
    stem, dot, end = name.partition(".")
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)) / f"{stem}-{version}{dot}{end}"


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Download(QObject):
    """One file, asked by the user. ``ready`` only comes for a file whose SHA-256 is the one that GitHub gives."""
    moved = Signal(int, int)     # bytes there, bytes in all
    ready = Signal(object)       # its path
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.releases, self.files = RELEASES, FILES
        self._net = QNetworkAccessManager(self)
        self._reply: QNetworkReply | None = None
        self._part = None
        self.version = self.sha = ""

    def busy(self) -> bool:
        return self._reply is not None

    def start(self, version: str) -> None:
        if self.busy() or numbers(version) is None or not file_name():
            return
        self.version, self.path = version, target(version)
        self._reply = self._net.get(_request(QUrl(self.releases.format(version=version)), QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy))
        self._reply.finished.connect(self._described)

    def cancel(self) -> None:
        reply, self._reply = self._reply, None           # first: its end is then nobody's
        if reply is not None:
            reply.abort()
            reply.deleteLater()
        self._drop()

    def _drop(self) -> None:
        if self._part is not None:
            self._part.close()
            Path(self._part.name).unlink(missing_ok=True)
            self._part = None

    def _fail(self, why: str) -> None:
        self.cancel()
        self.failed.emit(why)

    def _described(self) -> None:
        reply, self._reply = self._reply, None
        if reply is None:                                # cancelled
            return
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        said = bytes(reply.readAll())
        reply.deleteLater()
        if status != 200:
            self._fail(TOO_MANY if status in (403, 429) else NO_ANSWER if status is None else "GitHub does not have this file")
            return
        try:
            file = next(a for a in json.loads(said)["assets"] if a["name"] == file_name() and a["state"] == "uploaded")
            self.size, self.sha = int(file["size"]), re.fullmatch(r"sha256:([0-9a-f]{64})", file["digest"]).group(1)
            if not 0 < self.size <= MOST_BYTES:
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
            self._fail("GitHub does not have this file")
            return
        try:
            if self.path.is_file() and self.path.stat().st_size == self.size and digest(self.path) == self.sha:
                self.ready.emit(self.path)               # from last time
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(self.path.parent).free < 2 * self.size:
                self._fail("There is not enough room on the disk")
                return
            self._part = self.path.with_name(self.path.name + ".part").open("wb")
        except OSError as exc:
            self._fail(f"The file could not be written: {exc}")
            return
        self._sum, self._there = hashlib.sha256(), 0
        self._reply = self._net.get(_request(QUrl(self.files.format(version=self.version, name=file_name())), QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy))
        self._reply.readyRead.connect(self._take)
        self._reply.finished.connect(self._taken)

    def _take(self) -> None:
        if self._reply is None or self._reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200:
            return
        piece = bytes(self._reply.readAll())
        self._there += len(piece)
        if self._there > self.size:
            self._fail("The file is not the one that GitHub describes")
            return
        try:
            self._part.write(piece)
        except OSError as exc:
            self._fail(f"The file could not be written: {exc}")
            return
        self._sum.update(piece)
        self.moved.emit(self._there, self.size)

    def _taken(self) -> None:
        self._take()
        if self._reply is None:
            return
        status, error = self._reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute), self._reply.error()
        if status != 200 or error != QNetworkReply.NetworkError.NoError:
            self._fail("GitHub does not have this file" if status not in (None, 200) else "The connection was cut")
            return
        if self._there != self.size or self._sum.hexdigest() != self.sha:
            self._fail("The file is not the one that GitHub describes")
            return
        try:
            self._part.close()
            os.replace(self._part.name, self.path)
        except OSError as exc:
            self._fail(f"The file could not be written: {exc}")
            return
        self._part = None
        reply, self._reply = self._reply, None
        reply.deleteLater()
        self.ready.emit(self.path)


# ---------------------------------------------------------------- the installer of Windows
def installing(version: str) -> None:
    _keep(installing=version)


def installed() -> tuple[str, bool] | None:
    """At the start: the version that was being installed, and whether this is the one. Said once."""
    version = _kept().get("installing")
    if not isinstance(version, str) or not version:
        return None
    _keep(installing="")
    return version, numbers(version) == numbers(app_info.VERSION)


def tidy() -> None:
    """At the start: the installers that served, and the pieces of a download that a crash left. In our own folder only."""
    if not installs_itself() or not _own_folder().is_dir():
        return
    for path in _own_folder().iterdir():
        there = numbers(path.name.partition("-")[0])
        if path.suffix == ".part" or there and there <= numbers(app_info.VERSION):
            try:
                path.unlink()
            except OSError:                      # its installer is still ending: next time
                pass


def setup_arguments(language: str) -> list[str]:
    """Its window only shows a bar. It closes what an AI application still holds open, and opens the new version."""
    return ["/SILENT", "/NORESTART", "/CLOSEAPPLICATIONS", "/FORCECLOSEAPPLICATIONS", f"/LANG={'fr' if language == 'fr' else 'en'}", "/RELAUNCH=1"]


def install(setup: Path, language: str) -> bool:
    """Once the window is closed, just before the end of this program: its files must be free."""
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"                # for the program that the installer opens
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)                # the installer must not take its libraries in the folder that it empties
    done = QProcess.startDetached(str(setup), setup_arguments(language), str(setup.parent))
    return done[0] if isinstance(done, tuple) else bool(done)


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
        self._reply = self._net.head(_request(address, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy))       # the address only, not the page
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
                self.failed.emit(TOO_MANY if status in (403, 429) else NO_ANSWER if status is None else "GitHub gave no version number")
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
