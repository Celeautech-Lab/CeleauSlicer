"""Ejection assistant: settings of the belt, transition block and Klipper macro."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from slicer import eject, schema
from ui import dialogs, theme
from ui.dialogs import Dialog
from ui.settings_panel import SettingsPanel
from ui.widgets import label


class EjectDialog(Dialog):
    """``values`` is the printer configuration of the open series, edited through ``change``."""

    def __init__(self, parent, values: dict, change):
        super().__init__(parent, "Ejection assistant", "transition", width=900)
        self.values, self._change = values, change
        self.body.addWidget(label(
            "The macro cools the bed until the part comes off, advances the belt to its next hole, then reheats. "
            "Paste it in printer.cfg, fill every <SET_…> value and try it without a part, with the emergency stop "
            "within reach. It has never run on your machine.", "Muted", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(16)
        self.panel = SettingsPanel((schema.PRINTER,), pages=("Ejection",))
        self.panel.setFixedWidth(370)
        self.panel.edited.connect(self._edited)
        self.panel.reset.connect(lambda key: self._edited(key, schema.BY_KEY[key].default))
        self.panel.invalid.connect(lambda text: self.state.setText(text))
        row.addWidget(self.panel)
        right = QVBoxLayout()
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(theme.mono_font(12))
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setAccessibleName("Klipper macro")
        self.text.setMinimumHeight(420)
        right.addWidget(self.text, 1)
        self.state = label("", "Muted", wrap=True)
        right.addWidget(self.state)
        row.addLayout(right, 1)
        self.body.addLayout(row, 1)
        self.add_button("close", "Close", "text")
        self.add_button("copy", "Copy the macro", "outlined", closes=False, on_click=self.copy)
        self.add_button("save", "Save the macro…", "outlined", closes=False, on_click=self.save)
        self.add_button("use", "Use this transition", "filled", "check")
        self.refresh()

    def _edited(self, key: str, value) -> None:
        self._change(key, value)
        self.refresh()

    def refresh(self) -> None:
        self.panel.set_values(lambda key: (self.values()[key], self.values()[key] != schema.BY_KEY[key].default))
        self.text.setPlainText(eject.macro(self.values()))
        self.state.setText("\n".join(eject.problems(self.values())))

    def copy(self) -> None:
        QApplication.clipboard().setText(self.text.toPlainText())
        self.state.setText("Macro copied")

    def save(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, "Save the macro", str(Path.home() / "eject_part.cfg"), "Klipper (*.cfg)")
        if name:
            try:
                Path(name).write_text(self.text.toPlainText(), encoding="utf-8", newline="\n")
                self.state.setText(f"{Path(name).name} saved")
            except OSError as exc:
                dialogs.error(self, "Not saved", str(exc))
