"""Adds or changes the connection to a printer."""

from __future__ import annotations

import uuid

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit

import printers
from printers import Link
from ui.dialogs import Dialog
from ui.tasks import Task
from ui.widgets import Button, Combo, SwitchRow, label


class LinkDialog(Dialog):
    def __init__(self, parent, link: Link | None = None):
        super().__init__(parent, "Connection to a printer", "printer", width=560)
        self.old, self.link = link, None
        self._task: Task | None = None
        row = QHBoxLayout()
        row.setSpacing(8)
        self.host = QLineEdit(link.host if link else "")
        self.host.setPlaceholderText("printer.local")
        self.host.setAccessibleName("Address of the printer")
        self.find_btn = Button("Recognize", "check", "outlined")
        self.find_btn.setAutoDefault(False)
        self.find_btn.setToolTip("Looks at which services answer at this address")
        self.find_btn.clicked.connect(self.detect)
        row.addWidget(self.host, 1)
        row.addWidget(self.find_btn)
        self.body.addWidget(label("Address on the local network", "Strong"))
        self.body.addLayout(row)
        self.body.addWidget(label("Type", "Strong"))
        self.kind = Combo()
        self.kind.setAccessibleName("Type")
        for k in printers.KINDS:
            self.kind.addItem(k.name, k.id)
        self.body.addWidget(self.kind)
        self.help = label("", "Muted", wrap=True)
        self.body.addWidget(self.help)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        self.fields, self.labels = {}, {}
        for r, key in enumerate(("name", "user", "key", "serial")):
            self.labels[key], self.fields[key] = label("Name", "Strong"), QLineEdit(getattr(link, key) if link else "")
            grid.addWidget(self.labels[key], r, 0)
            grid.addWidget(self.fields[key], r, 1)
        self.fields["key"].setEchoMode(QLineEdit.EchoMode.Password)
        self.fields["name"].setPlaceholderText("Name shown in the list")
        self.body.addLayout(grid)
        self.options: dict[str, SwitchRow] = {}
        for k in printers.KINDS:
            for key, text, default in k.options:
                if key not in self.options:
                    self.options[key] = SwitchRow(text, "", bool((link.options if link else {}).get(key, default)))
                    self.body.addWidget(self.options[key])
        self.error = label("", "Muted", wrap=True)
        self.body.addWidget(self.error)
        if link is not None:
            self.add_button("delete", "Delete", "text")
        self.add_button("cancel", "Cancel", "outlined")
        self.add_button("save", "Save", "filled", closes=False, on_click=self.save, default=True)
        self.kind.setCurrentIndex(max(0, self.kind.findData(link.kind if link else printers.KINDS[0].id)))
        self.kind.currentIndexChanged.connect(self._kind)
        self._kind()

    def _kind(self, *_args) -> None:
        k = printers.BY_ID[self.kind.currentData()]
        self.help.setText(k.help)
        for key, text in (("name", "Name"), ("user", "User name" if k.user else ""), ("key", k.key), ("serial", k.serial)):
            self.labels[key].setText(text)
            for w in (self.labels[key], self.fields[key]):
                w.setVisible(bool(text))
            self.fields[key].setAccessibleName(text)
        self.fields["user"].setPlaceholderText(k.user)
        shown = {key: default for key, _t, default in k.options}
        for key, row in self.options.items():
            row.setVisible(key in shown)
            if key in shown and (self.old is None or self.old.kind != k.id):
                row.switch.setChecked(shown[key])

    def detect(self) -> None:
        if self._task is not None:
            return
        host = self.host.text()
        self.find_btn.setEnabled(False)
        self.error.setText("Looking for the type of the printer…")
        task = self._task = Task(lambda _tick: printers.detect(host), self)

        def then(kind, error):
            task.wait()
            self._task = None
            self.find_btn.setEnabled(True)
            if kind:
                self.kind.setCurrentIndex(self.kind.findData(kind))
            self.error.setText(str(error) if error else f"Recognized: {printers.BY_ID[kind].name}" if kind else
                               "Not recognised. Check that the printer is on and that its local mode is turned on, or choose the type yourself")
        task.done.connect(then)
        task.start()

    def done(self, result: int) -> None:
        if self._task is not None:
            self._task.wait()
        super().done(result)

    def save(self) -> None:
        k = printers.BY_ID[self.kind.currentData()]
        values = {key: f.text().strip() for key, f in self.fields.items()}
        same = self.old is not None and (self.old.kind, self.old.host, self.old.key) == (k.id, self.host.text().strip(), values["key"])
        link = Link(self.old.id if self.old else uuid.uuid4().hex[:8], k.id, values["name"] or k.name, self.host.text().strip(), values["key"] if k.key else "",
                    values["user"] if k.user else "", values["serial"] if k.serial else "",
                    {key: self.options[key].isChecked() for key, _t, _d in k.options}, dict(self.old.pins) if same else {})
        try:
            printers.make(link)
        except printers.PrinterError as exc:
            self.error.setText(str(exc))
            return
        self.link, self.result_key = link, "save"
        self.accept()
