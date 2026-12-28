"""Export and import of the profiles: everything, or one printer, one filament, one profile."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHeaderView, QTreeWidget, QTreeWidgetItem

import share
from ui import dialogs
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.widgets import Button, SwitchRow, label

FILTER = f"Profiles of CeleauSlicer (*{share.SUFFIX})"
STATES = {"new": "Not here yet", "same": "Already here", "other": "Different here"}


class _Tree(QTreeWidget):
    """Entries by kind, each with a box to tick."""

    def __init__(self, entries: list[share.Entry], states: list[str] | None = None):
        super().__init__()
        self.entries, self.rows = entries, []
        self.setColumnCount(2 if states else 1)
        self.setHeaderHidden(True)
        self.setMinimumHeight(300)
        self.setAccessibleName("What to take")
        for kind, title in share.KINDS.items():
            here = [k for k, e in enumerate(entries) if e.kind == kind]
            if not here:
                continue
            top = QTreeWidgetItem(self, [tr(title)])
            top.setFlags(top.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            for k in here:
                name = tr(entries[k].name) if kind == share.OPTIONS else entries[k].name
                row = QTreeWidgetItem(top, [name] + ([tr(STATES[states[k]])] if states else []))
                same = bool(states) and states[k] == "same"
                row.setCheckState(0, Qt.CheckState.Unchecked if same else Qt.CheckState.Checked)
                row.setDisabled(same)
                self.rows.append((k, row))
        self.expandAll()
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        if states:
            self.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

    def tick(self, on: bool) -> None:
        for _k, row in self.rows:
            if not row.isDisabled():
                row.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)

    def chosen(self) -> list[share.Entry]:
        return [self.entries[k] for k, row in self.rows if row.checkState(0) == Qt.CheckState.Checked]


def _tick_all(tree: _Tree) -> Button:
    b = Button("Tick or untick everything", "check", "text")
    b.clicked.connect(lambda: tree.tick(not tree.chosen()))
    return b


class ExportDialog(Dialog):
    def __init__(self, parent):
        super().__init__(parent, "Export the profiles", "save", width=520)
        self.body.addWidget(label("In one file, to keep a copy, change computer or share. Never in it: the address, the keys and the passwords "
                                  "of your printers, nor the history of your prints.", "Muted", wrap=True))
        self.tree = _Tree(share.everything())
        self.body.addWidget(self.tree, 1)
        self.body.addWidget(_tick_all(self.tree), 0, Qt.AlignmentFlag.AlignLeft)
        self.add_button("cancel", "Cancel", "outlined")
        self.add_button("export", "Export…", "filled", "save", closes=False, on_click=self.save, default=True)
        self.saved: Path | None = None

    def save(self) -> None:
        wanted = self.tree.chosen()
        if wanted and (path := ask_where(self, wanted[0].name if len(wanted) == 1 else "CeleauSlicer")) and write(self, path, wanted):
            self.saved = path
            self.accept()


class ImportDialog(Dialog):
    def __init__(self, parent, path: Path, entries: list[share.Entry]):
        super().__init__(parent, "Import profiles", "folder", width=560)
        self.taken: list[tuple[str, str]] = []
        states = [share.state(e) for e in entries]
        name = label(path.name, "Strong")
        name.setProperty("raw", True)
        self.body.addWidget(name)
        self.tree = _Tree(entries, states)
        self.body.addWidget(self.tree, 1)
        self.body.addWidget(_tick_all(self.tree), 0, Qt.AlignmentFlag.AlignLeft)
        self.replace = SwitchRow("Replace mine when the name is the same", "Off: both are kept, the new one gets a number.", False)
        self.replace.setVisible("other" in states)
        self.body.addWidget(self.replace)
        if any(e.kind == share.OPTIONS for e in entries):
            self.body.addWidget(label("The options replace yours: untick them to keep your own.", "Muted", wrap=True))
        if any(e.kind in (share.PRINTER, share.TRANSITION) for e in entries):
            self.body.addWidget(label("A printer or a transition holds G-code that will run on your machine: read it before the first print, "
                                      "above all when it comes from someone else.", "Muted", wrap=True))
        self.add_button("cancel", "Cancel", "outlined")
        self.add_button("import", "Import", "filled", "check", closes=False, on_click=self.take, default=True)

    def take(self) -> None:
        try:
            self.taken = share.install(self.tree.chosen(), self.replace.isChecked())
        except (OSError, ValueError) as exc:
            dialogs.error(self, "Not everything was imported", str(exc))
        self.result_key = "import"
        self.accept()


# ------------------------------------------------------------ used from the menus
def ask_where(parent, name: str) -> Path | None:
    safe = "".join(c if c.isalnum() or c in " ._-()" else "_" for c in name).strip() or "profile"
    path, _ = QFileDialog.getSaveFileName(parent, "Export", str(Path.home() / f"{safe}{share.SUFFIX}"), FILTER)
    return Path(path) if path else None


def write(parent, path: Path, entries: list[share.Entry]) -> bool:
    try:
        share.write(path, entries)
        return True
    except OSError as exc:
        dialogs.error(parent, "Not exported", str(exc))
        return False


def export_one(parent, entry: share.Entry) -> str:
    """Message to show, empty when nothing was done."""
    path = ask_where(parent, entry.name)
    return tr(f"{path.name} exported") if path and write(parent, path, [entry]) else ""


def import_file(parent, path: Path | None = None) -> list[tuple[str, str]] | None:
    """(kind, name) of what was added, None when nothing was done."""
    if path is None:
        name, _ = QFileDialog.getOpenFileName(parent, "Import profiles", str(Path.home()), FILTER)
        if not name:
            return None
        path = Path(name)
    try:
        entries = share.read(path)
    except share.ShareError as exc:
        dialogs.error(parent, "Nothing imported", str(exc))
        return None
    dlg = ImportDialog(parent, path, entries)
    dlg.exec()
    return dlg.taken if dlg.result_key == "import" else None
