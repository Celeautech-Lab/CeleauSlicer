"""Prints only a small box of a part, with the settings of the part, before printing it whole."""

from __future__ import annotations

import json

TITLE = "Try only this zone"
TIP = "Cuts a box out of the part, a thread, a clip, an overhang, and puts it alone on a new plate with the same settings: a few minutes instead of a lost print. Select an object, then menu More."
ASKED = "Own idea"
ORDER = 4
GROUP = "create"
PLUGIN = True

FRENCH = """
Try only this zone => Essayer seulement cette zone
Cuts a box out of the part, a thread, a clip, an overhang, and puts it alone on a new plate with the same settings: a few minutes instead of a lost print. Select an object, then menu More. => Découpe un bloc de la pièce, un filetage, un clip, un surplomb, et le met seul sur un nouveau plateau avec les mêmes réglages : quelques minutes au lieu d'une impression perdue. Sélectionnez un objet, puis menu Plus.
Try only this zone… => Essayer seulement cette zone…
Try a zone of {0} => Essayer une zone de {0}
Draw the box on both views. => Dessinez le bloc sur les deux vues.
From above => De dessus
From the front => De face
{0} × {1} × {2} mm, {3} % of the part => {0} × {1} × {2} mm, {3} % de la pièce
Nothing of the part in this box => Rien de la pièce dans ce bloc
The new plate is not counted in the series. What the part leaned on below the box is not there any more. => Le nouveau plateau n'est pas compté dans la série. Ce sur quoi la pièce s'appuyait sous le bloc n'y est plus.
{0} trial => {0} essai
trial => essai
"""


def crop(tri, lo, hi):
    """What a box keeps of closed triangles."""
    import numpy as np

    from slicer import joints
    tri = np.asarray(tri, np.float32)
    for a in range(3):
        n = np.eye(3)[a]
        if len(tri) and hi[a] < float(tri[:, :, a].max()) - 1e-3:
            tri = joints.halves(tri, n, hi[a])[0]
        if len(tri) and lo[a] > float(tri[:, :, a].min()) + 1e-3:
            tri = joints.halves(tri, n, lo[a])[1]
    return tri


def shifted(overrides: dict, down: float) -> dict:
    """Settings given by height, once the part starts ``down`` mm higher."""
    out = dict(overrides)
    if out.get("layer_profile"):
        rows = [p.split(":") for p in out["layer_profile"].split(";")]
        z, h = [float(a) - down for a, _b in rows], [float(b) for _a, b in rows]
        first = next((k for k, v in enumerate(z) if v >= 0), len(z) - 1)
        keep = list(zip(z, h))[first:]
        if first and z[first] > 0:                          # value at the new foot
            t = -z[first - 1] / (z[first] - z[first - 1])
            keep.insert(0, (0.0, h[first - 1] + t * (h[first] - h[first - 1])))
        out["layer_profile"] = ";".join(f"{max(0.0, a):.3f}:{b:.4f}" for a, b in keep)
    if out.get("height_settings"):
        rows = [[max(0.0, a - down), b - down, values] for a, b, values in json.loads(out["height_settings"]) if b > down]
        out["height_settings"] = json.dumps(rows) if rows else ""
    return {k: v for k, v in out.items() if v != ""}


def window(win) -> None:
    import numpy as np
    from PySide6.QtCore import QPointF, QRectF, Qt, Signal
    from PySide6.QtGui import QColor, QImage, QPainter, QPen
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    from slicer import engine
    from slicer.project import Item
    from ui import dialogs, theme
    from ui.i18n import tr
    from ui.widgets import label
    ws = win.ws

    class View(QWidget):
        """Shadow of the part along an axis, with the box to draw on it."""
        moved = Signal()

        def __init__(self, tri, axes):
            super().__init__()
            self.setFixedSize(330, 300)
            self.setCursor(Qt.CursorShape.CrossCursor)
            self.axes = axes
            q = tri[:, :, [*axes, 3 - sum(axes)]].astype(np.float32)
            p = q.reshape(-1, 3)
            self.lo, self.hi = p.min(0)[:2].astype(float), p.max(0)[:2].astype(float)
            self.k = min((self.width() - 24) / max(self.hi[0] - self.lo[0], 1e-6), (self.height() - 24) / max(self.hi[1] - self.lo[1], 1e-6))
            self.cells, self.x0, self.y0 = engine.shadow(q, 1.0 / self.k)
            self.a, self.b, self.start = self.lo.copy(), self.hi.copy(), None

        def to(self, v) -> QPointF:
            m = (self.lo + self.hi) / 2
            return QPointF(self.width() / 2 + (v[0] - m[0]) * self.k, self.height() / 2 - (v[1] - m[1]) * self.k)

        def of(self, pos) -> np.ndarray:
            m = (self.lo + self.hi) / 2
            v = np.array([(pos.x() - self.width() / 2) / self.k + m[0], (self.height() / 2 - pos.y()) / self.k + m[1]])
            return np.clip(v, self.lo, self.hi)

        def mousePressEvent(self, event):  # noqa: N802
            self.start = self.of(event.position())

        def mouseMoveEvent(self, event):  # noqa: N802
            if self.start is None:
                return
            now = self.of(event.position())
            if (abs(now - self.start) * self.k > 4).all():
                self.a, self.b = np.minimum(self.start, now), np.maximum(self.start, now)
                self.update()
                self.moved.emit()

        def mouseReleaseEvent(self, _event):  # noqa: N802
            self.start = None

        def paintEvent(self, _event):  # noqa: N802
            t, p = theme.tokens(), QPainter(self)
            try:
                p.setPen(QPen(QColor(t.outline), 1))
                p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
                c = QColor(t.outline)
                h, w = self.cells.shape
                rgba = np.zeros((h, w, 4), np.uint8)
                rgba[self.cells[::-1]] = (c.blue(), c.green(), c.red(), 150)
                image = QImage(rgba.tobytes(), w, h, 4 * w, QImage.Format.Format_ARGB32)
                corner = self.to((self.x0, self.y0 + h / self.k))
                p.drawImage(corner, image)
                r = QRectF(self.to((self.a[0], self.b[1])), self.to((self.b[0], self.a[1])))
                fill = QColor(t.fg)
                fill.setAlpha(36)
                p.fillRect(r, fill)
                p.setPen(QPen(QColor(t.fg), 1.6))
                p.drawRect(r)
            finally:
                p.end()

    def run() -> None:
        items = [i for i in ws.selected_items() if i.kind == "part"]
        if len(items) != 1:
            win.snackbar.show_message("Select one object first")
            return
        item, plate = items[0], ws.plate
        tri = np.asarray(ws.project.geometry(item))
        dlg = dialogs.Dialog(win, f"Try a zone of {item.name}", "cube", width=720)
        dlg.body.addWidget(label("Draw the box on both views.", "Muted", wrap=True))
        above, front = View(tri, (0, 1)), View(tri, (0, 2))
        above.setAccessibleName("From above")
        front.setAccessibleName("From the front")
        row = QHBoxLayout()
        for text, v in (("From above", above), ("From the front", front)):
            col = QVBoxLayout()
            col.addWidget(label(text, "CardSubtitle"))
            col.addWidget(v)
            row.addLayout(col)
        dlg.body.addLayout(row)
        said = label("", "Strong")
        dlg.body.addWidget(said)
        dlg.body.addWidget(label("The new plate is not counted in the series. What the part leaned on below the box is not there any more.", "Muted", wrap=True))
        dlg.add_button("cancel", "Cancel", "outlined")
        ok = dlg.add_button("ok", "Try only this zone", "filled")

        def box():
            return np.array([above.a[0], above.a[1], front.a[1]]), np.array([above.b[0], above.b[1], front.b[1]])

        def volume(t) -> float:
            t = np.asarray(t, float)
            return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6) if len(t) else 0.0
        whole = max(volume(tri), 1e-9)

        def look(other=None) -> None:
            if other is not None:                                   # both views share X
                other[1].a[0], other[1].b[0] = other[0].a[0], other[0].b[0]
                other[1].update()
            lo, hi = box()
            dlg.piece = crop(tri, lo, hi)
            share = volume(dlg.piece) / whole
            ok.setEnabled(share > 1e-5)
            size = np.ptp(dlg.piece.reshape(-1, 3), 0) if len(dlg.piece) else np.zeros(3)
            said.setText(f"{size[0]:.0f} × {size[1]:.0f} × {size[2]:.0f} mm, {100 * share:.0f} % of the part" if share > 1e-5 else "Nothing of the part in this box")
        above.moved.connect(lambda: look((above, front)))
        front.moved.connect(lambda: look((front, above)))
        look()
        dlg.above, dlg.front, dlg.look, dlg.said = above, front, look, said
        dlg.exec()
        if dlg.result_key != "ok" or len(dlg.piece) < 4:
            return
        lo, _hi = box()
        down = float(dlg.piece[:, :, 2].min())
        middle = (dlg.piece.reshape(-1, 3).min(0) + dlg.piece.reshape(-1, 3).max(0)) / 2
        bodies, meshes, at = [], [], 0
        for name, count, slot in item.bodies:
            one = crop(tri[at:at + count], *box())
            at += count
            if len(one) >= 4:
                bodies.append([name, len(one), slot])
                meshes.append(one)
        piece = np.concatenate(meshes) if meshes else dlg.piece
        home = item.copies[0]
        others = [i for i in plate.items if i.kind != "part"]
        new = ws.add_plate(tr(f"{item.name} trial"))
        new.count, new.overrides = 0, dict(plate.overrides)
        c = ws.project.plate_config(new)
        x, y = c["bed_x"] / 2, c["bed_y"] / 2
        new.items.append(Item(item.name, ws.project.add_mesh(piece), copies=[[x, y]], overrides=shifted(item.overrides, down), slot=item.slot, bodies=bodies if len(bodies) > 1 else [],
                              bands=[[max(0.0, a - down), b - down, s] for a, b, s in item.bands if b > down], use=item.use, auto=dict(item.auto)))
        w, d, _h = ws.project.size(new.items[0])
        for v in others:                                            # the volumes that touch it come along
            vw, vd, _vh = ws.project.size(v)
            for vx, vy in v.copies:
                nx, ny = vx - home[0] - middle[0] + x, vy - home[1] - middle[1] + y
                if abs(nx - x) < (vw + w) / 2 and abs(ny - y) < (vd + d) / 2:
                    new.items.append(Item(v.name, v.mesh, copies=[[nx, ny]], base=v.base, rotation=list(v.rotation), scale=list(v.scale), overrides=dict(v.overrides), kind=v.kind, z=v.z - down))
        ws.commit()
        ws.plate_changed.emit()
    win.prepare_page.add_tool("Try only this zone…", run, TIP, group="part")
    win.try_zone = run
