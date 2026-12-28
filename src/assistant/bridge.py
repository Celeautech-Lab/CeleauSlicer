"""``CeleauSlicer mcp``: local MCP server for the clients that start a program (Claude Desktop, ChatGPT for desktop, Codex, Antigravity, Gemini CLI…).

One JSON message per line on the standard input and output. The lists are answered here; the tools go to the open window, over a
connection that stays on this computer. When the application is closed, the first tool that is called opens it.
"""

from __future__ import annotations

import http.client
import io
import json
import os
import subprocess
import sys
import threading
import time

import assistant
from assistant import access, protocol, tools

WAIT_OPEN_S, WAIT_CALL_S = 40, 70
OFF = ("CeleauSlicer does not let an AI use it yet. Tell the user: open CeleauSlicer, Settings, “Print by talking to an AI”, and turn it on.")
CLOSED = "CeleauSlicer is not open on this computer. Ask the user to open it, then try again."


def command() -> list[str]:
    """What starts this application."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    from pathlib import Path
    return [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py")]


class Bridge:
    def __init__(self):
        self.lock = threading.Lock()                # one window is opened, not one for each call
        self.opened = False

    def _post(self, body: bytes) -> dict:
        c = http.client.HTTPConnection("127.0.0.1", assistant.load().port, timeout=WAIT_CALL_S)
        try:
            c.request("POST", "/run", body, {"Authorization": f"Bearer {access.Access().local}", "Content-Type": "application/json"})
            r = c.getresponse()
            data = r.read()
        finally:
            c.close()
        if r.status != 200:
            raise ConnectionError(f"HTTP {r.status}")
        return json.loads(data)

    def call(self, name: str, arguments: dict, client: str) -> dict:
        if not assistant.load().on:
            return tools.failure(OFF)
        body = json.dumps({"name": name, "arguments": arguments, "client": client}).encode()
        try:
            return self._post(body)
        except ConnectionRefusedError:
            pass
        except (OSError, ValueError, http.client.HTTPException) as exc:
            return tools.failure(f"CeleauSlicer did not answer ({type(exc).__name__}). If the same request is repeated, first call get_status: it may have been done.")
        with self.lock:
            if not self.opened:
                self.opened = True
                self._open()
        end = time.monotonic() + WAIT_OPEN_S
        while time.monotonic() < end:
            try:
                return self._post(body)
            except ConnectionRefusedError:
                time.sleep(0.5)
            except (OSError, ValueError, http.client.HTTPException):
                break
        self.opened = False
        return tools.failure(CLOSED)

    @staticmethod
    def _open() -> None:
        flags = {"creationflags": 0x00000008 | 0x00000200} if sys.platform == "win32" else {"start_new_session": True}     # on its own: it stays open after the chat
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        try:
            subprocess.Popen(command(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, close_fds=True, **flags)
        except OSError:
            pass


def _streams():
    """Standard input and output as bytes. A Windows program without a console has them only when somebody is listening."""
    out = []
    for fd, std, mode in ((0, sys.stdin, "rb"), (1, sys.stdout, "wb")):
        if std is not None and hasattr(std, "buffer"):
            out.append(std.buffer)
        else:
            out.append(io.open(fd, mode, closefd=False))
    return out


def serve(stdin=None, stdout=None) -> int:
    if stdin is None:
        try:
            stdin, stdout = _streams()
        except OSError:
            return 1
        sys.stdout = sys.stderr                     # nothing else may write among the messages
    bridge, lock, running = Bridge(), threading.Lock(), []

    def reply(message) -> None:
        if message is not None:
            with lock:
                stdout.write(json.dumps(message, ensure_ascii=False).encode() + b"\n")
                stdout.flush()

    def work(message) -> None:
        try:
            reply(protocol.answer(message, lambda n, a, c: bridge.call(n, a, c or client[0])))
        except (OSError, ValueError):
            pass                                    # the client is gone
    client = [""]
    for line in iter(stdin.readline, b""):
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except (ValueError, RecursionError):
            reply(protocol.error(None, protocol.PARSE, "Parse error"))
            continue
        if isinstance(message, dict) and message.get("method") == "tools/call":
            t = threading.Thread(target=work, args=(message,), daemon=True)      # a long tool must not stop the others
            t.start()
            running = [r for r in running if r.is_alive()] + [t]
            continue
        if isinstance(message, dict) and message.get("method") == "initialize" and isinstance(message.get("params"), dict):
            info = message["params"].get("clientInfo")
            client[0] = str(info.get("name", ""))[:60] if isinstance(info, dict) else ""
        work(message)
    for t in running:
        t.join(WAIT_CALL_S)
    return 0
