"""Runs a function outside the interface thread."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal


class Task(QThread):
    """``work(tick)`` runs in the thread; ``tick(0..1)`` returns True once stopped."""

    progress = Signal(float)
    done = Signal(object, object)       # result, exception (one of them is None)

    def __init__(self, work, parent=None):
        super().__init__(parent)
        self._work = work
        self.stop = False

    def _tick(self, f: float) -> bool:
        self.progress.emit(f)
        return self.stop

    def run(self) -> None:
        try:
            self.done.emit(self._work(self._tick), None)
        except Exception as exc:  # noqa: BLE001 - handled by the interface.
            self.done.emit(None, exc)
