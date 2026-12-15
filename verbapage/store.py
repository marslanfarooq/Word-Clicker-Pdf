"""Saves everything the user creates (settings, saved words, notes, highlights, library) in one JSON file.

Location on Windows: %APPDATA%\\VerbaPage\\data.json   (never inside the install folder, so an update or
re-install can never touch it).

Safety net for updates and crashes:
  * every save is written to a temp file first and then swapped in (no half-written files)
  * the previous version of the file is kept as data.json.bak
  * a dated copy is put in the "backups" folder before each app update (the newest 10 are kept)
  * if data.json is ever damaged, the app silently falls back to data.json.bak, then to the newest backup
  * the file carries a schema number, so newer versions can upgrade old data instead of dropping it
  * data from the old "Word Clicker" app (%APPDATA%\\WordClicker) is copied over on first start
"""
import hashlib, json, os, shutil, time, uuid
from pathlib import Path

SCHEMA = 3
APP_DIR = "VerbaPage"
LEGACY_DIR = "WordClicker"          # the app's old name

DEFAULT_SETTINGS = {
    "provider": "gemini",           # "gemini" or "claude"
    "geminiKey": "", "claudeKey": "",
    "geminiModel": "gemini-3.5-flash-lite", "claudeModel": "claude-haiku-4-5",
    "lang": "simple English",
    "autoUpdate": True, "lastUpdateCheck": 0, "lastVersion": "",
}


def _base() -> Path:
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base)


def data_dir() -> Path:
    p = _base() / APP_DIR
    p.mkdir(parents=True, exist_ok=True)
    legacy = _base() / LEGACY_DIR / "data.json"
    target = p / "data.json"
    if legacy.exists() and not target.exists():       # first start after the rename: keep the user's data
        try:
            shutil.copy2(legacy, target)
        except OSError:
            pass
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


def norm(path: str) -> str:
    """Key used to compare file paths (case-insensitive on Windows)."""
    return os.path.normcase(os.path.abspath(path))


def _read_json(p: Path):
    d = json.loads(p.read_text("utf-8"))
    if not isinstance(d, dict):
        raise ValueError("not a data file")
    return d


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "data.json"
        self.bak = self.path.with_name(self.path.name + ".bak")
        self.backup_dir = self.path.parent / "backups"
        self.d = self._blank()
        self.recovered = False
        loaded = self._load()
        if loaded is not None:
            self.d.update(loaded)
        self._migrate()

    @staticmethod
    def _blank():
        return {"schema": SCHEMA, "settings": {}, "words": {}, "notes": {}, "highlights": {}, "recent": [],
                "last": {}, "library": {"folders": [], "flat": [], "collections": []}}

    # ----- loading / saving -----
    def _load(self):
        candidates = [self.path, self.bak]
        if self.backup_dir.exists():
            candidates += sorted(self.backup_dir.glob("data-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for i, p in enumerate(candidates):
            if not p.exists():
                continue
            try:
                d = _read_json(p)
                self.recovered = i > 0
                return d
            except Exception:
                continue
        return None

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self.d, ensure_ascii=False), "utf-8")
            if self.path.exists():
                try:
                    _read_json(self.path)               # only keep a .bak of a healthy file
                    shutil.copy2(self.path, self.bak)
                except Exception:
                    pass
            os.replace(tmp, self.path)
        except OSError:
            pass

    def backup(self, tag="manual"):
        """Dated copy of the data file (used right before an update). Returns the new path or None."""
        try:
            if not self.path.exists():
                self.save()
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            safe = "".join(c for c in str(tag) if c.isalnum() or c in "-._") or "manual"
            dst = self.backup_dir / ("data-%s-%s.json" % (safe, time.strftime("%Y%m%d-%H%M%S")))
            shutil.copy2(self.path, dst)
            old = sorted(self.backup_dir.glob("data-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            for p in old[10:]:
                try: p.unlink()
                except OSError: pass
            return dst
        except OSError:
            return None

    def _migrate(self):
        """Bring data written by an older version up to the current layout without losing anything."""
        d = self.d
        for k, v in self._blank().items():
            d.setdefault(k, v)
        lib = d["library"]
        if not isinstance(lib, dict):
            lib = d["library"] = {}
        lib.setdefault("folders", []); lib.setdefault("collections", []); lib.setdefault("flat", [])
        for c in lib["collections"]:
            c.setdefault("id", uuid.uuid4().hex[:8]); c.setdefault("files", [])
        if d.get("schema", 1) < SCHEMA:
            d["schema"] = SCHEMA
            if self.path.exists():
                self.save()

    # ----- settings -----
    OLD_GEMINI = {"gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro", "gemini-pro"}

    def setting(self, key):
        v = self.d["settings"].get(key, DEFAULT_SETTINGS.get(key, ""))
        if key == "geminiModel" and (not v or v.replace("models/", "") in self.OLD_GEMINI):
            return DEFAULT_SETTINGS["geminiModel"]   # retired models are replaced automatically
        return v

    def set_settings(self, values: dict):
        self.d["settings"].update(values)
        self.save()

    # ----- saved words -----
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

    # ----- per-document lists: kind is "notes" or "highlights" -----
    def ann(self, kind, docid):
        return self.d[kind].setdefault(docid, [])

    @staticmethod
    def new_id():
        return uuid.uuid4().hex[:8]

    # ----- recent files and reading position -----
    def touch_recent(self, path):
        r = [p for p in self.d["recent"] if p != path]
        self.d["recent"] = ([path] + r)[:12]
        self.save()

    def recent(self):
        return [p for p in self.d["recent"] if os.path.exists(p)]

    def set_last(self, docid, page, zoom, fit=None):
        self.d["last"][docid] = {"page": page, "zoom": zoom, "fit": fit}
        self.save()

    def get_last(self, docid):
        return self.d["last"].get(docid)

    # ----- library: scanned folders and the user's own collections -----
    @property
    def lib(self):
        return self.d["library"]

    def folders(self):
        return list(self.lib["folders"])

    def add_folder(self, path, recursive=True):
        """recursive=False: only the chosen folder itself, not the folders inside it."""
        path = os.path.abspath(path)
        if norm(path) not in [norm(f) for f in self.lib["folders"]]:
            self.lib["folders"].append(path)
            self.lib["flat"] = [f for f in self.lib["flat"] if f != norm(path)] + ([] if recursive else [norm(path)])
            self.save()
            return True
        return False

    def is_recursive(self, path):
        return norm(path) not in self.lib.get("flat", [])

    def remove_folder(self, path):
        self.lib["folders"] = [f for f in self.lib["folders"] if norm(f) != norm(path)]
        self.lib["flat"] = [f for f in self.lib.get("flat", []) if f != norm(path)]
        self.save()

    def collections(self):
        return self.lib["collections"]

    def collection(self, cid):
        return next((c for c in self.lib["collections"] if c["id"] == cid), None)

    def add_collection(self, name):
        name = name.strip()
        if not name:
            return None
        for c in self.lib["collections"]:
            if c["name"].lower() == name.lower():
                return c["id"]
        c = {"id": uuid.uuid4().hex[:8], "name": name, "files": []}
        self.lib["collections"].append(c); self.save()
        return c["id"]

    def rename_collection(self, cid, name):
        c = self.collection(cid)
        if c and name.strip():
            c["name"] = name.strip(); self.save()

    def delete_collection(self, cid):
        self.lib["collections"] = [c for c in self.lib["collections"] if c["id"] != cid]
        self.save()

    def assign(self, cid, path):
        """Put a file into a collection (the file itself is never moved or changed)."""
        c = self.collection(cid)
        if not c or any(norm(f["path"]) == norm(path) for f in c["files"]):
            return False
        c["files"].append({"path": os.path.abspath(path), "docid": doc_id(path)}); self.save()
        return True

    def unassign(self, cid, path):
        c = self.collection(cid)
        if c:
            c["files"] = [f for f in c["files"] if norm(f["path"]) != norm(path)]; self.save()

    def collections_of(self, path):
        k = norm(path)
        return [c for c in self.lib["collections"] if any(norm(f["path"]) == k for f in c["files"])]