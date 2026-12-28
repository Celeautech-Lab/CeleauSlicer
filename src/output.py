"""Last steps of a G-code file made for the user: what the features of src/extras do to it (``written`` hook)."""

from __future__ import annotations

from pathlib import Path

import extras


def finish(paths) -> list[Path]:
    """Runs once the files are complete. Raises OSError or ValueError with a readable message."""
    paths = [Path(p) for p in paths]
    for m in extras.active():
        if hasattr(m, "written"):
            for p in paths:
                m.written(p)
    return paths


def filters() -> str:
    """Kinds of files proposed when a G-code is saved."""
    from ui.i18n import tr
    return ";;".join(tr(t) for t in ("G-code (*.gcode *.gco *.g)", *(m.FILES for m in extras.active() if hasattr(m, "FILES")), "All files (*)"))
