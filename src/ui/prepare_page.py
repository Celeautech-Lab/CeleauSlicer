"""Prepare: place the models on the plates and set how they are printed."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QMenu, QProgressBar, QPushButton, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

import extras
import settings
import share
from manual.places import feature
from slicer import bench, mesh_io, multi, profiles, solids
from slicer.project import KINDS
from slicer.schema import FILAMENT, PRINTER, PROCESS
from ui import dialogs, theme
from ui import share_dialog
from ui.bench_dialog import BenchDialog, ResultDialog
from ui.changes_dialog import ChangesDialog
from ui.filaments_box import FilamentsBox, Swatch, color_menu, fill_combo, swatch
from ui.help_marks import PROPERTY, mark
from ui import i18n
from ui.i18n import tr
from ui.plates_bar import PlatesBar
from ui.materials_dialog import MaterialsDialog
from ui.printer_dialog import PrinterDialog
from ui.settings_bar import SettingsBar
from ui.settings_panel import SettingsPanel, _NoWheel
from ui.simple_panel import SimplePanel
from ui.transition_page import ask_name
from ui.viewport import TOWER, PlateView
from ui.widgets import AppBar, Button, Combo, Pill, Segmented, label
from ui.workspace import Workspace

NEW_PRINTER = "\0new"                 # entry of the list that is not a profile
LIBRARY = "\0library"
MODEL_FILTER = "3D models (*.stl *.3mf *.obj *.step *.stp);;All files (*)"
SCOPE_TITLES = {PRINTER: "Printer", FILAMENT: "Filament", PROCESS: "Process"}


#: tools of the view, by what they need: nothing, a part on the plate, a selection
TOOLS = (("add", "arrange", "fit", "bench"), ("paint", "volume"), ("orient", "flat", "rotate", "mirror", "copy", "trash"))
TALL = 900                            # px: under this height, the profiles take one line


class Fold(QPushButton):
    """Line that shows or hides what is under it; closed, it says what it hides."""

    def __init__(self, text: str):
        super().__init__()
        self.setObjectName("Fold")
        self.setProperty("raw", True)
        self.setCheckable(True)                  # checked = open
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._title, self._short = text, ""
        self.setAccessibleName(text)

    def show_short(self, text: str) -> None:
        self._short = text
        self.setToolTip("" if self.isChecked() else text)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        t, p = theme.tokens(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, font = self.isChecked(), QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Bold if on else QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor(t.fg))
        text = tr(self._title) if on else self._short
        p.drawText(self.rect().adjusted(11, 0, -30, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, self.width() - 42))
        x, y, s = self.width() - 17.0, self.height() / 2, -1 if on else 1
        p.setPen(QPen(QColor(t.fg), 1.6))
        p.drawPolyline([QPointF(x - 4, y - 2 * s), QPointF(x, y + 2 * s), QPointF(x + 4, y - 2 * s)])
        p.end()


class PreparePage(QWidget):
    message = Signal(str)
    slice_requested = Signal()
    export_requested = Signal()
    import_requested = Signal()
    simple_wanted = Signal(bool)             # simple mode, or all the settings
    share_wanted = Signal(object)            # file of profiles to import, None to choose one

    def __init__(self, ws: Workspace, parent=None):
        super().__init__(parent)
        self.ws = ws
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.bar = AppBar("Prepare")
        self.undo_btn = self._icon("undo", "Undo (Ctrl+Z)", ws.undo)
        self.redo_btn = self._icon("redo", "Redo (Ctrl+Shift+Z)", ws.redo)
        self.mode_btn = Button("Simple mode", "star", "text")
        self.mode_btn.clicked.connect(lambda: self.simple_wanted.emit(not self.simple.on))
        mark(self.mode_btn, "simple-mode")
        for b in (self.undo_btn, self.redo_btn):
            mark(b, "window")
        self.bar.actions.addWidget(self.mode_btn)
        self.bar.actions.addWidget(self.undo_btn)
        self.bar.actions.addWidget(self.redo_btn)
        self.more = Button("More", None, "text")     # tools of the features of src/extras
        self._tools: dict[str, list] = {"part": [], "plate": [], "other": []}
        self.more_menu = QMenu(self.more)
        self.more.setMenu(self.more_menu)
        mark(self.more_menu, "index")
        self.more.hide()
        self.bar.actions.addWidget(self.more)
        root.addWidget(self.bar)

        middle = QHBoxLayout()
        middle.setSpacing(0)
        root.addLayout(middle, 1)
        left = QVBoxLayout()
        left.setSpacing(0)
        middle.addLayout(left, 1)

        # ---- 3D view and its toolbar
        self.view = PlateView()
        left.addWidget(self.view, 1)
        self.tools = QFrame(self.view)
        self.tools.setObjectName("Overlay")
        t = QVBoxLayout(self.tools)
        t.setContentsMargins(5, 5, 5, 5)
        t.setSpacing(2)
        self.tool: dict[str, Button] = {}
        for name, icon, tip, slot in (
            ("add", "plus", "Add models: STL, 3MF, OBJ, STEP (Ctrl+I)", self.add_models),
            ("arrange", "arrange", "Arrange the plate (A)", ws.arrange),
            ("orient", "orient", "Auto-orient the selection", self.auto_orient),
            ("flat", "flat", "Lay on face: click a face (F)", self._toggle_pick),
            ("paint", "brush", "Paint the supports, the seam and the colors (P)", self._toggle_paint),
            ("rotate", "rotate", "Rotate the selection by 90° around Z", lambda: self.rotate(2, 90)),
            ("mirror", "mirror", "Mirror the selection along X", self.mirror),
            ("copy", "copy", "Add a copy (Ctrl+D)", self.duplicate),
            ("volume", "storage", "Add a volume: negative, support blocker or enforcer, infill zone", self._show_volumes),
            ("trash", "trash", "Delete the selection (Del)", ws.delete_selection),
            ("bench", "bench", "Test benches: temperature, overhangs, any two settings", self.test_bench),
            ("fit", "fit", "Whole bed (0)", self.view.home),
        ):
            self.tool[name] = mark(self._icon(icon, tip, slot, "tool"),
                                   {"paint": "brush", "volume": "brush", "bench": "benches", "fit": "window"}.get(name, "models"))
        self._tool_lines: list[QFrame] = []
        for names in TOOLS:
            if names is not TOOLS[0]:
                line = QFrame()
                line.setObjectName("ToolLine")
                line.setFixedHeight(1)
                t.addSpacing(2)
                t.addWidget(line)
                t.addSpacing(2)
                self._tool_lines.append(line)
            for name in names:
                t.addWidget(self.tool[name])
        self.tool["flat"].setCheckable(True)
        self.tool["paint"].setCheckable(True)
        self.brush = QFrame(self.view)
        self.brush.setObjectName("Overlay")
        b = QHBoxLayout(self.brush)
        b.setContentsMargins(12, 8, 8, 8)
        b.setSpacing(10)
        self.brush_mode = Segmented([("force", "Support"), ("block", "No support"), ("seam", "Seam"), ("color", "Color"), ("erase", "Erase")], "force")
        self.brush_mode.changed.connect(self._brush_mode)
        b.addWidget(self.brush_mode)
        self.brush.hide()
        self.palette = QFrame(self.view)         # second line of the brush: filament, size
        self.palette.setObjectName("Overlay")
        c = QHBoxLayout(self.palette)
        c.setContentsMargins(12, 8, 12, 8)
        c.setSpacing(6)
        self.color_tool = Segmented([("brush", "Brush"), ("face", "Whole face"), ("band", "Height band")], "brush")
        c.addWidget(self.color_tool)
        self.dots = QHBoxLayout()
        self.dots.setSpacing(2)
        c.addLayout(self.dots)
        c.addWidget(label("Size", "CardSubtitle"))
        self.brush_size = QSlider(Qt.Orientation.Horizontal)
        self.brush_size.setRange(5, 200)
        self.brush_size.setValue(30)
        self.brush_size.setFixedWidth(110)
        self.brush_size.setAccessibleName("Brush radius")
        c.addWidget(self.brush_size)
        self.brush_text = label("3 mm")
        self.brush_text.setFixedWidth(56)
        self.brush_size.valueChanged.connect(lambda v: self.brush_text.setText(f"{v / 10:g} mm"))
        c.addWidget(self.brush_text)
        clear = Button("Clear", None, "text")
        clear.setToolTip("Remove all the paint of this plate")
        clear.clicked.connect(self._clear_paint)
        c.addWidget(clear)
        self.ink = 1                             # filament of the brush, -1 = back to the one of the object
        self.palette.hide()
        self.problem = Pill("")
        self.problem.setParent(self.view)
        self.problem.setProperty("over", "true")
        self.problem.setProperty("raw", True)      # the text and the count of the others
        self.problem.hide()
        self.best_btn = Button("Best of the bench…", "bench", "filled", self.view)
        self.best_btn.setToolTip("Once printed: click the best one, its value goes in the profile")
        self.best_btn.clicked.connect(self.best_of_bench)
        self.best_btn.hide()
        self.empty = QFrame(self.view)
        self.empty.setObjectName("Overlay")
        e = QVBoxLayout(self.empty)
        e.setContentsMargins(24, 20, 24, 20)
        e.setSpacing(10)
        for text, style in (("This plate is empty", "EmptyTitle"), ("Drop models here: STL, 3MF, OBJ or STEP.", "Muted")):
            lab = label(text, style)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            e.addWidget(lab)
        add = Button("Add models", "plus", "filled")
        add.clicked.connect(self.add_models)
        e.addWidget(add, 0, Qt.AlignmentFlag.AlignCenter)
        self.no_gl = label("The 3D view needs OpenGL 3.3, which this computer does not provide. "
                           "Import, settings and slicing still work.", "Muted", wrap=True)
        self.no_gl.setParent(self.view)
        self.no_gl.hide()

        self.plates = PlatesBar(ws)
        self.plates.rename.connect(self.rename_plate)
        self.plates.bench.connect(self.test_bench)
        self.plates.best.connect(self.best_of_bench)
        left.addWidget(self.plates)

        # ---- right panel
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setFixedWidth(372)
        p = QVBoxLayout(panel)
        p.setContentsMargins(16, 14, 14, 12)
        p.setSpacing(10)
        self.presets: dict[str, Combo] = {}
        self._expert: list[QWidget] = []         # hidden in simple mode
        self.fold = Fold("Printer, filament and profile")
        self.fold.clicked.connect(self._fold_clicked)
        p.addWidget(self.fold)
        self.profiles_box = QWidget()
        grid = QGridLayout(self.profiles_box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        wheel = _NoWheel(self)
        self.filaments = FilamentsBox(ws)
        self.filaments.edit.connect(lambda n: self.edit_scope(FILAMENT, n))
        self.filaments.library.connect(self.material_library)
        self.filaments.changer.connect(self.filament_changes)
        grid.addWidget(self.filaments, 2, 0, 1, 4)
        for r, scope in ((0, PRINTER), (1, FILAMENT), (3, PROCESS)):
            box = Combo()
            box.setAccessibleName(f"{SCOPE_TITLES[scope]} profile")
            box.setMinimumWidth(80)
            box.setMaxVisibleItems(24)
            box.installEventFilter(wheel)
            box.activated.connect(lambda _i, s=scope, b=box: self._choose(s, b.currentData()))
            place = "printer" if scope == PRINTER else "profiles"
            edit = mark(self._icon("edit", f"Edit the {SCOPE_TITLES[scope].lower()} settings", lambda _=False, s=scope: self.edit_scope(s), "mini"), place)
            save = mark(self._icon("save", "Save as a profile, or delete a profile", None, "mini"), place)
            menu = QMenu(save)
            if scope == PRINTER:
                menu.addAction("New printer…", self.new_printer)
                menu.addAction("Filament changes and purge…", self.filament_changes)
            if scope == FILAMENT:
                menu.addAction("Material library…", lambda: self.material_library(0))
                self.material_menu = menu
            menu.addAction("Save as a new profile…", lambda s=scope: self.save_profile(s))
            menu.addAction("Save the changes", lambda s=scope: self.save_profile(s, same=True))
            menu.addAction("Discard the changes", lambda s=scope: ws.set_preset(s, ws.project.presets[s]))
            menu.addAction("Delete this profile", lambda s=scope: self.delete_profile(s))
            menu.addSeparator()
            menu.addAction("Export this one…", lambda s=scope: self.export_profile(s))
            menu.addAction("Import…", lambda: self.share_wanted.emit(None))
            save.setMenu(menu)
            if scope == FILAMENT:
                cell = QWidget()
                line = QHBoxLayout(cell)
                line.setContentsMargins(0, 0, 0, 0)
                line.setSpacing(6)
                self.first_dot = Swatch("#E8E8E8", 1)
                self.first_dot.setToolTip("Color of the filament")
                self.first_dot.clicked.connect(lambda: color_menu(self.first_dot, ws.project.color, lambda c: ws.set_color(0, c)).exec(
                    self.first_dot.mapToGlobal(self.first_dot.rect().bottomLeft())))
                line.addWidget(self.first_dot)
                line.addWidget(label(SCOPE_TITLES[scope], "TileLabel"))
                grid.addWidget(cell, r, 0)
            else:
                name = label(SCOPE_TITLES[scope], "TileLabel")
                grid.addWidget(name, r, 0)
                self._expert += [name, box] if scope == PROCESS else []
            grid.addWidget(box, r, 1)
            grid.addWidget(edit, r, 2)
            grid.addWidget(save, r, 3)
            self._expert += [edit, save]
            self.presets[scope] = box
        p.addWidget(self.profiles_box)
        self.level = "series"
        self.series_mode = True
        self._before = False                     # something was selected
        self.levels = Segmented([("series", "Series"), ("plate", "Plate"), ("object", "Object")], "series")
        self.levels.changed.connect(self.show_level)
        p.addWidget(self.levels)
        self.scope_line = QWidget()              # what a change will touch, and the way to the other choice
        line = QHBoxLayout(self.scope_line)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        self.level_hint = label("", "Strong", wrap=True)
        self.level_hint.setProperty("raw", True)     # it holds names
        line.addWidget(self.level_hint, 1)
        self.level_other = Button("", None, "link")
        self.level_other.clicked.connect(lambda: self.show_level("series" if self.level == "object" else "object"))
        line.addWidget(self.level_other, 0, Qt.AlignmentFlag.AlignTop)
        p.addWidget(self.scope_line)

        self.bars = {level: SettingsBar(ws, level) for level in ("plate", "object")}
        for bar in self.bars.values():
            bar.message.connect(self.message)
            bar.share_wanted.connect(self.share_wanted)
            p.addWidget(bar)
        self.stack = QStackedWidget()
        p.addWidget(self.stack, 1)
        self.simple = SimplePanel(ws)
        self.simple.message.connect(self.message)
        self.simple.hide()
        self.simple_area = QScrollArea()         # small screens: the buttons keep their height, the panel scrolls
        self.simple_area.setWidgetResizable(True)
        self.simple_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.simple_area.setWidget(self.simple)
        self.simple_area.hide()
        p.addWidget(self.simple_area, 1)
        self._expert += [self.levels, self.scope_line, self.stack]
        self.editors: dict[str, SettingsPanel] = {}
        for key, scopes, per_object in (("series:process", (PROCESS,), False), ("series:filament", (FILAMENT,), False),
                                        ("series:printer", (PRINTER,), False), ("plate", (PROCESS,), False),
                                        ("object", (PROCESS, FILAMENT), True)):
            ed = SettingsPanel(scopes, per_object)
            level = key.split(":")[0]
            ed.edited.connect(lambda k, v, lv=level: self._edit(lv, k, v))
            ed.reset.connect(lambda k, lv=level: ws.reset_value(lv, k))
            ed.invalid.connect(self.message)
            self.editors[key] = ed
        self._object_page = self._build_object_page()
        for key in ("series:process", "series:filament", "series:printer", "plate"):
            self.stack.addWidget(self.editors[key])
        self.stack.addWidget(self._object_page)
        self.scope = PROCESS
        middle.addWidget(panel)

        # ---- footer
        footer = QFrame()
        footer.setObjectName("Footer")
        row = QHBoxLayout(footer)
        row.setContentsMargins(24, 12, 24, 12)
        row.setSpacing(8)
        self.status = label("", "Muted")
        row.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(180)
        self.progress.hide()
        row.addWidget(self.progress)
        self.import_btn = Button("Import G-code", "folder", "text")
        self.import_btn.setToolTip("Add a folder of tagged G-code files made by another slicer")
        self.import_btn.clicked.connect(self.import_requested)
        row.addWidget(self.import_btn)
        self.export_btn = Button("Export plate", "generate", "outlined")
        self.export_btn.setToolTip("Save the G-code of this plate alone")
        self.export_btn.clicked.connect(self.export_requested)
        row.addWidget(self.export_btn)
        self.slice_btn = Button("Slice plate", "layers", "filled")
        self.slice_btn.setToolTip("Slice this plate (Ctrl+R)")
        self.slice_btn.clicked.connect(self._slice_clicked)
        row.addWidget(self.slice_btn)
        root.addWidget(footer)

        # ---- wiring
        self.view.picked.connect(self._picked)
        self.view.moved.connect(self._moved)
        self.view.face_picked.connect(self._face)
        self.view.context.connect(self._context_menu)
        self.view.painted.connect(self._paint)
        self.view.paint_done.connect(ws.commit)
        self.view.tower_moved.connect(ws.move_tower)
        self.view.turned.connect(self.rotate)
        self.view.sized.connect(self._sized)
        for key, slot in ((QKeySequence.StandardKey.Undo, ws.undo), (QKeySequence.StandardKey.Redo, ws.redo),
                          (QKeySequence("Ctrl+Y"), ws.redo), (QKeySequence("Ctrl+I"), self.add_models),
                          (QKeySequence("Ctrl+D"), self.duplicate), (QKeySequence("Ctrl+A"), self.select_all),
                          (QKeySequence("Ctrl+Shift+C"), lambda: self._bar().copy()), (QKeySequence("Ctrl+Shift+V"), lambda: self._bar().paste())):
            sc = QShortcut(key, self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)
        for key, slot in (("Del", ws.delete_selection), ("Backspace", ws.delete_selection), ("A", ws.arrange),
                          ("F", self.tool["flat"].click), ("P", self.tool["paint"].click), ("0", self.view.home), ("Esc", self._escape),
                          ("1", lambda: self.view.look("top")), ("2", lambda: self.view.look("front")),
                          ("3", lambda: self.view.look("right")), ("4", lambda: self.view.look("iso"))):
            sc = QShortcut(QKeySequence(key), self.view)     # single keys: only when the view has the focus
            sc.setContext(Qt.ShortcutContext.WidgetShortcut)
            sc.activated.connect(slot)
        ws.changed.connect(self.refresh)
        ws.plate_changed.connect(self.refresh)
        ws.selection_changed.connect(self._selection_changed)
        ws.sliced.connect(self.refresh)
        ws.slicing.connect(self._slicing)
        ws.progress.connect(lambda f: self.progress.setValue(int(f * 100)))
        self.view.installEventFilter(self)
        self.show_level("series")
        self.refresh()

    # ------------------------------------------------------------ building
    def add_tool(self, text: str, slot, tip: str = "", group: str = "other"):
        """Entry of the “More” menu. ``group``: "part", "plate" or "other", with a line between them."""
        action = self.more_menu.addAction(text, slot)
        action.setToolTip(tip)
        action.setProperty(PROPERTY, feature())
        self._tools[group].append(action)
        for a in self.more_menu.actions():
            self.more_menu.removeAction(a)
        for actions in filter(None, self._tools.values()):
            if not self.more_menu.isEmpty():
                self.more_menu.addSeparator()
            self.more_menu.addActions(actions)
        self.more_menu.setToolTipsVisible(True)
        self.more.show()
        return action

    @staticmethod
    def _icon(icon: str, tip: str, slot=None, variant: str = "text") -> Button:
        b = Button("", icon, variant)
        b.setToolTip(tip)
        b.setAccessibleName(tip.split(":")[0].split(" (")[0])
        if slot is not None:
            b.clicked.connect(lambda _=False: slot())
        return b

    def set_simple(self, on: bool) -> None:
        """Simple mode: the uses take the place of the settings. Nothing is lost either way."""
        for w in (*self._expert, self.import_btn):
            w.setVisible(not on)
        self.plates.bench_action.setVisible(not on)
        self.more.setVisible(not on and not self.more_menu.isEmpty())
        self.simple.setVisible(on)
        self.simple_area.setVisible(on)
        self.simple.set_on(on)
        self.mode_btn.setText("All the settings" if on else "Simple mode")
        self.mode_btn.set_icon_name("settings" if on else "star")
        self.mode_btn.setToolTip("Every setting, with those that the use has chosen" if on else "Choose what each part is for, the software sets the rest")
        self.show_level(self.level)
        self._show_tools()
        self._show_fold()

    def set_series(self, on: bool) -> None:
        """Without the pages of the series, nothing is called a series."""
        self.series_mode = on
        self.levels._buttons["series"].setText("Series" if on else "Everything")
        self._fill_editor()

    def _show_tools(self) -> None:
        """Only the tools that can do something now."""
        some, chosen = bool(self.ws.plate.items), bool(self.ws.selection)
        shown = {"bench": not self.simple.on, "paint": some and not self.simple.on, "volume": some and not self.simple.on,
                 **{name: chosen for name in TOOLS[2]}, "flat": chosen or self.tool["flat"].isChecked()}
        for name, b in self.tool.items():
            b.setVisible(shown.get(name, True))
            b.setEnabled(name not in ("orient", "rotate", "mirror", "copy", "trash") or chosen)
        for line, names in zip(self._tool_lines, TOOLS[1:]):
            line.setVisible(any(shown.get(n, True) for n in names))
        self.tools.layout().activate()
        self._layout_overlays()

    # ------------------------------------------------------------ profiles on one line
    def _fold_clicked(self, on: bool) -> None:
        try:
            settings.save_folded(not on)
        except OSError:
            pass                                 # only a preference
        self._show_fold()

    def unfold(self) -> None:
        """For now only: something must be shown there."""
        self.fold.setChecked(True)
        self.profiles_box.show()

    def _show_fold(self) -> None:
        ws, chosen = self.ws, settings.load_folded()
        closed = ws.has_printer and (self.height() < TALL if chosen is None else chosen)
        self.fold.setEnabled(ws.has_printer)     # nothing is hidden before there is a printer
        self.fold.setChecked(not closed)
        self.profiles_box.setVisible(not closed)
        names = [ws.project.presets[PRINTER] or tr("Choose a printer"), tr(ws.project.presets[FILAMENT])]
        if more := len(ws.project.filaments) - 1:
            names[-1] += f" +{more}"
        if not self.simple.on:
            names.append(tr(ws.project.presets[PROCESS]))
        self.fold.show_short("  ·  ".join(names))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if (event.size().height() < TALL) != (event.oldSize().height() < TALL):
            self._show_fold()

    def _build_object_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("Compact")
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(8)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list.setAccessibleName("Objects of the plate")
        self.list.itemSelectionChanged.connect(self._list_selected)
        col.addWidget(self.list)
        self.transform = QWidget()
        grid = QGridLayout(self.transform)
        grid.setContentsMargins(0, 0, 10, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 1)
        for c, axis in enumerate("XYZ", 1):
            lab = label(axis, "TileLabel")
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(lab, 0, c)
        self.fields: dict[tuple[str, int], QLineEdit] = {}
        for r, (kind, text, unit) in enumerate((("pos", "Position", "mm"), ("rot", "Rotation", "°"),
                                                ("size", "Size", "mm"), ("scale", "Scale", "%")), 1):
            grid.addWidget(label(text), r, 0)
            for c in range(3):
                f = QLineEdit()
                f.setFixedWidth(68)
                f.setAlignment(Qt.AlignmentFlag.AlignRight)
                f.setAccessibleName(f"{text} {'XYZ'[c]}")
                f.editingFinished.connect(lambda k=kind, a=c: self._transform_edited(k, a))
                grid.addWidget(f, r, c + 1)
                self.fields[kind, c] = f
            grid.addWidget(label(unit, "CardSubtitle"), r, 4)
        grid.addWidget(label("Type"), 6, 0)
        self.kind = Combo()
        for value, text in KINDS:
            self.kind.addItem(text, value)
        self.kind.setAccessibleName("Type of the object")
        self.kind.setToolTip("A volume is not printed: it changes the parts it crosses. Infill zone: takes its own "
                             "density and pattern (one zone setting per part).")
        self.kind.installEventFilter(_NoWheel(self))
        self.kind.activated.connect(lambda _i: self.ws.set_kind(self.kind.currentData()))
        grid.addWidget(self.kind, 6, 1, 1, 3)
        self.slot_label = label("Filament")
        grid.addWidget(self.slot_label, 7, 0)
        self.slot = Combo()
        self.slot.setAccessibleName("Filament of the object")
        self.slot.installEventFilter(_NoWheel(self))
        self.slot.activated.connect(lambda _i: self.ws.set_slot(self.slot.currentData()))
        grid.addWidget(self.slot, 7, 1, 1, 3)
        grid.addWidget(label("Copies"), 5, 0)
        self.copies = QLineEdit()
        self.copies.setFixedWidth(68)
        self.copies.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.copies.setAccessibleName("Copies on this plate")
        self.copies.editingFinished.connect(self._copies_edited)
        grid.addWidget(self.copies, 5, 1)
        self.uniform = label("", "CardSubtitle")
        grid.addWidget(self.uniform, 5, 2, 1, 3)
        col.addWidget(self.transform)
        self.bodies = QListWidget()              # bodies of an assembled part, each with its filament
        self.bodies.setAccessibleName("Bodies of the part")
        self.bodies.setToolTip("Click a body to choose its filament")
        self.bodies.itemClicked.connect(self._body_menu)
        self.bodies.itemActivated.connect(self._body_menu)
        self.bodies.hide()
        col.addWidget(self.bodies)
        col.addWidget(self.editors["object"], 1)
        self.no_object = label("Select an object to place it and to give it its own settings.", "Muted", wrap=True)
        self.no_object.setAlignment(Qt.AlignmentFlag.AlignTop)
        col.addWidget(self.no_object, 1)
        self.editors["object"].setMinimumHeight(230)
        self.editors["object"].layout().setContentsMargins(0, 0, 10, 0)
        area = QScrollArea()                     # small screens: the whole page scrolls
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(page)
        return area

    # ------------------------------------------------------------ refresh
    def refresh(self, *_args) -> None:
        ws, plate = self.ws, self.ws.plate
        cfg = ws.project.plate_config(plate)
        self.view.set_bed(cfg["bed_x"], cfg["bed_y"], cfg["bed_z"], bool(extras.closed(cfg)))
        self.view.overhang_angle = cfg["support_threshold"]
        objects = [(i.id, k, ws.project.geometry(i), x, y, i.z, i.kind) for i in plate.items for k, (x, y) in enumerate(i.copies)]
        self._show_colors(objects)
        self.view.set_objects(objects, ws.selection)
        self.view.paint = {i.id: ws.project.painted(i) for i in plate.items if i.paint}
        self.undo_btn.setEnabled(ws.can_undo)
        self.redo_btn.setEnabled(ws.can_redo)
        several = len(ws.project.filaments) > 1
        self.first_dot.setVisible(several)
        self.first_dot.set(ws.project.color)
        self.filaments.refresh()
        for ed in self.editors.values():
            ed.set_several(several)
        self._fill_palette()
        for scope, box in self.presets.items():
            names, current = profiles.names(scope), ws.project.presets[scope]
            if current and current not in names:
                names.append(current)            # profile that only exists in the opened series
            changed = bool(ws.modified(scope)) if scope != FILAMENT or ws.slot == 0 else self._first_changed()
            box.blockSignals(True)
            box.clear()
            for n in names:
                box.addItem(n + (" (modified)" if n == current and changed else ""), n)
            if scope == PRINTER:
                box.addItem("New printer…", NEW_PRINTER)
                box.setPlaceholderText(tr("Choose a printer"))
            if scope == FILAMENT:
                box.addItem("Material library…", LIBRARY)
            box.setCurrentIndex(box.findData(current) if current else -1)
            box.blockSignals(False)
        self._fill_editor()
        self._fill_objects()
        problems = ws.project.problems(plate)
        self.problem.setVisible(bool(problems))
        if problems:
            self.problem.setText(tr(problems[0]) + (f"  (+{len(problems) - 1})" if len(problems) > 1 else ""))
            self.problem.setToolTip("\n".join(tr(p) for p in problems))
            self.problem.setMinimumWidth(0)      # or the hint is never under the width of the last text
            self.problem.setFixedWidth(min(self.problem.sizeHint().width() + 4, max(200, self.view.width() - 90)))
        self.empty.setVisible(not plate.items and not plate.external)
        self.best_btn.setVisible(bool(plate.bench))
        self.plates.best_action.setVisible(bool(plate.bench))
        self._update_footer()
        self._show_fold()
        self._show_tools()

    def _update_footer(self) -> None:
        ws, plate = self.ws, self.ws.plate
        current = ws.project.is_current(plate)
        if plate.external:
            text = "G-code made by another slicer: open the preview to inspect it."
        elif not plate.items:
            text = "Add a model to start."
        else:
            n = sum(len(i.copies) for i in plate.items if i.kind == "part")
            text = f"{n} object{'s' if n > 1 else ''} on the plate"
            if current:
                text += " · sliced, up to date"
        self.status.setText("Slicing…" if ws.busy else text)
        self.export_btn.setEnabled(current and not ws.busy)
        self.slice_btn.setText("Cancel" if ws.busy else "Slice plate")
        self.slice_btn.setEnabled(ws.busy or bool(plate.items))
        self.import_btn.setEnabled(not ws.busy)

    def _slicing(self, on: bool) -> None:
        self.progress.setValue(0)
        self.progress.setVisible(on)
        self._update_footer()

    def _editor(self) -> SettingsPanel:
        return self.editors[f"series:{self.scope}" if self.level == "series" else self.level]

    def _fill_editor(self) -> None:
        ws, level = self.ws, self.level
        if level == "series":
            changed = set(ws.modified(self.scope))
            config = ws.config_of(self.scope)
            self._editor().set_values(lambda k: (config[k], k in changed))
            if self.scope == PROCESS:
                hint = tr("You are changing the whole series" if self.series_mode else "You are changing all the plates" if len(ws.project.plates) > 1
                          else "You are changing all the parts")
            elif self.scope == PRINTER:
                hint = i18n.fill("You are changing the printer {0}", ws.project.presets[PRINTER] or "—")
            else:
                hint = i18n.fill("You are changing the filament {0}", (f"{ws.slot + 1}: " if len(ws.project.filaments) > 1 else "") + tr(ws.preset_of(FILAMENT)))
        elif level == "plate":
            self._editor().set_values(lambda k: ws.value("plate", k))
            n = len(ws.plate.overrides)
            hint = i18n.fill("You are changing {0} only", ws.plate.name) + (f" ({tr(f'{n} setting' + ('s' if n > 1 else '') + ' of its own')})" if n else "")
        else:
            items = ws.selected_items()
            if items:
                self._editor().set_values(lambda k: ws.value("object", k))
            hint = (i18n.fill("You are changing {0} only", items[0].name) if len(items) == 1 else tr(f"You are changing the {len(items)} selected objects")
                    if items else tr("Nothing is selected"))
        self.level_hint.setText(hint)
        chosen = ws.selected_items()
        self.level_other.setVisible(level == "object" or level == "series" and self.scope == PROCESS and bool(chosen))
        self.level_other.setText("Change everything" if level == "object" else "Only this part" if len(chosen) == 1 else "Only these parts")

    def show_level(self, level: str) -> None:
        self.level = level
        if level != "series":
            self.scope = PROCESS
        self.levels._buttons[level].setChecked(True)
        for key, bar in self.bars.items():
            bar.setVisible(level == key and not self.simple.on)
        self.stack.setCurrentWidget(self._object_page if level == "object" else self._editor())
        self._fill_editor()

    def edit_scope(self, scope: str, slot: int = 0) -> None:
        self.scope, self.ws.slot = scope, slot
        self.show_level("series")

    def _edit(self, level: str, key: str, value) -> None:
        try:
            self.ws.set_value(level, key, value)
        except ValueError as exc:
            self.message.emit(str(exc))

    def _fill_objects(self) -> None:
        ws = self.ws
        self.list.blockSignals(True)
        self.list.clear()
        chosen = {i for i, _ in ws.selection}
        for item in ws.plate.items:
            own = "  •" if item.overrides else ""
            extra = f"  ×{len(item.copies)}" if len(item.copies) > 1 else ""
            if item.kind != "part" and item.name != dict(KINDS)[item.kind]:
                own += f"  ({tr(dict(KINDS)[item.kind]).lower()})"
            row = QListWidgetItem(item.name + extra + own)
            row.setData(Qt.ItemDataRole.UserRole, item.id)
            if item.overrides:
                row.setToolTip("Has its own settings")
            self.list.addItem(row)
            row.setSelected(item.id in chosen)
        self.list.setFixedHeight(min(4, max(1, len(ws.plate.items))) * 31 + 12)
        self.list.blockSignals(False)
        items = ws.selected_items()
        self.transform.setVisible(bool(items))
        self.editors["object"].setVisible(bool(items))
        self.no_object.setVisible(not items)
        if items:
            item = items[0]
            self.editors["object"].show_only(extras.carries(item.kind))
            copy = next((k for i, k in sorted(ws.selection) if i == item.id), 0)
            size = ws.project.size(item)
            values = {"pos": [*item.copies[min(copy, len(item.copies) - 1)], item.z], "rot": item.rotation, "size": size,
                      "scale": [abs(s) * 100 for s in item.scale]}
            for (kind, axis), f in self.fields.items():
                if not f.hasFocus() or not f.isModified():
                    f.setText(f"{float(values[kind][axis]):.2f}".rstrip("0").rstrip("."))
            self.copies.setText(str(len(item.copies)))
            self.fields["pos", 2].setEnabled(item.kind != "part")
            self.fields["pos", 2].setToolTip("Parts lie on the bed" if item.kind == "part" else "Height of the bottom of the volume")
            self.kind.setCurrentIndex(self.kind.findData(item.kind))
            filaments = ws.project.filaments
            several = len(filaments) > 1 and item.kind == "part"
            for w in (self.slot_label, self.slot):
                w.setVisible(several)
            if several:
                fill_combo(self.slot, filaments, item.slot if len({b[2] for b in item.bodies} or {0}) == 1 else -2)
            self.uniform.setText("on this plate")
        bodies = items[0].bodies if items and len(ws.project.filaments) > 1 else []
        self.bodies.setVisible(bool(bodies))
        self.bodies.clear()
        for name, _count, slot in bodies:
            row = QListWidgetItem(QIcon(swatch(ws.project.filaments[slot]["color"], str(slot + 1), 20)), name)
            self.bodies.addItem(row)
        self.bodies.setFixedHeight(min(4, max(1, len(bodies))) * 26 + 10)

    def _selection_changed(self) -> None:
        self.view.selection = set(self.ws.selection)
        self.view.update()
        self._fill_objects()
        before, self._before = self._before, bool(self.ws.selection)
        if self.level == "object" and before and not self._before and not self.list.hasFocus():
            self.show_level("series")            # nothing is chosen any more: back to what applies to everything
        else:
            self._fill_editor()
        self._show_tools()

    # ------------------------------------------------------------ overlays
    def eventFilter(self, obj, event):  # noqa: N802
        if obj is self.view and event.type() == event.Type.Resize:
            self._layout_overlays()
        return False

    def _layout_overlays(self) -> None:
        self.tools.adjustSize()
        self.tools.move(12, 12)
        self.brush.adjustSize()
        self.brush.move(self.tools.width() + 24, 12)
        self.palette.adjustSize()
        self.palette.move(self.tools.width() + 24, 20 + self.brush.height())
        below = (self.brush.height() + 8 if self.view.painting else 0) + (self.palette.height() + 6 if self.view.painting else 0)
        self.problem.move(self.tools.width() + 24, 14 + below)
        self.best_btn.adjustSize()
        self.best_btn.move(self.view.width() - self.best_btn.width() - 12, self.view.height() - self.best_btn.height() - 12)
        self.empty.adjustSize()
        self.empty.move((self.view.width() - self.empty.width()) // 2, (self.view.height() - self.empty.height()) // 2)
        self.no_gl.setVisible(self.view.failed or (self.view.isVisible() and not self.view.isValid()))
        self.no_gl.setGeometry(80, 60, max(100, self.view.width() - 100), 60)

    # ------------------------------------------------------------ actions
    def add_models(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, "Add models", "", MODEL_FILTER)
        if names:
            self.add_files([Path(n) for n in names])

    def add_files(self, paths: list[Path]) -> None:
        errors = self.ws.add_models(paths, self._ask_import)
        if errors:
            dialogs.error(self.window(), "Not imported", "\n".join(errors))
        if self.ws.plate.items:
            self.view.home()

    def select_all(self) -> None:
        self.ws.select({(i.id, k) for i in self.ws.plate.items for k in range(len(i.copies))})

    def _escape(self) -> None:
        if self.view.gizmo.drag is not None:
            self.view.gizmo.cancel()
        elif self.view.painting:
            self.tool["paint"].click()
        elif self.view.pick_face:
            self.tool["flat"].click()
        else:
            self.ws.select(set())

    def _picked(self, target, extend: bool) -> None:
        if target is None:
            self.ws.select(set())
        elif extend:
            self.ws.select(self.ws.selection ^ {target})
        else:
            self.ws.select({target})
            self.show_level("object")

    def _list_selected(self) -> None:
        ids = {self.list.item(r).data(Qt.ItemDataRole.UserRole) for r in range(self.list.count())
               if self.list.item(r).isSelected()}
        self.ws.select({(i.id, k) for i in self.ws.plate.items if i.id in ids for k in range(len(i.copies))})

    def _moved(self, dx: float, dy: float, finished: bool) -> None:
        if not finished:
            return
        attached = self.ws.project.attachments(self.ws.plate)
        for item in self.ws.plate.items:
            for k, c in enumerate(item.copies):
                if (item.id, k) in self.ws.selection:
                    item.copies[k] = [round(c[0] + dx, 3), round(c[1] + dy, 3)]
        self.ws.project.follow(attached, self.ws.selection)
        self.ws.commit()

    def _toggle_paint(self) -> None:
        on = self.tool["paint"].isChecked()
        if on and self.tool["flat"].isChecked():
            self.tool["flat"].click()
        self.view.painting = on
        self.view.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        self.brush.setVisible(on)
        self.brush.raise_()
        self._brush_mode(self.brush_mode.value())
        self._layout_overlays()
        self.view.update()
        if on:
            self.message.emit("Drag on a part to paint, Ctrl to erase. Turn the view from an empty area.")

    def _paint(self, item_id: str, point, erase: bool, normal=None, triangle: int = -1) -> None:
        item = self.ws.item(item_id)
        if item is None:
            return
        mode = self.brush_mode.value()
        if mode == "color":
            self._color(item, point, -1 if erase else self.ink, normal, triangle)
            return
        kind = 0 if erase else {"force": 3, "block": 2, "seam": 4, "erase": 0}[self.brush_mode.value()]
        if self.ws.project.touch(item, kind, point, self.brush_size.value() / 10):
            self.view.paint[item_id] = self.ws.project.painted(item)
            self.view.update()                   # saved in the history at the end of the stroke

    def _clear_paint(self) -> None:
        for item in self.ws.plate.items:
            if self.brush_mode.value() == "color":
                self.ws.project.clear_colors(item)
            else:
                item.paint = []
        self.ws.commit()

    # ------------------------------------------------------------ colors
    def _first_changed(self) -> bool:
        name, config = self.ws.project.presets[FILAMENT], self.ws.project.config[FILAMENT]
        return name in profiles.names(FILAMENT) and profiles.get(FILAMENT, name) != config

    def _show_colors(self, objects: list) -> None:
        """Gives the view the filaments of the objects, and the purge tower."""
        ws, plate, view = self.ws, self.ws.plate, self.view
        filaments = ws.project.filaments
        view.palette = [f["color"] for f in filaments] if len(filaments) > 1 else []
        if not view.palette:
            view.tints, view.touches, view.bands = {}, {}, {}
            self._tints = {}
            return
        rgb = np.array([[int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in view.palette], np.uint8)
        old, self._tints = getattr(self, "_tints", {}), {}
        for i in plate.items:
            if i.kind == "part":
                key = (tuple(view.palette), i.mesh, i.slot, repr(i.bodies), i.faces)
                hit = old.get(i.id)
                if hit is None or hit[0] != key:
                    slots = np.clip(ws.project.face_colors(i), 0, len(rgb) - 1)
                    painted = np.frombuffer(i.faces, np.uint8) > 0 if i.faces else np.zeros(len(slots), bool)
                    hit = (key, np.c_[rgb[slots], np.where(painted, 255, 0)].astype(np.uint8))
                self._tints[i.id] = hit
        view.tints = {k: v[1] for k, v in self._tints.items()}
        view.touches = {i.id: ws.project.brushed(i) for i in plate.items if i.colors}
        view.bands = {i.id: i.bands for i in plate.items if i.bands}
        try:
            spot = multi.tower_spot(ws.project, plate)
        except ValueError:
            spot = None
        if spot:
            x, y, w, d = spot
            top = max(float(ws.project.size(i)[2]) for i in plate.items if i.kind == "part")
            h = top if len(ws.project.used_slots(plate)) > 1 else 0.4
            size = (round(w, 2), round(d, 2), round(h, 2))
            if getattr(self, "_tower", (None,))[0] != size:
                self._tower = (size, solids.box(*size))
            objects.append((TOWER, 0, self._tower[1], x + w / 2, y + d / 2, 0.0, "tower"))

    def _fill_palette(self) -> None:
        colors = [f["color"] for f in self.ws.project.filaments]
        self.ink = min(self.ink, len(colors) - 1)
        if getattr(self, "_dots", None) == colors:
            return
        self._dots = colors
        self._inks = QButtonGroup(self)
        while self.dots.count():
            w = self.dots.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        for k, c in enumerate(colors):
            b = Swatch(c, k + 1, 32, checkable=True)
            self._inks.addButton(b)
            b.setChecked(k == self.ink)
            b.clicked.connect(lambda _=False, n=k: setattr(self, "ink", n))
            self.dots.addWidget(b)
        self._brush_mode(self.brush_mode.value())

    def _brush_mode(self, mode: str) -> None:
        color = mode == "color" and self.view.painting
        several = len(self.ws.project.filaments) > 1
        if color and not several:
            self.message.emit("Add a second filament first: its color can then be painted")
        self.color_tool.setVisible(color and several)
        for k in range(self.dots.count()):
            self.dots.itemAt(k).widget().setVisible(color and several)
        self.palette.setVisible(self.view.painting)
        self.palette.raise_()
        self._layout_overlays()

    def _color(self, item, point, slot: int, normal, triangle: int) -> None:
        project = self.ws.project
        if len(project.filaments) < 2:
            return
        tool = self.color_tool.value()
        if tool == "band":
            self.color_band(item, float(point[2]))
            return
        done = project.fill_surface(item, triangle, slot) if tool == "face" else project.brush(item, slot, point, self.brush_size.value() / 10, normal)
        if done:
            self._show_colors([])
            self.view.update()

    def color_band(self, item, height: float = 0.0) -> None:
        """Asks for the two heights; one filament change per color, whatever the shape."""
        self.view._stroke = False
        top = float(self.ws.project.size(item)[2])
        dlg = dialogs.Dialog(self.window(), "Color a height band", "brush", width=420)
        dlg.body.addWidget(label("Heights are measured from the bed, in the present orientation.", "Muted", wrap=True))
        fields = []
        for text, value in (("From", height), ("To", top)):
            f = QDoubleSpinBox()
            f.setRange(0, 5000)
            f.setDecimals(2)
            f.setSuffix(" mm")
            f.setValue(value)
            f.setAccessibleName(text)
            line = QHBoxLayout()
            line.addWidget(label(text), 1)
            line.addWidget(f)
            dlg.body.addLayout(line)
            fields.append(f)
        box = Combo()
        box.setAccessibleName("Filament")
        fill_combo(box, self.ws.project.filaments, max(0, self.ink))
        dlg.body.addWidget(box)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("ok", "Color", "filled", default=True)
        dlg.exec()
        if dlg.result_key == "ok" and abs(fields[0].value() - fields[1].value()) > 1e-3:
            self.ws.set_band(item, fields[0].value(), fields[1].value(), box.currentData())

    def _body_menu(self, row) -> None:
        item, k = self.ws.selected_items()[0], self.bodies.row(row)
        menu = QMenu(self)
        self._slot_actions(menu, lambda s: self.ws.set_body_slot(item, k, s))
        menu.exec(self.bodies.viewport().mapToGlobal(self.bodies.visualItemRect(row).bottomLeft()))

    def _slot_actions(self, menu: QMenu, chosen) -> None:
        for k, f in enumerate(self.ws.project.filaments):
            menu.addAction(QIcon(swatch(f["color"], str(k + 1), 20)), tr(f["preset"]), lambda s=k: chosen(s))

    def filament_changes(self) -> None:
        ChangesDialog(self.window(), self.ws).exec()

    def _ask_import(self, path, what):
        """A file with several solids: one part, or several objects? A model with colors: use them?"""
        if isinstance(what, list):
            answer = dialogs.ask(self.window(), "Several solids in this file",
                                 f"{Path(path).name} holds {len(what)} solids. In a single part, they keep their places and each one may have its own filament.",
                                 [("objects", "Separate objects", "outlined"), ("part", "One part", "filled")], "layers")
            return [mesh_io.assemble(what, Path(path).stem)] if answer == "part" else what
        return dialogs.ask(self.window(), "Colors in this model",
                           f"{what.name} uses {len(what.palette)} colors. The missing filaments will be added to the series, with the settings of the first one.",
                           [("no", "Ignore the colors", "outlined"), ("yes", "Use the colors", "filled")], "brush") == "yes"

    def _toggle_pick(self) -> None:
        on = self.tool["flat"].isChecked()
        if on and self.view.painting:
            self.tool["paint"].click()
        self.view.pick_face = on
        self.view.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        if on:
            self.message.emit("Click the face to lay on the bed")

    def _face(self, item_id: str, normal) -> None:
        item = self.ws.item(item_id)
        if item is not None:
            self.ws.project.lay_on(item, normal)
            self.tool["flat"].setChecked(False)
            self._toggle_pick()
            self.ws.commit()

    def auto_orient(self) -> None:
        for item in self.ws.selected_items():
            self.ws.project.auto_orient(item, self.ws.project.plate_config(self.ws.plate)["support_threshold"])
        self.ws.commit()

    def rotate(self, axis: int, degrees: float) -> None:
        for item in self.ws.selected_items():
            self.ws.project.turn(item, axis, degrees)
        self.ws.commit()

    def _sized(self, factor: float) -> None:
        for item in self.ws.selected_items():
            item.scale = [round(s * factor, 9) for s in item.scale]
        self.ws.commit()

    def mirror(self) -> None:
        for item in self.ws.selected_items():
            item.scale[0] = -item.scale[0]
        self.ws.commit()

    def cut(self) -> None:
        items = self.ws.selected_items()
        if not items:
            return
        height = float(self.ws.project.size(items[0])[2])
        dlg = dialogs.Dialog(self.window(), "Cut at a height", None, width=420)
        dlg.body.addWidget(label(f"{items[0].name} is {height:.2f} mm high. Both halves stay on the plate; "
                                 "the upper one is laid on its cut.", "Muted", wrap=True))
        field = QDoubleSpinBox()
        field.setRange(0.05, max(0.05, height - 0.05))
        field.setDecimals(2)
        field.setSuffix(" mm")
        field.setValue(height / 2)
        field.setAccessibleName("Cut height")
        dlg.body.addWidget(field)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("cut", "Cut", "filled", default=True)
        dlg.exec()
        if dlg.result_key == "cut" and not self.ws.cut(items[0], field.value()):
            self.message.emit("This height is outside the object")

    def duplicate(self) -> None:
        for item in self.ws.selected_items():
            self.ws.set_copies(item, len(item.copies) + 1)

    def _copies_edited(self) -> None:
        items = self.ws.selected_items()
        if items and self.copies.text().isdigit() and 1 <= int(self.copies.text()) <= 500:
            self.ws.set_copies(items[0], int(self.copies.text()))
        self._fill_objects()

    def _transform_edited(self, kind: str, axis: int) -> None:
        f = self.fields[kind, axis]
        items = self.ws.selected_items()
        if not items or not f.isModified():
            return
        f.setModified(False)
        try:
            v = float(f.text().replace(",", "."))
            if not np.isfinite(v) or abs(v) > 1e5 or (kind in ("size", "scale") and v <= 0):
                raise ValueError
        except ValueError:
            self.message.emit("Invalid value")
            self._fill_objects()
            return
        for n, item in enumerate(items):
            if kind == "pos":
                if n == 0:
                    copy = next((k for i, k in sorted(self.ws.selection) if i == item.id), 0)
                    if axis == 2:
                        item.z = v
                    else:
                        item.copies[copy][axis] = v
            elif kind == "rot":
                item.rotation[axis] = v
            else:
                now = abs(item.scale[axis]) * 100 if kind == "scale" else self.ws.project.size(item)[axis]
                ratio = float(v / max(float(now), 1e-9))      # keeps the proportions, like the usual slicers
                item.scale = [s * ratio for s in item.scale]
        self.ws.commit()

    def _context_menu(self, pos) -> None:
        menu = QMenu(self)
        if self.ws.selection:
            menu.addAction("Add a copy", self.duplicate)
            menu.addAction("Auto-orient", self.auto_orient)
            for text, axis in (("Rotate 90° around X", 0), ("Rotate 90° around Y", 1), ("Rotate 90° around Z", 2)):
                menu.addAction(text, lambda a=axis: self.rotate(a, 90))
            menu.addAction("Mirror", self.mirror)
            menu.addAction("Cut at a height…", self.cut)
            items = [i for i in self.ws.selected_items() if i.kind == "part"]
            if items and len(self.ws.project.filaments) > 1:
                self._slot_actions(menu.addMenu("Filament"), self.ws.set_slot)
                menu.addAction("Color a height band…", lambda: self.color_band(items[0]))
                if any(i.faces or i.colors or i.bands for i in items):
                    menu.addAction("Remove the painted colors", self.ws.clear_colors)
            if len(items) > 1:
                menu.addAction("Assemble into one part, as placed", lambda: self.ws.assemble(False))
                if all(i.origin for i in items):
                    menu.addAction("Assemble into one part, as in the files", lambda: self.ws.assemble(True))
            if any(len(i.bodies) > 1 for i in items):
                menu.addAction("Split into objects", self.ws.split)
            menu.addAction("Copy its settings", self.bars["object"].copy)
            menu.addAction("Paste the settings", self.bars["object"].paste)
            menu.addAction("Give its settings to all the objects of this plate", lambda: self.bars["object"]._spread(False))
            if any(i.overrides for i in self.ws.selected_items()):
                menu.addAction("Remove its own settings", self._clear_overrides)
            menu.addAction("Export as STL…", self.export_stl)
            menu.addAction("Delete", self.ws.delete_selection)
        else:
            menu.addAction("Add models…", self.add_models)
            menu.addAction("Arrange", self.ws.arrange)
            menu.addAction("Select all", self.select_all)
            if self.ws.plate.tower is not None:
                menu.addAction("Place the purge tower automatically", self.ws.auto_tower)
        self._volume_menu(menu)
        menu.exec(pos)

    def _volume_menu(self, menu: QMenu) -> None:
        for kind, text in KINDS[1:]:
            if (kind, text) in extras.volumes() and (kind, text) not in extras.volumes(shown=True):
                continue
            sub = menu.addMenu(f"Add {'an' if kind == 'infill' else 'a'} {text.lower()}")
            for shape in ("cube", "cylinder", "sphere"):
                sub.addAction(shape.capitalize(), lambda s=shape, k=kind: self.add_volume(s, k))

    def _show_volumes(self) -> None:
        menu = QMenu(self)
        self._volume_menu(menu)
        b = self.tool["volume"]
        menu.exec(b.mapToGlobal(b.rect().topRight()))

    def add_volume(self, shape: str, kind: str) -> None:
        self.ws.add_volume(shape, kind)
        self.show_level("object")

    def _bar(self) -> SettingsBar:
        """The settings that the shortcuts copy: those of the selected objects, otherwise those of the plate."""
        return self.bars["object" if self.ws.selection else "plate"]

    def _clear_overrides(self) -> None:
        for item in self.ws.selected_items():
            item.overrides.clear()
            item.use, item.auto = "", {}
        self.ws.commit()

    def export_stl(self) -> None:
        item = self.ws.selected_items()[0]
        name, _ = QFileDialog.getSaveFileName(self, "Export as STL", f"{item.name}.stl", "STL (*.stl)")
        if name:
            try:
                mesh_io.write_stl(Path(name), self.ws.project.geometry(item))
                self.message.emit("STL exported")
            except OSError as exc:
                dialogs.error(self.window(), "Not exported", str(exc))

    def rename_plate(self) -> None:
        taken = {p.name for p in self.ws.project.plates if p is not self.ws.plate}
        name = ask_name(self.window(), "Rename the plate", self.ws.plate.name, taken)
        if name:
            self.ws.rename_plate(name)

    def test_bench(self, recipe: str = "temperature") -> None:
        dlg = BenchDialog(self.window(), self.ws.project, recipe)
        dlg.exec()
        if dlg.make is None:
            return
        try:
            self.ws.add_plates(dlg.make(self.ws.project))
        except ValueError as exc:
            dialogs.error(self.window(), "Not added", str(exc).capitalize())
            return
        self.view.home()
        self.message.emit("Print it, then choose the best one")

    def best_of_bench(self) -> None:
        plate = self.ws.plate
        if not plate.bench:
            return
        dlg = ResultDialog(self.window(), self.ws.project, plate)
        dlg.exec()
        if dlg.result_key == "write" and dlg.pick is not None:
            changed = [k for k, old, new in bench.apply(self.ws.project, plate, *dlg.pick) if old != new]
            self.ws.commit()
            self.message.emit("Written: save the profile to keep it" if changed else "The profile already had this value")

    def _choose(self, scope: str, name: str) -> None:
        if name == NEW_PRINTER:
            if not self.new_printer():
                self.refresh()                  # shows the current printer again
        elif name == LIBRARY:
            self.material_library()
            self.refresh()
        else:
            self.ws.set_preset(scope, name)

    def material_library(self, slot: int = 0) -> None:
        dlg = MaterialsDialog(self.window(), self.ws.project.filaments[slot]["preset"])
        dlg.exec()
        if dlg.chosen:
            self.ws.set_filament(slot, dlg.chosen)
            self.message.emit(f"Material: {tr(dlg.chosen)}")
        elif dlg.deleted and self.ws.project.presets[FILAMENT] in dlg.deleted:
            self.ws.set_preset(FILAMENT, profiles.names(FILAMENT)[0])

    def new_printer(self) -> bool:
        dlg = PrinterDialog(self.window())
        dlg.exec()
        if dlg.saved:
            self.ws.set_preset(PRINTER, dlg.saved)
            nozzle, height = (self.ws.project.config[k][v] for k, v in ((PRINTER, "nozzle_diameter"), (PROCESS, "layer_height")))
            if not 0.2 * nozzle <= height <= 0.8 * nozzle:
                self.ws.set_preset(PROCESS, name := profiles.process_for(nozzle))
                self.message.emit(f"Layers of {height:g} mm do not suit this nozzle: profile “{name}” chosen")
            self.view.home()
        return bool(dlg.saved)

    def save_profile(self, scope: str, same: bool = False) -> None:
        current = self.ws.project.presets[scope]
        name = current
        if not same or profiles.is_builtin(scope, current):
            name = ask_name(self.window(), f"Save the {SCOPE_TITLES[scope].lower()} profile",
                            f"{current} (mine)" if profiles.is_builtin(scope, current) else current,
                            set(profiles.BUILTIN[scope]))
        if not name:
            return
        try:
            profiles.save(scope, name, self.ws.project.config[scope])
        except (OSError, ValueError) as exc:
            dialogs.error(self.window(), "Profile not saved", str(exc))
            return
        self.ws.set_preset(scope, name)
        self.message.emit(f"Profile saved: {name}")

    def delete_profile(self, scope: str) -> None:
        name = self.ws.project.presets[scope]
        if profiles.is_builtin(scope, name):
            self.message.emit("Built-in profiles cannot be deleted")
            return
        if dialogs.ask(self.window(), "Delete this profile?", f"{name} will be deleted. This cannot be undone.",
                       [("cancel", "Cancel", "outlined"), ("delete", "Delete", "filled")], "warning") == "delete":
            profiles.delete(scope, name)
            left = profiles.names(scope)
            self.ws.set_preset(scope, left[0] if left and scope != PRINTER else "")

    def export_profile(self, scope: str) -> None:
        name = self.ws.project.presets[scope]
        if name and (text := share_dialog.export_one(self.window(), share.profile(scope, name, self.ws.project.config[scope]))):
            self.message.emit(text)

    def _slice_clicked(self) -> None:
        if self.ws.busy:
            self.ws.cancel()
        else:
            self.slice_requested.emit()
