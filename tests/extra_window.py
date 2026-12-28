"""A real window in an empty configuration, for the tests of the features of src/extras."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
try:
    import PySide6.QtWidgets  # noqa: F401
except ImportError:
    raise unittest.SkipTest("PySide6 not installed") from None

import extras  # noqa: E402
import settings  # noqa: E402
import shapes  # noqa: E402,F401
from slicer import mesh_io, profiles  # noqa: E402

extras.DEFAULT = True           # every plugin is on: these tests are theirs


class WindowCase(unittest.TestCase):
    KEEP: dict = {}             # {feature: data kept on this computer} before the start

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        env = mock.patch.dict(os.environ, {k: tmp.name for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")})
        env.start()
        self.addCleanup(env.stop)
        for name, data in self.KEEP.items():
            extras.save(name, data)
        settings.save_language("en")
        profiles.save("printer", "P", profiles.printer("klipper", "direct", bed_x=220, bed_y=220, bed_z=250, nozzle_diameter=0.4))
        settings.save_transition("PAUSE")
        from ui.dialogs import Dialog

        def unexpected(dlg):
            from PySide6.QtWidgets import QLabel
            raise AssertionError("dialog: " + " | ".join(x.text() for x in dlg.findChildren(QLabel)))
        dialog = mock.patch.object(Dialog, "exec", unexpected)
        dialog.start()
        self.addCleanup(dialog.stop)
        self.app, self.w = self.start()

    def start(self):
        from gui import create_app
        app, w = create_app(["test"])
        w.show()
        w.ws.set_preset("printer", "P")
        self.messages = []
        w.snackbar.show_message = lambda text, *_a: self.messages.append(text)
        self.addCleanup(lambda: self.leave(w))
        return app, w

    @staticmethod
    def leave(w):
        from shiboken6 import isValid
        if not isValid(w):
            return
        w.ws._saved = w.ws._state()[0]
        w.close()
        w.deleteLater()                 # the style of the next window would be applied to this one as well
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait(self, ready, seconds=20):
        end = time.time() + seconds
        while not ready():
            self.app.processEvents()
            time.sleep(0.002)
            self.assertLess(time.time(), end, "too long")
        self.app.processEvents()

    def add(self, tri, name="Part"):
        mesh_io.write_stl(self.dir / f"{name}.stl", tri)
        self.w.prepare_page.add_files([self.dir / f"{name}.stl"])
        return self.w.ws.plate.items[-1]

    def slice(self):
        self.w.slice_current()
        self.wait(lambda: not self.w.ws.busy and self.w.ws.project.is_current(self.w.ws.plate))

    def series(self, name="out.gcode"):
        """Generates the whole series into one file."""
        from ui import sequence_page
        from ui.dialogs import Dialog
        from ui.generate_dialog import GenerateDialog
        self.w.show_page(2)

        def accept(d):
            d.result_key = "generate"
        with mock.patch.object(Dialog, "exec", lambda d: None), mock.patch.object(GenerateDialog, "exec", accept), \
                mock.patch.object(sequence_page.QFileDialog, "getSaveFileName", return_value=(str(self.dir / name), "")):
            self.w.sequence_page.generate_gcode()
        return self.dir / name

    def printer(self, kind="moonraker", ident="1", **state):
        """A connected printer whose states are given by the test."""
        from types import SimpleNamespace

        import printers
        s = self.w.printer_page._add(printers.Link(ident, kind, name=f"Printer {ident}", host="printer.local"))
        s.driver = SimpleNamespace(link=s.link, CAN_RESUME=True, close=lambda: None)
        s.timer.stop()
        s.state = printers.State(**state)
        return s

    @staticmethod
    def tell(session, state, **more):
        import printers
        session.state = printers.State(state=state, **more)
        session.changed.emit()
