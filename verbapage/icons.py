"""Small vector icons drawn with Qt (so no image files are needed)."""
import math

from PySide6.QtCore import QByteArray, Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtSvg import QSvgRenderer

from .theme import PALETTE
INK = PALETTE["text"]      # icon colour (follows the theme in theme.py)
BLUE = PALETTE["teal"]     # accent colour of the icons
SOFT = PALETTE["soft"]     # light fill inside icons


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
    return _make(d, "#7a82a0")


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


def folder_icon(color=INK):
    def d(p, c):
        p.setBrush(QColor(SOFT))
        _poly(p, [(3, 6), (9, 6), (11, 8), (19, 8), (19, 17.5), (3, 17.5)], True)
    return _make(d, color)


def library_icon(color=INK):
    """Three books standing on a shelf."""
    def d(p, c):
        p.setBrush(QColor(SOFT))
        p.drawRoundedRect(QRectF(3.5, 5, 4, 12.5), 1, 1)
        p.drawRoundedRect(QRectF(8.5, 3.5, 4, 14), 1, 1)
        _poly(p, [(14, 6.5), (17.2, 5.7), (19.8, 16.3), (16.6, 17.2)], True)
    return _make(d, color)


def collection_icon(color=INK):
    """A tag: used for the user's own collections."""
    def d(p, c):
        p.setBrush(QColor(SOFT))
        _poly(p, [(4, 4.5), (11.5, 4.5), (18.5, 11.5), (11.5, 18.5), (4, 11)], True)
        p.drawEllipse(QRectF(6.6, 7, 2.2, 2.2))
    return _make(d, color)


def files_search_icon(color=INK):
    """A page with a magnifier: the global file search."""
    def d(p, c):
        _poly(p, [(11, 18.5), (4.5, 18.5), (4.5, 3.5), (12, 3.5), (15.5, 7)])
        _poly(p, [(12, 3.5), (12, 7), (15.5, 7)])
        p.setPen(QPen(QColor(BLUE), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawEllipse(QRectF(10.5, 11, 6, 6))
        p.drawLine(QPointF(15.2, 15.7), QPointF(19, 19.5))
    return _make(d, color)


def add_folder_icon(color=INK):
    def d(p, c):
        _poly(p, [(3, 6), (9, 6), (11, 8), (19, 8), (19, 17.5), (3, 17.5)], True)
        p.setPen(QPen(QColor(BLUE), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(11, 10.8), QPointF(11, 15.2)); p.drawLine(QPointF(8.8, 13), QPointF(13.2, 13))
    return _make(d, color)


def refresh_icon(color=INK):
    return update_icon(color)


# The official GitHub mark (16x16 path), drawn from SVG text so no image file is needed.
_GH = ("M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94"
       "-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07"
       "-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 "
       "1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54"
       ".73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z")


def github_pixmap(color=INK, size=20):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="%s" fill-rule="evenodd" d="%s"/></svg>'
           % (color, _GH))
    pm = QPixmap(size * 2, size * 2); pm.setDevicePixelRatio(2); pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size, size)); p.end()
    return pm


def github_icon(color=INK, size=20):
    return QIcon(github_pixmap(color, size))