"""Colours and the style sheet (QSS) for Word Clicker.

QSS is Qt's version of CSS:   Widget { property: value; }
Change a colour here and it changes everywhere that widget is used.

COLOUR MAP (change these hex codes to re-colour the whole app):
  #d9e2ee  window background (the area behind everything)
  #e8eef6  panels: toolbar, menu bar, status bar, dock titles, menus
  #f1f5fa  cards: lists, dictionary text, buttons, text boxes
  #dde6f1  input fields (search box, zoom box)
  #bccade  lines / borders that separate things
  #d0dbea  hover colour (mouse over a button or list row)
  #cddcf6  selected row / pressed button
  #1c2733  main text          #55657a  quieter text        #7a889b  disabled text
  #2f6fe4  accent (blue)      #2559bd  accent when hovered
"""
ACCENT = "#2f6fe4"

QSS = """
/* ---------- base: font, text colour, window background ---------- */
* { font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif; font-size: 10pt; color: #1c2733; }
QMainWindow, QDockWidget, QDialog, QStackedWidget > QWidget { background: #d9e2ee; }
QToolTip { background: #1c2027; color: #ffffff; border: 0; padding: 5px 8px; }

/* ---------- lines that separate the areas ---------- */
QMainWindow::separator { background: #d9e2ee; width: 6px; height: 6px; border-left: 1px solid #bccade; border-right: 1px solid #bccade; }
QMainWindow::separator:hover { background: #cddcf6; }
QDockWidget { border: 1px solid #bccade; }
QDockWidget::title { background: #e8eef6; padding: 10px 12px; font-weight: 600; border-bottom: 1px solid #bccade; }
QTabWidget::pane { border: 0; border-top: 1px solid #bccade; }

/* ---------- menu bar and menus ---------- */
QMenuBar { background: #e8eef6; border-bottom: 1px solid #bccade; padding: 2px 6px; }
QMenuBar::item { padding: 6px 12px; border-radius: 6px; background: transparent; }
QMenuBar::item:selected { background: #d0dbea; }
QMenu { background: #f1f5fa; border: 1px solid #bccade; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 28px 8px 14px; border-radius: 6px; }
QMenu::item:selected { background: #cddcf6; color: #1c2733; }
QMenu::separator { height: 1px; background: #bccade; margin: 5px 8px; }

/* ---------- toolbar (top bar with the icons) ---------- */
QToolBar { background: #e8eef6; border: 0; border-bottom: 1px solid #bccade; padding: 6px 10px; spacing: 4px; }
QToolBar::separator { background: #bccade; width: 1px; margin: 6px 9px; }
QToolButton { border: 1px solid transparent; border-radius: 8px; padding: 5px 8px; min-width: 24px; min-height: 24px; }
QToolButton:hover { background: #d0dbea; border-color: #bccade; }
QToolButton:pressed, QToolButton:checked { background: #cddcf6; border-color: #2f6fe4; }
QToolButton::menu-indicator { width: 0; }

/* ---------- text boxes, drop-downs ---------- */
QLineEdit, QComboBox { background: #dde6f1; border: 1px solid #bccade; border-radius: 8px; padding: 4px 10px; min-height: 24px; selection-background-color: #cddcf6; selection-color: #1c2733; }
QPlainTextEdit { background: #f1f5fa; border: 1px solid #bccade; border-radius: 8px; padding: 6px 8px; selection-background-color: #cddcf6; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { background: #f1f5fa; border: 1px solid #2f6fe4; }
QComboBox::drop-down { border: 0; width: 22px; }
QComboBox QAbstractItemView { background: #f1f5fa; border: 1px solid #bccade; selection-background-color: #cddcf6; selection-color: #1c2733; outline: 0; }

/* ---------- tabs (documents, Pages / My words / Notes, Meaning / Sentence / Paragraph) ---------- */
QTabBar { background: transparent; }
QTabBar::tab { padding: 9px 16px; margin-right: 2px; border: 0; border-bottom: 2px solid transparent; color: #55657a; background: transparent; }
QTabBar::tab:hover { color: #1c2733; background: #d0dbea; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { color: #2f6fe4; border-bottom: 2px solid #2f6fe4; font-weight: 600; }
QTabBar::tab:disabled { color: #7a889b; }

/* ---------- lists and the dictionary text area ---------- */
QListWidget { background: #f1f5fa; border: 1px solid #bccade; border-radius: 8px; padding: 4px; outline: 0; }
QListWidget::item { padding: 9px 10px; border-radius: 6px; margin: 1px 0; }
QListWidget::item:hover { background: #d0dbea; }
QListWidget::item:selected { background: #cddcf6; color: #1c2733; }
QTextBrowser { background: #f1f5fa; border: 1px solid #bccade; border-radius: 8px; padding: 8px; }

/* ---------- buttons ---------- */
QPushButton { background: #f1f5fa; border: 1px solid #bccade; border-radius: 8px; padding: 6px 16px; min-height: 24px; }
QPushButton:hover { background: #d0dbea; }
QPushButton:pressed { background: #cddcf6; }
QPushButton:disabled { color: #7a889b; background: #e8eef6; }
QPushButton[primary="true"] { background: #2f6fe4; border: 1px solid #2f6fe4; color: #ffffff; font-weight: 600; }
QPushButton[primary="true"]:hover { background: #2559bd; border-color: #2559bd; }
QPushButton[primary="true"]:disabled { background: #9db7ea; border-color: #9db7ea; color: #ffffff; }

/* ---------- welcome card ---------- */
QFrame#card { background: #f1f5fa; border: 1px solid #bccade; border-radius: 16px; }
QFrame#card QLabel { background: transparent; }

/* ---------- scroll bars ---------- */
QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar::handle:vertical { background: #bccade; border-radius: 4px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: #7a889b; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QScrollBar::handle:horizontal { background: #bccade; border-radius: 4px; min-width: 36px; }
QScrollBar::handle:horizontal:hover { background: #7a889b; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---------- status bar (bottom line) ---------- */
QStatusBar { background: #e8eef6; border-top: 1px solid #bccade; color: #55657a; }
QStatusBar QLabel { color: #55657a; }
"""

# Style used INSIDE the dictionary panel's text (it is HTML, so it has its own small style sheet).
PANEL_CSS = """
h2 { font-size: 20pt; margin: 0; }
p, li { font-size: 10.5pt; }
ol { margin-top: 2px; }
li { margin-bottom: 7px; }
.muted { color: #55657a; }
"""
