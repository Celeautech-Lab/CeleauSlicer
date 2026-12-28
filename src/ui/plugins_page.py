"""Plugins page: what only serves some printers, some trades or some tastes, and the plugins of other people."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

import app_info
import extras
import manual
import plugins
import resources
from manual import status
from ui import dialogs, i18n
from ui.dialogs import Dialog
from ui.help_marks import HelpMark, open_help
from ui.i18n import fill, plain, tr
from ui.widgets import AppBar, Button, Card, IconLabel, Pill, Switch, label

DOES = {"start": "adds buttons or a page", "before_layers": "adds G-code at some heights", "gcode": "changes the G-code of every plate",
        "check": "gives warnings", "facts": "adds lines to the preview"}


def abilities(info: plugins.Info) -> list[str]:
    return (["adds settings"] if info.settings else []) + [DOES[h] for h in ("start", "gcode", "before_layers", "check", "facts") if h in info.does]


def own(info: plugins.Info, text: str) -> str:
    """A text of the plugin in the language of the user, when its author translated it. It may not be running."""
    return info.french.get(text, text) if i18n.language == "fr" else text


def kept(text: str, look: str | None = None, **more):
    """A label whose text is shown as it is: the names of a plugin and of its author are not translated."""
    line = label("", look, **more)
    line.setProperty("raw", True)
    line.setText(text)
    return line


class AgreeDialog(Dialog):
    """Before a plugin of someone else is installed: who made it, what it does, what it touches."""

    def __init__(self, parent, info: plugins.Info, older: str = ""):
        super().__init__(parent, "Install this plugin?", "plugin", width=560)
        lines = [(f"{own(info, info.title)}  {info.version}", "CardTitle"), (own(info, info.tip), "Muted"),
                 (fill("By {0}. License of the plugin: {1}.", info.author, info.license), None)]
        if older:
            lines.append((fill("It takes the place of version {0}.", older), None))
        lines.append((fill("What it does: {0}.", ", ".join(map(tr, abilities(info))) or tr("nothing visible")), None))
        if info.uses:
            lines.append((tr("What its code uses:") + "".join(f"\n•  {tr(u)}" for u in info.uses), None))
        for text, look in lines:
            self.body.addWidget(kept(text, look, wrap=True))
        self.body.addWidget(label("A plugin can do on this computer everything that you can do: read your files, delete them, send them, change the G-code of your prints. "
                                  "CeleauTech did not check it, and the list above can be incomplete if its author hides something. Only install it if you know where it comes from.",
                                  "Warning", wrap=True))
        self.add_button("cancel", "Cancel", "outlined", default=True)
        self.add_button("install", "I trust it, install", "filled", "check")


class Line(QWidget):
    """A plugin: what it is, why it is proposed, its switch."""

    def __init__(self, title: str, tip: str, on: bool, reason: str = "", raw: bool = False, place: str = ""):
        super().__init__()
        self.words = plain(f"{title} {tip} {tr(title)} {tr(tip)}")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(16)
        self.texts = QVBoxLayout()
        self.texts.setSpacing(2)
        head = QHBoxLayout()
        head.setSpacing(10)
        name, about = label("", "Strong"), label("", "Muted", wrap=True)
        for w, text in ((name, title), (about, tip)):
            w.setProperty("raw", raw)
            w.setText(text)
        head.addWidget(name)
        if place:
            head.addWidget(HelpMark(place))
        if reason:
            head.addWidget(Pill(reason))
        head.addStretch(1)
        self.texts.addLayout(head)
        self.texts.addWidget(about)
        if short := status.words(manual.find(place)[0])[0] if place else "":
            self.texts.addWidget(label(short, "CardSubtitle"))
        row.addLayout(self.texts, 1)
        self.side = QHBoxLayout()
        self.side.setSpacing(6)
        row.addLayout(self.side)
        self.switch = Switch(on)
        self.switch.setAccessibleName(title)
        row.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignVCenter)


class PluginsPage(QWidget):
    message = Signal(str)
    restart_wanted = Signal()

    def __init__(self, seen=None, parent=None):
        """``seen()``: what tells which plugins would serve (extras.suggested)."""
        super().__init__(parent)
        self._seen = seen
        self._start = self._now()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        bar = AppBar("Plugins")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search a plugin")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(self._filter)
        bar.actions.addWidget(self.search)
        root.addWidget(bar)

        inner = QWidget()
        self.col = QVBoxLayout(inner)
        self.col.setContentsMargins(24, 20, 24, 24)
        self.col.setSpacing(16)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        self.wait = QWidget()                    # under the list, which does not move when it comes
        self.wait.setObjectName("Banner")
        self.wait.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        line = QHBoxLayout(self.wait)
        line.setContentsMargins(24, 10, 24, 10)
        line.setSpacing(12)
        line.addWidget(IconLabel("restore", 20))
        line.addWidget(label("Your choice is applied when the application starts again. The open series comes back as it is.", wrap=True), 1)
        self.restart = Button("Restart now", None, "filled")
        self.restart.clicked.connect(self.restart_wanted)
        line.addWidget(self.restart)
        root.addWidget(self.wait)
        self.cards: list[Card] = []
        self.lines: dict[str, Line] = {}         # filled each time the page is shown

    # ------------------------------------------------------------ content
    @staticmethod
    def _now() -> dict:
        own = {n: extras.on(n) for n, m in extras.ALL.items() if extras.is_plugin(n) and not hasattr(m, "EXTERNAL")}
        return {**own, **{f"user_{i}": (e.on, e.info.version, e.loaded or not e.on) for i, e in plugins.ALL.items()}}

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()                           # the printer or the series may have changed

    def _card(self, title: str, subtitle: str | None = None, icon: str | None = None) -> Card:
        card = Card(title, subtitle, icon)
        card.body.setSpacing(4)
        self.col.addWidget(card)
        self.cards.append(card)
        return card

    def refresh(self) -> None:
        while (item := self.col.takeAt(0)) is not None:
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        self.cards, self.lines = [], {}
        advised = extras.suggested(self._seen()) if self._seen is not None else {}
        own = sorted((n for n, m in extras.ALL.items() if extras.is_plugin(n) and not hasattr(m, "EXTERNAL")),
                     key=lambda n: (list(extras.GROUPS).index(extras.ALL[n].GROUP), extras.ALL[n].ORDER))
        if advised:
            card = self._card("Useful for you", "From your printer and the open series.", "star")
            for name in (n for n in own if n in advised):
                self._own(card, name, advised[name])
        self._installed()
        for group, title in extras.GROUPS.items():
            names = [n for n in own if extras.ALL[n].GROUP == group and n not in advised]
            if names:
                card = self._card(title)
                for name in names:
                    self._own(card, name)
        self.nothing = label("No plugin matches.", "Muted")
        self.col.addWidget(self.nothing)
        self.col.addStretch(1)
        self._changed()
        self._filter()

    def _own(self, card: Card, name: str, reason: str = "") -> None:
        m = extras.ALL[name]
        line = Line(m.TITLE, m.TIP, extras.on(name), reason, place=f"feature:{name}")
        line.switch.toggled.connect(lambda on, n=name: self._switch(n, on))
        card.body.addWidget(line)
        self.lines[name] = line

    def _installed(self) -> None:
        card = self._card("Installed by you", "Written by other people, each one under the license of its author. CeleauTech does not check them.", "plugin")
        if plugins.SKIPPED:
            card.body.addWidget(label("They were left out: the last start did not end. Turn off the one you suspect, then start again."
                                      if plugins.SKIPPED == "failed" else "They were left out, as you asked with --no-plugins.", "Warning", wrap=True))
        for ident, ext in plugins.ALL.items():
            i = ext.info
            line = Line(f"{own(i, i.title)}  {i.version}", own(i, i.tip), ext.on, "Trial" if ext.trial else "", raw=True, place=f"plugin:{ident}" if ext.loaded else "")
            if i.author:
                line.texts.addWidget(kept(fill("By {0}. License of the plugin: {1}.", i.author, i.license), "Muted", wrap=True))
            if ext.error:
                line.texts.addWidget(label(ext.error, "Warning", wrap=True))
            if i.link:
                web = Button("", "open", "text")
                web.setToolTip(i.link)
                web.setAccessibleName("Page of the plugin")
                web.clicked.connect(lambda _=False, u=i.link: dialogs.open_url(u))
                line.side.addWidget(web)
            if ext.trial:
                line.switch.hide()
            else:
                out = Button("", "trash", "text")
                out.setToolTip("Remove this plugin")
                out.setAccessibleName("Remove this plugin")
                out.clicked.connect(lambda _=False, k=ident: self._remove(k))
                line.side.addWidget(out)
                line.switch.toggled.connect(lambda on, k=ident: self._switch_user(k, on))
            card.body.addWidget(line)
            self.lines[f"user_{ident}"] = line
        if not plugins.ALL:
            card.body.addWidget(label("None yet.", "Muted"))
        row = QHBoxLayout()
        row.setSpacing(8)
        for text, icon, slot, look in (("Install a plugin…", "plus", self._install, "outlined"), ("Write a plugin…", "edit", self._write, "text")):
            b = Button(text, icon, look)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        card.body.addSpacing(6)
        card.body.addLayout(row)

    def _filter(self, *_args) -> None:
        words = plain(self.search.text()).split()
        for line in self.lines.values():
            line.setVisible(all(w in line.words for w in words))
        for card in self.cards:
            mine = [x for x in self.lines.values() if card.isAncestorOf(x)]
            card.setVisible(not words or any(not x.isHidden() for x in mine))
        self.nothing.setVisible(bool(words) and all(c.isHidden() for c in self.cards))

    def find(self, text: str) -> None:
        self.search.setText(text)

    # ------------------------------------------------------------ changes
    def _changed(self) -> None:
        self.wait.setVisible(self._now() != self._start)

    def _switch(self, name: str, on: bool) -> None:
        try:
            extras.switch(name, on)
        except OSError as exc:
            dialogs.error(self.window(), "Settings not saved", str(exc))
        self._changed()

    def _switch_user(self, ident: str, on: bool) -> None:
        try:
            plugins.switch(ident, on)
        except OSError as exc:
            dialogs.error(self.window(), "Settings not saved", str(exc))
        self._changed()

    def _install(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Install a plugin", "", "Plugins (*.py *.zip)")
        if name:
            self.install(Path(name))

    def install(self, path: Path) -> bool:
        try:
            info = plugins.read(path)
            if f"{info.id}" in extras.ALL:
                raise plugins.PluginError("A plugin of the application already has this ID")
            before = plugins.ALL.get(info.id)
            dlg = AgreeDialog(self.window(), info, before.info.version if before and not before.trial else "")
            dlg.exec()
            if dlg.result_key != "install":
                return False
            plugins.install(path)
        except (plugins.PluginError, OSError) as exc:
            dialogs.error(self.window(), "Plugin not installed", str(exc))
            return False
        self.refresh()
        return True

    def _remove(self, ident: str) -> None:
        title = plugins.ALL[ident].info.title
        if dialogs.ask(self.window(), "Remove this plugin?", f"“{title}” and what it kept on this computer are deleted.",
                       [("cancel", "Cancel", "outlined"), ("remove", "Remove", "filled")], "trash") == "remove":
            try:
                plugins.remove(ident)
            except OSError as exc:
                dialogs.error(self.window(), "Settings not saved", str(exc))
            self.refresh()

    def _write(self) -> None:
        """A first plugin that works, to change; and the guide."""
        name, _ = QFileDialog.getSaveFileName(self, "Write a plugin", tr("my_plugin.py"), "Plugins (*.py)")
        if not name:
            return
        path = Path(name).with_suffix(".py")
        try:
            path.write_text(resources.asset("plugins", "starter.py").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        except OSError as exc:
            dialogs.error(self.window(), "Not saved", str(exc))
            return
        if dialogs.ask(self.window(), "A plugin to start from", f"{path.name} is a small plugin that works. Change it, then install it here. "
                       "The guide explains what a plugin can do.", [("close", "Close", "outlined"), ("guide", "Open the guide", "filled")], "plugin") == "guide":
            open_help("plugins")
