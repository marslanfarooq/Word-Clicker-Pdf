"""The Library page (folders + your own collections + file list) and the global file search window."""
import os, threading

from PySide6.QtCore import QMimeData, QObject, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QToolButton, QDialog, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QInputDialog,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton,
                               QSplitter, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import icons, library
from .thumbs import first_page_icon, placeholder_icon
from .store import norm
from .theme import FAINT, MUTED, SERIF, TEAL_D

EXAMPLES = "computer science books, biology, a title, a topic…"
REASONS = {"collection": "in your collection", "folder": "in the folder name", "title": "in the file info",
           "headings": "in the headings", "contents": "in the contents"}


def reason_text(hit):
    if hit.get("reasons") == ["related"]:
        return "related to %s" % (hit.get("subject") or "this topic")
    parts = [REASONS[r] for r in hit.get("reasons", []) if r in REASONS]
    return ("matched " + ", ".join(parts[:2])) if parts else "matched the name"


class _ScanBridge(QObject):
    done = Signal(str, object)


# ------------------------------------------------------------------ small widgets
class FileItem(QTreeWidgetItem):
    """A row that sorts numbers as numbers (size) and text without caring about capitals."""
    def __lt__(self, other):
        c = self.treeWidget().sortColumn()
        a, b = self.data(c, Qt.ItemDataRole.UserRole + 1), other.data(c, Qt.ItemDataRole.UserRole + 1)
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


class FileTree(QTreeWidget):
    """The list of files. Rows can be dragged onto a collection on the left."""
    def mimeData(self, items):
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(i.data(0, Qt.ItemDataRole.UserRole)) for i in items if i.data(0, Qt.ItemDataRole.UserRole)])
        return m


class CoverList(QListWidget):
    """Book covers (first page of every PDF) in a grid. Items can be dragged onto a collection."""
    def mimeData(self, items):
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(i.data(Qt.ItemDataRole.UserRole)) for i in items])
        return m


class CategoryTree(QTreeWidget):
    filesDropped = Signal(str, list)

    def _target(self, pos):
        it = self.itemAt(pos)
        d = it.data(0, Qt.ItemDataRole.UserRole) if it else None
        return it if d and d[0] == "collection" else None

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dragMoveEvent(self, e):
        it = self._target(e.position().toPoint())
        if it and e.mimeData().hasUrls(): e.acceptProposedAction()
        else: e.ignore()

    def dropEvent(self, e):
        it = self._target(e.position().toPoint())
        if not it: e.ignore(); return
        paths = [u.toLocalFile() for u in e.mimeData().urls() if library.ext_of(u.toLocalFile()) in library.SUPPORTED]
        if paths:
            self.filesDropped.emit(it.data(0, Qt.ItemDataRole.UserRole)[1], paths); e.acceptProposedAction()


def _heading(text):
    it = QTreeWidgetItem([text])
    f = it.font(0); f.setBold(True); f.setPointSizeF(8.5); it.setFont(0, f)
    it.setForeground(0, QColor(FAINT))
    it.setFlags(Qt.ItemFlag.ItemIsEnabled)
    return it


# ------------------------------------------------------------------ the Library page
class LibraryPage(QWidget):
    openFile = Signal(str)
    openDialogRequested = Signal()
    searchRequested = Signal()

    def __init__(self, store, model):
        super().__init__()
        self.store, self.model = store, model
        self.bridge = _ScanBridge(self); self.bridge.done.connect(self._scanned)
        self._pending_scans, self._queue, self._queue_total = 0, [], 0
        self._ico_folder, self._ico_coll, self._ico_pdf = icons.folder_icon(), icons.collection_icon(), icons.pages_icon()

        root = QVBoxLayout(self); root.setContentsMargins(14, 10, 14, 10); root.setSpacing(8)
        head = QHBoxLayout(); head.setSpacing(8)
        title = QLabel("Library"); title.setStyleSheet("font-family:%s;font-size:18pt;font-weight:700" % SERIF)
        self.filter = QLineEdit(); self.filter.setPlaceholderText("Search library — try “computer science”")
        self.filter.setClearButtonEnabled(True); self.filter.setMinimumWidth(260); self.filter.setMaximumWidth(520)
        self.filter.textChanged.connect(lambda _: self._filter_timer.start(160))
        self._filter_timer = QTimer(self); self._filter_timer.setSingleShot(True); self._filter_timer.timeout.connect(self.refresh_files)
        b_add = QPushButton("Add folder"); b_add.setIcon(icons.add_folder_icon()); b_add.setProperty("primary", True)
        b_add.setToolTip("Choose a folder: its PDFs, Word files, EPUB books and presentations appear here"); b_add.clicked.connect(self.add_folder_dialog)
        b_open = QPushButton("Open file…"); b_open.setIcon(icons.open_icon()); b_open.clicked.connect(self.openDialogRequested)
        b_coll = QPushButton("New collection"); b_coll.setIcon(icons.collection_icon()); b_coll.clicked.connect(lambda: self.new_collection())
        b_coll.setToolTip("Make your own group, e.g. “Computer Science Books” or “Biology Books”")
        b_ref = QPushButton(); b_ref.setIcon(icons.refresh_icon()); b_ref.setToolTip("Look for new or removed files in your folders"); b_ref.clicked.connect(self.rescan_all)
        b_ref.setFixedWidth(34)
        head.addWidget(title); head.addSpacing(10); head.addWidget(self.filter, 1); head.addStretch(1)
        for b in (b_ref, b_open, b_coll, b_add): head.addWidget(b)
        root.addLayout(head)

        split = QSplitter(); split.setChildrenCollapsible(False)
        self.cats = CategoryTree(); self.cats.setHeaderHidden(True); self.cats.setIconSize(QSize(18, 18)); self.cats.setIndentation(14)
        self.cats.setAcceptDrops(True); self.cats.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.cats.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); self.cats.setMinimumWidth(200)
        self.cats.currentItemChanged.connect(lambda *_: self.refresh_files())
        self.cats.customContextMenuRequested.connect(self._cat_menu); self.cats.filesDropped.connect(self._assign)
        split.addWidget(self.cats)

        right = QWidget(); rl = QVBoxLayout(right); rl.setContentsMargins(0, 0, 0, 0); rl.setSpacing(4)
        self.heading = QLabel(""); self.heading.setStyleSheet("font-weight:700;font-size:11.5pt")
        self.status = QLabel(""); self.status.setStyleSheet("color:%s" % MUTED)
        self.b_grid = QToolButton(); self.b_grid.setText("Covers"); self.b_grid.setToolTip("Show book covers")
        self.b_list = QToolButton(); self.b_list.setText("List"); self.b_list.setToolTip("Show a detailed list")
        for b in (self.b_grid, self.b_list): b.setCheckable(True); b.setAutoRaise(False); b.setStyleSheet("QToolButton{padding:3px 12px}")
        self._view_group = QButtonGroup(self); self._view_group.setExclusive(True)
        self._view_group.addButton(self.b_grid); self._view_group.addButton(self.b_list)
        (self.b_list if self.store.setting("libraryView") == "list" else self.b_grid).setChecked(True)
        self.b_grid.clicked.connect(lambda: self._set_view("grid")); self.b_list.clicked.connect(lambda: self._set_view("list"))
        hl = QHBoxLayout(); hl.addWidget(self.heading); hl.addStretch(); hl.addWidget(self.status); hl.addSpacing(8)
        hl.addWidget(self.b_grid); hl.addWidget(self.b_list); rl.addLayout(hl)
        self.grid = CoverList(); self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setIconSize(QSize(124, 160)); self.grid.setGridSize(QSize(158, 236)); self.grid.setSpacing(6)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust); self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setWordWrap(True); self.grid.setTextElideMode(Qt.TextElideMode.ElideRight); self.grid.setUniformItemSizes(True)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.setDragEnabled(True); self.grid.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(lambda pos: self._file_menu(self.grid, pos))
        self.grid.itemActivated.connect(lambda it: self.openFile.emit(it.data(Qt.ItemDataRole.UserRole)))
        self.grid.itemDoubleClicked.connect(lambda it: self.openFile.emit(it.data(Qt.ItemDataRole.UserRole)))
        self.grid.verticalScrollBar().valueChanged.connect(lambda _: QTimer.singleShot(40, self._cover_tick))
        self._covers, self._ph_cache = {}, {}
        self.files = FileTree(); self.files.setColumnCount(6)
        self.files.setHeaderLabels(["Name", "Type", "Folder", "Collections", "Size", "Match"])
        self.files.setRootIsDecorated(False); self.files.setAlternatingRowColors(True); self.files.setIconSize(QSize(18, 18))
        self.files.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.files.setDragEnabled(True); self.files.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); self.files.setUniformRowHeights(True)
        self.files.customContextMenuRequested.connect(lambda pos: self._file_menu(self.files, pos))
        self.files.itemActivated.connect(lambda it, _c: self.openFile.emit(it.data(0, Qt.ItemDataRole.UserRole)))
        h = self.files.header(); h.setStretchLastSection(False); h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c, w in ((1, 70), (2, 150), (3, 170), (4, 80), (5, 190)): h.setSectionResizeMode(c, QHeaderView.ResizeMode.Interactive); self.files.setColumnWidth(c, w)
        self.empty = QLabel(); self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter); self.empty.setWordWrap(True)
        self.empty.setTextFormat(Qt.TextFormat.RichText); self.empty.setOpenExternalLinks(False)
        self.empty.setStyleSheet("color:%s;font-size:11pt;padding:30px" % MUTED)
        self.stack = QStackedWidget(); self.stack.addWidget(self.grid); self.stack.addWidget(self.files); self.stack.addWidget(self.empty)
        rl.addWidget(self.stack, 1)
        self.hint = QLabel("Tip: drag files onto a collection on the left to organize them. Your files are never moved or changed.")
        self.hint.setStyleSheet("color:%s;font-size:9pt" % FAINT); rl.addWidget(self.hint)
        split.addWidget(right); split.setStretchFactor(1, 1); split.setSizes([260, 900])
        root.addWidget(split, 1)
        QShortcut(QKeySequence("Delete"), self.files, activated=self._delete_key)
        QShortcut(QKeySequence("Delete"), self.grid, activated=self._delete_key)
        self.refresh()

    def minimumSizeHint(self):
        return QSize(320, 200)          # lets the window (and the dictionary panel) resize freely

    # ----- categories -----
    def _sel(self):
        it = self.cats.currentItem()
        d = it.data(0, Qt.ItemDataRole.UserRole) if it else None
        return d or ("all", None)

    def refresh(self):
        """Rebuild the left list (keeps the selection) and the file list."""
        keep = self._sel()
        self.cats.blockSignals(True); self.cats.clear()
        m = self.model
        def add(parent, text, data, icon=None, expand=False):
            it = QTreeWidgetItem(parent, [text]) if parent else QTreeWidgetItem([text])
            it.setData(0, Qt.ItemDataRole.UserRole, data)
            if icon: it.setIcon(0, icon)
            if not parent: self.cats.addTopLevelItem(it)
            return it
        add(None, "All files  (%d)" % len(m.all_paths()), ("all", None), icons.library_icon())
        add(None, "Recently opened  (%d)" % len(self.store.recent()), ("recent", None), icons.update_icon())
        self.cats.addTopLevelItem(_heading("FOLDERS"))
        roots = self.store.folders()
        if not roots:
            h = QTreeWidgetItem(["  No folder added yet"]); h.setFlags(Qt.ItemFlag.NoItemFlags); self.cats.addTopLevelItem(h)
        def add_node(parent, node, is_root):
            it = QTreeWidgetItem(parent) if parent else QTreeWidgetItem()
            it.setText(0, "%s  (%d)" % (node["name"], node["count"]))
            it.setIcon(0, self._ico_folder); it.setToolTip(0, node["path"])
            it.setData(0, Qt.ItemDataRole.UserRole, ("root" if is_root else "dir", node["path"]))
            if not parent: self.cats.addTopLevelItem(it)
            for ch in node["children"]: add_node(it, ch, False)
            return it
        for r in roots:
            it = add_node(None, m.folder_tree(r), True)
            it.setExpanded(True)
            if not os.path.isdir(r): it.setText(0, it.text(0) + "  — not found")
        self.cats.addTopLevelItem(_heading("MY COLLECTIONS"))
        colls = self.store.collections()
        if not colls:
            h = QTreeWidgetItem(["  Make one with “New collection”"]); h.setFlags(Qt.ItemFlag.NoItemFlags); self.cats.addTopLevelItem(h)
        for c in colls:
            add(None, "%s  (%d)" % (c["name"], len(m.collection_paths(c["id"]))), ("collection", c["id"]), self._ico_coll)
        # restore selection
        target = None
        def walk(it):
            nonlocal target
            if it.data(0, Qt.ItemDataRole.UserRole) == keep: target = it
            for i in range(it.childCount()): walk(it.child(i))
        for i in range(self.cats.topLevelItemCount()): walk(self.cats.topLevelItem(i))
        self.cats.setCurrentItem(target or self.cats.topLevelItem(0))
        self.cats.blockSignals(False)
        self.refresh_files()

    # ----- file list -----
    def _paths_for(self, sel):
        kind, key = sel
        m = self.model
        if kind == "recent": return list(self.store.recent())
        if kind in ("root", "dir"): return m.folder_paths(key)
        if kind == "collection": return m.collection_paths(key)
        return m.all_paths()

    def refresh_files(self):
        sel = self._sel(); paths = self._paths_for(sel)
        q = self.filter.text().strip()
        hits = None
        if q:
            hits = self.model.search(q, limit=500, paths=paths)
            rows = [(h["path"], h) for h in hits]
        else:
            rows = [(p, None) for p in paths]
        self.files.setSortingEnabled(False); self.files.clear(); self.grid.clear()
        cmap = self.model.collection_map()
        for p, hit in rows:
            inf = self.model.info(p)
            colls = ", ".join(cmap.get(norm(p), []))
            kind = library.kind_label(p)
            it = FileItem([inf["name"], kind, inf["folder"], colls, library.human_size(inf["size"]), reason_text(hit) if hit else ""])
            it.setIcon(0, self._ico_pdf)
            it.setData(0, Qt.ItemDataRole.UserRole, p)
            for c, v in enumerate((inf["name"].lower(), kind.lower(), inf["folder"].lower(), colls.lower(), inf["size"], "")):
                it.setData(c, Qt.ItemDataRole.UserRole + 1, v)
            tip = p + ("\n" + inf["title"] if inf["title"] else "")
            for c in range(6): it.setToolTip(c, tip)
            self.files.addTopLevelItem(it)
            g = QListWidgetItem(self._covers.get(norm(p)) or self._placeholder_for(p), inf["name"])
            g.setData(Qt.ItemDataRole.UserRole, p); g.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            g.setToolTip(tip + (("\nCollection: " + colls) if colls else "")); self.grid.addItem(g)
        QTimer.singleShot(0, self._cover_tick)
        self.files.setColumnHidden(5, not q)
        if not q:
            self.files.setSortingEnabled(True); self.files.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        names = {"all": "All files", "recent": "Recently opened"}
        kind, key = sel
        if kind in names: title = names[kind]
        elif kind == "collection": title = (self.store.collection(key) or {}).get("name", "Collection")
        else: title = os.path.basename(str(key).rstrip("\\/")) or str(key)
        self.heading.setText("%s — %d file%s" % (title, len(rows), "" if len(rows) == 1 else "s") if not q else
                             "“%s” in %s — %d found" % (q, title, len(rows)))
        # empty states
        if rows:
            self.stack.setCurrentIndex(self._view_page())
        else:
            if q:
                msg = "Nothing matches “%s” here.<br><span style='font-size:9.5pt'>Words must appear in a file's name, folder, collection, " \
                      "title or its first pages. Subjects like “computer science” also match related books.</span>" % q
            elif kind == "collection":
                msg = "This collection is empty.<br><span style='font-size:9.5pt'>Right-click files → <b>Add to collection</b>, or drag them here.</span>"
            elif not self.store.folders() and kind in ("all", "root", "dir"):
                msg = ("<b style='font-size:14pt'>Find all your books in one place</b><br><br>Click <b>Add folder</b> and choose where your PDFs, Word files, EPUB books or presentations are. "
                       "VerbaPage lists them by folder name, and you can group them into your own collections "
                       "like “Computer Science Books”.")
            else:
                msg = "No files here yet."
            self.empty.setText(msg); self.stack.setCurrentIndex(2)

    def _placeholder_for(self, path):
        e = library.ext_of(path)
        if e not in self._ph_cache: self._ph_cache[e] = placeholder_icon(124, "" if e == ".pdf" else e.strip(".").upper())
        return self._ph_cache[e]

    # ----- covers / view switch -----
    def _view_page(self):
        return 0 if self.b_grid.isChecked() else 1

    def _set_view(self, mode):
        self.store.set_settings({"libraryView": mode})
        if self.stack.currentIndex() != 2: self.stack.setCurrentIndex(self._view_page())
        QTimer.singleShot(0, self._cover_tick)

    def showEvent(self, e):
        super().showEvent(e); QTimer.singleShot(60, self._cover_tick)

    def resizeEvent(self, e):
        super().resizeEvent(e); QTimer.singleShot(120, self._cover_tick)

    def _cover_tick(self):
        """Draw the first page of a few visible books, then repeat: the window stays responsive."""
        if not self.isVisible() or self.stack.currentIndex() != 0: return
        vp = self.grid.viewport().rect().adjusted(0, -260, 0, 260); done = 0
        for i in range(self.grid.count()):
            it = self.grid.item(i); p = it.data(Qt.ItemDataRole.UserRole); k = norm(p)
            if k in self._covers: 
                if it.icon().cacheKey() != self._covers[k].cacheKey(): it.setIcon(self._covers[k])
                continue
            if not vp.intersects(self.grid.visualItemRect(it)): continue
            self._covers[k] = first_page_icon(p, 124); it.setIcon(self._covers[k]); done += 1
            if done >= 3: break
        if done: QTimer.singleShot(10, self._cover_tick)

    # ----- actions -----
    def selected_paths(self):
        if self.stack.currentIndex() == 0:
            return [i.data(Qt.ItemDataRole.UserRole) for i in self.grid.selectedItems()]
        return [i.data(0, Qt.ItemDataRole.UserRole) for i in self.files.selectedItems()]

    def add_folder_dialog(self):
        start = self.store.folders()[-1] if self.store.folders() else os.path.expanduser("~")
        d = QFileDialog.getExistingDirectory(self, "Choose a folder with your books and documents", start)
        if d:
            has_sub = any(os.path.isdir(os.path.join(d, x)) and not x.startswith(".") for x in os.listdir(d))
            recursive = True
            if has_sub:
                box = QMessageBox(self); box.setWindowTitle("Add folder"); box.setIcon(QMessageBox.Icon.Question)
                box.setText("Also add the folders inside “%s”?" % (os.path.basename(d) or d))
                box.setInformativeText("Only this folder: just the files that are directly inside it.\nInclude sub-folders: everything below it too.")
                inc = box.addButton("Include sub-folders", QMessageBox.ButtonRole.AcceptRole)
                only = box.addButton("Only this folder", QMessageBox.ButtonRole.AcceptRole)
                box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole); box.exec()
                if box.clickedButton() is only: recursive = False
                elif box.clickedButton() is not inc: return
            if not self.store.add_folder(d, recursive):
                QMessageBox.information(self, "Add folder", "That folder is already in your library."); return
            self.refresh(); self.scan(d)

    def new_collection(self, then_assign=None):
        name, ok = QInputDialog.getText(self, "New collection", "Name your collection (for example “Computer Science Books”):")
        if not ok or not name.strip(): return None
        cid = self.store.add_collection(name)
        if then_assign: self._assign(cid, then_assign)
        else: self.refresh()
        return cid

    def _assign(self, cid, paths):
        added = sum(1 for p in paths if self.store.assign(cid, p))
        self.refresh(); self._queue_new(paths)
        c = self.store.collection(cid)
        self.status.setText("Added %d file%s to “%s”" % (added, "" if added == 1 else "s", c["name"] if c else ""))

    def _delete_key(self):
        kind, key = self._sel()
        if kind == "collection":
            for p in self.selected_paths(): self.store.unassign(key, p)
            self.refresh()

    def _file_menu(self, widget, pos):
        paths = self.selected_paths()
        if not paths: return
        m = QMenu(self)
        m.addAction("Open").triggered.connect(lambda: [self.openFile.emit(p) for p in paths])
        sub = m.addMenu("Add to collection")
        for c in self.store.collections():
            sub.addAction(c["name"]).triggered.connect(lambda _=False, cid=c["id"]: self._assign(cid, paths))
        if self.store.collections(): sub.addSeparator()
        sub.addAction("New collection…").triggered.connect(lambda: self.new_collection(then_assign=paths))
        kind, key = self._sel()
        if kind == "collection":
            m.addAction("Remove from this collection").triggered.connect(lambda: ([self.store.unassign(key, p) for p in paths], self.refresh()))
        m.addSeparator()
        m.addAction("Show in folder").triggered.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(paths[0]))))
        m.addAction("Copy path").triggered.connect(lambda: QGuiApplication.clipboard().setText("\n".join(paths)))
        m.exec(widget.viewport().mapToGlobal(pos))

    def _cat_menu(self, pos):
        it = self.cats.itemAt(pos)
        d = it.data(0, Qt.ItemDataRole.UserRole) if it else None
        if not d: return
        m = QMenu(self); kind, key = d
        if kind == "root":
            m.addAction("Rescan this folder").triggered.connect(lambda: self.scan(key))
            m.addAction("Show in file explorer").triggered.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(key)))
            m.addAction("Remove folder from library").triggered.connect(lambda: self._remove_folder(key))
        elif kind == "dir":
            m.addAction("Show in file explorer").triggered.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(key)))
        elif kind == "collection":
            m.addAction("Rename…").triggered.connect(lambda: self._rename(key))
            m.addAction("Delete collection").triggered.connect(lambda: self._delete_collection(key))
        else:
            return
        m.exec(self.cats.viewport().mapToGlobal(pos))

    def _remove_folder(self, path):
        self.store.remove_folder(path); self.refresh()
        self.status.setText("Folder removed from the library. Your files were not touched.")

    def _rename(self, cid):
        c = self.store.collection(cid)
        name, ok = QInputDialog.getText(self, "Rename collection", "New name:", text=c["name"])
        if ok and name.strip(): self.store.rename_collection(cid, name); self.refresh()

    def _delete_collection(self, cid):
        c = self.store.collection(cid)
        if QMessageBox.question(self, "Delete collection", "Delete the collection “%s”?\n\nYour PDF files stay exactly where they are; "
                                "only this group is removed." % c["name"]) == QMessageBox.StandardButton.Yes:
            self.store.delete_collection(cid); self.refresh()

    # ----- scanning and indexing -----
    def start(self):
        """Called a moment after the window opens: refresh every folder, then index new files."""
        self.rescan_all()
        self._queue_new(self.model.all_paths())

    def rescan_all(self):
        for r in self.store.folders(): self.scan(r)
        if not self.store.folders(): self.refresh()

    def scan(self, root):
        self._pending_scans += 1
        self.status.setText("Looking for your files…")
        def work():
            try: files = library.scan_folder(root, recursive=self.store.is_recursive(root))
            except Exception: files = None
            self.bridge.done.emit(root, files)
        threading.Thread(target=work, daemon=True).start()

    def _scanned(self, root, files):
        self._pending_scans = max(0, self._pending_scans - 1)
        if files is not None and norm(root) in [norm(f) for f in self.store.folders()]:
            self.model.set_scan(root, files)
            self._queue_new([p for p, *_ in files])
        if self._pending_scans == 0:
            self.status.setText(""); self.model.heal(); self.refresh()

    def _queue_new(self, paths):
        pend = set(norm(p) for p in self.model.pending())
        for p in paths:
            if norm(p) in pend and p not in self._queue: self._queue.append(p)
        self._queue_total = max(self._queue_total, len(self._queue))
        if self._queue and not getattr(self, "_indexing", False):
            self._indexing = True; QTimer.singleShot(60, self._index_next)

    def _index_next(self):
        if not self._queue:
            self._indexing = False; self._queue_total = 0
            self.model.save_cache(); self.model.heal()
            if self._pending_scans == 0: self.status.setText("")
            return
        p = self._queue.pop(0)
        self.model.index_file(p)
        done = self._queue_total - len(self._queue)
        if done % 25 == 0: self.model.save_cache()
        if self._pending_scans == 0: self.status.setText("Preparing search… %d / %d" % (done, self._queue_total))
        QTimer.singleShot(8, self._index_next)


# ------------------------------------------------------------------ global search window
class SearchDialog(QDialog):
    """Ctrl+K: type a name, a topic or a subject (like “computer science”) and open the file."""
    openFile = Signal(str)

    def __init__(self, store, model, parent=None):
        super().__init__(parent)
        self.store, self.model = store, model
        self.setWindowTitle("Search all files"); self.resize(680, 500)
        lay = QVBoxLayout(self); lay.setContentsMargins(16, 14, 16, 12); lay.setSpacing(8)
        t = QLabel("Search all your files"); t.setStyleSheet("font-family:%s;font-size:14pt;font-weight:700" % SERIF)
        self.box = QLineEdit(); self.box.setPlaceholderText("Name, topic or subject — for example “computer science”, “biology”, “calculus”")
        self.box.setClearButtonEnabled(True); self.box.setMinimumHeight(34)
        self.list = QListWidget(); self.list.setIconSize(QSize(18, 18)); self.list.setWordWrap(True)
        self.foot = QLabel(""); self.foot.setStyleSheet("color:%s;font-size:9pt" % MUTED); self.foot.setWordWrap(True)
        lay.addWidget(t); lay.addWidget(self.box); lay.addWidget(self.list, 1); lay.addWidget(self.foot)
        self._ico = icons.pages_icon()
        self._timer = QTimer(self); self._timer.setSingleShot(True); self._timer.timeout.connect(self._run)
        self.box.textChanged.connect(lambda _: self._timer.start(120))
        self.box.installEventFilter(self)
        self.list.itemActivated.connect(self._open); self.list.itemDoubleClicked.connect(self._open)
        self.box.returnPressed.connect(self._enter)

    def eventFilter(self, obj, ev):
        if obj is self.box and ev.type() == ev.Type.KeyPress and ev.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.list.setFocus(); return False
        return super().eventFilter(obj, ev)

    def popup(self):
        self.box.selectAll(); self._run(); self.show(); self.raise_(); self.activateWindow(); self.box.setFocus()

    def _run(self):
        q = self.box.text().strip(); self.list.clear()
        total = len(self.model.all_paths())
        if not total:
            self.foot.setText("No files to search yet. Open the Library and use “Add folder” to add your PDFs."); return
        if not q:
            hits = [{"path": p, "reasons": [], "collections": self.model.collection_names(p)} for p in self.store.recent()[:8]]
            self.foot.setText("Recent files. Type to search %d files by name, folder, collection, title and contents." % total)
        else:
            hits = self.model.search(q, limit=60)
            subj = next((h.get("subject") for h in hits if h.get("subject")), None)
            self.foot.setText(("%d found" % len(hits)) + ("  ·  recognised subject: %s (related books included)" % subj if subj else "") if hits
                              else "Nothing found. Try fewer words, or a subject like “biology”.")
        for h in hits:
            inf = self.model.info(h["path"])
            sub = [inf["folder"]] + (["Collection: " + ", ".join(h["collections"])] if h.get("collections") else [])
            if q: sub.append(reason_text(h))
            it = QListWidgetItem("%s\n%s" % (inf["name"], "   ·   ".join(sub)))
            it.setIcon(self._ico); it.setData(Qt.ItemDataRole.UserRole, h["path"]); it.setToolTip(h["path"])
            self.list.addItem(it)
        if self.list.count(): self.list.setCurrentRow(0)

    def _enter(self):
        it = self.list.currentItem() or (self.list.item(0) if self.list.count() else None)
        if it: self._open(it)

    def _open(self, it):
        p = it.data(Qt.ItemDataRole.UserRole)
        self.accept(); self.openFile.emit(p)