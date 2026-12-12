"""Checks the update logic. Run: python tests/test_updater.py  (the GitHub check needs internet)"""
import hashlib, http.server, os, sys, threading
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wordclicker import updater

# versions
assert updater.is_newer("1.2.0", "1.1.0") and updater.is_newer("v2.0", "1.9.9") and updater.is_newer("1.1.1", "1.1")
assert not updater.is_newer("1.1.0", "1.1.0") and not updater.is_newer("1.0.9", "1.1.0")
print("version compare ok")
print("placeholder repo ->", updater.check_latest("1.0.0"))
r = updater.check_latest("0.0.1", repo="this-user-does-not-exist-xyz/none")
print("missing repo ->", r)
r = updater.check_latest("0.0.1", repo="PyMuPDF/PyMuPDF")
print("real repo ->", r.get("version") or r.get("error"))
# parse a realistic GitHub "latest release" answer (the sandbox may be rate-limited)
import io, json as _j
fake = {"tag_name": "v1.2.0", "body": "- new stuff", "html_url": "https://github.com/me/word-clicker/releases/tag/v1.2.0",
        "assets": [{"name": "source.zip", "browser_download_url": "https://github.com/x/source.zip", "size": 1},
                   {"name": "WordClicker-Setup.exe", "browser_download_url": "https://github.com/me/word-clicker/releases/download/v1.2.0/WordClicker-Setup.exe", "size": 5, "digest": "sha256:ABCD"}]}
class _R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
_orig = updater.urllib.request.urlopen
updater.urllib.request.urlopen = lambda req, timeout=0: _R(_j.dumps(fake).encode())
r = updater.check_latest("1.1.0", repo="me/word-clicker"); print("parsed ->", r["newer"], r["version"], r["asset"]["name"], r["asset"]["sha256"])
assert r["newer"] and r["asset"]["name"] == "WordClicker-Setup.exe"
assert not updater.check_latest("1.2.0", repo="me/word-clicker")["newer"]
updater.urllib.request.urlopen = _orig

# download with a local server
payload = os.urandom(600000)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length", str(len(payload))); self.end_headers(); self.wfile.write(payload)
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d/WordClicker-Setup.exe" % srv.server_port
assert not updater._allowed(url) and updater._allowed("https://github.com/a/b/releases/download/v1/x.exe")
assert not updater._allowed("https://evil.example.com/x.exe") and not updater._allowed("https://github.com.evil.com/x.exe")
updater._allowed = lambda u: True
good = {"url": url, "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
seen = []
p = updater.download(good, lambda a, b: seen.append((a, b))); assert open(p, "rb").read() == payload and seen[-1][0] == len(payload)
print("download + checksum ok, progress calls:", len(seen))
for name, bad in (("wrong checksum", dict(good, sha256="0" * 64)), ("wrong size", dict(good, size=5))):
    try: updater.download(bad); print("FAIL", name)
    except RuntimeError as e: print(name, "->", e, "| file left behind:", os.path.exists(os.path.join(os.environ.get("TEMP", "/tmp"), "WordClicker-Update", "WordClicker-Setup.exe")))
try: updater.download(good, cancelled=lambda: True)
except RuntimeError as e: print("cancel ->", e)

# UI: badge + download flow with a fake installer launcher
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtTest import QTest
from wordclicker.store import Store
from wordclicker.window import MainWindow
import tempfile

def spin(ms):
    """Run the Qt event loop for a while (QTest.qWait can starve background threads)."""
    from PySide6.QtCore import QEventLoop, QTimer
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()
app = QApplication([]); st = Store(os.path.join(tempfile.mkdtemp(), "d.json"))
w = MainWindow(st); w.show()
w._on_check(1, {"newer": True, "version": "9.9.9", "notes": "x", "page": "p", "asset": good})
print("badge:", w.a_update.text(), "|", w.a_update.toolTip())
launched = []; updater.run_installer = lambda path: launched.append(path)
QMessageBox.information = staticmethod(lambda *a, **k: None); QMessageBox.warning = staticmethod(lambda *a, **k: print("WARN", a[2]))
w._download_update(good); spin(2500)
print("installer launched:", launched and os.path.basename(launched[0]), "| window closed:", not w.isVisible())
w2 = MainWindow(st); w2.auto_check(); QTest.qWait(300)
print("auto-check stamped:", st.setting("lastUpdateCheck") > 0, "| auto setting:", st.setting("autoUpdate"))
