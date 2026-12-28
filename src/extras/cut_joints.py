"""Cuts an object along any plane, with joints to put the halves back together: plugs, dowels, clips, dovetail, holes."""

from __future__ import annotations

import math

TITLE = "Cut with joints"
TIP = "Cuts an object along an inclined plane and adds plugs, dowels, clips, holes or a dovetail to put it back together. Select an object, then menu More."
ASKED = "Connectors of the cut tool: standard in PrusaSlicer, OrcaSlicer and Bambu Studio"
ORDER = 7
GROUP = "create"

KINDS = (("none", "None"), ("plug", "Plugs"), ("dowel", "Dowels"), ("snap", "Clips"), ("holes", "Holes only"), ("dovetail", "Dovetail"))
SHAPES = (("round", "Round"), ("square", "Square"), ("hexagon", "Hexagon"))
FRENCH = """
Cut with joints => Découpe avec assemblage
Cuts an object along an inclined plane and adds plugs, dowels, clips, holes or a dovetail to put it back together. Select an object, then menu More. => Coupe un objet selon un plan incliné et ajoute des tenons, des goujons, des clips, des trous ou une queue d'aronde pour le remonter. Sélectionnez un objet, puis menu Plus.
Cut with joints… => Couper avec assemblage…
Cut {0} => Couper {0}
Height at the middle => Hauteur au milieu
Tilt of the plane => Inclinaison du plan
Towards => Vers
Joint => Assemblage
Plugs => Tenons
Dowels => Goujons
Clips => Clips
Holes only => Trous seuls
Dovetail => Queue d'aronde
Shape => Forme
Round => Rond
Square => Carré
Hexagon => Hexagone
Depth in each half => Profondeur dans chaque moitié
Clearance on each side => Jeu de chaque côté
Place them => Les placer
Click in the section to add a joint, on a joint to remove it. => Cliquez dans la section pour ajouter un assemblage, sur un assemblage pour l'enlever.
Joints that do not fit are in red: a wall of 0.8 mm must stay around each hole. => Ceux qui ne tiennent pas sont en rouge : il doit rester 0,8 mm de matière autour de chaque trou.
The plane does not cross the object => Le plan ne traverse pas l'objet
The dovetail does not cross the section => La queue d'aronde ne traverse pas la section
{0} joints => {0} assemblages
Bulge of the clip: {0} mm => Bourrelet du clip : {0} mm
Clip too short to bend: make it longer or thinner => Clip trop court pour fléchir : allongez-le ou affinez-le
The clearance depends on your printer: print a small test first. The dowels are laid flat, where they are the strongest. => Le jeu dépend de votre imprimante : imprimez d'abord un petit essai. Les goujons sont couchés, sens où ils sont les plus solides.
Section of the cut => Section de la coupe
dowel => goujon
"""


# ------------------------------------------------------------------ window
def window(win) -> None:
    import copy

    import numpy as np
    from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
    from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

    from slicer import engine
    from slicer.joints import START, bulge, cut, fits, frame, places, rod
    from slicer.project import Item
    from ui import dialogs, theme
    from ui.i18n import tr
    from ui.viewport import PlateView
    from ui.widgets import Button, Combo, NumberBox, label
    ws = win.ws

    class Section(QWidget):
        """What the plane cuts, with the joints."""
        clicked = Signal(float, float)

        def __init__(self):
            super().__init__()
            self.setFixedSize(300, 220)
            self.setAccessibleName("Section of the cut")
            self.contours, self.points, self.good, self.size, self.k, self.mid = [], [], [], 6.0, 1.0, np.zeros(2)
            self.strip = False

        def put(self, contours):
            self.contours = contours
            if contours:
                p = np.concatenate(contours)
                lo, hi = p.min(0), p.max(0)
                self.mid = (lo + hi) / 2
                self.k = min((self.width() - 24) / max(hi[0] - lo[0], 1e-6), (self.height() - 24) / max(hi[1] - lo[1], 1e-6))
            self.update()

        def to(self, q) -> QPointF:
            return QPointF(self.width() / 2 + (q[0] - self.mid[0]) * self.k, self.height() / 2 - (q[1] - self.mid[1]) * self.k)

        def mousePressEvent(self, event):  # noqa: N802
            x, y = event.position().x(), event.position().y()
            self.clicked.emit(float((x - self.width() / 2) / self.k + self.mid[0]), float((self.height() / 2 - y) / self.k + self.mid[1]))

        def paintEvent(self, _event):  # noqa: N802
            t, p = theme.tokens(), QPainter(self)
            try:
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setPen(QPen(QColor(t.outline), 1))
                p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
                path = QPainterPath()
                for c in self.contours:
                    path.moveTo(self.to(c[0]))
                    for q in c[1:]:
                        path.lineTo(self.to(q))
                    path.closeSubpath()
                p.setBrush(QColor(t.outline_variant))
                p.drawPath(path)
                for q, good in zip(self.points, self.good):
                    p.setBrush(QColor(t.fg if good else "#C62828"))
                    p.setPen(Qt.PenStyle.NoPen)
                    if self.strip:
                        p.drawRect(QRectF(self.to(q).x() - self.size * self.k / 2, 8, self.size * self.k, self.height() - 16))
                    else:
                        p.drawEllipse(self.to(q), max(4, self.size / 2 * self.k), max(4, self.size / 2 * self.k))
            finally:
                p.end()

    class Cut(dialogs.Dialog):
        def __init__(self, item):
            super().__init__(win, f"Cut {item.name}", "layers", width=860)
            self.item, self.tri = item, np.asarray(ws.project.geometry(item), float)
            self.top, self.points, self.auto, self.result = float(self.tri[:, :, 2].max()), [], True, None
            self.view, self.seen = PlateView(), False
            self.view.setMinimumSize(440, 420)
            size = self.tri.reshape(-1, 3).max(0) - self.tri.reshape(-1, 3).min(0)
            self.bed = max(60.0, float(max(size[:2])) * 2.2)
            self.view.set_bed(self.bed, self.bed, self.top * 2)
            self.section = Section()
            self.section.clicked.connect(self.toggle)
            row, side, grid = QHBoxLayout(), QVBoxLayout(), QGridLayout()
            row.setSpacing(16)
            row.addWidget(self.view, 1)
            row.addLayout(side)
            self.body.addLayout(row)
            self.fields = {}

            def number(key, text, value, lo, hi, unit, step=1.0, decimals=2):
                f = NumberBox()
                f.setRange(lo, hi)
                f.setDecimals(decimals)
                f.setSingleStep(step)
                f.setSuffix(f" {unit}")
                f.setValue(value)
                f.setAccessibleName(text)
                f.valueChanged.connect(self.later)
                self.fields[key] = f
                add(text, f)

            def add(text, w):
                n = grid.rowCount()
                grid.addWidget(label(text), n, 0)
                grid.addWidget(w, n, 1)

            def choice(key, text, choices):
                c = Combo()
                for value, name in choices:
                    c.addItem(name, value)
                c.setAccessibleName(text)
                self.fields[key] = c
                add(text, c)
                return c
            number("height", "Height at the middle", round(self.top / 2, 2), -1000, 5000, "mm")
            number("tilt", "Tilt of the plane", 0, 0, 90, "°", 5, 1)
            number("turn", "Towards", 0, -360, 360, "°", 15, 1)
            choice("kind", "Joint", KINDS).currentIndexChanged.connect(self.kind_changed)
            choice("shape", "Shape", SHAPES).currentIndexChanged.connect(self.later)
            number("size", "Size", 6, 1, 200, "mm")
            number("depth", "Depth in each half", 5, 1, 200, "mm")
            number("gap", "Clearance on each side", 0.2, 0, 2, "mm", 0.05)
            side.addLayout(grid)
            side.addWidget(self.section)
            line = QHBoxLayout()
            self.said = label("", "Muted", wrap=True)
            place = Button("Place them", None, "outlined")
            place.setAutoDefault(False)
            place.clicked.connect(self.place)
            line.addWidget(self.said, 1)
            line.addWidget(place)
            side.addLayout(line)
            side.addStretch(1)
            self.body.addWidget(label("Click in the section to add a joint, on a joint to remove it.", "Muted", wrap=True))
            self.body.addWidget(label("The clearance depends on your printer: print a small test first. The dowels are laid flat, where they are the strongest.", "Muted", wrap=True))
            self.add_button("cancel", "Cancel", "outlined")
            self.ok = self.add_button("cut", "Cut", "filled")
            self.timer = QTimer(self)
            self.timer.setSingleShot(True)
            self.timer.setInterval(120)
            self.timer.timeout.connect(self.compute)
            self.compute()

        def get(self, key):
            f = self.fields[key]
            return f.currentData() if isinstance(f, Combo) else f.value()

        def later(self, *_):
            self.timer.start()

        def kind_changed(self, *_):
            size, depth = START[self.get("kind")]
            for key, v in (("size", size), ("depth", depth)):
                self.fields[key].blockSignals(True)
                self.fields[key].setValue(v)
                self.fields[key].blockSignals(False)
            self.auto = True
            self.later()

        def place(self):
            self.auto = True
            self.compute()

        def toggle(self, x, y):
            if self.get("kind") == "none":
                return
            self.auto = False
            near = [p for p in self.points if math.hypot(p[0] - x, p[1] - y) < max(self.get("size") / 2, 6 / self.section.k)]
            if self.get("kind") == "dovetail":
                self.points = [(x, y)]
            elif near:
                self.points.remove(near[0])
            else:
                self.points.append((round(x, 2), round(y, 2)))
            self.compute()

        def options(self) -> dict:
            return {k: self.get(k) for k in ("kind", "shape", "size", "depth", "gap")}

        def compute(self):
            """The real cut, drawn with its halves apart."""
            self.timer.stop()
            o = self.options()
            self.m = frame(self.get("tilt"), self.get("turn"))
            self.up = float(self.m[2, 2] * self.get("height"))
            tri = (self.tri @ self.m.T - [0, 0, self.up]).astype(np.float32)
            contours = engine.section(tri, 0.0)
            fields = self.fields
            fields["shape"].setEnabled(o["kind"] in ("plug", "dowel", "holes"))
            for k in ("size", "depth", "gap"):
                fields[k].setEnabled(o["kind"] != "none")
            if self.auto:
                self.points = places(tri, contours, **o) if o["kind"] != "none" else []
            points = self.points if o["kind"] != "none" else []
            good = fits(tri, points, **o) if contours else []
            error = "" if contours else "The plane does not cross the object"
            if o["kind"] == "snap" and bulge(o["size"], o["depth"]) < 0.2:
                error = "Clip too short to bend: make it longer or thinner"
            elif not all(good):
                error = "Joints that do not fit are in red: a wall of 0.8 mm must stay around each hole."
            self.pieces = None
            if contours:
                try:
                    self.pieces = self.halves(tri, [p for p, g in zip(points, good) if g], o)
                except ValueError as e:
                    error = str(e)
            self.section.strip, self.section.size = o["kind"] == "dovetail", o["size"]
            self.section.points, self.section.good = points, good
            self.section.put(contours)
            self.said.setText(error or (f"Bulge of the clip: {bulge(o['size'], o['depth']):.2f} mm" if o["kind"] == "snap" else f"{len(points)} joints" if len(points) > 1 else ""))
            self.ok.setEnabled(self.pieces is not None and not error)
            self.draw()

        def halves(self, tri, points, o):
            """[(name, slot, lower, upper)] of every body, in the frame of the cut."""
            out, at = [], 0
            for name, count, slot in self.item.bodies or [[self.item.name, len(tri), self.item.slot]]:
                one = tri[at:at + count]
                at += count
                mine = points
                if self.item.bodies and points and o["kind"] != "dovetail":          # a joint belongs to the body that holds it
                    mine = [p for p, k in zip(points, fits(one, points, **o)) if k]
                out.append((name, slot, *(cut(one, mine, **o) if mine or o["kind"] != "dovetail" else engine.cut(one, 0.0))))
            return out

        def draw(self):
            shown, c = [], self.bed / 2
            if self.pieces is None:
                shown.append(("whole", 0, self.tri.astype(np.float32), c, c, 0.0, "part"))
            else:
                away = np.array([0, 0, 0.25 * self.top + 4])
                for k in (0, 1):
                    q = np.concatenate([p[2 + k] for p in self.pieces])
                    shown.append((str(k), 0, ((q + [0, 0, self.up] + (away if k else 0)) @ self.m).astype(np.float32), c, c, 0.0, "part"))
            self.view.set_objects(shown, {("1", 0)})
            if self.view._fitted is not None or not self.seen:          # until the user turns or moves the view
                self.view.fit(*self.view.extents())
                self.seen = True

    def run() -> None:
        items = [i for i in ws.selected_items() if i.kind == "part"]
        if len(items) != 1:
            win.snackbar.show_message("Select one object first")
            return
        dlg = Cut(items[0])
        dlg.exec()
        if dlg.result_key != "cut" or dlg.pieces is None:
            return
        item, o, made = items[0], dlg.options(), []
        for k, name in enumerate(("lower", "upper")):
            left = [(n, s, both[k]) for n, s, *both in dlg.pieces if len(both[k]) >= 4]
            if left:
                tri = np.concatenate([t for _n, _s, t in left])
                if k == 0:                           # as it was; the other one lies on its cut
                    tri = (tri @ dlg.m).astype(np.float32)
                made.append(Item(f"{item.name} {tr(name)}", ws.project.add_mesh(tri), copies=copy.deepcopy(item.copies), overrides=dict(item.overrides),
                                 slot=left[0][1], bodies=[[n, len(t), s] for n, s, t in left] if len(left) > 1 else []))
        if o["kind"] == "dowel" and dlg.points:
            made.append(Item(f"{item.name} {tr('dowel')}", ws.project.add_mesh(rod(o["shape"], o["size"], o["depth"])), copies=[[0.0, 0.0] for _ in range(len(dlg.points) * len(item.copies))],
                             overrides=dict(item.overrides), slot=item.slot))
        ws.replace_by(item, made)
    win.prepare_page.add_tool("Cut with joints…", run, TIP, group="part")
    win.cut_with_joints = run
    win.cut_dialog = Cut
