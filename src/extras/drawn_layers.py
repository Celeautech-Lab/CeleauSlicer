"""Layer height drawn by hand along the height of an object."""

from __future__ import annotations

TITLE = "Layer height drawn by hand"
TIP = "Draw how thick the layers are at each height of an object: thin where it is seen, thick elsewhere. It can start from the slopes of the part. Select an object, then menu More."
ASKED = "Variable layer height: standard in PrusaSlicer, OrcaSlicer and Bambu Studio"
ORDER = 8
GROUP = "quality"

KEY = "layer_profile"
SETTINGS = (("process", "Quality", "Layers", [
    (KEY, "Layer height drawn by hand", "", {"per_object": True, "hidden": True, "sent": True}),
]),)

FRENCH = """
Layer height drawn by hand => Hauteur de couche dessinée à la main
Draw how thick the layers are at each height of an object: thin where it is seen, thick elsewhere. It can start from the slopes of the part. Select an object, then menu More. => Dessinez l'épaisseur des couches à chaque hauteur d'un objet : fines là où ça se voit, épaisses ailleurs. On peut partir des pentes de la pièce. Sélectionnez un objet, puis menu Plus.
Draw the layer height… => Dessiner la hauteur de couche…
Layers of {0} => Couches de {0}
Drag in the drawing: to the left the layers get thinner, to the right thicker. The wheel changes how much of the height follows the pointer. => Glissez dans le dessin : vers la gauche les couches s'affinent, vers la droite elles s'épaississent. La molette change la part de hauteur qui suit le pointeur.
{0} layers, from {1} to {2} mm => {0} couches, de {1} à {2} mm
Follow the slopes => Suivre les pentes
Smooth => Lisser
Same everywhere => Partout pareil
With several filaments, all the objects of a plate share the same layers. => Avec plusieurs filaments, tous les objets d'un plateau ont les mêmes couches.
"""


def parse(text: str) -> list[tuple[float, float]]:
    try:
        out = [tuple(float(v) for v in p.split(":")) for p in text.split(";") if p]
        return sorted(p for p in out if len(p) == 2 and p[0] >= 0 and 0.03 <= p[1] <= 15)
    except ValueError:
        return []


def text_of(z, h) -> str:
    """The points that matter, less than 2 µm away from the drawing."""
    keep, todo = {0, len(z) - 1}, [(0, len(z) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        off = [abs(h[k] - (h[a] + (h[b] - h[a]) * (z[k] - z[a]) / (z[b] - z[a]))) for k in range(a + 1, b)]
        worst = max(range(len(off)), key=off.__getitem__)
        if off[worst] > 0.002:
            keep.add(a + 1 + worst)
            todo += [(a, a + 1 + worst), (a + 1 + worst, b)]
    return ";".join(f"{z[k]:.3f}:{h[k]:.4f}" for k in sorted(keep))


def layers(z, h, first: float) -> list[float]:
    """Heights of the layers that the engine will make (its first one keeps its own setting)."""
    import numpy as np
    out, at, top = [first], first, float(z[-1])
    while len(out) < 100_000:
        q = float(np.interp(at, z, h))
        q = float(np.interp(at + q / 2, z, h))
        if at + q / 2 >= top:
            break
        out.append(q)
        at += q
    return out


def from_slopes(tri, z, low: float, high: float, step: float):
    """Height that keeps the stairs of every slope under ``step``."""
    import numpy as np
    t = np.asarray(tri, float)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    size = np.linalg.norm(n, axis=1)
    t, n = t[size > 1e-9], n[size > 1e-9] / size[size > 1e-9, None]
    s = np.abs(n[:, 2])
    k = (s > 0.05) & (s < 0.9999)
    want, d = np.full(len(z), high), z[1] - z[0]
    a, b = (np.clip(np.round(f(t[k][:, :, 2], 1) / d), 0, len(z) - 1).astype(int) for f in (np.min, np.max))
    for i, j, q in zip(a, b, np.clip(step / s[k], low, high)):
        want[i:j + 1] = np.minimum(want[i:j + 1], q)
    return want


def smooth(h, width: int):
    import numpy as np
    width = max(3, width | 1)
    w = np.hanning(width + 2)[1:-1]
    return np.convolve(np.pad(h, width // 2, mode="edge"), w / w.sum(), mode="valid")


def window(win) -> None:
    import numpy as np
    from PySide6.QtCore import QPointF, QRectF, Qt, Signal
    from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
    from PySide6.QtWidgets import QHBoxLayout, QWidget

    from ui import dialogs, theme
    from ui.widgets import Button, label
    ws = win.ws

    class Strip(QWidget):
        """The outline of the object on the left, the thickness of its layers on the right, bottom at the bottom."""
        changed, over = Signal(), Signal()

        def __init__(self, tri, z, h, low, high):
            super().__init__()
            self.setFixedSize(430, 440)
            self.setMouseTracking(True)
            self.setAccessibleName("Layer height drawn by hand")
            self.z, self.h, self.low, self.high, self.reach, self.at = z, h, low, high, 0.12, None
            a, b = (tri[:, k, :].reshape(-1, 3) for k in ([0, 1, 2], [1, 2, 0]))
            up = a[:, 2] < b[:, 2]
            a, b, out = a[up], b[up], []
            for at in np.linspace(0.002, 0.998, 160) * float(z[-1]):
                k = (a[:, 2] <= at) & (b[:, 2] > at)
                x = a[k, 0] + (b[k, 0] - a[k, 0]) * (at - a[k, 2]) / (b[k, 2] - a[k, 2])
                out.append((x.min(), x.max()) if len(x) else (np.inf, -np.inf))
            self.shape_ = np.array(out).T

        def _y(self, z):
            return 26 + (self.height() - 38) * (1 - z / float(self.z[-1]))

        def _x(self, h):
            return 190 + (self.width() - 206) * (h - self.low) / (self.high - self.low)

        def paintEvent(self, _event):  # noqa: N802
            p = QPainter(self)
            try:
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                ink, soft, line = QColor(getattr(theme.tokens(), "fg")), QColor(getattr(theme.tokens(), "muted")), QColor(getattr(theme.tokens(), "outline"))
                p.setPen(QPen(line, 1))
                p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
                lo, hi = self.shape_
                ok = np.isfinite(lo) & np.isfinite(hi)
                if ok.any():
                    mid, half = (hi[ok].max() + lo[ok].min()) / 2, max(1e-6, (hi[ok].max() - lo[ok].min()) / 2)
                    k = min(78 / half, (self.height() - 38) / float(self.z[-1]))
                    ys = [self._y((i + 0.5) / len(lo) * float(self.z[-1])) for i in range(len(lo))]
                    p.setBrush(line)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawPolygon(QPolygonF([QPointF(95 + (lo[i] - mid) * k, ys[i]) for i in range(len(lo)) if ok[i]] + [QPointF(95 + (hi[i] - mid) * k, ys[i]) for i in range(len(lo) - 1, -1, -1) if ok[i]]))
                for h, side in ((self.low, 0), ((self.low + self.high) / 2, 30), (self.high, 60)):
                    p.setPen(QPen(line, 1))
                    p.drawLine(QPointF(self._x(h), 26), QPointF(self._x(h), self.height() - 12))
                    p.setPen(soft)
                    p.drawText(QRectF(self._x(h) - side, 6, 60, 16), (Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignRight)[side // 30], f"{h:.2f}")
                if self.at is not None:
                    r = self.reach * float(self.z[-1])
                    a, b = self._y(min(float(self.z[-1]), self.at + r)), self._y(max(0.0, self.at - r))
                    band = QColor(getattr(theme.tokens(), "fg"))
                    band.setAlpha(22)
                    p.fillRect(QRectF(8, a, self.width() - 16, b - a), band)
                p.setPen(QPen(ink, 2.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolyline(QPolygonF([QPointF(self._x(h), self._y(z)) for z, h in zip(self.z, self.h)]))
            finally:
                p.end()

        def _z(self, event) -> float:
            return min(max((1 - (event.position().y() - 26) / (self.height() - 38)), 0.0), 1.0) * float(self.z[-1])

        def mousePressEvent(self, event):  # noqa: N802
            self.pull(self._z(event), event.position().x())

        def mouseMoveEvent(self, event):  # noqa: N802
            self.at = self._z(event)
            if event.buttons() & Qt.MouseButton.LeftButton:
                self.pull(self.at, event.position().x())
            self.over.emit()
            self.update()

        def leaveEvent(self, _event):  # noqa: N802
            self.at = None
            self.over.emit()
            self.update()

        def wheelEvent(self, event):  # noqa: N802
            self.reach = min(0.6, max(0.02, self.reach * 1.15 ** (event.angleDelta().y() / 120)))
            self.update()
            event.accept()

        def pull(self, z: float, x: float) -> None:
            goal = min(max(self.low + (x - 190) / (self.width() - 206) * (self.high - self.low), self.low), self.high)
            w = np.clip(1 - (np.abs(self.z - z) / (self.reach * self.z[-1])) ** 2, 0, 1) ** 2
            self.h = self.h + w * (goal - self.h)
            self.changed.emit()
            self.update()

        def put(self, h) -> None:
            self.h = np.clip(h, self.low, self.high)
            self.changed.emit()
            self.update()

    def draw() -> None:
        items = [i for i in ws.selected_items() if i.kind == "part"]
        if len(items) != 1:
            win.snackbar.show_message("Select one object first")
            return
        item, c = items[0], ws.project.item_config(ws.plate, items[0])
        nozzle, top = c["nozzle_diameter"], float(ws.project.size(item)[2])
        low, high = round(0.15 * nozzle, 3), round(0.8 * nozzle, 3)
        z = np.linspace(0, top, 401)
        old = parse(c[KEY])
        h = np.interp(z, *zip(*old)) if old else np.full(len(z), min(max(c["layer_height"], low), high))
        dlg = dialogs.Dialog(win, f"Layers of {item.name}", "layers", width=480)
        dlg.body.addWidget(label("Drag in the drawing: to the left the layers get thinner, to the right thicker. The wheel changes how much of the height follows the pointer.", "Muted", wrap=True))
        if ws.project.extra:
            dlg.body.addWidget(label("With several filaments, all the objects of a plate share the same layers.", "Muted", wrap=True))
        tri = np.asarray(ws.project.geometry(item), float)
        strip = Strip(tri, z, np.clip(h, low, high), low, high)
        dlg.body.addWidget(strip, 0, Qt.AlignmentFlag.AlignHCenter)
        said, here = label("", "Strong"), label("", "Muted")
        row = QHBoxLayout()
        row.addWidget(said, 1)
        row.addWidget(here)
        dlg.body.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(8)
        for text, make in (("Follow the slopes", lambda: smooth(from_slopes(tri, z, low, high, 0.2 * nozzle), 15)), ("Smooth", lambda: smooth(strip.h, 31)), ("Same everywhere", lambda: np.full(len(z), c["layer_height"]))):
            b = Button(text, None, "outlined")
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, make=make: strip.put(make()))
            row.addWidget(b)
        row.addStretch(1)
        dlg.body.addLayout(row)

        def count() -> None:
            hs = layers(z, strip.h, c["first_layer_height"])
            said.setText(f"{len(hs)} layers, from {min(hs[1:] or hs):.2f} to {max(hs[1:] or hs):.2f} mm")
        strip.changed.connect(count)
        strip.over.connect(lambda: here.setText("" if strip.at is None else f"Z {strip.at:.1f} mm · {float(np.interp(strip.at, z, strip.h)):.2f} mm"))
        count()
        dlg.strip = strip
        dlg.add_button("cancel", "Cancel", "outlined")
        dlg.add_button("use", "Use", "filled")
        dlg.exec()
        if dlg.result_key != "use":
            return
        if np.ptp(strip.h) < 1e-4 and abs(strip.h[0] - c["layer_height"]) < 1e-4:
            ws.reset_value("object", KEY)
        else:
            ws.set_value("object", KEY, text_of(z, strip.h))
    win.prepare_page.add_tool("Draw the layer height…", draw, TIP, group="part")
    win.draw_layers = draw
