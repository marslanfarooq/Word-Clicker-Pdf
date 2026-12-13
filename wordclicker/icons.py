"""Small vector icons drawn with Qt (so no image files are needed)."""
import math

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

INK = "#33415c"
BLUE = "#2f6fe4"
SOFT = "#cfe0ff"


def _make(draw, color=INK, size=22):
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    draw(p, QColor(color))
    p.end()
    return QIcon(pm)


def _poly(p, pts, closed=False):
    path = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        path.lineTo(x, y)
    if closed:
        path.closeSubpath()
    p.drawPath(path)


def open_icon():
    def d(p, c):
        p.setPen(QPen(QColor(BLUE), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor(SOFT))
        _poly(p, [(3, 5.5), (8.5, 5.5), (10.5, 8), (19, 8), (19, 17.5), (3, 17.5)], True)
        p.drawLine(QPointF(3, 10.5), QPointF(19, 10.5))
    return _make(d)


def prev_icon():
    return _make(lambda p, c: _poly(p, [(13.5, 5.5), (8, 11), (13.5, 16.5)]))


def next_icon():
    return _make(lambda p, c: _poly(p, [(8.5, 5.5), (14, 11), (8.5, 16.5)]))


def up_icon():
    return _make(lambda p, c: _poly(p, [(5.5, 13.5), (11, 8), (16.5, 13.5)]))


def down_icon():
    return _make(lambda p, c: _poly(p, [(5.5, 8.5), (11, 14), (16.5, 8.5)]))


def _glass(p):
    p.drawEllipse(QRectF(3.5, 3.5, 12, 12))
    p.drawLine(QPointF(14, 14), QPointF(18.5, 18.5))


def minus_icon():
    def d(p, c):
        _glass(p); p.drawLine(QPointF(6.5, 9.5), QPointF(12.5, 9.5))
    return _make(d)


def plus_icon():
    def d(p, c):
        _glass(p); p.drawLine(QPointF(6.5, 9.5), QPointF(12.5, 9.5)); p.drawLine(QPointF(9.5, 6.5), QPointF(9.5, 12.5))
    return _make(d)


def search_icon():
    return _make(lambda p, c: _glass(p))


def moon_icon():
    def d(p, c):
        big = QPainterPath(); big.addEllipse(QRectF(3.5, 3.5, 15, 15))
        cut = QPainterPath(); cut.addEllipse(QRectF(8, 1.5, 13, 13))
        p.setBrush(QColor(SOFT)); p.drawPath(big.subtracted(cut))
    return _make(d)


def gear_icon():
    def d(p, c):
        pts = []
        for k in range(8):
            for off, r in ((-15, 6.3), (-9, 8.5), (9, 8.5), (15, 6.3)):
                a = math.radians(k * 45 + off)
                pts.append((11 + r * math.cos(a), 11 + r * math.sin(a)))
        _poly(p, pts, True)
        p.drawEllipse(QRectF(8, 8, 6, 6))
    return _make(d)


def close_icon():
    def d(p, c):
        p.drawLine(QPointF(7, 7), QPointF(15, 15)); p.drawLine(QPointF(15, 7), QPointF(7, 15))
    return _make(d, "#7a8493")


def update_icon(color=INK):
    def d(p, c):
        box = QRectF(4, 4, 14, 14)
        p.drawArc(box, 25 * 16, 135 * 16); p.drawArc(box, 205 * 16, 135 * 16)
        _poly(p, [(17.8, 4.2), (17.4, 8.2), (13.4, 7.8)])
        _poly(p, [(4.2, 17.8), (4.6, 13.8), (8.6, 14.2)])
    return _make(d, color)


def pages_icon():
    def d(p, c):
        _poly(p, [(5, 3.5), (13, 3.5), (17, 7.5), (17, 18.5), (5, 18.5)], True)
        _poly(p, [(13, 3.5), (13, 7.5), (17, 7.5)])
    return _make(d)


def words_icon():
    def d(p, c):
        p.setBrush(QColor(SOFT))
        _poly(p, [(6, 3.5), (16, 3.5), (16, 18.5), (11, 15), (6, 18.5)], True)
    return _make(d)


def notes_icon():
    def d(p, c):
        _poly(p, [(4, 4), (18, 4), (18, 13), (13, 18), (4, 18)], True)
        _poly(p, [(18, 13), (13, 13), (13, 18)])
        p.drawLine(QPointF(7.5, 8.5), QPointF(14.5, 8.5))
    return _make(d)


def float_icon():
    def d(p, c):
        _poly(p, [(9, 5), (5, 5), (5, 17), (17, 17), (17, 13)])
        _poly(p, [(12, 4.5), (17.5, 4.5), (17.5, 10)])
        p.drawLine(QPointF(17, 5), QPointF(10.5, 11.5))
    return _make(d)