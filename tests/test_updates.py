"""New versions: asked once, looked for once a day at most, never installed."""
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QEventLoop, QTimer

import app_info
import settings
import updates
import extra_window


class GitHub(BaseHTTPRequestHandler):
    """In place of the real one: no test goes on the Internet."""
    status, to, seen = 302, "", []

    def do_HEAD(self):  # noqa: N802
        GitHub.seen.append((self.path, dict(self.headers)))
        self.send_response(GitHub.status)
        if GitHub.to:
            self.send_header("Location", GitHub.to[self.path] if isinstance(GitHub.to, dict) else GitHub.to)
        self.send_header("Set-Cookie", "who=1")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *_args):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        from gui import create_app
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {k: tmp.name for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME")})
        env.start()
        self.addCleanup(env.stop)
        settings.save_language("en")
        self.app, self.window = create_app([])
        self.addCleanup(lambda w=self.window: extra_window.WindowCase.leave(w))
        server = HTTPServer(("127.0.0.1", 0), GitHub)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        GitHub.status, GitHub.to, GitHub.seen = 302, "https://example.com/someone/else/releases/tag/v99.0.0", []
        self.looker = self.window.versions.looker
        self.looker.address = f"http://127.0.0.1:{server.server_port}/latest"
        self.notice = self.window.notice

    def wait(self, until=lambda: False, most=5000):
        loop, tick = QEventLoop(), QTimer()
        tick.timeout.connect(lambda: loop.quit() if until() else None)
        tick.start(10)
        QTimer.singleShot(most, loop.quit)
        loop.exec()

    def look(self, asked=False):
        n = len(GitHub.seen)
        self.looker.look(asked)
        self.wait(lambda: len(GitHub.seen) > n and self.looker._reply is None)


class Numbers(unittest.TestCase):
    def test_versions_are_compared_as_numbers(self):
        self.assertGreater(updates.numbers("v1.10.0"), updates.numbers("1.9.3"))
        for odd in ("v1.2", "1.2.0-beta", "", None, 3, "v1.2.0\n", "1.2.0/../x"):
            self.assertIsNone(updates.numbers(odd), odd)
        self.assertIsNotNone(updates.numbers(app_info.VERSION))

    def test_address(self):
        self.assertEqual(updates.ADDRESS, "https://github.com/Celeautech-Lab/CeleauSlicer/releases/latest")


class Consent(Base):
    def test_nothing_is_sent_before_the_answer(self):
        self.assertIsNone(updates.allowed())
        self.looker.look_if_due()
        self.wait(most=200)
        self.assertEqual(GitHub.seen, [])

    def test_not_asked_at_the_very_first_opening(self):
        self.window.versions.start(ask=False)
        self.assertTrue(self.notice.isHidden())
        self.window.versions.start(ask=True)
        self.assertFalse(self.notice.isHidden())

    def test_no_is_kept(self):
        self.window.versions.start(ask=True)
        self.notice.buttons["no"].click()
        self.assertTrue(self.notice.isHidden())
        self.assertIs(updates.allowed(), False)
        self.looker.look_if_due()
        self.window.versions.start(ask=True)
        self.assertTrue(self.notice.isHidden())
        self.wait(most=200)
        self.assertEqual(GitHub.seen, [])

    def test_yes_looks_at_once_and_turns_the_switch_on(self):
        self.window.versions.start(ask=True)
        self.notice.buttons["yes"].click()
        self.assertTrue(self.window.settings_page.look.isChecked())
        self.wait(lambda: not self.notice.isHidden())
        self.assertIn("99.0.0", self.notice.text.text())

    def test_the_switch_of_the_settings(self):
        self.window.settings_page.look.switch.setChecked(True)
        self.assertIs(updates.allowed(), True)
        self.window.settings_page.look.switch.setChecked(False)
        self.assertIs(updates.allowed(), False)


class Looking(Base):
    def test_what_is_sent(self):
        self.look()
        self.look()
        path, headers = GitHub.seen[1]           # with the cookie of the first one, if it was kept
        self.assertEqual(path, "/latest")
        self.assertEqual(headers["User-Agent"], app_info.NAME)
        self.assertNotIn(app_info.VERSION, str(headers))
        self.assertFalse({"Cookie", "Referer", "Authorization"} & set(headers))

    def test_looks_by_itself_after_the_start(self):
        updates.allow(True)
        self.looker.start()
        self.wait(lambda: not self.notice.isHidden(), 6000)
        self.assertFalse(self.notice.isHidden())

    def test_once_a_day(self):
        updates.allow(True)
        self.assertTrue(updates.due())
        self.look()
        self.assertFalse(updates.due())
        self.looker.look_if_due()
        self.wait(most=200)
        self.assertEqual(len(GitHub.seen), 1)
        self.assertTrue(updates.due(time.time() + updates.EVERY_S + 1))
        self.assertTrue(updates.due(time.time() - 3600))                 # the clock was set back

    def test_the_page_is_ours_not_the_one_of_the_answer(self):
        self.look()
        with mock.patch("ui.dialogs.open_url") as opened:
            self.notice.buttons["see"].click()
        opened.assert_called_once_with(app_info.SOURCE_URL + "/releases/tag/v99.0.0")

    def test_a_version_left_out_is_not_said_again_except_when_asked(self):
        self.look()
        self.notice.buttons["skip"].click()
        self.look()
        self.assertTrue(self.notice.isHidden())
        self.look(asked=True)
        self.assertFalse(self.notice.isHidden())
        self.notice.hide()
        GitHub.to = "/x/releases/tag/v99.0.1"
        self.look()
        self.assertFalse(self.notice.isHidden())

    def test_same_or_older(self):
        for tag in (f"v{app_info.VERSION}", "v0.9.0"):
            GitHub.to = f"/x/releases/tag/{tag}"
            self.look()
            self.assertTrue(self.notice.isHidden(), tag)
        self.window.settings_page.look_btn.click()
        self.wait(lambda: self.window.settings_page.look_btn.isEnabled())
        self.assertEqual(self.window.settings_page.look_said.text(), "You have the latest version.")

    def test_a_bad_answer_is_only_said_when_asked(self):
        said = self.window.settings_page.look_said
        for status, to, words in ((429, "", "too many"), (404, "", "no version"), (200, "", "no version"), (302, "/x/releases", "no version"), (302, "/x/releases/tag/v2-beta", "no version"), (302, "/login?v99.0.0", "no version")):
            GitHub.status, GitHub.to = status, to
            said.setText("")
            self.look()
            self.assertEqual(said.text(), "")
            self.look(asked=True)
            self.assertIn(words, said.text())
            self.assertTrue(self.notice.isHidden())
        self.assertTrue(updates.due())

    def test_a_renamed_repository_is_followed_but_not_elsewhere_nor_forever(self):
        GitHub.to = {"/latest": "/new/releases/latest", "/new/releases/latest": "/new/releases/tag/v99.0.0"}
        self.look()
        self.wait(lambda: not self.notice.isHidden(), 2000)
        self.assertFalse(self.notice.isHidden())
        self.notice.hide()
        for to, most in (("/again/releases/latest", updates.MOST_STEPS), ("https://127.0.0.1:9/x/releases/latest", 1)):
            GitHub.to, GitHub.seen = to, []
            self.look()
            self.wait(most=300)
            self.assertEqual(len(GitHub.seen), most)
            self.assertTrue(self.notice.isHidden())

    def test_without_a_connection(self):
        self.looker.address = "http://127.0.0.1:9/latest"
        self.window.settings_page.look_btn.click()
        self.wait(lambda: self.window.settings_page.look_btn.isEnabled())
        self.assertIn("does not answer", self.window.settings_page.look_said.text())


class WithoutTheView(Base):
    def test_a_computer_without_opengl_is_told(self):
        """Off screen, there is none."""
        self.window.show()
        said = self.window.prepare_page.view.no_gl
        self.assertFalse(said.isVisible())
        self.wait(said.isVisible, 5000)
        self.assertTrue(said.isVisible())


class Mac(unittest.TestCase):
    def test_shortcuts_are_written_as_on_the_keyboard(self):
        from ui import i18n
        with mock.patch.object(i18n, "MAC", True):
            self.assertEqual(i18n.keys("Undo (Ctrl+Z)"), "Undo (Cmd+Z)")
        with mock.patch.object(i18n, "MAC", False):
            self.assertEqual(i18n.keys("Undo (Ctrl+Z)"), "Undo (Ctrl+Z)")

    def test_files_opened_from_the_finder(self):
        """They come as an event, also before the window is there."""
        import subprocess
        code = ("import sys; sys.path.insert(0, 'src')\nfrom gui import _application\nfrom PySide6.QtCore import QTimer, QUrl\nfrom PySide6.QtGui import QFileOpenEvent\n"
                "app = _application(['x']); got = []\nclass W:\n    open_paths = lambda s, p: got.append([x.name for x in p])\n"
                "app.sendEvent(app, QFileOpenEvent('/tmp/a.stl')); app.sendEvent(app, QFileOpenEvent('/tmp/b.stl'))\n"
                "QTimer.singleShot(400, lambda: (got.append('window'), app.give(W())))\n"
                "QTimer.singleShot(600, lambda: app.sendEvent(app, QFileOpenEvent('/tmp/c.celeau')))\nQTimer.singleShot(1000, app.quit); app.exec(); print(got)")
        out = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(out.stdout.strip(), "['window', ['a.stl', 'b.stl'], ['c.celeau']]", out.stderr)


if __name__ == "__main__":
    unittest.main()
