"""Pauses at a height, and the pockets of a part that ask for one: nut, magnet, bearing, tag put inside."""

from __future__ import annotations

import re

TITLE = "Pause to put something inside"
TIP = "Finds the pockets that the print will close and pauses just before: put a nut, a magnet or a bearing, then resume. Also pauses at any height. Menu More."
ASKED = "Own idea; pauses at a height are asked in every slicer"
ORDER = 5
GROUP = "create"
PLUGIN = True

KEY = "pause_heights"
SETTINGS = (("process", "Special", "Special modes", [
    (KEY, "Pause at these heights", "", {"tip": "In mm, separated by spaces, for example 12.4 20. The printer stops before the first layer above. In a series, every part stops there."}),
]),)

FRENCH = """
Pause to put something inside => Pause pour insert
Finds the pockets that the print will close and pauses just before: put a nut, a magnet or a bearing, then resume. Also pauses at any height. Menu More. => Trouve les logements que l'impression va refermer et met en pause juste avant : posez un écrou, un aimant ou un roulement, puis reprenez. Met aussi en pause à n'importe quelle hauteur. Menu Plus.
Pause at these heights => Pause à ces hauteurs
In mm, separated by spaces, for example 12.4 20. The printer stops before the first layer above. In a series, every part stops there. => En mm, séparées par des espaces, par exemple 12.4 20. L'imprimante s'arrête avant la première couche au-dessus. Dans une série, chaque pièce s'y arrête.
Pause for an insert… => Pause pour insert…
Pockets that will be closed => Logements qui seront refermés
{0}: {1} × {2} mm, {3} mm deep, closed at {4} mm => {0} : {1} × {2} mm, profond de {3} mm, fermé à {4} mm
No pocket closed by a flat roof on this plate. A pause at any height is in the special modes. => Aucun logement fermé par un plafond plat sur ce plateau. Une pause à n'importe quelle hauteur se règle dans les modes spéciaux.
What you put in must stay under the edge of the pocket: the nozzle passes just above it. A magnet must be glued or it jumps to the nozzle. => Ce que vous posez doit rester sous le bord du logement : la buse passe juste au-dessus. Un aimant doit être collé, sinon il saute sur la buse.
Pause there => Mettre en pause là
{0} pause(s) on this plate => {0} pause(s) sur ce plateau
Pause at {0} mm => Pause à {0} mm
"""


def parse(text: str) -> list[float]:
    """12.4 20, 12,4;20 or 12.4, 20: a comma followed by a space separates, otherwise it is a decimal one."""
    out = []
    for word in re.split(r"[;\s]+", str(text).replace(", ", " ")):
        try:
            v = float(word.strip(",").replace(",", "."))
        except ValueError:
            continue
        if 0 < v < 10_000:
            out.append(round(v, 3))
    return sorted(set(out))


def at_heights(config: dict) -> list[tuple[float, str]]:
    from slicer import schema
    return [(z, schema.pause(config)) for z in parse(config.get(KEY, ""))]


def facts(project, plate, _result) -> list[str]:
    return [f"Pause at {z:g} mm" for z in parse(project.plate_config(plate).get(KEY, ""))]


def pockets(project, plate) -> list[tuple[str, float, float, float, float]]:
    """(object, width, depth in y, depth, height of the roof), the lowest first; equal ones are given once."""
    from slicer import engine
    out = []
    for item in plate.items:
        if item.kind != "part":
            continue
        rows = {(round(z, 2), round(x1 - x0, 1), round(y1 - y0, 1), round(deep, 1)) for z, deep, _a, _x, _y, x0, y0, x1, y1 in engine.pockets(project.geometry(item))}
        out += [(item.name, w, d, deep, z) for z, w, d, deep in rows]
    return sorted(out, key=lambda r: (r[4], r[0], -r[1]))


def window(win) -> None:
    from PySide6.QtWidgets import QCheckBox

    from ui import dialogs
    from ui.widgets import label
    ws = win.ws

    def run() -> None:
        found = pockets(ws.project, ws.plate)
        dlg = dialogs.Dialog(win, "Pockets that will be closed", "clock", width=520)
        known = parse(ws.project.plate_config(ws.plate)[KEY])
        if not found:
            dlg.body.addWidget(label("No pocket closed by a flat roof on this plate. A pause at any height is in the special modes.", "Muted", wrap=True))
            dlg.add_button("close", "Close", "filled")
            dlg.exec()
            return
        boxes = []
        for name, w, d, deep, z in found:
            b = QCheckBox(f"{name}: {w:g} × {d:g} mm, {deep:g} mm deep, closed at {z:g} mm")
            b.setChecked(z in known or not known)
            boxes.append((z, b))
            dlg.body.addWidget(b)
        dlg.body.addWidget(label("What you put in must stay under the edge of the pocket: the nozzle passes just above it. A magnet must be glued or it jumps to the nozzle.", "Muted", wrap=True))
        dlg.boxes = boxes
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("ok", "Pause there", "filled")
        dlg.exec()
        if dlg.result_key != "ok":
            return
        listed = {z for z, _b in boxes}
        chosen = sorted({z for z, b in boxes if b.isChecked()} | {z for z in known if z not in listed})
        ws.set_value("plate", KEY, " ".join(f"{z:g}" for z in chosen))
        win.snackbar.show_message(f"{len(chosen)} pause(s) on this plate")
    win.prepare_page.add_tool("Pause for an insert…", run, TIP, group="plate")
    win.pause_for_inserts = run
