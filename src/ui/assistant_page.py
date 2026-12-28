"""Print by talking to an AI: card of the settings page, connection guide, orders pasted from a chat."""

from __future__ import annotations

import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

import assistant
import resources
from assistant import access, clients, drawing, order, server
from slicer import mesh_io
from slicer.mesh_io import EXTENSIONS
from ui import dialogs, i18n
from ui.assistant_bench import Bench
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.tasks import Task
from ui.widgets import Button, Card, Segmented, SwitchRow, label

TOOLS_DONE = {"prepare_print": "prepares a print", "start_print": "asks to start a print", "control_print": "acts on the printer", "draw_model": "draws a part",
              "save_print": "saves a G-code", "see": "looks at a picture"}


class Assistant(QObject):
    """Server, keys and tools, for the time the window is open."""
    changed = Signal()
    received = Signal(str)

    def __init__(self, window):
        super().__init__(window)
        self.w, self.bench = window, Bench(window)
        self.config, self.server, self.error, self.last = assistant.load(), None, "", None
        self._keys: access.Access | None = None
        self._task: Task | None = None
        self.bench.upload_link = lambda: self.server.ticket()
        self.bench.message.connect(window.snackbar.show_message)
        self.bench.acted.connect(self._acted)
        self.received.connect(lambda name: window.snackbar.show_message(f"{name} received"))
        if self.config.on:
            self.start()

    @property
    def keys(self) -> access.Access:
        if self._keys is None:
            self._keys = access.Access()
        return self._keys

    def start(self) -> None:
        self.stop()
        try:
            self.server = server.Server(self.config.port, self.keys, self.bench.call, self.config.address, assistant.home_folder(), i18n.language == "fr")
            self.server.received = self.received.emit
            self.server.start()
            self.error = ""
        except OSError:
            self.server, self.error = None, f"Another program, or another window of CeleauSlicer, already uses the port {self.config.port}"
        self.changed.emit()

    def stop(self) -> None:
        if self.server is not None:
            self.server.stop()
            self.server = None

    def turn(self, on: bool) -> None:
        self.config.on = on
        self.save()
        self.start() if on else self.stop()
        self.changed.emit()

    def save(self) -> None:
        self.config.pairs = assistant.load().pairs             # added by a print meanwhile
        try:
            assistant.save(self.config)
        except OSError as exc:
            dialogs.error(self.w, "Settings not saved", str(exc))

    def set_address(self, text: str) -> bool:
        address = assistant.clean_address(text)
        if text.strip() and not address:
            return False
        if address != self.config.address:
            self.config.address = address
            self.save()
            if self.server is not None:
                self.server.address = address
            self.changed.emit()
        return True

    def _acted(self, client: str, tool: str) -> None:
        self.last = (datetime.datetime.now(), client, tool)
        self.changed.emit()

    def close(self) -> None:
        self.bench.close()
        self.stop()
        if self._task is not None:
            self._task.wait()

    # ------------------------------------------------------------ order pasted from a chat
    def paste(self, text: str | None = None) -> None:
        """Prepares what an AI without a connection wrote."""
        w = self.w
        text = QApplication.clipboard().text() if text is None else text
        try:
            wanted = order.read(text)
        except order.OrderError as exc:
            dialogs.error(w, "No order to read", str(exc))
            return
        if self._task is not None or not w.need_printer():
            return
        files, parts = {}, []
        for k, part in enumerate(wanted["parts"]):
            part = dict(part)
            if "draw" not in part:
                path = self._find(part["model"])
                if path is None:
                    return
                part["model"] = f"#{k}"
                files[part["model"]] = path
            parts.append(part)

        def work(_tick):
            for k, part in enumerate(parts):
                if (d := part.pop("draw", None)) is not None:
                    if not mesh_io.step_available():
                        raise ValueError("This installation cannot draw parts: the STEP library is missing")
                    folder = assistant.home_folder()
                    folder.mkdir(parents=True, exist_ok=True)
                    path = server.free_path(folder / (server.safe_name(f"{d['name']}.step") or "part.step"))
                    drawing.make(d["solids"], path)
                    part["model"] = f"#{k}"
                    files[part["model"]] = path
            given = {"parts": parts} | ({"filament": wanted["filament"]} if "filament" in wanted else {})
            return self.bench.call("prepare_print", given, "", files)

        def end(result, error) -> None:
            self._task.wait()
            self._task = None
            said = str(error) if error is not None else result["content"][0]["text"] if result.get("isError") else ""
            if said:
                dialogs.error(w, "The order was not prepared", said)
        self._task = Task(work, self)
        self._task.done.connect(end)
        self._task.start()
        w.snackbar.show_message("Order read: the parts are being prepared")

    def _find(self, name: str) -> Path | None:
        """File of the order: in the folders of the user, or the one he shows."""
        wanted = Path(name.replace("\\", "/")).name.lower()
        for root in [*assistant.folders(self.config), Path.home() / "Downloads"]:
            try:
                hit = next((p for p in root.iterdir() if p.name.lower() == wanted and p.suffix.lower() in EXTENSIONS), None)
            except OSError:
                continue
            if hit is not None:
                return hit
        path, _ = QFileDialog.getOpenFileName(self.w, f"Where is {name}?", str(Path.home()), f"3D models ({' '.join('*' + e for e in EXTENSIONS)})")
        return Path(path) if path else None


# ---------------------------------------------------------------- settings
class AssistantCard(Card):
    message = Signal(str)

    def __init__(self, a: Assistant):
        super().__init__("Print by talking to an AI", "Claude, ChatGPT, Gemini: say what you need and what it is for, the AI prepares the print here. "
                         "It receives the names of the files, the settings, the state of the printers, and a picture of the plate or of the camera when it asks for one. Never your models, nor the addresses and keys of your printers.", "chat")
        self.a = a
        self.on = SwitchRow("Let an AI use this application", "Only while this window is open. Nothing is reachable from outside this computer, unless you open a tunnel yourself.", a.config.on)
        self.on.switch.toggled.connect(a.turn)
        self.body.addWidget(self.on)
        self.state = label("", "Muted", wrap=True)
        self.body.addWidget(self.state)

        self.more = QWidget()
        col = QVBoxLayout(self.more)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)
        col.addWidget(label("What it may do with the printer", "Strong"))
        self.level = Segmented([("prepare", "Prepare only"), ("ask", "Start if I agree here"), ("direct", "Start from the chat")], a.config.level)
        self.level.changed.connect(self._set_level)
        col.addWidget(self.level)
        self.level_text = label("", "Muted", wrap=True)
        col.addWidget(self.level_text)
        row = QHBoxLayout()
        row.setSpacing(8)
        for text, icon, slot in (("Connect an AI…", "link", self._connect), ("Show a code", "key", self._code)):
            b = Button(text, icon, "outlined")
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        col.addLayout(row)
        col.addWidget(label("Folders where it may look for models", "Strong"))
        self.folders = QVBoxLayout()
        self.folders.setSpacing(4)
        col.addLayout(self.folders)
        self.allowed_title = label("Allowed", "Strong")
        col.addWidget(self.allowed_title)
        self.allowed = QVBoxLayout()
        self.allowed.setSpacing(4)
        col.addLayout(self.allowed)
        self.body.addWidget(self.more)

        self.body.addWidget(label("Without a connection", "Strong"))
        self.body.addWidget(label("Give the context file to any AI, even a free one on a phone. It asks you the right questions, then writes an order: copy it and press Ctrl+V on the Prepare page.", "Muted", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(8)
        for text, icon, slot in (("Context file…", "file", self._context), ("Copy the context", "copy", self._copy_context), ("Paste an order", "check", lambda: a.paste())):
            b = Button(text, icon, "outlined")
            b.clicked.connect(lambda _=False, f=slot: f())
            row.addWidget(b)
        row.addStretch(1)
        self.body.addLayout(row)
        a.changed.connect(self.refresh)
        self.refresh()

    def _set_level(self, level: str) -> None:
        self.a.config.level = level
        self.a.save()
        self.refresh()

    def refresh(self) -> None:
        a = self.a
        self.on.switch.blockSignals(True)
        self.on.switch.setChecked(a.config.on)
        self.on.switch.blockSignals(False)
        self.more.setVisible(a.config.on)
        text = a.error or ("" if not a.config.on else "Ready. Nothing was asked yet." if a.last is None else
                           f"Last request at {a.last[0]:%H:%M}, {a.last[1] or 'an AI'}: {TOOLS_DONE.get(a.last[2], 'reads the state')}")
        self.state.setText(text)
        self.state.setVisible(bool(text))
        self.level_text.setText({
            "prepare": "It prepares and slices. You start the print on the Printer page.",
            "ask": "When you say yes in the chat, a window here still asks for your agreement. You have to be at the computer.",
            "direct": "Your yes in the chat is enough, also from a phone. The first print of each printer still asks here, to check that the file is for this machine. "
                      "Nobody looks at the bed for you: a part left on it can break the printer. Do not leave a print alone.",
        }[a.config.level])
        self._list(self.folders, [(str(assistant.home_folder()), None)] + [(f, lambda f=f: self._drop_folder(f)) for f in a.config.folders], "Remove")
        add = Button("Add a folder…", "plus", "text")
        add.clicked.connect(self._add_folder)
        self.folders.addWidget(add, 0, Qt.AlignmentFlag.AlignLeft)
        entries = a.keys.entries if a.config.on else []
        self.allowed_title.setVisible(bool(entries))
        self._list(self.allowed, [(f"{e['name']} · " + (f"{tr('last used on')} {datetime.datetime.fromtimestamp(e['used']):%d/%m/%Y %H:%M}" if e.get("used") else tr("never used")),
                                   lambda i=e["id"]: self._revoke(i)) for e in entries], "Remove")

    @staticmethod
    def _list(box: QVBoxLayout, rows, action: str) -> None:
        while box.count():
            w = box.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        for text, slot in rows:
            line = QWidget()
            row = QHBoxLayout(line)
            row.setContentsMargins(0, 0, 0, 0)
            t = label("", "Muted")
            t.setProperty("raw", True)
            t.setText(text)
            row.addWidget(t, 1)
            if slot is not None:
                b = Button(action, "trash", "text")
                b.clicked.connect(lambda _=False, f=slot: f())
                row.addWidget(b)
            box.addWidget(line)

    def _add_folder(self) -> None:
        name = QFileDialog.getExistingDirectory(self.window(), "Folder where an AI may look for models", str(Path.home()))
        if name and name not in self.a.config.folders:
            self.a.config.folders.append(name)
            self.a.save()
            self.refresh()

    def _drop_folder(self, name: str) -> None:
        self.a.config.folders.remove(name)
        self.a.save()
        self.refresh()

    def _revoke(self, ident: str) -> None:
        self.a.keys.revoke(ident)
        self.refresh()

    def _connect(self) -> None:
        ConnectDialog(self.window(), self.a).exec()
        self.refresh()

    def _code(self) -> None:
        CodeDialog(self.window(), self.a).exec()
        self.refresh()

    def _status(self) -> dict:
        return self.a.bench.status()

    def _context(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self.window(), "Save the context for an AI", str(Path.home() / "CeleauSlicer-context.md"), "Markdown (*.md)")
        if not name:
            return
        try:
            clients.write_context(Path(name), self._status())
        except OSError as exc:
            dialogs.error(self.window(), "Not saved", str(exc))
            return
        self.message.emit("Saved. Join it to the first message of a conversation")

    def _copy_context(self) -> None:
        from assistant import guide
        QApplication.clipboard().setText(guide.context(guide.personal(self._status())))
        self.message.emit("Copied. Paste it at the start of a conversation")


class CodeDialog(Dialog):
    """Code to type on the authorization page, for ten minutes."""

    def __init__(self, parent, a: Assistant):
        super().__init__(parent, "Allow an AI from the web or a phone", "key", width=460)
        self.a = a
        self.body.addWidget(label("Type this code on the page that opened when you added CeleauSlicer to your AI. It works once, for ten minutes, and only for the page that you have in front of you: "
                                  "never give it to anybody.", "Muted", wrap=True))
        self.code = label("", "Code")
        self.code.setProperty("raw", True)
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code.setText(a.keys.invite())
        self.body.addWidget(self.code)
        self.said = label("Waiting…", "Muted")
        self.said.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.body.addWidget(self.said)
        self.add_button("ok", "Close", "outlined")
        self._before = {e["id"] for e in a.keys.entries}
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._look)
        self._timer.start(500)

    def _look(self) -> None:
        new = [e for e in self.a.keys.entries if e["id"] not in self._before]
        if new:
            self.code.hide()
            self.said.setText(f"{new[-1]['name']} is allowed")
            self._timer.stop()
        elif not self.a.keys.inviting():
            self.said.setText("This code is over. Close this window and ask for another one.")

    def done(self, result: int) -> None:
        self._timer.stop()
        self.a.keys.close_invite()
        super().done(result)


class ConnectDialog(Dialog):
    """Steps for each AI, on this computer, or from the web and a phone."""

    YIELDS = True                       # an AI that asks for something is the end of it: it is connected

    def __init__(self, parent, a: Assistant):
        super().__init__(parent, "Connect an AI", "link", width=640)
        self.a = a
        self.which = Segmented([("claude", "Claude"), ("chatgpt", "ChatGPT"), ("gemini", "Gemini"), ("other", "Other")], "claude")
        self.where = Segmented([("here", "On this computer"), ("away", "On the web or a phone")], "here")
        for s in (self.which, self.where):
            s.changed.connect(lambda _k: self._fill())
            self.body.addWidget(s)
        self.steps = QVBoxLayout()
        self.steps.setSpacing(8)
        self.body.addLayout(self.steps)
        self.said = label("", "Muted", wrap=True)
        self.body.addWidget(self.said)
        self.add_button("ok", "Close", "filled")
        self._fill()

    # ------------------------------------------------------------ building the steps
    def _text(self, text: str, kind: str = "") -> None:
        self.steps.addWidget(label(text, kind or None, wrap=True))

    def _line(self, text: str) -> None:
        """Something to copy."""
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        t = label("", "Mono", wrap=True)
        t.setProperty("raw", True)
        t.setText(text)
        t.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(t, 1)
        b = Button("Copy", "copy", "text")
        b.clicked.connect(lambda: (QApplication.clipboard().setText(text), self.said.setText("Copied")))
        row.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        self.steps.addWidget(w)

    def _button(self, text: str, icon: str, slot) -> None:
        b = Button(text, icon, "outlined")
        b.clicked.connect(lambda: slot())
        self.steps.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)

    def _fill(self) -> None:
        while self.steps.count():
            w = self.steps.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.said.setText("")
        (self._here if self.where.value() == "here" else self._away)(self.which.value())
        self._text("The menus of these applications change often: look for the words MCP, connectors, extensions or plugins if a name is different.", "CardSubtitle")

    def _here(self, which: str) -> None:
        line = clients.shell_line(clients.command())
        if which == "claude":
            self._text("Claude for desktop", "Strong")
            self._text("1. Make the extension, then open it with Claude: Settings, Extensions, Advanced settings, Install extension.")
            self._button("Make the extension…", "save", self._extension)
            self._text("2. In a new conversation: “I want to print a hook for my bike”.")
            self._text("Claude Code", "Strong")
            self._line(f"claude mcp add --scope user {clients.NAME} -- {line}")
        elif which == "chatgpt":
            self._text("ChatGPT for desktop", "Strong")
            self._text("1. Settings, MCP servers, Add server, STDIO. Name: celeauslicer. Command:")
            self._line(line)
            self._text("2. Save, then Restart. This list is shared with Codex; the web version of ChatGPT does not read it.")
            self._text("Codex, or by hand in config.toml", "Strong")
            self._line(f"codex mcp add {clients.NAME} -- {line}")
        elif which == "gemini":
            self._text("The Gemini application does not talk to a program on the computer. The Google tools that do: Antigravity and Gemini CLI.")
            self._text("Antigravity: add this to ~/.gemini/config/mcp_config.json", "Strong")
            self._line(clients.json_entry())
            self._text("Gemini CLI", "Strong")
            self._line(f"gemini mcp add -s user {clients.NAME} {line}")
        else:
            self._text("Any application that knows MCP, by starting a program:")
            self._line(clients.json_entry())
            self._text("Or by address, with a key. The key is shown once:")
            self._line(f"http://127.0.0.1:{self.a.config.port}/mcp")
            self._button("Make a key", "key", self._key)

    def _away(self, which: str) -> None:
        port = self.a.config.port
        self._text("The servers of the AI must reach this computer: they are outside your home. Tailscale Funnel gives it an https address, free, without touching your router. "
                   "This computer must be on and CeleauSlicer open.")
        self._text("1. Install Tailscale, sign in, then type once in a terminal:")
        self._line(f"tailscale funnel --bg {port}")
        self._text("The first time, it gives a link to turn Funnel on. Then it shows the address of this computer. To close the door: tailscale funnel reset (it closes everything that Funnel publishes).")
        self._text("2. Paste this address here:")
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        field = QLineEdit(self.a.config.address)
        field.setPlaceholderText("https://my-computer.my-network.ts.net")
        field.setAccessibleName("Address given by Tailscale")
        line.addWidget(field, 1)
        ok = Button("Save", "check", "outlined")
        ok.clicked.connect(lambda: self._address(field.text()))
        field.returnPressed.connect(ok.click)
        line.addWidget(ok)
        self.steps.addWidget(row)
        if self.a.config.address:
            self._text({"claude": "3. In Claude, on the web: Settings, Connectors, Add custom connector. It then works on the phone as well. Address:",
                        "chatgpt": "3. In ChatGPT, on the web: Plugins, add a custom MCP server. Depending on your plan, this menu is missing, or ChatGPT can read but not prepare a print: OpenAI decides. Address:",
                        "gemini": "3. In Gemini, on the web: Settings, Connected apps, Add a custom app. Google opens it little by little: adults, personal account, United States first. Address:",
                        "other": "3. In your application, add a remote MCP server with this address:"}[which])
            self._line(f"{self.a.config.address}/mcp")
            self._text("4. A page of this computer opens and asks for a code:")
            self._button("Show a code", "key", lambda: CodeDialog(self, self.a).exec())
        self._text("What Funnel makes public: the name of this computer, and a door that only opens with your code. For your own devices only (another computer of your Tailscale network), "
                   f"use “tailscale serve --bg {port}” instead: nothing is public, but the AI services on the web cannot come in.", "Muted")

    # ------------------------------------------------------------ actions
    def _address(self, text: str) -> None:
        if self.a.set_address(text):
            self._fill()
            self.said.setText("Address saved" if self.a.config.address else "Address removed")
        else:
            self.said.setText("An address starts with https:// and holds a name, such as https://my-computer.my-network.ts.net")

    def _extension(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, "Save the extension for Claude", str(Path.home() / "CeleauSlicer.mcpb"), "Claude extension (*.mcpb)")
        if not name:
            return
        try:
            clients.write_extension(Path(name if name.endswith(".mcpb") else name + ".mcpb"), resources.asset("icon", "app_icon.png"))
        except OSError as exc:
            dialogs.error(self, "Not saved", str(exc))
            return
        self.said.setText("Saved. Open it with Claude for desktop. Make it again if you move CeleauSlicer")

    def _key(self) -> None:
        key = self.a.keys.make_key("Key")
        QApplication.clipboard().setText(key)
        self._line(f"Authorization: Bearer {key}")
        self.said.setText("Key copied. It is not shown again: remove it in the settings if you lose it")
