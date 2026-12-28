"""Printing by talking to an AI: protocol, authorizations, local server, orders. Without a window (see test_assistant_ui.py)."""
import base64
import hashlib
import html
import http.client
import io
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlencode, urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import assistant  # noqa: E402
from assistant import access, bridge, clients, drawing, guide, order, protocol, server, tools  # noqa: E402
from slicer import mesh_io  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CLAUDE = "https://claude.ai/api/mcp/auth_callback"


def ok(name, arguments, client):
    return {"content": [{"type": "text", "text": f"{name} {json.dumps(arguments, sort_keys=True)} {client}"}]}


def modern(method, version="2026-07-28", **params):
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": {**params, "_meta": {protocol.META + "protocolVersion": version, protocol.META + "clientInfo": {"name": "Tester"}}}}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self._env = mock.patch.dict(os.environ, {k: str(self.dir) for k in ("XDG_CONFIG_HOME", "APPDATA", "HOME", "USERPROFILE")})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self._tmp.cleanup()


class Protocol(Base):
    def test_clients_of_before_july_2026(self):
        r = protocol.answer({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "x"}}}, ok)
        self.assertEqual((r["id"], r["result"]["protocolVersion"], r["result"]["serverInfo"]["name"]), (0, "2025-06-18", "celeauslicer"))
        self.assertIn("get_guide", r["result"]["instructions"])
        r = protocol.answer({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}}, ok)
        self.assertEqual(r["result"]["protocolVersion"], protocol.LEGACY[0])
        self.assertIsNone(protocol.answer({"jsonrpc": "2.0", "method": "notifications/initialized"}, ok))
        self.assertEqual(protocol.answer({"jsonrpc": "2.0", "id": "a", "method": "ping"}, ok)["result"], {})
        lst = protocol.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, ok)["result"]
        self.assertEqual(set(lst), {"tools"})
        batch = protocol.answer([{"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"jsonrpc": "2.0", "method": "x"}, 3], ok)
        self.assertEqual([("error" in b) for b in batch], [False, True])

    def test_clients_of_july_2026(self):
        r = protocol.answer(modern("server/discover"), ok)["result"]
        self.assertEqual((r["supportedVersions"], r["resultType"], r["cacheScope"]), (["2026-07-28"], "complete", "private"))
        r = protocol.answer(modern("tools/list"), ok)["result"]
        self.assertTrue(r["ttlMs"] > 0 and r["_meta"][protocol.META + "serverInfo"]["name"] == "celeauslicer")
        r = protocol.answer(modern("tools/call", name="get_status", arguments={}), ok)["result"]
        self.assertEqual(r["content"][0]["text"], "get_status {} Tester")
        r = protocol.answer(modern("tools/list", version="2099-01-01"), ok)["error"]
        self.assertEqual((r["code"], r["data"]), (-32022, {"supported": ["2026-07-28"], "requested": "2099-01-01"}))
        self.assertEqual(protocol.answer(modern("initialize"), ok)["error"]["code"], -32601)

    def test_headers_say_the_same_as_the_body(self):
        good = {"MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/call", "Mcp-Name": "get_status"}
        body = json.dumps(modern("tools/call", name="get_status")).encode()
        self.assertEqual(protocol.http(body, good, ok)[0], 200)
        for k, v in (("Mcp-Name", "start_print"), ("Mcp-Method", "ping"), ("MCP-Protocol-Version", "2025-11-25")):
            status, r = protocol.http(body, {**good, k: v}, ok)
            self.assertEqual((status, r["error"]["code"]), (400, -32020))
        self.assertEqual(protocol.http(body, {**good, "Mcp-Name": "=?base64?" + base64.b64encode(b"get_status").decode() + "?="}, ok)[0], 200)
        self.assertEqual(protocol.http(json.dumps(modern("nothing")).encode(), {**good, "Mcp-Method": "nothing"}, ok)[0], 404)
        self.assertEqual(protocol.http(b"{", {}, ok)[0], 400)
        self.assertEqual(protocol.http(b'{"jsonrpc":"2.0","method":"notifications/cancelled"}', {}, ok), (202, None))

    def test_wrong_requests_get_an_answer(self):
        for bad in (None, 3, "x", {}, {"jsonrpc": "2.0", "id": 1}, {"jsonrpc": "2.0", "id": [], "method": "ping"}, [], {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": 3}):
            self.assertIn("error", protocol.answer(bad, ok), bad)
        r = protocol.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_status", "arguments": {"x": 1}}}, ok)["result"]
        self.assertTrue(r["isError"])
        self.assertIn("unknown", r["content"][0]["text"])

        def broken(*_a):
            raise RuntimeError("secret detail")
        r = protocol.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_status"}}, broken)
        self.assertNotIn("secret", json.dumps(r))

    def test_context_is_readable_by_every_road(self):
        def ask(method, **p):
            return protocol.answer({"jsonrpc": "2.0", "id": 1, "method": method, "params": p}, ok)
        uri = ask("resources/list")["result"]["resources"][0]["uri"]
        self.assertEqual(ask("resources/read", uri=uri)["result"]["contents"][0]["text"], guide.context(tools=True))
        self.assertIn("error", ask("resources/read", uri="file:///etc/passwd"))
        self.assertIn("a hook", ask("prompts/get", name="print", arguments={"need": "a hook"})["result"]["messages"][0]["content"]["text"])


class Tools(Base):
    def test_every_client_understands_the_schemas(self):
        def walk(x):
            if isinstance(x, dict):
                self.assertFalse({"$ref", "oneOf", "anyOf", "allOf", "$defs"} & set(x))
                if x.get("type") == "array":
                    self.assertIn("items", x)
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        for t in tools.TOOLS:
            self.assertRegex(t["name"], r"^[a-z_]{3,40}$")
            walk(t["inputSchema"])
            self.assertEqual(t["inputSchema"]["type"], "object")
            self.assertLess(len(t["description"]), 1000)
        risky = {t["name"] for t in tools.TOOLS if t["annotations"]["destructiveHint"]}
        self.assertEqual(risky, {"start_print", "control_print"})
        self.assertFalse(any(t["annotations"]["readOnlyHint"] for t in tools.TOOLS if t["name"] in risky | {"prepare_print", "save_print"}))

    def test_arguments_are_checked(self):
        schema = tools.BY_NAME["prepare_print"]["inputSchema"]
        tools.check(schema, {"parts": [{"model": "a.stl", "use": "strong", "copies": 2, "turn": [0, 0, 90], "settings": {"infill_density": 60}}]})
        for bad, said in (({}, "missing"), ({"parts": []}, "1 to 40"), ({"parts": [{"model": "a", "use": "fast"}]}, "must be one of"), ({"parts": [{"model": "a", "use": "strong", "copies": 0}]}, "between"),
                          ({"parts": [{"model": "a", "use": "strong", "copies": 1.5}]}, "integer"), ({"parts": [{"model": "a", "use": "strong", "copies": True}]}, "integer"),
                          ({"parts": [{"model": "a", "use": "strong", "gcode": "G28"}]}, "unknown"), ({"parts": [{"model": "a", "use": "strong", "turn": [0, 0, float("nan")]}]}, "number"),
                          ({"parts": [{"model": "a" * 900, "use": "strong"}]}, "too long")):
            with self.assertRaisesRegex(ValueError, said):
                tools.check(schema, bad)

    @unittest.skipUnless(mesh_io.step_available(), "STEP library not installed")
    def test_drawing(self):
        def volume(*solids):
            for s in solids:
                tools.check(tools.SOLID, s)
            return drawing.volume(drawing.draw(list(solids)))
        wedge = volume({"shape": "box", "size": [30, 20, 5], "round_edges": 2}, {"shape": "cylinder", "action": "cut", "diameter": 4, "height": 7, "at": [0, 0, -1]})
        self.assertAlmostEqual(wedge, 3000 - (4 - math.pi) * 4 * 5 - math.pi * 4 * 5, 3)
        self.assertAlmostEqual(volume({"shape": "turned", "outline": [[5, 0], [10, 0], [10, 8], [5, 8]]}), math.pi * 75 * 8, 3)
        self.assertAlmostEqual(volume({"shape": "prism", "outline": [[0, 0], [0, 10], [10, 0]], "height": 3}), 150, 6)              # either way round
        self.assertAlmostEqual(volume({"shape": "box", "size": [20, 20, 20]}, {"shape": "cylinder", "action": "cut", "diameter": 6, "height": 30, "at": [-15, 0, 10], "turn": [0, 90, 0]}),
                               8000 - math.pi * 9 * 20, 3)
        for bad in ([{"shape": "box"}], [{"shape": "cylinder", "action": "cut", "diameter": 3, "height": 3}], [{"shape": "prism", "outline": [[0, 0], [10, 10], [10, 0], [0, 10]], "height": 3}],
                    [{"shape": "box", "size": [10, 10, 10], "round_edges": 5}], [{"shape": "box", "size": [9, 9, 9]}, {"shape": "box", "size": [12, 12, 12], "action": "cut", "at": [0, 0, -1]}],
                    [{"shape": "turned", "outline": [[-1, 0], [3, 0], [3, 3]]}]):
            with self.assertRaises(drawing.DrawingError):
                drawing.draw(bad)
        size, low, exact, n = drawing.make([{"shape": "box", "size": [30, 20, 5], "at": [0, 0, 2]}], self.dir / "one.step")
        self.assertEqual((size, low, round(exact), n), ([30.0, 20.0, 5.0], 2.0, 3000, 1))
        with mock.patch.object(drawing, "volume", return_value=9999.0), self.assertRaisesRegex(drawing.DrawingError, "comes out wrong"):
            drawing.make([{"shape": "box", "size": [30, 20, 5]}], self.dir / "bad.step")
        self.assertFalse((self.dir / "bad.step").exists())
        two = drawing.draw([{"shape": "box", "size": [5, 5, 5]}, {"shape": "box", "size": [5, 5, 5], "at": [20, 0, 0]}])
        self.assertEqual(drawing.pieces(two), 2)
        drawing.write(two, self.dir / "two.step")
        self.assertEqual(len(mesh_io.read(self.dir / "two.step")), 2)


class Access(Base):
    def setUp(self):
        super().setUp()
        self.keys = access.Access()
        self.verifier = "v" * 60
        self.challenge = base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b"=").decode()

    def registered(self, uri=CLAUDE, **more):
        return self.keys.register({"client_name": "Claude", "redirect_uris": [uri], **more})

    def code(self, reg, uri=CLAUDE):
        return self.keys.authorize(self.keys.client(reg["client_id"]), uri, self.challenge, "", self.keys.invite())

    def form(self, reg, code, **more):
        return {"grant_type": "authorization_code", "client_id": reg["client_id"], "code": code, "code_verifier": self.verifier, "redirect_uri": CLAUDE, **more}

    def test_nothing_secret_is_written_in_clear(self):
        key = self.keys.make_key("Script")
        t = self.keys.token(self.form(reg := self.registered(), self.code(reg)))
        text = self.keys.path.read_text()
        for secret in (key, t["access_token"], t["refresh_token"]):
            self.assertNotIn(secret, text)
        if sys.platform != "win32":
            self.assertEqual(stat.S_IMODE(self.keys.path.stat().st_mode), 0o600)
        again = access.Access()
        self.assertEqual((again.who(key)["name"], again.who(t["access_token"])["name"], again.local), ("Script", "Claude", self.keys.local))
        self.assertIsNone(again.who("x"))
        self.assertIsNone(again.who(""))

    def test_the_code_of_the_window(self):
        client = self.keys.client(self.registered()["client_id"])

        def attempt(typed):
            return self.keys.authorize(client, CLAUDE, self.challenge, "", typed)
        self.assertIsNone(attempt("0000 0000"))                          # nothing was asked in the window
        code = self.keys.invite()
        wrong = "1111 1111" if code != "1111 1111" else "2222 2222"
        for _ in range(4):
            self.assertIsNone(attempt(wrong))
        self.assertIsNotNone(attempt(code.replace(" ", "")))
        self.assertIsNone(attempt(code))                                 # once
        code = self.keys.invite()
        for _ in range(access.TRIES):
            attempt(wrong)
        self.assertIsNone(attempt(code))                                 # too many mistakes close it
        code = self.keys.invite()
        with mock.patch.object(access.time, "monotonic", return_value=access.time.monotonic() + access.INVITE_S + 1):
            self.assertIsNone(attempt(code))

    def test_an_authorization_is_for_one_client_once(self):
        reg, other = self.registered(), self.registered("https://chatgpt.com/connector/oauth/x")
        for change in ({"code_verifier": "w" * 60}, {"client_id": other["client_id"]}, {"redirect_uri": "https://claude.ai/other"}, {"code": "x"}):
            with self.assertRaises(access.Denied):
                self.keys.token({**self.form(reg, self.code(reg)), **change})
        code = self.code(reg)
        self.keys.token(self.form(reg, code))
        with self.assertRaises(access.Denied):
            self.keys.token(self.form(reg, code))
        self.assertEqual(len(self.keys.entries), 1)

    def test_renewal(self):
        reg = self.registered()
        first = self.keys.token(self.form(reg, self.code(reg)))

        def renew(t, r=reg):
            return self.keys.token({"grant_type": "refresh_token", "client_id": r["client_id"], "refresh_token": t["refresh_token"]})
        a, b = renew(first), renew(first)                                # asked twice at once: both answers are good
        c = renew(b)
        for t in (a, b, c):
            self.assertIsNotNone(self.keys.who(t["access_token"]))
        for old in (first, a):
            with self.assertRaises(access.Denied):
                renew(old)
        with self.assertRaises(access.Denied):
            renew(c, self.registered("https://chatgpt.com/connector/oauth/x"))
        with mock.patch.object(access.time, "time", return_value=access.time.time() + access.ACCESS_S + 1):
            self.assertIsNone(self.keys.who(c["access_token"]))
        self.keys.revoke(self.keys.entries[0]["id"])
        self.assertIsNone(self.keys.who(c["access_token"]))
        with self.assertRaises(access.Denied):
            renew(c)

    def test_registration(self):
        for uri in ("http://example.com/x", "javascript:alert(1)", "https://user" + "@example.com/", "https://example.com/#x", "https://ex ample.com", "file:///x", "https://a.b/\r\nX: y", 'https://a.b/"', 3):
            with self.assertRaises(access.Denied):
                self.registered(uri)
        reg = self.registered("http://127.0.0.1:1234/cb")
        client = self.keys.client(reg["client_id"])
        self.assertTrue(client.allows("http://127.0.0.1:9999/cb"))       # a program picks its port at the last moment
        self.assertFalse(client.allows("http://127.0.0.1:9999/other"))
        self.assertFalse(client.allows("https://evil.example/cb"))
        payload, seal = reg["client_id"].split(".")
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        forged = base64.urlsafe_b64encode(json.dumps({**data, "r": ["https://evil.example/"]}).encode()).rstrip(b"=").decode()
        with self.assertRaises(access.Denied):
            self.keys.client(f"{forged}.{seal}")
        secret = self.registered(token_endpoint_auth_method="client_secret_post")
        with self.assertRaises(access.Denied):
            self.keys.token(self.form(secret, self.code(secret), client_secret="no"))
        self.keys.token(self.form(secret, self.code(secret), client_secret=secret["client_secret"]))


class Local(Base):
    """The server, from outside."""
    ADDRESS = "https://atelier.example.ts.net"

    def setUp(self):
        super().setUp()
        self.keys, self.folder = access.Access(), self.dir / "models"
        self.s = server.Server(0, self.keys, ok, self.ADDRESS, self.folder)
        self.s.start()
        self.addCleanup(self.s.stop)

    def ask(self, method, path, body=None, host=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=10)
        try:
            c.request(method, path, body, {"Host": host or f"127.0.0.1:{self.s.server_port}", **{k.replace("_", "-"): v for k, v in headers.items()}})
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()

    def bearer(self):
        return f"Bearer {self.keys.local}"

    PING = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"})

    def test_only_this_computer_and_only_with_a_key(self):
        self.assertEqual(self.s.server_address[0], "127.0.0.1")
        status, headers, _ = self.ask("POST", "/mcp", self.PING)
        self.assertEqual(status, 401)
        self.assertIn("/.well-known/oauth-protected-resource/mcp", headers["WWW-Authenticate"])
        self.assertEqual(self.ask("POST", "/mcp", self.PING, Authorization="Bearer wrong")[0], 401)
        self.assertEqual(self.ask("POST", "/mcp", self.PING, Authorization=self.bearer())[0], 200)
        self.assertEqual(self.ask("GET", "/mcp", Authorization=self.bearer())[0], 405)
        self.assertEqual(self.ask("DELETE", "/mcp")[0], 405)
        self.assertEqual(self.ask("GET", "/")[0], 404)

    def test_a_page_of_the_web_cannot_come_in_through_the_browser(self):
        self.assertEqual(self.ask("POST", "/mcp", self.PING, host="evil.example", Authorization=self.bearer())[0], 403)
        self.assertEqual(self.ask("POST", "/mcp", self.PING, Origin="https://evil.example", Authorization=self.bearer())[0], 403)
        self.assertEqual(self.ask("POST", "/mcp", self.PING, Origin="https://claude.ai", Authorization=self.bearer())[0], 200)

    def test_the_road_of_the_bridge_is_closed_to_the_tunnel(self):
        order_ = json.dumps({"name": "get_status", "arguments": {}})
        host = urlsplit(self.ADDRESS).netloc
        self.assertEqual(self.ask("POST", "/run", order_, Authorization=self.bearer())[0], 200)
        self.assertEqual(self.ask("POST", "/run", order_, host=host, Authorization=self.bearer())[0], 401)
        self.assertEqual(self.ask("POST", "/run", order_, Authorization=self.bearer(), X_Forwarded_For="203.0.113.9")[0], 401)
        key = self.keys.make_key("k")
        self.assertEqual(self.ask("POST", "/run", order_, Authorization=f"Bearer {key}")[0], 401)
        self.assertEqual(self.ask("POST", "/mcp", self.PING, host=host, Authorization=f"Bearer {key}")[0], 200)

    def test_too_large_or_without_a_size(self):
        self.assertEqual(self.ask("POST", "/mcp", b"x", Content_Length=str(server.BIGGEST + 1), Authorization=self.bearer())[0], 413)       # refused before it is read
        self.assertEqual(self.ask("POST", "/token", b"x", Content_Length=str(server.BIGGEST_FORM + 1))[0], 413)
        self.assertEqual(self.ask("POST", "/register", b"[1]")[0], 400)
        self.assertEqual(self.ask("POST", "/register", b"\xff")[0], 400)

    def test_the_whole_authorization_through_the_tunnel(self):
        host = urlsplit(self.ADDRESS).netloc
        meta = json.loads(self.ask("GET", "/.well-known/oauth-protected-resource/mcp", host=host)[2])
        self.assertEqual((meta["resource"], meta["authorization_servers"]), (f"{self.ADDRESS}/mcp", [self.ADDRESS]))
        auth = json.loads(self.ask("GET", "/.well-known/oauth-authorization-server", host=host)[2])
        self.assertEqual((auth["issuer"], auth["token_endpoint"], auth["code_challenge_methods_supported"]), (self.ADDRESS, f"{self.ADDRESS}/token", ["S256"]))
        reg = json.loads(self.ask("POST", "/register", json.dumps({"client_name": "<script>alert(1)</script>", "redirect_uris": ["https://ai.example/cb"]}), host=host)[2])
        verifier = "a" * 50
        q = {"client_id": reg["client_id"], "redirect_uri": "https://ai.example/cb", "response_type": "code", "state": 'x"><b>', "code_challenge_method": "S256", "resource": f"{self.ADDRESS}/mcp",
             "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()}
        status, headers, page = self.ask("GET", "/authorize?" + urlencode(q), host=host)
        page = page.decode()
        self.assertEqual((status, headers["X-Frame-Options"]), (200, "DENY"))
        self.assertNotIn("<script>alert", page)
        self.assertIn("ai.example", page)
        self.assertIn("is not one of Claude", page)                      # the user is warned about an unknown address
        form = {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', page)}
        self.assertEqual(form["state"], q["state"])
        self.assertIn(b"No code is waiting", self.ask("POST", "/authorize", urlencode({**form, "typed": "12345678"}), host=host)[2])
        code = self.keys.invite()
        status, headers, _ = self.ask("POST", "/authorize", urlencode({**form, "typed": code}), host=host)
        back = parse_qs(urlsplit(headers["Location"]).query)
        self.assertEqual((status, back["state"], back["iss"]), (303, [q["state"]], [self.ADDRESS]))
        t = json.loads(self.ask("POST", "/token", urlencode({"grant_type": "authorization_code", "client_id": reg["client_id"], "code": back["code"][0], "code_verifier": verifier,
                                                             "redirect_uri": q["redirect_uri"]}), host=host)[2])
        self.assertEqual(self.ask("POST", "/mcp", self.PING, host=host, Authorization=f"Bearer {t['access_token']}")[0], 200)
        self.assertEqual(self.ask("POST", "/revoke", urlencode({"token": t["refresh_token"]}), host=host)[0], 200)
        self.assertEqual(self.ask("POST", "/mcp", self.PING, host=host, Authorization=f"Bearer {t['access_token']}")[0], 401)

    def test_the_browser_is_never_sent_to_an_unproven_address(self):
        reg = json.loads(self.ask("POST", "/register", json.dumps({"redirect_uris": [CLAUDE]}))[2])
        q = {"client_id": reg["client_id"], "redirect_uri": "https://evil.example/", "response_type": "code", "code_challenge": "c" * 43, "code_challenge_method": "S256"}
        for change in ({}, {"client_id": "x.y"}, {"client_id": ""}):
            status, headers, _ = self.ask("GET", "/authorize?" + urlencode({**q, **change}))
            self.assertEqual((status, headers.get("Location")), (400, None))
        for change, said in (({"code_challenge_method": "plain"}, "invalid_request"), ({"resource": "https://other.example/mcp"}, "invalid_target"), ({"response_type": "token"}, "unsupported_response_type")):
            status, headers, _ = self.ask("GET", "/authorize?" + urlencode({**q, "redirect_uri": CLAUDE, **change}))
            self.assertEqual((status, said in headers["Location"], headers["Location"].startswith(CLAUDE)), (302, True, True))

    def test_a_model_from_a_phone(self):
        link = self.s.ticket()
        self.assertTrue(link.startswith(f"{self.ADDRESS}/upload/"))
        path, host = urlsplit(link).path, urlsplit(self.ADDRESS).netloc
        self.assertEqual(self.ask("GET", path, host=host)[0], 200)
        self.assertEqual(self.ask("GET", "/upload/other", host=host)[0], 404)
        self.assertEqual(self.ask("PUT", path, b"x", host=host, X_Name="a.exe")[0], 400)
        self.assertEqual(self.ask("PUT", "/upload/other", b"x", host=host, X_Name="a.stl")[0], 404)
        self.assertEqual(self.ask("PUT", path, b"solid", host=host, X_Name="..%2F..%2Fpi%C3%A8ce.STL")[0], 200)
        self.assertEqual([p.name for p in self.folder.iterdir()], ["pièce.stl"])
        self.assertEqual(self.ask("PUT", path, b"x", host=host, X_Name="b.stl")[0], 404)          # once
        for name in ("../x.stl", "/etc/x.stl", "C:\\x.stl", "a\0b.stl"):
            self.assertEqual(Path(server.safe_name(name)).name, server.safe_name(name))
        self.assertEqual([server.safe_name(n) for n in ("x", ".stl", "a.exe", "")], [""] * 4)
        self.assertEqual(server.free_path(self.folder / "pièce.stl").name, "pièce (2).stl")


class Bridge(Base):
    def talk(self, *messages):
        out = io.BytesIO()
        bridge.serve(io.BytesIO(b"".join((m if isinstance(m, bytes) else json.dumps(m).encode()) + b"\n" for m in messages)), out)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def test_messages(self):
        r = self.talk({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}, {"jsonrpc": "2.0", "method": "notifications/initialized"}, b"", b"{oops",
                      modern("tools/list"))
        self.assertEqual([x.get("id") for x in r], [1, None, 1])
        self.assertEqual(r[1]["error"]["code"], -32700)

    def extension(self, command):
        """The extension as Claude runs it: (say, hear)."""
        import queue
        node, folder = shutil.which("node"), self.dir / "extension"
        if node is None:
            self.skipTest("node is not installed")
        with zipfile.ZipFile(clients.write_extension(self.dir / "x.mcpb")) as z:
            z.extractall(folder)
        (folder / "server" / "command.json").write_text(json.dumps(command), encoding="utf-8")
        p = subprocess.Popen([node, str(folder / "server" / "index.js")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, "CELEAUSLICER_IDLE_MS": "300"})
        heard = queue.Queue()
        threading.Thread(target=lambda: [heard.put(json.loads(line)) for line in p.stdout], daemon=True).start()

        def leave():
            if p.poll() is None:
                p.kill()
            p.wait()
            p.stdin.close()
            p.stdout.close()
        self.addCleanup(leave)

        def say(message):
            p.stdin.write(json.dumps(message).encode() + b"\n")
            p.stdin.flush()
        return p, say, lambda: heard.get(timeout=30), heard

    def test_the_extension_lets_the_program_go(self):
        """Windows cannot delete a program that runs: it runs for the time of a request only."""
        log = self.dir / "log.txt"
        program = self.dir / "program.py"
        program.write_text(f"import sys\nsys.path.insert(0, {str(ROOT / 'src')!r})\nnote = lambda t: open({str(log)!r}, 'a').write(t + '\\n')\nnote('start')\n"
                           "from assistant import bridge\nbridge.serve()\nnote('end')\n", encoding="utf-8")

        def runs(wanted):
            end = time.time() + 20
            while (now := log.read_text().split() if log.exists() else []) != wanted and time.time() < end:
                time.sleep(0.05)
            self.assertEqual(now, wanted)
        p, say, hear, heard = self.extension([sys.executable, str(program)])
        say({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "clientInfo": {"name": "claude-ai"}}})
        self.assertEqual(hear()["result"]["protocolVersion"], "2025-11-25")
        say({"jsonrpc": "2.0", "method": "notifications/initialized"})
        say({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(len(hear()["result"]["tools"]), len(tools.TOOLS))
        runs(["start", "end"])                                              # nothing runs any more, and the extension is still there
        self.assertIsNone(p.poll())
        say({"jsonrpc": "2.0", "method": "notifications/cancelled"})
        time.sleep(0.5)
        runs(["start", "end"])                                              # a notification does not wake it
        keys = access.Access()
        s = server.Server(0, keys, ok)
        s.start()
        self.addCleanup(s.stop)
        assistant.save(assistant.Config(on=True, port=s.server_port))
        say({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "get_status", "arguments": {}}})
        r = hear()
        self.assertEqual((r["id"], r["result"]["content"][0]["text"]), (2, "get_status {} claude-ai"))     # who asks is still known
        runs(["start", "end"] * 2)
        self.assertTrue(heard.empty())                                      # the second greeting is not repeated
        p.stdin.close()
        self.assertEqual(p.wait(20), 0)

    def test_the_extension_says_when_the_program_is_gone(self):
        _p, say, hear, _heard = self.extension([str(self.dir / "CeleauSlicer.exe"), "mcp"])
        say({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_status", "arguments": {}}})
        r = hear()
        self.assertTrue(r["result"]["isError"])
        self.assertIn("not where it was", r["result"]["content"][0]["text"])
        say({"jsonrpc": "2.0", "id": 4, "method": "tools/list"})
        self.assertIn("not where it was", hear()["error"]["message"])

    def test_off_closed_and_open(self):
        call = {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_status", "arguments": {}}}
        with mock.patch.object(bridge.Bridge, "_open") as opened:
            self.assertIn("turn it on", self.talk(call)[0]["result"]["content"][0]["text"])
            opened.assert_not_called()                                   # nothing is opened while it is off
            keys = access.Access()
            s = server.Server(0, keys, ok)
            port = s.server_port
            s.server_close()
            assistant.save(assistant.Config(on=True, port=port))
            with mock.patch.object(bridge, "WAIT_OPEN_S", 0.2):
                self.assertIn("not open", self.talk(call)[0]["result"]["content"][0]["text"])
            opened.assert_called_once()

            def later():
                s = self.server = server.Server(port, keys, ok)
                s.start()
            opened.side_effect = lambda: threading.Timer(0.5, later).start()
            r = self.talk({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"clientInfo": {"name": "claude-ai"}}}, call)
            self.assertEqual(r[1]["result"]["content"][0]["text"], "get_status {} claude-ai")
            self.server.stop()


class Texts(Base):
    def test_order_in_a_whole_answer(self):
        text = f"Voici la commande :\n```json\n{guide._EXAMPLE}\n```\nPensez à vider le plateau."
        got = order.read(text)
        self.assertEqual((len(got["parts"]), got["filament"]), (2, "Generic PETG"))
        curly = text.replace('"', "\u201c", 1)
        curly = re.sub('"', "\u201d", curly).replace(" ", "\u00a0", 5)
        self.assertEqual(order.read(curly), got)
        for bad, said in (("hello", "no order"), ('{"celeau_order": 1, "parts": [', "cannot be read"), ('{"celeau_order": 1, "parts": [{"use": "strong"}]}', "either"),
                          ('{"celeau_order": 1, "parts": [{"use": "strong", "model": "a.stl", "gcode": "M112"}]}', "unknown"), ('{"celeau_order": 2, "parts": [{"use": "strong", "model": "a"}]}', "must be one of")):
            with self.assertRaisesRegex(order.OrderError, said):
                order.read(bad)
        self.assertFalse(order.looks_like("x" * 10))
        self.assertFalse(order.looks_like(order.MARK + "x" * order.BIGGEST))

    def test_context_file(self):
        text = guide.context()
        for name in (*tools.USE_LIST, "prepare_print", "start_print", "celeau_order"):
            self.assertIn(name, text)
        self.assertNotRegex(text, r"\{(app|uses|example|shapes|settings)\}")
        for name in re.findall(r"`([a-z]+_[a-z_]+)`", text):              # every name written in the guide exists
            known = {t["name"] for t in tools.TOOLS} | {"celeau_order", "waiting_for_user", "needs_no_support_if_turned", "round_edges", *tools.PART["properties"], "top_diameter"}
            self.assertIn(name, known)
        self.assertEqual((ROOT / "docs" / "CeleauSlicer-context.md").read_text(encoding="utf-8"), text, "run: python tools/context.py")
        mine = guide.personal({"printer": {"profile": "Bench", "bed_mm": [220, 220, 250], "nozzle_mm": 0.4}, "filaments": [{"name": "My PETG", "material": "PETG"}]})
        self.assertIn("My PETG (PETG)", guide.context(mine))

    def test_what_is_given_to_each_client(self):
        path = clients.write_extension(self.dir / "x.mcpb", ROOT / "assets" / "icon" / "app_icon.png")
        with zipfile.ZipFile(path) as z:
            manifest = json.loads(z.read("manifest.json"))
            self.assertIn(manifest["server"]["entry_point"], z.namelist())
            self.assertEqual(json.loads(z.read("server/command.json"))[-1], "mcp")
        self.assertEqual({t["name"] for t in manifest["tools"]}, {t["name"] for t in tools.TOOLS})
        self.assertEqual(json.loads(clients.json_entry())["mcpServers"]["celeauslicer"]["args"][-1], "mcp")
        import tomllib
        self.assertEqual(tomllib.loads(clients.toml_entry())["mcp_servers"]["celeauslicer"]["args"][-1], "mcp")

    def test_address(self):
        for text, wanted in (("https://pc.net.ts.net", "https://pc.net.ts.net"), ("pc.net.ts.net/mcp", "https://pc.net.ts.net"), ("https://PC.net.ts.net:8443/", "https://pc.net.ts.net:8443"),
                             ("https://pc.net.ts.net:443", "https://pc.net.ts.net"), ("http://pc.net.ts.net", ""), ("https://pc", ""), ("https://a" + "@b.c", ""), ("https://a.b\" x", ""), ("", ""), ("https://a.b:x", "")):
            self.assertEqual(assistant.clean_address(text), wanted, text)
        assistant.save(assistant.Config(on=True, level="direct", address="https://a.b.c", folders=["/x"], pairs=[["a", "b"]]))
        self.assertEqual(assistant.load(), assistant.Config(True, "direct", assistant.PORT, "https://a.b.c", ["/x"], [["a", "b"]]))
        import settings
        settings._write({"assistant": {"on": "yes", "level": "god", "port": 80, "address": "x", "folders": [3], "pairs": [[1, 2]]}})
        self.assertEqual(assistant.load(), assistant.Config())


if __name__ == "__main__":
    unittest.main()
