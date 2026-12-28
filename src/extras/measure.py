"""Measures on the parts of the plate: diameter of a hole, distance between two faces, two axes or two points."""

from __future__ import annotations

from dataclasses import dataclass, field

TITLE = "Measure"
TIP = "Click a hole for its diameter, two faces for the distance between them, two holes for the distance between their axes. Checks a dimension before printing. Menu More."
ASKED = "OrcaSlicer #717, Bambu Studio #2821, #3256 and #3338; standard in PrusaSlicer"
ORDER = 8
GROUP = "comfort"

FRENCH = """
Measure => Mesurer
Click a hole for its diameter, two faces for the distance between them, two holes for the distance between their axes. Checks a dimension before printing. Menu More. => Cliquez un trou pour son diamètre, deux faces pour l'écart entre elles, deux trous pour l'entraxe. Vérifie une cote avant d'imprimer. Menu Plus.
Click a face or a hole => Cliquez une face ou un trou
Hole Ø {0} mm => Trou Ø {0} mm
Shaft Ø {0} mm => Arbre Ø {0} mm
Flat face => Face plane
Face => Face
Between the faces: {0} mm => Entre les faces : {0} mm
Between the axes: {0} mm => Entre les axes : {0} mm
From the axis to the face: {0} mm => De l'axe à la face : {0} mm
Angle: {0}° => Angle : {0}°
Between the points: {0} mm (X {1}, Y {2}, Z {3}) => Entre les points : {0} mm (X {1}, Y {2}, Z {3})
Stop measuring => Arrêter de mesurer
"""


@dataclass
class Feature:
    kind: str                       # plane, hole, shaft or face
    point: object                   # where it was clicked, or the nearest corner
    way: object = None              # normal of the plane, axis of the cylinder
    center: object = None           # a point of the axis
    radius: float = 0.0
    lines: list = field(default_factory=list)


def neighbours(tri):
    """(n, 3) index of the triangle on the other side of each edge, -1 on a border."""
    import numpy as np
    p = np.round(np.asarray(tri, float).reshape(-1, 3), 4)
    _u, ids = np.unique(p, axis=0, return_inverse=True)
    v = ids.reshape(-1, 3)
    e = np.sort(np.stack([v, np.roll(v, -1, 1)], 2), 2).reshape(-1, 2)
    order = np.lexsort((e[:, 1], e[:, 0]))
    s = e[order]
    same = (s[1:] == s[:-1]).all(1)
    out = np.full(len(e), -1)
    a, b = order[:-1][same], order[1:][same]
    out[a], out[b] = b // 3, a // 3
    return out.reshape(-1, 3)


def patch(near, normals, start: int, angle: float):
    """The triangles reached from ``start`` without an edge sharper than ``angle`` degrees."""
    import numpy as np
    limit, seen, front = np.cos(np.radians(angle)), np.zeros(len(near), bool), np.array([start])
    seen[start] = True
    while len(front):
        to, by = near[front].ravel(), np.repeat(front, 3)
        ok = to >= 0
        to, by = to[ok], by[ok]
        ok = ~seen[to] & (np.einsum("ij,ij->i", normals[to], normals[by]) >= limit)
        front = np.unique(to[ok])
        seen[front] = True
    return np.flatnonzero(seen)


def cylinder(tri, normals):
    """(axis, a point of it, radius, hole?) of these triangles, or None when they are not on a cylinder."""
    import numpy as np
    if len(tri) < 6:
        return None
    _u, s, vt = np.linalg.svd(normals, full_matrices=False)
    if s[2] > 0.03 * s[0] or s[1] < 0.15 * s[0]:            # the normals of a cylinder lie in a plane, and turn in it
        return None
    axis = vt[2] * (1 if vt[2][int(np.argmax(abs(vt[2])))] > 0 else -1)
    u = np.cross(axis, [1, 0, 0] if abs(axis[0]) < 0.9 else [0, 1, 0])
    u /= np.linalg.norm(u)
    w = np.cross(axis, u)
    p = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0)
    q = np.c_[p @ u, p @ w]
    m = q.mean(0)
    x = q - m                                               # circle through the points, by least squares
    c, *_rest = np.linalg.lstsq(np.c_[2 * x, np.ones(len(x))], (x ** 2).sum(1), rcond=None)
    r = float(np.sqrt(max(0.0, c[2] + c[0] ** 2 + c[1] ** 2)))
    if r <= 0 or abs(np.hypot(*(x - c[:2]).T) - r).max() > 0.01 * r + 0.01:
        return None
    o = (m + c[:2]) @ np.array([u, w]) + axis * float((p @ axis).mean())
    middle = tri.mean(1) - o
    inwards = float(np.einsum("ij,ij->i", middle - np.outer(middle @ axis, axis), normals).sum()) < 0
    return axis, o, r, inwards


def feature(tri, near, k: int, point) -> Feature:
    """What was clicked: triangle ``k`` of a part."""
    import numpy as np
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    flat = patch(near, n, k, 0.5)
    smooth = patch(near, n, k, 31)
    if len(smooth) > len(flat):
        c = cylinder(tri[smooth], n[smooth])
        if c is not None:
            axis, o, r, hole = c
            t = np.linspace(0, 2 * np.pi, 65)
            u = np.cross(axis, [1, 0, 0] if abs(axis[0]) < 0.9 else [0, 1, 0])
            u /= np.linalg.norm(u)
            level = o + axis * float((np.asarray(point) - o) @ axis)
            ring = level + r * (np.outer(np.cos(t), u) + np.outer(np.sin(t), np.cross(axis, u)))
            return Feature("hole" if hole else "shaft", point, axis, level, r, list(zip(ring[:-1], ring[1:])))

    def area(t):
        return float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum())
    if area(tri[flat]) > 0.05 * area(tri[smooth]):                     # not one of the small facets of a rounded surface
        inside = set(flat.tolist())
        edges = [(tri[i, e], tri[i, (e + 1) % 3]) for i in flat for e in range(3) if near[i, e] not in inside]
        return Feature("plane", point, n[k], None, 0.0, edges)
    return Feature("face", point)


def between(a: Feature, b: Feature) -> list[str]:
    """What can be said of two features, the most useful first."""
    import numpy as np
    out = []
    d = np.asarray(b.point, float) - np.asarray(a.point, float)
    round_ = ("hole", "shaft")
    if a.way is not None and b.way is not None:
        same = abs(float(np.dot(a.way, b.way)))
        if a.kind == b.kind == "plane":
            if same > 0.99999:
                out.append(f"Between the faces: {abs(float(d @ a.way)):.2f} mm")
            else:
                out.append(f"Angle: {np.degrees(np.arccos(np.clip(same, 0, 1))):.1f}°")
        elif a.kind in round_ and b.kind in round_:
            if same > 0.9999:
                g = np.asarray(b.center) - np.asarray(a.center)
                out.append(f"Between the axes: {np.linalg.norm(g - (g @ a.way) * a.way):.2f} mm")
            else:
                out.append(f"Angle: {np.degrees(np.arccos(np.clip(same, 0, 1))):.1f}°")
        elif same < 0.01:
            c, p = (a, b) if b.kind == "plane" else (b, a)
            out.append(f"From the axis to the face: {abs(float((np.asarray(c.center) - np.asarray(p.point)) @ p.way)):.2f} mm")
    out.append(f"Between the points: {np.linalg.norm(d):.2f} mm (X {abs(d[0]):.2f}, Y {abs(d[1]):.2f}, Z {abs(d[2]):.2f})")
    return out


def name(f: Feature) -> str:
    return {"hole": f"Hole Ø {2 * f.radius:.2f} mm", "shaft": f"Shaft Ø {2 * f.radius:.2f} mm", "plane": "Flat face", "face": "Face"}[f.kind]


def window(win):
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence, QShortcut
    from PySide6.QtWidgets import QFrame, QHBoxLayout
    from ui.i18n import tr
    from ui.widgets import Button, label
    page = win.prepare_page
    view = page.view
    box = QFrame(view)
    box.setObjectName("Overlay")
    row = QHBoxLayout(box)
    row.setContentsMargins(14, 8, 8, 8)
    row.setSpacing(10)
    text = label("", "Strong")
    text.setProperty("raw", True)
    row.addWidget(text)
    close = Button("", "close", "mini")
    close.setToolTip("Stop measuring")
    close.setAccessibleName("Stop measuring")
    row.addWidget(close)
    box.hide()
    got: list[Feature] = []
    known: dict[int, tuple] = {}

    def show(lines: list[str]) -> None:
        text.setText("\n".join(tr(t) for t in lines))
        box.adjustSize()
        box.move(max(0, (view.width() - box.width()) // 2), 12)
        box.show()
        box.raise_()
        view.update()

    def clicked(hit, pos) -> None:
        (item, number), _normal, point, k = hit
        found = next((o for o in view.objects if o[0] == item and o[1] == number), None)
        if found is None or k >= len(found[2]):
            return
        soup, at = found[2], np.array(found[3:6], float)
        if id(soup) not in known or known[id(soup)][0] is not soup:
            if len(known) > 20:
                known.clear()
            known[id(soup)] = (soup, neighbours(soup))
        tri = soup.astype(float) + at
        # A corner under the cursor is what was aimed at.
        m = view.matrix()
        for c in tri[k]:
            q = m @ [*c, 1.0]
            x, y = (q[0] / q[3] + 1) / 2 * view.width(), (1 - q[1] / q[3]) / 2 * view.height()
            if np.hypot(x - pos.x(), y - pos.y()) < 7:
                point = c
        f = feature(tri, known[id(soup)][1], int(k), np.asarray(point, float))
        if len(got) == 2:
            got.clear()
        got.append(f)
        s = 0.006 * view.dist
        view.marks = [line for g in got for line in g.lines] + [
            (g.point - s * e, g.point + s * e) for g in got for e in np.eye(3)] + ([(got[0].point, got[1].point)] if len(got) == 2 else [])
        show([name(f)] if len(got) == 1 else between(*got) + [f"{tr(name(got[0]))}  ·  {tr(name(got[1]))}"])

    def stop() -> None:
        if view.on_click is clicked:
            view.on_click = None
            view.setCursor(Qt.CursorShape.ArrowCursor)
        got.clear()
        view.marks = []
        box.hide()
        view.update()

    def start() -> None:
        for tool in ("paint", "flat"):
            if page.tool[tool].isChecked():
                page.tool[tool].click()
        got.clear()
        view.marks = []
        view.on_click = clicked
        view.setCursor(Qt.CursorShape.CrossCursor)
        show(["Click a face or a hole"])
    close.clicked.connect(stop)
    escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), view)
    escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    escape.activated.connect(stop)
    for tool in ("paint", "flat"):
        page.tool[tool].clicked.connect(lambda on: on and stop())
    win.ws.plate_changed.connect(stop)
    page.add_tool("Measure", start, TIP)
    win.measure = start
    box.text = text
    win.measure_box = box
