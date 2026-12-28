"""Model Context Protocol, whatever carries it (https://modelcontextprotocol.io, revision 2026-07-28).

Written from the specification. Two generations of clients are answered: those of 2026-07-28, where every request is on its own
and says its version, and the earlier ones, which start with ``initialize``. No session is kept in either case.
"""

from __future__ import annotations

import json

import app_info
from assistant import guide, tools

MODERN = ("2026-07-28",)
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
META = "io.modelcontextprotocol/"
PARSE, INVALID, NO_METHOD, BAD_PARAMS, INTERNAL, HEADER, VERSION = -32700, -32600, -32601, -32602, -32603, -32020, -32022
SERVER = {"name": "celeauslicer", "title": app_info.NAME, "version": app_info.VERSION}
CAPABILITIES = {"tools": {}, "resources": {}, "prompts": {}}
KEEP_MS = 60_000                                    # how long a client may keep a list


class Refused(Exception):
    """Answered as a JSON-RPC error."""

    def __init__(self, code: int, message: str, data=None):
        super().__init__(message)
        self.code, self.data = code, data


def error(ident, code: int, message: str, data=None) -> dict:
    e = {"code": code, "message": message}
    if data is not None:
        e["data"] = data
    return {"jsonrpc": "2.0", "id": ident, "error": e}


def is_modern(message) -> bool:
    return isinstance(message, dict) and META + "protocolVersion" in _meta(message)


def _meta(message: dict) -> dict:
    params = message.get("params")
    meta = params.get("_meta") if isinstance(params, dict) else None
    return meta if isinstance(meta, dict) else {}


def answer(message, call) -> dict | list | None:
    """Reply to one message (or to a batch, of the 2025-03-26 revision); None for a notification.

    ``call(name, arguments, client)`` carries out a tool and returns its result: ``{"content": [...], ...}``."""
    if isinstance(message, list):
        if not message or len(message) > 20:
            return error(None, INVALID, "Invalid Request")
        return [r for m in message if (r := answer(m, call)) is not None] or None
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        if isinstance(message, dict) and ("result" in message or "error" in message):
            return None                             # answer to a question that was never asked
        return error(message.get("id") if isinstance(message, dict) else None, INVALID, "Invalid Request")
    if "id" not in message:
        return None
    ident = message["id"]
    if not isinstance(ident, (str, int)) or isinstance(ident, bool):
        return error(None, INVALID, "Invalid Request")
    params = message.get("params", {})
    if not isinstance(params, dict):
        return error(ident, BAD_PARAMS, "params must be an object")
    modern = is_modern(message)
    try:
        if modern and (asked := _meta(message)[META + "protocolVersion"]) not in MODERN:
            raise Refused(VERSION, "Unsupported protocol version", {"supported": list(MODERN), "requested": asked})
        result = _run(message["method"], params, call, modern)
    except Refused as exc:
        return error(ident, exc.code, str(exc), exc.data)
    except Exception as exc:                        # noqa: BLE001 - a client must get an answer
        return error(ident, INTERNAL, f"Internal error: {type(exc).__name__}")
    if modern:
        result = {"resultType": "complete", **result, "_meta": {META + "serverInfo": SERVER}}
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def _kept(modern: bool) -> dict:
    return {"ttlMs": KEEP_MS, "cacheScope": "private"} if modern else {}


def _run(method: str, params: dict, call, modern: bool) -> dict:
    if method == "server/discover":
        return {"supportedVersions": list(MODERN), "capabilities": CAPABILITIES, "instructions": guide.SHORT, "ttlMs": KEEP_MS, "cacheScope": "private"}
    if method == "initialize" and not modern:
        asked = params.get("protocolVersion")
        return {"protocolVersion": asked if asked in LEGACY else LEGACY[0], "capabilities": CAPABILITIES, "serverInfo": SERVER, "instructions": guide.SHORT}
    if method == "ping" and not modern:
        return {}
    if method == "tools/list":
        return {"tools": tools.listing(), **_kept(modern)}
    if method == "tools/call":
        name, arguments = params.get("name"), params.get("arguments", {})
        tool = tools.BY_NAME.get(name) if isinstance(name, str) else None
        if tool is None:
            raise Refused(BAD_PARAMS, f"Unknown tool: {str(name)[:80]}")
        try:
            tools.check(tool["inputSchema"], {} if arguments is None else arguments)
        except ValueError as exc:                   # the model reads it and corrects itself
            return tools.failure(f"Wrong arguments: {exc}")
        client = _meta({"params": params}).get(META + "clientInfo")
        return call(name, arguments or {}, str(client.get("name", ""))[:60] if isinstance(client, dict) else "")
    if method == "resources/list":
        return {"resources": [{"uri": guide.URI, "name": "context", "title": "How to print with CeleauSlicer", "mimeType": "text/markdown",
                               "description": "What to ask the user, how to choose, and what never to do. Read it before the first print."}], **_kept(modern)}
    if method == "resources/templates/list":
        return {"resourceTemplates": [], **_kept(modern)}
    if method == "resources/read":
        if params.get("uri") != guide.URI:
            raise Refused(BAD_PARAMS, "Resource not found", {"uri": str(params.get("uri"))[:200]})
        return {"contents": [{"uri": guide.URI, "mimeType": "text/markdown", "text": guide.context(tools=True)}], **_kept(modern)}
    if method == "prompts/list":
        return {"prompts": [{"name": "print", "title": "Print something", "description": "Goes from a need to a print, one question at a time.",
                             "arguments": [{"name": "need", "description": "What you want to print, and what it is for", "required": False}]}], **_kept(modern)}
    if method == "prompts/get":
        if params.get("name") != "print":
            raise Refused(BAD_PARAMS, "Unknown prompt")
        given = params.get("arguments")
        need = str(given.get("need") or "").strip()[:2000] if isinstance(given, dict) else ""
        text = f"{guide.context(tools=True)}\n\n---\n\nHelp me print something with CeleauSlicer." + (f" What I need: {need}" if need else " Ask me what it is for.")
        return {"messages": [{"role": "user", "content": {"type": "text", "text": text}}]}
    raise Refused(NO_METHOD, f"Method not found: {method[:80]}")


def check_headers(message, headers) -> None:
    """The headers of a 2026-07-28 request say the same thing as its body."""
    if not is_modern(message):
        return
    params = message.get("params") or {}
    wanted = {"MCP-Protocol-Version": _meta(message)[META + "protocolVersion"], "Mcp-Method": message.get("method")}
    if message.get("method") in ("tools/call", "prompts/get"):
        wanted["Mcp-Name"] = params.get("name")
    elif message.get("method") == "resources/read":
        wanted["Mcp-Name"] = params.get("uri")
    for name, value in wanted.items():
        got = _plain(headers.get(name))
        if got != value:
            raise Refused(HEADER, f"{name} is missing or does not match the request")


def _plain(text: str | None) -> str | None:
    if text and text.startswith("=?base64?") and text.endswith("?="):
        import base64
        try:
            return base64.b64decode(text[9:-2], validate=True).decode("utf-8")
        except ValueError:
            return None
    return text


STATUS = {PARSE: 400, INVALID: 400, HEADER: 400, VERSION: 400, NO_METHOD: 404}


def http(body: bytes, headers, call) -> tuple[int, dict | list | None]:
    """(status, JSON to send) for one POST of the Streamable HTTP transport."""
    try:
        message = json.loads(body)
    except (ValueError, RecursionError):
        return 400, error(None, PARSE, "Parse error")
    try:
        check_headers(message, headers)
    except Refused as exc:
        return 400, error(message.get("id"), exc.code, str(exc))
    reply = answer(message, call)
    if reply is None:
        return 202, None
    if is_modern(message) and "error" in reply:
        return STATUS.get(reply["error"]["code"], 200), reply
    return 200, reply
