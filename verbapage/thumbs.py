"""First-page cover pictures of PDFs (cached on disk, so the next start is instant)."""
import hashlib, os

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap

from .store import data_dir
from .theme import PALETTE


def framed(pm, pad=4):
    """Page preview with a thin border and soft shadow so white pages stand out."""
    out = QPixmap(pm.width() + 2 * pad, pm.height() + 2 * pad)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(0, 0, 0, 26))
    p.drawRoundedRect(QRectF(1, 2.5, out.width() - 2, out.height() - 2.5), 4, 4)
    p.drawPixmap(pad, pad, pm)
    p.setPen(QColor(0, 0, 0, 70)); p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(pad - 1, pad - 1, pm.width() + 1, pm.height() + 1); p.end()
    return out


def plain_icon(pm):
    """Icon that looks the same when selected (no blue tint over the page preview)."""
    ic = QIcon(pm)
    for mode in (QIcon.Mode.Selected, QIcon.Mode.Active):
        ic.addPixmap(pm, mode)
    return ic


def first_page_icon(path, w=110):
    """Preview of a PDF's first page. Saved on disk, so the next start is instant."""
    from .library import ext_of, NATIVE
    if ext_of(path) not in NATIVE:                       # Word / slides: a labelled card instead of a page picture
        return placeholder_icon(w, ext_of(path).strip(".").upper())
    try:
        key = hashlib.sha1(("%s|%s|%d" % (path, os.path.getmtime(path), w)).encode()).hexdigest()[:16]
        cache = data_dir() / "thumbs"; cache.mkdir(exist_ok=True)
        f = cache / (key + ".png")
        pm = QPixmap(str(f)) if f.exists() else QPixmap()
        if pm.isNull():
            doc = fitz.open(path)
            if doc.needs_pass or doc.page_count == 0: raise ValueError
            page = doc[0]; sc = w / page.rect.width
            pix = page.get_pixmap(matrix=fitz.Matrix(sc, sc), alpha=False)
            img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
            doc.close(); pm = QPixmap.fromImage(img); pm.save(str(f), "PNG")
        return plain_icon(framed(pm))
    except Exception:
        ph = QPixmap(w, int(w * 1.3)); ph.fill(QColor(PALETTE["hover"])); return plain_icon(framed(ph))


def placeholder_icon(w=118, label=""):
    ph = QPixmap(w, int(w * 1.3)); ph.fill(QColor(PALETTE["hover"]))
    if label:
        from PySide6.QtGui import QFont
        p = QPainter(ph); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(PALETTE["teal"])); p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(w * 0.2, ph.height() * 0.38, w * 0.6, ph.height() * 0.2), 6, 6)
        f = QFont(); f.setBold(True); f.setPixelSize(max(12, int(w * 0.14))); p.setFont(f); p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(w * 0.2, ph.height() * 0.38, w * 0.6, ph.height() * 0.2), Qt.AlignmentFlag.AlignCenter, label[:5])
        p.end()
    return plain_icon(framed(ph))