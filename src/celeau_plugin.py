"""What a plugin of CeleauSlicer uses. Interface 1, experimental: it may change until the application says otherwise.

A plugin is a Python file. This module gives it its settings, and says what each of its functions receives. The guide is
docs/en/plugins.md, and two complete plugins are in assets/plugins.

MIT License. Copyright (c) 2026 Antoine Navarro EI

This license is for this file and for assets/plugins only, not for the rest of CeleauSlicer: a plugin may copy them and have
any license. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom
the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES
OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR
IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

API = 1


# -------------------------------------------------------------- settings
@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    default: object
    low: float = 0
    high: float = 1e6
    unit: str = ""
    tip: str = ""
    choices: tuple = ()
    per_object: bool = False


def number(key: str, label: str, default: float, low: float, high: float, unit: str = "", tip: str = "", per_object: bool = False) -> Setting:
    return Setting(key, label, float(default), low, high, unit, tip, (), per_object)


def whole(key: str, label: str, default: int, low: int, high: int, unit: str = "", tip: str = "", per_object: bool = False) -> Setting:
    return Setting(key, label, int(default), low, high, unit, tip, (), per_object)


def yes_no(key: str, label: str, default: bool = False, tip: str = "", per_object: bool = False) -> Setting:
    return Setting(key, label, bool(default), tip=tip, per_object=per_object)


def text(key: str, label: str, default: str = "", tip: str = "", per_object: bool = False) -> Setting:
    return Setting(key, label, str(default), tip=tip, per_object=per_object)


def choice(key: str, label: str, choices: list[tuple[str, str]], default: str, tip: str = "", per_object: bool = False) -> Setting:
    """``choices``: [(value, what the user reads)]."""
    return Setting(key, label, default, tip=tip, choices=tuple(map(tuple, choices)), per_object=per_object)


# ------------------------------------------------- what the functions receive
@dataclass(frozen=True)
class Job:
    """A plate being sliced."""
    settings: Mapping[str, object]      # those of the plugin, by their key
    slicer: Mapping[str, object]        # those of the slicer, read only: layer_height, nozzle_diameter, bed_x…


@dataclass(frozen=True)
class Part:
    name: str
    size: tuple[float, float, float]                # mm, as it stands on the bed
    copies: tuple[tuple[float, float], ...]         # centre of each copy on the bed
    settings: Mapping[str, object]                  # of the plugin, for this part
    slicer: Mapping[str, object]                    # of the slicer, for this part
    triangles: Callable[[], object]                 # () -> numpy array (n, 3 corners, xyz), centred on 0, 0, on the bed


@dataclass(frozen=True)
class Plate:
    name: str
    parts: tuple[Part, ...]


@dataclass(frozen=True)
class Result:
    """A plate once sliced."""
    time_s: float
    filament_mm: float
    layers: int
    height: float


class App:
    """What ``start(app)`` receives. Only call it from ``start`` and from what the user clicks, never from ``gcode``."""

    @property
    def window(self):
        """The Qt window (PySide6), parent of your own dialogs."""
        raise NotImplementedError

    @property
    def plate(self) -> Plate:
        """The plate on the screen."""
        raise NotImplementedError

    @property
    def selected(self) -> tuple[Part, ...]:
        raise NotImplementedError

    def add_tool(self, text: str, run: Callable[[], None], tip: str = "") -> None:
        """A line of the menu More, above the plate."""
        raise NotImplementedError

    def add_page(self, text: str, widget, icon: str = "plugin") -> None:
        """A page of the sidebar. ``widget``: a PySide6 QWidget."""
        raise NotImplementedError

    def add_part(self, name: str, triangles) -> None:
        """Puts a model on the plate. ``triangles``: (n, 3, 3) numbers in mm, corners anticlockwise seen from outside."""
        raise NotImplementedError

    def set(self, key: str, value, part: Part | None = None) -> None:
        """Changes a setting of the plugin or of the slicer, for the series or for one part. The user can undo it."""
        raise NotImplementedError

    def form(self, title: str, fields: list[Setting], ok: str = "OK") -> dict | None:
        """Asks for values. None when the user cancels."""
        raise NotImplementedError

    def ask(self, title: str, question: str) -> bool:
        raise NotImplementedError

    def message(self, text: str) -> None:
        """A line at the bottom of the window, for a few seconds."""
        raise NotImplementedError

    def load(self) -> dict:
        """What the plugin kept on this computer."""
        raise NotImplementedError

    def save(self, data: dict) -> None:
        raise NotImplementedError

    def tr(self, text: str) -> str:
        """The text in the language of the user, from ``FRENCH``."""
        raise NotImplementedError


# ------------------------------------------------- the functions of a plugin
# All of them are optional.
#
#   before_layers(job) -> [(height in mm, G-code)]   added before the first layer above this height
#   gcode(text, job) -> text                         the whole G-code of a plate; runs beside the window: do not touch it from here
#   check(plate, job) -> [text]                      warnings, before the slicing
#   facts(plate, job, result) -> [text]              lines of the preview
#   start(app)                                       once, when the window is ready: buttons and pages
