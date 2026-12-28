"""A logo on the top of a part, from an SVG or a picture, engraved or in relief."""

from __future__ import annotations

from dataclasses import dataclass

from extras import _relief

TITLE = "Logo on a part"
TIP = "Engraves the logo of a customer on the top of a part, or puts it in relief, from an SVG, PNG or JPEG file. With several filaments, the logo has its own color. Menu More."
ASKED = "OrcaSlicer #2487, Bambu Studio #2667, Cura #3108: SVG only. Pictures: does not exist in these slicers without their online tools"
ORDER = 14
GROUP = "create"

FRENCH = """
Logo on a part => Logo sur une pièce
Engraves the logo of a customer on the top of a part, or puts it in relief, from an SVG, PNG or JPEG file. With several filaments, the logo has its own color. Menu More. => Grave le logo d'un client sur le dessus d'une pièce, ou le met en relief, à partir d'un fichier SVG, PNG ou JPEG. Avec plusieurs filaments, le logo a sa propre couleur. Menu Plus.
Logo on the part… => Logo sur la pièce…
Logo on the part => Logo sur la pièce
Choose the file… => Choisir le fichier…
Choose a file first => Choisissez d'abord un fichier
SVG, PNG or JPEG. Black on white, or on nothing, gives the best result. => SVG, PNG ou JPEG. Du noir sur blanc, ou sur fond transparent, donne le meilleur résultat.
Dark parts => Parties sombres
Light parts => Parties claires
Everything drawn => Tout ce qui est dessiné
What is kept of the picture => Ce qui est gardé de l'image
Engraved => Gravé
In relief => En relief
Width of the logo => Largeur du logo
Depth => Profondeur
Shift along X => Décalage en X
Shift along Y => Décalage en Y
Angle => Angle
From the middle of the top face. => Depuis le milieu de la face du dessus.
Filament of the logo => Filament du logo
Put the logo => Mettre le logo
Add a part first => Ajoutez d'abord une pièce
Enter numbers => Entrez des nombres
This file cannot be read as a picture => Ce fichier ne se lit pas comme une image
There is nothing to draw in this file: choose the light parts, or everything drawn => Il n'y a rien à dessiner dans ce fichier : choisissez les parties claires, ou tout ce qui est dessiné
{0} % of the drawing is thinner than the nozzle and may not print: make it wider => {0} % du dessin est plus fin que la buse et risque de ne pas s'imprimer : agrandissez-le
The logo goes past the edge of the part => Le logo dépasse du bord de la pièce
The top of this part is not flat: turn it, or lay it on another face => Le dessus de cette pièce n'est pas plat : tournez-la, ou posez-la sur une autre face
This part is painted: put the text first, then paint. Or choose an engraved text. => Cette pièce est peinte : mettez d'abord le texte, puis peignez. Ou choisissez un texte gravé.
Logo and pictures (*.svg *.png *.jpg *.jpeg *.bmp *.webp) => Logo et images (*.svg *.png *.jpg *.jpeg *.bmp *.webp)
"""

SIDE = 1500                 # pixels of the longest side: 0.04 mm on a logo of 60 mm


@dataclass
class Style:
    width: float = 30.0
    depth: float = 0.8
    relief: bool = False
    keep: str = "dark"      # dark, light, all
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0
    slot: int = 0


def pixels(path):
    """(darkness, opacity) of a file, 0 to 1, first line at the top."""
    import numpy as np
    from PySide6.QtCore import QRectF, QSize, Qt
    from PySide6.QtGui import QImage, QImageReader, QPainter
    if str(path).lower().endswith(".svg"):
        from PySide6.QtSvg import QSvgRenderer
        svg = QSvgRenderer(str(path))
        size = svg.viewBoxF().size() if svg.isValid() else QRectF().size()
        if size.isEmpty():
            size = QRectF(0, 0, svg.defaultSize().width(), svg.defaultSize().height()).size()
        if not svg.isValid() or size.isEmpty():
            raise ValueError("This file cannot be read as a picture")
        k = SIDE / max(size.width(), size.height())
        image = QImage(max(1, round(size.width() * k)), max(1, round(size.height() * k)), QImage.Format.Format_RGBA8888)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        svg.render(painter, QRectF(image.rect()))
        painter.end()
    else:
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > SIDE:
            reader.setScaledSize(size.scaled(QSize(SIDE, SIDE), Qt.AspectRatioMode.KeepAspectRatio))
        image = reader.read().convertToFormat(QImage.Format.Format_RGBA8888)
        if image.isNull():
            raise ValueError("This file cannot be read as a picture")
        if max(image.width(), image.height()) < SIDE // 2:         # a small picture: its steps are smoothed
            image = image.scaled(SIDE // 2, SIDE // 2, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    a = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(image.height(), -1)[:, :image.width() * 4].reshape(image.height(), image.width(), 4) / 255.0
    return 1 - a[..., :3] @ (0.299, 0.587, 0.114), a[..., 3]


def ink(path, keep: str = "dark"):
    """What is drawn, 0 to 1."""
    dark, opaque = pixels(path)
    if keep == "light":
        return (1 - dark) * opaque
    got = opaque if keep == "all" else dark * opaque
    if keep == "dark" and got.max() < 0.5 and opaque.min() < 0.5 < opaque.max():       # a white logo on nothing
        got = opaque
    return got


def trace(f, level: float = 0.5) -> list:
    """Closed lines around what is above ``level``, in pixels, Y downwards, the inside on the same side everywhere."""
    import numpy as np
    f = np.pad(np.asarray(f, float), 1) - level
    f[f == 0] = 1e-9
    h, w = f.shape
    a, b, c, d = f[:-1, :-1], f[:-1, 1:], f[1:, 1:], f[1:, :-1]             # corners of each cell, clockwise from the top left
    case = (a > 0) * 1 + (b > 0) * 2 + (c > 0) * 4 + (d > 0) * 8
    ys, xs = np.nonzero((case > 0) & (case < 15))
    k = case[ys, xs]
    middle = (a + b + c + d)[ys, xs] > 0
    # Edges of a cell: top 0, right 1, bottom 2, left 3. Numbered over the whole picture.
    ids = np.stack([ys * w + xs, h * w + ys * w + xs + 1, (ys + 1) * w + xs, h * w + ys * w + xs], 1)
    after = {}
    lines = {1: ((3, 0),), 2: ((0, 1),), 3: ((3, 1),), 4: ((1, 2),), 6: ((0, 2),), 7: ((3, 2),), 8: ((2, 3),), 9: ((2, 0),), 11: ((2, 1),), 12: ((1, 3),), 13: ((1, 0),), 14: ((0, 3),)}
    for n in range(1, 15):
        for joined in (False, True):
            at = (k == n) & (middle == joined) if n in (5, 10) else (k == n) if not joined else np.zeros(len(k), bool)
            if not at.any():
                continue
            pairs = lines.get(n) or ((((3, 2), (1, 0)) if joined else ((3, 0), (1, 2))) if n == 5 else (((0, 3), (2, 1)) if joined else ((0, 1), (2, 3))))
            for p, q in pairs:
                after.update(zip(ids[at, p].tolist(), ids[at, q].tolist()))

    def place(e):
        e = np.asarray(e)
        side = e >= h * w
        e = np.where(side, e - h * w, e)
        y, x = e // w, e % w
        y1, x1 = np.where(side, y + 1, y), np.where(side, x, x + 1)
        p, q = f[y, x], f[y1, x1]
        t = p / (p - q)
        return np.stack([x + t * (x1 - x), y + t * (y1 - y)], 1) - 1
    out = []
    while after:
        start, e = after.popitem()
        ring = [start]
        while e != start:
            ring.append(e)
            e = after.pop(e)
        if len(ring) > 3:
            out.append(place(ring))
    return out


def simpler(p, tolerance: float):
    """The same closed line with fewer points, none of them moved."""
    import numpy as np
    far = int(np.argmax(((p - p[0]) ** 2).sum(1)))
    keep = np.zeros(len(p) + 1, bool)
    keep[[0, far, len(p)]] = True
    q = np.vstack([p, p[:1]])
    todo = [(0, far), (far, len(p))]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        d = q[j] - q[i]
        n = float(np.hypot(*d))
        m = q[i + 1:j] - q[i]
        off = abs(m[:, 0] * d[1] - m[:, 1] * d[0]) / n if n > 1e-12 else np.hypot(m[:, 0], m[:, 1])
        k = int(np.argmax(off))
        if off[k] > tolerance:
            k += i + 1
            keep[k] = True
            todo += [(i, k), (k, j)]
    return p[keep[:-1]]


def contours(path, style: Style) -> list:
    """The drawing in mm, centred, Y upwards, the outside lines turning left."""
    import numpy as np
    f = ink(path, style.keep)
    found = trace(f)
    if not found:
        raise ValueError("There is nothing to draw in this file: choose the light parts, or everything drawn")
    every = np.concatenate(found)
    low, high = every.min(0), every.max(0)
    k = style.width / max(1e-9, high[0] - low[0])

    def area(p):
        return float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()) / 2
    out = [(p - (low + high) / 2) * (k, -k) for p in (simpler(p, max(0.4, 0.012 / k)) for p in found)]
    out = [p for p in out if len(p) > 2 and abs(area(p)) > 0.02]            # specks
    if not out:
        raise ValueError("There is nothing to draw in this file: choose the light parts, or everything drawn")
    return [p[::-1] for p in out] if sum(map(area, out)) < 0 else out


def thin(path, style: Style, nozzle: float) -> float:
    """Share of the drawing narrower than the nozzle."""
    import numpy as np
    on = ink(path, style.keep) > 0.5
    xs = np.nonzero(on.any(0))[0]
    if not len(xs):
        return 0.0
    n = int(round(nozzle * (xs[-1] - xs[0] + 1) / style.width))             # nozzle in pixels
    if n < 2:
        return 0.0

    def full(a):                    # squares of n pixels that are all inside
        s = np.pad(np.cumsum(np.cumsum(np.pad(a, n).astype(np.int64), 0), 1), ((1, 0), (1, 0)))
        return s[n:, n:] - s[:-n, n:] - s[n:, :-n] + s[:-n, :-n]
    core = full(on) == n * n
    back = full(core)[n + 1:, n + 1:][:on.shape[0], :on.shape[1]] > 0           # the same squares, drawn again
    return float(1 - (back & on).sum() / on.sum())


def put(project, plate, item, path, style: Style) -> bool:
    from pathlib import Path

    from slicer.project import euler
    turn = euler(0, 0, style.angle)[:2, :2]
    return _relief.put(project, plate, item, Path(path).stem[:40], [p @ turn.T for p in contours(path, style)], style.depth, style.relief, style.x, style.y, style.slot)


def window(win):
    from dataclasses import asdict
    from pathlib import Path

    import extras
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPixmap
    from PySide6.QtWidgets import QFileDialog, QGridLayout, QLineEdit
    from ui import dialogs
    from ui.widgets import Button, Combo, Segmented, label
    ws = win.ws

    def open_() -> None:
        import numpy as np
        chosen = [i for i in ws.selected_items() if i.kind == "part"] or [i for i in ws.plate.items if i.kind == "part"]
        if not chosen:
            win.snackbar.show_message("Add a part first")
            return
        item = chosen[0]
        try:
            old = Style(**extras.load("logo"))
        except TypeError:
            old = Style()
        dlg = dialogs.Dialog(win, "Logo on the part", "edit", width=520)
        dlg.path = None
        pick = Button("Choose the file…", "folder", "outlined")
        pick.setAutoDefault(False)
        dlg.body.addWidget(pick)
        dlg.body.addWidget(label("SVG, PNG or JPEG. Black on white, or on nothing, gives the best result.", "Muted", wrap=True))
        view = label("")
        view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        view.hide()
        dlg.body.addWidget(view)
        dlg.body.addWidget(label("What is kept of the picture", "Strong"))
        keep = Segmented([("dark", "Dark parts"), ("light", "Light parts"), ("all", "Everything drawn")], old.keep)
        dlg.body.addWidget(keep)
        mode = Segmented([("engraved", "Engraved"), ("relief", "In relief")], "relief" if old.relief else "engraved")
        dlg.body.addWidget(mode)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        fields = {}
        for r, (key, title, unit, tip) in enumerate((("width", "Width of the logo", "mm", ""), ("depth", "Depth", "mm", ""), ("x", "Shift along X", "mm", "From the middle of the top face."),
                                                     ("y", "Shift along Y", "mm", "From the middle of the top face."), ("angle", "Angle", "°", ""))):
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
        slot = Combo()
        slot.setProperty("raw", True)
        slot.setAccessibleName("Filament of the logo")
        for k, f in enumerate(ws.project.filaments):
            slot.addItem(f"{k + 1} · {f['config']['filament_type']}", k)
        slot.setCurrentIndex(min(old.slot, slot.count() - 1))
        title = label("Filament of the logo", "Strong")
        for w in (title, slot):
            w.setVisible(slot.count() > 1)
            dlg.body.addWidget(w)
        error = label("", "Strong", wrap=True)
        dlg.body.addWidget(error)
        limits = {"width": (1, 5000), "depth": (0.05, 100), "x": (-5000, 5000), "y": (-5000, 5000), "angle": (-360, 360)}

        def style() -> Style:
            try:
                values = {k: min(max(float(f.text().replace(",", ".")), limits[k][0]), limits[k][1]) for k, f in fields.items()}
            except ValueError:
                raise ValueError("Enter numbers") from None
            return Style(relief=mode.value() == "relief", keep=keep.value(), slot=slot.currentData() or 0, **values)

        def show(*_a) -> None:
            if dlg.path is None:
                return
            error.setText("")
            try:
                now = style()
                f = ink(dlg.path, now.keep)
                lost = thin(dlg.path, now, ws.project.config["printer"]["nozzle_diameter"])
            except ValueError as exc:
                error.setText(str(exc))
                return
            g = np.ascontiguousarray((255 - 215 * (f > 0.5)).astype(np.uint8))
            image = QImage(g.data, g.shape[1], g.shape[0], g.shape[1], QImage.Format.Format_Grayscale8).copy()
            view.setPixmap(QPixmap.fromImage(image.scaled(300, 150, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
            view.show()
            if lost > 0.05:
                error.setText(f"{100 * lost:.0f} % of the drawing is thinner than the nozzle and may not print: make it wider")

        def choose() -> None:
            name, _ = QFileDialog.getOpenFileName(dlg, "Logo on the part", "", "Logo and pictures (*.svg *.png *.jpg *.jpeg *.bmp *.webp)")
            if name:
                dlg.path = Path(name)
                show()
        pick.clicked.connect(choose)
        for b in keep._buttons.values():
            b.clicked.connect(show)
        fields["width"].editingFinished.connect(show)
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("put", "Put the logo", "filled")
        dlg.show_, dlg.keep, dlg.mode, dlg.fields, dlg.error, dlg.view = show, keep, mode, fields, error, view
        while True:
            dlg.exec()
            if dlg.result_key != "put":
                return
            dlg.result_key = None
            try:
                if dlg.path is None:
                    raise ValueError("Choose a file first")
                now = style()
                inside = put(ws.project, ws.plate, item, dlg.path, now)
                break
            except ValueError as exc:
                error.setText(str(exc))
        try:
            extras.save("logo", {**asdict(now), "x": 0.0, "y": 0.0})
        except OSError:
            pass                        # only the choices offered next time
        ws.selection = set()
        ws.commit()
        ws.plate_changed.emit()
        ws.selection_changed.emit()
        if not inside:
            win.snackbar.show_message("The logo goes past the edge of the part")
    win.prepare_page.add_tool("Logo on the part…", open_, TIP, group="part")
    win.put_logo = open_
