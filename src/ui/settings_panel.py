"""Searchable editor of the slicing settings, for one level (series, plate, object)."""

from __future__ import annotations

import math
import weakref

from PySide6.QtCore import QEvent, QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractButton, QHBoxLayout, QLineEdit, QMenu, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)
from shiboken6 import isValid

import extras
import settings
from slicer import schema
from slicer.schema import PROCESS, SETTINGS
from manual import places
from manual.markdown import slug
from ui import theme
from ui.help_marks import HelpMark, mark
from ui.i18n import plain, tr
from ui.widgets import Button, Combo, Switch, label, repolish


FAVORITES = "Favorites"
#: what most people change, until they choose their own
USUAL = ("layer_height", "seam_position", "wall_count", "top_layers", "bottom_layers", "infill_density", "infill_pattern", "support_enable", "brim_width")
_panels: weakref.WeakSet = weakref.WeakSet()


class Star(QAbstractButton):
    """Puts a setting among the favorites. Without a star, it only shows when the mouse is on the line."""

    def __init__(self, name: str):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(16, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName(f"{FAVORITES}: {name}")
        self.near = False
        self.toggled.connect(self._told)
        self._told(False)

    def _told(self, on: bool) -> None:
        self.setToolTip("Remove from the favorites" if on else "Add to the favorites")

    def set_near(self, on: bool) -> None:
        self.near = on
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if not (self.isChecked() or self.near):
            return
        t, p = theme.tokens(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        points = [QPointF(8 + r * math.sin(k * math.pi / 5), 10.4 - r * math.cos(k * math.pi / 5)) for k in range(10) for r in [6.6 if k % 2 == 0 else 2.9]]
        p.setPen(QPen(QColor(t.fg if self.isChecked() or self.underMouse() else t.outline), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor(t.fg) if self.isChecked() else Qt.BrushStyle.NoBrush)
        p.drawPolygon(QPolygonF(points))
        p.end()


class _NoWheel(QObject):
    """The wheel scrolls the panel instead of changing a value under the cursor."""

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.Type.Wheel and not obj.hasFocus():
            event.ignore()
            return True
        return False


def combo(options) -> Combo:
    box = Combo()
    for value, text in options:
        box.addItem(text, value)
    return box


def shown(s, value) -> str:
    """Text of a value in its field; an automatic width reads "auto"."""
    if s.tip.startswith("0 = automatic") and value == 0:
        return "auto"
    return f"{value:g}" if isinstance(value, float) else str(value)


class SettingsPanel(QWidget):
    edited = Signal(str, object)      # key, value (already validated)
    reset = Signal(str)
    invalid = Signal(str)
    plugin_wanted = Signal(str)       # what was searched: a plugin that is off has it

    def __init__(self, scopes=(PROCESS,), per_object: bool = False, parent=None, pages=None, only=None):
        super().__init__(parent)
        self.setObjectName("Compact")
        self._filter = _NoWheel(self)
        self._list = [s for s in SETTINGS if s.scope in scopes and (s.per_object or not per_object)
                      and (pages is None or s.page in pages) and not s.hidden and (only is None or only(s))]
        self.rows: dict[str, tuple] = {}
        self._values: dict[str, tuple] = {}
        self._advanced = False
        self._several = False                 # the series has several filaments
        self._wanted = None
        self._texts: dict[str, str] = {}
        self.stars: dict[str, Star] = {}
        self._near: tuple[Star, QWidget] | None = None
        self._still = QTimer(self)               # the frame of the help takes the mouse from the line on Windows: Leave is not enough to say that it left
        self._still.setInterval(150)
        self._still.timeout.connect(self._still_near)
        self._heads: list[QWidget] = []
        self._on = {name for name in extras.ALL if extras.on(name)}
        self._off = {k for name in extras.ALL if not extras.on(name) for k in extras.setting_keys(name)}    # turned off by the user
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search a setting")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_filter)
        head.addWidget(self.search, 1)
        head.addWidget(label("Advanced", "CardSubtitle"))
        self.advanced = Switch(False)
        self.advanced.setAccessibleName("Show the advanced settings")
        self.advanced.toggled.connect(self._toggle_advanced)
        head.addWidget(self.advanced)
        col.addLayout(head)

        self.pages = list(dict.fromkeys(s.page for s in self._list))
        self.starred = PROCESS in scopes and pages is None and only is None        # the everyday settings have a tab of their own
        self.page = FAVORITES if self.starred else self.pages[0]
        self._tabs: dict[str, QPushButton] = {}
        if len(self.pages) > 1:
            tabs = QHBoxLayout()
            tabs.setSpacing(0)
            for name in ([FAVORITES] if self.starred else []) + self.pages:
                b = QPushButton(name)
                b.setObjectName("Tab")
                b.setCheckable(True)
                b.setAutoExclusive(True)
                b.setChecked(name == self.page)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda _=False, n=name: self.show_page(n))
                mark(b, places.TABS.get(name, ""))
                self._tabs[name] = b
                tabs.addWidget(b, 1)
            col.addLayout(tabs)

        inner = QWidget()
        self._col = QVBoxLayout(inner)
        self._col.setContentsMargins(0, 4, 6, 12)
        self._col.setSpacing(12)
        self._groups: list[tuple] = []
        for page in self.pages:
            for group in dict.fromkeys(s.group for s in self._list if s.page == page):
                self._add_group(page, group)
        self.nothing = label("No setting matches.", "Muted")
        self._col.addWidget(self.nothing)
        self.no_star = label("No favorite yet. In another tab, put the mouse on a setting and click its star.", "Muted", wrap=True)
        self._col.addWidget(self.no_star)
        self.usual = Button("Put the usual ones back", None, "outlined")
        self.usual.clicked.connect(lambda: self._keep_stars(list(USUAL)))
        self._col.addWidget(self.usual, 0, Qt.AlignmentFlag.AlignLeft)
        self.elsewhere = QWidget()
        far = QVBoxLayout(self.elsewhere)
        far.setContentsMargins(0, 0, 0, 0)
        far.setSpacing(6)
        far.addWidget(label("In a plugin that is off:", "Muted"))
        self.far_button = Button("", "plugin", "outlined")
        self.far_button.setProperty("raw", True)
        self.far_button.clicked.connect(lambda: self.plugin_wanted.emit(self.search.text()))
        far.addWidget(self.far_button, 0, Qt.AlignmentFlag.AlignLeft)
        self._col.addWidget(self.elsewhere)
        self._col.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(inner)
        col.addWidget(area, 1)
        self.set_several(False)
        if self.starred:
            _panels.add(self)
        self._show_stars()

    # ------------------------------------------------------------ favorites
    @staticmethod
    def favorites() -> list[str]:
        kept = settings.load_favorites()
        return list(USUAL) if kept is None else kept

    def star(self, key: str, on: bool) -> None:
        now = [k for k in self.favorites() if k != key]
        self._keep_stars(now + [key] if on else now)

    def _keep_stars(self, keys: list[str]) -> None:
        try:
            settings.save_favorites(keys)
        except OSError as exc:
            self.invalid.emit(str(exc))
        for p in list(_panels):
            if isValid(p):                       # not one of a window that was closed
                p._show_stars()

    def _show_stars(self) -> None:
        self._favorites = set(self.favorites()) if self.starred else set()
        for key, star in self.stars.items():
            star.blockSignals(True)
            star.setChecked(key in self._favorites)
            star.blockSignals(False)
            star._told(star.isChecked())
            star.update()
        self._apply_filter()

    def _star_menu(self, key: str, at) -> None:
        on, menu = key in self._favorites, QMenu(self)
        menu.addAction("Remove from the favorites" if on else "Add to the favorites", lambda: self.star(key, not on))
        menu.exec(at)

    def _add_group(self, page: str, group: str) -> None:
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        top = QWidget()
        head = QHBoxLayout(top)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)
        head.addWidget(label(group, "GroupTitle"))
        if place := places.TABS.get(page):
            head.addWidget(HelpMark(f"{place}#{slug(tr(group))}"))
        head.addStretch(1)
        self._heads.append(top)
        col.addWidget(top)
        members = []
        for s in self._list:
            if s.page == page and s.group == group:
                line, editor, undo = self._row(s)
                self.rows[s.key] = (s, line, editor, undo)
                col.addWidget(line)
                members.append(s.key)
        self._groups.append((page, box, members))
        self._col.addWidget(box)

    def _row(self, s) -> tuple[QWidget, QWidget, Button]:
        line = QWidget()
        outer = QVBoxLayout(line)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(6)
        outer.addLayout(row)
        name = label(s.label, wrap=True)
        tip = s.tip + ("\n" if s.tip else "") + s.key
        name.setToolTip(tip)
        if self.starred:
            star = self.stars[s.key] = Star(s.label)
            star.clicked.connect(lambda on, k=s.key: self.star(k, on))
            row.setSpacing(4)
            row.addWidget(star)
            line.setProperty("star", s.key)
            line.installEventFilter(self)
        row.addWidget(name, 1)
        undo = Button("", "undo", "mini")
        undo.setToolTip("Back to the inherited value")
        undo.setAccessibleName(f"Reset {s.label}")
        undo.clicked.connect(lambda _=False, k=s.key: self.reset.emit(k))
        keep = undo.sizePolicy()
        keep.setRetainSizeWhenHidden(True)
        undo.setSizePolicy(keep)
        undo.hide()
        if s.multiline:
            w = QPlainTextEdit()
            w.setFont(theme.mono_font(12))
            w.setFixedHeight(130)
            w.installEventFilter(self)
            w.setProperty("setting", s.key)
            outer.addWidget(w)
        elif s.kind == "bool":
            w = Switch(False)
            w.clicked.connect(lambda on, k=s.key: self.edited.emit(k, bool(on)))
            row.addWidget(w)
        elif s.kind == "choice":
            w = combo(s.choices)
            w.setFixedWidth(136)
            w.installEventFilter(self._filter)
            w.activated.connect(lambda _i, k=s.key, b=w: self.edited.emit(k, b.currentData()))
            row.addWidget(w)
        else:
            text = s.kind == "text"
            w = QLineEdit()
            w.setFixedWidth(136 if text else 74)
            w.setAlignment(Qt.AlignmentFlag.AlignLeft if text else Qt.AlignmentFlag.AlignRight)
            w.editingFinished.connect(lambda k=s.key: self._text_edited(k))
            row.addWidget(w)
            if not text:
                unit = label(s.unit, "CardSubtitle")
                unit.setFixedWidth(44 if self.starred else 56)
                row.addWidget(unit)
        w.setToolTip(tip)
        w.setAccessibleName(s.label)
        for part in (name, w):
            mark(part, f"setting:{s.key}")
        row.addWidget(undo)
        return line, w, undo

    def _show_near(self, star: Star | None, line: QWidget | None) -> None:
        if self._near is not None and isValid(self._near[0]):
            self._near[0].set_near(False)
        self._near = None if star is None else (star, line)
        if star is None:
            self._still.stop()
        else:
            star.set_near(True)
            self._still.start()

    def _still_near(self) -> None:
        line = self._near[1] if self._near is not None else None
        if line is None or not isValid(line) or not line.isVisible() or not line.rect().contains(line.mapFromGlobal(QCursor.pos())):
            self._show_near(None, None)

    def eventFilter(self, obj, event):  # noqa: N802
        if key := obj.property("star"):
            if event.type() == QEvent.Type.Enter:
                self._show_near(self.stars[key], obj)
            elif event.type() == QEvent.Type.ContextMenu:
                self._star_menu(key, event.globalPos())
                return True
            return False
        if event.type() == QEvent.Type.FocusOut and obj.property("setting"):
            key = obj.property("setting")
            if key in self._values and obj.toPlainText() != self._values[key][0]:
                self.edited.emit(key, obj.toPlainText())
        return False

    # ------------------------------------------------------------ values
    def set_values(self, getter) -> None:
        """``getter(key)`` -> (value, changed at this level)."""
        again = False
        for key, (s, _line, box, undo) in self.rows.items():
            value, changed = getter(key)
            if self._values.get(key) == (value, changed) and not box.property("invalid"):
                continue
            self._values[key] = (value, changed)
            again |= key in self._off
            box.blockSignals(True)
            if s.kind == "bool":
                box.setChecked(value)
            elif s.kind == "choice":
                box.setCurrentIndex(box.findData(value))
            elif s.multiline:
                box.setPlainText(value)
            else:
                box.setText(shown(s, value))
            box.blockSignals(False)
            undo.setVisible(changed)
            box.setProperty("invalid", False)
            box.setProperty("changed", changed)
            if s.kind not in ("bool",):
                repolish(box)
        if again:
            self._apply_filter()

    def _text_edited(self, key: str) -> None:
        s, _line, box, _undo = self.rows[key]
        text = box.text().strip()
        if key not in self._values or text == shown(s, self._values[key][0]):
            return
        if shown(s, 0) == "auto" and text.lower() in ("auto", ""):
            text = "0"
        try:
            value = schema.coerce(key, text if s.kind == "text" else text.replace(",", "."))
        except ValueError as exc:
            box.setProperty("invalid", True)
            repolish(box)
            self.invalid.emit(str(exc))
            return
        self.edited.emit(key, value)
        if self._values[key][0] == value:       # 0.20 typed over 0.2: shows the clean form
            box.setText(shown(s, value))

    # ------------------------------------------------------------ filter
    def show_page(self, name: str) -> None:
        self.page = name
        self._tabs[name].setChecked(True)
        self.search.clear()
        self._apply_filter()

    def set_several(self, on: bool) -> None:
        """The settings of the multi-filament prints only show when they do something."""
        if schema.FILAMENTS in self._tabs:
            self._tabs[schema.FILAMENTS].setVisible(on)
            if not on and self.page == schema.FILAMENTS:
                self.show_page(next(iter(self._tabs)))
        if on != self._several:
            self._several = on
            self._apply_filter()

    def show_only(self, wanted) -> None:
        """``wanted(setting)`` tells the settings that do something here; None: all of them."""
        if wanted is not self._wanted:
            self._wanted = wanted
            self._apply_filter()

    def _toggle_advanced(self, on: bool) -> None:
        self._advanced = on
        self._apply_filter()

    def _apply_filter(self, *_args) -> None:
        words = plain(self.search.text()).split()
        stars = not words and self.page == FAVORITES
        for head in self._heads:
            head.setVisible(not stars)
        self._col.setSpacing(6 if stars else 12)
        found = False
        for page, box, members in self._groups:
            any_ = False
            for key in members:
                s, line, _box, _undo = self.rows[key]
                on = (all(x in self._words(s) for x in words) if words else key in self._favorites if stars else page == self.page and (self._advanced or not s.advanced)) and (
                    self._several or key not in schema.MULTI_KEYS) and (key not in self._off or self._values.get(key, (s.default,))[0] != s.default) and (
                    self._wanted is None or self._wanted(s))
                line.setVisible(on)
                any_ |= on
            box.setVisible(any_)
            found |= any_
        off = [m for name, m in extras.ALL.items() if words and name not in self._on and all(
            x in plain(f"{m.TITLE} {tr(m.TITLE)} {m.TIP} {tr(m.TIP)}") for x in words)]
        self.nothing.setVisible(not found and not off and not stars)
        self.no_star.setVisible(stars and not found)
        self.usual.setVisible(stars and not found)
        self.elsewhere.setVisible(bool(off))
        if off:
            name = tr(off[0].TITLE)
            self.far_button.setText((name if len(name) < 30 else f"{name[:28].rstrip()}…") if len(off) == 1 else f"{len(off)} plugins")

    def _words(self, s) -> str:
        """What a setting is found by, in the language of the user and in English."""
        if s.key not in self._texts:
            self._texts[s.key] = plain(" ".join((s.label, tr(s.label), s.key.replace("_", " "), s.group, tr(s.group), s.tip, tr(s.tip))))
        return self._texts[s.key]
