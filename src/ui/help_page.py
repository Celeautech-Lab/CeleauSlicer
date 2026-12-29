"""The documentation inside the application: contents, search, pages. Without a connection."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QImage, QKeySequence, QShortcut, QTextDocument
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QStackedWidget, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

import app_info
import extras
import manual
import resources
from manual import markdown, status
from ui import dialogs, i18n, theme
from ui.i18n import tr
from ui.widgets import AppBar, Button, label

HOME = "index"
ROLE = Qt.ItemDataRole.UserRole


class Reader(QTextBrowser):
    """A page. The pictures take the width that there is."""

    followed = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("HelpReader")
        self.setProperty("raw", True)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(lambda url: self.followed.emit(url.toString()))
        self.document().setDocumentMargin(26)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def loadResource(self, kind, url):  # noqa: N802
        """Pictures of the documentation only: nothing is ever read from the network."""
        if kind == QTextDocument.ResourceType.ImageResource.value or kind == QTextDocument.ResourceType.ImageResource:
            name = Path(url.path()).name
            image = QImage(str(resources.bundle_root() / "media" / name))
            wide = min(860, max(200, self.viewport().width() - 72))
            if not image.isNull() and image.width() > wide:
                image = image.scaledToWidth(wide, Qt.TransformationMode.SmoothTransformation)
            return image
        return None


class HelpView(QWidget):
    """Contents or results on the left, the page on the right."""

    moved = Signal(str)                 # page that is shown

    def __init__(self, parent: QWidget | None = None, narrow: bool = False):
        super().__init__(parent)
        self._back: list[str] = []
        self._next: list[str] = []
        self.now = ""
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        side = QWidget()
        side.setObjectName("HelpSide")
        side.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        side.setFixedWidth(250 if narrow else 320)
        col = QVBoxLayout(side)
        col.setContentsMargins(16, 16, 12, 12)
        col.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search the help")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search the help")
        self.search.textChanged.connect(self._search)
        self.search.installEventFilter(self)
        col.addWidget(self.search)
        self.left = QStackedWidget()
        self.tree = QTreeWidget()
        self.tree.setObjectName("HelpTree")
        self.tree.setHeaderHidden(True)
        self.tree.setProperty("raw", True)
        self.tree.setIndentation(14)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tree.itemClicked.connect(self._picked)
        self.tree.itemActivated.connect(self._picked)
        self.results = QListWidget()
        self.results.setObjectName("HelpResults")
        self.results.setProperty("raw", True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.itemClicked.connect(self._chosen)
        self.results.itemActivated.connect(self._chosen)
        self.left.addWidget(self.tree)
        self.left.addWidget(self.results)
        col.addWidget(self.left, 1)
        self.none = label("Nothing found. Try another word, or fewer.", "Muted", wrap=True)
        self.none.hide()
        col.addWidget(self.none)
        row.addWidget(side)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(16, 10, 16, 4)
        bar.setSpacing(4)
        self.back_btn, self.next_btn = Button("", "back", "mini"), Button("", "forward", "mini")
        for b, tip, slot in ((self.back_btn, "Page before (Alt+Left)", self.back), (self.next_btn, "Page after (Alt+Right)", self.forward)):
            b.setToolTip(tip)
            b.setAccessibleName(tip.split(" (")[0])
            b.clicked.connect(lambda _=False, s=slot: s())
            bar.addWidget(b)
        self.home_btn = Button("Contents", None, "small")
        self.home_btn.clicked.connect(lambda: self.show_page(HOME))
        bar.addWidget(self.home_btn)
        bar.addStretch(1)
        self.web_btn = Button("Open in the browser", "open", "small")
        self.web_btn.clicked.connect(self._web)
        bar.addWidget(self.web_btn)
        right.addLayout(bar)
        self.reader = Reader()
        self.reader.followed.connect(self.follow)
        right.addWidget(self.reader, 1)
        row.addLayout(right, 1)
        for keys, slot in (("Alt+Left", self.back), ("Alt+Right", self.forward), ("Ctrl+F", self.search.setFocus)):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)
        theme.manager().changed.connect(lambda *_: self._draw())
        self._items: dict[str, QTreeWidgetItem] = {}
        self._fill()

    # ------------------------------------------------------------ contents
    @staticmethod
    def language() -> str:
        return i18n.language

    def pages(self) -> dict[str, manual.Page]:
        return manual.pages(self.language())

    def _fill(self) -> None:
        self.tree.clear()
        self._items.clear()
        pages = self.pages()
        for title, idents in manual.contents():
            top = QTreeWidgetItem([tr(title)])
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            self.tree.addTopLevelItem(top)
            for ident in idents:
                item = QTreeWidgetItem([pages[ident].title])
                item.setData(0, ROLE, ident)
                item.setToolTip(0, pages[ident].title)
                top.addChild(item)
                self._items[ident] = item
        self.tree.topLevelItem(0).setExpanded(True)

    def refresh(self) -> None:
        """The plugins changed."""
        manual.forget()
        self._fill()
        if self.now:
            self._draw()

    def _picked(self, item, _column=0) -> None:
        if ident := item.data(0, ROLE):
            self.show_page(ident)
        else:
            item.setExpanded(not item.isExpanded())

    # ------------------------------------------------------------ search
    def _search(self, text: str) -> None:
        words = text.strip()
        self.left.setCurrentWidget(self.results if words else self.tree)
        self.results.clear()
        hits = manual.search(words, self.language()) if words else []
        for hit in hits:
            about = hit.about if len(hit.about) < 110 else hit.about[:108].rsplit(" ", 1)[0] + "…"
            item = QListWidgetItem()
            item.setData(ROLE, f"{hit.page}#{hit.anchor}" if hit.anchor else hit.page)
            box = QWidget()
            box.setObjectName("HelpHit")
            box.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            col = QVBoxLayout(box)
            col.setContentsMargins(8, 7, 8, 7)
            col.setSpacing(1)
            for content, look in ((hit.title, "Strong"), (tr(hit.kind), "HelpKind"), (about, "CardSubtitle")):
                line = label("", look, wrap=True)
                line.setProperty("raw", True)
                line.setTextFormat(Qt.TextFormat.PlainText)
                line.setText(content)
                col.addWidget(line)
            wide = self.left.width() - 26
            item.setSizeHint(QSize(wide, col.heightForWidth(wide)))
            item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{hit.title}, {tr(hit.kind)}")
            self.results.addItem(item)
            self.results.setItemWidget(item, box)
        if hits:
            self.results.setCurrentRow(0)
        self.none.setVisible(bool(words) and not hits)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        """In the search: the arrows choose a result, Enter opens it."""
        if obj is self.search and event.type() == QEvent.Type.KeyPress and self.results.count():
            step = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1}.get(event.key())
            if step:
                self.results.setCurrentRow(min(max(self.results.currentRow() + step, 0), self.results.count() - 1))
                return True
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._chosen(self.results.currentItem())
                return True
        return super().eventFilter(obj, event)

    def _chosen(self, item) -> None:
        if item is not None:
            self.show_page(item.data(ROLE))

    def find(self, text: str) -> None:
        self.search.setText(text)
        self.search.setFocus()

    # ------------------------------------------------------------ pages
    def show_page(self, place: str, remember: bool = True) -> None:
        """``place``: see manual.find; ``page#title`` as well."""
        page, anchor = manual.find(place)
        if page != HOME and page not in self.pages():
            page, anchor = HOME, ""
        now = f"{page}#{anchor}" if anchor else page
        if remember and self.now and now != self.now:
            self._back.append(self.now)
            self._next.clear()
        self.now = now
        self._draw()
        self.moved.emit(page)

    def _go(self, one: list, other: list) -> None:
        if one:
            other.append(self.now)
            self.show_page(one.pop(), remember=False)

    def back(self) -> None:
        self._go(self._back, self._next)

    def forward(self) -> None:
        self._go(self._next, self._back)

    def _head(self, p: manual.Page) -> str:
        short, long, _good = status.words(p.id)
        if p.author:
            note, short = markdown.inline(html_free(f"{tr('Written by')} {p.author}")), tr("Not checked by CeleauTech")
            long = tr("The author of the plugin wrote this page.")
        else:
            note = tr("A plugin: off until you turn it on in the Plugins page.") if p.plugin else tr("Always there.") if p.plugin is False and p.kind == manual.FUNCTION else ""
            if p.plugin and extras.on(p.id):
                note = tr("A plugin: it is on.")
        out = [f'<p class="path"><a href="index.md">{markdown.inline(tr("Documentation"))}</a> &nbsp;›&nbsp; {markdown.inline(tr(p.group))}</p>',
               f"<h1>{markdown.inline(p.title)}</h1>", f'<p class="lead">{markdown.inline(p.lead)}</p>']
        if short:
            out.append(f'<table class="box" cellspacing="0" cellpadding="10" width="100%"><tr><td><b>{markdown.inline(tr(short))}.</b> {markdown.inline(tr(long))}</td></tr></table>')
        if note:
            out.append(f'<p class="note">{note}</p>')
        return "".join(out)

    def _draw(self) -> None:
        if not self.now:
            return
        ident, _, anchor = self.now.partition("#")
        if ident == HOME:
            try:
                body = markdown.body((manual.folder(self.language()) / "index.md").read_text(encoding="utf-8"))
            except OSError:
                body = f"<h1>{tr('Documentation')}</h1>"
        else:
            p = self.pages()[ident]
            body = self._head(p) + markdown.body(p.body)
        self.reader.document().setDefaultStyleSheet(markdown.style(theme.tokens()))
        self.reader.setHtml(f"<html><body>{body}</body></html>")
        if anchor:
            self.reader.scrollToAnchor(anchor)
        self.back_btn.setEnabled(bool(self._back))
        self.next_btn.setEnabled(bool(self._next))
        self.web_btn.setVisible(not ident.startswith("user_"))
        item = self._items.get(ident)
        self.tree.setCurrentItem(item)
        if item is not None:
            item.parent().setExpanded(True)
            self.tree.scrollToItem(item)

    def follow(self, link: str) -> None:
        """A link of a page: another page here, or something on the web in the browser."""
        if link.startswith(("https://", "http://", "mailto:")):
            dialogs.open_url(link)
        elif link.startswith("#"):
            self.show_page(f"{self.now.partition('#')[0]}{link}")
        elif m := re.fullmatch(r"([\w-]+)\.md(#[\w-]+)?", link):
            self.show_page(m[1] + (m[2] or ""))
        else:                               # a file of the repository
            parts = [x for x in (Path("docs") / self.language() / link).as_posix().split("/")]
            clean: list[str] = []
            for x in parts:
                clean.pop() if x == ".." and clean else clean.append(x)
            dialogs.open_url(f"{app_info.SOURCE_URL}/blob/main/{'/'.join(clean)}")

    def _web(self) -> None:
        page = (self.now or HOME).partition("#")[0]
        dialogs.open_url(f"{app_info.SOURCE_URL}/blob/main/docs/{self.language()}/{page}.md")

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.now and "<img" in self.reader.document().toHtml()[:200_000] and event.size().width() != event.oldSize().width():
            at = self.reader.verticalScrollBar().value()
            self._draw()
            self.reader.verticalScrollBar().setValue(at)


def html_free(text: str) -> str:
    return re.sub(r"[<>`*\[\]]", "", text)


class HelpPage(QWidget):
    message = Signal(str)
    tour_wanted = Signal()

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        bar = AppBar("Help")
        self.tour_btn = Button("Guided tour", "star", "outlined")
        self.tour_btn.setToolTip("Shows the way in the window, from the printer to the file to print")
        self.tour_btn.clicked.connect(self.tour_wanted)
        bar.actions.addWidget(self.tour_btn)
        root.addWidget(bar)
        self.view = HelpView()
        root.addWidget(self.view, 1)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self.view.now:
            self.view.show_page(HOME)
        self.view.search.setFocus()


class HelpWindow(QDialog):
    """Over a window that waits for an answer: it stays as it is."""

    def __init__(self, parent: QWidget, place: str):
        super().__init__(parent)
        self.setWindowTitle(f"{tr('Help')} — {app_info.NAME}")
        self.setModal(False)
        self.resize(960, 640)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        self.view = HelpView(self, narrow=True)
        col.addWidget(self.view)
        self.view.show_page(place)

