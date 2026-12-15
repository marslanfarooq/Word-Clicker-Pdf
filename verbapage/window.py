"""Main window: tabs, toolbar, library, dictionary panel, saved words and notes lists, settings, updates."""
import hashlib, html, os, re, signal, sys, threading, time

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from PySide6.QtCore import Qt, QObject, Signal, QUrl, QTimer, QSize, QRectF
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QImage, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QMainWindow, QTabWidget, QToolBar, QLineEdit, QLabel, QComboBox,
                               QDockWidget, QListWidget, QListWidgetItem, QWidget, QVBoxLayout, QHBoxLayout,
                               QPushButton, QTextBrowser, QTabBar, QFileDialog, QMessageBox, QInputDialog,
                               QDialog, QFormLayout, QStackedWidget, QMenu, QSizePolicy, QFrame, QToolButton,
                               QCheckBox, QProgressDialog)

from . import __version__, icons, library, lookup, updater
from .librarypage import LibraryPage, SearchDialog
from .theme import MUTED, FAINT, NAVY, PALETTE, QSS, PANEL_CSS, SERIF, TEAL_D
from .pdfview import PageView
from .thumbs import first_page_icon, framed, placeholder_icon, plain_icon
from .store import Store, data_dir, doc_id
from .updatedialog import UpdateDialog

LANGS = ["simple English", "English", "Urdu", "Hindi", "Arabic", "Spanish", "French", "German", "Chinese", "Turkish", "Bengali"]


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


# colours of the explanation cards: (side bar and bold text, light background)
CARD = {"short": ("#0f766e", "#e6f6f4"), "steps": ("#16a34a", "#f0fbf3"),
        "example": ("#d97706", "#fff7e6"), "remember": ("#2563eb", "#eef4ff")}


def _card(inner, kind):
    bar, bg = CARD[kind]
    return ('<table width="100%%" cellspacing="0" cellpadding="0"><tr><td width="6" bgcolor="%s"></td>'
            '<td bgcolor="%s" style="padding:9px 12px 9px 12px">%s</td></tr></table>'
            '<div style="font-size:5px">&nbsp;</div>' % (bar, bg, inner))


def md_html(t):
    """AI answer -> readable cards: every point gets a coloured side bar, and **bold** text uses the same colour."""
    out, kind = [], "steps"
    heads = (("in short", "short", "IN SHORT"), ("explained", "steps", "EXPLAINED STEP BY STEP"),
             ("step", "steps", "EXPLAINED STEP BY STEP"), ("example", "example", "EXAMPLE"), ("remember", "remember", "REMEMBER"))
    def bold(x, k): return re.sub(r"\*\*(.+?)\*\*", r'<b style="color:%s">\1</b>' % CARD[k][0], x)
    def heading(label, k):
        out.append('<p style="margin-top:10px;margin-bottom:5px"><span style="color:%s;font-weight:700;font-size:9pt">%s</span></p>' % (CARD[k][0], label))
    for line in html.escape(t).splitlines():
        s = line.strip()
        if not s: continue
        m = re.match(r"^\*\*(.+?)\*\*:?\s*(.*)$", s)
        if m and not re.match(r"^[-*•]\s", s):
            title = m.group(1).strip().rstrip(":").lower()
            hit = next((h for h in heads if title.startswith(h[0])), None)
            if hit:
                kind = hit[1]; heading(hit[2], kind)
                if m.group(2).strip(): out.append(_card(bold(m.group(2).strip(), kind).replace("**", ""), kind))
                continue
        if re.match(r"^[-*•]\s+", s):
            out.append(_card(bold(re.sub(r"^[-*•]\s+", "", s), kind), kind))
        else:
            out.append("<p>%s</p>" % bold(s, kind))
    return "".join(out)


class Bridge(QObject):
    """Lets a background thread hand results to the window (slots run on the GUI thread)."""
    done = Signal(int, object)
    progress = Signal(int, int)


def run_async(bridge, token, fn, *args):
    def work():
        try:
            r = fn(*args)
        except Exception as e:      # never crash the app from a worker
            r = {"error": str(e)}
        bridge.done.emit(token, r)
    threading.Thread(target=work, daemon=True).start()


class SettingsDialog(QDialog):
    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Settings"); self.setMinimumWidth(460)
        f = QFormLayout(self)
        info = QLabel('AI explanations are optional. Get a <b>free</b> Gemini key at '
                      '<a href="https://aistudio.google.com/apikey">aistudio.google.com/apikey</a> and paste it below. '
                      'Keys stay on this computer.')
        info.setWordWrap(True); info.setOpenExternalLinks(True)
        f.addRow(info)
        f.setContentsMargins(20, 18, 20, 18); f.setVerticalSpacing(10)
        self.provider = QComboBox(); self.provider.addItems(["Gemini (free key)", "Claude"])
        self.provider.setCurrentIndex(1 if store.setting("provider") == "claude" else 0)
        self.gkey = self._line("geminiKey", True); self.gmodel = self._line("geminiModel")
        self.ckey = self._line("claudeKey", True); self.cmodel = self._line("claudeModel")
        self.lang = QComboBox(); self.lang.setEditable(True); self.lang.addItems(LANGS)
        self.lang.setCurrentText(store.setting("lang"))
        for label, w in [("AI provider", self.provider), ("Gemini key", self.gkey), ("Gemini model\n(recommended: gemini-3.5-flash-lite)", self.gmodel),
                         ("Claude key", self.ckey), ("Claude model", self.cmodel), ("Explain in", self.lang)]:
            f.addRow(label, w)
        self.auto = QCheckBox("Check for updates automatically (once a day)"); self.auto.setChecked(bool(store.setting("autoUpdate")))
        f.addRow(self.auto)
        row = QHBoxLayout(); row.addStretch()
        ok = QPushButton("Save"); ok.setDefault(True); ok.setProperty("primary", True); ok.clicked.connect(self._save)
        cancel = QPushButton("Cancel"); cancel.clicked.connect(self.reject)
        row.addWidget(cancel); row.addWidget(ok); f.addRow(row)

    def _line(self, key, secret=False):
        w = QLineEdit(self.store.setting(key))
        if secret: w.setEchoMode(QLineEdit.EchoMode.Password)
        return w

    def _save(self):
        self.store.set_settings({
            "provider": "claude" if self.provider.currentIndex() == 1 else "gemini",
            "geminiKey": self.gkey.text().strip(), "geminiModel": self.gmodel.text().strip().replace("models/", "") or "gemini-3.5-flash-lite",
            "claudeKey": self.ckey.text().strip(), "claudeModel": self.cmodel.text().strip() or "claude-haiku-4-5",
            "lang": self.lang.currentText().strip() or "simple English", "autoUpdate": self.auto.isChecked()})
        self.accept()


class DictPanel(QWidget):
    """Right-hand panel with two tabs: Meaning (dictionary) and Explanation (simple bullet points from the AI)."""
    openSettings = Signal()
    wordsChanged = Signal()

    def __init__(self, store):
        super().__init__()
        self.store, self.ctx, self.info = store, None, None
        self.token, self.cache = 0, {}
        self.bridge = Bridge(self); self.bridge.done.connect(self._done)
        self.setMinimumWidth(320)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)   # content must never push the panel wider
        lay = QVBoxLayout(self); lay.setContentsMargins(8, 6, 8, 8); lay.setSpacing(4)
        self.title = QLabel("Dictionary"); self.title.setStyleSheet("font-family:%s;font-size:19px;font-weight:700;padding:0 4px" % SERIF)
        self.sub = QLabel(""); self.sub.setStyleSheet("color:%s;padding:0 4px 2px 4px" % FAINT)
        for lb in (self.title, self.sub):
            lb.setWordWrap(False); lb.setMinimumWidth(0); lb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lay.addWidget(self.title); lay.addWidget(self.sub)
        self.tabs = QTabBar(); self.tabs.setExpanding(True); self.tabs.setUsesScrollButtons(False)
        for t in ("Meaning", "Explanation"): self.tabs.addTab(t)
        self.tabs.currentChanged.connect(lambda _: self._refresh())
        lay.addWidget(self.tabs)
        self.view = QTextBrowser(); self.view.setOpenLinks(False); self.view.document().setDefaultStyleSheet(PANEL_CSS)
        self.view.setMinimumWidth(0); self.view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.view.setLineWrapMode(QTextBrowser.LineWrapMode.WidgetWidth); self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.anchorClicked.connect(self._link)
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.btn_save = QPushButton("Save word"); self.btn_save.setProperty("primary", True); self.btn_save.clicked.connect(self._toggle_save)
        self.btn_web = QPushButton("Search web"); self.btn_web.clicked.connect(self._web)
        row.addWidget(self.btn_save); row.addWidget(self.btn_web); lay.addLayout(row)
        self._intro()

    def _intro(self):
        self.title.setText("Dictionary"); self.sub.setText("")
        self.view.setHtml("<p class='muted'>Double-click any word in your PDF to see its <b>meaning</b>.</p>"
                          "<p class='muted'>Select a sentence and press <b>Explain</b> to get a simple explanation in a few bullet points.</p>")
        self.btn_save.setEnabled(False); self.btn_web.setEnabled(False)

    def _link(self, url):
        if url.scheme() == "vp": self.openSettings.emit()
        else: QDesktopServices.openUrl(url)

    def _web(self):
        if self.ctx and self.ctx.get("word"):
            QDesktopServices.openUrl(QUrl("https://www.google.com/search?q=define+" + self.ctx["word"]))

    def _toggle_save(self):
        c = self.ctx
        if not c or not c.get("word"): return
        if self.store.has_word(c["word"]):
            self.store.remove_word(c["word"])
        else:
            d, pos = "", ""
            if self.info and self.info.get("meanings"):
                m = self.info["meanings"][0]; pos, d = m["pos"], m["defs"][0]["d"]
            self.store.add_word(c["word"], definition=d, pos=pos, page=c.get("page", 1),
                                doc=c.get("doc", ""), docid=c.get("docid", ""), path=c.get("path", ""))
        self._update_save(); self.wordsChanged.emit()

    def _update_save(self):
        c = self.ctx
        ok = bool(c and c.get("word"))
        self.btn_save.setEnabled(ok); self.btn_web.setEnabled(ok)
        self.btn_save.setText("Saved ✓ (click to remove)" if ok and self.store.has_word(c["word"]) else "Save word")

    def save_current(self, ctx):
        if ctx.get("word") and not self.store.has_word(ctx["word"]):
            self.show_context(ctx); self._toggle_save()

    def show_context(self, ctx):
        self.ctx, self.info = ctx, None
        self.title.setText(ctx["word"] or "Selection")
        doc = ctx.get("doc", ""); doc = doc if len(doc) <= 16 else doc[:14] + "…"
        self.sub.setText("%s  ·  page %s" % (doc, ctx.get("page", ""))); self.sub.setToolTip(ctx.get("doc", ""))
        self.tabs.blockSignals(True)
        self.tabs.setTabEnabled(0, bool(ctx["word"]))          # a whole selection has no single meaning
        self.tabs.setCurrentIndex(1 if (not ctx["word"] or ctx.get("tab") == 1) else 0)
        self.tabs.blockSignals(False)
        self._update_save(); self._refresh()

    def _refresh(self):
        c, i = self.ctx, self.tabs.currentIndex()
        if not c: return
        self.token += 1
        if i == 0:
            w = c["word"].lower()
            if w in self.cache: return self._show_meaning(self.cache[w])
            self.view.setHtml("<p style='color:#666'>Looking up…</p>")
            self._run(lookup.define, c["word"])
        else:
            text, around = c["sentence"], c.get("paragraph", "")
            s = {k: self.store.setting(k) for k in ("provider", "geminiKey", "claudeKey", "geminiModel", "claudeModel", "lang")}
            key = (text, s["lang"], s["provider"], s["geminiModel"], s["claudeModel"])
            if key in self.cache: return self._show_ai(text, self.cache[key])
            self.view.setHtml("<p style='color:#666'><i>%s</i></p><p style='color:#666'>Thinking…</p>" % html.escape(text[:300]))
            self._run(lambda: {"ai": lookup.ask_ai(s, lookup.build_explain_prompt(text, around, s["lang"])), "key": key})

    def _run(self, fn, *args):
        run_async(self.bridge, self.token, fn, *args)

    def _done(self, token, r):
        if token != self.token: return
        if self.tabs.currentIndex() == 0:
            if "error" not in r: self.cache[self.ctx["word"].lower()] = r
            self._show_meaning(r)
        else:
            text = self.ctx["sentence"]
            if "ai" in r: self.cache[r["key"]] = r["ai"]; self._show_ai(text, r["ai"])
            else: self._show_ai(text, None, r.get("error", "Error"))

    def _show_meaning(self, r):
        self.info = r if "error" not in r else None
        if "error" in r:
            self.view.setHtml("<p>%s</p>" % html.escape(r["error"])); return
        h = []
        if r["phonetic"]: h.append("<p class='muted'>%s</p>" % html.escape(r["phonetic"]))
        if r["base"] != r["word"].lower(): h.append("<p class='muted'>from “%s”</p>" % html.escape(r["base"]))
        for m in r["meanings"]:
            h.append("<p><span style='background-color:%s;color:%s;font-weight:600'>&nbsp;%s&nbsp;</span></p><ol>" % (PALETTE["select"], TEAL_D, html.escape(m["pos"])))
            for d in m["defs"]:
                h.append("<li>%s" % html.escape(d["d"]))
                if d["ex"]: h.append("<br><span class='muted'><i>“%s”</i></span>" % html.escape(d["ex"]))
                h.append("</li>")
            h.append("</ol>")
        if r["syns"]: h.append("<p><b>Similar words</b><br>%s</p>" % html.escape("  ·  ".join(r["syns"])))
        self.view.setHtml("".join(h))

    def _show_ai(self, text, answer, error=None):
        quote = "<p style='color:#666'><i>%s</i></p><hr>" % html.escape(text[:300] + ("…" if len(text) > 300 else ""))
        if error == "NOKEY":
            self.view.setHtml(quote + "<p>To get explanations, add a free Gemini key in "
                              "<a href='vp://settings'>Settings</a>.</p>")
        elif error:
            self.view.setHtml(quote + "<p style='color:#b3261e'>%s</p>" % html.escape(error))
        else:
            self.view.setHtml(quote + md_html(answer))


def dock_title(dock, text):
    """Own title bar for a side panel, so its float and close buttons use our icons."""
    bar = QWidget(); row = QHBoxLayout(bar); row.setContentsMargins(10, 3, 4, 2); row.setSpacing(2)
    label = QLabel(text); label.setStyleSheet("font-weight:600")
    row.addWidget(label); row.addStretch()
    for icon, tip, slot in ((icons.float_icon(), "Float / dock the panel", lambda: dock.setFloating(not dock.isFloating())),
                            (icons.close_icon(), "Close (open again from the View menu)", dock.close)):
        b = QToolButton(); b.setIcon(icon); b.setIconSize(QSize(14, 14)); b.setToolTip(tip)
        b.setStyleSheet("QToolButton{padding:1px;min-width:18px;min-height:18px}")
        b.setCursor(Qt.CursorShape.PointingHandCursor); b.clicked.connect(lambda _=False, slot=slot: slot())
        row.addWidget(b)
    dock.setTitleBarWidget(bar)


class MainWindow(QMainWindow):
    READER, WELCOME, LIBRARY = 1, 0, 2            # pages of the central stack

    def __init__(self, store=None):
        super().__init__()
        self.store = store or Store()
        self.model = library.LibraryModel(self.store)
        self.setWindowTitle("VerbaPage")
        scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
        self.resize(min(1280, scr.width() - 60) if scr else 1280, min(820, scr.height() - 80) if scr else 820)
        self.setAcceptDrops(True)
        self.update_info, self._dl_dlg, self._dl_cancel, self._dl_path = None, None, threading.Event(), None
        self.check_bridge, self.dl_bridge, self.conv_bridge = Bridge(self), Bridge(self), Bridge(self)
        self.conv_bridge.done.connect(self._on_converted)
        self.check_bridge.done.connect(self._on_check)
        self.dl_bridge.progress.connect(self._dl_progress); self.dl_bridge.done.connect(self._dl_done)
        icon = resource_path("assets/icon.png")
        if os.path.exists(icon): self.setWindowIcon(QIcon(icon))

        self.tabs = QTabWidget(); self.tabs.setDocumentMode(True); self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.library_page = LibraryPage(self.store, self.model)
        self.library_page.openFile.connect(self.open_document)
        self.library_page.openDialogRequested.connect(self.open_dialog)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._welcome()); self.stack.addWidget(self.tabs); self.stack.addWidget(self.library_page)
        self.setCentralWidget(self.stack)
        self.search_dlg = None

        self.panel = DictPanel(self.store)
        self.panel.openSettings.connect(self.open_settings); self.panel.wordsChanged.connect(self.refresh_words)
        d = QDockWidget("Dictionary", self); d.setWidget(self.panel); d.setObjectName("dict"); dock_title(d, "Dictionary")
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, d); self.dock_dict = d
        d.setMinimumWidth(320); d.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)

        side = QTabWidget()
        self.words_list, self.notes_list = QListWidget(), QListWidget()
        self.words_list.itemDoubleClicked.connect(self._open_word)
        self.notes_list.itemDoubleClicked.connect(self._open_note)
        for lw in (self.words_list, self.notes_list):
            lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); lw.setWordWrap(True)
        self.words_list.customContextMenuRequested.connect(lambda p: self._list_menu(self.words_list, p, self._del_word))
        self.notes_list.customContextMenuRequested.connect(lambda p: self._list_menu(self.notes_list, p, self._del_note))
        self.thumbs = QListWidget(); self.thumbs.setViewMode(QListWidget.ViewMode.IconMode)
        self.thumbs.setIconSize(QSize(120, 158)); self.thumbs.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.thumbs.setMovement(QListWidget.Movement.Static); self.thumbs.setSpacing(8); self.thumbs.setUniformItemSizes(True)
        self.thumbs.itemClicked.connect(lambda it: self.view() and self.view().goto_page(it.data(Qt.ItemDataRole.UserRole)))
        self._thumb_job, self._recent_icons, self._docks_ready = 0, {}, False
        self.thumbs.verticalScrollBar().valueChanged.connect(lambda _: QTimer.singleShot(40, self._thumb_tick))
        for page, icon, name in ((self.thumbs, icons.pages_icon(), "Pages"), (self.words_list, icons.words_icon(), "My words"),
                                 (self.notes_list, icons.notes_icon(), "Notes")):
            side.setTabToolTip(side.addTab(page, icon, ""), name)
        side.setIconSize(QSize(18, 18))
        side.tabBar().setStyleSheet("QTabBar::tab{padding:5px 6px}")    # so all three fit
        d2 = QDockWidget("Pages & notes", self); d2.setWidget(side); d2.setObjectName("lib"); dock_title(d2, "Pages & notes")
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, d2); self.dock_lib = d2
        d2.setMinimumWidth(160)

        self._build_toolbar(); self._build_menu()
        self.dock_lib.hide(); self.dock_dict.hide()          # panels appear once a PDF is open
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().showMessage("Double-click a word for its meaning  ·  select text, then Explain  ·  Ctrl+K searches all your files")
        self.refresh_words(); self.refresh_recent(); self._sync_mode()
        self._announce_update_done()

    # ----- UI building -----
    def _welcome(self):
        w = QWidget(); outer = QVBoxLayout(w)
        card = QFrame(); card.setMaximumWidth(860)      # no minimum width: it must be able to shrink
        card.setObjectName("card"); lay = QVBoxLayout(card); lay.setContentsMargins(36, 22, 36, 18); lay.setSpacing(6)
        logo = QLabel(); logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lp = resource_path("assets/logo.png")
        if os.path.exists(lp): logo.setPixmap(QPixmap(lp).scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        b = QPushButton("Open a file"); b.setProperty("primary", True); b.setStyleSheet("font-size:12pt;padding:9px 30px;border-radius:10px"); b.clicked.connect(self.open_dialog)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b2 = QPushButton("  Open my Library"); b2.setIcon(icons.library_icon()); b2.setStyleSheet("font-size:12pt;padding:9px 24px;border-radius:10px")
        b2.setCursor(Qt.CursorShape.PointingHandCursor); b2.clicked.connect(lambda: self._show_library())
        hint = QLabel("or drag a book or document into this window"); hint.setStyleSheet("color:%s" % FAINT); hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.recent_head = QLabel("RECENT"); self.recent_head.setStyleSheet("color:%s;font-weight:600;letter-spacing:1px;margin-top:10px" % FAINT)
        self.recent_list = QListWidget(); self.recent_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.recent_list.setIconSize(QSize(118, 152)); self.recent_list.setGridSize(QSize(144, 212))
        self.recent_list.setMovement(QListWidget.Movement.Static); self.recent_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.recent_list.setTextElideMode(Qt.TextElideMode.ElideMiddle); self.recent_list.setWordWrap(True)
        self.recent_list.setMaximumHeight(224); self.recent_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.recent_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.recent_list.setCursor(Qt.CursorShape.PointingHandCursor)
        self.recent_list.setStyleSheet("QListWidget{border:0;background:transparent}")
        self.recent_list.itemClicked.connect(lambda it: self.open_pdf(it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(logo)
        btns = QHBoxLayout(); btns.setSpacing(10); btns.addStretch(); btns.addWidget(b); btns.addWidget(b2); btns.addStretch(); lay.addLayout(btns)
        lay.addWidget(hint)
        lay.addWidget(self.recent_head); lay.addWidget(self.recent_list)
        foot = QHBoxLayout(); foot.addStretch()
        gh = QToolButton(); gh.setIcon(icons.github_icon(MUTED, 16)); gh.setIconSize(QSize(16, 16)); gh.setText(" VerbaPage on GitHub")
        gh.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); gh.setCursor(Qt.CursorShape.PointingHandCursor)
        gh.setStyleSheet("QToolButton{color:%s;font-size:9pt}" % MUTED); gh.clicked.connect(self._open_github)
        ver = QLabel("  ·  version %s" % __version__); ver.setStyleSheet("color:%s;font-size:9pt" % FAINT)
        foot.addWidget(gh); foot.addWidget(ver); foot.addStretch(); lay.addLayout(foot)
        row = QHBoxLayout(); row.addStretch(1); row.addWidget(card, 100); row.addStretch(1)     # centred, but flexible
        outer.addStretch(1); outer.addLayout(row); outer.addStretch(1)
        return w

    def _open_github(self):
        QDesktopServices.openUrl(QUrl(updater.GITHUB_URL))

    def _act(self, text, slot, key=None, icon=None, tip=None, reader=False):
        a = QAction(icon, text, self) if icon else QAction(text, self)
        a.triggered.connect(lambda _=False: slot())
        if key: a.setShortcut(QKeySequence(key))
        a.setToolTip(tip or (text + (" (%s)" % key if key else "")))
        self.addAction(a)
        if reader: self._reader_acts.append(a)       # these only make sense while a PDF is on screen
        return a

    def _build_toolbar(self):
        self._reader_acts, self._reader_widgets = [], []
        tb = QToolBar("Main"); tb.setMovable(False); tb.setIconSize(QSize(18, 18)); self.toolbar = tb
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly); self.addToolBar(tb)
        tb.layout().setContentsMargins(0, 0, 0, 0)
        text_beside = Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        self.a_open = self._act("Open", self.open_dialog, "Ctrl+O", icons.open_icon(), "Open a PDF, EPUB or document (Ctrl+O)")
        tb.addAction(self.a_open); tb.widgetForAction(self.a_open).setToolButtonStyle(text_beside)
        self.a_library = self._act("Library", lambda: None, "Ctrl+L", icons.library_icon(), "Your folders and collections (Ctrl+L)")
        self.a_library.setCheckable(True); self.a_library.toggled.connect(lambda on: self._show_library() if on else self._show_reader())
        tb.addAction(self.a_library); tb.widgetForAction(self.a_library).setToolButtonStyle(text_beside)
        self.a_find = self._act("Find files", self.open_search, "Ctrl+K", icons.files_search_icon(), "Search all your files by name or topic (Ctrl+K)")
        tb.addAction(self.a_find); tb.widgetForAction(self.a_find).setToolButtonStyle(text_beside)
        self._act("Find files", self.open_search, "Ctrl+Shift+F")
        tb.addSeparator()
        a = self._act("Previous page", lambda: self._page_step(-1), None, icons.prev_icon(), reader=True); tb.addAction(a)
        self.page_edit = QLineEdit(); self.page_edit.setFixedWidth(46); self.page_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_edit.returnPressed.connect(self._goto); self.page_edit.setToolTip("Go to page")
        self.page_total = QLabel(" / 0 "); self.page_total.setStyleSheet("color:%s" % MUTED)
        tb.addWidget(self.page_edit); tb.addWidget(self.page_total)
        a = self._act("Next page", lambda: self._page_step(1), None, icons.next_icon(), reader=True); tb.addAction(a)
        tb.addSeparator()
        tb.addAction(self._act("Zoom out", lambda: self._zoom(1 / 1.2), "Ctrl+-", icons.minus_icon(), reader=True))
        self.zoom_box = QComboBox(); self.zoom_box.setEditable(True); self.zoom_box.setFixedWidth(94)
        self.zoom_box.addItems(["Fit width", "Fit page", "50%", "75%", "100%", "125%", "150%", "200%", "300%"])
        self.zoom_box.activated.connect(self._zoom_pick); self.zoom_box.lineEdit().returnPressed.connect(self._zoom_typed)
        tb.addWidget(self.zoom_box)
        tb.addAction(self._act("Zoom in", lambda: self._zoom(1.2), "Ctrl+=", icons.plus_icon(), reader=True))
        sp = QWidget(); sp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred); tb.addWidget(sp)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search in document"); self.search.setFixedWidth(170)
        self.search.returnPressed.connect(self._search)
        # magnifier and clear button are small widgets placed by hand, so they stay centred whatever the style sheet does
        self.search.setFixedHeight(26); self.search.setTextMargins(20, 0, 22, 0)
        ico = QLabel(self.search); ico.setPixmap(icons.search_icon().pixmap(15, 15)); ico.setGeometry(8, 5, 16, 16)
        ico.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents); ico.setStyleSheet("background:transparent;border:0")
        clr = QToolButton(self.search); clr.setIcon(icons.close_icon()); clr.setAutoRaise(True); clr.setToolTip("Clear")
        clr.setCursor(Qt.CursorShape.PointingHandCursor); clr.setFixedSize(18, 18); clr.move(170 - 25, 4); clr.hide()
        clr.setStyleSheet("QToolButton{padding:0;min-width:0;min-height:0;border:0;background:transparent}"
                          "QToolButton:hover{background:%s;border-radius:9px}" % PALETTE["hover"])
        clr.clicked.connect(lambda: (self.search.clear(), self._search()))
        self.search.textChanged.connect(lambda t: clr.setVisible(bool(t)))
        tb.addWidget(self.search)
        self.hit_label = QLabel(" "); self.hit_label.setStyleSheet("color:%s" % MUTED); self.hit_label.setMinimumWidth(44); tb.addWidget(self.hit_label)
        tb.addAction(self._act("Previous match", lambda: self._search_step(-1), "Shift+F3", icons.up_icon(), reader=True))
        tb.addAction(self._act("Next match", lambda: self._search_step(1), "F3", icons.down_icon(), reader=True))
        self._act("Find", lambda: (self.search.setFocus(), self.search.selectAll()), "Ctrl+F", reader=True)
        self._reader_widgets = [self.page_edit, self.zoom_box, self.search]
        tb.addSeparator()
        self.a_night = self._act("Night mode", self._toggle_night, None, icons.moon_icon(), "Night mode for pages", reader=True)
        self.a_night.setCheckable(True); tb.addAction(self.a_night)
        self.a_update = self._act("Update", lambda: self.check_updates(), None, icons.update_icon(), "Check for updates")
        tb.addAction(self.a_update)
        self.a_github = self._act("GitHub", self._open_github, None, icons.github_icon(), "VerbaPage on GitHub: source code, new releases, report a problem")
        tb.addAction(self.a_github)
        tb.addAction(self._act("Settings", self.open_settings, None, icons.gear_icon(), "Settings (AI key, language, updates)"))
        for a in (self.a_open, self.a_library, self.a_find):          # never let the labels be squeezed
            bw = tb.widgetForAction(a); bw.setMinimumWidth(bw.sizeHint().width() + 6)

    def _build_menu(self):
        mb = self.menuBar()
        f = mb.addMenu("&File"); f.addAction(self.a_open)
        f.addAction(self._act("Add a folder to the library…", lambda: (self._show_library(), self.library_page.add_folder_dialog())))
        self.recent_menu = f.addMenu("Open recent")
        f.addAction(self._act("Close tab", lambda: self.close_tab(self.tabs.currentIndex()), "Ctrl+W"))
        f.addSeparator(); f.addAction(self._act("Exit", self.close, "Ctrl+Q"))
        v = mb.addMenu("&View")
        v.addAction(self._act("Fit width", lambda: self._zoom_mode("width"), "Ctrl+0", reader=True))
        v.addAction(self._act("Fit page", lambda: self._zoom_mode("page"), "Ctrl+9", reader=True))
        v.addSeparator(); v.addAction(self.a_library); v.addAction(self.dock_dict.toggleViewAction()); v.addAction(self.dock_lib.toggleViewAction())
        t = mb.addMenu("&Tools"); t.addAction(self.a_find); t.addAction(self._act("Settings…", self.open_settings))
        h = mb.addMenu("&Help"); h.addAction(self._act("Check for updates…", lambda: self.check_updates()))
        h.addAction(self._act("VerbaPage on GitHub", self._open_github, None, icons.github_icon()))
        h.addAction(self._act("About", self._about))

    def _about(self):
        QMessageBox.about(self, "About VerbaPage",
                          "<b>VerbaPage %s</b><br><i>Explain · Learn · Understand</i><br><br>"
                          "A PDF reader with a built-in dictionary, simple explanations, notes, and a library that "
                          "keeps your books organized.<br><br>"
                          "Double-click a word for its meaning.<br>Select text, then Highlight / Note / Explain.<br>"
                          "Ctrl+O open · Ctrl+L library · Ctrl+K search all files · Ctrl+F search in the document.<br><br>"
                          "<a href='%s'>github.com — source code and updates</a>" % (__version__, updater.GITHUB_URL))

    # ----- which page is showing: welcome / reader / library -----
    def _sync_mode(self):
        reader = self.stack.currentIndex() == self.READER
        for a in self._reader_acts: a.setEnabled(reader)
        for w in self._reader_widgets: w.setEnabled(reader)

    def _show_library(self):
        if self.stack.currentIndex() != self.LIBRARY:
            self._saved_docks = (self.dock_lib.isVisible(), self.dock_dict.isVisible())
            self.dock_lib.hide(); self.dock_dict.hide()
        self.stack.setCurrentIndex(self.LIBRARY)
        self.a_library.blockSignals(True); self.a_library.setChecked(True); self.a_library.blockSignals(False)
        self.library_page.refresh(); self.library_page._queue_new(self.model.all_paths())
        self.setWindowTitle("Library - VerbaPage"); self._sync_mode()

    def _show_reader(self):
        was_library = self.stack.currentIndex() == self.LIBRARY
        self.stack.setCurrentIndex(self.READER if self.tabs.count() else self.WELCOME)
        self.a_library.blockSignals(True); self.a_library.setChecked(False); self.a_library.blockSignals(False)
        if self.tabs.count():
            if was_library:
                lib, dic = getattr(self, "_saved_docks", (True, True))
                self.dock_lib.setVisible(lib); self.dock_dict.setVisible(dic)
            v = self.view()
            self.setWindowTitle("%s - VerbaPage" % os.path.basename(v.path))
        else:
            self.setWindowTitle("VerbaPage"); self.refresh_recent()
        self._sync_mode()

    def open_search(self):
        if self.search_dlg is None:
            self.search_dlg = SearchDialog(self.store, self.model, self)
            self.search_dlg.openFile.connect(self.open_document)
        self.library_page._queue_new(self.model.all_paths())
        self.search_dlg.popup()

    # ----- documents -----
    def view(self):
        return self.tabs.currentWidget()

    def open_dialog(self):
        start = os.path.dirname(self.store.recent()[0]) if self.store.recent() else ""
        exts = " ".join("*" + e for e in sorted(library.SUPPORTED))
        files, _ = QFileDialog.getOpenFileNames(self, "Open", start, "Books and documents (%s);;PDF files (*.pdf)" % exts)
        for f in files: self.open_document(f)

    def open_document(self, path):
        """PDF / EPUB / MOBI / FB2 / TXT open here. Word and presentations are converted with LibreOffice if it is
        installed, otherwise they open in the program the computer normally uses for them."""
        if not path: return
        e = library.ext_of(path)
        if e in library.OFFICE:
            done = library.cached_pdf(path) if os.path.exists(path) else None
            if done: return self.open_pdf(done)
            if not library.find_soffice():
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))
                self.statusBar().showMessage("Opened in your default program. Install LibreOffice (free) to read Word and "
                                             "presentation files inside VerbaPage.", 12000); return
            self.statusBar().showMessage("Preparing “%s” for reading…" % os.path.basename(path), 0)
            run_async(self.conv_bridge, 0, library.convert_to_pdf, path); return
        self.open_pdf(path)

    def _on_converted(self, _token, r):
        self.statusBar().clearMessage()
        if r.get("pdf"): self.open_pdf(r["pdf"])
        else: QMessageBox.warning(self, "Cannot open file", r.get("error", "The file could not be converted."))

    def open_pdf(self, path):
        if not path: return
        path = os.path.abspath(path)
        for i in range(self.tabs.count()):
            if self.tabs.widget(i).path == path:
                self.tabs.setCurrentIndex(i); self._show_reader(); return
        try:
            doc = fitz.open(path)
            tries = 0
            while doc.needs_pass:
                pw, ok = QInputDialog.getText(self, "Password needed", "This PDF is protected. Password:", QLineEdit.EchoMode.Password)
                tries += 1
                if not ok or (not doc.authenticate(pw) and tries >= 3): return
            if doc.page_count == 0: raise ValueError("The PDF has no pages.")
        except Exception as e:
            QMessageBox.warning(self, "Cannot open PDF", "%s\n\n%s" % (os.path.basename(path), e)); return
        v = PageView(doc, path, doc_id(path), self.store)
        v.lookupRequested.connect(lambda c, v=v: self.on_lookup(v, c))
        v.explainRequested.connect(lambda c, v=v: self.on_lookup(v, dict(c, tab=1)))
        v.saveWordRequested.connect(lambda c, v=v: self.panel.save_current(self._decorate(v, c)))
        v.annotationsChanged.connect(self.refresh_notes)
        v.pageChanged.connect(lambda p, n, v=v: self._page_changed(v, p, n))
        v.zoomChanged.connect(lambda z, v=v: self._zoom_changed(v, z))
        self.tabs.setCurrentIndex(self.tabs.addTab(v, os.path.basename(path)))
        self.tabs.setTabToolTip(self.tabs.currentIndex(), path)
        cb = QToolButton(); cb.setIcon(icons.close_icon()); cb.setAutoRaise(True); cb.setToolTip("Close (Ctrl+W)"); cb.setFixedSize(20, 20)
        cb.clicked.connect(lambda _=False, v=v: self.close_tab(self.tabs.indexOf(v)))
        self.tabs.tabBar().setTabButton(self.tabs.currentIndex(), QTabBar.ButtonPosition.RightSide, cb)
        self.stack.setCurrentIndex(self.READER)
        self.a_library.blockSignals(True); self.a_library.setChecked(False); self.a_library.blockSignals(False)
        self._sync_mode(); self._zoom_changed(v, v.zoom)
        if not self._docks_ready:
            self._docks_ready = True; self.dock_lib.show(); self.dock_dict.show()
            self.resizeDocks([self.dock_lib, self.dock_dict], [170, 430], Qt.Orientation.Horizontal)
        else:
            lib, dic = getattr(self, "_saved_docks", (True, True))
            if not self.dock_lib.isVisible() and lib: self.dock_lib.show()
            if not self.dock_dict.isVisible() and dic: self.dock_dict.show()
        last = self.store.get_last(v.docid)
        QTimer.singleShot(0, lambda: v.restore(last))
        self.store.touch_recent(path); self.refresh_recent(); self.refresh_notes()
        self.setWindowTitle("%s - VerbaPage" % os.path.basename(path))
        self._page_changed(v, 0, doc.page_count)

    def close_tab(self, i):
        v = self.tabs.widget(i)
        if v is None: return
        self.store.set_last(v.docid, v.current_page(), v.zoom, v.fit_mode)
        self.tabs.removeTab(i); v.doc.close(); v.deleteLater()
        if self.tabs.count() == 0:
            on_library = self.stack.currentIndex() == self.LIBRARY
            if not on_library:
                self.stack.setCurrentIndex(self.WELCOME); self.setWindowTitle("VerbaPage")
            self.refresh_notes(); self._build_thumbs()
            self._docks_ready = False; self.dock_lib.hide(); self.dock_dict.hide(); self.refresh_recent(); self._sync_mode()

    def closeEvent(self, e):
        for i in range(self.tabs.count()):
            v = self.tabs.widget(i); self.store.set_last(v.docid, v.current_page(), v.zoom, v.fit_mode)
        self.store.save(); self.model.save_cache()
        super().closeEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if library.ext_of(u.toLocalFile()) in library.SUPPORTED: self.open_document(u.toLocalFile())

    def _build_thumbs(self):
        self.thumbs.clear()
        v = self.view()
        if not v: return
        if not hasattr(v, "thumb_cache"): v.thumb_cache = {}      # safety for older pdfview.py files
        ph = plain_icon(framed(QPixmap(112, 150)))
        for i in range(len(v.sizes)):
            it = QListWidgetItem(v.thumb_cache.get(i) or ph, str(i + 1)); it.setData(Qt.ItemDataRole.UserRole, i)
            it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter); self.thumbs.addItem(it)
        QTimer.singleShot(0, self._thumb_tick)

    def _thumb_tick(self):
        """Render a few thumbnails near what is visible, then repeat until the visible ones are done."""
        v, n = self.view(), self.thumbs.count()
        if not v or n != len(v.sizes): return
        if not hasattr(v, "thumb_cache"): v.thumb_cache = {}
        vp = self.thumbs.viewport().rect()
        a, b = self.thumbs.indexAt(vp.topLeft()), self.thumbs.indexAt(vp.bottomRight())
        lo = a.row() if a.isValid() else 0
        hi = b.row() if b.isValid() else lo + 12
        done = 0
        for i in range(max(0, lo - 4), min(n - 1, hi + 6) + 1):
            if i not in v.thumb_cache:
                try: v.thumb_cache[i] = plain_icon(framed(v.thumbnail(i, 112)))
                except Exception: v.thumb_cache[i] = self.thumbs.item(i).icon()
                self.thumbs.item(i).setIcon(v.thumb_cache[i]); done += 1
                if done >= 4: break
        if done: QTimer.singleShot(10, self._thumb_tick)

    def _tab_changed(self, _):
        v = self.view(); self.refresh_notes(); self._build_thumbs()
        if v:
            self._page_changed(v, v.current_page(), len(v.sizes)); self._zoom_changed(v, v.zoom)
            self.a_night.setChecked(v.night); self.hit_label.setText(" ")
            if self.stack.currentIndex() == self.READER:
                self.setWindowTitle("%s - VerbaPage" % os.path.basename(v.path))

    # ----- toolbar slots -----
    def _page_changed(self, v, p, n):
        if v is self.view():
            self.page_edit.setText(str(p + 1)); self.page_total.setText(" / %d " % n)
            if self.thumbs.count() == n:
                self.thumbs.blockSignals(True); self.thumbs.setCurrentRow(p); self.thumbs.scrollToItem(self.thumbs.item(p)); self.thumbs.blockSignals(False)

    def _zoom_changed(self, v, z):
        if v is self.view() and not self.zoom_box.lineEdit().hasFocus():
            self.zoom_box.setEditText({"width": "Fit width", "page": "Fit page"}.get(v.fit_mode) or "%d%%" % round(z * 100))

    def _goto(self):
        v = self.view()
        if v and self.page_edit.text().isdigit(): v.goto_page(int(self.page_edit.text()) - 1); v.setFocus()

    def _page_step(self, d):
        v = self.view()
        if v: v.goto_page(v.current_page() + d)

    def _zoom(self, f):
        v = self.view()
        if v: v.set_zoom(v.zoom * f)

    def _zoom_mode(self, m):
        v = self.view()
        if v: v.set_zoom(1, m)

    def _zoom_pick(self, i):
        t = self.zoom_box.itemText(i)
        if t.startswith("Fit w"): self._zoom_mode("width")
        elif t.startswith("Fit p"): self._zoom_mode("page")
        else: self._zoom_typed()

    def _zoom_typed(self):
        v, t = self.view(), self.zoom_box.currentText().strip().rstrip("%")
        if v and t.replace(".", "").isdigit(): v.set_zoom(float(t) / 100)
        if v: v.setFocus()

    def _toggle_night(self):
        v = self.view()
        if v: v.set_night(self.a_night.isChecked())

    def _search(self):
        v = self.view()
        if not v: return
        n = v.find(self.search.text()); self.hit_label.setText(" %d found " % n if self.search.text() else " ")
        if n: self.hit_label.setText(" 1 of %d " % n)

    def _search_step(self, d):
        v = self.view()
        if v and v.hits:
            i, n = v.find_step(d); self.hit_label.setText(" %d of %d " % (i, n))

    # ----- updates -----
    def auto_check(self):
        if self.store.setting("autoUpdate"):
            self.store.set_settings({"lastUpdateCheck": time.time()})
            self.check_updates(silent=True)

    def check_updates(self, silent=False):
        if self.update_info and self.update_info.get("newer") and not silent:
            return self._offer_update(self.update_info)
        if not silent: self.statusBar().showMessage("Checking for updates…")
        run_async(self.check_bridge, 1 if silent else 0, updater.check_latest, __version__)

    def _on_check(self, token, r):
        silent = bool(token); self.statusBar().clearMessage()
        if "error" in r:
            if silent: return
            msg = ("The update address is not set yet.\n\nOpen verbapage/updater.py and set GITHUB_REPO "
                   "to your GitHub username/repository, then build again.") if r["error"] == "NOREPO" else r["error"]
            QMessageBox.information(self, "Updates", msg); return
        if not r["newer"]:
            if not silent: QMessageBox.information(self, "Updates", "You are up to date.\n\nVerbaPage %s is the latest version." % __version__)
            return
        self.update_info = r
        self._set_badge(r["version"])
        if not silent or (updater.can_self_update() and r.get("asset")):
            self._offer_update(r)

    def _set_badge(self, version):
        self.a_update.setText("Update available"); self.a_update.setIcon(icons.update_icon(TEAL_D))
        self.a_update.setToolTip("VerbaPage %s is available - click to install" % version)
        b = self.findChild(QToolBar).widgetForAction(self.a_update)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setStyleSheet("QToolButton{color:%s;font-weight:600;background:%s}" % (TEAL_D, PALETTE["select"]))

    def _offer_update(self, r):
        notes = (r["notes"] or "").strip()
        box = QMessageBox(self); box.setWindowTitle("Update available"); box.setIcon(QMessageBox.Icon.Information)
        box.setText("<b>VerbaPage %s</b> is available. You have %s." % (r["version"], __version__))
        info = "Your library, collections, notes, highlights and saved words are kept when you update."
        if notes: info = "What's new:\n" + notes[:700] + ("…" if len(notes) > 700 else "") + "\n\n" + info
        box.setInformativeText(info)
        can = updater.can_self_update() and r.get("asset")
        go = box.addButton("Update now" if can else "Open download page", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not go: return
        if can: self._download_update(r["asset"], r["version"])
        else: QDesktopServices.openUrl(QUrl(r["page"]))

    def _download_update(self, asset, version=""):
        self._dl_cancel = cancel = threading.Event()
        self._dl_dlg = dlg = UpdateDialog(version or "new version", self)
        dlg.cancel_btn.clicked.connect(cancel.set)
        dlg.rejected.connect(cancel.set)
        bridge = self.dl_bridge

        def job():
            try:
                return {"path": updater.download(asset, lambda a, b: bridge.progress.emit(a, b), cancel.is_set)}
            except Exception as e:
                return {"error": str(e)}
        run_async(bridge, 0, job); dlg.show()

    def _dl_progress(self, got, total):
        d = self._dl_dlg
        if d and not d.cancelled:
            d.downloading(got, total, updater.overall_percent(got, total))
            self.a_update.setText("Updating %d%%" % updater.overall_percent(got, total))

    def _dl_done(self, _token, res):
        d = self._dl_dlg
        if "error" in res:
            if d: d.close()
            self._dl_dlg = None
            self.a_update.setText("Update available" if self.update_info else "Update")
            if "cancelled" not in res["error"]: QMessageBox.warning(self, "Update failed", res["error"])
            return
        if not d: return
        d.step(1, 92); QApplication.processEvents()
        d.step(2, 96); QApplication.processEvents()
        # a dated copy of the user's data, so even a failed install can never cost them their library
        self.store.save(); self.model.save_cache(); self.store.backup("before-update-" + (self.update_info or {}).get("version", "new"))
        d.step(3, 100); QApplication.processEvents()
        d.stage.setText("Installing… VerbaPage will close and open again by itself.")
        try:
            updater.run_installer(res["path"])
        except Exception as e:
            d.close(); self._dl_dlg = None
            QMessageBox.warning(self, "Update failed", "Could not start the installer:\n%s\n\nThe file is here:\n%s" % (e, res["path"])); return
        QTimer.singleShot(1500, lambda: (self.close(), QApplication.instance().quit()))

    def _announce_update_done(self):
        """First start after an update: confirm that the user's data is all still there."""
        prev = self.store.setting("lastVersion")
        if prev and prev != __version__:
            n_coll, n_words = len(self.store.collections()), len(self.store.words())
            self.statusBar().showMessage("Updated from %s to %s  ·  your library (%d collections), notes and %d saved words are all kept"
                                         % (prev, __version__, n_coll, n_words), 15000)
        if prev != __version__:
            self.store.set_settings({"lastVersion": __version__})
        if getattr(self.store, "recovered", False):
            self.statusBar().showMessage("Your data file was damaged, so VerbaPage restored the latest automatic backup.", 15000)

    # ----- dictionary + lists -----
    def _decorate(self, v, c):
        return dict(c, doc=os.path.basename(v.path), docid=v.docid, path=v.path)

    def on_lookup(self, v, ctx):
        if ctx.get("tab") == 1 and self.dock_dict.width() < 400 and not self.dock_dict.isFloating():
            self.resizeDocks([self.dock_dict], [430], Qt.Orientation.Horizontal)      # explanations need room to breathe
        self.dock_dict.show(); self.panel.show_context(self._decorate(v, ctx))

    def open_settings(self):
        SettingsDialog(self.store, self).exec()
        if self.panel.ctx: self.panel.cache = {k: x for k, x in self.panel.cache.items() if isinstance(k, str)}; self.panel._refresh()

    def refresh_recent(self):
        self.recent_list.clear(); self.recent_menu.clear()
        self.recent_head.setVisible(bool(self.store.recent())); self.recent_list.setVisible(bool(self.store.recent()))
        self.recent_head.setText("RECENT FILES"); QTimer.singleShot(40, self._fill_recent)
        for n, p in enumerate(self.store.recent()):
            if n < 5:
                it = QListWidgetItem(self._recent_icons.get(p) or self._placeholder_icon(), os.path.basename(p)); it.setToolTip(p); it.setData(Qt.ItemDataRole.UserRole, p)
                it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter); self.recent_list.addItem(it)
            self.recent_menu.addAction(os.path.basename(p)).triggered.connect(lambda _=False, p=p: self.open_pdf(p))

    def _placeholder_icon(self):
        return placeholder_icon(110)

    def _fill_recent(self):
        for i in range(self.recent_list.count()):
            it = self.recent_list.item(i); p = it.data(Qt.ItemDataRole.UserRole)
            if p not in self._recent_icons:
                self._recent_icons[p] = first_page_icon(p); it.setIcon(self._recent_icons[p])
                QTimer.singleShot(15, self._fill_recent); return      # one per tick keeps the window responsive

    def refresh_words(self):
        self.words_list.clear()
        for w in self.store.words():
            it = QListWidgetItem("%s  (%s)\n%s" % (w["word"], w.get("pos", ""), (w.get("definition") or "")[:90]))
            it.setData(Qt.ItemDataRole.UserRole, w); self.words_list.addItem(it)

    def refresh_notes(self):
        self.notes_list.clear(); v = self.view()
        if not v: return
        for kind, aid, p, text, color, _ in v.annotation_items():
            it = QListWidgetItem("p.%d  %s\n%s" % (p + 1, kind, text[:110]))
            it.setData(Qt.ItemDataRole.UserRole, (kind, aid, p)); self.notes_list.addItem(it)

    def _list_menu(self, lw, pos, fn):
        it = lw.itemAt(pos)
        if it:
            m = QMenu(self); m.addAction("Delete").triggered.connect(lambda: fn(it)); m.exec(lw.mapToGlobal(pos))

    def _del_word(self, it):
        self.store.remove_word(it.data(Qt.ItemDataRole.UserRole)["word"]); self.refresh_words(); self.panel._update_save()

    def _del_note(self, it):
        kind, aid, _ = it.data(Qt.ItemDataRole.UserRole)
        if self.view(): self.view().delete_annotation(kind, aid)

    def _open_word(self, it):
        w = it.data(Qt.ItemDataRole.UserRole)
        if w.get("path") and os.path.exists(w["path"]):
            self.open_pdf(w["path"])
            v = self.view()
            if v: QTimer.singleShot(50, lambda: v.goto_page(w.get("page", 1) - 1))

    def _open_note(self, it):
        v = self.view()
        if v: v.goto_page(it.data(Qt.ItemDataRole.UserRole)[2])


def run(argv):
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VerbaPage.App")
        except Exception:
            pass
    app = QApplication(argv)
    app.setApplicationName("VerbaPage"); app.setStyle("Fusion"); app.setStyleSheet(QSS)
    win = MainWindow(); win.show()

    # Ctrl+C in the terminal closes the windows normally, so the last page is saved
    signal.signal(signal.SIGINT, lambda *_: app.closeAllWindows())
    wake = QTimer(); wake.timeout.connect(lambda: None); wake.start(200)   # lets Python notice Ctrl+C
    QTimer.singleShot(4000, win.auto_check)
    QTimer.singleShot(1200, win.library_page.start)       # scan the library folders in the background
    for a in argv[1:]:
        if library.ext_of(a) in library.SUPPORTED and os.path.exists(a): win.open_document(a)
    return app.exec()