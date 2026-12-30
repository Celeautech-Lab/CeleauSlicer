"""Shell: navigation rail on the left, pages on the right, one open series."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QMainWindow, QProgressDialog, QStackedWidget, QVBoxLayout, QWidget,
)

import app_info
import csv_parser
import extras
import gcode_meta
import jobs
import lab
import output
import plugins
import series
import settings
import share
import updates
from assistant import order
from manual import places
from slicer import eject, fill, job, schema, split
from slicer.mesh_io import EXTENSIONS
from slicer.project import SUFFIX, ProjectError
from ui import dialogs, help_marks, i18n, share_dialog
from ui.assistant_page import Assistant, AssistantCard
from ui.planning_page import PlanningPage
from ui.plugins_page import PluginsPage
from ui.prepare_page import PreparePage
from ui.eject_dialog import EjectDialog
from ui.fill_dialog import FillDialog
from ui.help_marks import mark
from ui.help_page import HelpPage, HelpWindow
from ui.notice import NewVersions, Notice
from ui.printer_page import PrinterPage
from ui.preview_page import PreviewPage
from ui.sequence_page import SequencePage
from ui.settings_page import SettingsPage
from ui.tagging_dialog import TaggingDialog
from ui.tour import Tour
from ui.transition_page import TransitionPage
from ui.widgets import AppLogo, NavButton, Snackbar, label
from ui.workspace import Workspace

COMPACT_BELOW = 1500  # px: the rail shows icons only below this window width
FILE_FILTER = f"CeleauSlicer series (*{SUFFIX})"


class Sidebar(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        col = QVBoxLayout(self)
        self.logo = AppLogo(True, 44)
        col.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignHCenter)
        col.addSpacing(10)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[NavButton] = []
        self._col = col
        self.footer = label(f"v{app_info.VERSION}", "SidebarFooter")
        self.footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._compact = None
        self.set_compact(False)

    def add(self, text: str, icon_name: str, before: NavButton | None = None) -> NavButton:
        btn = NavButton(text, icon_name)
        btn.set_compact(bool(self._compact))
        self.group.addButton(btn, len(self.buttons))
        self.buttons.append(btn)
        self._col.insertWidget(self._col.indexOf(before), btn) if before is not None else self._col.addWidget(btn)
        return btn

    def finish(self) -> None:
        self._col.addStretch(1)
        self._col.addWidget(self.footer)

    def set_compact(self, compact: bool) -> None:
        if compact == self._compact:
            return
        self._compact = compact
        self.setFixedWidth(84 if compact else 220)
        side = 8 if compact else 12
        self._col.setContentsMargins(side, 14, side, 12)
        self._col.setSpacing(3 if compact else 6)
        self.logo.set_wide(not compact)
        self.footer.setText(f"v{app_info.VERSION}" if compact else f"{app_info.NAME}\nv{app_info.VERSION}")
        for btn in self.buttons:
            btn.set_compact(compact)


HOMES_Z = "The transition homes Z with the part on the bed"
HOMES_Z_DETAIL = ("Automatic ejection is off for this printer: during G28 the nozzle or the probe can come down on the part. "
                  "Take the part off first (pause), or home X and Y only.")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(1040, 680)
        self.resize(1440, 900)
        self.last_plan = None
        self.last_output = None
        self._work = Path(tempfile.mkdtemp(prefix="celeauslicer-"))
        self._files: dict[str, str] = {}         # G-code file name -> plate id
        self._syncing = False

        central = QWidget()
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.sidebar = Sidebar()
        row.addWidget(self.sidebar)
        right = QVBoxLayout()
        right.setSpacing(0)
        row.addLayout(right, 1)
        self.notice = Notice()
        right.addWidget(self.notice)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.ws = Workspace(self)
        self.transition_page = TransitionPage()
        self.ws.current_transition = self.transition_page.snapshot
        self.prepare_page = PreparePage(self.ws)
        self.preview_page = PreviewPage(self.ws)
        self.sequence_page = SequencePage(self.transition_for_generation, self.current_transition, self.schedule_for)
        self.planning_page = PlanningPage(self)
        self.printer_page = PrinterPage()
        self.lab_page = None                     # engineer mode: a plugin
        self.plugins_page = PluginsPage(self._seen)
        self.settings_page = SettingsPage()
        self.help_page = HelpPage()
        help_marks.opener = self.show_help
        pages = ((self.prepare_page, "Prepare", "cube"), (self.preview_page, "Preview", "layers"),
                 (self.sequence_page, "Series", "sequence"), (self.planning_page, "Planning", "clock"),
                 (self.transition_page, "Transition", "transition"), (self.printer_page, "Printer", "printer"),
                 (self.plugins_page, "Plugins", "plugin"), (self.settings_page, "Settings", "settings"), (self.help_page, "Help", "help"))
        for page, text, icon_name in pages:
            self.stack.addWidget(page)
            btn = mark(self.sidebar.add(text, icon_name), places.TITLES.get(text, "index"))
            page.setProperty("help", places.TITLES.get(text, "index"))         # for F1, anywhere in the page
            btn.clicked.connect(lambda _=False, p=page: self.go(p))
        self.sidebar.finish()
        self.plugins_button = self.sidebar.buttons[self.stack.indexOf(self.plugins_page)]
        self.set_level(self.settings_page.level.value())
        self.settings_page.level_changed.connect(self.set_level)
        self.prepare_page.simple_wanted.connect(lambda on: self.settings_page.set_level("simple" if on else "complete"))
        self.settings_page.share_wanted.connect(self.import_profiles)
        self.prepare_page.share_wanted.connect(self.import_profiles)
        self.transition_page.share_wanted.connect(self.import_profiles)
        self.series_pages = (self.sequence_page, self.planning_page, self.transition_page)
        self.set_series(settings.load_options()["series_mode"])
        self.settings_page.series_changed.connect(self.set_series)
        self._ejects = False
        self.ws.changed.connect(lambda *_: self._series_needed())
        self.plugins_page.restart_wanted.connect(self.restart)
        self.settings_page.restart_wanted.connect(self.restart)
        self.settings_page.plugins_wanted.connect(lambda: self.go_to(self.plugins_page))
        for editor in self.prepare_page.editors.values():
            editor.plugin_wanted.connect(lambda text: (self.go_to(self.plugins_page), self.plugins_page.find(text)))
        self.printer_page.ended.connect(self._print_ended)
        self.sidebar.buttons[0].setChecked(True)

        bar = self.prepare_page.bar.actions
        first = bar.indexOf(self.prepare_page.mode_btn)
        for tip, icon, slot in (("Save the series (Ctrl+S)", "save", self.save), ("Open a series (Ctrl+O)", "folder", self.open_dialog),
                                ("New series (Ctrl+N)", "new", self.new)):
            bar.insertWidget(first, mark(self.prepare_page._icon(icon, tip, slot), "celeau-file"))

        self.snackbar = Snackbar(central)
        for page, *_ in pages:
            page.message.connect(self.snackbar.show_message)
        self.ws.message.connect(self.snackbar.show_message)
        self.ws.failed.connect(lambda title, text: dialogs.error(self, title, text))
        self.ws.file_changed.connect(self._update_title)
        self.ws.opened.connect(lambda: self.transition_page.apply(self.ws.project.transition))
        self.ws.opened.connect(lambda: self._series_needed(True))
        self.preview_page.print_requested.connect(self.print_plate)
        self.prepare_page.slice_requested.connect(self.slice_current)
        self.preview_page.slice_requested.connect(self.slice_current)
        self.prepare_page.export_requested.connect(self.export_plate)
        self.preview_page.export_requested.connect(self.export_plate)
        self.preview_page.series_requested.connect(lambda: self.show_page(2))
        self.prepare_page.import_requested.connect(self.import_dialog)
        self.sequence_page.import_requested.connect(self.import_dialog)
        self.sequence_page.prepare_requested.connect(lambda: self.show_page(0))
        self.sequence_page.save_requested.connect(self.save)
        self.sequence_page.generated.connect(self._remember)
        self.sequence_page.more_warnings = self._eject_risks
        self.sequence_page.printer_ready = lambda: self.printer_page.ready
        self.sequence_page.pause_gcode = lambda: schema.pause(self.ws.project.config["printer"])
        self.sequence_page.print_requested.connect(self._to_printer)
        self.printer_page.remake_requested.connect(self._remake)
        self.transition_page.assistant_requested.connect(self.eject_assistant)
        self.prepare_page.plates.fill.connect(self.fill_plate)
        self.sequence_page.series_changed.connect(self._series_edited)
        self.sequence_page.series_changed.connect(self.planning_page.refresh)
        for signal in (self.transition_page.saved_changed, self.settings_page.changed, self.planning_page.split_changed):
            signal.connect(self._options_changed)
        self.sequence_page.table.urls_dropped.connect(self.open_paths)
        self.setAcceptDrops(True)

        for i, btn in enumerate(self.sidebar.buttons):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self).activated.connect(lambda b=btn: None if b.isHidden() else b.click())
        for key, slot in ((QKeySequence.StandardKey.Open, self.open_dialog), (QKeySequence.StandardKey.Save, self._save_shortcut),
                          (QKeySequence.StandardKey.New, self.new), (QKeySequence("Ctrl+Shift+S"), self.save_as),
                          (QKeySequence("Ctrl+R"), self.slice_current), (QKeySequence("Ctrl+G"), self._generate_shortcut)):
            QShortcut(key, self).activated.connect(slot)
        QShortcut(QKeySequence("F1"), self).activated.connect(lambda: self.show_help(help_marks.under_mouse() or "index"))
        self.tour = Tour(self)
        self.help_page.tour_wanted.connect(self.tour.start)
        self._recovery = settings.user_config_dir() / f"recovery{SUFFIX}"
        self._autosave = QTimer(self)
        self._autosave.setInterval(120_000)
        self._autosave.timeout.connect(self.autosave)
        self._autosave.start()
        looker = updates.Updates(self)
        self.versions = NewVersions(self.notice, looker, self.settings_page.look.switch.setChecked, self.install)
        self.settings_page.watch(looker)
        self.assistant = Assistant(self)
        card = AssistantCard(self.assistant)
        card.message.connect(self.snackbar.show_message)
        self.settings_page.col.insertWidget(self.settings_page.col.indexOf(self.settings_page.level_card) + 1, card)
        QShortcut(QKeySequence.StandardKey.Paste, self.prepare_page).activated.connect(self.paste_order)
        for m in extras.active():
            if hasattr(m, "window"):
                m.window(self)
        self.ws.new()                            # with the transition of this computer
        self.planning_page.refresh()
        self._update_title()
        self.restarting, self.setup = False, None
        failed = [e.info.title for e in plugins.ALL.values() if e.on and e.error]
        if plugins.SKIPPED == "failed":
            self.snackbar.show_message("The last start did not end: your plugins were left out. See the Plugins page")
        elif failed:
            self.snackbar.show_message(f"Plugin not started: {', '.join(failed)}. See the Plugins page")

    # ------------------------------------------------------------ recovery
    def autosave(self) -> None:
        """Copy of the unsaved series, offered after a crash or a power cut."""
        p = self.ws.project
        if self.ws.is_dirty() and any(q.items or q.external for q in p.plates):
            try:
                self._recovery.parent.mkdir(parents=True, exist_ok=True)
                p.save(self._recovery)
            except (OSError, TypeError, ValueError):
                pass                             # a second chance only: never disturbs the work

    def offer_recovery(self) -> None:
        if not self._recovery.exists():
            return
        choice = dialogs.ask(self, "Recover the last series?", f"{app_info.NAME} did not close normally. "
                             "A copy of the unsaved series is available.",
                             [("discard", "Delete it", "outlined"), ("open", "Recover", "filled")], "restore")
        if choice == "open":
            try:
                self.ws.open(self._recovery)
                self.ws.path = None              # “Save” asks for a real place
                self.ws._saved = None
                self._update_title()
            except ProjectError as exc:
                dialogs.error(self, "Series not recovered", str(exc))
        if choice:
            self._recovery.unlink(missing_ok=True)

    def need_printer(self) -> bool:
        """False when no printer is described yet and the user does not do it now."""
        return self.ws.has_printer or self.prepare_page.new_printer()

    # ------------------------------------------------------------ navigation
    def show_page(self, index: int) -> None:
        if self.stack.widget(index) in self.series_pages and self.sidebar.buttons[index].isHidden():
            self.set_series(True)
        self.sidebar.buttons[index].click()

    def set_level(self, level: str) -> None:
        """Simple: one question for each part, in place of the settings."""
        if self.prepare_page.simple.on != (level == "simple"):
            self.prepare_page.set_simple(level == "simple")

    def import_profiles(self, path=None) -> None:
        if not self.transition_page._resolve_unsaved():
            return
        done = share_dialog.import_file(self, path)
        if done is None:
            return
        for kind, name in done:                          # a single profile: the one that was wanted; one that is in use: its new values
            if kind in self.ws.project.presets and (len(done) == 1 or self.ws.project.presets[kind] == name):
                self.ws.set_preset(kind, name)
        self.transition_page.reload()
        self.prepare_page.refresh()
        self.prepare_page.simple.update_all()
        options = any(kind == share.OPTIONS for kind, _name in done)
        self.snackbar.show_message(f"{len(done)} item(s) imported. Close and open the application again to use the options" if options
                                   else f"{len(done)} item(s) imported" if done else "Nothing new in this file")

    def set_series(self, on: bool) -> None:
        """Shows or hides everything about the series: an option, most printers cannot chain their prints."""
        for page in self.series_pages:
            self.sidebar.buttons[self.stack.indexOf(page)].setVisible(on)
        self.prepare_page.plates.set_series(on)
        self.prepare_page.set_series(on)
        self.preview_page.set_series(on)
        if not on and self.stack.currentWidget() in self.series_pages:
            self.show_page(0)

    def _series_needed(self, opened: bool = False) -> None:
        """Shown until the application stops, without changing the option: a series was opened, or this printer now ejects its parts."""
        p = self.ws.project
        ejects, before = p.config["printer"]["eject_enable"] is True, self._ejects
        self._ejects = ejects
        if (ejects and not before) or (opened and (p.cycles > 1 or any(q.count > 1 for q in p.plates))):
            self.set_series(True)

    def paste_order(self) -> None:
        """Ctrl+V on the Prepare page: the order that an AI wrote."""
        if order.looks_like(QGuiApplication.clipboard().text()):
            self.assistant.paste()

    def print_plate(self) -> None:
        """The plate alone, on the printer page."""
        plate = self.ws.plate
        if plate.gcode is None or not self.ws.project.is_current(plate):
            return
        folder = self._work.parent / f"{self._work.name}-plate"
        folder.mkdir(exist_ok=True)
        path = folder / f"{_safe(plate.name)}.gcode"
        try:
            path.write_text(plate.gcode, encoding="utf-8", newline="\n")
            output.finish([path])
        except (OSError, ValueError) as exc:
            dialogs.error(self, "Not sent", str(exc))
            return
        self._to_printer(path)

    def add_page(self, page: QWidget, text: str, icon_name: str) -> NavButton:
        """Page of a plugin, shown above the page of the plugins and the settings."""
        self.stack.addWidget(page)
        place = places.of(text)
        btn = mark(self.sidebar.add(text, icon_name, before=self.plugins_button), place)
        page.setProperty("help", place)
        btn.clicked.connect(lambda: self.go(page))
        if hasattr(page, "message"):
            page.message.connect(self.snackbar.show_message)
        return btn

    def go(self, page: QWidget) -> None:
        if page in (self.sequence_page, self.planning_page) and not self._prepare_series():
            self.sidebar.buttons[self.stack.currentIndex()].setChecked(True)
            return
        if page is self.lab_page:
            page.refresh()
        self.stack.setCurrentWidget(page)

    def show_help(self, place: str = "index") -> None:
        """The page of the documentation. Over a window that waits for an answer, in a window of its own."""
        waiting = QApplication.activeModalWidget()
        if waiting is not None:
            HelpWindow(waiting, place).show()
            return
        self.go_to(self.help_page)
        self.help_page.view.search.clear()
        self.help_page.view.show_page(place)

    def go_to(self, page: QWidget) -> None:
        self.sidebar.buttons[self.stack.indexOf(page)].click()

    def _seen(self) -> dict:
        """What tells which plugins would serve this user."""
        p, sessions = self.ws.project, self.printer_page.sessions.values()
        return {"config": p.plate_config(self.ws.plate), "filaments": len(p.filaments), "links": {s.link.kind for s in sessions}, "printers": len(sessions),
                "camera": any(s.cameras for s in sessions), "series": not self.sidebar.buttons[self.stack.indexOf(self.sequence_page)].isHidden(), "used": p.differing()}

    @staticmethod
    def kept_series() -> Path:
        """Where the open series waits between two starts."""
        return settings.user_config_dir() / f"restart{SUFFIX}"

    def install(self, setup: Path, version: str) -> bool:
        """Closes for the installer of a newer version, which opens it again. See gui.run_gui()."""
        self.setup = setup
        try:
            updates.installing(version)
            if self.restart():
                return True
            updates.installing("")
        except OSError as exc:
            dialogs.error(self, "Settings not saved", str(exc))
        self.setup = None
        return False

    def restart(self) -> bool:
        """Starts again with the plugins that were chosen. The open series comes back, saved or not. False: it stays."""
        if any(s.state is not None and s.state.state in ("printing", "paused") for s in self.printer_page.sessions.values()) and dialogs.ask(
                self, "A print is under way", "It goes on without the application, but nothing follows it for about a minute: a pause or an end that comes then is not seen." if self.setup else
                "It goes on without the application, but nothing follows it for a few seconds: a pause or an end that comes then is not seen.",
                [("cancel", "Cancel", "outlined"), ("restart", "Restart", "filled")], "warning") != "restart":
            return False
        if not self.transition_page._resolve_unsaved():
            return False
        again = self.kept_series()
        try:
            again.parent.mkdir(parents=True, exist_ok=True)
            self.ws.project.save(again)
            again.with_suffix(".json").write_text(json.dumps({"path": str(self.ws.path or ""), "dirty": self.ws.is_dirty(), "plate": self.ws.current,
                                                               "lacks": [r[0] for r in [*self.ws.project.lacks, *self.ws.project.plugins(settings_only=True)]]}), encoding="utf-8")
        except (OSError, TypeError, ValueError) as exc:
            dialogs.error(self, "Not restarted", f"The open series could not be kept: {exc}")
            return False
        self.restarting = True
        self.ws._saved = self.ws._state()[0]         # it is kept: no question about it
        if not self.close():
            self.restarting = False
        return self.restarting

    def reopen(self) -> bool:
        """After restart(): the series as it was. False when the application starts normally."""
        again = self.kept_series()
        if not again.exists():
            return False
        try:
            was = json.loads(again.with_suffix(".json").read_text(encoding="utf-8"))
            self.ws.open(again)
            # A plugin that was just turned off is not missing, unless its settings were in use here.
            self.ws.project.lacks = [r for r in self.ws.project.lacks if r[0] in was["lacks"] or not plugins.without(r[0])]
            self.ws.path = Path(was["path"]) if was["path"] else None
            if was["dirty"]:
                self.ws._saved = None
            self.ws.set_current(min(int(was["plate"]), len(self.ws.project.plates) - 1))
            self._update_title()
        except (OSError, ValueError, KeyError, TypeError, ProjectError) as exc:
            dialogs.error(self, "Series not recovered", str(exc))
            return False                             # the file stays: nothing is lost
        again.unlink(missing_ok=True)
        again.with_suffix(".json").unlink(missing_ok=True)
        return True

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "snackbar"):
            self.sidebar.set_compact(self.width() < COMPACT_BELOW)
            self.snackbar.reposition()

    def _update_title(self) -> None:
        self.setWindowTitle(f"{self.ws.title}[*] — {app_info.NAME}")
        self.setWindowModified(self.ws.is_dirty())

    def closeEvent(self, event):  # noqa: N802
        if not (self.transition_page._resolve_unsaved() and self._keep_changes()):
            event.ignore()
            return
        self.assistant.close()
        self.versions.download.cancel()
        self.ws.cancel()
        if self.lab_page is not None:
            self.lab_page.plans.stop()
        self.printer_page.close_all()
        self.sequence_page._watch(None)
        shutil.rmtree(self._work, ignore_errors=True)
        shutil.rmtree(self._work.parent / f"{self._work.name}-plate", ignore_errors=True)
        self._autosave.stop()
        self._recovery.unlink(missing_ok=True)
        event.accept()

    # ------------------------------------------------------------ file
    def _keep_changes(self) -> bool:
        """Offers to save the open series; False = stay."""
        p = self.ws.project
        if not self.ws.is_dirty() or (self.ws.path is None and not any(q.items or q.external for q in p.plates)):
            return True
        choice = dialogs.ask(self, "Save the series?", f"“{self.ws.title}” has unsaved changes.",
                             [("cancel", "Cancel", "text"), ("discard", "Don't save", "outlined"), ("save", "Save", "filled")], "warning")
        return self.save() if choice == "save" else choice == "discard"

    def new(self) -> None:
        if self._keep_changes():
            self.ws.new()
            self.show_page(0)

    def open_dialog(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Open a series", str(self.ws.path.parent) if self.ws.path else "", FILE_FILTER)
        if name:
            self.open_series(Path(name))

    def open_series(self, path: Path) -> bool:
        if not (self.transition_page._resolve_unsaved() and self._keep_changes()):
            return False
        try:
            self.ws.open(path)
        except ProjectError as exc:
            dialogs.error(self, "Series not opened", str(exc))
            return False
        self.show_page(0)
        self.snackbar.show_message(f"{path.stem} opened")
        return True

    def save(self) -> bool:
        return self._write(self.ws.path) if self.ws.path else self.save_as()

    def save_as(self) -> bool:
        start = self.ws.path or Path.home() / f"{i18n.tr(self.ws.title)}{SUFFIX}"
        name, _ = QFileDialog.getSaveFileName(self, "Save the series", str(start), FILE_FILTER)
        return self._write(Path(name)) if name else False

    def _write(self, path: Path) -> bool:
        try:
            self.ws.save(path)
        except (OSError, TypeError, ValueError) as exc:   # never lose work silently
            dialogs.error(self, "Series not saved", str(exc))
            return False
        self.snackbar.show_message(f"Series saved to {self.ws.path.name}")
        return True

    def _save_shortcut(self) -> None:
        if self.stack.currentWidget() is self.transition_page and self.transition_page.is_dirty():
            if self.transition_page.save():
                self.snackbar.show_message("Transition G-code saved")
        else:
            self.save()

    # ------------------------------------------------------------ slicing
    def _accept_problems(self, plates) -> bool:
        lines = [f"{p.name} — {text}" for p in plates for text in self.ws.project.problems(p)]
        if not lines:
            return True
        large = next(((p, i) for p in plates for i in p.items if i.kind == "part" and not split.fits(self.ws.project.size(i), split.room(self.ws.project.plate_config(p), 0.0))), None)
        cut = [("fit", "Make it fit…", "outlined")] if large and hasattr(self, "fit_bed") else []
        answer = dialogs.ask(self, "Check the plates", "\n".join(lines[:12]) + ("\n…" if len(lines) > 12 else ""),
                             [("slice", "Slice anyway", "text" if cut else "outlined"), *cut, ("cancel", "Go back", "filled")], "warning")
        if answer == "fit":
            self.ws.set_current(self.ws.project.plates.index(large[0]))
            self.show_page(0)
            self.fit_bed(large[1])
        return answer == "slice"

    def slice_current(self) -> None:
        self.prepare_page.simple.finish()
        plate = self.ws.plate
        if self.ws.busy or not plate.items:
            return
        if self.ws.project.is_current(plate):
            self.show_page(1)
            return
        if self.need_printer() and self._accept_problems([plate]):
            def done(ok: bool) -> None:
                self.ws.queue_done.disconnect(done)
                if ok:
                    self.show_page(1)
            self.ws.queue_done.connect(done)
            self.ws.slice([plate])

    def slice_all(self) -> bool:
        """Slices every outdated plate; False when cancelled or failed."""
        self.prepare_page.simple.finish()
        todo = self.ws.outdated()
        if not todo:
            return True
        if self.ws.busy or not self.need_printer() or not self._accept_problems(todo):
            return False
        dlg = QProgressDialog("Slicing the plates…", "Cancel", 0, len(todo) * 100, self)
        dlg.setWindowTitle(app_info.NAME)
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(300)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        state = {"done": 0, "ok": None}

        def tick(f: float) -> None:
            dlg.setValue(int((state["done"] + f) * 100))

        def one(_id: str) -> None:
            state["done"] += 1

        def end(ok: bool) -> None:
            state["ok"] = ok
            loop.quit()
        loop = QEventLoop()
        self.ws.progress.connect(tick)
        self.ws.sliced.connect(one)
        self.ws.queue_done.connect(end)
        dlg.canceled.connect(self.ws.cancel)
        self.ws.slice(todo)
        if state["ok"] is None:
            loop.exec()
        for signal, slot in ((self.ws.progress, tick), (self.ws.sliced, one), (self.ws.queue_done, end)):
            signal.disconnect(slot)
        dlg.close()
        dlg.deleteLater()
        return bool(state["ok"])

    def export_plate(self) -> None:
        plate = self.ws.plate
        if plate.gcode is None:
            return
        folder = self.ws.path.parent if self.ws.path else Path.home()
        name, _ = QFileDialog.getSaveFileName(self, "Export the plate", str(folder / f"{_safe(plate.name)}.gcode"), output.filters())
        if name:
            path = Path(name) if Path(name).suffix else Path(name + ".gcode")
            try:
                path.write_text(plate.gcode, encoding="utf-8", newline="\n")
                output.finish([path])
                self.snackbar.show_message(f"{path.name} exported")
            except (OSError, ValueError) as exc:
                dialogs.error(self, "Not exported", str(exc))

    # ------------------------------------------------------------ series
    def _prepare_series(self) -> bool:
        """Slices what is missing, then shows the plates on the series page."""
        if not self.slice_all():
            return False
        self.sync_series()
        return True

    def sync_series(self) -> None:
        p = self.ws.project
        plates = [q for q in p.plates if q.gcode is not None]
        self._files = {}
        for old in self._work.iterdir():
            old.unlink()
        if not plates:
            self.sequence_page.clear()
            return
        items = []
        for rank, q in enumerate(plates, 1):
            stem, n = _safe(q.name), 1
            name = f"{stem}.gcode"
            while name.lower() in {k.lower() for k in self._files}:
                n += 1
                name = f"{stem}_{n}.gcode"
            self._files[name] = q.id
            (self._work / name).write_text(q.gcode, encoding="utf-8", newline="\n")
            items.append(csv_parser.SerieItem(rank=rank, filename=name, occurrences=q.count))
        csv_parser.write_serie_csv(self._work / series.SERIE_CSV_NAME, csv_parser.SerieConfig(cycles=p.cycles, items=items))
        c = p.config["printer"]
        limits = job.limits(c)
        self._syncing = True
        try:
            self.sequence_page.pause_every = p.pause_every
            self.sequence_page.load_plates(self._work, self.ws.title, limits, self.ws.path.parent if self.ws.path else Path.home())
        finally:
            self._syncing = False
        self.planning_page.refresh()

    def _series_edited(self) -> None:
        if self._syncing or self.sequence_page.selected_folder != self._work:
            return
        rows = [(self._files[path.name], n) for path, n in self.sequence_page.table.rows()]
        self.ws.set_series([k for k, _ in rows], dict(rows), self.sequence_page.series_cycles(),
                           self.sequence_page.pause_every)

    def import_dialog(self) -> None:
        name = QFileDialog.getExistingDirectory(self, "Folder of tagged G-code files")
        if name:
            self.import_folder(Path(name))

    def import_folder(self, folder: Path) -> bool:
        """Adds the tagged G-code files of a folder as plates of the open series."""
        loaded = series.load_folder(folder)
        if loaded is None:
            dialogs.error(self, "No G-code files", f"No .gcode, .gco or .g file was found in:\n{folder}")
            return False
        if loaded.issues or loaded.csv_errors:
            wanted = []
            dialogs.ValidationReportDialog(self, loaded.issues, loaded.csv_errors, [],
                                           on_tag=(lambda: wanted.append(1)) if loaded.issues else None).exec()
            if wanted:
                dlg = TaggingDialog(self, folder, [i.path for i in loaded.issues])
                dlg.exec()
                if dlg.result_key == "write" and dlg.written:
                    more = series.load_folder(dlg.target_dir)
                    if more:
                        loaded.valid_files += [f for f in more.valid_files if f in dlg.written]
        if not loaded.valid_files:
            return False
        fresh = not any(q.items or q.external for q in self.ws.project.plates)
        for path, count in loaded.rows():
            self.ws.add_gcode(path.stem, path.read_text(encoding="utf-8", errors="replace"), count)
        if loaded.csv_config and fresh:
            self.ws.project.cycles = loaded.csv_config.cycles
        self.ws.commit()
        self.ws.plate_changed.emit()
        self.show_page(2)
        self.snackbar.show_message(f"{len(loaded.valid_files)} G-code file(s) added to the series")
        return True

    # ------------------------------------------------------------ shared series state (planning, sheet)
    def schedule_for(self, numbers: list[int] | None = None):
        page = getattr(self, "planning_page", None)
        return page.build_schedule(numbers) if page is not None else None

    def transition_duration(self) -> float | None:
        return self.transition_page.duration_s()

    def series_parts(self):
        return self.sequence_page.series_parts()

    def series_rows(self):
        return self.sequence_page.series_rows()

    def series_cycles(self) -> int:
        return self.sequence_page.series_cycles()

    def series_folder(self) -> Path:
        return self.sequence_page.series_folder()

    def series_warnings(self):
        return self.sequence_page.series_warnings()

    def _options_changed(self) -> None:
        self.ws.set_transition(self.transition_page.snapshot())
        self.sequence_page.refresh_warnings()
        self.sequence_page.refresh_estimates()
        self.planning_page.refresh()

    def current_transition(self) -> tuple[str, str]:
        page = self.transition_page
        return page.active, page.saved_text

    def transition_for_generation(self) -> str | None:
        page = self.transition_page
        if not page.is_dirty():
            return page.saved_text
        choice = dialogs.ask(
            self, "Unsaved transition",
            "The transition G-code has unsaved changes. Which version should be "
            "inserted between the parts?",
            [("cancel", "Cancel", "text"), ("saved", "Use saved version", "outlined"),
             ("save", "Save and use", "filled")], "warning")
        if choice == "save":
            return page.saved_text if page.save() else None
        return page.saved_text if choice == "saved" else None

    def _generate_shortcut(self) -> None:
        self.show_page(2)
        if self.stack.currentWidget() is self.sequence_page and self.sequence_page.generate_btn.isEnabled():
            self.sequence_page.generate_gcode()

    def _remember(self, plan, output) -> None:  # output: list of written files
        self.last_plan, self.last_output = plan, output
        self.printer_page.set_file(output[0])
        if self.lab_page is None:
            return                          # a classic slicer keeps no history
        try:
            self._record(output)
        except (OSError, sqlite3.Error) as exc:
            self.snackbar.show_message(f"History not saved: {exc}")

    def _record(self, output) -> None:
        """Keeps what each part was made of, to find it again from its number."""
        p = self.ws.project
        plates = []
        for q in p.plates:
            if not q.count:
                continue
            parts = [i for i in q.items if i.kind == "part"]
            alone = len(parts) == 1         # its own settings are then those of the whole plate
            config = {} if q.external else p.item_config(q, parts[0]) if alone else p.plate_config(q)
            names = [p.filaments[s]["preset"] for s in sorted(p.used_slots(q))] if parts and p.extra else [p.presets["filament"]]
            plates.append({"name": q.name, "count": q.count, "pieces": sum(len(i.copies) for i in parts),
                           "filament": " + ".join(dict.fromkeys(names)), "settings": lab.conditions(config),
                           "objects": [{"name": i.name, "changes": {} if alone else i.overrides} for i in parts]})
        for path in output:
            job = jobs.find(path.name, path.stat().st_size)
            if job is not None:
                lab.add_print(job.file, job.size, job.title, job.total, job.numbers, plates)

    def _print_ended(self, file: str, size, state: str, done: int) -> None:
        try:
            lab.outcome(file, size, state, done)
        except (OSError, sqlite3.Error):
            pass                            # the history is a convenience, the print is over

    # ------------------------------------------------------------ ejection, quantities, printer
    def _eject_risks(self) -> list[gcode_meta.CompatWarning]:
        p = self.ws.project
        out = [gcode_meta.CompatWarning(f"Ejection: {q.name}", text)
               for q in p.plates if q.count for text in eject.risks(p, q)]
        gcode = self.current_transition()[1]
        if "EJECT_PART" in gcode.upper() and not p.config["printer"]["eject_enable"]:
            out.append(gcode_meta.CompatWarning("The transition ejects the parts, but the printer does not say it", "The checks of the ejection (height, belt, thickness) are therefore off. "
                                                "Turn on “Parts are ejected automatically” in the settings of the printer, then save its profile."))
        if not p.config["printer"]["eject_enable"] and "PAUSE" not in gcode.upper() and eject.homes_z(gcode):
            out.append(gcode_meta.CompatWarning(HOMES_Z, HOMES_Z_DETAIL))
        return out

    def eject_assistant(self) -> None:
        dlg = EjectDialog(self, lambda: self.ws.project.config["printer"], lambda k, v: self.ws.set_value("series", k, v))
        dlg.exec()
        if dlg.result_key == "use" and self.transition_page.use_block(eject.PRESET, eject.TRANSITION):
            self.ws.set_value("series", "eject_enable", True)
            self.snackbar.show_message("Transition ready: the EJECT_PART macro must be in printer.cfg")

    def fill_plate(self) -> None:
        plate = self.ws.plate
        if not self.need_printer():
            return
        reason = fill.check(plate)
        if reason:
            dialogs.error(self, "Not possible for this plate", reason)
            return
        dlg = FillDialog(self, self.ws.project, plate, self.transition_duration(), settings.load_options()["startup_s"])
        dlg.exec()
        choice = dlg.choice() if dlg.result_key == "apply" else None
        if choice is not None:
            plate.items = choice.items
            plate.count = choice.plates
            self.ws.commit()

    def _to_printer(self, path: Path) -> None:
        self.printer_page.set_file(path)
        self.sidebar.buttons[self.stack.indexOf(self.printer_page)].click()

    def _remake(self, parts: str) -> None:
        self.show_page(2)
        if self.stack.currentWidget() is self.sequence_page and self.sequence_page.generate_btn.isEnabled():
            self.sequence_page.generate_gcode(parts=parts)
        else:
            dialogs.info(self, "Open the series first", "The parts are generated from the open series, with the same order and cycles.")

    # ------------------------------------------------------------ drag & drop
    @staticmethod
    def _local_paths(event) -> list[Path]:
        data = event.mimeData()
        return [Path(u.toLocalFile()) for u in data.urls() if u.isLocalFile()] if data.hasUrls() else []

    def dragEnterEvent(self, event):  # noqa: N802
        if self._local_paths(event):
            event.acceptProposedAction()

    dragMoveEvent = dragEnterEvent  # noqa: N815

    def dropEvent(self, event):  # noqa: N802
        paths = self._local_paths(event)
        if paths:
            event.acceptProposedAction()
            self.open_paths(paths)

    def open_paths(self, paths: list[Path]) -> None:
        """Dropped files: a series, models, or a folder / files of tagged G-code."""
        shared = next((p for p in paths if p.suffix.lower() == share.SUFFIX), None)
        if shared is not None:
            self.import_profiles(shared)
            return
        file = next((p for p in paths if p.suffix.lower() == SUFFIX), None)
        models = [p for p in paths if p.suffix.lower() in EXTENSIONS]
        if file is not None:
            self.open_series(file)
        elif models:
            self.show_page(0)
            self.prepare_page.add_files(models)
        else:
            folders = {p if p.is_dir() else p.parent for p in paths if p.exists()}
            if len(folders) != 1:
                self.snackbar.show_message("Drop models, a .celeau series, or one folder of G-code files")
            else:
                self.import_folder(folders.pop())


def _safe(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" .") or "plate"
