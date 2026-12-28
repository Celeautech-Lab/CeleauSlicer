"""Printers that only exist in the tests: just enough of each protocol, written from its documentation."""
import base64
import contextlib
import hashlib
import json
import re
import shutil
import socket
import ssl
import struct
import subprocess
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

PICTURE = b"\xff\xd8picture\xff\xd9"


def certificate(folder, name="01P00A000000000"):
    """(certificate, key) signed by itself, as those printers have; None without openssl."""
    if not shutil.which("openssl"):
        return None
    cert, key = folder / f"{name}.crt", folder / f"{name}.key"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", f"/CN={name}", "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True)
    return str(cert), str(key)


class Server:
    """A TCP server: ``handle(socket)`` runs in a thread for every connection."""

    def __init__(self, cert=None):
        self.s = socket.create_server(("127.0.0.1", 0))
        self.port, self.cert, self.stop = self.s.getsockname()[1], cert, False
        self.errors = []
        threading.Thread(target=self._loop, daemon=True).start()

    def wrap(self, c):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(*self.cert)
        return context.wrap_socket(c, server_side=True)

    def _loop(self):
        while not self.stop:
            try:
                c, _a = self.s.accept()
            except OSError:
                return
            threading.Thread(target=self._one, args=(c,), daemon=True).start()

    def _one(self, c):
        try:
            c.settimeout(20)
            self.handle(self.wrap(c) if self.cert else c)
        except (OSError, EOFError):
            pass
        except Exception as exc:  # noqa: BLE001 - shown by the test
            self.errors.append(exc)
        finally:
            c.close()

    def close(self):
        self.stop = True
        self.s.close()


def exactly(c, n):
    out = b""
    while len(out) < n:
        data = c.recv(n - len(out))
        if not data:
            raise EOFError
        out += data
    return out


# ---------------------------------------------------------------- MQTT
class Broker(Server):
    """``on_message(topic, message)`` returns [(topic, message)] to publish."""

    def __init__(self, user, password, on_message, cert=None):
        self.user, self.password, self.on_message = user, password, on_message
        self.seen, self.topics = [], []
        super().__init__(cert)

    @staticmethod
    def packet(c, head, body):
        n, size = len(body), bytearray()
        while True:
            n, b = n >> 7, n & 127
            size.append(b | (128 if n else 0))
            if not n:
                break
        c.sendall(bytes([head]) + size + body)

    def handle(self, c):
        while True:
            head, n, shift = exactly(c, 1)[0], 0, 0
            while True:
                b = exactly(c, 1)[0]
                n |= (b & 127) << shift
                shift += 7
                if not b & 128:
                    break
            body = exactly(c, n) if n else b""
            kind = head & 0xF0
            if kind == 0x10:
                at, words = 10, []
                while at < len(body):
                    size = struct.unpack(">H", body[at:at + 2])[0]
                    words.append(body[at + 2:at + 2 + size].decode())
                    at += 2 + size
                good = words[1:] == [self.user, self.password]
                self.packet(c, 0x20, bytes([0, 0 if good else 5]))
                if not good:
                    return
            elif kind == 0x80:
                size = struct.unpack(">H", body[2:4])[0]
                self.topics.append(body[4:4 + size].decode())
                self.packet(c, 0x90, body[:2] + b"\0")
            elif kind == 0x30:
                size = struct.unpack(">H", body[:2])[0]
                topic, rest = body[2:2 + size].decode(), body[2 + size:]
                if head & 6:
                    self.packet(c, 0x40, rest[:2])
                    rest = rest[2:]
                message = json.loads(rest)
                self.seen.append((topic, message))
                for t, m in self.on_message(topic, message):
                    raw = t.encode()
                    self.packet(c, 0x30, struct.pack(">H", len(raw)) + raw + json.dumps(m).encode())
            elif kind == 0xC0:
                self.packet(c, 0xD0, b"")


# ---------------------------------------------------------------- Bambu Lab
class BambuFiles(Server):
    """FTPS with the habits described in the documentation: wrong address in PASV, TLS of the data after 150."""

    def __init__(self, code, cert):
        self.code, self.files, self.orders, self.short = code, {}, [], False
        super().__init__(cert)

    def handle(self, c):
        c.sendall(b"220 ready\r\n")
        data, buffer = None, b""
        while True:
            while b"\r\n" not in buffer:
                got = c.recv(4096)
                if not got:
                    return
                buffer += got
            line, _s, buffer = buffer.partition(b"\r\n")
            word, _s, rest = line.decode().partition(" ")
            self.orders.append(word)
            if word == "USER":
                c.sendall(b"331 password\r\n")
            elif word == "PASS":
                c.sendall(b"230 in\r\n" if rest == self.code else b"530 no\r\n")
            elif word in ("TYPE", "PBSZ", "PROT"):
                c.sendall(b"200 ok\r\n")
            elif word == "DELE":
                c.sendall(b"250 gone\r\n" if self.files.pop(rest, None) is not None else b"550 no such file\r\n")
            elif word == "PASV":
                data = socket.create_server(("127.0.0.1", 0))
                port = data.getsockname()[1]
                c.sendall(f"227 Entering Passive Mode (0,0,0,0,{port >> 8},{port & 255})\r\n".encode())
            elif word == "STOR":
                d, _a = data.accept()
                d.settimeout(0.3)
                try:
                    early = d.recv(1, socket.MSG_PEEK)      # TLS before 150 is the classic mistake
                except TimeoutError:
                    early = b""
                assert not early, "data sent before 150"
                c.sendall(b"150 go\r\n")
                d.settimeout(20)
                d = self.wrap(d)
                got = bytearray()
                with contextlib.suppress(OSError):
                    while chunk := d.recv(65536):
                        got += chunk
                self.files[rest] = bytes(got)[:-5] if self.short else bytes(got)
                time.sleep(0.1)
                c.sendall(b"226 done\r\n")
            elif word == "SIZE":
                c.sendall(f"213 {len(self.files[rest])}\r\n".encode())
            else:
                c.sendall(b"502 unknown\r\n")


class BambuCamera(Server):
    def __init__(self, code, cert):
        self.code = code
        super().__init__(cert)

    def handle(self, c):
        hello = exactly(c, 80)
        assert struct.unpack("<IIII", hello[:16]) == (0x40, 0x3000, 0, 0)
        if hello[16:48].rstrip(b"\0") != b"bblp" or hello[48:].rstrip(b"\0") != self.code.encode():
            return
        while True:
            c.sendall(struct.pack("<IIII", len(PICTURE), 0, 1, 0) + PICTURE)
            time.sleep(0.2)


class FakeBambu:
    def __init__(self, folder, code="12345678", serial="01P00A000000000"):
        self.serial, self.cert = serial, certificate(folder, serial)
        self.data = {"command": "push_status", "gcode_state": "IDLE", "mc_percent": 0, "mc_remaining_time": 0, "layer_num": 0, "total_layer_num": 0,
                     "nozzle_temper": 25.0, "nozzle_target_temper": 0.0, "bed_temper": 24.0, "bed_target_temper": 0.0, "print_error": 0, "subtask_id": "0",
                     "ams": {"ams": [{"id": "0", "tray": [{"id": "0", "tray_type": "PLA", "tray_color": "FF0000FF", "remain": 43, "tray_info_idx": "GFA00"}, {"id": "1"},
                                                         {"id": "2", "tray_type": "PETG", "tray_color": "00FF00FF", "remain": -1, "tray_info_idx": "GFG02"}]}]},
                     "vt_tray": {"id": "254", "tray_type": "TPU", "tray_color": "0000FFFF"}}
        self.refuse_url, self.locked = None, False
        self.mqtt = Broker("bblp", code, self.answer, self.cert)
        self.ftp, self.camera = BambuFiles(code, self.cert), BambuCamera(code, self.cert)

    def answer(self, topic, message):
        report = f"device/{self.serial}/report"
        if topic != f"device/{self.serial}/request":
            return []
        if "pushing" in message:
            return [(report, {"print": self.data})]
        body = message["print"]
        done = {"command": body["command"], "sequence_id": "0", "result": "success"}
        if self.locked:
            return [(report, {"print": {**done, "result": "failed", "reason": "MQTT Command verification failed"}})]
        if body["command"] == "project_file":
            if self.refuse_url and body["url"].startswith(self.refuse_url):
                return [(report, {"print": {**done, "result": "failed", "reason": "unsupported print file path or name"}})]
            change = {"gcode_state": "PREPARE", "subtask_id": body["subtask_id"], "subtask_name": body["subtask_name"]}
        else:
            change = {"gcode_state": {"pause": "PAUSE", "resume": "RUNNING", "stop": "FAILED"}[body["command"]]}
        self.data.update(change)
        return [(report, {"print": done}), (report, {"print": {"command": "push_status", **change}})]

    def close(self):
        for s in (self.mqtt, self.ftp, self.camera):
            s.close()


# ---------------------------------------------------------------- WebSocket
class Sockets(Server):
    """``on_message(text)`` returns the texts to send back; ``hello`` is sent at the beginning. Also answers HTTP."""

    def __init__(self, on_message, hello=(), on_http=None):
        self.on_message, self.hello, self.on_http, self.seen = on_message, hello, on_http, []
        super().__init__()

    @staticmethod
    def frame(c, text, kind=1):
        raw = text.encode()
        size = bytes([len(raw)]) if len(raw) < 126 else b"\x7e" + struct.pack(">H", len(raw)) if len(raw) < 65536 else b"\x7f" + struct.pack(">Q", len(raw))
        c.sendall(bytes([0x80 | kind]) + size + raw)

    def handle(self, c):
        head = b""
        while b"\r\n\r\n" not in head:
            head += exactly(c, 1)
        text = head.decode()
        key = re.search(r"Sec-WebSocket-Key: (\S+)", text)
        if not key:
            size = int(re.search(r"(?i)content-length: (\d+)", text)[1])
            answer = json.dumps(self.on_http(text, exactly(c, size))).encode()
            c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(answer), answer))
            return
        good = base64.b64encode(hashlib.sha1((key[1] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        c.sendall(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {good}\r\n\r\n".encode())
        self.frame(c, "", 9)
        for t in self.hello:
            self.frame(c, t)
        while True:
            first, second = exactly(c, 2)
            n = second & 127
            n = struct.unpack(">H", exactly(c, 2))[0] if n == 126 else struct.unpack(">Q", exactly(c, 8))[0] if n == 127 else n
            assert second & 128, "a client must mask its messages"
            mask = exactly(c, 4)
            raw = bytes(b ^ mask[k & 3] for k, b in enumerate(exactly(c, n) if n else b""))
            if first & 15 == 1:
                self.seen.append(raw.decode())
                for t in self.on_message(raw.decode()):
                    self.frame(c, t)


# ---------------------------------------------------------------- HTTP
class Web:
    """``answer(method, path, query, headers, body)`` returns (status, headers, body or object)."""

    def __init__(self, answer):
        self.seen = seen = []

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _do(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                parts = urlsplit(self.path)
                seen.append((self.command, self.path, dict(self.headers), body))
                status, head, data = answer(self.command, unquote(parts.path), parse_qs(parts.query, keep_blank_values=True), self.headers, body)
                raw = data if isinstance(data, bytes) else b"" if data is None else json.dumps(data).encode()
                self.send_response(status)
                for k, v in head.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = do_PUT = do_DELETE = _do  # noqa: N815

            def log_message(self, *_a):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.handle_error = lambda *_a: None
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def crc(raw):
    return f"{zlib.crc32(raw):x}"
