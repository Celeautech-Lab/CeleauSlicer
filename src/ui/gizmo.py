"""Turn and resize the selected parts with the mouse: three rings around the part, and a square at each corner of its top.

The rings are those of the bed, not of the part: red around X (left to right), green around Y (front to back), blue around Z (the height).
Nothing is changed before the button is released: until then the view only shows the part as it will be.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ui import theme
from ui.i18n import tr

COLORS = ("#E5484D", "#2F9E5B", "#3E63DD")      # X, Y, Z
SIZE = "size"
NAMES = {0: "Turn around X", 1: "Turn around Y", 2: "Turn around Z", SIZE: "Change the size"}
MAGNET = 4.0                                    # degrees: the angle stops on every 45° at this distance


def turn_matrix(axis: int, degrees: float) -> np.ndarray:
    """Rotation around an axis of the bed."""
    a = math.radians(degrees)
    m, (i, j) = np.eye(3), ((1, 2), (2, 0), (0, 1))[axis]
    m[i, i] = m[j, j] = math.cos(a)
    m[i, j], m[j, i] = -math.sin(a), math.sin(a)
    return m


def caught(degrees: float, free: bool) -> float:
    """Whole degrees, and the multiples of 45° catch the angle; with Shift, as it comes."""
    if free:
        return round(degrees, 1)
    near = 45.0 * round(degrees / 45.0)
    return near if abs(degrees - near) <= MAGNET else float(round(degrees))


class Gizmo:
    def __init__(self, view):
        self.view = view
        self.layer = _Layer(self)
        self.hot = None                         # what is under the mouse: 0, 1, 2, SIZE or None
        self.drag: dict | None = None
        self.mouse = QPointF()
        self._boxes: dict[int, tuple] = {}

    # ------------------------------------------------------------ what is drawn
    def box(self, tri) -> tuple[np.ndarray, np.ndarray]:
        hit = self._boxes.get(id(tri))
        if hit is None or hit[0] is not tri:
            if len(self._boxes) > 200:
                self._boxes.clear()
            p = np.asarray(tri).reshape(-1, 3)
            hit = self._boxes[id(tri)] = (tri, p.min(0).astype(float), p.max(0).astype(float))
        return hit[1], hit[2]

    def target(self):
        """(corner, corner, place) of the part that carries the handles; None when there are none to show."""
        v = self.view
        if not v.handles or v.painting or v.pick_face or v.on_click is not None or v._moving or not v.selection:
            return None
        for item, copy, tri, x, y, z, _kind in v.objects:
            if (item, copy) in v.selection and len(tri):
                lo, hi = self.box(tri)
                return lo, hi, np.array([x, y, z], float)
        return None

    def rings(self, target) -> dict[int, np.ndarray]:
        lo, hi, at = target
        w, d, h = hi - lo
        middle, room = at + (lo + hi) / 2, 0.02 * self.view.dist
        t = np.linspace(0, 2 * math.pi, 97)
        out = {}
        for axis, (a, b) in enumerate(((d, h), (h, w), (w, d))):
            i, j = ((1, 2), (2, 0), (0, 1))[axis]
            r = 0.56 * math.hypot(a, b) + room
            c = middle.copy()
            if axis == 2:
                c[2] = at[2]                    # flat around the foot of the part, like a turntable
            p = np.tile(c, (len(t), 1))
            p[:, i] += r * np.cos(t)
            p[:, j] += r * np.sin(t)
            if axis != 2:                       # what would be under the bed is left out
                up = p[:, 2] >= at[2] - 1e-6
                if not up.all():
                    first = int(np.flatnonzero(up & ~np.roll(up, 1))[0])
                    p, up = np.roll(p[:-1], -first, 0), np.roll(up[:-1], -first)
                    p = p[up] if up.any() else p
            out[axis] = p
        return out

    def corners(self, target) -> np.ndarray:
        lo, hi, at = target
        return np.array([[x, y, hi[2]] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]) + at

    def screen(self, points) -> np.ndarray:
        """Pixels of the view; NaN behind the eye."""
        v, p = self.view, np.atleast_2d(np.asarray(points, float))
        q = np.c_[p, np.ones(len(p))] @ v.matrix().T
        w = np.where(q[:, 3] > 1e-6, q[:, 3], np.nan)
        return np.c_[(q[:, 0] / w + 1) / 2 * v.width(), (1 - q[:, 1] / w) / 2 * v.height()]

    # ------------------------------------------------------------ mouse
    def under(self, pos):
        target = self.target()
        if target is None:
            return None
        m = np.array([pos.x(), pos.y()])
        d = np.linalg.norm(self.screen(self.corners(target)) - m, axis=1)
        if np.nanmin(np.append(d, 1e9)) < 11:
            return SIZE
        best, near = None, 7.0
        for axis, ring in self.rings(target).items():
            p = self.screen(ring)
            a, b = p[:-1], p[1:] - p[:-1]
            t = np.clip(np.einsum("ij,ij->i", m - a, b) / np.maximum(np.einsum("ij,ij->i", b, b), 1e-9), 0, 1)
            dist = np.linalg.norm(a + b * t[:, None] - m, axis=1)
            low = float(np.nanmin(np.append(dist, 1e9)))
            if low < near:
                best, near = axis, low
        return best

    def hover(self, pos) -> None:
        self.mouse = pos
        now = self.under(pos)
        if now != self.hot:
            self.hot = now
            self.view.setCursor(Qt.CursorShape.ArrowCursor if now is None else Qt.CursorShape.SizeAllCursor if now == SIZE else Qt.CursorShape.PointingHandCursor)
        if now is not None or self.layer.said:
            self.layer.update()

    def press(self, pos) -> bool:
        kind = self.under(pos)
        if kind is None:
            return False
        lo, hi, at = target = self.target()
        self.mouse, self.hot = pos, kind
        d = self.drag = {"kind": kind, "target": target, "value": 0.0 if kind != SIZE else 1.0, "from": QPointF(pos)}
        if kind == SIZE:
            foot = self.screen(at + [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0])[0]
            d["foot"], d["reach"] = foot, max(8.0, math.hypot(pos.x() - foot[0], pos.y() - foot[1]))
            return True
        d["middle"] = middle = at + (lo + hi) / 2 if kind != 2 else np.array([*(at + (lo + hi) / 2)[:2], at[2]])
        d["flat"] = abs(float(self.view._eye_dir()[kind])) < 0.22       # seen from its edge: the ring is followed along the screen
        d["start"] = self._angle(pos)
        if d["flat"] or d["start"] is None:
            ring = self.rings(target)[kind]
            p = self.screen(ring)
            k = int(np.nanargmin(np.linalg.norm(p - [pos.x(), pos.y()], axis=1)))
            out = ring[k] - middle
            way = np.cross(np.eye(3)[kind], out)
            step = self.screen(ring[k] + way * 0.01)[0] - p[k]           # pixels for a hundredth of a radian
            size = float(np.linalg.norm(step))
            d["flat"], d["along"] = True, step / size if size > 1e-6 else np.array([1.0, 0.0])
            d["pixels"] = max(size * 100, 20.0)                          # of a radian
        return True

    def _angle(self, pos) -> float | None:
        d = self.drag
        o, way = self.view.ray(pos)
        axis = d["kind"]
        if abs(way[axis]) < 1e-6:
            return None
        s = (d["middle"][axis] - o[axis]) / way[axis]
        if s <= 0:
            return None
        p = o + way * s - d["middle"]
        i, j = ((1, 2), (2, 0), (0, 1))[axis]
        return math.degrees(math.atan2(p[j], p[i]))

    def move(self, pos, free: bool = False) -> None:
        d, self.mouse = self.drag, pos
        if d["kind"] == SIZE:
            lo, hi, _at = d["target"]
            longest = float((hi - lo).max())
            f = math.hypot(pos.x() - d["foot"][0], pos.y() - d["foot"][1]) / d["reach"]
            step = 0.1 if longest < 20 else 1.0
            wanted = longest * f if free else step * round(longest * f / step)
            d["value"] = min(max(wanted, 0.5), 5000.0) / longest
        elif d["flat"]:
            way = np.array([pos.x() - d["from"].x(), pos.y() - d["from"].y()])
            d["value"] = caught(math.degrees(float(way @ d["along"]) / d["pixels"]), free)
        else:
            now = self._angle(pos)
            if now is not None:
                turned = d.setdefault("raw", 0.0)
                turned += (now - d["start"] - turned + 180) % 360 - 180          # goes on after half a turn
                d["raw"] = turned
                d["value"] = caught(turned, free)
        self.view.update()

    def release(self) -> tuple | None:
        """(kind, value) of what was done, None when nothing moved."""
        d, self.drag = self.drag, None
        self.view.update()
        same = 1.0 if d["kind"] == SIZE else 0.0
        return None if abs(d["value"] - same) < 1e-9 else (d["kind"], float(d["value"]))

    def cancel(self) -> None:
        self.drag = None
        self.view.update()

    # ------------------------------------------------------------ for the view
    def shape(self, tri) -> tuple[np.ndarray, np.ndarray] | None:
        """(matrix, pivot) with which a selected part is drawn now."""
        if self.drag is None:
            return None
        lo, hi = self.box(tri)
        foot = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
        if self.drag["kind"] == SIZE:
            return np.eye(3) * self.drag["value"], foot
        return turn_matrix(self.drag["kind"], self.drag["value"]), (lo + hi) / 2

    def words(self) -> str:
        if self.drag is None:
            return tr(NAMES[self.hot]) if self.hot is not None else ""
        kind, value = self.drag["kind"], self.drag["value"]
        if kind == SIZE:
            lo, hi, _at = self.drag["target"]
            return f"{value * 100:.0f} %  ·  " + " × ".join(f"{v:.1f}" for v in (hi - lo) * value) + " mm"
        return f"{'XYZ'[kind]}  {value:+g}°"


class _Layer(QWidget):
    """Drawn over the 3D view, always whole: a ring behind the part can still be caught."""

    def __init__(self, gizmo: Gizmo):
        super().__init__(gizmo.view)
        self.gizmo, self.said = gizmo, False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setStyleSheet("background: transparent;")
        self.lower()

    def paintEvent(self, _event) -> None:  # noqa: N802
        g = self.gizmo
        drag, self.said = g.drag, False
        target = drag["target"] if drag else g.target()
        if target is None:
            return
        t, p = theme.tokens(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rings = g.rings(target)
        busy = drag["kind"] if drag else None
        for axis, ring in rings.items():
            if busy is not None and busy != axis:
                continue
            q = g.screen(ring)
            if np.isnan(q).any():
                continue
            strong = axis in (g.hot, busy)
            color = QColor(COLORS[axis])
            color.setAlpha(255 if strong else 185)
            p.setPen(QPen(color, 4.0 if strong else 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF([QPointF(*v) for v in q]))
        if busy in (0, 1, 2):
            self._sector(p, drag, rings[busy])
        if busy in (None, SIZE):
            corners = g.corners(target)
            if busy == SIZE:
                lo, hi, at = target
                foot = at + [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
                corners = foot + (corners - foot) * drag["value"]
            strong = SIZE in (g.hot, busy)
            p.setPen(QPen(QColor(t.fg), 1.6))
            p.setBrush(QColor(t.fg if strong else t.bg))
            for x, y in g.screen(corners):
                if not math.isnan(x):
                    p.drawRoundedRect(QRectF(x - 5, y - 5, 10, 10), 2, 2)
        if text := g.words():
            self._say(p, text, g.mouse, t)
        p.end()

    def _sector(self, p: QPainter, drag: dict, ring: np.ndarray) -> None:
        """How far it turned, from where it was taken."""
        g, axis = self.gizmo, drag["kind"]
        middle = drag["middle"]
        r = float(np.linalg.norm(ring[0] - middle))
        i, j = ((1, 2), (2, 0), (0, 1))[axis]
        begin = drag["start"] or 0.0
        t = np.radians(np.linspace(begin, begin + drag["value"], 40))
        points = np.tile(middle, (40, 1))
        points[:, i] += r * np.cos(t)
        points[:, j] += r * np.sin(t)
        q = g.screen(np.vstack([middle, points]))
        if np.isnan(q).any():
            return
        color = QColor(COLORS[axis])
        p.setPen(QPen(color, 1.4))
        color.setAlpha(60)
        p.setBrush(color)
        p.drawPolygon(QPolygonF([QPointF(*v) for v in q]))

    def _say(self, p: QPainter, text: str, at: QPointF, t) -> None:
        self.said = True
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        w, h = QFontMetrics(font).horizontalAdvance(text) + 20, 26
        x = min(max(4.0, at.x() + 16), self.width() - w - 4)
        y = min(max(4.0, at.y() - h - 12 if at.y() > h + 16 else at.y() + 20), self.height() - h - 4)
        color = QColor(t.fg)
        color.setAlpha(225)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x, y, w, h), 8, 8)
        p.setPen(QColor(t.bg))
        p.drawText(QRectF(x, y, w, h), Qt.AlignmentFlag.AlignCenter, text)
