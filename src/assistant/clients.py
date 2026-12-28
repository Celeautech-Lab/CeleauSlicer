"""What to give to each AI so that it finds this application. Menus change often: the steps say what to look for, not where to click."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
import zipfile
from pathlib import Path

import app_info
from assistant import bridge, guide, tools

NAME = "celeauslicer"
EXTENSION = "0.2.0"                               # its own number: Claude compares it with the one it has


def command() -> list[str]:
    return [*bridge.command(), "mcp"]


def shell_line(parts: list[str]) -> str:
    return subprocess.list2cmdline(parts) if sys.platform == "win32" else shlex.join(parts)


def json_entry() -> str:
    """mcp_config.json (Antigravity), settings.json (Gemini CLI), claude_desktop_config.json and most of the others."""
    c = command()
    return json.dumps({"mcpServers": {NAME: {"command": c[0], "args": c[1:]}}}, indent=2, ensure_ascii=False)


def toml_entry() -> str:
    """config.toml of Codex, shared with ChatGPT for desktop."""
    c = command()
    return f"[mcp_servers.{NAME}]\ncommand = {json.dumps(c[0], ensure_ascii=False)}\nargs = {json.dumps(c[1:], ensure_ascii=False)}\n"


_LAUNCHER = """// Starts CeleauSlicer, which is already installed on this computer, when a message comes, and lets it go once the messages stop:
// Windows does not let anybody delete or replace a program that runs, and this extension lives as long as Claude does.
const { spawn } = require("child_process");
const [command, ...args] = require("./command.json");
const IDLE = Number(process.env.CELEAUSLICER_IDLE_MS) || 10000;
const GONE = "CeleauSlicer is not where it was when this extension was made. Tell the user: put it back in the same folder, or make the extension again from its settings.";
let child = null, first = null, timer = null, leaving = false;
const waiting = new Map();                        // requests without an answer yet: identifier -> method

const send = (message) => process.stdout.write(JSON.stringify(message) + "\\n");

function lines(stream, use) {
  let rest = "";
  stream.setEncoding("utf8");
  stream.on("data", (text) => {
    const all = (rest + text).split("\\n");
    rest = all.pop();
    all.filter((line) => line.trim()).forEach(use);
  });
}

function answer(id, method, text) {               // in place of the program
  send(method === "tools/call" ? { jsonrpc: "2.0", id, result: { content: [{ type: "text", text }], isError: true } }
                               : { jsonrpc: "2.0", id, error: { code: -32603, message: text } });
}

function rest() {
  clearTimeout(timer);
  if (child && !waiting.size) timer = setTimeout(() => { if (child && !waiting.size) { child.stdin.end(); child = null; } }, leaving ? 0 : IDLE);
}

function start() {
  const mine = spawn(command, args, { stdio: ["pipe", "pipe", "inherit"], windowsHide: true });
  let again = first !== null;                     // told again who the client is: this answer is not for it
  const ended = (text) => {
    if (child !== null && child !== mine) return;
    child = null;
    for (const [id, method] of waiting) answer(id, method, text);
    waiting.clear();
    if (leaving) process.exit(0);
  };
  mine.on("error", (e) => ended(e.code === "ENOENT" ? GONE : "CeleauSlicer could not be started: " + e.message));
  mine.on("close", () => ended("CeleauSlicer stopped before it answered"));
  mine.stdin.on("error", () => {});
  lines(mine.stdout, (line) => {
    if (again) { again = false; return; }
    process.stdout.write(line + "\\n");
    try { waiting.delete(JSON.parse(line).id); } catch (e) { /* not ours to judge */ }
    rest();
  });
  if (again) mine.stdin.write(first + "\\n");
  return mine;
}

lines(process.stdin, (line) => {
  let message = null;
  try { message = JSON.parse(line); } catch (e) { /* the program says so */ }
  if (message && !Array.isArray(message) && message.id === undefined) return;       // a notification: nothing to do
  if (message && message.id !== undefined) waiting.set(message.id, message.method);
  clearTimeout(timer);
  try {
    if (!child) child = start();
    child.stdin.write(line + "\\n");
  } catch (e) {
    child = null;
    for (const [id, method] of waiting) answer(id, method, "CeleauSlicer could not be started: " + e.message);
    waiting.clear();
  }
  if (message && message.method === "initialize") first = line;
  rest();
});
process.stdin.on("end", () => { leaving = true; if (child) child.stdin.end(); else process.exit(0); });
"""


def manifest() -> dict:
    return {"manifest_version": "0.3", "name": NAME, "display_name": app_info.NAME, "version": EXTENSION, "description": "Print in 3D by describing what the part is for.",
            "long_description": "Prepares, slices and starts 3D prints with the CeleauSlicer installed on this computer. This extension only holds the place where it is installed: make it again if you move it.",
            "author": {"name": "CeleauTech"}, "license": "PolyForm-Noncommercial-1.0.0",
            "server": {"type": "node", "entry_point": "server/index.js", "mcp_config": {"command": "node", "args": ["${__dirname}/server/index.js"]}},
            "tools": [{"name": t["name"], "description": t["title"]} for t in tools.TOOLS], "compatibility": {"platforms": ["win32", "darwin", "linux"]}}


def write_extension(path: Path, icon: Path | None = None) -> Path:
    """.mcpb file: Claude for desktop installs it with a double click."""
    data = manifest()
    if icon is not None and icon.is_file():
        data["icon"] = "icon.png"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(data, indent=2, ensure_ascii=False))
        z.writestr("server/index.js", _LAUNCHER)
        z.writestr("server/command.json", json.dumps(command(), ensure_ascii=False))
        if "icon" in data:
            z.write(icon, "icon.png")
    return path


def write_context(path: Path, status: dict | None = None) -> Path:
    path.write_text(guide.context(guide.personal(status) if status else ""), encoding="utf-8", newline="\n")
    return path
