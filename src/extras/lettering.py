"""Text on the top of a part, engraved or in relief, and one part per name for a personalised series."""

from __future__ import annotations

from dataclasses import dataclass

from extras import _relief

TITLE = "Text and personalised series"
TIP = "Engraves a text on the top of a part, or puts it in relief, in any font of the computer. Give a list of names: each one gets its own plate, ready to print in a row. Menu More."
ASKED = "Text tool: standard in PrusaSlicer and Bambu Studio. One text per part: does not exist in either"
ORDER = 14
GROUP = "create"

FRENCH = """
Text and personalised series => Texte et série personnalisée
Engraves a text on the top of a part, or puts it in relief, in any font of the computer. Give a list of names: each one gets its own plate, ready to print in a row. Menu More. => Grave un texte sur le dessus d'une pièce, ou le met en relief, avec n'importe quelle police de l'ordinateur. Donnez une liste de noms : chacun a son plateau, prêt à imprimer à la suite. Menu Plus.
Text on the part… => Texte sur la pièce…
Text on the part => Texte sur la pièce
Your text => Votre texte
One part per line => Une pièce par ligne
Each line gets its own copy of this plate, in the order of the list. => Chaque ligne a sa propre copie de ce plateau, dans l'ordre de la liste.
Engraved => Gravé
In relief => En relief
Font => Police
Bold => Gras
Height of the capitals => Hauteur des majuscules
Depth => Profondeur
Widest text => Largeur maximale
0 = free. A longer text is made smaller. => 0 = libre. Un texte plus long est réduit.
Shift along X => Décalage en X
Shift along Y => Décalage en Y
Angle => Angle
Filament of the text => Filament du texte
From the middle of the top face. => Depuis le milieu de la face du dessus.
Put the text => Mettre le texte
Add a part first => Ajoutez d'abord une pièce
Type a text => Tapez un texte
Enter numbers => Entrez des nombres
This font has nothing to draw for “{0}” => Cette police n'a rien à dessiner pour « {0} »
The top of this part is not flat: turn it, or lay it on another face => Le dessus de cette pièce n'est pas plat : tournez-la, ou posez-la sur une autre face
This part is painted: put the text first, then paint. Or choose an engraved text. => Cette pièce est peinte : mettez d'abord le texte, puis peignez. Ou choisissez un texte gravé.
{0} plate(s) with a text => {0} plateau(x) avec un texte
The text goes past the edge of the part: “{0}” => Le texte dépasse du bord de la pièce : « {0} »
There is nothing under it: it falls in a hole, or beside the top face. Move it, or lay the part on another face. => Il n'y a rien dessous : il tombe dans un trou, ou à côté de la face du dessus. Décalez-le, ou posez la pièce sur une autre face.
Lines thinner than the nozzle do not print: prefer bold letters, 5 mm high at least with a 0.4 mm nozzle. => Les traits plus fins que la buse ne s'impriment pas : préférez des lettres grasses, d'au moins 5 mm avec une buse de 0,4 mm.
"""


@dataclass
class Style:
    font: str = ""
    bold: bool = True
    size: float = 8.0           # height of a capital, mm
    depth: float = 0.8
    relief: bool = False
    widest: float = 0.0         # mm, 0 = free
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0
    slot: int = 0


def outlines(text: str, style: Style) -> list:
    """Closed contours in mm, centred, Y upwards; the outside ones turn left."""
    import numpy as np
    from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath
    font = QFont(style.font) if style.font else QFont()
    font.setPixelSize(200)
    font.setBold(style.bold)
    path = QPainterPath()
    path.addText(0, 0, font, text)
    out = []
    for poly in path.toSubpathPolygons():
        p = np.array([(q.x(), -q.y()) for q in poly], float)
        if len(p) > 1 and np.allclose(p[0], p[-1]):
            p = p[:-1]
        if len(p) > 2:
            out.append(p)
    if not out:
        return []
    out = [p * style.size / max(1.0, QFontMetricsF(font).capHeight()) for p in out]
    every = np.concatenate(out)
    low, high = every.min(0), every.max(0)
    shrink = min(1.0, style.widest / (high[0] - low[0])) if style.widest > 0 and high[0] > low[0] else 1.0
    out = [(p - (low + high) / 2) * shrink for p in out]
    area = sum(float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()) for p in out)
    return [p[::-1] for p in out] if area < 0 else out


def put(project, plate, item, text: str, style: Style) -> bool:
    """Adds the text to ``item``; True when it stays inside the part. Raises ValueError, in words for the user."""
    from slicer.project import euler
    if _relief.top_of(project, item) is None:
        raise ValueError("The top of this part is not flat: turn it, or lay it on another face")
    contours = outlines(text, style)
    if not contours:
        raise ValueError(f"This font has nothing to draw for “{text}”")
    turn = euler(0, 0, style.angle)[:2, :2]
    return _relief.put(project, plate, item, text, [p @ turn.T for p in contours], style.depth, style.relief, style.x, style.y, style.slot)


def copy_of(plate):
    """The same plate, with its own identity."""
    import copy
    import uuid
    out = copy.deepcopy(plate)
    out.id, out.gcode, out.sliced_key = uuid.uuid4().hex[:12], None, None
    for i in out.items:
        i.id = uuid.uuid4().hex[:12]
    return out


def window(win):
    from dataclasses import asdict

    import extras
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QFontComboBox, QGridLayout, QLineEdit, QPlainTextEdit
    from ui import dialogs
    from ui.widgets import Combo, Segmented, SwitchRow, label
    ws = win.ws

    def open_() -> None:
        chosen = [i for i in ws.selected_items() if i.kind == "part"] or [i for i in ws.plate.items if i.kind == "part"]
        if not chosen:
            win.snackbar.show_message("Add a part first")
            return
        item = chosen[0]
        try:
            old = Style(**extras.load("lettering"))
        except TypeError:
            old = Style()
        dlg = dialogs.Dialog(win, "Text on the part", "edit", width=520)
        text = QPlainTextEdit()
        text.setPlaceholderText("Your text")
        text.setAccessibleName("Your text")
        text.setFixedHeight(96)
        dlg.body.addWidget(text)
        each = SwitchRow("One part per line", "Each line gets its own copy of this plate, in the order of the list.", False)
        dlg.body.addWidget(each)
        mode = Segmented([("engraved", "Engraved"), ("relief", "In relief")], "relief" if old.relief else "engraved")
        dlg.body.addWidget(mode)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        grid.addWidget(label("Font", "Strong"), 0, 0)
        font = QFontComboBox()
        font.setAccessibleName("Font")
        if old.font:
            font.setCurrentFont(QFont(old.font))
        grid.addWidget(font, 0, 1, 1, 2)
        fields = {}
        for r, (key, title, unit, tip) in enumerate((("size", "Height of the capitals", "mm", ""), ("depth", "Depth", "mm", ""), ("widest", "Widest text", "mm", "0 = free. A longer text is made smaller."),
                                                     ("x", "Shift along X", "mm", "From the middle of the top face."), ("y", "Shift along Y", "mm", "From the middle of the top face."),
                                                     ("angle", "Angle", "°", "")), 1):
            name = label(title, "Strong")
            f = QLineEdit(f"{getattr(old, key):g}")
            f.setFixedWidth(90)
            f.setAlignment(Qt.AlignmentFlag.AlignRight)
            f.setAccessibleName(title)
            for w in (name, f):
                w.setToolTip(tip)
            grid.addWidget(name, r, 0)
            grid.addWidget(f, r, 1)
            grid.addWidget(label(unit, "CardSubtitle"), r, 2)
            fields[key] = f
        dlg.body.addLayout(grid)
        bold = SwitchRow("Bold", "", old.bold)
        dlg.body.addWidget(bold)
        slot = Combo()
        slot.setProperty("raw", True)
        slot.setAccessibleName("Filament of the text")
        for k, f in enumerate(ws.project.filaments):
            slot.addItem(f"{k + 1} · {f['config']['filament_type']}", k)
        slot.setCurrentIndex(min(old.slot, slot.count() - 1))
        title = label("Filament of the text", "Strong")
        for w in (title, slot):
            w.setVisible(slot.count() > 1)
            dlg.body.addWidget(w)
        dlg.body.addWidget(label("Lines thinner than the nozzle do not print: prefer bold letters, 5 mm high at least with a 0.4 mm nozzle.", "Muted", wrap=True))
        error = label("", "Strong", wrap=True)
        dlg.body.addWidget(error)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("put", "Put the text", "filled")
        dlg.text, dlg.each, dlg.mode, dlg.fields, dlg.error = text, each, mode, fields, error
        limits = {"size": (1, 500), "depth": (0.05, 100), "widest": (0, 5000), "x": (-5000, 5000), "y": (-5000, 5000), "angle": (-360, 360)}
        while True:
            dlg.exec()
            if dlg.result_key != "put":
                return
            dlg.result_key = None
            names = [t.strip() for t in text.toPlainText().splitlines() if t.strip()]
            if not names:
                error.setText("Type a text")
                continue
            try:
                values = {k: min(max(float(f.text().replace(",", ".")), limits[k][0]), limits[k][1]) for k, f in fields.items()}
            except ValueError:
                error.setText("Enter numbers")
                continue
            style = Style(font.currentFont().family(), bold.isChecked(), relief=mode.value() == "relief", slot=slot.currentData() or 0, **values)
            if not each.isChecked():
                names = [" ".join(names)]
            source, plates, past = copy_of(ws.plate), [], None
            rank = ws.plate.items.index(item)
            try:
                for k, name in enumerate(names):
                    plate = copy_of(source)
                    if not put(ws.project, plate, plate.items[rank], name, style):
                        past = past or name
                    if len(names) > 1:
                        plate.name = f"{source.name} - {name}"[:60]
                    plates.append(plate)
            except ValueError as exc:
                error.setText(str(exc))
                continue
            break
        try:
            extras.save("lettering", {**asdict(style), "x": 0.0, "y": 0.0})
        except OSError:
            pass                        # only the choices offered next time
        here = ws.plate
        here.items, here.name = plates[0].items, plates[0].name
        ws.selection = set()
        if len(plates) > 1:
            place = ws.project.plates.index(here) + 1
            for p in plates[1:]:
                base, p.name = p.name, ""
                p.name = ws._free_name(base)
                ws.project.plates.insert(place, p)
                place += 1
        ws.commit()
        ws.plate_changed.emit()
        ws.selection_changed.emit()
        win.snackbar.show_message(f"The text goes past the edge of the part: “{past}”" if past else f"{len(plates)} plate(s) with a text")
    win.prepare_page.add_tool("Text on the part…", open_, TIP, group="part")
    win.letter = open_
