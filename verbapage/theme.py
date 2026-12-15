"""Colours and the style sheet (QSS) for VerbaPage.

QSS is Qt's version of CSS:   Widget { property: value; }
The colours come from the VerbaPage logo. Change a value in PALETTE and it changes everywhere.

PALETTE MAP
  navy     main text, icons, primary buttons          teal     accent (selected tab, links, badges)
  paper    window background (behind everything)       panel    toolbar, menu bar, status bar, dock titles
  card     lists, text boxes, welcome card             field    input boxes (search, zoom)
  line     borders and separators                      hover    mouse-over colour
  select   selected row / pressed button
"""
# ============================================================================
#  CHANGE THE LOOK HERE
#  1) Pick a ready-made theme: set THEME to "clean", "paper" or "blue".
#  2) Or make your own: change any hex colour in the theme you use (for example the
#     "teal" and "primary" lines to change the accent colour of buttons and tabs).
# ============================================================================
THEME = "clean"

THEMES = {
    # neutral white/grey with a teal accent
    "clean": {"text": "#1f2937", "primary": "#0f766e", "primary_hover": "#115e59", "on_primary": "#ffffff",
              "teal": "#14b8a6", "teal_dark": "#0f766e", "paper": "#f3f4f6", "panel": "#ffffff", "card": "#ffffff",
              "field": "#f3f4f6", "line": "#e2e5ea", "hover": "#eceff3", "select": "#d9f3ef", "soft": "#d9f3ef",
              "muted": "#5f6b7a", "faint": "#98a2b3", "pdf_bg": "#4b5563", "alt_row": "#f9fafb"},
    # warm cream taken from the logo
    "paper": {"text": "#1f2a5a", "primary": "#1f2a5a", "primary_hover": "#2d3b7d", "on_primary": "#ffffff",
              "teal": "#1fa6a0", "teal_dark": "#13867f", "paper": "#f6f0e2", "panel": "#fff8ea", "card": "#ffffff",
              "field": "#f6efdc", "line": "#e4d9c0", "hover": "#f0e6cf", "select": "#d3eeeb", "soft": "#cdeeea",
              "muted": "#5b6488", "faint": "#9aa0b9", "pdf_bg": "#3b4263", "alt_row": "#fffaf0"},
    # cool blue
    "blue": {"text": "#16233b", "primary": "#2563eb", "primary_hover": "#1d4ed8", "on_primary": "#ffffff",
             "teal": "#3b82f6", "teal_dark": "#1d4ed8", "paper": "#eef2f8", "panel": "#ffffff", "card": "#ffffff",
             "field": "#eef2f8", "line": "#dbe2ee", "hover": "#e6ecf6", "select": "#dbe8ff", "soft": "#dbe8ff",
             "muted": "#5a6a85", "faint": "#94a3bb", "pdf_bg": "#475569", "alt_row": "#f7f9fd"},
}
PALETTE = dict(THEMES.get(THEME, THEMES["clean"]))
PALETTE["navy"] = PALETTE["text"]            # old name, still used in a few places
NAVY, TEAL, TEAL_D = PALETTE["text"], PALETTE["teal"], PALETTE["teal_dark"]
MUTED, FAINT, LINE = PALETTE["muted"], PALETTE["faint"], PALETTE["line"]
ACCENT = TEAL
SERIF = '"Georgia", "Noto Serif", serif'

_QSS = """
/* ---------- base: font, text colour, window background ---------- */
* { font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif; font-size: 10pt; color: @text@; }
QMainWindow, QDockWidget, QDialog, QStackedWidget > QWidget { background: @paper@; }
QToolTip { background: @text@; color: #ffffff; border: 0; padding: 5px 8px; }

/* ---------- lines that separate the areas ---------- */
QMainWindow::separator { background: @paper@; width: 5px; height: 5px; border-left: 1px solid @line@; border-right: 1px solid @line@; }
QMainWindow::separator:hover { background: @select@; }
QDockWidget { border: 1px solid @line@; }
QDockWidget::title { background: @panel@; padding: 6px 10px; font-weight: 600; border-bottom: 1px solid @line@; }
QTabWidget::pane { border: 0; border-top: 1px solid @line@; }

/* ---------- menu bar and menus (kept slim) ---------- */
QMenuBar { background: @panel@; border-bottom: 1px solid @line@; padding: 0 6px; }
QMenuBar::item { padding: 3px 10px; border-radius: 5px; background: transparent; }
QMenuBar::item:selected { background: @hover@; }
QMenu { background: @card@; border: 1px solid @line@; border-radius: 10px; padding: 5px; }
QMenu::item { padding: 6px 26px 6px 12px; border-radius: 6px; }
QMenu::item:selected { background: @select@; color: @text@; }
QMenu::item:disabled { color: @faint@; }
QMenu::separator { height: 1px; background: @line@; margin: 4px 8px; }

/* ---------- toolbar (top bar with the icons, kept slim) ---------- */
QToolBar { background: @panel@; border: 0; border-bottom: 1px solid @line@; padding: 4px 10px; margin: 0; spacing: 3px; }
QToolBar::separator { background: @line@; width: 1px; margin: 6px 7px; }
QToolButton { border: 1px solid transparent; border-radius: 7px; padding: 3px 6px; min-width: 22px; min-height: 22px; }
QToolButton:hover { background: @hover@; border-color: @line@; }
QToolButton:pressed, QToolButton:checked { background: @select@; border-color: @teal@; }
QToolButton::menu-indicator { width: 0; }

/* ---------- text boxes, drop-downs ---------- */
QLineEdit, QComboBox { background: @field@; border: 1px solid @line@; border-radius: 7px; padding: 1px 8px; min-height: 22px; selection-background-color: @select@; selection-color: @text@; }
QPlainTextEdit { background: @card@; border: 1px solid @line@; border-radius: 8px; padding: 6px 8px; selection-background-color: @select@; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { background: @card@; border: 1px solid @teal@; }
QComboBox::drop-down { border: 0; width: 20px; }
QComboBox QAbstractItemView { background: @card@; border: 1px solid @line@; selection-background-color: @select@; selection-color: @text@; outline: 0; }

/* ---------- tabs (documents, Pages / My words / Notes, Meaning / Explanation) ---------- */
QTabBar { background: transparent; }
QTabBar::tab { padding: 5px 14px; margin-right: 2px; border: 0; border-bottom: 2px solid transparent; color: @muted@; background: transparent; }
QTabBar::tab:hover { color: @text@; background: @hover@; border-top-left-radius: 7px; border-top-right-radius: 7px; }
QTabBar::tab:selected { color: @teal_dark@; border-bottom: 2px solid @teal@; font-weight: 600; }
QTabBar::tab:disabled { color: @faint@; }

/* ---------- lists and the dictionary text area ---------- */
QListWidget, QTreeWidget { background: @card@; border: 1px solid @line@; border-radius: 8px; padding: 3px; outline: 0; alternate-background-color: @alt_row@; }
QListWidget::item { padding: 8px 9px; border-radius: 6px; margin: 1px 0; }
QListWidget::item:hover, QTreeWidget::item:hover { background: @hover@; }
QListWidget::item:selected, QTreeWidget::item:selected { background: @select@; color: @text@; }
QTreeWidget::item { padding: 5px 4px; border-radius: 5px; }
QHeaderView::section { background: @panel@; border: 0; border-bottom: 1px solid @line@; padding: 5px 8px; color: @muted@; font-weight: 600; }
QTextBrowser { background: @card@; border: 1px solid @line@; border-radius: 8px; padding: 8px; }
QSplitter::handle { background: @paper@; width: 6px; }

/* ---------- buttons ---------- */
QPushButton { background: @card@; border: 1px solid @line@; border-radius: 8px; padding: 4px 14px; min-height: 22px; }
QPushButton:hover { background: @hover@; }
QPushButton:pressed { background: @select@; }
QPushButton:disabled { color: @faint@; background: @panel@; }
QPushButton[primary="true"] { background: @primary@; border: 1px solid @primary@; color: @on_primary@; font-weight: 600; }
QPushButton[primary="true"]:hover { background: @primary_hover@; border-color: @primary_hover@; }
QPushButton[primary="true"]:disabled { background: #a9aecb; border-color: #a9aecb; color: #ffffff; }

/* ---------- welcome card ---------- */
QFrame#card { background: @card@; border: 1px solid @line@; border-radius: 16px; }
QFrame#card QLabel { background: transparent; }

/* ---------- progress bar (updates) ---------- */
QProgressBar { background: @field@; border: 1px solid @line@; border-radius: 7px; height: 14px; text-align: center; color: transparent; }
QProgressBar::chunk { background: @teal@; border-radius: 6px; }

/* ---------- scroll bars ---------- */
QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar::handle:vertical { background: @line@; border-radius: 4px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: @faint@; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QScrollBar::handle:horizontal { background: @line@; border-radius: 4px; min-width: 36px; }
QScrollBar::handle:horizontal:hover { background: @faint@; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---------- status bar (bottom line) ---------- */
QStatusBar { background: @panel@; border-top: 1px solid @line@; color: @muted@; min-height: 18px; }
QStatusBar QLabel { color: @muted@; }
QStatusBar::item { border: 0; }
"""


def _build(t):
    for k, v in PALETTE.items():
        t = t.replace("@%s@" % k, v)
    return t


QSS = _build(_QSS)

# Style used INSIDE the dictionary panel's text (it is HTML, so it has its own small style sheet).
PANEL_CSS = _build("""
h2 { font-size: 19pt; margin: 0; }
p, li { font-size: 11.5pt; line-height: 135%; }
ol { margin-top: 2px; }
ul { margin-top: 2px; margin-bottom: 4px; }
li { margin-bottom: 9px; }
.muted { color: @muted@; }
""")