"""Colours and the application style sheet."""
ACCENT = "#2f6fe4"

QSS = """
* { font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif; font-size: 10pt; color: #1f2933; }
QMainWindow, QDockWidget, QDialog, QStackedWidget > QWidget { background: #f4f6f9; }
QToolTip { background: #1f2933; color: #fff; border: 0; padding: 5px 8px; }

QToolBar { background: #ffffff; border: 0; border-bottom: 1px solid #dfe4ec; padding: 6px 10px; spacing: 4px; }
QToolBar::separator { background: #e2e6ed; width: 1px; margin: 5px 8px; }
QToolButton { border: 0; border-radius: 8px; padding: 6px 8px; }
QToolButton:hover { background: #eceff5; }
QToolButton:pressed, QToolButton:checked { background: #dce8fd; }

QMenuBar { background: #ffffff; border-bottom: 1px solid #eef0f4; padding: 2px 6px; }
QMenuBar::item { padding: 5px 10px; border-radius: 6px; background: transparent; }
QMenuBar::item:selected { background: #eceff5; }
QMenu { background: #fff; border: 1px solid #dfe4ec; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 7px 26px 7px 14px; border-radius: 6px; }
QMenu::item:selected { background: #e8f0fe; color: #1f2933; }
QMenu::separator { height: 1px; background: #e9ecf2; margin: 5px 8px; }

QLineEdit, QComboBox, QPlainTextEdit { background: #f0f2f6; border: 1px solid transparent; border-radius: 15px; padding: 5px 12px; selection-background-color: #bcd3fb; }
QPlainTextEdit { border-radius: 10px; background: #fff; border: 1px solid #dfe4ec; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { background: #fff; border: 1px solid #2f6fe4; }
QComboBox::drop-down { border: 0; width: 22px; }
QComboBox QAbstractItemView { background: #fff; border: 1px solid #dfe4ec; selection-background-color: #e8f0fe; selection-color: #1f2933; outline: 0; }

QTabWidget::pane { border: 0; }
QTabBar { background: transparent; }
QTabBar::tab { padding: 9px 16px; margin-right: 2px; border: 0; border-bottom: 2px solid transparent; color: #66707d; background: transparent; }
QTabBar::tab:hover { color: #1f2933; background: #eef1f6; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { color: #2f6fe4; border-bottom: 2px solid #2f6fe4; font-weight: 600; }
QTabBar::tab:disabled { color: #b8bfc9; }

QDockWidget::title { background: #f4f6f9; padding: 10px 12px; font-weight: 600; }

QListWidget { background: #fff; border: 1px solid #e3e7ee; border-radius: 12px; padding: 5px; outline: 0; }
QListWidget::item { padding: 9px 10px; border-radius: 8px; margin: 1px 0; }
QListWidget::item:hover { background: #f1f4f9; }
QListWidget::item:selected { background: #e3edfd; color: #1f2933; }
QTextBrowser { background: #fff; border: 1px solid #e3e7ee; border-radius: 12px; padding: 8px; }

QPushButton { background: #fff; border: 1px solid #d6dce6; border-radius: 9px; padding: 8px 16px; }
QPushButton:hover { background: #f1f4f9; }
QPushButton:disabled { color: #a9b0bb; background: #f4f6f9; }
QPushButton[primary="true"] { background: #2f6fe4; border: 0; color: #fff; font-weight: 600; }
QPushButton[primary="true"]:hover { background: #2559bd; }
QPushButton[primary="true"] { color: #ffffff; }
QPushButton[primary="true"]:disabled { background: #b4c9f2; color: #ffffff; }

QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar::handle:vertical { background: #c3cad5; border-radius: 4px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: #a7b0be; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QScrollBar::handle:horizontal { background: #c3cad5; border-radius: 4px; min-width: 36px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QStatusBar { background: #fff; border-top: 1px solid #e3e7ee; color: #66707d; }
QStatusBar QLabel { color: #66707d; }
"""

# CSS used inside the dictionary panel's HTML
PANEL_CSS = """
h2 { font-size: 20pt; margin: 0; }
p, li { font-size: 10.5pt; }
ol { margin-top: 2px; }
li { margin-bottom: 7px; }
.muted { color: #7a8493; }
"""
