"""Experiments of the lab: the parts to print, their results, what they say, and the settings to keep."""

from __future__ import annotations

import copy
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QAbstractItemView, QFileDialog, QHBoxLayout, QMenu, QProgressBar, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

import doe
import lab
from slicer import bench, schema, trials
from slicer.project import Project
from ui import dialogs, plots
from ui.bench_dialog import value_text
from ui.i18n import tr
from ui.plan_dialog import WISHES, PlanDialog
from ui.settings_panel import _NoWheel
from ui.tasks import Task
from ui.widgets import Button, Card, Combo, EmptyState, MetricTile, Segmented, label

def _num(v: float | None, digits: int = 4) -> str:
    return "" if v is None else f"{v:.{digits}g}" if abs(v) < 10 ** digits else f"{v:.0f}"


class PlansView(QWidget):
    message = Signal(str)
    plates_added = Signal()

    def __init__(self, workspace, table, cell, fit, parent=None):
        super().__init__(parent)
        self.ws, self._cell, self._fit = workspace, cell, fit
        self.e: trials.Experiment | None = None
        self._saved: list[dict] = []
        self._filling, self._task, self._best = False, None, None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area, inner = QScrollArea(), QWidget()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        outer.addWidget(area)
        col = QVBoxLayout(inner)
        col.setContentsMargins(24, 20, 24, 24)
        col.setSpacing(16)
        wheel = _NoWheel(self)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.choice = Combo()
        self.choice.setProperty("raw", True)
        self.choice.setMinimumWidth(280)
        self.choice.setAccessibleName("Plan")
        self.choice.activated.connect(lambda _i: self.open(self.choice.currentData()))
        row.addWidget(self.choice)
        self.new_btn = Button("New plan…", "plus", "filled")
        self.new_btn.clicked.connect(self.new)
        row.addWidget(self.new_btn)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(160)
        self.bar.hide()
        row.addWidget(self.bar)
        row.addStretch(1)
        self.more = Button("Actions", None, "outlined")
        menu = QMenu(self.more)
        menu.addAction("Add the plates again", self.again)
        menu.addAction("Export (CSV)…", self.export)
        menu.addAction("Read results (CSV)…", self.load)
        menu.addSeparator()
        menu.addAction("Rename…", self.rename)
        menu.addAction("Delete", self.delete)
        self.more.setMenu(menu)
        row.addWidget(self.more)
        col.addLayout(row)

        self.empty = EmptyState("plan", "No plan yet", "Choose the settings to change: the lab says which parts to print, then reads your measurements: what matters, by how much, and the best settings.")
        col.addWidget(self.empty, 1)
        self.sheet = QWidget()
        inside = QVBoxLayout(self.sheet)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(16)
        col.addWidget(self.sheet)

        card = Card("Parts of the plan", "The number is in relief on each part. Type its result here, or paste a column copied from a spreadsheet.", "sequence")
        self.about = label("", "Muted", wrap=True)
        self.about.setProperty("raw", True)
        card.body.addWidget(self.about)
        self.table = table(["No."])
        self.table.setProperty("raw", True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.itemChanged.connect(self._edited)
        paste = QShortcut(QKeySequence.StandardKey.Paste, self.table)
        paste.setContext(Qt.ShortcutContext.WidgetShortcut)
        paste.activated.connect(self.paste)
        card.body.addWidget(self.table)
        inside.addWidget(card)

        card = Card("What acts", None, "lab")
        self.result = Combo()
        self.result.setProperty("raw", True)
        self.result.setMinimumWidth(200)
        self.result.setAccessibleName("Result")
        self.result.installEventFilter(wheel)
        self.result.activated.connect(lambda _i: self._analyse())
        card.trailing.addWidget(self.result)
        self.verdict = label("", "Strong", wrap=True)
        self.verdict.setProperty("raw", True)
        card.body.addWidget(self.verdict)
        self.charts = QWidget()
        c = QVBoxLayout(self.charts)
        c.setContentsMargins(0, 4, 0, 0)
        c.setSpacing(12)
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.tiles = {k: MetricTile(icon, text) for k, icon, text in (("r2", "check", "Explained by the model, R²"), ("new", "clock", "On new parts, predicted R²"),
                                                                      ("s", "layers", "Scatter at the same settings, s"), ("lack", "lab", "Shape of the model, lack of fit"))}
        for t in self.tiles.values():
            tiles.addWidget(t, 1)
        c.addLayout(tiles)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.kind = Segmented([("effects", "Effects"), ("trends", "One by one"), ("together", "Two together"), ("residuals", "Checks"), ("numbers", "Table")], "effects")
        self.kind.changed.connect(self._show_chart)
        line.addWidget(self.kind, 1)
        self.pair = [Combo(), Combo()]
        for w, name in zip(self.pair, ("First setting", "Second setting")):
            w.setProperty("raw", True)
            w.setMinimumWidth(170)
            w.setAccessibleName(name)
            w.installEventFilter(wheel)
            w.activated.connect(lambda _i: self._show_together())
            line.addWidget(w)
        c.addLayout(line)
        self.stack = QStackedWidget()
        self.plots = {"effects": plots.Effects(), "trends": plots.Trends(), "together": plots.Together(), "residuals": plots.Residuals()}
        for w in self.plots.values():
            self.stack.addWidget(w)
        page = QWidget()
        under = QVBoxLayout(page)
        under.setContentsMargins(0, 0, 0, 0)
        self.numbers = table(["In the model", "Effect", "Size", "Sum of squares", "Degrees of freedom", "F", "p, chance alone"], 1)
        self.numbers.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.numbers.itemChanged.connect(self._ticked)
        under.addWidget(self.numbers)
        self.auto_btn = Button("Choose again for me", None, "text")
        self.auto_btn.clicked.connect(self._automatic)
        under.addWidget(self.auto_btn, 0, Qt.AlignmentFlag.AlignLeft)
        under.addStretch(1)
        self.stack.addWidget(page)
        c.addWidget(self.stack)
        self.mixed = label("", "Muted", wrap=True)
        self.mixed.setProperty("raw", True)
        c.addWidget(self.mixed)
        card.body.addWidget(self.charts)
        inside.addWidget(card)

        self.best_card = card = Card("Best settings", "Say what you want from each result. Empty limits: the worst and the best result obtained.", "star")
        self.goals = table(["Result", "Wanted", "Low limit", "High limit", "Target", "Weight", "Expected"], 0)
        self.goals.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.goals.itemChanged.connect(self._goal_edited)
        card.body.addWidget(self.goals)
        self.advice = label("", "Strong", wrap=True)
        self.advice.setProperty("raw", True)
        card.body.addWidget(self.advice)
        self.note = label("", "Muted", wrap=True)
        self.note.setProperty("raw", True)
        card.body.addWidget(self.note)
        buttons = QHBoxLayout()
        self.confirm_btn = Button("Print three of them", "plus", "outlined")
        self.confirm_btn.setToolTip("Three parts with these settings, to compare with what is expected")
        self.confirm_btn.clicked.connect(self.confirm)
        self.write_btn = Button("Write in the profiles", "check", "filled")
        self.write_btn.clicked.connect(self.write)
        buttons.addStretch(1)
        buttons.addWidget(self.confirm_btn)
        buttons.addWidget(self.write_btn)
        card.body.addLayout(buttons)
        inside.addWidget(card)
        inside.addStretch(1)

    # ------------------------------------------------------------ plans
    def refresh(self) -> None:
        """Reads the lab again; called when the page is shown."""
        self._saved = lab.experiments()
        self.choice.clear()
        for s in self._saved:
            self.choice.addItem(s["name"], s["id"])
        here = [s["id"] for s in self._saved]
        self.open(self.e.id if self.e and self.e.id in here else here[0] if here else None)

    def open(self, eid: int | None) -> None:
        self.e = self._best = None
        s = next((s for s in self._saved if s["id"] == eid), None)
        if s is not None:
            try:
                self.e = trials.read(s["name"], s["data"], s["id"])
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                self.message.emit(f"{s['name']} cannot be read: {exc}")
        self.choice.setCurrentIndex(self.choice.findData(eid))
        for w in (self.choice, self.sheet, self.more):
            w.setVisible(self.e is not None)
        self.empty.setVisible(self.e is None)
        if self.e is None:
            return
        self.result.clear()
        for r in self.e.responses:
            self.result.addItem(r.name)
        self._names = [f.title(tr) for f in self.e.factors]
        for w in self.pair:
            w.clear()
            for n in self._names:
                w.addItem(n)
        self.pair[1].setCurrentIndex(min(1, len(self._names) - 1))
        self._fill()
        self._analyse()

    def save(self) -> None:
        try:
            self.e.id = lab.save_experiment(self.e.name, self.e.to_dict(), self.e.id)
            s = next((s for s in self._saved if s["id"] == self.e.id), None)
            if s is not None:
                s["data"] = self.e.to_dict()
        except (OSError, sqlite3.Error, ValueError) as exc:
            dialogs.error(self.window(), "Not saved", str(exc)[:1].upper() + str(exc)[1:])

    def _own(self):
        """The object selected on the plate, for the plans on a part of the user."""
        item = next(iter(self.ws.selected_items()), None)
        if item is None or item.kind != "part":
            return None, ""
        return (self.ws.project.geometry(item), {**{k: v for k, v in self.ws.plate.overrides.items() if schema.BY_KEY[k].per_object}, **item.overrides}), item.name

    def new(self) -> None:
        own, name = self._own()
        dlg = PlanDialog(self.window(), self.ws.project, {s["name"] for s in self._saved}, name)
        dlg.exec()
        if dlg.experiment is not None:
            self.make(dlg.experiment, own)

    def again(self) -> None:
        self.make(self.e, self._own()[0], new=False)

    def make(self, e: trials.Experiment, own=None, check: bool = False, new: bool = True) -> None:
        """Builds the plates and measures the runs outside the interface."""
        if self._task is not None:
            return
        project = Project()
        project.config = copy.deepcopy(self.ws.project.config)
        e = copy.deepcopy(e)

        def work(tick):
            made = trials.plates(project, e, own, check)
            if new:
                trials.measure(project, e, own, tick)
            return e, made
        self.new_btn.setEnabled(False)
        self.bar.setValue(0)
        self.bar.show()
        self._task = Task(work, self)
        self._task.progress.connect(lambda f: self.bar.setValue(int(1000 * f)))
        self._task.done.connect(lambda result, error: self._made(result, error, project))
        self._task.start()

    def _made(self, result, error, project) -> None:
        self._task.wait()
        self._task = None
        self.new_btn.setEnabled(True)
        self.bar.hide()
        if error is not None:
            text = str(error)
            dialogs.error(self.window(), "Not added", text[:1].upper() + text[1:])
            return
        self.e, made = result
        self.save()
        self.ws.project.meshes.update(project.meshes)
        self.ws.add_plates(made)
        self.refresh()
        self.message.emit(f"{sum(len(p.items) for p in made)} numbered parts added, on {len(made)} plate(s)")
        self.plates_added.emit()

    def stop(self) -> None:
        if self._task is not None:
            self._task.stop = True
            self._task.wait()

    def rename(self) -> None:
        from ui.transition_page import ask_name
        name = ask_name(self.window(), "Rename the plan", self.e.name, {s["name"] for s in self._saved if s["id"] != self.e.id})
        if name:
            self.e.name = name
            self.save()
            self.refresh()

    def delete(self) -> None:
        if dialogs.ask(self.window(), "Delete this plan?", f"{self.e.name} and all its measurements will be deleted. This cannot be undone.",
                       [("cancel", "Cancel", "outlined"), ("delete", "Delete", "filled")], "warning") == "delete":
            lab.delete_experiment(self.e.id)
            self.e = None
            self.refresh()

    # ------------------------------------------------------------ results
    def _shown(self, j: int, value) -> str:
        f = self.e.factors[j]
        if f.key:
            return value_text(f.key, round(value, 4) if isinstance(value, float) else value)
        return f"{value:.4g}" + (f" {f.unit}" if f.unit else "") if isinstance(value, float) else str(value)

    def _fill(self) -> None:
        e, t = self.e, self.table
        self._filling = True
        self._first = 2 + len(e.factors)
        columns = [tr("No."), tr("Plate"), *self._names, *[r.name + (f" ({r.unit})" if r.unit else "") for r in e.responses], tr("Keep")]
        t.setColumnCount(len(columns))
        t.setHorizontalHeaderLabels(columns)
        t.horizontalHeader().setSectionResizeMode(0, t.horizontalHeader().ResizeMode.ResizeToContents)
        t.horizontalHeader().setSectionResizeMode(self._first, t.horizontalHeader().ResizeMode.Stretch)
        t.setRowCount(len(e.runs))
        for n, r in enumerate(e.runs):
            t.setItem(n, 0, self._cell(str(r.number) + (" ✓" if r.check else "")))
            t.setItem(n, 1, self._cell(str(r.plate)))
            for j, v in enumerate(r.values):
                t.setItem(n, 2 + j, self._cell(self._shown(j, v)))
            for c, a in enumerate(e.responses):
                t.setItem(n, self._first + c, self._cell(_num(r.results.get(a.name), 4 if a.auto else 10), not a.auto))
            keep = self._cell("")
            keep.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsSelectable)
            keep.setCheckState(Qt.CheckState.Unchecked if r.out else Qt.CheckState.Checked)
            t.setItem(n, self._first + len(e.responses), keep)
        self._filling = False
        self._fit(t, 14)
        self._about()

    def _about(self) -> None:
        e = self.e
        runs = [r for r in e.runs if not r.check]
        missing = sum(any(not a.auto and a.name not in r.results for a in e.responses) for r in runs if not r.out)
        title = next((d.title for d in doe.available(e.model()) if d.key == e.design), "")
        if e.generators:
            title += ", " + e.generators
        text = [tr(title), tr(f"{len(runs)} parts"), tr(trials.PIECES[e.piece].title)]
        text.append(tr("every result is there") if not missing else tr(f"{missing} result(s) to enter"))
        if any(r.check for r in e.runs):
            text.append(tr("✓: confirmation, not used by the model"))
        self.about.setText(" · ".join(x for x in text if x))

    def _edited(self, cell) -> None:
        if self._filling:
            return
        e, run, c = self.e, self.e.runs[cell.row()], cell.column() - self._first
        if c == len(e.responses):
            run.out = cell.checkState() == Qt.CheckState.Unchecked
        elif 0 <= c < len(e.responses):
            try:
                self._put(run, e.responses[c].name, cell.text())
            except ValueError:
                self.message.emit("Invalid value")
        self._results_changed()

    @staticmethod
    def _put(run, name: str, text: str) -> None:
        value = trials.parse(text)
        if value is None:
            run.results.pop(name, None)
        else:
            run.results[name] = value

    def _results_changed(self) -> None:
        self.save()
        row, column = self.table.currentRow(), self.table.currentColumn()
        self._fill()
        self.table.setCurrentCell(row, column)
        self._best = None
        self._analyse()

    def paste(self) -> None:
        """A block copied from a spreadsheet, from the selected cell on."""
        row, column = self.table.currentRow(), self.table.currentColumn() - self._first
        lines = QGuiApplication.clipboard().text().replace("\r", "").rstrip("\n").split("\n")
        wrong = 0
        if row < 0 or column < 0:
            self.message.emit("Select a cell of results first")
            return
        for run, line in zip(self.e.runs[row:], lines):
            for a, text in zip(self.e.responses[column:], line.split("\t")):
                if not a.auto:
                    try:
                        self._put(run, a.name, text)
                    except ValueError:
                        wrong += 1
        self._results_changed()
        if wrong:
            self.message.emit(f"{wrong} value(s) not understood")

    def export(self) -> None:
        stem = "".join(c if c.isalnum() or c in " ._-" else "_" for c in self.e.name).strip() or "plan"
        name, _ = QFileDialog.getSaveFileName(self, "Export the plan", str(Path.home() / f"{stem}.csv"), "CSV (*.csv)")
        if name:
            try:
                trials.export(self.e, Path(name), tr)
                self.message.emit(f"{Path(name).name} saved")
            except OSError as exc:
                dialogs.error(self.window(), "Not saved", str(exc))

    def load(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Results of the plan", "", "Text tables (*.csv *.txt *.tsv);;All files (*)")
        if not name:
            return
        try:
            raw = Path(name).read_bytes()[:5_000_000]
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", "replace")
            n = trials.load_results(self.e, text)
        except (OSError, ValueError) as exc:
            dialogs.error(self.window(), "Not read", str(exc)[:1].upper() + str(exc)[1:])
            return
        self._results_changed()
        self.message.emit(f"{n} result(s) read")

    # ------------------------------------------------------------ analysis
    def _term(self, t: tuple, a: doe.Analysis | None = None) -> str:
        text = " × ".join(self._names[j] for j in t) if len(set(t)) == len(t) else f"{self._names[t[0]]}²"
        if a is not None and t in a.mixed:
            text = " = ".join(doe.term_name(q) for q in (t, *a.mixed[t][:3])) + ("…" if len(a.mixed[t]) > 3 else "")
        return text

    def response(self) -> trials.Response:
        return self.e.responses[max(0, self.result.currentIndex())]

    def _analyse(self) -> None:
        r = self.response()
        try:
            self.a = self.e.analyse(r.name)
        except ValueError as exc:
            self.a = None
            text = str(exc)
            self.verdict.setText(tr(text[:1].upper() + text[1:]))
        self.charts.setVisible(self.a is not None)
        if self.a is not None:
            self._show_analysis(r)
        self._show_best()

    def _show_analysis(self, r) -> None:
        a, used = self.a, self.e.table(r.name)[0]
        k = a.kept
        acting = sorted(k.lines, key=lambda line: -abs(line.effect))
        if not acting:
            text = tr("Nothing acts more than chance on this result, in these ranges.")
        else:
            first = acting[0]
            text = tr("What acts the most:") + " " + self._term(first.term, a) + (f" ({first.effect:+.4g} {r.unit})".replace(" )", ")") if first.dof == 1 else "")
            if len(acting) > 1:
                text += tr(", then") + " " + ", ".join(self._term(q.term, a) for q in acting[1:4])
            text += "."
        if a.by_chance:
            text += " " + (tr("Nothing was repeated: the noise is guessed from the smallest effects. Repeat a run to be sure.") if a.limit else "")
        elif not a.full.dof:
            text += " " + tr("Nothing measures the noise: repeat runs to know what chance explains.")
        self.verdict.setText(text)
        self.tiles["r2"].set_value(f"{100 * k.r2:.1f} %")
        self.tiles["new"].set_value("—" if k.r2_predicted is None else f"{100 * max(0.0, k.r2_predicted):.1f} %", tr("weak: do not trust the predictions") if k.r2_predicted is not None and k.r2_predicted < 0.5 else None)
        self.tiles["s"].set_value("—" if k.s is None else f"{_num(k.s, 3)} {r.unit}")
        lack = k.p_lack
        self.tiles["lack"].set_value("—" if lack is None else tr("Good") if lack > 0.05 else tr("Too simple"), tr("needs repeated runs") if lack is None else None)
        names = {line.term: self._term(line.term, a) for line in a.full.lines}
        rows = [q.values for q in used]
        self.plots["effects"].show_fit(a, names, r.unit)
        self.plots["trends"].show_fit(k, rows, [q.number for q in used], self._names, self._shown, r.unit)
        if k.dof:
            self.plots["residuals"].show_fit(k, [q.number for q in used], r.unit)
        else:
            self.plots["residuals"].note = tr("The model has as many terms as there are results: nothing is left to check.")
        lines = [f"{doe.term_name(t)} = " + " = ".join(doe.term_name(q) for q in m) for t, m in a.mixed.items()]
        letters = ", ".join(f"{doe.LETTERS[j]} {n}" for j, n in enumerate(self._names))
        notes = [tr("Cannot be told apart with these runs:") + " " + ", ".join(lines) + ". " + letters] if lines else []
        whole = [n for j, (n, f) in enumerate(zip(self._names, self.e.factors)) if f.by_plate and any(j in t for t in k.terms)]
        if whole and len({q.plate for q in used}) < len(used):
            notes.append(tr("Changed from plate to plate, so less sure than these numbers say:") + " " + ", ".join(whole) + ".")
        self.mixed.setText("\n".join(notes))
        self.mixed.setVisible(bool(notes))
        self._show_numbers(names)
        self._show_together()
        self._show_chart(self.kind.value())

    def _show_chart(self, key: str) -> None:
        self.stack.setCurrentIndex(list(self.plots).index(key) if key in self.plots else len(self.plots))
        current = self.stack.currentWidget()
        self.stack.setFixedHeight(max(current.minimumHeight(), current.sizeHint().height() if key == "numbers" else 0))
        for w in self.pair:
            w.setVisible(key == "together" and len(self._names) > 1)

    def _show_together(self) -> None:
        plot, r = self.plots["together"], self.response()
        i, j = (w.currentIndex() for w in self.pair)
        if self.a is None or i == j or min(i, j) < 0:
            plot.note = tr("Choose two different settings")
            plot.update()
            return
        rows = [q.values for q in self.e.table(r.name)[0]]
        plot.show_fit(self.a.kept, i, j, rows, self._names, self._shown, r.unit, self._best[1].row if self._best else None)

    def _show_numbers(self, names: dict) -> None:
        self._filling = True
        a, t = self.a, self.numbers
        kept = {line.term: line for line in a.kept.lines}
        t.setRowCount(len(a.full.lines) + 1)
        for n, line in enumerate(sorted(a.full.lines, key=lambda q: (len(q.term), q.term))):
            x = kept.get(line.term, line)
            box = self._cell("")
            box.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            box.setCheckState(Qt.CheckState.Checked if line.term in kept else Qt.CheckState.Unchecked)
            box.setData(Qt.ItemDataRole.UserRole, line.term)
            t.setItem(n, 0, box)
            for c, text in enumerate((names[line.term], f"{x.effect:+.4g}" if x.dof == 1 else _num(x.effect), _num(x.ss), str(x.dof), _num(x.f, 3) or "—", "—" if x.p is None else "< 0.01 %" if x.p < 1e-4 else f"{100 * x.p:.2g} %"), 1):
                t.setItem(n, c, self._cell(text, False, c == 1))
        last = len(a.full.lines)
        for c, text in enumerate(("", tr("Not explained"), "", _num(float((a.kept.residuals ** 2).sum())), str(a.kept.dof), "", "")):
            t.setItem(last, c, self._cell(text, False, c == 1))
        self._fit(t, 20)
        self.auto_btn.setVisible(self.response().name in self.e.terms)
        self._filling = False

    def _ticked(self, cell) -> None:
        if self._filling or cell.column() or cell.data(Qt.ItemDataRole.UserRole) is None:
            return
        term = tuple(cell.data(Qt.ItemDataRole.UserRole))
        terms = [t for t in self.a.kept.terms if t != term]
        if cell.checkState() == Qt.CheckState.Checked:
            terms.append(term)
        else:                                            # what is built on it goes with it
            terms = [t for t in terms if term not in doe.parents(t)]
        self.e.terms[self.response().name] = terms
        self._after_choice()

    def _automatic(self) -> None:
        self.e.terms.pop(self.response().name, None)
        self._after_choice()

    def _after_choice(self) -> None:
        self.save()
        self._best = None
        self._analyse()

    # ------------------------------------------------------------ best settings
    def _show_best(self) -> None:
        e = self.e
        try:
            self._best = e.best()
            problem = ""
        except ValueError as exc:
            self._best, problem = None, str(exc)
        expected = {r.name: v for r, v in zip(self._best[0], self._best[1].values)} if self._best else {}
        self._filling = True
        self.goals.setRowCount(len(e.responses))
        for n, r in enumerate(e.responses):
            self.goals.setItem(n, 0, self._cell(r.name + (f" ({r.unit})" if r.unit else ""), False, True))
            if self.goals.cellWidget(n, 1) is None:
                box = Combo()
                box.setMinimumWidth(150)
                box.setAccessibleName("What is wanted")
                box.installEventFilter(_NoWheel(self))
                for k, text in WISHES:
                    box.addItem(text, k)
                box.activated.connect(lambda _i, n=n, box=box: self._wish(n, box.currentData()))
                self.goals.setCellWidget(n, 1, box)
            self.goals.setRowHeight(n, 46)
            box = self.goals.cellWidget(n, 1)
            box.setCurrentIndex(box.findData(r.goal))
            for c, v in ((2, r.low), (3, r.high), (4, r.target if r.goal == "target" else None), (5, r.weight)):
                self.goals.setItem(n, c, self._cell(_num(v), bool(r.goal) and (c != 4 or r.goal == "target")))
            v = expected.get(r.name)
            self.goals.setItem(n, 6, self._cell("" if v is None else _num(v[0]) + (f" ± {_num(v[1], 2)}" if v[1] is not None else "")))
        self._filling = False
        self._fit(self.goals, 12)
        for w in (self.confirm_btn, self.write_btn):
            w.setVisible(self._best is not None)
        if self._best is None:
            self.advice.setText(tr(problem[:1].upper() + problem[1:]))
            self.note.setText("")
            return
        wanted, best = self._best
        row = [trials.rounded(f, v) for f, v in zip(e.factors, best.row)]
        self._row = row
        used = {j for r in wanted for t in e.analyse(r.name).kept.terms for j in t}
        good = [f"{self._names[j]}  {self._shown(j, v)}" for j, v in enumerate(row) if j in used]
        idle = [self._names[j] for j in range(len(row)) if j not in used]
        self.advice.setText("\n".join(good) if good else tr("Nothing acts enough to choose."))
        notes = []
        if idle:
            notes.append(tr("Without a visible effect here, choose them for another reason:") + " " + ", ".join(idle) + ".")
        edge = [self._names[j] for j, (f, v) in enumerate(zip(e.model(), row)) if j in used and not f.choice and abs(abs(f.code(v)) - 1) < 1e-6]
        if edge:
            notes.append(tr("At the end of its range, better may exist beyond:") + " " + ", ".join(edge) + ".")
        if len(wanted) > 1:
            notes.append(tr(f"Compromise between {len(wanted)} results: {100 * best.score:.0f} % of what is wanted."))
        if any(v[1] is not None for v in best.values):
            notes.append(tr("±: where the mean of three new parts should fall, 95 times out of 100, if the model is right."))
        notes += self._confirmed(wanted, best)
        self.note.setText("\n".join(notes))
        self.write_btn.setEnabled(bool(good) and any(f.key for j, f in enumerate(e.factors) if j in used))
        self._used = used
        if self.a is not None:
            self._show_together()

    def _confirmed(self, wanted, _best) -> list[str]:
        out = []
        for r in wanted:
            runs, y = self.e.table(r.name, check=True)
            if not y or r.auto:
                continue
            last = runs[-1].values
            y = [v for q, v in zip(runs, y) if q.values == last]
            value, more = self.e.analyse(r.name).kept.predict(last, runs=len(y))
            mean = sum(y) / len(y)
            if more is None:
                out.append(tr(f"Confirmation, {r.name}: {_num(mean)} measured, {_num(value)} expected."))
            elif abs(mean - value) <= more:
                out.append(tr(f"Confirmation, {r.name}: {_num(mean)} measured, {_num(value)} ± {_num(more, 2)} expected: the model holds."))
            else:
                out.append(tr(f"Confirmation, {r.name}: {_num(mean)} measured, {_num(value)} ± {_num(more, 2)} expected: the model is wrong here, something else acts."))
        return out

    def _wish(self, n: int, goal: str) -> None:
        self.e.responses[n].goal = goal
        self.save()
        self._show_best()

    def _goal_edited(self, cell) -> None:
        if self._filling or cell.column() not in (2, 3, 4, 5):
            return
        r = self.e.responses[cell.row()]
        try:
            v = trials.parse(cell.text())
            if cell.column() == 5:
                if v is not None and not 0 < v <= 100:
                    raise ValueError
                r.weight = v or 1.0
            else:
                setattr(r, {2: "low", 3: "high", 4: "target"}[cell.column()], v)
        except ValueError:
            self.message.emit("Invalid value")
        self.save()
        self._show_best()

    def _middle(self) -> list:
        """The best row; what does not act keeps the value of the profiles when it can."""
        out = []
        for j, (f, v) in enumerate(zip(self.e.factors, self._row)):
            if j not in self._used and f.key:
                now = self.ws.project.config[schema.BY_KEY[f.key].scope][f.key]
                v = now if f.choice and now in f.values or not f.choice and min(f.values) <= now <= max(f.values) else v
            out.append(v)
        return out

    def confirm(self) -> None:
        e = copy.deepcopy(self.e)
        trials.confirmation(e, self._middle(), 3)
        self.make(e, self._own()[0], check=True)

    def write(self) -> None:
        values = [(f.key, v) for j, (f, v) in enumerate(zip(self.e.factors, self._row)) if j in self._used and f.key]
        done = bench.write(self.ws.project, bench.complete(self.ws.project, values))
        self.ws.commit()
        self.message.emit("Written: save the profile to keep it" if any(a != b for _k, a, b in done) else "The profile already had this value")
