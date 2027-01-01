"""Connections to printers: local network only, no dependency.

Nothing is sent unless the user asks. A printer is contacted at the address
typed by the user; public Internet addresses are refused, because most of these
connections are not encrypted. Protocols: HTTP, WebSocket, MQTT 3.1.1, and the
TLS of printers that sign their own certificate.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import ipaddress
import json
import os
import select
import socket
import ssl
import struct
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

PICTURE_MAX = 12_000_000
MESSAGE_MAX = 16_000_000
_SHARED = ipaddress.ip_network("100.64.0.0/10")     # private networks such as Tailscale


class PrinterError(Exception):
    pass


class Slow(PrinterError):
    """The request was sent, and its answer has not come in time: it may well have been obeyed."""


class Cancelled(Exception):
    pass


def address(text: str, port: int = 80) -> tuple[str, int]:
    """``printer.local``, ``10.0.0.5:7125`` or ``http://printer`` -> (host, port)."""
    text = text.strip()
    try:
        parts = urlsplit(text if "//" in text else f"//{text}")
        host, given = parts.hostname, parts.port
    except ValueError:
        host = None
    if not host or (parts.scheme and parts.scheme != "http"):
        raise PrinterError("Enter the address of the printer, for example printer.local or its IP address")
    return host, given or port


def is_local(ip: str) -> bool:
    a = ipaddress.ip_address(ip.split("%")[0])
    a = getattr(a, "ipv4_mapped", None) or a
    return a.is_private or a.is_loopback or a.is_link_local or (a.version == 4 and a in _SHARED)


def resolve(host: str, port: int) -> str:
    """Address to connect to: the one that was checked, not a second lookup of the name."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise PrinterError(f"{host} was not found on the network") from None
    ip = next((f[4][0] for f in found if is_local(f[4][0])), None)
    if ip is None:
        raise PrinterError(f"{host} is not on the local network")
    return ip


def dial(host: str, port: int, timeout: float) -> socket.socket:
    ip = resolve(host, port)
    try:
        return socket.create_connection((ip, port), timeout)
    except OSError as exc:
        raise PrinterError(f"No answer from {host}: {exc or type(exc).__name__}") from None


def safe_name(name: str) -> str:
    """File name accepted by every printer: letters, digits, ``. - _``."""
    out = "".join(c if c.isascii() and (c.isalnum() or c in ".-_") else "_" for c in name)
    return out.lstrip(".-") or "print.gcode"


# ---------------------------------------------------------------- HTTP
class Http:
    """Requests to one host. ``headers()`` may add a key; never sent to another host."""

    def __init__(self, host: str, port: int, timeout: float = 6.0, headers=None):
        self.host, self.port, self.timeout = host, port, timeout
        self.headers = headers or (lambda: {})

    def connect(self, timeout: float | None = None) -> http.client.HTTPConnection:
        return http.client.HTTPConnection(resolve(self.host, self.port), self.port, timeout=timeout or self.timeout)

    def _all(self, extra: dict | None) -> dict:
        name = f"[{self.host}]" if ":" in self.host else self.host
        return {"Host": name if self.port == 80 else f"{name}:{self.port}", **self.headers(), **(extra or {})}

    def ask(self, method: str, path: str, body: bytes | dict | None = None, headers: dict | None = None,
            timeout: float | None = None) -> tuple[int, dict, bytes]:
        """(status, headers in lower case, body)."""
        extra = dict(headers or {})
        if isinstance(body, dict):
            body = json.dumps(body, separators=(",", ":")).encode()
            extra.setdefault("Content-Type", "application/json")
        connection = self.connect(timeout)
        try:
            connection.request(method, path, body, self._all(extra))
            try:
                r = connection.getresponse()
            except TimeoutError:
                raise Slow(f"No answer from {self.host}: timed out") from None
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read(MESSAGE_MAX)
        except (OSError, http.client.HTTPException) as exc:
            raise PrinterError(f"No answer from {self.host}: {exc or type(exc).__name__}") from None
        finally:
            connection.close()

    def send(self, method: str, path: str, file: Path, headers: dict, before: bytes = b"", after: bytes = b"",
             progress=None) -> tuple[int, dict, bytes]:
        """Sends a file, optionally between two pieces of a form. ``progress(0..1)`` returns True to stop."""
        connection = self.connect(120)
        try:
            with open(file, "rb") as handle:
                size, sent = Path(file).stat().st_size, 0
                connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
                for k, v in self._all({**headers, "Content-Length": str(len(before) + size + len(after))}).items():
                    connection.putheader(k, v)
                connection.endheaders(before or None)
                while chunk := handle.read(256 * 1024):
                    connection.send(chunk)
                    sent += len(chunk)
                    if progress is not None and progress(sent / size):
                        raise Cancelled()
                if after:
                    connection.send(after)
            r = connection.getresponse()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read(MESSAGE_MAX)
        except (OSError, http.client.HTTPException) as exc:
            raise PrinterError(f"The file was not sent: {exc or type(exc).__name__}") from None
        finally:
            connection.close()

    def form(self, path: str, file: Path, field: str, fields: dict, headers: dict | None = None, progress=None, name: str = ""):
        """Multipart upload of a file."""
        mark = uuid.uuid4().hex
        name = "".join(c for c in name or Path(file).name if c not in '"\\\r\n')
        head = "".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in fields.items())
        head += (f'--{mark}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\n'
                 "Content-Type: application/octet-stream\r\n\r\n")
        return self.send("POST", path, file, {**(headers or {}), "Content-Type": f"multipart/form-data; boundary={mark}"},
                         head.encode(), f"\r\n--{mark}--\r\n".encode(), progress)


def read_json(raw: bytes):
    try:
        return json.loads(raw)
    except ValueError:
        return None


# ---------------------------------------------------------------- cameras
def _first_picture(r) -> bytes:
    """First picture of an MJPEG stream."""
    size = 0
    for _ in range(40):
        line = r.readline(1000).strip().lower()
        if line.startswith(b"content-length:"):
            size = int(line.split(b":")[1]) if line.split(b":")[1].strip().isdigit() else 0
        elif not line and size:
            return r.read(min(size, PICTURE_MAX + 1))
    raise PrinterError("The camera did not send a picture")


def is_picture(raw: bytes) -> bool:
    return len(raw) <= PICTURE_MAX and raw.startswith((b"\xff\xd8", b"\x89PNG"))


def picture(url: str, own: str, ports: tuple[int, ...] = (80,), timeout: float = 6.0) -> bytes:
    """One picture from ``url``; relative addresses are those of the printer ``own``. No key is ever sent."""
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError:
        raise PrinterError("The address of the camera is not valid") from None
    if parts.scheme not in ("", "http"):
        raise PrinterError("Only cameras in plain http on the local network can be shown")
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    path = path if path.startswith("/") else "/" + path
    if any(ord(c) < 33 or ord(c) > 126 for c in path):
        raise PrinterError("The address of the camera is not valid")
    if host is None:
        places = [(own, p) for p in dict.fromkeys(ports)]
    else:                       # "localhost" is the printer's, not this computer
        places = [(own if host == "localhost" or host.startswith("127.") or host == "::1" else host, port or 80)]
    error = None
    for host, port in places:
        connection = None
        try:
            connection = http.client.HTTPConnection(resolve(host, port), port, timeout=timeout)
            connection.request("GET", path, headers={"Host": f"[{host}]" if ":" in host else host if port == 80 else f"{host}:{port}"})
            r = connection.getresponse()
            if r.status != 200:
                raise PrinterError(f"The camera answered with the error {r.status}")
            raw = _first_picture(r) if "multipart" in (r.getheader("Content-Type") or "") else r.read(PICTURE_MAX + 1)
            if not is_picture(raw):
                raise PrinterError("The camera did not send a picture")
            return raw
        except (OSError, http.client.HTTPException) as exc:
            error = error or PrinterError(f"No answer from the camera: {exc or type(exc).__name__}")
        except PrinterError as exc:
            error = error or exc
        finally:
            if connection is not None:
                connection.close()
    raise error


# ---------------------------------------------------------------- TLS
def common_name(der: bytes) -> str:
    """Name of the subject of a certificate: the last commonName before its public key."""
    name, at = "", 0
    while (at := der.find(b"\x06\x03\x55\x04\x03", at)) >= 0:
        size = der[at + 6]
        if size < 128:
            name = der[at + 7:at + 7 + size].decode("utf-8", "replace")
        at += 5
    return name


class Pins:
    """Certificates of one printer, learnt at the first connection and compared afterwards.

    These printers sign their own certificates: no authority can vouch for them. The first
    connection is trusted, as with SSH; a different certificate later is refused."""

    def __init__(self, known: dict | None = None):
        self.known = dict(known or {})
        self.name = ""
        self._contexts: dict[bool, ssl.SSLContext] = {}     # shared: a session can only be used again within its context

    def _context(self, legacy: bool) -> ssl.SSLContext:
        if legacy not in self._contexts:
            c = self._contexts[legacy] = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            c.check_hostname, c.verify_mode = False, ssl.CERT_NONE      # replaced by ``check``
            if legacy:
                c.maximum_version = ssl.TLSVersion.TLSv1_2
        return self._contexts[legacy]

    def wrap(self, raw: socket.socket, port: int, name: str = "", session=None, legacy: bool = False) -> ssl.SSLSocket:
        try:
            s = self._context(legacy).wrap_socket(raw, server_hostname=name or None, session=session)
        except (OSError, ValueError) as exc:
            raw.close()
            raise PrinterError(f"No secure connection: {exc or type(exc).__name__}") from None
        self.check(s, port)
        return s

    def check(self, s: ssl.SSLSocket, port: int) -> None:
        der = s.getpeercert(True) or b""
        mark = hashlib.sha256(der).hexdigest()
        known = self.known.get(str(port))
        if known and known != mark:
            s.close()
            raise PrinterError("The certificate of the printer has changed: another device may be answering in its place. "
                               "If you replaced or reset the printer, delete its connection and add it again")
        self.known[str(port)] = mark
        self.name = common_name(der) or self.name


# ---------------------------------------------------------------- streams
class Stream:
    """Reads exact sizes from a socket, or says that nothing has come yet."""

    def __init__(self, s: socket.socket):
        self.s, self.buffer = s, bytearray()

    def fill(self, wait: float) -> bool:
        """Adds what has arrived; False when nothing came within ``wait`` seconds."""
        if not (isinstance(self.s, ssl.SSLSocket) and self.s.pending()):
            if not select.select([self.s], [], [], max(0.0, wait))[0]:
                return False
        try:
            data = self.s.recv(65536)
        except (ssl.SSLWantReadError, TimeoutError):
            return False
        except OSError as exc:
            raise PrinterError(f"Connection lost: {exc or type(exc).__name__}") from None
        if not data:
            raise PrinterError("Connection lost: closed by the printer")
        self.buffer += data
        if len(self.buffer) > MESSAGE_MAX:
            raise PrinterError("The printer sent a message that is too long")
        return True

    def take(self, n: int) -> bytes:
        out = bytes(self.buffer[:n])
        del self.buffer[:n]
        return out

    def exactly(self, n: int, timeout: float) -> bytes:
        end = time.monotonic() + timeout
        while len(self.buffer) < n:
            if not self.fill(end - time.monotonic()) and time.monotonic() >= end:
                raise PrinterError("The printer stopped answering")
        return self.take(n)

    def send(self, data: bytes) -> None:
        try:
            self.s.sendall(data)
        except OSError as exc:
            raise PrinterError(f"Connection lost: {exc or type(exc).__name__}") from None

    def close(self) -> None:
        try:
            self.s.close()
        except OSError:
            pass


class WebSocket:
    """Client of a plain WebSocket (RFC 6455): text messages only."""

    def __init__(self, host: str, port: int, path: str = "/", timeout: float = 6.0):
        self.io = Stream(dial(host, port, timeout))
        self._parts = bytearray()
        key = base64.b64encode(os.urandom(16)).decode()
        name = f"[{host}]" if ":" in host else host
        self.io.send((f"GET {path} HTTP/1.1\r\nHost: {name}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        end = time.monotonic() + timeout
        while b"\r\n\r\n" not in self.io.buffer:
            if not self.io.fill(end - time.monotonic()) and time.monotonic() >= end:
                self.close()
                raise PrinterError(f"No answer from {host}")
        head = self.io.take(self.io.buffer.index(b"\r\n\r\n") + 4).decode("latin-1")
        good = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        if " 101 " not in head.split("\r\n")[0] + " " or good not in head:
            self.close()
            raise PrinterError(f"{host} does not answer like a printer of this type")

    def _frame(self, kind: int, data: bytes) -> None:
        n, mask = len(data), os.urandom(4)
        size = bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n)
        self.io.send(bytes([0x80 | kind]) + size + mask + bytes(b ^ mask[k & 3] for k, b in enumerate(data)))

    def send(self, text: str) -> None:
        self._frame(1, text.encode())

    def receive(self, wait: float) -> str | None:
        """Next message, or None when there is none within ``wait`` seconds."""
        end = time.monotonic() + wait
        while True:
            frame = self._next()
            if frame is None:
                if not self.io.fill(end - time.monotonic()) and time.monotonic() >= end:
                    return None
                continue
            last, kind, data = frame
            if kind == 8:
                raise PrinterError("Connection lost: closed by the printer")
            if kind == 9:
                self._frame(10, data)
            elif kind in (0, 1, 2):
                self._parts += data
                if len(self._parts) > MESSAGE_MAX:
                    raise PrinterError("The printer sent a message that is too long")
                if last:
                    out, self._parts = self._parts.decode("utf-8", "replace"), bytearray()
                    return out

    def _next(self) -> tuple[bool, int, bytes] | None:
        b = self.io.buffer
        if len(b) < 2:
            return None
        n, at = b[1] & 127, 2
        if n == 126:
            if len(b) < 4:
                return None
            n, at = struct.unpack(">H", b[2:4])[0], 4
        elif n == 127:
            if len(b) < 10:
                return None
            n, at = struct.unpack(">Q", b[2:10])[0], 10
        if n > MESSAGE_MAX:
            raise PrinterError("The printer sent a message that is too long")
        masked = b[1] & 128
        if len(b) < at + n + (4 if masked else 0):
            return None
        first = b[0]
        self.io.take(at)
        mask = self.io.take(4) if masked else b""
        data = self.io.take(n)
        return bool(first & 128), first & 15, bytes(c ^ mask[k & 3] for k, c in enumerate(data)) if masked else data

    def close(self) -> None:
        self.io.close()


class Mqtt:
    """Client of the MQTT 3.1.1 broker of a printer; every message is sent with an acknowledgement."""
    KEEP = 60

    def __init__(self, s: socket.socket, client: str, user: str, password: str, timeout: float = 8.0):
        self.io, self._id, self.waiting = Stream(s), 0, []
        self.sent = time.monotonic()

        def text(t):
            raw = t.encode()
            return struct.pack(">H", len(raw)) + raw
        self._packet(0x10, text("MQTT") + bytes([4, 0xC2]) + struct.pack(">H", self.KEEP) + text(client) + text(user) + text(password))
        answer = self._until(0x20, timeout)
        if answer[1:2] != b"\0":
            self.close()
            raise PrinterError("The printer refuses the access code" if answer[1:2] in (b"\4", b"\5") else "The printer refuses the connection")

    def _packet(self, head: int, body: bytes) -> None:
        n, size = len(body), bytearray()
        while True:
            n, b = n >> 7, n & 127
            size.append(b | (128 if n else 0))
            if not n:
                break
        self.io.send(bytes([head]) + size + body)
        self.sent = time.monotonic()

    def _next(self) -> tuple[int, bytes] | None:
        b, n, k = self.io.buffer, 0, 1
        while True:
            if len(b) <= k:
                return None
            n |= (b[k] & 127) << (7 * (k - 1))
            k += 1
            if not b[k - 1] & 128:
                break
            if k > 4:
                raise PrinterError("The printer sent a message that is not valid")
        if n > MESSAGE_MAX:
            raise PrinterError("The printer sent a message that is too long")
        if len(b) < k + n:
            return None
        head = b[0]
        self.io.take(k)
        return head, self.io.take(n)

    def _until(self, kind: int, timeout: float) -> bytes:
        end = time.monotonic() + timeout
        while True:
            packet = self._next()
            if packet is None:
                if not self.io.fill(end - time.monotonic()) and time.monotonic() >= end:
                    raise PrinterError("The printer stopped answering")
            elif packet[0] & 0xF0 == kind:
                return packet[1]
            else:
                self._keep(*packet)

    def _keep(self, head: int, body: bytes) -> None:
        if head & 0xF0 != 0x30:
            return
        n = struct.unpack(">H", body[:2])[0]
        topic, rest = body[2:2 + n].decode("utf-8", "replace"), body[2 + n:]
        if head & 6:
            self._packet(0x40, rest[:2])
            rest = rest[2:]
        self.waiting.append((topic, rest))

    def subscribe(self, *topics: str) -> None:
        for topic in topics:
            self._id += 1
            raw = topic.encode()
            self._packet(0x82, struct.pack(">HH", self._id, len(raw)) + raw + b"\0")
            if self._until(0x90, 8.0)[2:3] == b"\x80":
                raise PrinterError("The printer refuses the connection")

    def publish(self, topic: str, message: dict) -> None:
        self._id = self._id % 65535 + 1
        raw = topic.encode()
        self._packet(0x32, struct.pack(">H", len(raw)) + raw + struct.pack(">H", self._id) + json.dumps(message, separators=(",", ":")).encode())

    def receive(self, wait: float) -> tuple[str, bytes] | None:
        """(topic, message), or None when there is none within ``wait`` seconds."""
        if time.monotonic() - self.sent > self.KEEP / 3:
            self._packet(0xC0, b"")
        end = time.monotonic() + wait
        while not self.waiting:
            packet = self._next()
            if packet is not None:
                self._keep(*packet)
            elif not self.io.fill(end - time.monotonic()) and time.monotonic() >= end:
                return None
        return self.waiting.pop(0)

    def close(self) -> None:
        self.io.close()
