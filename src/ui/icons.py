"""Line icons drawn with QPainter (no icon font, no third-party asset).

Drawn on a 24-unit grid with round caps, in the spirit of Material outlined
icons, and tinted with the theme colors so they follow light / dark mode.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap

from ui import theme


def _poly(p: QPainter, *points: tuple[float, float], closed: bool = False) -> None:
    path = QPainterPath(QPointF(*points[0]))
    for pt in points[1:]:
        path.lineTo(QPointF(*pt))
    if closed:
        path.closeSubpath()
    p.drawPath(path)


def _dot(p: QPainter, x: float, y: float, r: float = 1.25) -> None:
    pen = p.pen()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(pen.color())
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)


def _draw(name: str, p: QPainter) -> None:
    if name == "sequence":
        for y in (6, 12, 18):
            _dot(p, 4.5, y, 1.4)
            _poly(p, (9, y), (20.5, y))
    elif name == "help":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        path = QPainterPath(QPointF(9.2, 9.6))
        path.cubicTo(QPointF(9.4, 5.9), QPointF(15.2, 6.2), QPointF(14.9, 9.6))
        path.cubicTo(QPointF(14.7, 11.7), QPointF(12, 11.7), QPointF(12, 14))
        p.drawPath(path)
        _dot(p, 12, 17, 1.2)
    elif name == "scale":
        _poly(p, (4, 5), (20, 5))
        _poly(p, (12, 5), (12, 9))
        p.drawRoundedRect(QRectF(4, 9, 16, 11), 2, 2)
        p.drawArc(QRectF(8.5, 12, 7, 7), 0, 180 * 16)
        _poly(p, (12, 15.5), (14, 13.2))
    elif name == "sliders":
        for x, y in ((6, 9), (12, 15), (18, 8)):
            _poly(p, (x, 4), (x, y - 2))
            _poly(p, (x, y + 2), (x, 20))
            p.drawEllipse(QPointF(x, y), 2, 2)
    elif name == "back":
        _poly(p, (14.5, 5.5), (8, 12), (14.5, 18.5))
    elif name == "forward":
        _poly(p, (9.5, 5.5), (16, 12), (9.5, 18.5))
    elif name == "star":
        _poly(p, (12, 3), (14.6, 9), (21, 9.6), (16.2, 13.9), (17.6, 20.3), (12, 17), (6.4, 20.3), (7.8, 13.9), (3, 9.6), (9.4, 9), closed=True)
    elif name == "chat":
        path = QPainterPath(QPointF(6.5, 4))
        path.lineTo(17.5, 4)
        path.quadTo(QPointF(21, 4), QPointF(21, 7.5))
        path.lineTo(21, 13)
        path.quadTo(QPointF(21, 16.5), QPointF(17.5, 16.5))
        path.lineTo(11, 16.5)
        path.lineTo(6.5, 20.5)
        path.lineTo(6.5, 16.5)
        path.quadTo(QPointF(3, 16.5), QPointF(3, 13))
        path.lineTo(3, 7.5)
        path.quadTo(QPointF(3, 4), QPointF(6.5, 4))
        p.drawPath(path)
        for x in (8, 12, 16):
            _dot(p, x, 10.3, 1.1)
    elif name == "plugin":                  # piece of a puzzle: a tab on the right and on top
        path = QPainterPath(QPointF(4, 8))
        path.lineTo(8.5, 8)
        path.arcTo(QRectF(8, 2.8, 5.4, 5.4), 245, -310)
        path.lineTo(17, 8)
        path.lineTo(17, 11.8)
        path.arcTo(QRectF(16.6, 11.3, 5.4, 5.4), 155, -310)
        path.lineTo(17, 20.5)
        path.lineTo(4, 20.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "key":
        p.drawEllipse(QPointF(8, 12), 4.5, 4.5)
        _poly(p, (12.5, 12), (21, 12), (21, 15.5))
        _poly(p, (17, 12), (17, 15))
    elif name == "link":
        for x, s in ((8.5, 1), (15.5, -1)):
            path = QPainterPath(QPointF(x + 2 * s, 8))
            path.lineTo(x - 1.5 * s, 8)
            path.cubicTo(QPointF(x - 6.5 * s, 8), QPointF(x - 6.5 * s, 16), QPointF(x - 1.5 * s, 16))
            path.lineTo(x + 2 * s, 16)
            p.drawPath(path)
        _poly(p, (8.5, 12), (15.5, 12))
    elif name == "bolt":
        _poly(p, (13.5, 2.5), (5, 13.5), (11.5, 13.5), (10.5, 21.5), (19, 10.5), (12.5, 10.5), closed=True)
    elif name == "hook":
        _poly(p, (7, 3), (17, 3))
        _poly(p, (12, 3), (12, 8))
        path = QPainterPath(QPointF(12, 8))
        path.cubicTo(QPointF(19.5, 10), QPointF(19, 20.5), QPointF(12, 20.5))
        path.cubicTo(QPointF(7.5, 20.5), QPointF(6, 17.5), QPointF(6, 14.5))
        p.drawPath(path)
    elif name == "gear":
        p.drawEllipse(QPointF(12, 12), 6, 6)
        p.drawEllipse(QPointF(12, 12), 2, 2)
        for x, y in ((0, 1), (1, 0), (0.707, 0.707), (0.707, -0.707)):
            for s in (-1, 1):
                _poly(p, (12 + s * x * 6, 12 + s * y * 6), (12 + s * x * 9, 12 + s * y * 9))
    elif name == "cup":
        _poly(p, (4, 5), (6.5, 20), (17.5, 20), (20, 5))
        _poly(p, (3, 5), (21, 5))
        _poly(p, (5.2, 11.5), (18.8, 11.5))
    elif name == "full":
        _poly(p, (4, 4), (20, 4), (20, 20), (4, 20), closed=True)
        for a in (8, 12, 16):
            _poly(p, (a, 4), (4, a))
            _poly(p, (20, a), (a, 20))
        _poly(p, (20, 4), (4, 20))
    elif name == "more":
        for x in (6, 12, 18):
            _dot(p, x, 12, 1.7)
    elif name == "transition":
        _poly(p, (8, 7), (3, 12), (8, 17))
        _poly(p, (16, 7), (21, 12), (16, 17))
        _poly(p, (14, 4.5), (10, 19.5))
    elif name == "settings":
        for y, x in ((6, 15), (12, 8.5), (18, 16.5)):
            _poly(p, (3, y), (x - 2.3, y))
            _poly(p, (x + 2.3, y), (21, y))
            p.drawEllipse(QPointF(x, y), 2.3, 2.3)
    elif name == "folder":
        _poly(p, (3, 6), (9.5, 6), (11.5, 8.5), (21, 8.5), (21, 19), (3, 19), closed=True)
    elif name == "camera":
        _poly(p, (3, 7), (7.5, 7), (9.5, 4.5), (14.5, 4.5), (16.5, 7), (21, 7), (21, 19), (3, 19), closed=True)
        p.drawEllipse(QPointF(12, 13), 3.6, 3.6)
    elif name == "drag":
        for x in (9, 15):
            for y in (6, 12, 18):
                _dot(p, x, y, 1.5)
    elif name == "save":
        _poly(p, (12, 3.5), (12, 14.5))
        _poly(p, (7.5, 10), (12, 14.5), (16.5, 10))
        _poly(p, (4, 15), (4, 20), (20, 20), (20, 15))
    elif name == "file":
        _poly(p, (6, 3), (14, 3), (19, 8), (19, 21), (6, 21), closed=True)
        _poly(p, (14, 3), (14, 8), (19, 8))
        _poly(p, (9, 13), (16, 13))
        _poly(p, (9, 17), (14, 17))
    elif name == "generate":
        _poly(p, (6, 3), (14, 3), (19, 8), (19, 21), (6, 21), closed=True)
        _poly(p, (14, 3), (14, 8), (19, 8))
        _poly(p, (12.5, 11), (12.5, 18))
        _poly(p, (9.5, 15), (12.5, 18), (15.5, 15))
    elif name == "warning":
        _poly(p, (12, 3.5), (21.5, 20), (2.5, 20), closed=True)
        _poly(p, (12, 9.5), (12, 14))
        _dot(p, 12, 17, 1.2)
    elif name == "check":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        _poly(p, (8, 12.5), (11, 15.5), (16.5, 9.5))
    elif name == "info":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        _poly(p, (12, 11), (12, 16.5))
        _dot(p, 12, 7.8, 1.2)
    elif name == "minus":
        _poly(p, (6, 12), (18, 12))
    elif name == "plus":
        _poly(p, (6, 12), (18, 12))
        _poly(p, (12, 6), (12, 18))
    elif name == "open":
        _poly(p, (13.5, 4), (20, 4), (20, 10.5))
        _poly(p, (20, 4), (11, 13))
        _poly(p, (17, 14), (17, 20), (4, 20), (4, 7), (10, 7))
    elif name == "restore":
        p.drawArc(QRectF(4, 4, 16, 16), 150 * 16, -300 * 16)
        _poly(p, (5.1, 3.6), (5.1, 8), (9.5, 8))
    elif name == "palette":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        path = QPainterPath(QPointF(12, 3))
        path.arcTo(QRectF(3, 3, 18, 18), 90, 180)
        path.closeSubpath()
        pen = p.pen()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pen.color())
        p.drawPath(path)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)
    elif name == "storage":
        _poly(p, (4, 5), (20, 5), (20, 10), (4, 10), closed=True)
        _poly(p, (4, 14), (20, 14), (20, 19), (4, 19), closed=True)
        _dot(p, 7.5, 7.5, 1.1)
        _dot(p, 7.5, 16.5, 1.1)
    elif name == "clock":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        _poly(p, (12, 7), (12, 12), (15.5, 14))
    elif name == "undo":
        p.drawArc(QRectF(6, 7, 14, 12), 90 * 16, -180 * 16)
        _poly(p, (13, 7), (5, 7))
        _poly(p, (8, 4), (5, 7), (8, 10))
        _poly(p, (13, 19), (9, 19))
    elif name == "redo":
        p.drawArc(QRectF(4, 7, 14, 12), 90 * 16, 180 * 16)
        _poly(p, (11, 7), (19, 7))
        _poly(p, (16, 4), (19, 7), (16, 10))
        _poly(p, (11, 19), (15, 19))
    elif name == "copy":
        _poly(p, (9, 8), (19, 8), (19, 20), (9, 20), closed=True)
        _poly(p, (15, 8), (15, 4), (5, 4), (5, 16), (9, 16))
    elif name == "tag":
        _poly(p, (3, 3), (11, 3), (21, 13), (13, 21), (3, 11), closed=True)
        _dot(p, 7.5, 7.5, 1.4)
    elif name == "brush":
        _poly(p, (20, 3.5), (11, 12.5), (13.5, 15), (21.5, 5.5), closed=True)
        _poly(p, (10.5, 13.5), (6.5, 14.5), (5.5, 18), (3, 20.5), (9.5, 20.5), (12.5, 16), closed=True)
    elif name == "cube":
        _poly(p, (12, 3), (20, 7.5), (20, 16.5), (12, 21), (4, 16.5), (4, 7.5), closed=True)
        _poly(p, (4, 7.5), (12, 12), (20, 7.5))
        _poly(p, (12, 12), (12, 21))
    elif name == "layers":
        _poly(p, (12, 4), (21, 8.5), (12, 13), (3, 8.5), closed=True)
        _poly(p, (3, 12.5), (12, 17), (21, 12.5))
        _poly(p, (3, 16.5), (12, 21), (21, 16.5))
    elif name == "arrange":
        for x, y in ((4, 4), (13.5, 4), (4, 13.5), (13.5, 13.5)):
            p.drawRect(QRectF(x, y, 6.5, 6.5))
    elif name == "flat":
        _poly(p, (3, 20), (21, 20))
        _poly(p, (12, 3), (12, 12))
        _poly(p, (8.5, 8.5), (12, 12), (15.5, 8.5))
        _poly(p, (6, 16), (18, 16))
    elif name == "orient":
        _poly(p, (12, 6), (17, 8.8), (17, 14.6), (12, 17.4), (7, 14.6), (7, 8.8), closed=True)
        p.drawArc(QRectF(2.5, 2.5, 19, 19), 100 * 16, 70 * 16)
        p.drawArc(QRectF(2.5, 2.5, 19, 19), 280 * 16, 70 * 16)
    elif name == "rotate":
        p.drawArc(QRectF(4, 4, 16, 16), 60 * 16, 280 * 16)
        _poly(p, (16.5, 1.5), (16.2, 5.2), (20, 5.8))
    elif name == "trash":
        _poly(p, (4, 6.5), (20, 6.5))
        _poly(p, (9, 6.5), (9, 3.5), (15, 3.5), (15, 6.5))
        _poly(p, (6, 6.5), (7, 20.5), (17, 20.5), (18, 6.5))
    elif name == "mirror":
        _poly(p, (12, 3), (12, 21))
        _poly(p, (9, 7), (3, 17), (9, 17), closed=True)
        _poly(p, (15, 7), (21, 17), (15, 17), closed=True)
    elif name == "fit":
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            cx, cy = 12 - 8 * sx, 12 - 8 * sy
            _poly(p, (cx + 5 * sx, cy), (cx, cy), (cx, cy + 5 * sy))
        p.drawRect(QRectF(9, 9, 6, 6))
    elif name == "down":
        _poly(p, (7, 10), (12, 15), (17, 10))
    elif name == "new":
        _poly(p, (6, 3), (14, 3), (19, 8), (19, 21), (6, 21), closed=True)
        _poly(p, (12.5, 11), (12.5, 17))
        _poly(p, (9.5, 14), (15.5, 14))
    elif name == "edit":
        _poly(p, (4, 20), (5, 15.5), (16, 4.5), (19.5, 8), (8.5, 19), closed=True)
    elif name == "printer":                 # frame, nozzle and bed
        p.drawRoundedRect(QRectF(3.5, 3.5, 17, 17), 2, 2)
        _poly(p, (9.5, 7), (14.5, 7), (14.5, 9.5), (12, 12), (9.5, 9.5), closed=True)
        p.drawLine(QPointF(7, 16.5), QPointF(17, 16.5))
    elif name == "lab":                     # tension bar between two arrows
        _poly(p, (4, 8), (8, 8), (10, 10.5), (14, 10.5), (16, 8), (20, 8), (20, 16), (16, 16), (14, 13.5), (10, 13.5), (8, 16), (4, 16), closed=True)
    elif name == "bench":                   # squares, one of them ticked
        for x, y in ((3.5, 3.5), (13.5, 3.5), (3.5, 13.5)):
            p.drawRoundedRect(QRectF(x, y, 7, 7), 1.5, 1.5)
        _poly(p, (13.5, 17), (16, 19.8), (20.8, 13.8))
    elif name == "plan":                    # three axes and the corners tried
        _poly(p, (4, 8), (12, 4), (20, 8), (12, 12), closed=True)
        _poly(p, (4, 8), (4, 16), (12, 20), (20, 16), (20, 8))
        p.drawLine(QPointF(12, 12), QPointF(12, 20))
        for x, y in ((4, 16), (12, 4), (20, 16), (12, 12)):
            _dot(p, x, y, 1.9)
    elif name == "coins":
        p.drawEllipse(QRectF(3.5, 3.5, 17, 17))
        _poly(p, (15, 9), (13.5, 7.8), (11.5, 7.8), (9.6, 9.8), (9.6, 14.2), (11.5, 16.2), (13.5, 16.2), (15, 15))
        p.drawLine(QPointF(8, 12), QPointF(13, 12))
    elif name == "close":
        _poly(p, (6, 6), (18, 18))
        _poly(p, (18, 6), (6, 18))
    else:  # Unknown name: draw nothing rather than fail.
        return


def pixmap(name: str, color: str, size: int = 20) -> QPixmap:
    dpr = theme.screen_dpr()
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(dpr)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 24.0, size / 24.0)
    pen = QPen(QColor(color), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    _draw(name, p)
    p.end()
    return pm


def icon(name: str, role: str = "fg", size: int = 20) -> QIcon:
    """Theme-tinted icon.

    role: ``fg`` (default text color), ``muted``, ``on_fg`` (for filled
    buttons) or ``nav`` (muted when off, inverted when checked).
    """
    t = theme.tokens()
    normal = {"fg": t.fg, "muted": t.muted, "on_fg": t.bg, "nav": t.muted}.get(role, t.fg)
    ico = QIcon()
    ico.addPixmap(pixmap(name, normal, size), QIcon.Mode.Normal, QIcon.State.Off)
    ico.addPixmap(pixmap(name, t.outline if role != "on_fg" else t.muted, size),
                  QIcon.Mode.Disabled, QIcon.State.Off)
    if role == "nav":
        ico.addPixmap(pixmap(name, t.fg, size), QIcon.Mode.Active, QIcon.State.Off)
        ico.addPixmap(pixmap(name, t.bg, size), QIcon.Mode.Normal, QIcon.State.On)
        ico.addPixmap(pixmap(name, t.bg, size), QIcon.Mode.Active, QIcon.State.On)
    return ico


def tinted_image(path: str, color: str, height: int) -> QPixmap:
    """Load a black PNG (logo) and tint it with ``color`` at ``height`` px."""
    dpr = theme.screen_dpr()
    src = QImage(path)
    if src.isNull():
        return QPixmap()
    target_h = int(height * dpr)
    img = src.scaledToHeight(target_h, Qt.TransformationMode.SmoothTransformation)
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(img.rect(), QColor(color))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm


ICON_SIZE = QSize(20, 20)
