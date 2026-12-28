"""How many copies per plate make a quantity the fastest."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QProgressBar, QTableWidget, QTableWidgetItem

import gcode_meta
from slicer import fill
from slicer.project import Project
from ui.dialogs import Dialog
from ui.tasks import Task
from ui.widgets import Button, Stepper, label


class FillDialog(Dialog):
    def __init__(self, parent, project: Project, plate, transition_s: float | None, startup_s: float | None):
        super().__init__(parent, "Fastest way to make a quantity", "copy", width=640)
        self._transition, self._startup = transition_s, startup_s
        self.snapshot = Project()
        self.snapshot.config, self.snapshot.meshes = copy.deepcopy(project.config), project.meshes
        self.plate = copy.deepcopy(plate)
        self.choices: list[fill.Choice] = []
        self._task: Task | None = None
        self.body.addWidget(label(
            "Each number of copies that fits is really sliced, then compared over the whole quantity: prints, "
            "cooling, ejection and startup.", "Muted", wrap=True))
        self.body.addWidget(label("Pieces wanted per cycle of the series", "Strong"))
        self.wanted = Stepper(1, 9999, max(1, plate.count * sum(len(i.copies) for i in plate.items)))
        self.body.addWidget(self.wanted, 0, Qt.AlignmentFlag.AlignLeft)
        self.hint = label("" if transition_s else "The duration of a transition is not set (Transition page): cooling and "
                          "ejection count for zero, which favours small plates.", "Muted", wrap=True)
        self.hint.setVisible(not transition_s)
        self.body.addWidget(self.hint)
        self.go = Button("Compare", "clock", "outlined")
        self.go.clicked.connect(self.compare)
        self.body.addWidget(self.go, 0, Qt.AlignmentFlag.AlignLeft)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.hide()
        self.body.addWidget(self.bar)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Copies per plate", "Prints", "Pieces made", "Total time", "Filament"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setFixedHeight(250)
        self.body.addWidget(self.table)
        self.status = label("", "Muted", wrap=True)
        self.body.addWidget(self.status)
        self.add_button("cancel", "Cancel", "outlined")
        self.apply = self.add_button("apply", "Use this plate", "filled", "check")
        self.apply.setEnabled(False)
        self.finished.connect(self._stop)

    def compare(self) -> None:
        self.go.setEnabled(False)
        self.apply.setEnabled(False)
        self.table.setRowCount(0)
        self.status.setText("")
        self.bar.setValue(0)
        self.bar.show()
        wanted = self.wanted.value()
        self._task = Task(lambda tick: fill.choices(self.snapshot, self.plate, wanted, self._transition or 0,
                                                    self._startup or 0, tick), self)
        self._task.progress.connect(lambda f: self.bar.setValue(int(f * 1000)))
        self._task.done.connect(self._done)
        self._task.start()

    def _done(self, result, error) -> None:
        self._task.wait()
        self._task = None
        self.go.setEnabled(True)
        self.bar.hide()
        if error is not None:
            if not isinstance(error, fill.Cancelled):
                self.status.setText(str(error))
            return
        self.choices = result
        self.table.setRowCount(len(result))
        for r, c in enumerate(result):
            for k, text in enumerate((str(c.copies), str(c.plates), str(c.pieces), gcode_meta.format_duration(c.total_s),
                                      gcode_meta.format_mass(c.grams))):
                cell = QTableWidgetItem(text)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r, k, cell)
        self.table.selectRow(0)
        self.apply.setEnabled(True)
        self.status.setText("The fastest is first. One failure loses the whole plate: with more copies, more pieces are lost at once.")

    def choice(self) -> fill.Choice | None:
        row = self.table.currentRow()
        return self.choices[row] if 0 <= row < len(self.choices) else None

    def _stop(self, *_args) -> None:
        if self._task is not None:
            self._task.stop = True
            self._task.wait()
