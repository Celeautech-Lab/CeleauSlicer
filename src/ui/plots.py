"""Charts of the experiments, in the inks of the application. Every mark says its value when the pointer is on it."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QToolTip, QWidget

import doe
from ui import theme
from ui.i18n import tr


def ticks(lo: float, hi: float, most: int = 5) -> list[float]:
    """Round values between two ends."""
    span = hi - lo
    if not span > 0 or not math.isfinite(span):
        return [lo]
    step = 10 ** math.floor(math.log10(span / most))
    step = next(m * step for m in (1, 2, 2.5, 5, 10, 20) if span / (m * step) <= most)
    first = math.ceil(lo / step - 1e-9)
    return [round(k * step, 12) for k in range(first, int(math.floor(hi / step + 1e-9)) + 1)]


def number(v: float) -> str:
    return f"{v:.4g}" if abs(v) < 1e3 else f"{v:.0f}"


class Plot(QWidget):
    HEIGHT = 300

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumHeight(self.HEIGHT)
        self._marks: list[tuple[QRectF, str]] = []
        self.note = " "                                   # shown instead of the chart
        theme.manager().changed.connect(lambda *_: self.update())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        p = event.position()
        near = [(abs(r.center().x() - p.x()) + abs(r.center().y() - p.y()), t) for r, t in self._marks if r.adjusted(-4, -4, 4, 4).contains(p)]
        QToolTip.showText(event.globalPosition().toPoint(), min(near)[1] if near else "", self)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        try:                                              # a painter left open would take the application down with it
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            f = self.font()
            f.setPixelSize(12)
            p.setFont(f)
            self.t, self.fm, self._marks = theme.tokens(), QFontMetricsF(f), []
            if self.note:
                p.setPen(QColor(self.t.muted))
                p.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.note)
            else:
                self.draw(p)
        finally:
            p.end()

    def draw(self, p: QPainter) -> None:
        raise NotImplementedError

    # ------------------------------------------------------------ pieces
    def text(self, p, x, y, w, h, text, align=Qt.AlignmentFlag.AlignCenter, ink=None, bold=False) -> None:
        f = p.font()
        f.setBold(bold)
        p.setFont(f)
        p.setPen(QColor(ink or self.t.muted))
        p.drawText(QRectF(x, y, w, h), int(align | Qt.AlignmentFlag.AlignVCenter), self.fm.elidedText(text, Qt.TextElideMode.ElideRight, w) if w > 20 else text)
        f.setBold(False)
        p.setFont(f)

    def rows(self, p, box: QRectF, lo: float, hi: float, labels: bool = True) -> None:
        """Horizontal lines of the grid and their values."""
        for v in ticks(lo, hi):
            y = box.bottom() - (v - lo) / (hi - lo) * box.height()
            p.setPen(QPen(QColor(self.t.outline_variant), 1))
            p.drawLine(QPointF(box.left(), y), QPointF(box.right(), y))
            if labels:
                self.text(p, box.left() - 62, y - 8, 56, 16, number(v), Qt.AlignmentFlag.AlignRight)

    def dot(self, p, x, y, tip: str, filled=True, r=4.0) -> None:
        p.setPen(QPen(QColor(self.t.bg if filled else self.t.fg), 2 if filled else 1.6))
        p.setBrush(QColor(self.t.fg if filled else self.t.bg))
        p.drawEllipse(QPointF(x, y), r + (1 if filled else 0), r + (1 if filled else 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if tip:
            self._marks.append((QRectF(x - r, y - r, 2 * r, 2 * r), tip))

    def curve(self, p, points: list[QPointF], dashed=False, ink=None) -> None:
        path = QPainterPath(points[0])
        for q in points[1:]:
            path.lineTo(q)
        pen = QPen(QColor(ink or self.t.fg), 2)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        if dashed:
            pen.setDashPattern([4, 3])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)


def frame(values, margin=0.08) -> tuple[float, float]:
    lo, hi = float(min(values)), float(max(values))
    gap = (hi - lo) * margin or max(abs(hi) * 0.05, 0.5)
    return lo - gap, hi + gap


class Effects(Plot):
    """Size of each effect, the largest first; those kept in the model are full."""

    def show_fit(self, a: doe.Analysis, names: dict[tuple, str], unit: str) -> None:
        self.lines = sorted(a.full.lines, key=lambda line: -abs(line.effect))[:18]
        self.kept, self.limit, self.names, self.unit, self.by_chance = set(a.kept.terms), a.limit, names, unit, a.by_chance
        self.note = ""
        self.setMinimumHeight(max(160, 58 + 26 * len(self.lines)))
        self.update()

    def draw(self, p) -> None:
        w, h = self.width(), 26.0
        left = min(0.42 * w, max(self.fm.horizontalAdvance(self.names[line.term]) for line in self.lines) + 16)
        right, top = w - 84, 6.0
        most = max([abs(line.effect) for line in self.lines] + [self.limit or 0]) * 1.02 or 1.0
        bottom = top + h * len(self.lines)
        for n, line in enumerate(self.lines):
            y, size, on = top + n * h, abs(line.effect) / most * (right - left), line.term in self.kept
            self.text(p, 0, y, left - 10, h, self.names[line.term], Qt.AlignmentFlag.AlignRight, self.t.fg if on else self.t.muted, on)
            bar = QRectF(left, y + 5, max(size, 1.5), h - 10)
            p.setPen(QPen(QColor(self.t.fg if on else self.t.outline), 1.2))
            p.setBrush(QColor(self.t.fg) if on else QColor(self.t.surface_highest))
            p.drawRoundedRect(bar, 3, 3)
            p.setBrush(Qt.BrushStyle.NoBrush)
            value = f"{line.effect:+.4g}" if len(line.term) == 1 and line.dof == 1 or line.dof == 1 else number(abs(line.effect))
            wide, at = self.fm.horizontalAdvance(value), bar.right() + 6
            if self.limit and at < left + self.limit / most * (right - left) + 4 < at + wide + 4:
                at = left + self.limit / most * (right - left) + 6          # not under the line of chance
            self.text(p, at, y, 90, h, value, Qt.AlignmentFlag.AlignLeft, self.t.fg if on else self.t.muted)
            tip = f"{self.names[line.term]}\n{value} {self.unit}".strip()
            if line.p is not None:
                tip += "\n" + tr(f"Chance alone: {100 * line.p:.2g} %")
            self._marks.append((QRectF(0, y, w, h), tip))
        p.setPen(QPen(QColor(self.t.outline), 1))
        p.drawLine(QPointF(left, top), QPointF(left, bottom))
        if self.limit:
            x = left + self.limit / most * (right - left)
            pen = QPen(QColor(self.t.muted), 1.4)
            pen.setDashPattern([4, 3])
            p.setPen(pen)
            p.drawLine(QPointF(x, top), QPointF(x, bottom + 6))
            text = tr("beyond this line, chance does not explain it")
            wide = self.fm.horizontalAdvance(text) + 8
            self.text(p, max(0.0, min(x - wide / 2, w - wide)), bottom + 8, wide, 18, text)


class Trends(Plot):
    """One panel per factor: what the model gives from one end to the other, the other factors in the middle. Points: the parts, each
    one as far from the line as it is from the model."""
    HEIGHT = 260

    def show_fit(self, f: doe.Fit, rows: list[list], numbers: list[int], names: list[str], shown, unit: str) -> None:
        self.note, self.unit, self.panels = "", unit, []
        middle = [q.values[0] if q.choice else q.real(0) for q in f.factors]
        for j, q in enumerate(f.factors):
            def at(v, j=j):
                return f.predict([*middle[:j], v, *middle[j + 1:]])[0]
            marks = [(r[j], at(r[j]) + float(e), f"{tr(f'Part {n}')}\u2002{shown(j, r[j])}") for r, e, n in zip(rows, f.residuals, numbers)]
            across = [(v, at(v)) for v in (q.values if q.choice else [q.real(c) for c in np.linspace(-1, 1, 41)])]
            self.panels.append((names[j], q, marks, across, [shown(j, v) for v in (q.values if q.choice else (q.low, q.high))], any(j in t for t in f.terms)))
        every = [m[1] for x in self.panels for m in x[2]] + [c[1] for x in self.panels for c in x[3]]
        self.lo, self.hi = frame(every)
        self.setMinimumHeight(self.HEIGHT * math.ceil(len(self.panels) / 4))
        self.update()

    def draw(self, p) -> None:
        per = min(4, len(self.panels))
        h = self.height() / math.ceil(len(self.panels) / per)
        w = (self.width() - 62) / per
        for n, (name, q, marks, across, ends, acts) in enumerate(self.panels):
            box = QRectF(62 + (n % per) * w + 8, (n // per) * h + 28, w - 24, h - 58)
            self.rows(p, box, self.lo, self.hi, n % per == 0)
            self.text(p, box.left() - 6, box.top() - 26, box.width() + 12, 18, name, ink=self.t.fg if acts else self.t.muted, bold=acts)

            def spot(v, value, q=q, box=box):
                u = (q.values.index(v) + 0.5) / len(q.values) if q.choice else (q.code(v) + 1) / 2 * 0.86 + 0.07
                return QPointF(box.left() + u * box.width(), box.bottom() - (value - self.lo) / (self.hi - self.lo) * box.height())
            if q.choice:
                for v, a in across:                      # a bar at each name
                    s = spot(v, a)
                    p.setPen(QPen(QColor(self.t.fg if acts else self.t.outline), 2))
                    p.drawLine(QPointF(s.x() - 16, s.y()), QPointF(s.x() + 16, s.y()))
            else:
                self.curve(p, [spot(v, a) for v, a in across], ink=None if acts else self.t.outline)
            for v, value, text in marks:
                s = spot(v, value)
                self.dot(p, s.x(), s.y(), f"{text}\n{number(value)} {self.unit}", filled=False, r=2.6)
            if q.choice:
                for v, text in zip(q.values, ends):
                    self.text(p, spot(v, self.lo).x() - box.width() / len(q.values) / 2, box.bottom() + 5, box.width() / len(q.values), 16, text)
            else:
                self.text(p, box.left(), box.bottom() + 5, box.width() / 2, 16, ends[0], Qt.AlignmentFlag.AlignLeft)
                self.text(p, box.center().x(), box.bottom() + 5, box.width() / 2, 16, ends[1], Qt.AlignmentFlag.AlignRight)


class Together(Plot):
    """What two factors do together: a map when both are numbers, lines otherwise."""
    HEIGHT = 340
    CELLS = 72

    def show_fit(self, f: doe.Fit, i: int, j: int, rows: list[list], names: list[str], shown, unit: str, best: list | None = None) -> None:
        self.note, self.f, self.i, self.j, self.names, self.shown, self.unit = "", f, i, j, names, shown, unit
        base = best or [q.values[0] if q.choice else q.real(0) for q in f.factors]
        a, b = f.factors[i], f.factors[j]

        def value(u, v):
            r = list(base)
            r[i], r[j] = u, v
            return r
        self.best = (best[i], best[j]) if best else None
        self.map = not a.choice and not b.choice
        if self.map:
            c = np.linspace(-1, 1, self.CELLS)
            x = doe.matrix(f.factors, [value(a.real(u), b.real(v)) for v in c for u in c], f.terms)
            self.grid = (x @ f.beta).reshape(self.CELLS, self.CELLS)
            self.points = sorted({(r[i], r[j]) for r in rows})
        else:
            if a.choice and not b.choice:                 # a number across, a line per name
                self.i, self.j, a, b = j, i, b, a

                def value(u, v, i=j, j=i):
                    r = list(base)
                    r[i], r[j] = u, v
                    return r
            across = a.values if a.choice else [a.real(c) for c in np.linspace(-1, 1, 31)]
            self.lines = [(v, [(u, f.predict(value(u, v))[0]) for u in across]) for v in b.values]
        self.update()

    def draw(self, p) -> None:
        self._map(p) if self.map else self._lines(p)

    def _map(self, p) -> None:
        a, b = self.f.factors[self.i], self.f.factors[self.j]
        side = min(self.height() - 62, 0.62 * self.width())
        box = QRectF(86, 14, max(side, 60) * 1.25 if side * 1.25 < self.width() - 260 else side, side)
        lo, hi = float(self.grid.min()), float(self.grid.max())
        n, span = self.CELLS, max(hi - lo, 1e-12)
        dark, light = QColor(self.t.fg), QColor(self.t.bg)

        def shade(v):
            k = 0.06 + 0.62 * (v - lo) / span
            return QColor(*[round(getattr(light, c)() + (getattr(dark, c)() - getattr(light, c)()) * k) for c in ("red", "green", "blue")])
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for r in range(n):
            for c in range(n):
                p.fillRect(QRectF(box.left() + c * box.width() / n, box.bottom() - (r + 1) * box.height() / n, box.width() / n + 1, box.height() / n + 1), shade(self.grid[r, c]))
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for v in ticks(lo, hi, 7):
            self._contour(p, box, v, lo + 0.45 * span)
        p.setPen(QPen(QColor(self.t.outline), 1))
        p.drawRect(box)

        def spot(u, v):
            return box.left() + (a.code(u) + 1) / 2 * box.width(), box.bottom() - (b.code(v) + 1) / 2 * box.height()
        for u, v in self.points:
            self.dot(p, *spot(u, v), f"{self.names[self.i]}\u2002{self.shown(self.i, u)}\n{self.names[self.j]}\u2002{self.shown(self.j, v)}\n" + tr("printed"), filled=False, r=3.5)
        if self.best:
            x, y = spot(*self.best)
            p.setPen(QPen(QColor(self.t.bg), 5))
            for _ in range(2):
                p.drawLine(QPointF(x - 8, y), QPointF(x + 8, y))
                p.drawLine(QPointF(x, y - 8), QPointF(x, y + 8))
                p.setPen(QPen(QColor(self.t.fg), 2.4))
            self._marks.append((QRectF(x - 8, y - 8, 16, 16), tr("Best settings")))
        for k, u in enumerate((a.low, a.real(0), a.high)):
            self.text(p, box.left() + k * box.width() / 2 - 40, box.bottom() + 5, 80, 16, self.shown(self.i, u))
            self.text(p, 0, box.bottom() - k * box.height() / 2 - 8, 80, 16, self.shown(self.j, (b.low, b.real(0), b.high)[k]), Qt.AlignmentFlag.AlignRight)
        self.text(p, box.left(), box.bottom() + 24, box.width(), 18, self.names[self.i], ink=self.t.fg, bold=True)
        x = box.right() + 22
        self.text(p, x, box.top(), 220, 18, self.names[self.j] + " ↑", Qt.AlignmentFlag.AlignLeft, self.t.fg, True)
        steps = 6
        for k in range(steps):                           # scale
            v = hi - k * span / (steps - 1)
            r = QRectF(x, box.top() + 30 + k * 20, 22, 18)
            p.fillRect(r, shade(v))
            self.text(p, x + 30, r.top(), 130, 18, f"{number(v)} {self.unit}", Qt.AlignmentFlag.AlignLeft)
        self.text(p, x, box.top() + 162, 220, 18, "○ " + tr("printed") + ("    ＋ " + tr("best") if self.best else ""), Qt.AlignmentFlag.AlignLeft)

    def _contour(self, p, box, level, switch) -> None:
        """Line of equal value, found square by square."""
        g, n = self.grid - level, self.CELLS
        ink = QColor(self.t.bg if level > switch else self.t.fg)
        p.setPen(QPen(ink, 1.1))

        def at(r, c):
            return QPointF(box.left() + (c + 0.5) * box.width() / n, box.bottom() - (r + 0.5) * box.height() / n)
        spots = []
        for r in range(n - 1):
            row = g[r:r + 2]
            for c in np.nonzero((row[:, :-1] > 0).any(0) | (row[:, 1:] > 0).any(0))[0]:
                q = [(r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)]
                cut = []
                for s, t in zip(q, q[1:] + q[:1]):
                    u, v = g[s], g[t]
                    if (u > 0) != (v > 0):
                        cut.append(at(s[0] + (t[0] - s[0]) * u / (u - v), s[1] + (t[1] - s[1]) * u / (u - v)))
                for k in range(0, len(cut) - 1, 2):
                    p.drawLine(cut[k], cut[k + 1])
                    spots.append(cut[k])
        inside = [s for s in spots if box.left() + 24 < s.x() < box.right() - 24 and box.top() + 10 < s.y() < box.bottom() - 10]
        if inside:
            s = min(inside, key=lambda q: abs(q.x() - box.center().x()))
            text = number(level)
            w = self.fm.horizontalAdvance(text) + 8
            r = QRectF(s.x() - w / 2, s.y() - 8, w, 16)
            p.fillRect(r, QColor(self.t.fg if level > switch else self.t.bg))
            p.setPen(QColor(self.t.bg if level > switch else self.t.fg))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)

    def _lines(self, p) -> None:
        a = self.f.factors[self.i]
        every = [v for _n, line in self.lines for _u, v in line]
        lo, hi = frame(every)
        box = QRectF(70, 14, max(120.0, self.width() - 70 - 190), self.height() - 62)
        self.rows(p, box, lo, hi)
        ends = []
        for n, (name, line) in enumerate(self.lines):
            pts = [QPointF(box.left() + ((a.values.index(u) + 0.5) / len(a.values) if a.choice else (a.code(u) + 1) / 2) * box.width(), box.bottom() - (v - lo) / (hi - lo) * box.height()) for u, v in line]
            self.curve(p, pts, dashed=n % 2 == 1, ink=self.t.fg if n < 2 else self.t.outline)
            for q, (u, v) in list(zip(pts, line))[:: 1 if a.choice else 15]:
                self.dot(p, q.x(), q.y(), f"{self.names[self.i]}\u2002{self.shown(self.i, u)}\n{self.names[self.j]}\u2002{self.shown(self.j, name)}\n{number(v)} {self.unit}", filled=n % 2 == 0)
            ends.append([pts[-1].y(), self.shown(self.j, name)])
        ends.sort()
        for k in range(1, len(ends)):                    # the names never on top of each other
            ends[k][0] = max(ends[k][0], ends[k - 1][0] + 17)
        for y, text in ends:
            self.text(p, box.right() + 10, y - 9, 178, 18, text, Qt.AlignmentFlag.AlignLeft, self.t.fg)
        for v in a.values if a.choice else (a.low, a.high):
            u = (a.values.index(v) + 0.5) / len(a.values) if a.choice else (a.code(v) + 1) / 2
            self.text(p, box.left() + u * box.width() - 60, box.bottom() + 5, 120, 16, self.shown(self.i, v))
        self.text(p, box.left(), box.bottom() + 24, box.width(), 18, self.names[self.i], ink=self.t.fg, bold=True)
        self.text(p, box.right() + 10, 0, 178, 16, self.names[self.j], Qt.AlignmentFlag.AlignLeft)


class Residuals(Plot):
    """What the model does not explain: against the order of the prints, and against a normal law."""
    HEIGHT = 260

    def show_fit(self, f: doe.Fit, numbers: list[int], unit: str) -> None:
        self.note, self.unit = "", unit
        r = f.residuals
        self.order = sorted(zip(numbers, r))
        self.normal = [(z, v, n) for z, (v, n) in zip(doe.normal_scores(len(r)), sorted(zip(r, numbers)))]
        self.s = f.s or 0.0
        self.update()

    def draw(self, p) -> None:
        top = max(max(abs(v) for _n, v in self.order), 1e-12) * 1.15
        half = (self.width() - 70) / 2
        for side, title in enumerate((tr("In the order of the parts"), tr("Against a normal law"))):
            box = QRectF(70 + side * (half + 4), 28, half - 26, self.height() - 60)
            self.rows(p, box, -top, top, side == 0)
            self.text(p, box.left(), 2, box.width(), 18, title, ink=self.t.fg, bold=True)
            y0 = box.center().y()

            def up(v, box=box):
                return box.bottom() - (v + top) / (2 * top) * box.height()
            if side == 0:
                p.setPen(QPen(QColor(self.t.outline), 1.4))
                p.drawLine(QPointF(box.left(), y0), QPointF(box.right(), y0))
                lo, hi = self.order[0][0], max(self.order[-1][0], self.order[0][0] + 1)
                for n, v in self.order:
                    self.dot(p, box.left() + (0.03 + 0.94 * (n - lo) / (hi - lo)) * box.width(), up(v), tr(f"Part {n}") + f"\n{v:+.4g} {self.unit}")
                self.text(p, box.left(), box.bottom() + 6, 60, 16, str(lo), Qt.AlignmentFlag.AlignLeft)
                self.text(p, box.right() - 60, box.bottom() + 6, 60, 16, str(hi), Qt.AlignmentFlag.AlignRight)
            else:
                far = max(abs(self.normal[0][0]), abs(self.normal[-1][0]), 0.5) * 1.1

                def across(z, box=box, far=far):
                    return box.left() + (z + far) / (2 * far) * box.width()
                spread = float(np.std([v for _z, v, _n in self.normal]))
                z = min(far, top / spread) if spread > 0 else far
                self.curve(p, [QPointF(across(-z), up(-z * spread)), QPointF(across(z), up(z * spread))], dashed=True, ink=self.t.outline)
                for z, v, n in self.normal:
                    self.dot(p, across(z), up(v), tr(f"Part {n}") + f"\n{v:+.4g} {self.unit}")
                self.text(p, box.left(), box.bottom() + 6, box.width(), 16, tr("on the line: the scatter is only chance"))
