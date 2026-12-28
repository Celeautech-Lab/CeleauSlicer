"""Settings of an object that change with the height: stronger at the foot, faster in the middle…"""

from __future__ import annotations

import json

TITLE = "Settings by height"
TIP = "Gives an object other settings between two heights: more walls around a screw, a denser foot, slower at the top. Select an object, then menu More."
ASKED = "Standard in PrusaSlicer and OrcaSlicer"
ORDER = 7
GROUP = "strength"

KEY = "height_settings"
SETTINGS = (("process", "Special", "Special modes", [
    (KEY, "Settings by height", "", {"per_object": True, "hidden": True}),
]),)

FRENCH = """
Settings by height => Réglages par hauteur
Gives an object other settings between two heights: more walls around a screw, a denser foot, slower at the top. Select an object, then menu More. => Donne à un objet d'autres réglages entre deux hauteurs : plus de parois autour d'une vis, un pied plus dense, plus lent en haut. Sélectionnez un objet, puis menu Plus.
Settings by height… => Réglages par hauteur…
Select one object first => Sélectionnez d'abord un objet
Height ranges of {0} => Plages de hauteur de {0}
New range => Nouvelle plage
Remove the range => Retirer la plage
From {0} to {1} mm: {2} => De {0} à {1} mm : {2}
no setting yet => aucun réglage
{0} setting(s) => {0} réglage(s)
Everything between two ranges keeps the settings of the object. Supports, brim and precision do not change with the height. => Tout ce qui est entre deux plages garde les réglages de l'objet. Supports, bordure et précision ne changent pas avec la hauteur.
Add a range, then change its settings here. => Ajoutez une plage, puis changez ses réglages ici.
Two ranges overlap, or one of them is empty => Deux plages se chevauchent, ou l'une d'elles est vide
"""

# What the engine reads once for the whole object.
WHOLE = {"layer_height", "adaptive_layers", "adaptive_quality", "adaptive_min_height", "adaptive_max_height", "exact_height", "layer_profile",
         "spiral_vase", "xy_compensation", "elephant_foot", "paint_depth", "brick_layers", "fuzzy_skin_thickness", "fuzzy_skin_distance", KEY}


def allowed(s) -> bool:
    return s.scope == "process" and s.per_object and s.key not in WHOLE and s.page not in ("Support", "Multi")


def parse(text: str) -> list[tuple[float, float, dict]]:
    """[(from, to, {setting: value})] sorted, whatever is wrong left out."""
    from slicer import schema
    try:
        rows = json.loads(text or "[]")
        out = []
        for z0, z1, values in rows:
            good = {}
            for k, v in values.items():
                if k in schema.BY_KEY and allowed(schema.BY_KEY[k]):
                    try:
                        good[k] = schema.coerce(k, v)
                    except ValueError:
                        pass
            out.append((float(z0), float(z1), good))
        return sorted(out, key=lambda r: r[:2])
    except (ValueError, TypeError, AttributeError):
        return []


def ranges(config: dict) -> list[tuple[float, float, dict]]:
    return parse(config.get(KEY, ""))


def sound(rows) -> bool:
    return all(a < b for a, b, _v in rows) and all(p[1] <= q[0] + 1e-9 for p, q in zip(rows, rows[1:]))


def window(win):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QListWidget
    from slicer import schema
    from ui import dialogs
    from ui.i18n import tr
    from ui.settings_panel import SettingsPanel
    from ui.widgets import Button, label
    ws = win.ws

    def edit() -> None:
        items = [i for i in ws.selected_items() if i.kind == "part"]
        if len(items) != 1:
            win.snackbar.show_message("Select one object first")
            return
        item = items[0]
        height = float(ws.project.size(item)[2])
        rows = [[a, b, dict(v)] for a, b, v in parse(item.overrides.get(KEY, ""))]
        dlg = dialogs.Dialog(win, f"Height ranges of {item.name}", "layers", width=640)
        dlg.body.addWidget(label("Everything between two ranges keeps the settings of the object. Supports, brim and precision do not change with the height.", "Muted", wrap=True))
        listed = QListWidget()
        listed.setProperty("raw", True)
        listed.setFixedHeight(110)
        listed.setAccessibleName("Settings by height")
        dlg.body.addWidget(listed)
        line = QHBoxLayout()
        line.setSpacing(8)
        ends = []
        for text in ("From", "To"):
            line.addWidget(label(text, "Strong"))
            f = QLineEdit()
            f.setFixedWidth(80)
            f.setAlignment(Qt.AlignmentFlag.AlignRight)
            f.setAccessibleName(text)
            line.addWidget(f)
            line.addWidget(label("mm", "CardSubtitle"))
            ends.append(f)
        line.addStretch(1)
        drop = Button("Remove the range", "trash", "text")
        new = Button("New range", "plus", "outlined")
        for b in (drop, new):
            b.setAutoDefault(False)
            line.addWidget(b)
        dlg.body.addLayout(line)
        hint = label("Add a range, then change its settings here.", "Muted")
        dlg.body.addWidget(hint)
        panel = SettingsPanel(("process",), True, pages=("Quality", "Strength", "Speed", "Special"))
        for key, (s, row, _box, _undo) in panel.rows.items():
            if not allowed(s):
                panel._off.add(key)                 # never shown here
                panel._values[key] = (s.default, False)
        panel.setMinimumHeight(300)
        dlg.body.addWidget(panel, 1)
        error = label("", "Muted", wrap=True)
        dlg.body.addWidget(error)
        base = {**schema.defaults(), **ws.project.item_config(ws.plate, item)}

        def current():
            k = listed.currentRow()
            return rows[k] if 0 <= k < len(rows) else None

        def show(k: int | None = None) -> None:
            k = listed.currentRow() if k is None else k
            listed.blockSignals(True)
            listed.clear()
            for a, b, v in rows:
                listed.addItem(tr(f"From {a:g} to {b:g} mm: " + (f"{len(v)} setting(s)" if v else "no setting yet")))
            listed.setCurrentRow(min(k, len(rows) - 1))
            listed.blockSignals(False)
            fill()

        def fill(*_a) -> None:
            r = current()
            for w in (panel, drop, *ends):
                w.setEnabled(r is not None)
            hint.setVisible(r is None)
            if r is not None:
                for f, v in zip(ends, r):
                    f.setText(f"{v:g}")
                panel.set_values(lambda key: (r[2].get(key, base[key]), key in r[2]) if allowed(schema.BY_KEY[key]) else (schema.BY_KEY[key].default, False))

        def moved(which: int) -> None:
            r = current()
            try:
                v = float(ends[which].text().replace(",", "."))
                if r is not None and 0 <= v <= 10000 and r[which] != v:
                    r[which] = v
                    show()
            except ValueError:
                fill()

        def add() -> None:
            at = max((r[1] for r in rows), default=0.0)
            rows.append([round(at, 2), round(min(at + 5, height) if at < height else at + 5, 2), {}])
            show(len(rows) - 1)

        def change(key, value) -> None:
            r = current()
            if r is not None:
                r[2][key] = value
                show()

        def undo(key) -> None:
            r = current()
            if r is not None:
                r[2].pop(key, None)
                show()

        def remove() -> None:
            if current() is not None:
                rows.pop(listed.currentRow())
                show()
        listed.currentRowChanged.connect(fill)
        for k, f in enumerate(ends):
            f.editingFinished.connect(lambda k=k: moved(k))
        new.clicked.connect(add)
        drop.clicked.connect(remove)
        panel.edited.connect(change)
        panel.reset.connect(undo)
        panel.invalid.connect(error.setText)
        dlg.panel, dlg.rows, dlg.add, dlg.ends = panel, rows, add, ends
        show(0)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("use", "Use", "filled")
        while True:
            dlg.exec()
            if dlg.result_key != "use":
                return
            good = sorted(([a, b, v] for a, b, v in rows if v), key=lambda r: r[:2])
            if sound(good):
                break
            error.setText("Two ranges overlap, or one of them is empty")
            dlg.result_key = None
        if good:
            ws.set_value("object", KEY, json.dumps(good, separators=(",", ":"), sort_keys=True))
        else:
            ws.reset_value("object", KEY)
    win.prepare_page.add_tool("Settings by height…", edit, TIP, group="part")
    win.edit_heights = edit
