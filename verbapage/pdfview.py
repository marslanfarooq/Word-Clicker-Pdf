"""The PDF page viewer: drawing pages, selecting words, highlights, sticky notes, search."""
import bisect, re, time
from collections import OrderedDict

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

from PySide6.QtCore import Qt, Signal, QPointF, QRectF, QRect, QPoint
from PySide6.QtGui import QPainter, QColor, QImage, QCursor
from PySide6.QtWidgets import (QAbstractScrollArea, QMenu, QFrame, QHBoxLayout, QToolButton, QApplication,
                               QDialog, QVBoxLayout, QPlainTextEdit, QLabel, QPushButton)

GAP = 14
from .theme import PALETTE
BG = PALETTE["pdf_bg"]
COLORS = {"Yellow": "#ffe14a", "Green": "#5ed486", "Blue": "#6aa9ff", "Pink": "#ff7ab8"}
SENT_END = re.compile(r"[.!?][\"')\]”’]*$")
NOTE_W, NOTE_H = 22, 20


def clean_word(w):
    w = re.sub(r"^\W+|\W+$", "", w)
    return re.sub(r"['’]s$", "", w)


class NoteDialog(QDialog):
    """Edit a sticky note. self.action is 'save', 'delete' or None."""
    def __init__(self, note, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sticky note")
        self.setMinimumWidth(380)
        self.action = None
        self.color = note.get("color", COLORS["Yellow"])
        lay = QVBoxLayout(self)
        if note.get("quote"):
            q = QLabel("“" + note["quote"][:160] + ("…" if len(note["quote"]) > 160 else "") + "”")
            q.setWordWrap(True); q.setStyleSheet("color:#666;font-style:italic")
            lay.addWidget(q)
        self.edit = QPlainTextEdit(note.get("text", ""))
        self.edit.setPlaceholderText("Write your note here…")
        self.edit.setMinimumHeight(110)
        lay.addWidget(self.edit)
        row = QHBoxLayout()
        for name, c in COLORS.items():
            b = QPushButton(); b.setFixedSize(22, 22); b.setToolTip(name)
            b.setStyleSheet("background:%s;border:1px solid #888;border-radius:11px" % c)
            b.clicked.connect(lambda _=False, c=c: setattr(self, "color", c))
            row.addWidget(b)
        row.addStretch()
        d = QPushButton("Delete"); d.clicked.connect(lambda: self._done("delete"))
        s = QPushButton("Save"); s.setDefault(True); s.clicked.connect(lambda: self._done("save"))
        row.addWidget(d); row.addWidget(s)
        lay.addLayout(row)

    def _done(self, a):
        self.action = a
        self.accept()

    def text(self):
        return self.edit.toPlainText().strip()


class SelBar(QFrame):
    """Small floating bar that appears over selected text."""
    highlight = Signal(str); note = Signal(); lookup = Signal(); explain = Signal(); copy = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("selbar")
        self.setStyleSheet("#selbar{background:%s;border-radius:10px}" % PALETTE["primary"] + ""
                           "#selbar QToolButton{color:#ffffff;padding:6px 11px;border:0;border-radius:7px;font-weight:500}"
                           "#selbar QToolButton:hover{background:%s}" % PALETTE["primary_hover"] + "#selbar QToolButton::menu-indicator{width:0}")
        lay = QHBoxLayout(self); lay.setContentsMargins(4, 3, 4, 3); lay.setSpacing(2)
        hb = QToolButton(); hb.setText("Highlight ▾"); hb.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        m = QMenu(hb)
        for n, c in COLORS.items():
            m.addAction(n).triggered.connect(lambda _=False, c=c: self.highlight.emit(c))
        hb.setMenu(m); lay.addWidget(hb)
        self.btn_lookup = self._btn(lay, "Look up", self.lookup)
        self.btn_explain = self._btn(lay, "Explain", self.explain)
        self._btn(lay, "Note", self.note)
        self._btn(lay, "Copy", self.copy)
        self.hide()

    def _btn(self, lay, text, sig):
        b = QToolButton(); b.setText(text); b.clicked.connect(lambda: sig.emit()); lay.addWidget(b); return b


class PageView(QAbstractScrollArea):
    lookupRequested = Signal(dict)      # {"word","sentence","paragraph","page"}
    explainRequested = Signal(dict)
    saveWordRequested = Signal(dict)
    annotationsChanged = Signal()
    pageChanged = Signal(int, int)      # current (0-based), total
    zoomChanged = Signal(float)

    def __init__(self, doc, path, docid, store, parent=None):
        super().__init__(parent)
        self.doc, self.path, self.docid, self.store = doc, path, docid, store
        self.sizes = [(p.rect.width, p.rect.height) for p in doc]
        self.zoom, self.fit_mode, self.night = 1.0, None, False
        self.tops, self.total_h, self.max_w = [], 0, 1
        self._cache, self._words, self.thumb_cache = OrderedDict(), {}, {}
        self.anchor = self.cur = None
        self._sel_active = self._drag = self._moved = False
        self._press_pos = QPoint()
        self.hits, self.hit_i, self._last_page = [], -1, -1
        self.hls = store.ann("highlights", docid)
        self.notes = store.ann("notes", docid)
        self.viewport().setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.verticalScrollBar().valueChanged.connect(self._scrolled)
        self.horizontalScrollBar().valueChanged.connect(lambda _: self.viewport().update())
        self.selbar = SelBar(self.viewport())
        self.selbar.highlight.connect(self.highlight_selection)
        self.selbar.note.connect(self.add_note_at_selection)
        self.selbar.copy.connect(self.copy_selection)
        self.selbar.lookup.connect(self._bar_lookup)
        self.selbar.explain.connect(self._bar_explain)
        self._relayout()

    # ---------- layout ----------
    def _relayout(self):
        z, y, self.tops = self.zoom, GAP, []
        for _, h in self.sizes:
            self.tops.append(y); y += h * z + GAP
        self.total_h = y
        self.max_w = max(w for w, _ in self.sizes) * z + 2 * GAP
        vp = self.viewport()
        vs, hs = self.verticalScrollBar(), self.horizontalScrollBar()
        vs.setRange(0, max(0, int(self.total_h - vp.height()))); vs.setPageStep(vp.height()); vs.setSingleStep(60)
        hs.setRange(0, max(0, int(self.max_w - vp.width()))); hs.setPageStep(vp.width()); hs.setSingleStep(40)
        vp.update()

    def _apply_fit(self):
        vp = self.viewport()
        if self.fit_mode == "width":
            self.zoom = max(0.2, (vp.width() - 2 * GAP) / max(w for w, _ in self.sizes))
        elif self.fit_mode == "page":
            w, h = self.sizes[max(0, self.current_page())]
            self.zoom = max(0.2, min((vp.width() - 2 * GAP) / w, (vp.height() - 2 * GAP) / h))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.fit_mode:
            self._apply_fit()
        self._relayout()
        self.zoomChanged.emit(self.zoom)

    def set_zoom(self, z, mode=None):
        vs = self.verticalScrollBar()
        ratio = (vs.value() + self.viewport().height() / 2) / max(1, self.total_h)
        self.fit_mode = mode
        if mode:
            self._apply_fit()
        else:
            self.zoom = max(0.2, min(6.0, z))
        self._cache.clear()
        self._relayout()
        vs.setValue(int(ratio * self.total_h - self.viewport().height() / 2))
        self.selbar.hide()
        self.zoomChanged.emit(self.zoom)

    def set_night(self, on):
        self.night = on; self._cache.clear(); self.viewport().update()

    def _page_x(self, pno):
        cw = max(self.max_w, self.viewport().width())
        return (cw - self.sizes[pno][0] * self.zoom) / 2 - self.horizontalScrollBar().value()

    def _page_rect(self, pno):
        w, h = self.sizes[pno]
        return QRectF(self._page_x(pno), self.tops[pno] - self.verticalScrollBar().value(), w * self.zoom, h * self.zoom)

    def _visible(self):
        v, h, n = self.verticalScrollBar().value(), self.viewport().height(), len(self.tops)
        i, out = max(0, bisect.bisect_right(self.tops, v) - 1), []
        while i < n and self.tops[i] - v < h:
            out.append(i); i += 1
        return out

    def current_page(self):
        v = self.verticalScrollBar().value() + self.viewport().height() * 0.3
        return max(0, bisect.bisect_right(self.tops, v) - 1)

    def _scrolled(self, _):
        self.selbar.hide(); self.viewport().update()
        p = self.current_page()
        if p != self._last_page:
            self._last_page = p; self.pageChanged.emit(p, len(self.sizes))

    def scroll_to(self, pno, y_pt=0.0):
        pno = max(0, min(len(self.sizes) - 1, pno))
        self.verticalScrollBar().setValue(int(self.tops[pno] + y_pt * self.zoom - 60))

    def goto_page(self, pno):
        self.scroll_to(pno)

    def restore(self, last):
        """Open at the saved place. A document never seen before opens 'fit width', so the page fills the window."""
        if last and last.get("fit") == "page":
            self.set_zoom(1.0, "page")
        elif last and last.get("fit") is None and last.get("zoom") and "fit" in last:
            self.set_zoom(last["zoom"])
        else:
            self.set_zoom(1.0, "width")
        if last:
            self.scroll_to(last.get("page", 0))

    # ---------- rendering ----------
    def _pix(self, pno):
        dpr = self.devicePixelRatioF()
        key = (pno, round(self.zoom * dpr, 3))
        if key in self._cache:
            self._cache.move_to_end(key); return self._cache[key]
        s = key[1]
        pm = self.doc[pno].get_pixmap(matrix=fitz.Matrix(s, s), alpha=False)
        img = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888).copy()
        if self.night:
            img.invertPixels()
        img.setDevicePixelRatio(dpr)
        self._cache[key] = img
        while len(self._cache) > 18:
            self._cache.popitem(last=False)
        return img

    def _r(self, pno, x0, y0, x1, y1):
        pr, z = self._page_rect(pno), self.zoom
        return QRectF(pr.x() + x0 * z, pr.y() + y0 * z, (x1 - x0) * z, (y1 - y0) * z)

    def paintEvent(self, e):
        p = QPainter(self.viewport())
        p.fillRect(self.viewport().rect(), QColor(BG))
        sel = self._sel_rects()
        for pno in self._visible():
            r = self._page_rect(pno)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(0, 0, 0, 13))
            for k in range(1, 7):                       # soft drop shadow
                p.drawRoundedRect(r.adjusted(-k, -k + 4, k, k + 4), 3, 3)
            p.drawImage(QPointF(round(r.x()), round(r.y())), self._pix(pno))
            p.setPen(QColor(0, 0, 0, 70)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRect(r)
            for h in self.hls:
                if h["p"] == pno:
                    c = QColor(h["color"]); c.setAlpha(105)
                    for q in h["rects"]:
                        p.fillRect(self._r(pno, *q), c)
            for i, (hp, *q) in enumerate(self.hits):
                if hp == pno:
                    c = QColor("#ff8a00"); c.setAlpha(190 if i == self.hit_i else 95)
                    p.fillRect(self._r(pno, *q), c)
            for q in sel.get(pno, []):
                p.fillRect(self._r(pno, *q), QColor(31, 166, 160, 95))
            for n in self.notes:
                if n["p"] == pno:
                    nr = self._note_rect(n)
                    p.setPen(QColor(0, 0, 0, 120)); p.setBrush(QColor(n["color"])); p.drawRoundedRect(nr, 4, 4)
                    p.setPen(QColor(0, 0, 0, 150))
                    for k in range(3):
                        y = nr.y() + 6 + k * 4.5
                        p.drawLine(QPointF(nr.x() + 5, y), QPointF(nr.right() - 5, y))
        p.end()

    def thumbnail(self, pno, width=120):
        """Small QPixmap of a page (used by the Pages sidebar)."""
        sc = width / self.sizes[pno][0]
        pm = self.doc[pno].get_pixmap(matrix=fitz.Matrix(sc, sc), alpha=False)
        from PySide6.QtGui import QPixmap
        return QPixmap.fromImage(QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888).copy())

    # ---------- text / words ----------
    def words(self, pno):
        w = self._words.get(pno)
        if w is None:
            try:
                page = self.doc[pno]
                raw = page.get_text("words")
                if page.rotation:
                    out = []
                    for x0, y0, x1, y1, t, b, l, n in raw:
                        r = fitz.Rect(x0, y0, x1, y1) * page.rotation_matrix
                        r.normalize()
                        out.append((r.x0, r.y0, r.x1, r.y1, t, b, l, n))
                    raw = out
                w = raw
            except Exception:
                w = []
            self._words[pno] = w
        return w

    def _locate(self, pos, clamp=False):
        """viewport position -> (page, x_pt, y_pt)"""
        best = None
        for pno in self._visible():
            r = self._page_rect(pno)
            if clamp:
                if pos.y() <= r.bottom() + GAP / 2 or pno == self._visible()[-1]:
                    best = pno; break
            elif r.contains(QPointF(pos)):
                best = pno; break
        if best is None:
            return None
        r = self._page_rect(best)
        return best, (pos.x() - r.x()) / self.zoom, (pos.y() - r.y()) / self.zoom

    def _nearest(self, pno, x, y, maxd):
        best, bd = None, maxd
        for i, w in enumerate(self.words(pno)):
            dx = max(w[0] - x, 0, x - w[2]); dy = max(w[1] - y, 0, y - w[3])
            d = (dx * dx + dy * dy) ** 0.5
            if d < bd or (d == bd == 0):
                best, bd = i, d
                if d == 0: break
        return best

    def context(self, pno, idx):
        ws = self.words(pno); w = ws[idx]
        blk = [i for i, x in enumerate(ws) if x[5] == w[5]]
        toks, pos = [ws[i][4] for i in blk], blk.index(idx)
        a = b = pos
        while a > 0 and not SENT_END.search(toks[a - 1]): a -= 1
        while b < len(toks) - 1 and not SENT_END.search(toks[b]): b += 1
        return {"word": clean_word(w[4]), "sentence": " ".join(toks[a:b + 1]),
                "paragraph": " ".join(toks), "page": pno + 1}

    # ---------- selection ----------
    def _sel_range(self):
        if not (self._sel_active and self.anchor and self.cur):
            return None
        a, b = sorted([self.anchor, self.cur])
        return a, b

    def _sel_items(self):
        r = self._sel_range()
        if not r: return []
        (p1, i1), (p2, i2) = r
        out = []
        for p in range(p1, p2 + 1):
            n = len(self.words(p))
            lo = i1 if p == p1 else 0
            hi = i2 if p == p2 else n - 1
            out += [(p, i) for i in range(lo, hi + 1)]
            if len(out) > 5000: break
        return out

    def selected_text(self):
        return " ".join(self.words(p)[i][4] for p, i in self._sel_items())

    def _sel_rects(self):
        groups = OrderedDict()
        for p, i in self._sel_items():
            w = self.words(p)[i]
            k = (p, w[5], w[6]); g = groups.get(k)
            groups[k] = [min(g[0], w[0]), min(g[1], w[1]), max(g[2], w[2]), max(g[3], w[3])] if g else list(w[:4])
        out = {}
        for (p, _, _), q in groups.items():
            out.setdefault(p, []).append(tuple(q))
        return out

    def clear_selection(self):
        self.anchor = self.cur = None; self._sel_active = False
        self.selbar.hide(); self.viewport().update()

    def copy_selection(self):
        t = self.selected_text()
        if t: QApplication.clipboard().setText(t)

    def _show_selbar(self):
        rects = self._sel_rects()
        if not rects:
            self.selbar.hide(); return
        p = max(rects); q = rects[p][-1]
        r = self._r(p, *q)
        single = len(self._sel_items()) == 1
        self.selbar.btn_lookup.setVisible(single); self.selbar.btn_explain.setVisible(True)
        self.selbar.adjustSize()
        x = min(max(4, r.center().x() - self.selbar.width() / 2), self.viewport().width() - self.selbar.width() - 4)
        y = r.top() - self.selbar.height() - 6
        if y < 4: y = r.bottom() + 8
        self.selbar.move(int(x), int(min(y, self.viewport().height() - self.selbar.height() - 4)))
        self.selbar.show(); self.selbar.raise_()

    def _sel_context(self):
        items = self._sel_items()
        if not items: return None
        ctx = self.context(*items[0])
        if len(items) == 1:
            return ctx
        return {"word": "", "sentence": self.selected_text(), "paragraph": ctx["paragraph"],
                "page": items[0][0] + 1, "selection": True}

    def _bar_lookup(self):
        c = self._sel_context()
        if c: self.lookupRequested.emit(c)

    def _bar_explain(self):
        c = self._sel_context()
        if c: self.explainRequested.emit(c)

    # ---------- highlights & notes ----------
    def highlight_selection(self, color):
        rects = self._sel_rects()
        if not rects: return
        text = self.selected_text()
        for p, qs in rects.items():
            self.hls.append({"id": self.store.new_id(), "p": p, "rects": [list(q) for q in qs],
                             "color": color, "text": text if p == min(rects) else ""})
        self.store.save(); self.clear_selection(); self.annotationsChanged.emit()

    def remove_highlight(self, hid):
        self.hls[:] = [h for h in self.hls if h["id"] != hid]
        self.store.save(); self.viewport().update(); self.annotationsChanged.emit()

    def _hl_at(self, pno, x, y):
        for h in self.hls:
            if h["p"] == pno and any(q[0] <= x <= q[2] and q[1] <= y <= q[3] for q in h["rects"]):
                return h

    def _note_rect(self, n):
        pr = self._page_rect(n["p"])
        return QRectF(pr.x() + n["x"] * self.zoom, pr.y() + n["y"] * self.zoom, NOTE_W, NOTE_H)

    def _note_at(self, pos):
        for n in self.notes:
            if self._note_rect(n).contains(QPointF(pos)):
                return n

    def add_note_at_selection(self):
        items = self._sel_items()
        if not items: return
        p, i = items[0]; w = self.words(p)[i]
        self._new_note(p, w[0], max(0, w[1] - 4), self.selected_text())
        self.clear_selection()

    def _new_note(self, pno, x, y, quote=""):
        n = {"id": self.store.new_id(), "p": pno, "x": x, "y": y, "text": "", "color": COLORS["Yellow"],
             "quote": quote, "time": time.time()}
        d = NoteDialog(n, self.window())
        if d.exec() and d.action == "save" and d.text():
            n["text"], n["color"] = d.text(), d.color
            self.notes.append(n); self.store.save(); self.viewport().update(); self.annotationsChanged.emit()

    def edit_note(self, n):
        d = NoteDialog(n, self.window())
        if d.exec():
            if d.action == "delete":
                self.notes[:] = [x for x in self.notes if x["id"] != n["id"]]
            elif d.action == "save":
                n["text"], n["color"] = d.text(), d.color
            self.store.save(); self.viewport().update(); self.annotationsChanged.emit()

    # ---------- search ----------
    def find(self, text):
        self.hits, self.hit_i = [], -1
        if text.strip():
            for pno in range(len(self.sizes)):
                page = self.doc[pno]
                try:
                    for r in page.search_for(text):
                        if page.rotation:
                            r = fitz.Rect(r) * page.rotation_matrix; r.normalize()
                        self.hits.append((pno, r.x0, r.y0, r.x1, r.y1))
                except Exception:
                    pass
                if len(self.hits) >= 800: break
        if self.hits:
            self.hit_i = next((i for i, h in enumerate(self.hits) if h[0] >= self.current_page()), 0)
            self._show_hit()
        self.viewport().update()
        return len(self.hits)

    def find_step(self, d):
        if self.hits:
            self.hit_i = (self.hit_i + d) % len(self.hits); self._show_hit(); self.viewport().update()
        return self.hit_i + 1, len(self.hits)

    def _show_hit(self):
        p, x0, y0, x1, y1 = self.hits[self.hit_i]
        r = self._r(p, x0, y0, x1, y1)
        if r.top() < 40 or r.bottom() > self.viewport().height() - 40:
            self.scroll_to(p, y0 - 120 / self.zoom)

    # ---------- mouse & keys ----------
    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton: return
        self.setFocus(); self.selbar.hide()
        pos = e.position().toPoint()
        n = self._note_at(pos)
        if n:
            self.edit_note(n); return
        self._press_pos, self._moved, self._drag = pos, False, False
        loc = self._locate(pos)
        if loc:
            idx = self._nearest(loc[0], loc[1], loc[2], 14)
            if idx is not None:
                self.anchor = self.cur = (loc[0], idx); self._drag = True
                return
        self.anchor = self.cur = None; self._sel_active = False; self.viewport().update()

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        if self._drag and (e.buttons() & Qt.MouseButton.LeftButton):
            if not self._moved and (pos - self._press_pos).manhattanLength() < 4: return
            self._moved = self._sel_active = True
            vs = self.verticalScrollBar()
            if pos.y() < 0: vs.setValue(vs.value() - 30)
            elif pos.y() > self.viewport().height(): vs.setValue(vs.value() + 30)
            loc = self._locate(pos, clamp=True)
            if loc:
                idx = self._nearest(loc[0], loc[1], loc[2], 1e9)
                if idx is not None: self.cur = (loc[0], idx)
            self.viewport().update()
            return
        loc = self._locate(pos)
        if self._note_at(pos):
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        elif loc and self._nearest(loc[0], loc[1], loc[2], 2) is not None:
            self.viewport().setCursor(Qt.CursorShape.IBeamCursor)
        else:
            self.viewport().setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if self._drag and self._moved:
            self._show_selbar()
        elif self._drag:
            self.anchor = self.cur = None; self._sel_active = False; self.viewport().update()
        self._drag = False

    def mouseDoubleClickEvent(self, e):
        loc = self._locate(e.position().toPoint())
        if not loc: return
        idx = self._nearest(loc[0], loc[1], loc[2], 4)
        if idx is None: return
        self.anchor = self.cur = (loc[0], idx); self._sel_active = True
        self.viewport().update(); self._show_selbar()
        self.lookupRequested.emit(self.context(loc[0], idx))

    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.zoom * (1.1 ** (e.angleDelta().y() / 120)))
            e.accept()
        else:
            super().wheelEvent(e)

    def keyPressEvent(self, e):
        vs, k = self.verticalScrollBar(), e.key()
        page = int(self.viewport().height() * 0.9)
        if k in (Qt.Key.Key_PageDown, Qt.Key.Key_Space): vs.setValue(vs.value() + page)
        elif k == Qt.Key.Key_PageUp: vs.setValue(vs.value() - page)
        elif k == Qt.Key.Key_Home: vs.setValue(0)
        elif k == Qt.Key.Key_End: vs.setValue(vs.maximum())
        elif k == Qt.Key.Key_Escape: self.clear_selection(); self.hits = []; self.viewport().update()
        elif k == Qt.Key.Key_C and e.modifiers() & Qt.KeyboardModifier.ControlModifier: self.copy_selection()
        else: super().keyPressEvent(e)

    def contextMenuEvent(self, e):
        pos = e.pos(); loc = self._locate(pos)
        m = QMenu(self)
        widx = self._nearest(loc[0], loc[1], loc[2], 3) if loc else None
        items = self._sel_items()
        if items:
            m.addAction("Copy").triggered.connect(self.copy_selection)
        target = None
        if len(items) == 1: target = self.context(*items[0])
        elif not items and widx is not None: target = self.context(loc[0], widx)
        if target and target["word"]:
            m.addAction("Look up “%s”" % target["word"]).triggered.connect(lambda: self.lookupRequested.emit(target))
            m.addAction("Save word “%s”" % target["word"]).triggered.connect(lambda: self.saveWordRequested.emit(target))
            m.addAction("Explain this sentence").triggered.connect(lambda: self.explainRequested.emit(target))
        if len(items) > 1:
            m.addAction("Explain selection").triggered.connect(self._bar_explain)
        if items:
            m.addSeparator()
            hm = m.addMenu("Highlight")
            for n, c in COLORS.items():
                hm.addAction(n).triggered.connect(lambda _=False, c=c: self.highlight_selection(c))
            m.addAction("Add note to selection").triggered.connect(self.add_note_at_selection)
        elif loc:
            m.addSeparator()
            m.addAction("Add note here").triggered.connect(lambda: self._new_note(loc[0], loc[1], loc[2]))
        if loc:
            h = self._hl_at(*loc)
            if h: m.addAction("Remove highlight").triggered.connect(lambda: self.remove_highlight(h["id"]))
        if not m.isEmpty():
            m.exec(e.globalPos())

    # ---------- for the side lists ----------
    def annotation_items(self):
        out = [("Highlight", h["id"], h["p"], h.get("text", ""), h["color"], h["rects"][0][1]) for h in self.hls if h.get("text")]
        out += [("Note", n["id"], n["p"], n["text"], n["color"], n["y"]) for n in self.notes]
        return sorted(out, key=lambda a: (a[2], a[5]))

    def delete_annotation(self, kind, aid):
        if kind == "Note": self.notes[:] = [n for n in self.notes if n["id"] != aid]
        else: self.hls[:] = [h for h in self.hls if h["id"] != aid]
        self.store.save(); self.viewport().update(); self.annotationsChanged.emit()