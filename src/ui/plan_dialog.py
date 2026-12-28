"""New experiment: the settings to change, the part to print, what will be measured, and the plan that suits them."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMenu, QVBoxLayout, QWidget

import doe
from slicer import bench, schema, trials
from ui.bench_dialog import value_text
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.settings_panel import _NoWheel
from ui.widgets import Button, Combo, NumberBox, Segmented, Stepper, label

OTHER = "\0other"                             # something that is not a setting
WISHES = (("max", "Highest"), ("min", "Lowest"), ("target", "A target"), ("", "Only looked at"))
GOALS = {"screen": "Finds which settings matter, among many, with few parts.", "understand": "Says what each setting does, and what they do together.",
         "optimize": "Draws curves: the best value can be between the two ends. For two to five settings already known to matter."}


class FactorRow(QWidget):
    def __init__(self, dialog, usable, key: str):
        super().__init__()
        self.dialog = dialog
        self.setMinimumHeight(42)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.setting = Combo()
        self.setting.setAccessibleName("Setting")
        self.setting.setProperty("raw", True)             # filled with names already translated
        self.setting.setMaxVisibleItems(26)
        self.setting.installEventFilter(_NoWheel(self))
        for k, text in usable:
            self.setting.addItem(text, k)
        self.setting.addItem(tr("Something else…"), OTHER)
        self.setting.setMinimumWidth(236)
        row.addWidget(self.setting, 1)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Name, such as Drying")
        self.name.setAccessibleName("Name")
        row.addWidget(self.name, 1)
        self.low, self.high, self.count = NumberBox(), NumberBox(), NumberBox()
        for w, name, wide in ((self.low, "From", 92), (self.high, "To", 92), (self.count, "Number of values", 48)):
            w.setAccessibleName(name)
            w.setToolTip(name)
            w.setFixedWidth(wide)
            w.valueChanged.connect(dialog.update_plan)
            row.addWidget(w)
        self.count.setDecimals(0)
        self.count.setRange(2, 5)
        self.words = QLineEdit()
        self.words.setPlaceholderText("Values: 20; 40 or dry; wet")
        self.words.setAccessibleName("Values")
        self.words.setFixedWidth(244)
        row.addWidget(self.words)
        self.choices = Button("", None, "outlined")
        self.choices.setProperty("raw", True)
        self.choices.setFixedWidth(244)
        self.menu = QMenu(self.choices)
        self.menu.setProperty("raw", True)
        self.choices.setMenu(self.menu)
        row.addWidget(self.choices)
        drop = Button("", "close", "mini")
        drop.setAccessibleName("Remove")
        drop.setToolTip("Remove")
        drop.clicked.connect(lambda: dialog.remove(self))
        row.addWidget(drop)
        self.setting.setCurrentIndex(max(0, self.setting.findData(key)))
        self.setting.activated.connect(self.chosen)
        self.name.textChanged.connect(dialog.update_plan)
        self.words.textChanged.connect(dialog.update_plan)
        self.chosen()

    def chosen(self, *_args) -> None:
        key = self.setting.currentData()
        self.key = "" if key == OTHER else key
        self.every = bench.options(self.key) if self.key else None
        numbers = bool(self.key) and self.every is None
        self.name.setVisible(not self.key)
        self.words.setVisible(not self.key)
        for w in (self.low, self.high, self.count):
            w.setVisible(numbers)
            w.blockSignals(True)
        self.choices.setVisible(self.every is not None)
        if numbers:
            s = schema.BY_KEY[self.key]
            a, b, _n = bench.suggested(self.dialog.project, self.key, "tile")
            for w, v in ((self.low, min(a, b)), (self.high, max(a, b))):
                w.setDecimals(bench.digits(self.key))
                w.setRange(s.lo, min(s.hi, 1e6))
                w.setSuffix(f" {tr(s.unit)}" if s.unit and len(s.unit) < 8 else "")
                w.setValue(v)
        elif self.every is not None:
            self.menu.clear()
            for n, v in enumerate(self.every):
                a = self.menu.addAction(value_text(self.key, v))
                a.setCheckable(True)
                a.setChecked(n < 2)
                a.setData(v)
                a.toggled.connect(self._ticked)
            self._ticked()
        for w in (self.low, self.high, self.count):
            w.blockSignals(False)
        self.dialog.update_plan()

    def _ticked(self, *_args) -> None:
        self.choices.setText(", ".join(a.text() for a in self.menu.actions() if a.isChecked()) or tr("Choose"))
        self.dialog.update_plan()

    def factor(self) -> trials.Factor:
        """ValueError when it is not complete."""
        if self.key:
            s = schema.BY_KEY[self.key]
            if self.every is not None:
                return trials.Factor(self.key, "", [a.data() for a in self.menu.actions() if a.isChecked()], True)
            return trials.Factor(self.key, "", bench.spread(self.low.value(), self.high.value(), int(self.count.value()), bench.digits(self.key)), False, s.unit)
        if not self.name.text().strip():
            raise ValueError("give a name to each thing that changes")
        words = list(dict.fromkeys(w.strip() for w in self.words.text().split(";") if w.strip()))
        try:
            values, choice = sorted({float(w.replace(",", ".")) for w in words}), False
        except ValueError:
            values, choice = words, True
        return trials.Factor("", self.name.text().strip(), values, choice)


class PlanDialog(Dialog):
    """``experiment`` holds the plan once accepted, with its runs."""

    def __init__(self, parent, project, taken: set[str], own: str = ""):
        super().__init__(parent, "New plan", "plan", width=1100)
        self.project, self.taken, self.experiment = project, taken, None
        self._wanted, self._quiet, self._picked, self._fraction = "understand", True, None, None
        self._usable = sorted(((s.key, bench.name(s.key, tr)) for s in schema.SETTINGS if bench.usable(s)), key=lambda q: q[1].lower())
        columns = QHBoxLayout()
        columns.setSpacing(24)
        self.body.addLayout(columns)
        left, right = QVBoxLayout(), QVBoxLayout()
        for c in (left, right):
            c.setSpacing(8)
        columns.addLayout(left, 5)
        columns.addLayout(right, 4)

        left.addWidget(label("Name", "Strong"))
        n = 1
        while f"{tr('Plan')} {n}" in taken:
            n += 1
        self.name = QLineEdit(f"{tr('Plan')} {n}")
        self.name.setAccessibleName("Name")
        self.name.textChanged.connect(self.update_plan)
        left.addWidget(self.name)
        line = QHBoxLayout()
        line.addWidget(label("What changes", "Strong"), 1)
        line.addWidget(label("Values of each setting", "CardSubtitle"))
        self.levels = Combo()
        self.levels.setAccessibleName("Values of each setting")
        self.levels.setToolTip("Two values: a straight line. Three or more: curves, and more runs.")
        for n in range(2, 6):
            self.levels.addItem(str(n), n)
        self.levels.installEventFilter(_NoWheel(self))
        self.levels.activated.connect(self._levels)
        line.addWidget(self.levels)
        left.addLayout(line)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(6)
        left.addLayout(self.rows)
        self.factors: list[FactorRow] = []
        add = Button("Add a setting", "plus", "text")
        add.clicked.connect(lambda: self.add())
        left.addWidget(add, 0, Qt.AlignmentFlag.AlignLeft)

        left.addWidget(label("Part printed at each run", "Strong"))
        self.piece = Combo()
        self.piece.setAccessibleName("Part printed at each run")
        for key, p in trials.PIECES.items():
            if key != trials.OWN:
                self.piece.addItem(p.title, key)
            elif own:
                self.piece.addItem(tr("The selected object") + f": {own}", key)
        self.piece.activated.connect(self._piece)
        left.addWidget(self.piece)
        self.alone = QCheckBox("Each part on its own plate")
        self.alone.setToolTip("Longer, but the cooling of a part does not depend on its neighbours")
        self.alone.toggled.connect(self.update_plan)
        left.addWidget(self.alone)

        left.addWidget(label("What is measured", "Strong"))
        line = QHBoxLayout()
        line.setSpacing(6)
        self.result, self.unit, self.wish = QLineEdit(), QLineEdit(), Combo()
        self.result.setAccessibleName("Result")
        self.unit.setAccessibleName("Unit")
        self.unit.setPlaceholderText("Unit")
        self.unit.setFixedWidth(70)
        self.wish.setAccessibleName("What is wanted")
        for k, text in WISHES:
            self.wish.addItem(text, k)
        line.addWidget(self.result, 1)
        line.addWidget(self.unit)
        line.addWidget(self.wish)
        left.addLayout(line)
        self.result.textChanged.connect(self.update_plan)
        self.time, self.mass = QCheckBox("Print time, calculated by the slicer"), QCheckBox("Mass, calculated by the slicer")
        self.time.setChecked(True)
        left.addWidget(self.time)
        left.addWidget(self.mass)
        left.addStretch(1)

        right.addWidget(label("What for", "Strong"))
        self.goal = Segmented([("screen", "Sort"), ("understand", "Understand"), ("optimize", "Optimize")], self._wanted)
        self.goal.changed.connect(self._goal)
        right.addWidget(self.goal)
        self.goal_text = label("", "Muted", wrap=True)
        right.addWidget(self.goal_text)
        right.addWidget(label("Plan", "Strong"))
        self.list = QListWidget()
        self.list.setAccessibleName("Plan")
        self.list.setMinimumHeight(190)
        self.list.currentRowChanged.connect(self._design)
        right.addWidget(self.list, 1)
        self.about = label("", "Muted", wrap=True)
        self.about.setMinimumHeight(34)
        self.about.setAlignment(Qt.AlignmentFlag.AlignTop)
        right.addWidget(self.about)
        self.relations = QWidget()
        inside = QVBoxLayout(self.relations)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(4)
        inside.addWidget(label("Generators", "Strong"))
        self.generators = QLineEdit()
        self.generators.setAccessibleName("Generators")
        self.generators.setToolTip("How the values of the last factors follow those of the first ones. The best ones are there: change them if you know which pairs do not act.")
        self.generators.textEdited.connect(self.update_plan)
        inside.addWidget(self.generators)
        self.relation = label("", "Muted", wrap=True)
        self.relation.setProperty("raw", True)
        inside.addWidget(self.relation)
        right.addWidget(self.relations)
        self.budget_line = self._stepper(right, "Number of runs", 4, 200, 16)
        self.repeats_line = self._stepper(right, "Each run repeated", 1, 10, 1)
        self.centers_line = self._stepper(right, "Runs in the middle", 0, 10, 0)
        self.summary = label("", "Strong", wrap=True)
        self.summary.setProperty("raw", True)
        right.addWidget(self.summary)
        self.warning = label("", "Muted", wrap=True)
        self.warning.setProperty("raw", True)
        right.addWidget(self.warning)
        self.add_button("cancel", "Cancel", "outlined")
        self.ok = self.add_button("make", "Make the plates", "filled", "check", default=True)
        for key in ("nozzle_temperature", "layer_height", "outer_wall_speed"):
            self.add(key)
        self._piece()
        self._quiet = False
        self.update_plan()

    def _stepper(self, col, text: str, lo: int, hi: int, value: int) -> tuple[QWidget, Stepper]:
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(label(text), 1)
        s = Stepper(lo, hi, value)
        s.spin.setAccessibleName(text)
        s.valueChanged.connect(self.update_plan)
        row.addWidget(s)
        col.addWidget(w)
        return w, s

    # ------------------------------------------------------------ choices
    def add(self, key: str = "") -> None:
        used = {r.key for r in self.factors}
        usual = ("nozzle_temperature", "layer_height", "outer_wall_speed", "infill_density", "wall_count", "flow_ratio", "fan_max", "infill_overlap", "inner_wall_speed")
        row = FactorRow(self, self._usable, key or next((k for k in usual if k not in used), OTHER))
        self.factors.append(row)
        self.rows.addWidget(row)
        row.count.setValue(self.levels.currentData())
        self.update_plan()

    def remove(self, row: FactorRow) -> None:
        self.factors.remove(row)
        row.hide()
        self.rows.removeWidget(row)
        row.deleteLater()
        self.update_plan()

    def _piece(self, *_args) -> None:
        p = trials.PIECES[self.piece.currentData()]
        self.result.setText(tr(p.result))
        self.unit.setText(p.unit)
        self.wish.setCurrentIndex(self.wish.findData(p.goal))
        self.update_plan()

    def _goal(self, key: str) -> None:
        self._wanted, self._picked = key, None
        self.update_plan()

    def _levels(self, *_args) -> None:
        """The same number of values everywhere, as the fractions X^(n-k) want."""
        n = self.levels.currentData()
        self._quiet = True
        for r in self.factors:
            r.count.setValue(n)
            for i, a in enumerate(r.menu.actions() if r.every is not None else ()):
                a.setChecked(i < n)
        self._quiet, self._picked = False, None
        self.update_plan()

    def _design(self, *_args) -> None:
        if not self._quiet and self.design():
            self._picked = self.design().key
            self.update_plan()

    def design(self) -> doe.Design | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    # ------------------------------------------------------------ plan
    def update_plan(self, *_args) -> None:
        if getattr(self, "_quiet", True):
            return
        self._quiet = True
        try:
            self._update()
            self.ok.setEnabled(True)
        except ValueError as exc:
            text = str(exc)
            self.summary.setText(tr(text[:1].upper() + text[1:]))
            self.warning.setText("")
            self.ok.setEnabled(False)
        self._quiet = False
        self.layout().activate()
        self._fit_height()
        QTimer.singleShot(0, self, self._fit_height)           # once the long texts have their final width

    def _update(self) -> None:
        self.goal_text.setText(GOALS[self._wanted])
        factors = [r.factor() for r in self.factors]
        model = []
        try:
            if any(len(set(map(str, f.values))) < 2 for f in factors):
                raise ValueError("choose two values or more for each setting")
            if len({f.key or f.name for f in factors}) < len(factors):
                raise ValueError("the same setting is there twice")
            if not factors:
                raise ValueError("add a setting")
            if len(factors) > 19:
                raise ValueError("at most 19 settings")
            model = [doe.Factor(f.title(), f.values, f.choice) for f in factors]
        finally:
            found = doe.available(model)
            self.list.clear()
            for d in found:
                item = QListWidgetItem(tr(d.title) + (f" · {tr(f'{d.runs} runs')}" if d.runs else ""))
                item.setData(Qt.ItemDataRole.UserRole, d)
                if d.goal != self._wanted:
                    item.setForeground(self.palette().placeholderText())
                self.list.addItem(item)
        keys = [d.key for d in found]
        row = keys.index(self._picked) if self._picked in keys else self._advised(found)
        self.list.setCurrentRow(row)
        d = found[row]
        self.about.setText(d.text)
        self.budget_line[0].setVisible(d.key == "budget")
        self.centers_line[0].setVisible(all(not f.choice for f in factors) and not (d.key.startswith("fraction") and len(factors[0].values) % 2))
        typed = self._relations(d, factors)
        least = doe.smallest(model) - 2
        self.budget_line[1].spin.setMinimum(least)
        if not self.name.text().strip():
            raise ValueError("give a name to the plan")
        if self.name.text().strip() in self.taken:
            raise ValueError("another plan has this name")
        if not self.result.text().strip():
            raise ValueError("say what is measured")
        centers = self.centers_line[1].value() if self.centers_line[0].isVisibleTo(self) else 0
        repeats = self.repeats_line[1].value()
        runs = (self.budget_line[1].value() if d.key == "budget" else d.runs) * repeats + centers
        if runs > trials.MOST_RUNS:
            raise ValueError(f"{runs} runs: at most {trials.MOST_RUNS}")
        sizes = math.prod(len(f.values) for f in factors if f.by_plate)
        plates = runs if self.alone.isChecked() else min(runs, sizes)
        self.summary.setText(tr(f"{runs} parts, {plates} plates or more" if plates > 1 else f"{runs} parts") + "\n" + tr(self._sees(model, runs, d)))
        whole = [f.title(tr) for f in factors if f.by_plate]
        lines = []
        if whole and not self.alone.isChecked():
            lines.append(tr("Changes from plate to plate:") + " " + ", ".join(whole) + ". " + tr("Its effect also holds everything else that differs between two prints: with one plate for each value, it is only a hint."))
        if not self.alone.isChecked():
            lines.append(tr("On a shared plate, a layer has the same time to cool for every part: speeds act less than on a part alone."))
        if d.resolution == 3:
            lines.append(tr("Print the winners again before you trust them."))
        self.warning.setText("\n".join(lines))
        self._args = dict(name=self.name.text().strip(), factors=factors, design=d.key, piece=self.piece.currentData(), alone=self.alone.isChecked(), centers=centers, repeats=repeats,
                          budget=self.budget_line[1].value() if d.key == "budget" else 0, generators=typed)

    def _relations(self, d: doe.Design, factors) -> str:
        """Generators of a fraction, those typed when they suit it. Empty: the usual ones."""
        self.relations.setVisible(d.key.startswith("fraction"))
        if not d.key.startswith("fraction"):
            self._fraction = None
            return ""
        x, n, k = len(factors[0].values), len(factors), int(d.key[8:])
        usual = doe.best_generators(x, n, k)
        if self._fraction != (x, n, k):                          # another plan: its own relations
            self._fraction = x, n, k
            self.generators.setText(doe.write_generators(n, usual))
        self.relation.setText("")
        g = doe.read_generators(x, n, k, self.generators.text())
        r = doe.resolution(x, np.array(g, int))
        names = ", ".join(f"{doe.LETTERS[j]} {f.title(tr)}" for j, f in enumerate(factors))
        self.relation.setText(tr(f"Resolution {doe.ROMAN[r]}") + " · " + doe.write_relation(x, g) + "\n" + names)
        return "" if g == usual else doe.write_generators(n, g)

    def _advised(self, found: list[doe.Design]) -> int:
        """The first plan made for this goal; to understand, the one that also sees the pairs."""
        good = [n for n, d in enumerate(found) if d.goal == self._wanted and d.key != "budget"]
        if self._wanted == "screen" and good:                    # not less than resolution IV when it is affordable
            better = [n for n in good if found[n].resolution >= 4 and found[n].runs <= 16]
            return (better or good)[0]
        if good:
            return good[0]
        others = [n for n, d in enumerate(found) if d.key != "budget"]
        return others[-1] if others else len(found) - 1

    @staticmethod
    def _sees(model, runs: int, d: doe.Design) -> str:
        """Smallest effect found four times out of five, in number of standard deviations of the noise."""
        terms = len(model) + (len(model) * (len(model) - 1) // 2 if d.goal != "screen" else 0) + (len(model) if d.goal == "optimize" else 0)
        dof = max(2, runs - 1 - terms)
        size = 2 * (doe.t_limit(dof) + doe.t_limit(dof, 0.6)) / math.sqrt(runs)
        spread = [np.mean([f.code(v) ** 2 for v in f.values]) for f in model if not f.choice]
        size /= math.sqrt(min(spread, default=1.0) if d.key[:4] in ("full", "frac") else 0.7 if d.goal == "optimize" else 1.0)       # values in the middle say less
        return f"Sees an effect of {size:.1f} times the scatter between two identical parts, or more"

    def _finish(self) -> None:
        a = self._args
        responses = [trials.Response(self.result.text().strip(), self.unit.text().strip(), self.wish.currentData())]
        for on, key, goal in ((self.time.isChecked(), "time", "min"), (self.mass.isChecked(), "mass", "")):
            if on:
                name, unit = trials.AUTO[key]
                responses.append(trials.Response(tr(name), unit, goal, auto=key))
        import secrets
        e = trials.Experiment(responses=responses, seed=secrets.randbelow(10 ** 6), **a)
        e.plan()
        self.experiment = e

    def accept(self) -> None:
        if self.ok.isEnabled():
            self._finish()
            super().accept()
