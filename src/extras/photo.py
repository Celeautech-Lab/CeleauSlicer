"""A photo turned into a part: lithophane, seen with a light behind it, or relief."""

from __future__ import annotations

from dataclasses import dataclass

TITLE = "Photo to part"
TIP = "Turns a photo into a lithophane, a thin plate that shows the picture with a light behind it, or into a relief. Menu More."
ASKED = "Bambu Studio #3736; Bambu Lab only does it online. Here nothing leaves the computer"
ORDER = 14
GROUP = "create"
PLUGIN = True

FRENCH = """
Photo to part => Photo en pièce
Turns a photo into a lithophane, a thin plate that shows the picture with a light behind it, or into a relief. Menu More. => Transforme une photo en lithophanie, une plaque fine qui montre l'image avec une lumière derrière, ou en relief. Menu Plus.
Photo to part… => Photo en pièce…
Choose the photo… => Choisir la photo…
Choose a photo first => Choisissez d'abord une photo
Photos (*.png *.jpg *.jpeg *.bmp *.webp) => Photos (*.png *.jpg *.jpeg *.bmp *.webp)
Lithophane => Lithophanie
Relief => Relief
Width => Largeur
Thinnest => Épaisseur minimale
Thickest => Épaisseur maximale
Frame around it => Cadre autour
Finest detail => Plus petit détail
Lithophane: the dark parts are thick, the plate stands on its edge, printed with full infill in a white filament. Relief: the bright parts are high, the plate lies flat. => Lithophanie : les parties sombres sont épaisses, la plaque est debout sur sa tranche, imprimée à 100 % de remplissage avec un filament blanc. Relief : les parties claires sont hautes, la plaque est à plat.
Add the part => Ajouter la pièce
Enter numbers => Entrez des nombres
This file cannot be read as a picture => Ce fichier ne se lit pas comme une image
The thickest must be more than the thinnest => L'épaisseur maximale doit dépasser la minimale
"""


@dataclass
class Style:
    lithophane: bool = True
    width: float = 100.0
    thin: float = 0.6
    thick: float = 3.0
    frame: float = 2.0
    detail: float = 0.3         # mm between two points


def brightness(path, columns: int):
    """Linear light, 0 to 1, first line at the top."""
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QImageReader
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)                       # photos of a phone say which way is up
    image = reader.read()
    if image.isNull():
        raise ValueError("This file cannot be read as a picture")
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    rows = max(2, round(columns * image.height() / image.width()))
    image = image.scaled(columns, rows, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(rows, -1)[:, :columns * 4].reshape(rows, columns, 4) / 255.0
    rgb = a[..., :3] * a[..., 3:] + 1 - a[..., 3:]                       # on white
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return linear @ (0.2126, 0.7152, 0.0722)


def thickness(light, style: Style):
    """Thickness of the plate at each point."""
    import numpy as np
    if style.lithophane:
        # Each more millimetre keeps the same share of the light: the thickness follows its logarithm.
        dark = np.log(np.clip(light, 0.02, 1)) / np.log(0.02)
    else:
        dark = np.clip(light, 0, 1) ** (1 / 2.2)
    t = style.thin + (style.thick - style.thin) * dark
    n = int(round(style.frame / style.detail))
    return np.pad(t, n, constant_values=style.thick) if n else t


def plate(t, detail: float):
    """Closed triangles of a plate lying on z = 0, ``t`` thick, first line at the back."""
    import numpy as np
    t = np.asarray(t, float)[::-1]
    h, w = t.shape
    x, y = np.meshgrid(np.arange(w) * detail, np.arange(h) * detail)
    top, low = np.dstack([x, y, t]), np.dstack([x, y, np.zeros_like(t)])

    def quads(a, b, c, d):
        return np.concatenate([np.stack([a, b, c], -2).reshape(-1, 3, 3), np.stack([a, c, d], -2).reshape(-1, 3, 3)])
    out = [quads(top[:-1, :-1], top[:-1, 1:], top[1:, 1:], top[1:, :-1]), quads(low[:-1, :-1], low[1:, :-1], low[1:, 1:], low[:-1, 1:])]
    for a, b in ((low[0], top[0]), (low[-1, ::-1], top[-1, ::-1]), (low[:, -1], top[:, -1]), (low[::-1, 0], top[::-1, 0])):
        out.append(quads(a[:-1], a[1:], b[1:], b[:-1]))
    return np.concatenate(out).astype(np.float32)


def make(path, style: Style):
    """Triangles of the part, as it is printed."""
    if style.thick <= style.thin:
        raise ValueError("The thickest must be more than the thinnest")
    inner = max(style.detail * 4, style.width - 2 * style.frame)
    tri = plate(thickness(brightness(path, int(round(inner / style.detail)) + 1), style), style.detail)
    return _standing(tri) if style.lithophane else tri


def _standing(tri):
    """Turned by a quarter around X: the bottom of the picture on the bed, its face to the front."""
    import numpy as np
    return np.ascontiguousarray(np.stack([tri[..., 0], -tri[..., 2], tri[..., 1]], -1), np.float32)


def window(win):
    from dataclasses import asdict
    from pathlib import Path

    import extras
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QFileDialog, QGridLayout, QLineEdit
    from slicer.project import Item
    from ui import dialogs
    from ui.widgets import Button, Segmented, label
    ws = win.ws

    def open_() -> None:
        try:
            old = Style(**extras.load("photo"))
        except TypeError:
            old = Style()
        dlg = dialogs.Dialog(win, "Photo to part", "edit", width=520)
        dlg.path = None
        pick = Button("Choose the photo…", "folder", "outlined")
        pick.setAutoDefault(False)
        dlg.body.addWidget(pick)
        view = label("")
        view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        view.hide()
        dlg.body.addWidget(view)
        mode = Segmented([("lithophane", "Lithophane"), ("relief", "Relief")], "lithophane" if old.lithophane else "relief")
        dlg.body.addWidget(mode)
        dlg.body.addWidget(label("Lithophane: the dark parts are thick, the plate stands on its edge, printed with full infill in a white filament. "
                                 "Relief: the bright parts are high, the plate lies flat.", "Muted", wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        fields, limits = {}, {"width": (5, 2000), "thin": (0.2, 50), "thick": (0.3, 100), "frame": (0, 100), "detail": (0.1, 5)}
        for r, (key, title) in enumerate((("width", "Width"), ("thin", "Thinnest"), ("thick", "Thickest"), ("frame", "Frame around it"), ("detail", "Finest detail"))):
            f = QLineEdit(f"{getattr(old, key):g}")
            f.setFixedWidth(90)
            f.setAlignment(Qt.AlignmentFlag.AlignRight)
            f.setAccessibleName(title)
            grid.addWidget(label(title, "Strong"), r, 0)
            grid.addWidget(f, r, 1)
            grid.addWidget(label("mm", "CardSubtitle"), r, 2)
            fields[key] = f
        dlg.body.addLayout(grid)
        error = label("", "Strong", wrap=True)
        dlg.body.addWidget(error)

        def choose() -> None:
            name, _ = QFileDialog.getOpenFileName(dlg, "Photo to part", "", "Photos (*.png *.jpg *.jpeg *.bmp *.webp)")
            if name:
                dlg.path = Path(name)
                image = QPixmap(name)
                view.setVisible(not image.isNull())
                if not image.isNull():
                    view.setPixmap(image.scaled(300, 170, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        pick.clicked.connect(choose)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("add", "Add the part", "filled")
        dlg.mode, dlg.fields, dlg.error = mode, fields, error
        while True:
            dlg.exec()
            if dlg.result_key != "add":
                return
            dlg.result_key = None
            try:
                if dlg.path is None:
                    raise ValueError("Choose a photo first")
                try:
                    values = {k: min(max(float(f.text().replace(",", ".")), limits[k][0]), limits[k][1]) for k, f in fields.items()}
                except ValueError:
                    raise ValueError("Enter numbers") from None
                style = Style(lithophane=mode.value() == "lithophane", **values)
                style.detail = max(style.detail, style.width / 1500)            # four million triangles are of no use
                tri = make(dlg.path, style)
                break
            except ValueError as exc:
                error.setText(str(exc))
        try:
            extras.save("photo", asdict(style))
        except OSError:
            pass                        # only the choices offered next time
        cfg = ws.project.config["printer"]
        item = Item(dlg.path.stem[:40], ws.project.add_mesh(tri), [[cfg["bed_x"] / 2, cfg["bed_y"] / 2]], overrides={"infill_density": 100.0} if style.lithophane else {})
        ws.plate.items.append(item)
        if len(ws.plate.items) > 1:
            ws.project.arrange(ws.plate)
        ws.selection = {(item.id, 0)}
        ws.commit()
        ws.plate_changed.emit()
        ws.selection_changed.emit()
    win.prepare_page.add_tool("Photo to part…", open_, TIP, group="part")
    win.photo_part = open_
