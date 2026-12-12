"""Saves everything the user creates (settings, saved words, notes, highlights) in one JSON file.

Location on Windows: %APPDATA%\\WordClicker\\data.json
"""
import hashlib, json, os, time, uuid
from pathlib import Path

DEFAULT_SETTINGS = {
    "provider": "gemini",           # "gemini" or "claude"
    "geminiKey": "", "claudeKey": "",
    "geminiModel": "gemini-3.5-flash-lite", "claudeModel": "claude-haiku-4-5",
    "lang": "simple English",
    "autoUpdate": True, "lastUpdateCheck": 0,
}


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    p = Path(base) / "WordClicker"
    p.mkdir(parents=True, exist_ok=True)
    return p


def doc_id(path: str) -> str:
    """Identify a PDF by its content, so notes survive moving/renaming the file."""
    h = hashlib.sha1()
    try:
        h.update(str(os.path.getsize(path)).encode())
        with open(path, "rb") as f:
            h.update(f.read(262144))
    except OSError:
        h.update(path.encode())
    return h.hexdigest()[:20]


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "data.json"
        self.d = {"settings": {}, "words": {}, "notes": {}, "highlights": {}, "recent": [], "last": {}}
        try:
            self.d.update(json.loads(self.path.read_text("utf-8")))
        except Exception:
            pass

    def save(self):
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, ensure_ascii=False), "utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    # settings
    OLD_GEMINI = {"gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro", "gemini-pro"}

    def setting(self, key):
        v = self.d["settings"].get(key, DEFAULT_SETTINGS.get(key, ""))
        if key == "geminiModel" and (not v or v.replace("models/", "") in self.OLD_GEMINI):
            return DEFAULT_SETTINGS["geminiModel"]   # retired models are replaced automatically
        return v

    def set_settings(self, values: dict):
        self.d["settings"].update(values)
        self.save()

    # saved words
    def has_word(self, word):
        return word.lower() in self.d["words"]

    def add_word(self, word, **info):
        self.d["words"][word.lower()] = dict(word=word, time=time.time(), **info)
        self.save()

    def remove_word(self, word):
        self.d["words"].pop(word.lower(), None)
        self.save()

    def words(self):
        return sorted(self.d["words"].values(), key=lambda w: -w.get("time", 0))

    # per-document lists: kind is "notes" or "highlights"
    def ann(self, kind, docid):
        return self.d[kind].setdefault(docid, [])

    @staticmethod
    def new_id():
        return uuid.uuid4().hex[:8]

    # recent files and reading position
    def touch_recent(self, path):
        r = [p for p in self.d["recent"] if p != path]
        self.d["recent"] = ([path] + r)[:12]
        self.save()

    def recent(self):
        return [p for p in self.d["recent"] if os.path.exists(p)]

    def set_last(self, docid, page, zoom):
        self.d["last"][docid] = {"page": page, "zoom": zoom}
        self.save()

    def get_last(self, docid):
        return self.d["last"].get(docid)
