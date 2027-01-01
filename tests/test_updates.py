"""New versions: asked once, looked for once a day at most, downloaded and installed only when asked."""
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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

    file, described, files_status, slow, cut = b"", {}, 200, False, False

    def do_GET(self):  # noqa: N802
        GitHub.seen.append((self.path, dict(self.headers)))
        if self.path.startswith("/api/"):
            body, status = json.dumps({"assets": [GitHub.described]}).encode(), GitHub.status if GitHub.status != 302 else 200
        elif self.path.startswith("/files/"):
            self.send_response(302)
            self.send_header("Location", "/stored")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        else:
            body, status = GitHub.file, GitHub.files_status
        self.send_response(status)
        self.send_header("Set-Cookie", "who=1")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body[:len(body) // 2])
            self.wfile.flush()
            if self.path == "/stored" and GitHub.cut:
                self.connection.close()
                return
            while self.path == "/stored" and GitHub.slow:
                time.sleep(0.02)
            self.wfile.write(body[len(body) // 2:])
        except OSError:                          # cancelled by the user
            pass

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
        server = ThreadingHTTPServer(("127.0.0.1", 0), GitHub)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        GitHub.status, GitHub.to, GitHub.seen = 302, "https://example.com/someone/else/releases/tag/v99.0.0", []
        self.server = f"http://127.0.0.1:{server.server_port}"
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


class Getting(Base):
    """The file, once the user asked for it."""
    NAME = "CeleauSlicer-Windows-x64-setup.exe"

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.itself = True
        for name, value in (("file_name", lambda: self.NAME), ("installs_itself", lambda: self.itself), ("_own_folder", lambda: self.folder / "update")):
            patch = mock.patch.object(updates, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.download = self.window.versions.download
        self.addCleanup(self.download.cancel)
        self.download.releases, self.download.files = self.server + "/api/{version}", self.server + "/files/{version}/{name}"
        GitHub.file, GitHub.files_status, GitHub.slow, GitHub.cut = os.urandom(3_000_000), 200, False, False
        GitHub.described = {"name": self.NAME, "state": "uploaded", "size": len(GitHub.file), "digest": "sha256:" + hashlib.sha256(GitHub.file).hexdigest()}
        self.path = self.folder / "update" / f"99.0.0-{self.NAME}"

    def left(self):
        return sorted(p.name for p in self.folder.rglob("*") if p.is_file())

    def get(self):
        self.look()
        self.notice.buttons["get"].click()
        self.wait(lambda: not self.download.busy(), 10_000)

    def test_downloaded_then_offered(self):
        seen = []
        self.download.moved.connect(lambda there, size: seen.append((there, size, self.notice.text.text())))
        self.get()
        self.assertEqual(self.path.read_bytes(), GitHub.file)
        self.assertEqual(self.left(), [self.path.name])
        self.assertEqual(seen[-1], (3_000_000, 3_000_000, "Downloading CeleauSlicer 99.0.0: 3 of 3 MB"))
        self.assertIn("ready", self.notice.text.text())
        self.assertEqual([p for p, _h in GitHub.seen[1:]], ["/api/99.0.0", f"/files/99.0.0/{self.NAME}", "/stored"])
        for _path, headers in GitHub.seen:
            self.assertEqual(headers["User-Agent"], app_info.NAME)
            self.assertFalse({"Cookie", "Referer", "Authorization"} & set(headers))

    def test_not_twice(self):
        self.get()
        GitHub.seen = []
        self.get()
        self.assertEqual([p for p, _h in GitHub.seen], ["/latest", "/api/99.0.0"])
        self.assertIn("ready", self.notice.text.text())
        self.path.write_bytes(b"x" * 3_000_000)                          # damaged since
        self.get()
        self.assertEqual(self.path.read_bytes(), GitHub.file)

    def test_a_wrong_file_is_never_kept(self):
        good = dict(GitHub.described)
        for change, words in (({"digest": "sha256:" + "0" * 64}, "not the one"), ({"size": 2_000_000}, "not the one"), ({"size": 4_000_000}, "not the one"),
                              ({"digest": None}, "does not have"), ({"digest": "md5:1"}, "does not have"), ({"size": 0}, "does not have"), ({"size": 1 << 40}, "does not have"),
                              ({"name": "other.exe"}, "does not have"), ({"state": "starter"}, "does not have")):
            GitHub.described = {**good, **change}
            self.get()
            self.assertIn(words, self.notice.text.text(), change)
            self.assertEqual(self.left(), [], change)
            self.assertNotIn("install", self.notice.buttons)

    def test_what_goes_wrong_is_said_and_can_be_tried_again(self):
        GitHub.cut = True
        self.get()
        self.assertIn("was not downloaded. The connection was cut.", self.notice.text.text())
        self.assertEqual(self.left(), [])
        GitHub.cut, GitHub.files_status = False, 404
        self.notice.buttons["again"].click()
        self.wait(lambda: not self.download.busy())
        self.assertIn("does not have", self.notice.text.text())
        GitHub.files_status, GitHub.status = 200, 403
        self.notice.buttons["again"].click()
        self.wait(lambda: not self.download.busy())
        self.assertIn("too many", self.notice.text.text())
        GitHub.status = 302
        self.notice.buttons["again"].click()
        self.wait(lambda: not self.download.busy())
        self.assertIn("ready", self.notice.text.text())

    def test_no_room(self):
        with mock.patch("shutil.disk_usage", return_value=mock.Mock(free=1000)):
            self.get()
        self.assertIn("not enough room", self.notice.text.text())

    def test_cancel_and_leave(self):
        for stop in (lambda: self.notice.buttons["cancel"].click(), self.window.close):
            GitHub.slow = True
            self.look()
            self.notice.buttons["get"].click()
            self.wait(lambda: any(n.endswith(".part") for n in self.left()))
            self.looker.found.emit("99.0.0")                             # found again meanwhile: the bar stays
            self.assertIn("cancel", self.notice.buttons)
            stop()
            GitHub.slow = False
            self.assertFalse(self.download.busy())
            self.assertEqual(self.left(), [])
            self.assertTrue(self.notice.isHidden() or not self.window.isVisible())

    def test_installed_when_asked_with_the_series_kept(self):
        self.get()
        self.assertFalse(self.window.restarting)
        self.notice.buttons["install"].click()
        self.assertEqual((self.window.restarting, self.window.setup, self.window.isVisible()), (True, self.path, False))
        self.assertTrue(self.window.kept_series().is_file())
        self.assertEqual(updates._kept()["installing"], "99.0.0")

    def test_the_user_stays(self):
        self.get()
        with mock.patch.object(self.window.transition_page, "_resolve_unsaved", return_value=False):
            self.notice.buttons["install"].click()
        self.assertEqual((self.window.restarting, self.window.setup, updates.installed()), (False, None, None))
        self.assertIn("install", self.notice.buttons)
        self.assertFalse(self.notice.isHidden())

    def test_changed_while_it_waited(self):
        self.get()
        self.path.write_bytes(b"other")
        self.notice.buttons["install"].click()
        self.assertFalse(self.window.restarting)
        self.assertIn("not the one", self.notice.text.text())

    def test_the_next_start_says_what_happened(self):
        self.get()
        updates.installing("99.0.0")
        self.window.versions.start(ask=True)
        self.assertEqual(self.notice.text.text(), f"CeleauSlicer 99.0.0 was not installed. This is still {app_info.VERSION}.")
        self.assertTrue(self.path.exists())
        done = self.path.with_name(f"{app_info.VERSION}-{self.NAME}")
        for p in (done, self.path.with_name(self.path.name + ".part")):
            p.write_bytes(b"x")
        updates.installing(app_info.VERSION)
        self.window.versions.start(ask=True)
        self.assertEqual(self.notice.text.text(), f"CeleauSlicer is now {app_info.VERSION}.")
        self.assertEqual(self.left(), [self.path.name])                  # it can still serve
        self.assertIsNone(updates.installed())
        self.itself = False
        done.write_bytes(b"x")
        updates.tidy()
        self.assertTrue(done.exists())

    def test_elsewhere_it_goes_to_the_downloads(self):
        self.itself = False
        for self.NAME, words, opened in (("CeleauSlicer-macOS-AppleSilicon.dmg", "Applications", "CeleauSlicer-macOS-AppleSilicon-99.0.0.dmg"), ("CeleauSlicer-Linux-x64.tar.gz", "extract", "")):
            GitHub.described["name"] = self.NAME
            with mock.patch("PySide6.QtCore.QStandardPaths.writableLocation", return_value=str(self.folder / "downloads")):
                self.get()
            self.assertIn(words, self.notice.text.text())
            self.assertNotIn("install", self.notice.buttons)
            with mock.patch("ui.dialogs.open_file") as out:
                self.notice.buttons["open"].click()
            out.assert_called_once_with(self.folder / "downloads" / opened)
        self.assertEqual(self.left(), ["CeleauSlicer-Linux-x64-99.0.0.tar.gz", "CeleauSlicer-macOS-AppleSilicon-99.0.0.dmg"])

    def test_every_line_is_in_french(self):
        from ui import i18n
        i18n.set_language("fr")
        self.addCleanup(i18n.set_language, "en")
        self.get()
        self.assertEqual(self.notice.text.text(), "CeleauSlicer 99.0.0 est prêt. Le logiciel se ferme pendant une minute environ, puis se rouvre avec votre série.")
        self.assertEqual(i18n.tr("Downloading CeleauSlicer 1.3.0: 12 of 76 MB"), "Téléchargement de CeleauSlicer 1.3.0 : 12 sur 76 Mo")
        self.assertEqual(i18n.tr("CeleauSlicer 1.3.0 was not downloaded. The connection was cut."), "CeleauSlicer 1.3.0 n'a pas été téléchargé. La connexion a été coupée.")
        self.assertEqual(i18n.tr("CeleauSlicer is now 1.3.0."), "CeleauSlicer est maintenant en 1.3.0.")


class Files(unittest.TestCase):
    def test_from_the_source_code_there_is_nothing_to_replace(self):
        self.assertIsNone(updates.file_name())
        self.assertFalse(updates.installs_itself())

    def test_names_are_those_of_the_build(self):
        build = (Path(__file__).resolve().parents[1] / ".github/workflows/build.yml").read_text(encoding="utf-8")
        publish = (Path(__file__).resolve().parents[1] / "tools/publish.sh").read_text(encoding="utf-8")
        for system in ("win32", "darwin", "linux"):
            with mock.patch("resources.is_frozen", return_value=True), mock.patch.object(sys, "platform", system):
                self.assertIn(f"file: {updates.file_name()}}}", build)
                self.assertIn(updates.file_name(), publish)

    def test_the_installer_understands_what_it_is_told(self):
        script = (Path(__file__).resolve().parents[1] / "installer/celeauslicer.iss").read_text(encoding="utf-8-sig")
        self.assertIn("{param:RELAUNCH|0}", script)
        self.assertIn("/RELAUNCH=1", updates.setup_arguments("en"))
        for language in ("en", "fr"):
            self.assertIn(f"/LANG={language}", updates.setup_arguments(language))
            self.assertIn(f'Name: "{language}"; MessagesFile', script)

    def test_addresses(self):
        self.assertEqual(updates.RELEASES, "https://api.github.com/repos/Celeautech-Lab/CeleauSlicer/releases/tags/v{version}")
        self.assertEqual(updates.FILES.format(version="1.2.1", name="x"), "https://github.com/Celeautech-Lab/CeleauSlicer/releases/download/v1.2.1/x")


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
