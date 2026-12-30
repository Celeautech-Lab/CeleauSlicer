"""Plugin used by the Windows build: the installed application updates itself, with a small server in place of GitHub. See check_setup.ps1."""

import hashlib
import http.server
import json
import os
import threading
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

ID = "update_check"
TITLE = "Update check"
TIP = "Only for the build."
VERSION = "1"
AUTHOR = "CeleauTech"
LICENSE = "MIT"
API = 1
SETTINGS = []


def say(text):
    with open(os.environ["CHECK_UPDATE_SAID"], "a", encoding="utf-8") as f:
        f.write(text + "\n")


def serve():
    import updates
    setup = Path(os.environ["CHECK_UPDATE_SETUP"]).read_bytes()
    described = json.dumps({"assets": [{"name": updates.file_name(), "state": "uploaded", "size": len(setup), "digest": "sha256:" + hashlib.sha256(setup).hexdigest()}]}).encode()

    class GitHub(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = described if self.path == "/described" else setup
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):           # a program without a console has nowhere to write
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GitHub)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def go():
    import app_info
    import updates
    if (first := QApplication.activeModalWidget()) is not None:
        first.reject()                           # this computer has no printer: its window waits for one
    window = next(w for w in QApplication.topLevelWidgets() if hasattr(w, "versions"))
    download, notice = window.versions.download, window.notice
    address = serve()
    download.releases, download.files = address + "/described", address + "/file"
    download.failed.connect(lambda why: (say(f"not downloaded: {why}"), QApplication.quit()))
    download.ready.connect(lambda path: (say(f"downloaded: {path.stat().st_size} bytes"), QTimer.singleShot(500, notice.buttons["install"].click)))
    window.versions.found(app_info.VERSION)      # the same one again: what counts is that it is installed
    say(f"installs itself: {updates.installs_itself()}; {notice.text.text()}")
    notice.buttons["get"].click()


def start(app):
    QTimer.singleShot(3000, go)
