"""First opening on this computer: the language, and whether a guide is wanted. Asked once, before the window is made."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

import app_info
import assistant
import resources
import settings
from slicer import profiles
from slicer.schema import PRINTER
from ui import i18n
from ui.dialogs import Dialog
from ui.widgets import IconLabel, Segmented, label

FIRST, KNOWN = "first", "known"
LEVELS = {"simple": "You say what each part is for, the software sets the rest and explains it.", "complete": "Every setting: for the series, a plate or an object."}


class Choice(QPushButton):
    """One answer in a frame: a title and what follows from it."""

    def __init__(self, icon: str, title: str, text: str):
        super().__init__()
        self.setObjectName("Choice")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setAccessibleDescription(i18n.tr(text))
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 10, 18, 10)
        row.setSpacing(16)
        row.addWidget(IconLabel(icon, 26))
        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.addStretch(1)
        for content, look in ((title, "CardTitle"), (text, "Muted")):
            lab = label(content, look, wrap=True)
            texts.addWidget(lab)
        texts.addStretch(1)
        row.addLayout(texts, 1)
        for w in self.findChildren(QLabel):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class WelcomeDialog(Dialog):
    def __init__(self, language: str, who: str = FIRST, level: str = ""):
        super().__init__(None, f"Welcome to {app_info.NAME}", None, width=600, help="")
        self.language, self.who, self._level = language, who, level
        head = self.layout().itemAt(0).layout()
        picture = QLabel()
        pm = QPixmap(str(resources.asset("icon", "app_icon.png"))).scaled(112, 112, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(2)
        picture.setPixmap(pm)
        head.insertWidget(0, picture)
        tongue = self.tongue = Segmented([("en", "English"), ("fr", "Français")], language)
        tongue.changed.connect(self._speak)
        head.addWidget(tongue, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addWidget(label("From your 3D models to the file that your printer reads, one part or a whole series. Everything stays on this computer.", "Muted", wrap=True))
        self.body.addSpacing(4)
        self.group = QButtonGroup(self)
        self.choices = {FIRST: Choice("star", "I am using CeleauSlicer for the first time", "A guide shows the way in the real window, from the printer to the file to print. It can be stopped at any time."),
                        KNOWN: Choice("bolt", "I already know slicers", "Straight to the description of the printer. The guide stays in the Help tab.")}
        for key, c in self.choices.items():
            self.group.addButton(c)
            c.setChecked(key == who)
            c.clicked.connect(lambda _=False, k=key: self._chosen(k))
            self.body.addWidget(c)
        self.body.addSpacing(6)
        self.body.addWidget(label("How much do you want to set yourself?", "Strong"))
        self.level = Segmented([("simple", "Simple"), ("complete", "Complete")], level or self._usual())
        self.level.changed.connect(self._level_chosen)
        self.body.addWidget(self.level)
        self.about = label("", "Muted", wrap=True)
        self.body.addWidget(self.about)
        self.body.addWidget(label("It can be changed at any time, at the top of the Prepare page.", "Muted", wrap=True))
        self._explain()
        self.add_button("start", "Let's go", "filled", default=True)

    def _usual(self) -> str:
        return "simple" if self.who == FIRST else "complete"

    def _chosen(self, who: str) -> None:
        self.who = who
        if not self._level:                      # until the user says otherwise
            self.level._buttons[self._usual()].setChecked(True)
            self._explain()

    def _level_chosen(self, level: str) -> None:
        self._level = level
        self._explain()

    def _explain(self) -> None:
        self.about.setText(LEVELS[self.level.value()])

    def _speak(self, language: str) -> None:
        """Written again in the other language: see ask()."""
        if language != self.language:
            self.language = language
            self.result_key = "language"
            self.accept()


def wanted() -> bool:
    """Never answered, and no printer: this computer has not been used yet. Not when an AI is allowed: it may have opened
    the application itself, and nobody would be there to answer."""
    return not settings.load_options()["welcomed"] and not profiles.names(PRINTER) and not assistant.load().on


def ask() -> str:
    """Shows the window and keeps the answers; FIRST, KNOWN, or "" when it was closed."""
    app = QApplication.instance()
    app.setQuitOnLastWindowClosed(False)         # the real window comes after it
    language, who, level = settings.load_language(), FIRST, ""
    language = i18n.choose(language)
    while True:
        dlg = WelcomeDialog(language, who, level)
        dlg.exec()
        who, level, answer = dlg.who, dlg._level, dlg.result_key
        if answer != "language":
            break
        language = dlg.language
        i18n.set_language(language)
    try:
        settings.save_language(language)
        settings.save_options(welcomed=True, **({"simple_mode": dlg.level.value() == "simple"} if answer == "start" else {}))
    except OSError:
        pass                                     # asked again next time
    app.setQuitOnLastWindowClosed(True)
    return who if answer == "start" else ""
