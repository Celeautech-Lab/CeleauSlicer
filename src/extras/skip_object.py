"""Stops printing one object of the plate while the others go on, on a Klipper printer."""

from __future__ import annotations

TITLE = "Drop one object during a print"
TIP = "One object came off the bed? Drop it alone: the others are finished as planned. For Klipper, with [exclude_object] in printer.cfg and the object labels turned on in the printer settings. A button on the Printer page."
ASKED = "Bambu Studio has it for its own printers; Klipper needs another program"
ORDER = 16
GROUP = "series"
PLUGIN = True

FRENCH = """
Drop one object during a print => Abandonner un objet en cours d'impression
One object came off the bed? Drop it alone: the others are finished as planned. For Klipper, with [exclude_object] in printer.cfg and the object labels turned on in the printer settings. A button on the Printer page. => Un objet s'est décollé ? Abandonnez-le seul : les autres sont terminés comme prévu. Pour Klipper, avec [exclude_object] dans printer.cfg et le repérage des objets activé dans les réglages de l'imprimante. Un bouton de la page Imprimante.
Drop one object… => Abandonner un objet…
Start a print on a Klipper printer first => Lancez d'abord une impression sur une imprimante Klipper
This print has no object to choose: turn the object labels on in the printer settings, and add [exclude_object] to printer.cfg => Cette impression n'a pas d'objet à choisir : activez le repérage des objets dans les réglages de l'imprimante, et ajoutez [exclude_object] à printer.cfg
Click the object to drop. This cannot be undone. => Cliquez sur l'objet à abandonner. C'est définitif.
Drop {0} => Abandonner {0}
Drop one object => Abandonner cet objet
{0} is dropped, the others go on => {0} est abandonné, les autres continuent
Already dropped: {0} => Déjà abandonnés : {0}
In a series, the next part prints all its objects again. => Dans une série, la pièce suivante imprime de nouveau tous ses objets.
A Klipper printer is connected => Une imprimante Klipper est connectée
"""


def suits(seen: dict) -> str | None:
    return "A Klipper printer is connected" if "moonraker" in seen["links"] else None


def read(answer: dict) -> tuple[list[dict], set[str], str]:
    """([{name, x, y, shape}], dropped names, object under way) told by Klipper."""
    e = ((answer or {}).get("status") or {}).get("exclude_object") or {}
    out = []
    for o in e.get("objects") or []:
        c, shape = o.get("center") or [], o.get("polygon") or []
        if o.get("name") and (len(c) >= 2 or len(shape) > 2):
            shape = [(float(p[0]), float(p[1])) for p in shape]
            x, y = (float(c[0]), float(c[1])) if len(c) >= 2 else (sum(p[0] for p in shape) / len(shape), sum(p[1] for p in shape) / len(shape))
            out.append({"name": str(o["name"]), "x": x, "y": y, "shape": shape if len(shape) > 2 else [(x - 5, y - 5), (x + 5, y - 5), (x + 5, y + 5), (x - 5, y + 5)]})
    return out, {str(n) for n in e.get("excluded_objects") or []}, str(e.get("current_object") or "")


def order_for(name: str) -> str:
    """The command, only for a name that Klipper itself could have given."""
    if not name or not all(c.isalnum() or c in "_-." for c in name):
        raise ValueError(name)
    return f"EXCLUDE_OBJECT NAME={name}"


def window(win):
    from PySide6.QtCore import QPointF, Qt, Signal
    from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
    from PySide6.QtWidgets import QWidget
    from ui import dialogs, theme
    from ui.widgets import Button, label
    page = win.printer_page

    class Map(QWidget):
        chosen = Signal(str)

        def __init__(self, objects, dropped, now, bed):
            super().__init__()
            self.objects, self.dropped, self.now, self.bed, self.pick = objects, dropped, now, bed, ""
            self.setFixedSize(440, max(120, min(440, round(440 * bed[1] / bed[0]))))
            self.setAccessibleName("Drop one object")

        def _polygon(self, o) -> QPolygonF:
            k = self.width() / self.bed[0]
            return QPolygonF([QPointF(x * k, self.height() - y * k) for x, y in o["shape"]])

        def mousePressEvent(self, event):  # noqa: N802
            hit = next((o["name"] for o in self.objects if o["name"] not in self.dropped and self._polygon(o).containsPoint(event.position(), Qt.FillRule.OddEvenFill)), "")
            self.pick = hit
            self.update()
            self.chosen.emit(hit)

        def paintEvent(self, _event):  # noqa: N802
            t = theme.tokens()
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(t.outline_variant), 1))
            p.drawRect(0, 0, self.width() - 1, self.height() - 1)
            for o in self.objects:
                gone, on = o["name"] in self.dropped, o["name"] == self.pick
                p.setPen(QPen(QColor(t.outline if gone else t.fg), 3 if o["name"] == self.now else 1.5, Qt.PenStyle.DashLine if gone else Qt.PenStyle.SolidLine))
                p.setBrush(QColor(t.fg) if on else Qt.BrushStyle.NoBrush)
                p.drawPolygon(self._polygon(o))

    def ask() -> None:
        s = page.now
        if s is None or not s.ready or s.link.kind != "moonraker" or s.state.state not in ("printing", "paused"):
            win.snackbar.show_message("Start a print on a Klipper printer first")
            return
        driver = s.driver
        s.run(lambda _tick: driver.call("POST", "/printer/objects/query", {"objects": {"exclude_object": None}}),
              lambda answer, error: dialogs.error(win, "Drop one object during a print", str(error)) if error is not None else show(s, read(answer)))

    def show(session, found) -> None:
        objects, dropped, now = found
        if not objects:
            dialogs.info(win, "Drop one object during a print", "This print has no object to choose: turn the object labels on in the printer settings, and add [exclude_object] to printer.cfg")
            return
        c = win.ws.project.config["printer"]
        reach = [max(p[k] for o in objects for p in o["shape"]) for k in (0, 1)]
        dlg = dialogs.Dialog(win, "Drop one object during a print", "warning", width=500)
        dlg.body.addWidget(label("Click the object to drop. This cannot be undone.", "Muted", wrap=True))
        plan = Map(objects, dropped, now, (max(c["bed_x"], reach[0]), max(c["bed_y"], reach[1])))
        dlg.body.addWidget(plan, 0, Qt.AlignmentFlag.AlignCenter)
        name = label("", "Strong")
        dlg.body.addWidget(name)
        if dropped:
            dlg.body.addWidget(label(f"Already dropped: {', '.join(sorted(dropped))}", "Muted", wrap=True))
        dlg.body.addWidget(label("In a series, the next part prints all its objects again.", "Muted", wrap=True))
        dlg.add_button("cancel", "Cancel", "outlined")
        go = dlg.add_button("drop", "Drop one object", "filled")
        go.setEnabled(False)

        def picked(what: str) -> None:
            name.setText(f"Drop {what}" if what else "")
            go.setEnabled(bool(what))
        plan.chosen.connect(picked)
        dlg.plan = plan
        dlg.exec()
        if dlg.result_key != "drop" or not plan.pick:
            return
        what, driver = plan.pick, session.driver
        session.run(lambda _tick: driver.call("POST", "/printer/gcode/script", {"script": order_for(what)}),
                    lambda _r, error: dialogs.error(win, "The printer did not obey", str(error)) if error is not None else win.snackbar.show_message(f"{what} is dropped, the others go on"))
    button = Button("Drop one object…", "close", "text")
    button.clicked.connect(ask)
    page.tools.addWidget(button)
    win.show_objects = show
