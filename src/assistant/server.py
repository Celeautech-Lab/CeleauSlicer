"""HTTP server of the assistant: only on this computer (127.0.0.1). A tunnel opened by the user brings the outside in.

    /mcp                          Model Context Protocol, for authorized clients
    /run                          tools for our own bridge, with the key of this computer
    /.well-known/…, /register, /authorize, /token, /revoke        authorization of the AI services
    /upload/TICKET                page where the user drops a model from a phone
"""

from __future__ import annotations

import html
import json
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

import app_info
from assistant import access, protocol
from slicer.mesh_io import EXTENSIONS

BIGGEST, BIGGEST_FORM, BIGGEST_MODEL = 4_000_000, 20_000, 300_000_000
AT_ONCE = 24
TICKET_S = 1800


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"    # opened again just after it was closed; on Windows this would share the port with another program

    def __init__(self, port: int, keys: access.Access, call, address: str = "", folder: Path | None = None, french: bool = False):
        """``call(name, arguments, client)`` carries out a tool."""
        self.keys, self.call, self.address, self.folder, self.french = keys, call, address, folder, french
        self.tickets: dict[str, float] = {}
        self.room = threading.BoundedSemaphore(AT_ONCE)
        self.received = lambda name: None
        super().__init__(("127.0.0.1", port), Handler)

    def start(self) -> None:
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True, name="assistant").start()

    def stop(self) -> None:
        self.shutdown()
        self.server_close()

    def ticket(self) -> str:
        """Address of a page that takes one model, for half an hour."""
        now = time.time()
        self.tickets = {k: v for k, v in self.tickets.items() if v > now}
        t = secrets.token_urlsafe(24)
        self.tickets[t] = now + TICKET_S
        return f"{self.address or f'http://127.0.0.1:{self.server_port}'}/upload/{t}"

    def process_request(self, request, client_address):
        if not self.room.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.room.release()

    def handle_error(self, request, client_address):
        pass                                        # a client that goes away is not our problem


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = app_info.NAME, ""
    timeout = 65

    def log_message(self, *_a):                     # nothing is written: addresses and codes would end in a file
        pass

    # ------------------------------------------------------------ checks
    @property
    def base(self) -> str:
        """The address the client used: ours, or the one of the tunnel."""
        host = self.headers.get("Host", "").lower()
        a = self.server.address
        return a if a and host == urlsplit(a).netloc.lower() else f"http://{host}"

    def _welcome(self) -> bool:
        """Known names only: a page of the web must not reach this server through the browser of the user (DNS rebinding)."""
        port, a = self.server.server_port, self.server.address
        host = self.headers.get("Host", "").lower()
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}") and not (a and host == urlsplit(a).netloc.lower()):
            self._end(403, "text/plain", b"Unknown address")
            return False
        origin = self.headers.get("Origin")
        if origin and origin.lower() not in (self.base, f"http://127.0.0.1:{port}", f"http://localhost:{port}") and (urlsplit(origin).hostname or "") not in access.KNOWN:
            self._end(403, "text/plain", b"Not from this page")
            return False
        return True

    def _body(self, most: int) -> bytes | None:
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            n = -1
        if not 0 <= n <= most:
            self.close_connection = True
            self._end(413 if n > most else 411, "text/plain", b"")
            return None
        return self.rfile.read(n)

    def _token(self) -> str:
        kind, _, token = self.headers.get("Authorization", "").partition(" ")
        return token.strip() if kind.lower() == "bearer" else ""

    # ------------------------------------------------------------ answers
    def _end(self, status: int, kind: str, data: bytes, **headers) -> None:
        self.send_response(status)
        if data or status not in (202, 204, 302, 303):
            self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, status: int, data, **headers) -> None:
        self._end(status, "application/json", json.dumps(data, ensure_ascii=False).encode(), **headers)

    def _page(self, status: int, title: str, body: str, form: str = "") -> None:
        page = PAGE.replace("{title}", html.escape(title)).replace("{body}", body).replace("{lang}", "fr" if self.server.french else "en")
        self._end(status, "text/html; charset=utf-8", page.encode(), X_Frame_Options="DENY", Referrer_Policy="same-origin",
                  Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; "
                                          f"frame-ancestors 'none'; base-uri 'none'; form-action 'self' {form}".strip())

    def _say(self, en: str, fr: str) -> str:
        return fr if self.server.french else en

    # ------------------------------------------------------------ roads
    def do_GET(self):  # noqa: N802
        if not self._welcome():
            return
        path = urlsplit(self.path).path.rstrip("/")
        if path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
            self._json(200, {"resource": f"{self.base}/mcp", "authorization_servers": [self.base], "bearer_methods_supported": ["header"], "scopes_supported": ["print"],
                             "resource_name": app_info.NAME})
        elif path in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-authorization-server/mcp", "/.well-known/openid-configuration",
                      "/.well-known/openid-configuration/mcp", "/mcp/.well-known/openid-configuration"):
            b = self.base
            self._json(200, {"issuer": b, "authorization_endpoint": f"{b}/authorize", "token_endpoint": f"{b}/token", "registration_endpoint": f"{b}/register",
                             "revocation_endpoint": f"{b}/revoke", "scopes_supported": ["print"], "response_types_supported": ["code"],
                             "grant_types_supported": ["authorization_code", "refresh_token"], "code_challenge_methods_supported": ["S256"],
                             "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
                             "authorization_response_iss_parameter_supported": True})
        elif path == "/authorize":
            self._authorize(dict(parse_qsl(urlsplit(self.path).query)))
        elif path.startswith("/upload/"):
            self._upload_page(path.rsplit("/", 1)[1])
        elif path == "/mcp":
            if self._allowed() is not None:
                self._end(405, "text/plain", b"", Allow="POST")          # no stream is offered
        else:
            self._end(404, "text/plain", b"Not found")

    do_HEAD = do_GET

    def do_DELETE(self):  # noqa: N802
        if self._welcome():
            self._end(405, "text/plain", b"", Allow="POST")

    def do_POST(self):  # noqa: N802
        if not self._welcome():
            self.close_connection = True
            return
        path = urlsplit(self.path).path.rstrip("/")
        if path == "/mcp":
            who = self._allowed()
            if who is None:
                return
            body = self._body(BIGGEST)
            if body is None:
                return
            status, reply = protocol.http(body, self.headers, lambda name, args, client: self.server.call(name, args, who["name"] or client))
            if reply is None:
                self._end(status, "", b"")
            else:
                self._json(status, reply)
        elif path == "/run":
            outside = not self.base.startswith("http://") or any(h in self.headers for h in ("X-Forwarded-For", "X-Forwarded-Host", "Forwarded"))
            if outside or not self.server.keys.is_local(self._token()):
                self._end(401, "text/plain", b"")
                self.close_connection = True
                return
            body = self._body(BIGGEST)
            if body is not None:
                order = json.loads(body)
                self._json(200, self.server.call(order["name"], order["arguments"], order.get("client", "")))
        elif path == "/register":
            self._oauth(lambda: (201, self.server.keys.register(json.loads(self._read or b"{}"))))
        elif path == "/token":
            self._oauth(lambda: (200, self.server.keys.token(self._form())))
        elif path == "/revoke":
            self._oauth(lambda: (200, self.server.keys.drop(self._form().get("token", "")) or {}))
        elif path == "/authorize":
            body = self._body(BIGGEST_FORM)
            if body is not None:
                self._authorize(dict(parse_qsl(body.decode("utf-8", "replace"))), True)
        else:
            self.close_connection = True
            self._end(404, "text/plain", b"Not found")

    def _allowed(self) -> dict | None:
        """The client, or None once 401 is answered with where to ask for an authorization."""
        token = self._token()
        who = {"name": "This computer"} if token and self.server.keys.is_local(token) else self.server.keys.who(token) if token else None
        if who is None:
            self.close_connection = True
            self._json(401, {"error": "invalid_token" if token else "unauthorized"},
                       WWW_Authenticate=('Bearer error="invalid_token", ' if token else "Bearer ") + f'resource_metadata="{self.base}/.well-known/oauth-protected-resource/mcp", scope="print"')
        return who

    # ------------------------------------------------------------ authorization
    def _oauth(self, work) -> None:
        self._read = self._body(BIGGEST_FORM)
        if self._read is None:
            return
        try:
            status, data = work()
            self._json(status, data)
        except access.Denied as exc:
            self._json(401 if exc.code == "invalid_client" else 400, {"error": exc.code, "error_description": str(exc)})
        except (ValueError, KeyError, TypeError, AttributeError):
            self._json(400, {"error": "invalid_request"})

    def _form(self) -> dict:
        form = dict(parse_qsl(self._read.decode("utf-8", "replace")))
        kind, _, given = self.headers.get("Authorization", "").partition(" ")
        if kind.lower() == "basic":
            import base64
            user, _, secret = base64.b64decode(given).decode().partition(":")
            form |= {"client_id": unquote(user), "client_secret": unquote(secret)}
        return form

    def _authorize(self, q: dict, typed: bool = False) -> None:
        say, keys = self._say, self.server.keys
        try:
            client = keys.client(q.get("client_id", ""))
            redirect = q.get("redirect_uri") or (client.redirects[0] if len(client.redirects) == 1 else "")
            if not client.allows(redirect) or not access.good_redirect(redirect):
                raise access.Denied("invalid_request")
        except access.Denied:                       # never send the browser to an address that is not proven
            self._page(400, say("Unknown request", "Demande inconnue"), "<p>" + say(
                "This request does not come from an AI that is registered here. Remove the connection in the AI and add it again.",
                "Cette demande ne vient pas d'une IA enregistrée ici. Supprimez la connexion dans l'IA et ajoutez-la à nouveau.") + "</p>")
            return
        where = urlsplit(redirect)

        def back(**values) -> None:
            values |= {"iss": self.base} | ({"state": q["state"]} if "state" in q else {})
            self._end(303 if self.command == "POST" else 302, "", b"", Location=redirect + ("&" if where.query else "?") + urlencode(values))
        resource = q.get("resource", "")
        if q.get("response_type", "code") != "code":
            back(error="unsupported_response_type")
            return
        if q.get("code_challenge_method") != "S256" or not 43 <= len(q.get("code_challenge", "")) <= 128:
            back(error="invalid_request", error_description="PKCE with S256 is needed")
            return
        if resource and resource.rstrip("/").lower() not in (self.base, f"{self.base}/mcp"):
            back(error="invalid_target")
            return
        if typed and q.get("no"):
            back(error="access_denied")
            return
        wrong = False
        if typed:
            code = keys.authorize(client, redirect, q["code_challenge"], resource, q.get("typed", ""))
            if code is not None:
                back(code=code)
                return
            wrong = True
        host = where.hostname or ""
        known = access.KNOWN.get(host)
        name = html.escape(known or client.name or host)
        hidden = "".join(f'<input type="hidden" name="{k}" value="{html.escape(q[k])}">' for k in
                         ("client_id", "redirect_uri", "state", "code_challenge", "code_challenge_method", "resource", "response_type", "scope") if k in q)
        parts = [f"<p><b>{name}</b> " + say("asks to use CeleauSlicer on this computer: read the models of the chosen folders, prepare prints, and follow or start them as you allowed in the settings.",
                                             "demande à utiliser CeleauSlicer sur cet ordinateur : lire les modèles des dossiers choisis, préparer des impressions, et les suivre ou les lancer selon ce que vous avez permis dans les réglages.") + "</p>",
                 "<p>" + say("The answer goes to", "La réponse part vers") + f" <b>{html.escape(host)}</b></p>"]
        if not known and host not in access.LOOPBACK:
            parts.append('<p class="bad">' + say("This address is not one of Claude, ChatGPT or Gemini. Go on only if you know it.",
                                                 "Cette adresse n'est pas celle de Claude, de ChatGPT ou de Gemini. Ne continuez que si vous la connaissez.") + "</p>")
        if wrong:
            parts.append('<p class="bad">' + (say("Wrong code. Read it again on the computer.", "Code faux. Relisez-le sur l'ordinateur.") if keys.inviting() else
                                              say("No code is waiting. Ask for a new one on the computer.", "Aucun code n'est en attente. Demandez-en un nouveau sur l'ordinateur.")) + "</p>")
        parts.append("<p>" + say("In CeleauSlicer: Settings, “Print by talking to an AI”, “Show a code”. Type it here:",
                                 "Dans CeleauSlicer : Réglages, « Imprimer en discutant avec une IA », « Afficher un code ». Tapez-le ici :") + "</p>")
        parts.append(f'<form method="post" action="/authorize">{hidden}<input name="typed" inputmode="numeric" autocomplete="off" maxlength="12" autofocus placeholder="0000 0000">'
                     f'<div><button>{say("Allow", "Autoriser")}</button><button name="no" value="1" class="plain">{say("Refuse", "Refuser")}</button></div></form>')      # the first one is for the Enter key
        self._page(200, say("Allow an AI", "Autoriser une IA"), "".join(parts), f"{where.scheme}://{where.netloc}")

    # ------------------------------------------------------------ a model from a phone
    def _upload_page(self, ticket: str) -> None:
        say = self._say
        if self.server.tickets.get(ticket, 0) < time.time():
            self._page(404, say("This link is over", "Ce lien est terminé"), "<p>" + say("Ask the AI for a new one.", "Demandez-en un nouveau à l'IA.") + "</p>")
            return
        names = ",".join(EXTENSIONS)
        self._page(200, say("Send a model", "Envoyer un modèle"), "<p>" + say(
            "It goes straight to your computer, into the CeleauSlicer folder.", "Il va directement sur votre ordinateur, dans le dossier CeleauSlicer.") +
            f'</p><input type="file" id="f" accept="{names}"><div><button id="b">{say("Send", "Envoyer")}</button></div><p id="s"></p><script>'
            "const f=document.getElementById('f'),b=document.getElementById('b'),s=document.getElementById('s');b.onclick=async()=>{const x=f.files[0];if(!x)return;b.disabled=true;"
            f"s.textContent={json.dumps(say('Sending…', 'Envoi…'))};"
            "try{const r=await fetch(location.pathname,{method:'PUT',headers:{'X-Name':encodeURIComponent(x.name)},body:x});s.textContent=await r.text();b.disabled=r.ok}"
            f"catch(e){{s.textContent={json.dumps(say('Not sent. Try again.', 'Non envoyé. Réessayez.'))};b.disabled=false}}}};</script>")

    def do_PUT(self):  # noqa: N802
        self.close_connection = True
        if not self._welcome():
            return
        ticket = urlsplit(self.path).path.removeprefix("/upload/")
        if self.server.tickets.get(ticket, 0) < time.time():
            self._end(404, "text/plain; charset=utf-8", self._say("This link is over", "Ce lien est terminé").encode())
            return
        name = safe_name(unquote(self.headers.get("X-Name", "")))
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            n = 0
        if not name or not 0 < n <= BIGGEST_MODEL:
            self._end(400, "text/plain; charset=utf-8", self._say(f"Only {', '.join(EXTENSIONS)}, 300 MB at most", f"Seulement {', '.join(EXTENSIONS)}, 300 Mo au plus").encode())
            return
        folder = self.server.folder
        folder.mkdir(parents=True, exist_ok=True)
        target = free_path(folder / name)
        part = target.with_name(target.name + ".part")
        try:
            with part.open("xb") as out:
                left = n
                while left:
                    piece = self.rfile.read(min(left, 1 << 20))
                    if not piece:
                        raise OSError("cut")
                    out.write(piece)
                    left -= len(piece)
            part.rename(target)
        except OSError:
            part.unlink(missing_ok=True)
            self._end(500, "text/plain; charset=utf-8", self._say("Not received. Try again.", "Non reçu. Réessayez.").encode())
            return
        self.server.tickets.pop(ticket, None)
        self.server.received(target.name)
        self._end(200, "text/plain; charset=utf-8", self._say(f"{target.name} is on the computer. Go back to the conversation.",
                                                              f"{target.name} est sur l'ordinateur. Revenez à la conversation.").encode())


def safe_name(name: str) -> str:
    """File name of a model without a path, or an empty text."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    stem, dot, end = name.rpartition(".")
    stem = "".join(c if c.isalnum() or c in " _-()" else "_" for c in stem).strip()[:80]
    return f"{stem}.{end.lower()}" if stem and dot and f".{end.lower()}" in EXTENSIONS else ""


def free_path(path: Path) -> Path:
    """The same name, with a number when it is taken: nothing is ever replaced."""
    n, out = 2, path
    while out.exists():
        out, n = path.with_name(f"{path.stem} ({n}){path.suffix}"), n + 1
    return out


PAGE = """<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;max-width:26rem;margin:8vh auto;padding:0 1.25rem;background:#fafafa;color:#222}
h1{font-size:1.4rem}input[name=typed]{font:600 1.8rem ui-monospace,monospace;letter-spacing:.1em;width:100%;box-sizing:border-box;padding:.6rem;border:1px solid #888;border-radius:12px;text-align:center;background:none;color:inherit}
input[type=file]{width:100%;margin:1rem 0}form div,div{display:flex;gap:.6rem;margin-top:1rem}button{flex:1;font:600 1rem system-ui;padding:.8rem;border-radius:12px;border:1px solid #222;background:#222;color:#fff}
button.plain{background:none;color:inherit;order:-1}button:disabled{opacity:.5}.bad{color:#b3261e}@media(prefers-color-scheme:dark){body{background:#181818;color:#eee}button{background:#eee;color:#181818}.bad{color:#ffb4ab}}</style>
<h1>{title}</h1>{body}</html>"""
