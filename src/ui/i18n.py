"""Interface in French or English.

The code and its files (G-code, .celeau, command line) stay in English; texts
are translated when a widget receives them. ``install()`` wraps the Qt methods
that show a text, once, before the first window. A widget with the property
``raw`` (names typed by the user) is left alone.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from functools import lru_cache

from PySide6 import QtGui, QtWidgets as W
from PySide6.QtCore import QLocale

LANGUAGES = (("en", "English"), ("fr", "Français"), ("system", "System"))
language = "en"
MAC = sys.platform == "darwin"
_exact: dict[str, str] = {}
_templates: list[tuple] = []


def _load() -> None:
    import extras
    from ui.fr import TEXTS
    _exact.clear()
    _templates.clear()
    ours = [TEXTS.strip("\n"), *(m.FRENCH.strip("\n") for m in extras.ALL.values() if not hasattr(m, "EXTERNAL"))]
    known = {line.partition(" => ")[0] for text in ours for line in text.splitlines()}
    theirs = [line for m in extras.ALL.values() if hasattr(m, "EXTERNAL") for line in m.FRENCH.splitlines() if line.partition(" => ")[0] not in known]
    for line in "\n".join([*ours, *theirs]).splitlines():         # a plugin of someone else cannot change our texts
        en, _, fr = line.partition(" => ")
        en, fr = en.replace("\\n", "\n").strip(), fr.replace("\\n", "\n").strip()
        if not re.search(r"\{\d\}", en):
            _exact[en] = fr
            continue
        pieces = re.split(r"\{(\d)\}", en)
        pattern = "".join(re.escape(p) if k % 2 == 0 else f"(?P<v{p}>.+?)" for k, p in enumerate(pieces))
        _templates.append((sum(map(len, pieces[::2])), re.compile(pattern, re.S), fr, "\n" in en))
    _templates.sort(key=lambda t: -t[0])            # the most precise first


@lru_cache(4096)
def tr(text: str) -> str:
    """French text, or the same text when the language is English or nothing matches."""
    if language != "fr" or not text or not re.search("[A-Za-z]", text):
        return text
    if text != (bare := text.strip()):
        start = text.index(bare)
        return text[:start] + tr(bare) + text[start + len(bare):]
    if text in _exact:
        return _exact[text]
    for _n, pattern, fr, lines in _templates:
        if lines or "\n" not in text:
            if m := pattern.fullmatch(text):
                values = {k[1:]: tr(v) for k, v in m.groupdict().items()}
                return re.sub(r"\{(\d)\}", lambda x: values[x[1]], fr)
    if "\n" in text:
        return "\n".join(tr(line) for line in text.split("\n"))
    for sep in (" — ", ", ", " · "):                # lists built from known texts
        if sep in text:
            done = [tr(p) for p in text.split(sep)]
            if done != text.split(sep):
                return sep.join(done)
    return text


def fill(template: str, *values: str) -> str:
    """The sentence in the language of the user around names that are left as they are: fill("By {0}", author)."""
    return re.sub(r"\{(\d)\}", lambda x: values[int(x[1])], tr(template))


def keys(text: str) -> str:
    """The shortcuts as they are on this computer: Qt already takes the Cmd key of a Mac for Ctrl."""
    return re.sub(r"\bCtrl\b", "Cmd", text) if MAC else text


def plain(text: str) -> str:
    """Without accents nor capitals, to search."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def choose(wanted: str) -> str:
    """Language to use for a stored choice."""
    if wanted in ("fr", "en"):
        return wanted
    return "fr" if QLocale.system().language() == QLocale.Language.French else "en"


def set_language(wanted: str) -> None:
    global language
    language = choose(wanted)
    tr.cache_clear()
    if language == "fr":
        _load()
        locale = QLocale(QLocale.Language.French, QLocale.Country.France)
        locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
        QLocale.setDefault(locale)
    else:
        QLocale.setDefault(QLocale.c())


def _wrap(cls, name: str) -> None:
    original = getattr(cls, name)
    if hasattr(original, "__wrapped__"):            # inherited from a class done already: a text translated twice changes meaning
        return

    def method(self, *args, **kwargs):
        if (language == "fr" or MAC) and (name == "__init__" or not self.property("raw")):
            done, out = False, []
            for a in args:
                if type(a) is str and not (done and cls is W.QComboBox):    # the second text of an entry is its value
                    a, done = keys(tr(a)), True
                elif type(a) is list:
                    a = [keys(tr(x)) if type(x) is str else x for x in a]
                out.append(a)
            args = out
        return original(self, *args, **kwargs)
    method.__name__ = name
    method.__wrapped__ = original
    setattr(cls, name, method)


def _wrap_static(cls, name: str) -> None:
    original = getattr(cls, name)

    def function(parent=None, title="", folder="", filters="", *args, **kwargs):
        if name == "getExistingDirectory":
            return original(parent, tr(title), folder, *([filters] if filters else []))
        from ui import places
        out = original(parent, tr(title), places.start(folder, filters), tr(filters), *args, **kwargs)
        places.keep(out[0], filters)
        return out
    function.__wrapped__ = original
    setattr(cls, name, staticmethod(function))


def install() -> None:
    if hasattr(W.QLabel.setText, "__wrapped__"):
        return
    for cls, names in (
            (W.QLabel, ("__init__", "setText")), (W.QAbstractButton, ("setText",)), (W.QPushButton, ("__init__", "setText")), (W.QCheckBox, ("__init__",)),
            (W.QWidget, ("setToolTip", "setAccessibleName", "setWindowTitle")), (W.QLineEdit, ("setPlaceholderText",)), (W.QPlainTextEdit, ("setPlaceholderText",)), (W.QTextEdit, ("setPlaceholderText",)),
            (W.QMenu, ("addAction", "addMenu")), (QtGui.QAction, ("setToolTip",)), (W.QComboBox, ("addItem", "setItemText")),
            (W.QTableWidget, ("setHorizontalHeaderLabels",)), (W.QDoubleSpinBox, ("setSpecialValueText",)),
            (W.QTreeWidget, ("setHeaderLabels",)), (W.QProgressDialog, ("__init__", "setLabelText"))):
        for name in names:
            _wrap(cls, name)
    for name in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        _wrap_static(W.QFileDialog, name)
