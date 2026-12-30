"""gui.py — Start the CeleauSlicer interface (PySide6)."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent)
if _SRC not in sys.path:  # The interface modules use absolute imports.
    sys.path.insert(0, _SRC)

from plan import ExecutionPlan, PlanItem  # noqa: E402,F401  (public names kept from 1.x)


def _application(argv):
    """The QApplication. A Mac gives it the files to open while it runs, not on its command line: kept until the window is there."""
    from PySide6.QtCore import QEvent, QTimer
    from PySide6.QtWidgets import QApplication

    class Application(QApplication):
        window, waiting = None, ()

        def event(self, event):                 # only what is sent to the application itself, not to its widgets
            if event.type() != QEvent.Type.FileOpen or not event.file():
                return super().event(event)
            self.waiting = (*self.waiting, Path(event.file()))
            QTimer.singleShot(200, self.give)    # several files come one by one
            return True

        def give(self, window=None) -> None:
            self.window = window or self.window
            if self.window is not None and self.waiting:
                paths, self.waiting = list(self.waiting), ()
                self.window.open_paths(paths)
    return Application(argv)


def create_app(argv: list[str] | None = None, welcome: bool = False):
    """Create the QApplication, install the theme and return (app, window). ``welcome``: on a computer never used, asks first."""
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    import app_info
    import resources
    import settings
    from ui import i18n, theme

    from PySide6.QtGui import QSurfaceFormat

    from ui.viewport import surface_format

    QSurfaceFormat.setDefaultFormat(surface_format())
    app = QApplication.instance() or _application(argv if argv is not None else sys.argv)
    QCoreApplication.setApplicationName(app_info.NAME)
    QCoreApplication.setOrganizationName(app_info.ORGANIZATION)
    QCoreApplication.setApplicationVersion(app_info.VERSION)
    icon = QIcon()
    for name in ("app_icon.png", "app_icon_32.png", "app_icon_24.png", "app_icon_16.png"):       # drawn again for the small sizes
        icon.addFile(str(resources.asset("icon", name)))
    app.setWindowIcon(icon)
    theme.install(app)
    i18n.set_language(settings.load_language())
    i18n.install()

    from ui import welcome as first
    answer = first.ask() if welcome and first.wanted() else ""
    from ui.main_window import MainWindow
    window = MainWindow()
    window.answered, window.guided = bool(answer), answer == first.FIRST
    return app, window


def wait_for(kept: Path, most: float = 60.0) -> None:
    """A small window until the new program has taken the open series back: a start can take ten seconds or more."""
    import time

    from PySide6.QtCore import QEventLoop, Qt, QTimer
    from PySide6.QtWidgets import QHBoxLayout, QWidget

    import app_info
    from ui.widgets import IconLabel, label
    box = QWidget(None, Qt.WindowType.Dialog | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint)
    box.setWindowTitle(app_info.NAME)
    row = QHBoxLayout(box)
    row.setContentsMargins(28, 24, 32, 24)
    row.setSpacing(16)
    row.addWidget(IconLabel("restore", 28))
    row.addWidget(label("The application is starting again. Your series comes back in a few seconds.", "Strong"))
    box.show()
    loop, tick, end = QEventLoop(), QTimer(), time.monotonic() + most
    tick.timeout.connect(lambda: loop.quit() if not kept.exists() or time.monotonic() > end else None)
    tick.start(150)
    loop.exec()
    box.close()


def run_gui(paths=None):
    """Run the interface; return (last generated plan, its output path)."""
    from PySide6.QtCore import QProcess, QTimer

    import plugins
    plugins.begin()                             # before the features are read
    app, window = create_app(welcome=not paths)
    room = app.primaryScreen().availableGeometry()           # a small laptop, or a large scale
    window.resize(min(window.width(), room.width()), min(window.height(), room.height() - 32))         # 32: the title bar
    window.show()
    if not window.reopen():
        window.offer_recovery()
    QTimer.singleShot(0, plugins.ready)
    window.versions.start(ask=not window.answered)           # before a window that waits for an answer
    if window.guided:
        window.tour.start()                     # its first step is the printer
    elif not window.ws.has_printer:
        window.need_printer()
    if paths:
        window.open_paths([p.resolve() for p in paths])
    app.give(window)
    app.exec()
    if window.restarting:
        # Once everything is closed. A packaged program is its own interpreter.
        import os

        import resources
        os.environ.pop(plugins.WITHOUT, None)
        if window.setup is not None:
            import updates
            from ui import i18n
            os.environ.pop("CELEAUSLICER_TRY_PLUGIN", None)
            if updates.install(window.setup, i18n.language):
                return window.last_plan, window.last_output          # at once: the installer waits for the files
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        command = [sys.executable] if resources.is_frozen() else [sys.executable, str(Path(__file__).with_name("main.py"))]
        if QProcess.startDetached(command[0], command[1:]):
            wait_for(window.kept_series())
    return window.last_plan, window.last_output
