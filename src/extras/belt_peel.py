"""Thinnest part that comes off a belt: measured with flat pads, kept in the printer, checked for every part of a series.

A part comes off when it is too stiff to follow the roller. Bending a strip of thickness t to the radius of the roller
takes an energy in t³ for each square millimetre of belt: below some thickness, that depends on the belt, the roller and
the material, it stays stuck and goes round. A part that is not flat is compared by its bending stiffness, given as the
thickness of the flat pad that bends the same."""

from __future__ import annotations

import math
import re

TITLE = "Thinnest part for the belt"
TIP = "On a belt, a part that is too thin and too flexible goes round the roller instead of coming off. Prints flat pads thicker and thicker, keeps in the printer the thinnest one that came off, then checks every part. Menu More."
ASKED = "Own need"
ORDER = 2
GROUP = "series"
PLUGIN = True

SETTINGS = (
    ("printer", "Ejection", "Belt", [
        ("belt_axis", "The belt moves along", "y", {"choices": (("y", "Y"), ("x", "X"))}),
        ("belt_min_thickness", "Thinnest part that comes off", "", {"tip": "In mm, one value for each material, for example PLA 1.2 PETG 1.6. A single number is for all of them. Measured with the test pads: menu More of the plate. Empty = not checked."})]),
    ("process", "Special", "Special modes", [("belt_pads", "Test pads for the belt", False, {"hidden": True})]))

FRENCH = """
Thinnest part for the belt => Épaisseur mini pour le tapis
On a belt, a part that is too thin and too flexible goes round the roller instead of coming off. Prints flat pads thicker and thicker, keeps in the printer the thinnest one that came off, then checks every part. Menu More. => Sur un tapis, une pièce trop fine et trop souple s'enroule avec le tapis au lieu de se décoller. Imprime des pavés plats de plus en plus épais, garde dans l'imprimante le plus fin qui s'est décollé, puis vérifie chaque pièce. Menu Plus.
The belt moves along => Le tapis avance selon
Thinnest part that comes off => Épaisseur mini qui se décolle
In mm, one value for each material, for example PLA 1.2 PETG 1.6. A single number is for all of them. Measured with the test pads: menu More of the plate. Empty = not checked. => En mm, une valeur par matière, par exemple PLA 1.2 PETG 1.6. Un nombre seul vaut pour toutes. Se mesure avec les pavés de test : menu Plus du plateau. Vide = pas de contrôle.
Test pads for the belt => Pavés de test pour le tapis
Test pads for the belt… => Pavés de test pour le tapis…
Prints flat pads, all as long along the belt, thicker and thicker. Eject them as in a real series, then open this window again on their plate. => Imprime des pavés plats, tous aussi longs dans le sens du tapis, de plus en plus épais. Éjectez-les comme dans une vraie série, puis rouvrez cette fenêtre sur leur plateau.
Stay next to the printer: the thinnest pads may go round the roller. Be ready to stop the belt. => Restez à côté de l'imprimante : les pavés les plus fins peuvent s'enrouler autour du rouleau. Soyez prêt à arrêter le tapis.
Thinnest pad => Pavé le plus fin
Step => Pas
Number of thicknesses => Nombre d'épaisseurs
Pads of each => Pavés de chaque
Length along the belt => Longueur dans le sens du tapis
Width => Largeur
Make the plate => Faire le plateau
Pads for the belt, {0} => Pavés pour le tapis, {0}
Pad of {0} mm => Pavé de {0} mm
Nothing entered yet. => Rien de saisi pour l'instant.
How many came off by themselves, at the usual release temperature? => Combien se sont décollés tout seuls, à la température de décollement habituelle ?
{0} mm => {0} mm
of {0} => sur {0}
Add one step as a margin => Ajouter un pas de marge
A few pads do not prove a whole series: the margin covers a dirtier belt or a warmer room. => Quelques pavés ne prouvent pas toute une série : la marge couvre un tapis plus sale ou une pièce plus chaude.
Even the thickest pad did not always come off: lower the release temperature, clean or change the surface of the belt, then test thicker pads. => Même le pavé le plus épais ne s'est pas toujours décollé : baissez la température de décollement, nettoyez ou changez la surface du tapis, puis testez des pavés plus épais.
The thinnest pad came off every time: the limit is below, thinner pads would find it. => Le pavé le plus fin s'est décollé à chaque fois : la limite est en dessous, des pavés plus fins la trouveraient.
{0}: {1} mm at least => {0} : {1} mm au moins
Keep in the printer => Garder dans l'imprimante
{0} is as flexible as a pad of {1} mm over {2} mm of the belt: {3} mm are needed to come off, it may go round the roller => {0} est souple comme un pavé de {1} mm sur {2} mm de tapis : il faut {3} mm pour se décoller, la pièce peut s'enrouler autour du rouleau
Thinnest part for the belt not measured with {0}: print the test pads => Épaisseur mini pour le tapis non mesurée en {0} : imprimez les pavés de test
These pads do not fit on the bed: fewer thicknesses, or shorter pads => Ces pavés n'entrent pas sur le plateau : moins d'épaisseurs, ou des pavés plus courts
Saved in the printer: save its profile to keep it => Enregistré dans l'imprimante : enregistrez son profil pour le garder
This printer ejects its parts: find out which ones are too thin to come off => Cette imprimante éjecte ses pièces : trouvez lesquelles sont trop fines pour se décoller
"""


def suits(seen: dict) -> str | None:
    return "This printer ejects its parts: find out which ones are too thin to come off" if seen["series"] and seen["config"]["eject_enable"] else None


CELL = 1.0                  # squares of the map, mm
STRIP = 20.0                # what bends together across the belt: the width of the test pads
RUN = 10.0                  # a shorter flexible end cannot follow the roller


def table(text: str) -> dict[str, float]:
    """"PLA 1.2 PETG=1,6" -> {"PLA": 1.2, "PETG": 1.6}; a lone number is for every material, under ""."""
    out, name = {}, ""
    for word in re.split(r"[\s;=:]+", str(text).strip()):
        w = word.strip(",")
        if re.fullmatch(r"\d+([.,]\d+)?", w):
            v = float(w.replace(",", "."))
            if 0 < v <= 100:
                out[name] = v
            name = ""
        elif w:
            name = w.upper()
    return out


def write(values: dict[str, float]) -> str:
    return " ".join(f"{k} {v:g}".strip() for k, v in sorted(values.items()))


def needed(config: dict, material: str) -> float | None:
    values = table(config.get("belt_min_thickness", ""))
    return values.get(material.upper(), values.get(""))


def pad_like(heights, shell: float = 0.0, density: float = 1.0):
    """(ny, nx) heights, belt along the lines' order (axis 0) -> for each square, thickness of the pad that bends as easily
    as the strip around it. ``shell``: solid thickness, the core between holds in proportion of its density."""
    import numpy as np
    t = np.asarray(heights, float)
    on = t > 0
    n = max(1, round(STRIP / CELL))
    core = np.clip(t - shell, 0, None) if 0 < density < 1 and shell > 0 else np.zeros_like(t)

    def window(v):
        """Sum over the strip around each square."""
        s = np.cumsum(np.pad(v, ((0, 0), (n // 2 + 1, n - n // 2 - 1))), 1)
        s = np.pad(s, ((0, 0), (0, n)), mode="edge")
        return s[:, n:n + t.shape[1]] - s[:, :t.shape[1]]
    # Second moment of the strip about its own middle, the core counted for its density.
    low, high = (t - core) / 2, (t + core) / 2
    lost = 1 - density
    a = window(t - lost * core)
    s = window(t ** 2 / 2 - lost * (high ** 2 - low ** 2) / 2)
    q = window(t ** 3 / 3 - lost * (high ** 3 - low ** 3) / 3)
    w = window(on.astype(float))
    inertia = q - np.divide(s * s, a, out=np.zeros_like(a), where=a > 0)
    return np.where(on, np.cbrt(12 * np.clip(inertia, 0, None) / np.maximum(w, 1)), 0)


def weak(heights, need: float, shell: float = 0.0, density: float = 1.0) -> tuple[float, float] | None:
    """(thickness of the equivalent pad, length along the belt) of the longest flexible zone, None when there is none."""
    import numpy as np
    like = pad_like(heights, shell, density)
    soft = (like > 0) & (like < need - 1e-3)
    ny, nx = like.shape
    # Between two stiff places on its left and on its right, a thin zone is held flat.
    stiff = (like >= need - 1e-3).astype(int)
    left, right = np.cumsum(stiff, 1) > 0, np.cumsum(stiff[:, ::-1], 1)[:, ::-1] > 0
    soft &= ~(left & right)
    wide = soft.sum(1) * CELL >= min(5.0, 0.5 * max(1, (like > 0).sum(1).max()) * CELL)
    best, at = None, 0
    while at < ny:
        end = at
        while end < ny and wide[end]:
            end += 1
        if (end - at) * CELL >= RUN and (best is None or end - at > best[1] - best[0]):
            best = (at, end)
        at = max(end, at + 1)
    if best is None:
        return None
    zone = like[best[0]:best[1]][soft[best[0]:best[1]]]
    return float(np.median(zone)), (best[1] - best[0]) * CELL


_maps: dict = {}


def _heights(project, item, axis: str):
    """Map of an object with the belt along the first axis, kept until its shape changes."""
    import numpy as np

    from slicer import engine
    key = (item.mesh, np.round(item.matrix(), 6).tobytes(), axis)
    if key not in _maps:
        if len(_maps) > 60:
            _maps.pop(next(iter(_maps)))
        h = engine.columns(project.geometry(item), CELL)
        _maps[key] = h if axis == "y" else h.T
    return _maps[key]


def eject_risks(project, plate) -> list[str]:
    """Said before a series: what may stay on the belt, and what was never measured."""
    printer = project.config["printer"]
    if not printer["eject_enable"] or plate.external or project.plate_config(plate).get("belt_pads"):
        return []
    out, known = [], table(printer.get("belt_min_thickness", ""))
    for item in plate.items:
        if item.kind != "part":
            continue
        c = project.item_config(plate, item)
        need = needed(printer, c["filament_type"])
        if need is None:
            if known or "EJECT_PART" in str(project.transition.get("gcode") or ""):
                out.append(f"Thinnest part for the belt not measured with {c['filament_type']}: print the test pads")
            continue
        h = c["layer_height"]
        shell = max(c["top_layers"] * h, c["top_thickness"]) + max(c["bottom_layers"] * h, c["bottom_thickness"])
        found = weak(_heights(project, item, printer["belt_axis"]), need, shell, min(1.0, max(0.01, c["infill_density"] / 100)))
        if found:
            out.append(f"{item.name} is as flexible as a pad of {found[0]:.1f} mm over {found[1]:.0f} mm of the belt: {need:g} mm are needed to come off, it may go round the roller")
    return out


def problems(project, plate) -> list[str]:
    """Said before slicing, with a question: only what a measure shows."""
    return [t for t in eject_risks(project, plate) if "not measured" not in t]


# ------------------------------------------------------------------ test pads
def thicknesses(config: dict, first: float, step: float, count: int) -> list[float]:
    """Whole numbers of layers, all different."""
    h0, h = config["first_layer_height"], config["layer_height"]
    out = []
    for k in range(count):
        v = round(h0 + max(0, round((first + k * step - h0) / h)) * h, 3)
        if v not in out:
            out.append(v)
    return out


def pad(text: str, length: float, width: float, thick: float, layer: float, axis: str):
    """Flat pad with its thickness written in one more layer at an end."""
    import numpy as np

    from slicer import bench, solids
    boxes, w = bench._strokes(text, 1.0)
    out = [solids.box(width, length, thick)]
    for a, b, c, d in boxes:                                    # x along the writing, y upwards
        out.append(solids.box(c - a, d - b, layer + 0.05, (width / 2 - w / 2 + a, 2 + b, thick - 0.05)))
    tri = np.concatenate(out)
    if axis == "x":                                             # a quarter turn
        tri = np.stack([length - tri[:, :, 1], tri[:, :, 0], tri[:, :, 2]], -1).astype(np.float32)
    return tri


def plate_of_pads(project, values: list[float], copies: int, length: float, width: float, title: str, say=str):
    from slicer.project import Item, Plate
    printer = project.config["printer"]
    solid = {"infill_density": 100.0, "brim_width": 0.0, "skirt_loops": 0, "support_enable": False, "adaptive_layers": False, "belt_pads": True}
    plate = Plate(title, overrides=solid, count=1)
    c = {**project.config["process"], **solid}
    bx, by = printer["bed_x"], printer["bed_y"]
    w, d = (width, length) if printer["belt_axis"] == "y" else (length, width)
    gap, total = 5.0, len(values) * copies
    cols = max(1, int((bx - 10 + gap) // (w + gap)))
    rows = math.ceil(total / cols)
    if rows * (d + gap) - gap > by - 10:
        raise ValueError("These pads do not fit on the bed: fewer thicknesses, or shorter pads")
    cols = min(cols, max(copies, math.ceil(total / max(1, int((by - 10 + gap) // (d + gap))))))
    rows = math.ceil(total / cols)
    k = 0
    for v in values:
        spots = []
        for _ in range(copies):
            i, j = k % cols, k // cols
            spots.append([round(bx / 2 + (i - (cols - 1) / 2) * (w + gap), 2), round(by / 2 + (j - (rows - 1) / 2) * (d + gap), 2)])
            k += 1
        plate.items.append(Item(say(f"Pad of {v:g} mm"), project.add_mesh(pad(f"{v:g}", length, width, v, c["layer_height"], printer["belt_axis"])), spots))
    return plate


def limit(values: list[float], came: list[int], copies: list[int]) -> tuple[int | None, str]:
    """(rank of the thinnest thickness from which everything came off, what to say)."""
    good = None
    for k in range(len(values) - 1, -1, -1):
        if came[k] < copies[k]:
            break
        good = k
    if good is None:
        return None, "Even the thickest pad did not always come off: lower the release temperature, clean or change the surface of the belt, then test thicker pads."
    return good, "The thinnest pad came off every time: the limit is below, thinner pads would find it." if good == 0 else ""


def window(win) -> None:
    from PySide6.QtWidgets import QCheckBox, QGridLayout

    from ui import dialogs
    from ui.i18n import tr
    from ui.widgets import NumberBox, label
    ws = win.ws

    def number(value, lo, hi, step, decimals, unit, name):
        f = NumberBox()
        f.setRange(lo, hi)
        f.setDecimals(decimals)
        f.setSingleStep(step)
        f.setSuffix(f" {unit}" if unit else "")
        f.setValue(value)
        f.setAccessibleName(name)
        return f

    def make() -> None:
        c = ws.project.plate_config(ws.plate)
        h = c["layer_height"]
        dlg = dialogs.Dialog(win, "Test pads for the belt", "bench", width=520)
        dlg.body.addWidget(label("Prints flat pads, all as long along the belt, thicker and thicker. Eject them as in a real series, then open this window again on their plate.", "Muted", wrap=True))
        grid, f = QGridLayout(), {}
        for r, (key, text, *spec) in enumerate((("first", "Thinnest pad", round(2 * h, 2), 0.1, 50, h, 2, "mm"), ("step", "Step", round(2 * h, 2), 0.05, 20, h, 2, "mm"), ("count", "Number of thicknesses", 6, 2, 12, 1, 0, ""),
                                                ("copies", "Pads of each", 3, 1, 10, 1, 0, ""), ("length", "Length along the belt", 60, 15, 1000, 5, 0, "mm"), ("width", "Width", 20, 15, 500, 5, 0, "mm"))):
            f[key] = number(*spec, text)
            grid.addWidget(label(text), r, 0)
            grid.addWidget(f[key], r, 1)
        dlg.body.addLayout(grid)
        said = label("", "Strong", wrap=True)
        dlg.body.addWidget(said)
        dlg.body.addWidget(label("Stay next to the printer: the thinnest pads may go round the roller. Be ready to stop the belt.", "Muted", wrap=True))
        dlg.add_button("cancel", "Cancel", "outlined")
        ok = dlg.add_button("ok", "Make the plate", "filled")
        dlg.plate = None

        def look(*_a) -> None:
            values = thicknesses(c, f["first"].value(), f["step"].value(), round(f["count"].value()))
            try:
                dlg.plate = plate_of_pads(ws.project, values, round(f["copies"].value()), f["length"].value(), f["width"].value(), tr(f"Pads for the belt, {c['filament_type']}"), tr)
                said.setText(" · ".join(f"{v:g}" for v in values) + " mm")
            except ValueError as exc:
                dlg.plate = None
                said.setText(str(exc))
            ok.setEnabled(dlg.plate is not None)
        for w in f.values():
            w.valueChanged.connect(look)
        look()
        dlg.fields = f
        dlg.exec()
        if dlg.result_key == "ok" and dlg.plate is not None:
            ws.add_plates([dlg.plate])

    def results(plate) -> None:
        rows = sorted((float(ws.project.size(i)[2]) - ws.project.plate_config(plate)["layer_height"], len(i.copies)) for i in plate.items if i.kind == "part")
        values, copies = [round(v, 2) for v, _n in rows], [n for _v, n in rows]
        material = ws.project.plate_config(plate)["filament_type"]
        dlg = dialogs.Dialog(win, "Test pads for the belt", "bench", width=520)
        dlg.body.addWidget(label("How many came off by themselves, at the usual release temperature?", "Strong", wrap=True))
        grid, fields = QGridLayout(), []
        for r, (v, n) in enumerate(zip(values, copies)):
            w = number(0, 0, n, 1, 0, "", f"{v:g} mm")
            fields.append(w)
            grid.addWidget(label(f"{v:g} mm"), r, 0)
            grid.addWidget(w, r, 1)
            grid.addWidget(label(f"of {n}", "Muted"), r, 2)
        dlg.body.addLayout(grid)
        margin = QCheckBox("Add one step as a margin")
        margin.setChecked(True)
        dlg.body.addWidget(margin)
        dlg.body.addWidget(label("A few pads do not prove a whole series: the margin covers a dirtier belt or a warmer room.", "Muted", wrap=True))
        said, more = label("", "Strong", wrap=True), label("", "Muted", wrap=True)
        dlg.body.addWidget(said)
        dlg.body.addWidget(more)
        dlg.add_button("cancel", "Cancel", "outlined")
        ok = dlg.add_button("ok", "Keep in the printer", "filled")
        dlg.found = None

        def look(*_a) -> None:
            came = [round(w.value()) for w in fields]
            good, text = limit(values, came, copies) if any(came) else (None, "Nothing entered yet.")
            dlg.found = None if good is None else values[good]
            if good is not None and margin.isChecked():
                dlg.found = values[good + 1] if good + 1 < len(values) else round(2 * values[good] - values[good - 1], 2) if good else values[good]
            said.setText("" if dlg.found is None else f"{material}: {dlg.found:g} mm at least")
            more.setText(text)
            ok.setEnabled(dlg.found is not None)
        for w in fields:
            w.valueChanged.connect(look)
        margin.toggled.connect(look)
        look()
        dlg.fields, dlg.margin, dlg.more = fields, margin, more
        dlg.exec()
        if dlg.result_key == "ok" and dlg.found is not None:
            known = table(ws.project.config["printer"]["belt_min_thickness"])
            ws.set_value("series", "belt_min_thickness", write({**known, material.upper(): dlg.found}))
            win.snackbar.show_message("Saved in the printer: save its profile to keep it")

    def run() -> None:
        if ws.project.plate_config(ws.plate).get("belt_pads"):
            results(ws.plate)
        else:
            make()
    win.prepare_page.add_tool("Test pads for the belt…", run, TIP, group="plate")
    win.belt_pads = run
