#!/usr/bin/env python3
"""Checks that a build answers an AI: python tools/check_bridge.py PATH/OF/CeleauSlicer

A Windows program without a console can lose its standard input and output: this is where it would be seen. The last step lets
the bridge open the application by itself, then closes it. Then the extension for Claude: it must let the program go between two
requests, otherwise Windows refuses to delete or replace the folder of the application.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def free(program: Path) -> bool:
    """Windows opens a program for writing only when it does not run."""
    try:
        with open(program, "r+b"):
            return True
    except OSError:
        return False


def check_extension(program: Path, tmp: Path) -> None:
    from assistant import clients
    node = shutil.which("node")
    if node is None:
        print("extension: not checked, node is not installed")
        return
    with zipfile.ZipFile(clients.write_extension(tmp / "check.mcpb")) as z:
        z.extractall(tmp / "extension")
    (tmp / "extension" / "server" / "command.json").write_text(json.dumps([str(program), "mcp"]), encoding="utf-8")
    p = subprocess.Popen([node, str(tmp / "extension" / "server" / "index.js")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    watch = threading.Timer(120, p.kill)
    watch.start()

    def ask(ident, method, **params):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": ident, "method": method, "params": params}).encode() + b"\n")
        p.stdin.flush()
        r = json.loads(p.stdout.readline() or b"{}")
        assert r.get("id") == ident, r
        return r
    try:
        ask(1, "initialize", protocolVersion="2025-11-25", clientInfo={"name": "check"})
        n = len(ask(2, "tools/list")["result"]["tools"])
        busy, start = not free(program), time.monotonic()
        while not free(program):
            assert time.monotonic() - start < 40, "the extension keeps the program running"
            time.sleep(0.5)
        print(f"extension: {n} tools; program {'in use, then ' if busy else ''}free {time.monotonic() - start:.0f} s after the last request")
        assert busy or sys.platform != "win32", "the program did not run: nothing was checked"
        away = program.parent.with_name("away")
        time.sleep(1 if busy else 12)               # elsewhere than on Windows, nothing tells that the program has gone
        program.parent.rename(away)                 # what the user could not do
        text = ask(3, "tools/call", name="get_status", arguments={})["result"]["content"][0]["text"]
        assert "not where it was" in text, text
        away.rename(program.parent)
        assert len(ask(4, "tools/list")["result"]["tools"]) == n
        print("extension: folder moved away and put back while it was running")
    finally:
        watch.cancel()
        p.stdin.close()
        p.wait(30)


def main(program: list[str]) -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME", "USERPROFILE"):
            os.environ[k] = tmp
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        import assistant
        p = subprocess.Popen([*program, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        watch = threading.Timer(120, p.kill)
        watch.start()

        def ask(method, **params):
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode() + b"\n")
            p.stdin.flush()
            line = p.stdout.readline()
            if not line:
                raise SystemExit("no answer from the bridge")
            return json.loads(line)["result"]
        try:
            print("server:", ask("initialize", protocolVersion="2025-11-25", clientInfo={"name": "check"})["serverInfo"])
            print("tools:", len(ask("tools/list")["tools"]))
            text = ask("tools/call", name="get_status", arguments={})["content"][0]["text"]
            assert "turn it on" in text, text
            assistant.save(assistant.Config(on=True))
            r = ask("tools/call", name="get_status", arguments={})
            assert not r.get("isError"), r
            print("application opened:", json.loads(r["content"][0]["text"])["application"])
            r = ask("tools/call", name="draw_model", arguments={"name": "check", "solids": [{"shape": "box", "size": [10, 10, 5], "round_edges": 1}]})
            assert not r.get("isError"), r
            print("drawn:", r["content"][0]["text"][:80])
        finally:
            watch.cancel()
            p.stdin.close()
            p.wait(30)
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/f", "/im", Path(program[0]).name], capture_output=True)
            else:
                for pid in subprocess.run(["pgrep", "-f", program[-1]], capture_output=True, text=True).stdout.split():
                    if int(pid) not in (os.getpid(), os.getppid()):
                        os.kill(int(pid), signal.SIGTERM)
        if len(program) == 1:                       # a build, not the sources
            time.sleep(2)
            check_extension(Path(program[0]).resolve(), Path(tmp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
