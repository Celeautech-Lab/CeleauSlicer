"""Copy, paste, apply everywhere, profiles: the settings of one object or of one plate, as a whole."""

from __future__ import annotations

import json

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMenu, QWidget

import share
from slicer import profiles
from ui import dialogs, share_dialog
from ui.widgets import Button

FORMAT = "celeau-settings"


def to_text(values: dict, level: str) -> str:
    """Goes through the clipboard as text: also from one window, or one computer, to another."""
    return json.dumps({"format": FORMAT, "level": level, "values": values}, ensure_ascii=False)


def from_text(text: str) -> dict | None:
    if FORMAT not in text or len(text) > 2_000_000:
        return None
    try:
        data = json.loads(text)
        return data["values"] if data.get("format") == FORMAT and isinstance(data["values"], dict) else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _named(menu: QMenu, name: str, slot) -> None:
    """Entry with a name typed by the user: never translated, and "&" is a letter."""
    menu.addAction("", lambda: slot(name)).setText(name.replace("&", "&&"))


class SettingsBar(QWidget):
    message = Signal(str)
    share_wanted = Signal(object)

    def __init__(self, ws, level: str, parent=None):
        super().__init__(parent)
        self.ws, self.level = ws, level
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.copy_btn = self._button("Copy", "copy", "Copy these settings (Ctrl+Shift+C)", self.copy)
        self.paste_btn = self._button("Paste", "file", "Paste the copied settings (Ctrl+Shift+V): they replace those that are here", self.paste)
        self.apply_btn = self._button("Apply to", "layers", "Give these settings to others")
        self.profiles_btn = self._button("Profiles", "tag", "Save these settings under a name, or use saved ones")
        for b in (self.copy_btn, self.paste_btn, self.apply_btn, self.profiles_btn):
            row.addWidget(b)
        row.addStretch(1)
        self.apply_menu, self.profiles_menu = QMenu(self), QMenu(self)
        self.apply_btn.setMenu(self.apply_menu)
        self.profiles_btn.setMenu(self.profiles_menu)
        self.apply_menu.aboutToShow.connect(self._fill_apply)
        self.profiles_menu.aboutToShow.connect(self._fill_profiles)

    @staticmethod
    def _button(text: str, icon: str, tip: str, slot=None) -> Button:
        b = Button(text, icon, "small")
        b.setToolTip(tip)
        if slot is not None:
            b.clicked.connect(lambda _=False: slot())
        return b

    # ------------------------------------------------------------ actions
    def copy(self) -> None:
        values = self.ws.own_settings(self.level)
        if values is None:
            self.message.emit("Select an object first")
            return
        QApplication.clipboard().setText(to_text(values, self.level))
        self.message.emit(f"{len(values)} settings copied" if values else "No setting of its own: pasting will bring back those of the series")

    def paste(self) -> None:
        values = from_text(QApplication.clipboard().text())
        if values is None:
            self.message.emit("No settings to paste: copy those of an object or of a plate first")
        elif self.ws.give_settings(self.level, values):
            self.message.emit("Settings pasted")
        else:
            self.message.emit("Select an object first")

    def _fill_apply(self) -> None:
        m = self.apply_menu
        m.clear()
        if self.level == "object":
            m.addAction("All the objects of this plate", lambda: self._spread(False))
            m.addAction("All the objects of the series", lambda: self._spread(True))
        else:
            m.addAction("All the plates", lambda: self._spread(True))
            m.addAction("The whole series: they become the usual settings", self._promote)

    def _spread(self, everywhere: bool) -> None:
        n = self.ws.spread_settings(self.level, everywhere)
        self.message.emit("Select an object first" if n is None else "There is no other one" if n == 0
                          else f"Settings given to {n} other object(s)" if self.level == "object" else f"Settings given to {n} other plate(s)")

    def _promote(self) -> None:
        self.ws.promote_plate()
        self.message.emit("These settings are now those of the series")

    def _fill_profiles(self) -> None:
        m = self.profiles_menu
        m.clear()
        names = profiles.names(profiles.OBJECT)
        for n in names:
            _named(m, n, self.use)
        if names:
            m.addSeparator()
        m.addAction("Save these settings as a profile…", self.save)
        if names:
            for text, slot in (("Export a profile", self.export), ("Delete a profile", self.delete)):
                out = m.addMenu(text)
                for n in names:
                    _named(out, n, slot)
        m.addAction("Import…", lambda: self.share_wanted.emit(None))

    def use(self, name: str) -> None:
        if self.ws.give_settings(self.level, profiles.get(profiles.OBJECT, name)):
            self.message.emit(f"Profile applied: {name}")
        else:
            self.message.emit("Select an object first")

    def save(self) -> None:
        from ui.transition_page import ask_name
        values = self.ws.own_settings(self.level)
        if not values:
            self.message.emit("Select an object first" if values is None else "Nothing to save: no setting is different from those of the series")
            return
        name = ask_name(self.window(), "Save as an object profile", "", set())
        if not name:
            return
        if name in profiles.names(profiles.OBJECT) and dialogs.ask(
                self.window(), "Replace this profile?", f"“{name}” already exists.",
                [("cancel", "Cancel", "outlined"), ("replace", "Replace", "filled")], "warning") != "replace":
            return
        try:
            profiles.save(profiles.OBJECT, name, values)
        except (OSError, ValueError) as exc:
            dialogs.error(self.window(), "Profile not saved", str(exc))
            return
        self.message.emit(f"Profile saved: {name}")

    def export(self, name: str) -> None:
        if text := share_dialog.export_one(self.window(), share.Entry(profiles.OBJECT, name, profiles.get(profiles.OBJECT, name))):
            self.message.emit(text)

    def delete(self, name: str) -> None:
        if dialogs.ask(self.window(), "Delete this profile?", f"{name} will be deleted. This cannot be undone.",
                       [("cancel", "Cancel", "outlined"), ("delete", "Delete", "filled")], "warning") == "delete":
            profiles.delete(profiles.OBJECT, name)
