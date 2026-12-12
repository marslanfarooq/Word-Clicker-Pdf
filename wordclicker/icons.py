"""Small vector icons drawn with Qt (so no image files are needed)."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

INK = "#3a4350"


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
    return _make(lambda p, c: _poly(p, [(3, 6.5), (9, 6.5), (11, 9), (19, 9), (19, 18), (3, 18)], True))


def prev_icon():
    return _make(lambda p, c: _poly(p, [(13.5, 5), (7.5, 11), (13.5, 17)]))


def next_icon():
    return _make(lambda p, c: _poly(p, [(8.5, 5), (14.5, 11), (8.5, 17)]))


def up_icon():
    return _make(lambda p, c: _poly(p, [(5, 14), (11, 8), (17, 14)]))


def down_icon():
    return _make(lambda p, c: _poly(p, [(5, 8), (11, 14), (17, 8)]))


def minus_icon():
    return _make(lambda p, c: p.drawLine(QPointF(5.5, 11), QPointF(16.5, 11)))


def plus_icon():
    def d(p, c):
        p.drawLine(QPointF(5.5, 11), QPointF(16.5, 11)); p.drawLine(QPointF(11, 5.5), QPointF(11, 16.5))
    return _make(d)


def search_icon():
    def d(p, c):
        p.drawEllipse(QRectF(4, 4, 10, 10)); p.drawLine(QPointF(12.5, 12.5), QPointF(18, 18))
    return _make(d)


def moon_icon():
    def d(p, c):
        big = QPainterPath(); big.addEllipse(QRectF(4, 4, 14, 14))
        cut = QPainterPath(); cut.addEllipse(QRectF(8, 2, 13, 13))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(c); p.drawPath(big.subtracted(cut))
    return _make(d)


def gear_icon():
    def d(p, c):
        import math
        p.drawEllipse(QRectF(5.5, 5.5, 11, 11)); p.drawEllipse(QRectF(9, 9, 4, 4))
        p.setPen(QPen(QColor(INK), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        for k in range(8):
            a = k * math.pi / 4
            p.drawLine(QPointF(11 + 6.2 * math.cos(a), 11 + 6.2 * math.sin(a)),
                       QPointF(11 + 8.6 * math.cos(a), 11 + 8.6 * math.sin(a)))
    return _make(d)


def close_icon():
    def d(p, c):
        p.setPen(QPen(QColor("#7a8493"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7, 7), QPointF(15, 15)); p.drawLine(QPointF(15, 7), QPointF(7, 15))
    return _make(d, size=22)


def update_icon(color=INK):
    def d(p, c):
        p.drawLine(QPointF(11, 4.5), QPointF(11, 14)); _poly(p, [(6.5, 10), (11, 14.5), (15.5, 10)])
        p.drawLine(QPointF(5, 18), QPointF(17, 18))
    return _make(d, color)
