"""Fewer triangles for the same shape."""

from __future__ import annotations

TITLE = "Mesh simplification"
TIP = "Removes the triangles that change nothing at the scale of a print: scans and very fine STL files slice faster and make lighter projects. Select an object, then menu More."
ASKED = "Standard in PrusaSlicer, OrcaSlicer and Bambu Studio"
ORDER = 9
GROUP = "create"
PLUGIN = True

FRENCH = """
Mesh simplification => Simplification du maillage
Removes the triangles that change nothing at the scale of a print: scans and very fine STL files slice faster and make lighter projects. Select an object, then menu More. => Enlève les triangles qui ne changent rien à l'échelle d'une impression : les scans et les STL très fins se tranchent plus vite et font des projets plus légers. Sélectionnez un objet, puis menu Plus.
Simplify the mesh… => Simplifier le maillage…
Simplify {0} => Simplifier {0}
Largest difference with the model => Plus grand écart avec le modèle
{0} triangles, {1} now => {0} triangles, {1} maintenant
Computing… => Calcul en cours…
The paint of the object is not kept => La peinture de l'objet n'est pas conservée
The positions of a printer are rarely better than 0.01 mm: below that, nothing is lost. => Une imprimante se positionne rarement mieux qu'à 0,01 mm : en dessous, rien n'est perdu.
Simplify => Simplifier
"""


def simplify(project, item, tolerance: float):
    """(triangles, bodies) of an object; ``tolerance`` in mm on the printed part."""
    import numpy as np

    from slicer import engine
    tri = project.meshes[item.mesh]
    scale = max(float(np.linalg.norm(item.matrix(), axis=0).max()), 1e-9)
    out, bodies, at = [], [], 0
    for name, count, slot in item.bodies or [[item.name, len(tri), item.slot]]:       # each body on its own: they stay closed
        one = engine.simplify(tri[at:at + count], tolerance / scale)
        one = one if 4 <= len(one) < count else tri[at:at + count]
        out.append(one)
        bodies.append([name, len(one), slot])
        at += count
    return np.concatenate(out), bodies if item.bodies else []


def window(win) -> None:
    import threading

    from PySide6.QtCore import QTimer

    from ui import dialogs
    from ui.widgets import NumberBox, label
    ws = win.ws

    def run() -> None:
        items = [i for i in ws.selected_items() if i.kind == "part"]
        if len(items) != 1:
            win.snackbar.show_message("Select one object first")
            return
        item, before = items[0], len(ws.project.meshes[items[0].mesh])
        dlg = dialogs.Dialog(win, f"Simplify {item.name}", "layers", width=440)
        dlg.body.addWidget(label("Largest difference with the model", "Strong"))
        field = NumberBox()
        field.setRange(0.001, 5)
        field.setDecimals(3)
        field.setSingleStep(0.01)
        field.setSuffix(" mm")
        field.setValue(0.01)
        field.setAccessibleName("Largest difference with the model")
        dlg.body.addWidget(field)
        dlg.body.addWidget(label("The positions of a printer are rarely better than 0.01 mm: below that, nothing is lost.", "Muted", wrap=True))
        said = label("", "Strong")
        dlg.body.addWidget(said)
        if item.faces or item.colors or item.paint:
            dlg.body.addWidget(label("The paint of the object is not kept", "Muted", wrap=True))
        dlg.add_button("cancel", "Cancel", "outlined")
        ok = dlg.add_button("simplify", "Simplify", "filled")
        state = {"wanted": None, "running": None, "done": {}}

        def work(tolerance: float) -> None:
            state["done"][tolerance] = simplify(ws.project, item, tolerance)

        def look() -> None:
            t = state["wanted"]
            if t in state["done"]:
                ok.setEnabled(len(state["done"][t][0]) < before)
                said.setText(f"{before} triangles, {len(state['done'][t][0])} now")
                return
            ok.setEnabled(False)
            said.setText("Computing…")
            if state["running"] is None or not state["running"].is_alive():
                state["running"] = threading.Thread(target=work, args=(t,), daemon=True)
                state["running"].start()
            timer.start()

        def ask() -> None:
            state["wanted"] = round(field.value(), 4)
            timer.start()
        timer = QTimer(dlg)
        timer.setSingleShot(True)
        timer.setInterval(100)
        timer.timeout.connect(look)
        field.valueChanged.connect(ask)
        ask()
        look()
        dlg.look, dlg.field = look, field
        dlg.exec()
        timer.stop()
        found = state["done"].get(state["wanted"])
        if dlg.result_key == "simplify" and found is not None:
            tri, bodies = found
            item.mesh, item.bodies = ws.project.add_mesh(tri), bodies
            item.faces, item.colors, item.paint = b"", [], []
            ws.commit()
            ws.selection_changed.emit()
    win.prepare_page.add_tool("Simplify the mesh…", run, TIP, group="part")
    win.simplify_mesh = run
