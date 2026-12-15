"""The window shown while VerbaPage updates itself: a live percentage, the steps, and a reassurance
that the user's library, notes and words are kept (they live in %APPDATA%, outside the program folder)."""
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from .theme import FAINT, MUTED, SERIF, TEAL_D

STEPS = ["Downloading", "Checking the file", "Saving a backup of your data", "Installing"]


class UpdateDialog(QDialog):
    def __init__(self, version, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Updating VerbaPage")
        self.setModal(True); self.setMinimumWidth(460)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.cancelled = False
        self._t0, self._last_got = time.time(), 0
        lay = QVBoxLayout(self); lay.setContentsMargins(26, 22, 26, 20); lay.setSpacing(6)
        head = QLabel("Updating to VerbaPage %s" % version); head.setStyleSheet("font-family:%s;font-size:15pt;font-weight:700" % SERIF)
        self.percent = QLabel("0%"); self.percent.setStyleSheet("font-size:34pt;font-weight:700;color:%s" % TEAL_D)
        self.bar = QProgressBar(); self.bar.setRange(0, 100); self.bar.setTextVisible(False); self.bar.setFixedHeight(14)
        self.stage = QLabel(STEPS[0] + "…"); self.stage.setStyleSheet("font-weight:600")
        self.detail = QLabel(" "); self.detail.setStyleSheet("color:%s" % MUTED)
        safe = QLabel("Your library, collections, notes, highlights and saved words are kept. "
                      "They are stored outside the program, so an update never removes them.")
        safe.setWordWrap(True); safe.setStyleSheet("color:%s;font-size:9pt;margin-top:8px" % FAINT)
        row = QHBoxLayout(); row.addStretch()
        self.cancel_btn = QPushButton("Cancel"); self.cancel_btn.clicked.connect(self._cancel); row.addWidget(self.cancel_btn)
        for w in (head, self.percent, self.bar, self.stage, self.detail, safe):
            lay.addWidget(w)
        lay.addLayout(row)

    def _cancel(self):
        self.cancelled = True; self.reject()

    def set_percent(self, p):
        p = max(0, min(100, int(p)))
        self.percent.setText("%d%%" % p); self.bar.setValue(p)

    def downloading(self, got, total, overall):
        self.set_percent(overall)
        dt = max(0.001, time.time() - self._t0)
        speed = got / dt / 1e6
        self.detail.setText("%.1f of %.1f MB  ·  %.1f MB/s" % (got / 1e6, total / 1e6, speed) if total else "%.1f MB" % (got / 1e6))

    def step(self, index, percent):
        """index into STEPS; percent = overall bar value."""
        self.stage.setText(STEPS[index] + "…"); self.set_percent(percent)
        if index > 0:
            self.detail.setText("Step %d of %d" % (index + 1, len(STEPS)))
        if index >= 3:
            self.cancel_btn.setEnabled(False)
