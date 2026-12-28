"""Flat parts printed on top of each other, one empty layer apart, and pulled apart afterwards."""

from __future__ import annotations

import json
import math

TITLE = "Stacked copies"
TIP = "Prints flat parts on top of each other, with one empty layer between them, to be pulled apart afterwards: a whole batch without ejection. The underside is rougher than on the bed. Menu More."
ASKED = "PrusaSlicer #4008 and #4041, OrcaSlicer #5494, Bambu Studio #10514; described by Hackaday, 24 December 2023"
ORDER = 4
GROUP = "series"
PLUGIN = True

KEY = "stacked"
SETTINGS = (("process", "Special", "Special modes", [
    (KEY, "Stacked copies", "", {"per_object": True, "hidden": True}),
]),)

FRENCH = """
Stacked copies => Copies empilées
Prints flat parts on top of each other, with one empty layer between them, to be pulled apart afterwards: a whole batch without ejection. The underside is rougher than on the bed. Menu More. => Imprime des pièces plates les unes sur les autres, avec une couche vide entre elles, à séparer ensuite : tout un lot sans éjection. Le dessous est plus rugueux que sur le plateau. Menu Plus.
Stack copies… => Empiler des copies…
Copies, one above the other => Copies, l'une au-dessus de l'autre
Empty layers between them => Couches vides entre elles
Iron the tops => Lisser les dessus
A smooth top holds less to the next part, but on wide parts it can double the time. => Un dessus lisse tient moins à la pièce suivante, mais sur de larges pièces cela peut doubler la durée.
Try with two copies first: whether they come apart depends on the material, the layer height and the fan. One layer is the usual start, up to 0.3 mm. => Essayez d'abord avec deux copies : leur séparation dépend de la matière, de la hauteur de couche et du ventilateur. Une couche est le départ habituel, jusqu'à 0,3 mm.
Stack => Empiler
Enter whole numbers => Entrez des nombres entiers
Select one part first => Sélectionnez d'abord une pièce
{0} does not lie flat on itself: {1} % of its underside would hang in the air => {0} ne repose pas à plat sur elle-même : {1} % de son dessous serait dans le vide
At most {0} copies under the height of the printer => Au plus {0} copies sous la hauteur de l'imprimante
Adaptive layers: turn them off first, the empty layers would not be where they are needed => Couches adaptatives : désactivez-les d'abord, les couches vides ne seraient pas au bon endroit
{0}: the layer height changed since the copies were stacked, stack them again => {0} : la hauteur de couche a changé depuis l'empilage, empilez-les de nouveau
{0} copies stacked, {1} mm high => {0} copies empilées, {1} mm de haut
"""


def heights(size: float, first: float, layer: float, empty: int, copies: int) -> list[float]:
    """Height of the bottom of each copy, so that all of them are cut in the same layers."""
    def layers(h):                      # a layer is printed when its middle is in the part
        return max(0, math.ceil(h / layer - 0.5 - 1e-6))
    top = first + layers(size - first) * layer
    each = layers(size) * layer
    return [0.0] + [round(top + empty * layer + k * (each + empty * layer), 5) for k in range(copies - 1)]


def hanging(tri) -> float:
    """Share of the underside that has nothing flat under it when a part lies on its own copy."""
    import numpy as np

    from slicer import engine
    tri = np.asarray(tri, float)
    z = tri[:, :, 2]
    low, top = tri[(z < z.min() + 0.02).all(1)], tri[(z > z.max() - 0.02).all(1)]
    if not len(low) or not len(top):
        return 1.0
    cell = 0.2
    a, ax, ay = engine.shadow(low, cell, whole=False)
    b, bx, by = engine.shadow(top, cell, whole=False)
    out = np.zeros_like(a)
    dx, dy = int(round((bx - ax) / cell)), int(round((by - ay) / cell))
    y0, y1, x0, x1 = max(0, dy), min(a.shape[0], dy + b.shape[0]), max(0, dx), min(a.shape[1], dx + b.shape[1])
    if y1 > y0 and x1 > x0:
        out[y0:y1, x0:x1] = b[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
    return float((a & ~out).sum() / max(1, a.sum()))


def layer_of(cfg: dict) -> list[float]:
    return [round(cfg["first_layer_height"], 4), round(cfg["layer_height"], 4)]


def stack(project, plate, item, copies: int, empty: int = 1, iron: bool = False):
    """Replaces ``item`` by a pile of itself. Raises ValueError, in words for the user."""
    import numpy as np

    from slicer.project import Item
    cfg = project.plate_config(plate)
    if cfg["adaptive_layers"]:
        raise ValueError("Adaptive layers: turn them off first, the empty layers would not be where they are needed")
    tri = project.geometry(item)
    size = float(project.size(item)[2])
    bare = hanging(tri)
    if bare > 0.03:
        raise ValueError(f"{item.name} does not lie flat on itself: {100 * bare:.0f} % of its underside would hang in the air")
    at = heights(size, cfg["first_layer_height"], cfg["layer_height"], empty, copies)
    if at[-1] + size > cfg["bed_z"]:
        most = sum(z + size <= cfg["bed_z"] for z in heights(size, cfg["first_layer_height"], cfg["layer_height"], empty, copies))
        raise ValueError(f"At most {most} copies under the height of the printer")
    whole = np.concatenate([tri + np.array([0, 0, z], np.float32) for z in at])
    own = {k: v for k, v in item.overrides.items() if k != KEY}
    if iron:
        own["ironing"] = True
    own[KEY] = json.dumps([*layer_of(cfg), copies])
    new = Item(f"{item.name} ×{copies}"[:60], project.add_mesh(whole), [list(c) for c in item.copies], slot=item.slot, overrides=own,
               bodies=[[f"{n} {k + 1}", c, s] for k in range(copies) for n, c, s in item.bodies])
    plate.items[plate.items.index(item)] = new
    return new, at


def problems(project, plate) -> list[str]:
    cfg, out = project.plate_config(plate), []
    for item in plate.items:
        try:
            first, layer, _n = json.loads(item.overrides.get(KEY, "null") or "null") or (None, None, None)
        except (ValueError, TypeError):
            continue
        if first is not None and [first, layer] != layer_of(cfg):
            out.append(f"{item.name}: the layer height changed since the copies were stacked, stack them again")
        if first is not None and cfg["adaptive_layers"]:
            out.append("Adaptive layers: turn them off first, the empty layers would not be where they are needed")
    return out


def window(win):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QGridLayout, QLineEdit
    from ui import dialogs
    from ui.widgets import SwitchRow, label
    ws = win.ws

    def open_() -> None:
        parts = [i for i in ws.selected_items() if i.kind == "part"] or [i for i in ws.plate.items if i.kind == "part"]
        if len(parts) != 1:
            win.snackbar.show_message("Select one part first")
            return
        if not win.need_printer():
            return
        dlg = dialogs.Dialog(win, "Stacked copies", "layers", width=520)
        dlg.body.addWidget(label("Try with two copies first: whether they come apart depends on the material, the layer height and the fan. One layer is the usual start, up to 0.3 mm.", "Muted", wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        fields = []
        for r, (title, value) in enumerate((("Copies, one above the other", 2), ("Empty layers between them", 1))):
            f = QLineEdit(str(value))
            f.setFixedWidth(80)
            f.setAlignment(Qt.AlignmentFlag.AlignRight)
            f.setAccessibleName(title)
            grid.addWidget(label(title, "Strong"), r, 0)
            grid.addWidget(f, r, 1)
            fields.append(f)
        dlg.body.addLayout(grid)
        iron = SwitchRow("Iron the tops", "A smooth top holds less to the next part, but on wide parts it can double the time.", False)
        dlg.body.addWidget(iron)
        error = label("", "Strong", wrap=True)
        dlg.body.addWidget(error)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("stack", "Stack", "filled")
        dlg.fields, dlg.iron, dlg.error = fields, iron, error
        while True:
            dlg.exec()
            if dlg.result_key != "stack":
                return
            dlg.result_key = None
            try:
                try:
                    copies, empty = (int(f.text()) for f in fields)
                    if not (2 <= copies <= 500 and 1 <= empty <= 5):
                        raise ValueError
                except ValueError:
                    raise ValueError("Enter whole numbers") from None
                new, at = stack(ws.project, ws.plate, parts[0], copies, empty, iron.isChecked())
                break
            except ValueError as exc:
                error.setText(str(exc))
        ws.selection = {(new.id, 0)}
        ws.commit()
        ws.plate_changed.emit()
        ws.selection_changed.emit()
        win.snackbar.show_message(f"{copies} copies stacked, {at[-1] + float(ws.project.size(parts[0])[2]):.1f} mm high")
    win.prepare_page.add_tool("Stack copies…", open_, TIP, group="part")
    win.stack_copies = open_
