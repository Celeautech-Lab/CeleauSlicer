"""Folders of the file windows: each kind of file opens where the last one of its kind was."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QStandardPaths

import settings

KINDS = {"stl": "model", "3mf": "model", "obj": "model", "step": "model", "gcode": "gcode", "bgcode": "gcode", "celeau": "series", "py": "plugin"}


def kind_of(filters: str) -> str:
    found = re.search(r"\*\.(\w+)", filters or "")
    return KINDS.get(found[1].lower(), "other") if found else "other"


def first(kind: str) -> Path:
    """Before any choice: models and plugins are downloaded, the rest is made here."""
    place = QStandardPaths.StandardLocation.DownloadLocation if kind in ("model", "plugin") else QStandardPaths.StandardLocation.DocumentsLocation
    folder = Path(QStandardPaths.writableLocation(place) or Path.home())
    return folder if folder.is_dir() else Path.home()


def start(folder: str, filters: str) -> str:
    """What the file window opens on: a folder asked by the program is kept, home is not one."""
    asked = Path(folder) if folder else None
    name = "" if asked is None or asked == Path.home() else asked.name
    if asked is not None and asked != Path.home() and asked.parent not in (Path.home(), Path(".")):
        return folder
    kind = kind_of(filters)
    last = settings.load_folders().get(kind)
    place = Path(last) if last and Path(last).is_dir() else first(kind)
    return str(place / name) if name else str(place)


def keep(chosen, filters: str) -> None:
    name = chosen[0] if isinstance(chosen, list) and chosen else chosen
    if isinstance(name, str) and name:
        settings.save_folder(kind_of(filters), str(Path(name).parent))
