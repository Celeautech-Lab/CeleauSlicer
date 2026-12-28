"""Printing by talking to an AI: Claude, ChatGPT, Gemini, or any other client of the Model Context Protocol (MCP).

The AI never touches a file, a G-code or a printer by itself: it calls the tools of ``tools.py``, which the open window carries
out (``ui/assistant_bench.py``) with the same checks as the buttons.

- on this computer, the client starts ``CeleauSlicer mcp`` (``bridge.py``), which talks to the open window;
- from the web or a phone, the client comes by HTTPS through a tunnel that the user opened, such as Tailscale, to a server that
  only listens on this computer (``server.py``), after an authorization given with a code shown here (``access.py``);
- without any connection, the AI writes an order that the user pastes (``order.py``).

Off by default. Nothing here opens a port to the network, and no service of ours is involved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import settings

PORT = 17615
LEVELS = ("prepare", "ask", "direct")       # what an AI may do with the printer: nothing, start after a click here, start by itself


@dataclass
class Config:
    on: bool = False
    level: str = "ask"
    port: int = PORT
    address: str = ""                       # https address given by the tunnel, without a path
    folders: list[str] = field(default_factory=list)            # where models may be looked for, besides the folder of the application
    pairs: list[list[str]] = field(default_factory=list)        # [printer profile, connection] already confirmed on this screen


def known_as(client: str) -> str:
    """The name that people know. A program says who it is by itself: nothing is decided from it."""
    low = client.lower()
    for word, name in (("claude", "Claude"), ("local-agent-mode", "Claude"), ("chatgpt", "ChatGPT"), ("openai", "ChatGPT"), ("codex", "Codex"), ("gemini", "Gemini")):
        if word in low:
            return name
    return client


def home_folder() -> Path:
    """Models drawn or received, and G-code saved for an AI."""
    if settings.sys.platform == "win32":
        base = Path(settings.os.environ.get("USERPROFILE") or Path.home())
    else:
        base = Path.home()
    documents = base / "Documents"
    return (documents if documents.is_dir() else base) / "CeleauSlicer"


def load() -> Config:
    raw = settings._read(settings.settings_path()).get("assistant")
    raw = raw if isinstance(raw, dict) else {}
    c = Config()
    c.on = raw.get("on") is True
    c.level = raw["level"] if raw.get("level") in LEVELS else c.level
    c.port = raw["port"] if isinstance(raw.get("port"), int) and 1024 <= raw["port"] <= 65535 else PORT
    c.address = clean_address(raw["address"]) if isinstance(raw.get("address"), str) else ""
    c.folders = [f for f in raw.get("folders") or [] if isinstance(f, str)]
    c.pairs = [p for p in raw.get("pairs") or [] if isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p)]
    return c


def save(c: Config) -> None:
    settings._write({"assistant": {"on": c.on, "level": c.level, "port": c.port, "address": c.address, "folders": c.folders, "pairs": c.pairs}})


def clean_address(text: str) -> str:
    """``https://name[:port]``, or an empty text when it is not one. A pasted path is dropped."""
    from urllib.parse import urlsplit
    text = text.strip()
    if text and "://" not in text:
        text = "https://" + text
    try:
        u = urlsplit(text)
        port = u.port
    except ValueError:
        return ""
    if u.scheme != "https" or not u.hostname or "." not in u.hostname or u.username or not all(c.isalnum() or c in ".-" for c in u.hostname):
        return ""
    return f"https://{u.hostname}" + (f":{port}" if port and port != 443 else "")


def folders(c: Config) -> list[Path]:
    """Every folder where a model may be taken, the one of the application first."""
    out = [home_folder()]
    for f in c.folders:
        p = Path(f).expanduser()
        if p.is_absolute() and p not in out:
            out.append(p)
    return out
