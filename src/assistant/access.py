"""Who may talk to this computer: keys, and authorizations given to the AI services (OAuth 2.1, as MCP asks).

- the key of the bridge: a file only this user can read;
- keys made by hand, for a client that sends a header;
- an AI service on the web: it registers, sends the browser of the user to our page, and the user types there the code that the
  open window shows. Without a code asked in the window during the last minutes, nobody can be authorized, whoever they are.

Only the SHA-256 of keys and tokens is kept (they are long random values). Registrations are not stored: the identifier of a
client holds what it declared, sealed with a key of this computer.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import settings

ACCESS_S, REFRESH_S = 3600, 90 * 86400          # an AI that is not used for 90 days must be authorized again
CODE_S, INVITE_S, TRIES = 90, 600, 5
KEEP = 4                                        # a service may renew twice at once: its last tokens all stay good
KNOWN = {"claude.ai": "Claude", "claude.com": "Claude", "chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "platform.openai.com": "OpenAI",
         "gemini.google.com": "Gemini", "oauth-redirect.googleusercontent.com": "Google"}


class Denied(Exception):
    """OAuth error: (code, text)."""

    def __init__(self, code: str, text: str = ""):
        super().__init__(text or code)
        self.code = code


@dataclass
class Client:
    id: str
    name: str
    redirects: list[str]
    secret: str = ""

    def allows(self, uri: str) -> bool:
        if uri in self.redirects:
            return True
        u = urlsplit(uri)                       # a program on this computer picks its port at the last moment (RFC 8252)
        return u.hostname in LOOPBACK and any((v := urlsplit(r)).hostname == u.hostname and v.scheme == u.scheme and v.path == u.path for r in self.redirects)


LOOPBACK = ("127.0.0.1", "localhost", "::1")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def good_redirect(uri: str) -> bool:
    try:
        u = urlsplit(uri)
        u.port  # noqa: B018 - raises on a wrong port
    except ValueError:
        return False
    if len(uri) > 500 or u.fragment or u.username or not u.hostname or any(c in uri for c in "\r\n \"'<>;"):
        return False
    return u.scheme == "https" or u.scheme == "http" and u.hostname in LOOPBACK


class Access:
    def __init__(self, path: Path | None = None):
        self.path = path or settings.user_config_dir() / "assistant.json"
        self.lock = threading.RLock()
        self._codes: dict[str, dict] = {}
        self._invite: tuple[str, float] | None = None
        self._tries = 0
        self._saved = 0.0
        data = settings._read(self.path)
        self.local = data["local"] if isinstance(data.get("local"), str) and len(data["local"]) >= 32 else ""
        self.seal = data["seal"] if isinstance(data.get("seal"), str) and len(data["seal"]) >= 32 else ""
        self.entries: list[dict] = [e for e in data.get("entries") or [] if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("name"), str)]
        if not self.local or not self.seal:
            self.local, self.seal = self.local or secrets.token_urlsafe(32), self.seal or secrets.token_urlsafe(32)
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".assistant-", dir=self.path.parent)     # readable by this user only
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump({"local": self.local, "seal": self.seal, "entries": self.entries}, handle, indent=1)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        self._saved = time.time()

    # ------------------------------------------------------------ keys and tokens
    def who(self, token: str) -> dict | None:
        """The entry this key or access token belongs to."""
        h, now = _hash(token), time.time()
        with self.lock:
            for e in self.entries:
                if any(hmac.compare_digest(str(t), h) and (until is None or now < until) for t, until in e.get("tokens") or []):
                    e["used"] = int(now)
                    if now - self._saved > 60:
                        self.save()
                    return e
        return None

    def is_local(self, token: str) -> bool:
        return hmac.compare_digest(token.encode(), self.local.encode())

    def make_key(self, name: str) -> str:
        """Key for a client that sends a header. Shown once."""
        token = "celeau_" + secrets.token_urlsafe(32)
        with self.lock:
            self.entries.append({"id": secrets.token_hex(6), "name": name[:60] or "Key", "kind": "key", "tokens": [[_hash(token), None]], "made": int(time.time()), "used": None})
            self.save()
        return token

    def revoke(self, ident: str) -> None:
        with self.lock:
            self.entries = [e for e in self.entries if e["id"] != ident]
            self.save()

    # ------------------------------------------------------------ the code shown in the window
    def invite(self) -> str:
        """New code to type on the authorization page, for ten minutes."""
        code = "".join(secrets.choice("0123456789") for _ in range(8))
        with self.lock:
            self._invite, self._tries = (code, time.monotonic() + INVITE_S), 0
        return f"{code[:4]} {code[4:]}"

    def close_invite(self) -> None:
        with self.lock:
            self._invite = None

    def inviting(self) -> bool:
        with self.lock:
            return self._invite is not None and time.monotonic() < self._invite[1]

    def _use_invite(self, typed: str) -> bool:
        digits = "".join(c for c in typed if c.isdigit())
        with self.lock:
            if not self.inviting():
                return False
            if hmac.compare_digest(digits.encode(), self._invite[0].encode()):
                self._invite = None
                return True
            self._tries += 1
            if self._tries >= TRIES:
                self._invite = None
            return False

    # ------------------------------------------------------------ OAuth
    def _sign(self, payload: str, use: str) -> str:
        return _b64(hmac.new(self.seal.encode(), f"{use}:{payload}".encode(), hashlib.sha256).digest())

    def register(self, wanted: dict) -> dict:
        """Dynamic registration (RFC 7591)."""
        uris = wanted.get("redirect_uris")
        if not isinstance(uris, list) or not 1 <= len(uris) <= 5 or not all(isinstance(u, str) and good_redirect(u) for u in uris):
            raise Denied("invalid_redirect_uri", "https addresses, or http on this computer")
        name = " ".join("".join(c if c.isprintable() else " " for c in str(wanted.get("client_name") or "")).split())[:60]
        method = wanted.get("token_endpoint_auth_method")
        method = method if method in ("client_secret_post", "client_secret_basic") else "none"
        payload = _b64(json.dumps({"n": name, "r": uris, "m": method}, separators=(",", ":")).encode())
        ident = f"{payload}.{self._sign(payload, 'client')}"
        out = {"client_id": ident, "client_id_issued_at": int(time.time()), "client_name": name, "redirect_uris": uris, "token_endpoint_auth_method": method,
               "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]}
        if method != "none":
            out |= {"client_secret": self._sign(payload, "secret"), "client_secret_expires_at": 0}
        return out

    def client(self, ident: str) -> Client:
        payload, _, seal = str(ident).partition(".")
        if not hmac.compare_digest(seal.encode(), self._sign(payload, "client").encode()):
            raise Denied("invalid_client", "unknown client: remove this connection from the AI and add it again")
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return Client(ident, data["n"], data["r"], self._sign(payload, "secret") if data["m"] != "none" else "")

    def authorize(self, client: Client, redirect: str, challenge: str, resource: str, typed: str) -> str | None:
        """Single use authorization code, None when the code typed is wrong."""
        if not self._use_invite(typed):
            return None
        code = secrets.token_urlsafe(32)
        with self.lock:
            now = time.monotonic()
            self._codes = {k: v for k, v in self._codes.items() if v["end"] > now}
            self._codes[_hash(code)] = {"client": client.id, "name": client.name, "redirect": redirect, "challenge": challenge, "resource": resource, "end": now + CODE_S}
        return code

    def _authenticate(self, form: dict) -> Client:
        client = self.client(form.get("client_id", ""))
        if client.secret and not hmac.compare_digest(client.secret.encode(), form.get("client_secret", "").encode()):
            raise Denied("invalid_client", "wrong client secret")
        return client

    def token(self, form: dict) -> dict:
        client, grant = self._authenticate(form), form.get("grant_type")
        now = int(time.time())
        with self.lock:
            if grant == "authorization_code":
                got = self._codes.pop(_hash(form.get("code", "")), None)
                if got is None or time.monotonic() > got["end"] or got["client"] != client.id or got["redirect"] != form.get("redirect_uri", got["redirect"]):
                    raise Denied("invalid_grant", "this authorization is over or was already used")
                verifier = form.get("code_verifier", "")
                if not 43 <= len(verifier) <= 128 or not hmac.compare_digest(_b64(hashlib.sha256(verifier.encode()).digest()).encode(), got["challenge"].encode()):
                    raise Denied("invalid_grant", "wrong code verifier")
                host = urlsplit(got["redirect"]).hostname or ""
                e = {"id": secrets.token_hex(6), "name": KNOWN.get(host) or client.name or host, "kind": "oauth", "client": _hash(client.id), "host": host, "made": now, "used": None}
                self.entries.append(e)
            elif grant == "refresh_token":
                h = _hash(form.get("refresh_token", ""))
                e = next((x for x in self.entries if x.get("kind") == "oauth" and x.get("client") == _hash(client.id) and now < x.get("refresh_until", 0)
                          and h in (x.get("before"), *x.get("refresh", []))), None)
                if e is None:
                    raise Denied("invalid_grant", "this authorization was removed or is over")
                if h != e.get("before"):         # it has the new one: the one before is not needed any more
                    e["before"], e["refresh"] = h, []
            else:
                raise Denied("unsupported_grant_type")
            access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            e["tokens"] = [[t, u] for t, u in e.get("tokens", []) if u > now][-KEEP + 1:] + [[_hash(access), now + ACCESS_S]]
            e["refresh"] = e.get("refresh", [])[-KEEP + 1:] + [_hash(refresh)]
            e["refresh_until"] = now + REFRESH_S
            self.save()
        return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_S, "refresh_token": refresh, "scope": "print"}

    def drop(self, token: str) -> None:
        """The service says that it no longer needs its token (RFC 7009)."""
        h = _hash(token)
        with self.lock:
            left = [e for e in self.entries if e.get("kind") != "oauth" or h not in (*(t for t, _u in e.get("tokens", [])), *e.get("refresh", []), e.get("before"))]
            if len(left) != len(self.entries):
                self.entries = left
                self.save()
