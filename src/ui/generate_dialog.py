"""Generation dialog: summary, warnings, output files, resume and options."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

import gcode_meta
import planning
import sequencer
import settings
from ui.dialogs import Dialog
from ui.widgets import IconLabel, MetricTile, Stepper, SwitchRow, label, repolish

cost_text = gcode_meta.format_cost


class GenerateDialog(Dialog):
    def __init__(self, parent: QWidget | None, part_count: int,
                 schedule_for: Callable[[list[int] | None], planning.Schedule],
                 warnings: list[gcode_meta.CompatWarning], preset_name: str,
                 parts: str = "", pause_every: int = 0, pieces: dict | None = None):
        """``schedule_for(numbers)`` returns the (possibly split) schedule."""
        super().__init__(parent, "Generate G-code", "generate", width=680)
        options = settings.load_options()
        self._schedule_for = schedule_for
        self._price = options["filament_price_per_kg"]
        self._total = part_count
        self._pieces = pieces or {}         # objects on each plate
        self._preset = preset_name
        self.schedule: planning.Schedule | None = None

        tiles = QHBoxLayout()
        tiles.setSpacing(10)
        self.parts_tile = MetricTile("check", "Parts")
        self.time_tile = MetricTile("clock", "Estimated time")
        self.fil_tile = MetricTile("file", "Filament")
        for tile in (self.parts_tile, self.time_tile, self.fil_tile):
            tiles.addWidget(tile, 1)
        self.body.addLayout(tiles)

        self.model_label = label("", "Muted", wrap=True)
        self.body.addWidget(self.model_label)

        if warnings:
            self.body.addWidget(self._warnings(warnings))

        self.files_label = label("", "Strong", wrap=True)
        self.files_detail = label("", "Muted", wrap=True)
        self.body.addWidget(self.files_label)
        self.body.addWidget(self.files_detail)

        start_row = QHBoxLayout()
        start_row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label("Parts to print", "Strong"))
        texts.addWidget(label(
            "Empty = the whole series. After a failure, only what is left: “37-” from "
            "part 37 to the end, “3, 12, 40-45” for some parts. Clear the bed first.", "Muted", wrap=True))
        start_row.addLayout(texts, 1)
        self.parts = QLineEdit(parts)
        self.parts.setPlaceholderText(f"1-{part_count}")
        self.parts.setFixedWidth(170)
        self.parts.setAccessibleName("Parts to print")
        self.parts.textChanged.connect(self._refresh)
        start_row.addWidget(self.parts, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(start_row)

        pause_row = QHBoxLayout()
        pause_row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label("Pause to check every", "Strong"))
        texts.addWidget(label("Number of parts between two pauses (PAUSE macro of the printer), after the "
                              "ejection. 0 = never.", "Muted", wrap=True))
        pause_row.addLayout(texts, 1)
        self.pause = Stepper(0, 999, pause_every)
        pause_row.addWidget(self.pause, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(pause_row)

        self.markers = SwitchRow(
            "Part markers",
            "Comment “; PART i/N - file - cycle c/C” before each part. No effect on the machine.",
            options["part_markers"])
        self.m117 = SwitchRow(
            "Progress message (M117)",
            "Shows “Part i/N” on the printer display. The firmware must support "
            "M117 (Klipper: [display_status]).",
            options["progress_m117"])
        self.trace = SwitchRow(
            "Traceability header",
            "Version, date, options and SHA-256 of each source file at the top of the file.",
            options["traceability"])
        for row in (self.markers, self.m117, self.trace):
            self.body.addWidget(row)

        self.add_button("cancel", "Cancel", "outlined")
        self._ok = self.add_button("generate", "Generate anyway" if warnings else "Generate",
                        "filled", "generate", default=True)
        self._refresh()

    def _warnings(self, warnings) -> QWidget:
        content = QWidget()
        col = QVBoxLayout(content)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(0)
        for w in warnings:
            frame = QFrame()
            frame.setObjectName("Issue")
            row = QHBoxLayout(frame)
            row.setContentsMargins(0, 10, 0, 10)
            row.setSpacing(10)
            row.addWidget(IconLabel("warning", 18), 0, Qt.AlignmentFlag.AlignTop)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            texts.addWidget(label(w.title, "Strong", wrap=True))
            texts.addWidget(label(w.detail, "Muted", wrap=True, selectable=True))
            row.addLayout(texts, 1)
            col.addWidget(frame)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        # Fixed height: up to ~3 warnings visible, the rest scrolls.
        scroll.setFixedHeight(min(230, 80 * len(warnings)))
        return scroll

    def _refresh(self, *_args) -> None:
        try:
            self._numbers = sequencer.parse_parts(self.parts.text(), self._total)
            error = ""
        except ValueError as exc:
            error = str(exc)
        self._ok.setEnabled(not error)
        self.parts.setProperty("invalid", bool(error))
        repolish(self.parts)
        if error:
            self.files_detail.setText(error[0].upper() + error[1:])
            self.files_detail.show()
            return
        whole = len(self._numbers) == self._total
        sched = self._schedule_for(None if whole else self._numbers)
        self.schedule = sched
        made = sum(self._pieces.get(s.path, 1) for s in sched.slots)
        self.parts_tile.set_value(str(made), f"on {len(sched.slots)} plate(s) printed" + ("" if whole else f" of {self._total}") if made != len(sched.slots)
                                  else None if whole else f"of {self._total}")
        missing_t = {s.path.name for s in sched.slots if s.part_s is None}
        missing_g = {s.path.name for s in sched.slots if s.grams is None}
        self.time_tile.set_value(
            gcode_meta.format_duration(sched.total_s),
            f"No estimate in {len(missing_t)} file(s)" if missing_t else None)
        detail = (f"No weight in {len(missing_g)} file(s)" if missing_g
                  else cost_text(sched.total_g, self._price))
        self.fil_tile.set_value(gcode_meta.format_mass(sched.total_g), detail)

        model = [f"Transition: {self._preset}",
                 f"{gcode_meta.format_seconds(sched.transition_s)} per transition"
                 if sched.transition_s else "transition duration not set"]
        if sched.startup_s:
            model.append(f"startup {gcode_meta.format_seconds(sched.startup_s)} per file")
        self.model_label.setText(", ".join(model) + ". Times are slicer estimates.")

        lines = []
        if len(sched.files) > 1:
            self.files_label.setText(f"Output: {len(sched.files)} files (split)")
            lines = [f"File {f.index}: parts {f.first}–{f.last}, "
                     f"{gcode_meta.format_duration(f.time_s)}, {gcode_meta.format_mass(f.grams)}"
                     for f in sched.files]
        else:
            self.files_label.setText("Output: 1 file")
        self.files_detail.setText("\n".join(lines + sched.errors))
        self.files_detail.setVisible(bool(self.files_detail.text()))

    def options(self) -> sequencer.ComposeOptions:
        return sequencer.ComposeOptions(
            parts=None if len(self._numbers) == self._total else self._numbers,
            pause_every=self.pause.value(),
            part_markers=self.markers.isChecked(),
            progress_m117=self.m117.isChecked(),
        )

    def traceability(self) -> bool:
        return self.trace.isChecked()

    def remember_options(self) -> None:
        try:
            settings.save_options(part_markers=self.markers.isChecked(),
                                  progress_m117=self.m117.isChecked(),
                                  traceability=self.trace.isChecked())
        except OSError:
            pass
