"""The library engine (no Qt here, so it is easy to test): scans folders for PDFs, remembers a small
index of each file (title, contents of the first pages ...) and does the smart, fully offline search.

Nothing in the user's folders is ever moved, renamed or changed. Collections only *point* to files.
"""
import json, os, re, shutil, subprocess, sys, time, zipfile
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

from .store import doc_id, norm

SKIP_DIRS = {"$recycle.bin", "system volume information", "node_modules", "windows", "program files",
             "program files (x86)", "appdata", "__pycache__"}
BIG_FILE = 400 * 1024 * 1024          # bigger files are listed but their contents are not read

# What the library lists. Pictures and other file types are never added.
NATIVE = {".pdf", ".epub", ".mobi", ".fb2", ".txt"}                 # open directly inside VerbaPage
OFFICE = {".docx", ".doc", ".odt", ".rtf", ".pptx", ".ppt", ".odp"}   # Word / presentations: opened via LibreOffice if installed
SUPPORTED = NATIVE | OFFICE


def ext_of(path):
    return os.path.splitext(path)[1].lower()


def kind_label(path):
    e = ext_of(path)
    return {".docx": "Word", ".doc": "Word", ".odt": "Document", ".rtf": "Document", ".pptx": "Slides", ".ppt": "Slides",
            ".odp": "Slides", ".epub": "EPUB", ".mobi": "MOBI", ".fb2": "FB2", ".txt": "Text", ".pdf": "PDF"}.get(e, e.strip(".").upper())


def find_soffice():
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if exe: return exe
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        p = os.path.join(base, "LibreOffice", "program", "soffice.exe")
        if os.path.exists(p): return p
    return None


def _converted_dir(path):
    import hashlib
    from .store import data_dir
    key = hashlib.sha1(("%s|%s" % (os.path.abspath(path), os.path.getmtime(path))).encode()).hexdigest()[:14]
    return data_dir() / "converted" / key


def cached_pdf(path):
    d = _converted_dir(path); out = d / (os.path.splitext(os.path.basename(path))[0] + ".pdf")
    return str(out) if out.exists() else None


def convert_to_pdf(path):
    """Word / PowerPoint -> PDF with LibreOffice (only if the user has it), so it can be read here."""
    exe = find_soffice()
    if not exe: return {"error": "NOSOFFICE"}
    d = _converted_dir(path); d.mkdir(parents=True, exist_ok=True)
    try:
        flags = 0x08000000 if sys.platform == "win32" else 0          # no console window
        subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", str(d), path], timeout=240,
                       capture_output=True, creationflags=flags)
    except Exception as e:
        return {"error": str(e)}
    out = cached_pdf(path)
    return {"pdf": out} if out else {"error": "The file could not be converted."}


def office_text(path):
    """Title and some text of a .docx / .pptx / .odt / .odp, so the smart search can find it (no extra software needed)."""
    e = ext_of(path)
    if e not in (".docx", ".pptx", ".odt", ".odp"): return "", ""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if e == ".docx": parts = ["word/document.xml"]
            elif e == ".pptx": parts = sorted([n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)])[:6]
            else: parts = ["content.xml"]
            txt = " ".join(re.sub(r"<[^>]+>", " ", z.read(n)[:600000].decode("utf-8", "ignore")) for n in parts if n in names)
            title = ""
            for core in ("docProps/core.xml", "meta.xml"):
                if core in names:
                    m = re.search(r"<dc:title>(.*?)</dc:title>", z.read(core).decode("utf-8", "ignore"), re.S)
                    title = m.group(1).strip() if m else title
        return title[:300], re.sub(r"\s+", " ", txt).strip()[:3000]
    except Exception:
        return "", ""


# --------------------------------------------------------------------------- scanning
def scan_folder(root, limit=20000, recursive=True):
    """All books and documents under root: [[path, size, mtime], ...]. Pure disk listing, safe to run in a thread.
    recursive=False lists only the chosen folder itself."""
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if not d.startswith(".") and d.lower() not in SKIP_DIRS) if recursive else []
        for fn in sorted(fns):
            if ext_of(fn) in SUPPORTED and not fn.startswith(".") and not fn.startswith("~$"):
                p = os.path.join(dp, fn)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                out.append([p, st.st_size, st.st_mtime])
                if len(out) >= limit:
                    return out
    return out


# --------------------------------------------------------------------------- text helpers
_WORD = re.compile(r"\w+", re.UNICODE)


def tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text or "")          # CamelCase -> Camel Case
    return _WORD.findall(text.replace("_", " ").lower())


def stem(t):
    if len(t) > 3 and t.endswith("ies"): return t[:-3] + "y"
    if len(t) > 3 and t.endswith("s") and not t.endswith("ss"): return t[:-1]
    return t


def stems(text):
    return [stem(t) for t in tokens(text)]


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0


# --------------------------------------------------------------------------- topics for smart search
# "computer science" finds a file called "Operating Systems Concepts" even though the words never appear.
# key: ([other names people type], [words that usually appear in such books])
TOPICS = {
    "computer science": (["cs", "computing", "informatics", "comp sci", "computer"],
                         ["programming", "algorithm", "data structure", "software", "python", "java", "javascript", "c++",
                          "operating system", "database", "sql", "network", "compiler", "machine learning",
                          "artificial intelligence", "code", "coding", "cyber", "security", "web", "cloud", "linux",
                          "object oriented", "discrete", "computer", "automata", "architecture", "unix", "git", "kernel",
                          "thread", "scheduling", "memory management", "data science", "big data"]),
    "mathematics": (["math", "maths"],
                    ["algebra", "calculus", "geometry", "statistics", "probability", "trigonometry", "linear",
                     "differential", "equation", "theorem", "number theory", "analysis", "matrix", "integral"]),
    "physics": ([], ["mechanics", "quantum", "thermodynamics", "optics", "relativity", "electromagnetism", "force",
                     "energy", "particle", "astronomy", "kinematics", "waves"]),
    "chemistry": ([], ["organic", "inorganic", "molecule", "reaction", "periodic", "bond", "acid", "compound",
                       "biochemistry", "element", "solution", "analytical"]),
    "biology": (["bio", "life science", "life sciences"],
                ["cell", "genetics", "gene", "dna", "anatomy", "physiology", "ecology", "evolution", "botany",
                 "zoology", "microbiology", "organism", "protein", "molecular", "biochemistry", "neuroscience"]),
    "medicine": (["medical", "health", "clinical"],
                 ["anatomy", "pathology", "pharmacology", "surgery", "disease", "patient", "diagnosis", "nursing",
                  "physiology", "clinical", "therapy", "cardiology", "pediatrics"]),
    "engineering": ([], ["mechanical", "electrical", "civil", "circuit", "thermodynamics", "materials", "structural",
                         "control", "signal", "electronics", "design", "robotics"]),
    "economics": (["economy", "finance"], ["microeconomics", "macroeconomics", "market", "trade", "money", "banking",
                                           "investment", "accounting", "demand", "supply", "business"]),
    "history": ([], ["ancient", "medieval", "empire", "war", "revolution", "civilization", "century", "colonial",
                     "dynasty", "world war", "archaeology"]),
    "law": (["legal"], ["constitution", "contract", "criminal", "court", "legislation", "jurisprudence", "tort",
                        "rights", "justice", "statute"]),
    "psychology": (["psych"], ["cognitive", "behavior", "behaviour", "mind", "personality", "therapy", "mental",
                               "developmental", "neuroscience", "emotion"]),
    "literature": (["english", "novels", "fiction"], ["novel", "poetry", "poem", "drama", "story", "stories",
                                                      "shakespeare", "essay", "prose", "grammar", "writing"]),
    "philosophy": ([], ["ethics", "logic", "metaphysics", "epistemology", "existentialism", "plato", "aristotle",
                        "kant", "morality", "reason"]),
    "religion": (["islam", "islamic", "theology"], ["quran", "hadith", "bible", "faith", "prayer", "scripture",
                                                    "sharia", "tafsir", "fiqh", "sunnah"]),
    "geography": ([], ["map", "climate", "geology", "earth", "environment", "population", "atlas", "cartography"]),
}


def topic_terms(query):
    """If the query names a known subject, return (subject, set of related words) else (None, set())."""
    q = " ".join(stems(query))
    if not q:
        return None, set()
    for key, (aliases, related) in TOPICS.items():
        names = [" ".join(stems(n)) for n in [key] + aliases]
        if any(q == n or (" " + n + " ") in (" " + q + " ") for n in names):
            terms = set(related) | {key} | set(aliases)
            return key, terms
    return None, set()


# --------------------------------------------------------------------------- the model
class LibraryModel:
    """Holds what the app knows about the user's files. The Store keeps the user's choices (folders,
    collections); this class keeps the rebuildable part (file lists and the search index) in index.json."""

    def __init__(self, store, cache_path=None):
        self.store = store
        self.cache_path = Path(cache_path) if cache_path else store.path.with_name("index.json")
        self.scans, self.meta, self._fields, self._sizes = {}, {}, {}, None
        try:
            d = json.loads(self.cache_path.read_text("utf-8"))
            self.scans, self.meta = d.get("scans", {}), d.get("meta", {})
        except Exception:
            pass

    def save_cache(self):
        try:
            tmp = self.cache_path.with_name(self.cache_path.name + ".tmp")
            tmp.write_text(json.dumps({"scans": self.scans, "meta": self.meta}, ensure_ascii=False), "utf-8")
            os.replace(tmp, self.cache_path)
        except OSError:
            pass

    # ----- file lists -----
    def set_scan(self, root, files):
        self.scans[norm(root)] = files
        self._sizes = None
        self.save_cache()

    def roots(self):
        return self.store.folders()

    def scan_of(self, root):
        return self.scans.get(norm(root), [])

    def paths_in_folders(self):
        seen, out = set(), []
        for r in self.roots():
            for p, *_ in self.scan_of(r):
                if norm(p) not in seen:
                    seen.add(norm(p)); out.append(p)
        return out

    def paths_in_collections(self):
        seen, out = set(), []
        for c in self.store.collections():
            for f in c["files"]:
                if norm(f["path"]) not in seen and os.path.exists(f["path"]):
                    seen.add(norm(f["path"])); out.append(f["path"])
        return out

    def all_paths(self):
        seen, out = set(), []
        for p in self.paths_in_folders() + self.paths_in_collections() + self.store.recent():
            if norm(p) not in seen:
                seen.add(norm(p)); out.append(p)
        return out

    def collection_paths(self, cid):
        c = self.store.collection(cid)
        return [f["path"] for f in c["files"] if os.path.exists(f["path"])] if c else []

    def folder_paths(self, directory):
        d = norm(directory).rstrip("\\/") + os.sep
        return [p for p in self.paths_in_folders() if norm(p).startswith(d)]

    def folder_tree(self, root):
        """Nested folders that contain PDFs: {"name","path","count","children"}."""
        node = {"name": os.path.basename(root.rstrip("\\/")) or root, "path": root, "count": 0, "children": {}}
        rootn = norm(root)
        for p, *_ in self.scan_of(root):
            rel = os.path.relpath(os.path.dirname(p), root)
            parts = [] if rel == "." else rel.split(os.sep)
            cur = node; cur["count"] += 1
            acc = root
            for part in parts:
                acc = os.path.join(acc, part)
                cur = cur["children"].setdefault(part, {"name": part, "path": acc, "count": 0, "children": {}})
                cur["count"] += 1
        def fin(n):
            n["children"] = [fin(c) for _, c in sorted(n["children"].items(), key=lambda kv: kv[0].lower())]
            return n
        return fin(node)

    def _size_map(self):
        if self._sizes is None:
            self._sizes = {norm(p): (s, m) for sc in self.scans.values() for p, s, m in sc}
        return self._sizes

    def collection_map(self):
        """norm(path) -> [collection names], built once so lists with thousands of files stay fast."""
        out = {}
        for c in self.store.collections():
            for f in c["files"]:
                out.setdefault(norm(f["path"]), []).append(c["name"])
        return out

    def info(self, path):
        m = self.meta.get(norm(path), {})
        sm = self._size_map().get(norm(path))
        if sm:
            size, mtime = sm
        else:
            try:
                st = os.stat(path); size, mtime = st.st_size, st.st_mtime
            except OSError:
                size, mtime = m.get("size", 0), m.get("mtime", 0)
        return {"path": path, "name": os.path.splitext(os.path.basename(path))[0],
                "folder": os.path.basename(os.path.dirname(path)) or os.path.dirname(path),
                "dir": os.path.dirname(path), "size": size, "mtime": mtime,
                "pages": m.get("pages", 0), "title": m.get("title", "")}

    def collection_names(self, path):
        return [c["name"] for c in self.store.collections_of(path)]

    # ----- indexing (called one file at a time, so the window stays responsive) -----
    def pending(self):
        out = []
        for p in self.all_paths():
            m = self.meta.get(norm(p))
            try:
                st = os.stat(p)
            except OSError:
                continue
            if not m or m.get("size") != st.st_size or m.get("mtime") != st.st_mtime:
                out.append(p)
        return out

    def index_file(self, path):
        k = norm(path)
        try:
            st = os.stat(path)
        except OSError:
            return
        m = {"size": st.st_size, "mtime": st.st_mtime, "docid": doc_id(path)}
        if ext_of(path) in OFFICE:
            title, text = office_text(path)
            m["title"], m["text"] = title, text
        elif st.st_size <= BIG_FILE:
            try:
                doc = fitz.open(path)
                if doc.needs_pass:
                    m["locked"] = True
                else:
                    md = doc.metadata or {}
                    for key in ("title", "author", "subject", "keywords"):
                        m[key] = (md.get(key) or "").strip()[:300]
                    m["pages"] = doc.page_count
                    try:
                        m["toc"] = " ".join(t[1] for t in doc.get_toc(simple=True)[:60])[:2000]
                    except Exception:
                        pass
                    txt = ""
                    for i in range(min(3, doc.page_count)):
                        txt += " " + doc[i].get_text("text")[:2000]
                    m["text"] = re.sub(r"\s+", " ", txt).strip()[:3000]
                doc.close()
            except Exception:
                pass
        self.meta[k] = m
        self._fields.pop(k, None)

    def heal(self):
        """A file in a collection was moved or renamed? Find it again by its content fingerprint."""
        by_docid = {}
        for k, m in self.meta.items():
            if m.get("docid"):
                by_docid.setdefault(m["docid"], []).append(k)
        known = {norm(p): p for p in self.paths_in_folders()}
        changed = False
        for c in self.store.collections():
            for f in c["files"]:
                if os.path.exists(f["path"]):
                    continue
                for k in by_docid.get(f.get("docid"), []):
                    if k in known and os.path.exists(known[k]):
                        f["path"] = known[k]; changed = True; break
        if changed:
            self.store.save()
        return changed

    # ----- smart search -----
    def _doc_fields(self, path):
        k = norm(path)
        f = self._fields.get(k)
        if f is None:
            m = self.meta.get(k, {})
            parts = [x for x in os.path.dirname(path).replace("\\", "/").split("/") if x][-3:]
            meta_txt = " ".join(m.get(x, "") for x in ("title", "author", "subject", "keywords"))
            f = {"name": stems(os.path.splitext(os.path.basename(path))[0]),
                 "name_raw": " ".join(tokens(os.path.splitext(os.path.basename(path))[0])),
                 "folder": [t for part in parts for t in stems(part)],
                 "meta": stems(meta_txt),
                 "toc": stems(m.get("toc", "")),
                 "text": " " + " ".join(tokens(m.get("text", ""))) + " "}
            text_stems = [stem(t) for t in f["text"].split()]
            f["text_stems"] = set(text_stems)
            f["blob"] = " " + " ".join(f["name"] + f["folder"] + f["meta"] + f["toc"] + text_stems) + " "   # for phrases
            self._fields[k] = f
        return f

    @staticmethod
    def _hit(t, toks):
        if t in toks:
            return 2
        if len(t) >= 2 and any(x.startswith(t) for x in toks):
            return 1
        return 0

    def search(self, query, limit=80, paths=None):
        """Ranked [{"path","score","reasons"}]. Every word must match somewhere, OR the query names a known
        subject (e.g. "computer science") and the file talks about it."""
        qs = stems(query)
        if not qs:
            return []
        subject, related = topic_terms(query)
        rel_stems = {" ".join(stems(r)) for r in related}
        phrase = " ".join(tokens(query))
        coll_map = {}
        for c in self.store.collections():
            for f in c["files"]:
                coll_map.setdefault(norm(f["path"]), []).append(c["name"])
        res = []
        for p in (paths if paths is not None else self.all_paths()):
            f = self._doc_fields(p)
            names = coll_map.get(norm(p), [])
            coll_toks = [t for n in names for t in stems(n)]
            score, ok, reasons = 0.0, True, []
            for t in qs:
                best, why = 0.0, None
                for label, toks, w_exact, w_pref in (("name", f["name"], 10, 8), ("collection", coll_toks, 9, 7),
                                                     ("folder", f["folder"], 6, 4), ("title", f["meta"], 7, 5),
                                                     ("headings", f["toc"], 4, 3)):
                    h = self._hit(t, toks)
                    if h:
                        s = w_exact if h == 2 else w_pref
                        if s > best: best, why = s, label
                if not best and len(t) >= 3 and t in f["name_raw"]:
                    best, why = 5, "name"
                if not best and (t in f["text_stems"] or (len(t) >= 3 and (" " + t) in f["text"])):
                    best, why = 2 + min(f["text"].count(" " + t), 5) * 0.2, "contents"
                if not best:
                    ok = False; break
                score += best
                if why in ("collection", "folder", "title", "headings", "contents"):
                    reasons.append(why)
            rel_score = 0.0
            if related:
                pool = set(f["name"]) | set(f["folder"]) | set(f["meta"]) | set(f["toc"]) | set(coll_toks)
                for r in rel_stems:
                    words = r.split()
                    if len(words) == 1 and (r in pool or r in f["text_stems"]):
                        rel_score += 1.5 if r in pool else 0.6
                    elif len(words) > 1 and (" " + r + " ") in f["blob"]:
                        rel_score += 1.6
                rel_score = min(rel_score, 8.0)
            if ok:
                if phrase and phrase in f["name_raw"]:
                    score += 6
                score += rel_score * 0.3
                if names and any(self._hit(t, coll_toks) for t in qs):
                    reasons = ["collection"] + [r for r in reasons if r != "collection"]
            elif related and rel_score >= 1.5:
                score, reasons = rel_score, ["related"]
            else:
                continue
            seen_r = []
            for r in reasons:
                if r not in seen_r: seen_r.append(r)
            res.append({"path": p, "score": score, "reasons": seen_r, "collections": names, "subject": subject})
        res.sort(key=lambda r: (-r["score"], os.path.basename(r["path"]).lower()))
        return res[:limit]