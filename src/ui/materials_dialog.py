"""Material library: ready-made starting points, and the user's own materials."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from slicer import profiles, schema
from slicer.schema import FILAMENT
from ui import dialogs
from ui.dialogs import Dialog
from ui.i18n import tr
from ui.planning_page import number_field, parse_number
from ui.widgets import Button, label

FIELDS = (("filament_density", "Density"), ("nozzle_temperature_first", "Nozzle, first layer"), ("nozzle_temperature", "Nozzle"),
          ("bed_temperature_first", "Bed, first layer"), ("bed_temperature", "Bed"), ("fan_min", "Fan, normal layers"),
          ("fan_max", "Fan, short layers"), ("max_volumetric_speed", "Max volumetric speed"), ("flow_ratio", "Flow ratio"),
          ("release_temperature", "Release temperature"))


class MaterialsDialog(Dialog):
    def __init__(self, parent, current: str = ""):
        super().__init__(parent, "Material library", "layers", width=760)
        self.chosen: str | None = None
        self.deleted: list[str] = []
        self.current = ""
        self.body.addWidget(label("Moderate starting values, never tuned on your printer: the range printed on the spool comes first. "
                                  "Change them and save the result as your own material.", "Muted", wrap=True))
        cols = QHBoxLayout()
        cols.setSpacing(20)
        self.body.addLayout(cols, 1)
        left = QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search")
        self.search.setAccessibleName("Search")
        self.search.textChanged.connect(self._filter)
        left.addWidget(self.search)
        self.list = QListWidget()
        self.list.setAccessibleName("Materials")
        self.list.setMinimumSize(270, 380)
        self.list.currentItemChanged.connect(lambda item, _old: self._show(item.data(Qt.ItemDataRole.UserRole) if item else ""))
        self.list.itemDoubleClicked.connect(lambda _i: self.use())
        left.addWidget(self.list, 1)
        cols.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(8)
        self.title = label("", "Strong")
        right.addWidget(self.title)
        self.needs = label("", "Muted", wrap=True)
        right.addWidget(self.needs)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 1)
        self.fields: dict[str, QLineEdit] = {}
        for r, (key, text) in enumerate(FIELDS):
            f = number_field(None, "")
            f.setAccessibleName(text)
            grid.addWidget(label(text), r, 0)
            grid.addWidget(f, r, 1)
            grid.addWidget(label(schema.BY_KEY[key].unit or "", "Muted"), r, 2)
            self.fields[key] = f
        right.addLayout(grid)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Brand, material, colour")
        self.name.setAccessibleName("Name of your material")
        right.addWidget(self.name)
        save = Button("Save as my material", "save", "outlined")
        save.setAutoDefault(False)
        save.clicked.connect(self.save)
        right.addWidget(save)
        self.error = label("", "Muted", wrap=True)
        right.addWidget(self.error)
        right.addStretch(1)
        cols.addLayout(right, 1)
        self.delete_btn = self.add_button("delete", "Delete", "text", left=True, closes=False, on_click=self.delete)
        self.add_button("close", "Close", "outlined")
        self.use_btn = self.add_button("use", "Use this material", "filled", "check", closes=False, on_click=self.use)
        self._fill(current)

    def _fill(self, wanted: str = "") -> None:
        self.list.blockSignals(True)
        self.list.clear()
        names = profiles.names(FILAMENT)
        own = [n for n in names if not profiles.is_builtin(FILAMENT, n)]
        for name in own + [n for n in names if n not in own]:
            row = QListWidgetItem(name if name in own else tr(name))
            row.setData(Qt.ItemDataRole.UserRole, name)
            self.list.addItem(row)
        self.list.blockSignals(False)
        rows = [self.list.item(k) for k in range(self.list.count())]
        self.list.setCurrentItem(next((i for i in rows if i.data(Qt.ItemDataRole.UserRole) == wanted), rows[0]))
        self._filter(self.search.text())

    def _filter(self, text: str) -> None:
        for k in range(self.list.count()):
            row = self.list.item(k)
            row.setHidden(text.strip().lower() not in row.text().lower())

    def _show(self, name: str) -> None:
        self.current = name
        if not name:
            return
        values = profiles.get(FILAMENT, name)
        builtin = profiles.is_builtin(FILAMENT, name)
        self.title.setProperty("raw", not builtin)
        self.title.setText(name)
        needs = profiles.NEEDS.get(str(values["filament_type"]).upper(), ())
        self.needs.setText("\n".join(needs))
        self.needs.setVisible(bool(needs))
        for key, f in self.fields.items():
            f.setText(f"{values[key]:g}")
        self.name.setText("" if builtin else name)
        self.delete_btn.setVisible(not builtin)
        self.error.setText("")

    def _values(self) -> dict:
        values = dict(profiles.get(FILAMENT, self.current))
        for key, text in FIELDS:
            try:
                number = parse_number(self.fields[key].text())
                if number is None:
                    raise ValueError
                values[key] = schema.coerce(key, number)
            except ValueError:
                raise ValueError(f"{text}: this value is not possible") from None
        return values

    def save(self) -> bool:
        try:
            values, name = self._values(), self.name.text().strip()
            if not name:
                raise ValueError("Give your material a name")
            if profiles.is_builtin(FILAMENT, name):
                raise ValueError("This name is already used by the library: choose another one")
            if name != self.current and name in profiles.names(FILAMENT):
                raise ValueError("A material with this name already exists")
            profiles.save(FILAMENT, name, values)
        except (ValueError, OSError) as exc:
            self.error.setText(str(exc))
            return False
        self._fill(name)
        self.error.setText("Material saved")
        return True

    def use(self) -> None:
        try:
            changed = self._values() != profiles.get(FILAMENT, self.current)
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        if changed:             # typed values are never dropped silently
            self.error.setText("The values were changed: save them as your material first")
            return
        self.chosen = self.current
        self.result_key = "use"
        self.accept()

    def delete(self) -> None:
        if dialogs.ask(self, "Delete this material?", f"{self.current} will be deleted. This cannot be undone.",
                       [("cancel", "Cancel", "outlined"), ("delete", "Delete", "filled")], "warning") != "delete":
            return
        try:
            profiles.delete(FILAMENT, self.current)
        except OSError as exc:
            self.error.setText(str(exc))
            return
        self.deleted.append(self.current)
        self._fill()
