"""Checks the library, smart search and data safety. Run: python tests/test_library.py"""
import json, os, shutil, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf as fitz
from verbapage import library
from verbapage.store import Store, norm

tmp = tempfile.mkdtemp()
shelf = os.path.join(tmp, "Books")
BOOKS = {
    "Computer Science": {"Operating Systems Concepts": "Processes threads scheduling memory management kernel deadlock",
                         "Introduction to Algorithms": "Sorting graphs dynamic programming complexity data structures",
                         "Python Crash Course": "Python programming variables loops functions classes"},
    "Biology": {"Cell Biology Essentials": "The cell membrane organelles mitochondria DNA protein synthesis",
                "Genetics for Beginners": "Genes inheritance chromosomes mutation heredity"},
    "Maths": {"Calculus Early Transcendentals": "Limits derivatives integrals series",
              "Linear Algebra Done Right": "Vector spaces matrices eigenvalues"},
}
for folder, names in BOOKS.items():
    os.makedirs(os.path.join(shelf, folder))
    for n, body in names.items():
        d = fitz.open(); d.new_page().insert_textbox(fitz.Rect(72, 72, 520, 400), n + "\n\n" + body, fontsize=13)
        d.save(os.path.join(shelf, folder, n + ".pdf"))

# ---------- scanning, collections, search ----------
st = Store(os.path.join(tmp, "data.json")); m = library.LibraryModel(st)
assert st.add_folder(shelf) and not st.add_folder(shelf)
files = library.scan_folder(shelf); assert len(files) == 7, files
m.set_scan(shelf, files)
tree = m.folder_tree(shelf); print("folders:", [(c["name"], c["count"]) for c in tree["children"]])
assert [c["name"] for c in tree["children"]] == ["Biology", "Computer Science", "Maths"]
for p in m.pending(): m.index_file(p)
assert not m.pending()
bio = st.add_collection("My Biology Books"); assert st.add_collection("my biology books") == bio      # same name, same collection
for p in m.folder_paths(os.path.join(shelf, "Biology")): st.assign(bio, p)
assert len(m.collection_paths(bio)) == 2 and not st.assign(bio, m.collection_paths(bio)[0])
def names(q): return [os.path.splitext(os.path.basename(h["path"]))[0] for h in m.search(q)]
print("search 'computer science' ->", names("computer science"))
assert set(names("computer science")) >= {"Operating Systems Concepts", "Introduction to Algorithms", "Python Crash Course"}   # by folder name
print("search 'biology books'   ->", names("biology books"))
assert set(names("biology books")) == {"Cell Biology Essentials", "Genetics for Beginners"}                  # by collection name
print("search 'mitochondria'    ->", names("mitochondria"))
assert names("mitochondria") == ["Cell Biology Essentials"]                                                  # by contents
assert names("calc")[0] == "Calculus Early Transcendentals"                                                  # prefix
assert names("zzzz nothing") == []
# the subject is understood even when the words are not in the folder/file names
shutil.copytree(os.path.join(shelf, "Computer Science"), os.path.join(tmp, "Misc", "Unsorted"))
st.add_folder(os.path.join(tmp, "Misc")); m.set_scan(os.path.join(tmp, "Misc"), library.scan_folder(os.path.join(tmp, "Misc")))
for p in m.pending(): m.index_file(p)
res = m.search("computer science", paths=m.folder_paths(os.path.join(tmp, "Misc")))
print("related-topic hits in 'Misc/Unsorted':", [(os.path.basename(h["path"]), h["reasons"]) for h in res])
assert len(res) == 3 and all(h["reasons"] for h in res)
assert "Cell Biology Essentials" not in [os.path.splitext(os.path.basename(h["path"]))[0] for h in res]

# ---------- a collected file is moved: it is found again ----------
moved_from = m.collection_paths(bio)[0]; moved_to = os.path.join(tmp, "Misc", "renamed.pdf"); shutil.move(moved_from, moved_to)
m.set_scan(os.path.join(tmp, "Misc"), library.scan_folder(os.path.join(tmp, "Misc")))
for p in m.pending(): m.index_file(p)
m.heal(); assert moved_to in m.collection_paths(bio), "moved file was not re-linked"
print("moved file re-linked ok")

# ---------- data safety ----------
st.add_word("hello", definition="greeting"); st.save()
st2 = Store(os.path.join(tmp, "data.json")); assert st2.has_word("hello") and len(st2.collections()) == 1 and st2.folders()
b = st2.backup("before-update-9.9.9"); assert b and b.exists()
open(os.path.join(tmp, "data.json"), "w").write("{ broken json")                      # simulate a crash / disk problem
st3 = Store(os.path.join(tmp, "data.json")); assert st3.has_word("hello") and st3.recovered; print("damaged file -> recovered from backup")
# data written by version 1 (no library section, no schema) is upgraded, nothing is lost
old = {"settings": {"geminiKey": "KEY"}, "words": {"fox": {"word": "fox", "time": 1}}, "notes": {"abc": [{"id": "n"}]},
       "highlights": {}, "recent": [], "last": {"abc": {"page": 4, "zoom": 1.0}}}
p = os.path.join(tmp, "v1.json"); open(p, "w").write(json.dumps(old)); s1 = Store(p)
assert s1.setting("geminiKey") == "KEY" and s1.has_word("fox") and s1.get_last("abc")["page"] == 4 and s1.collections() == [] and s1.d["schema"] >= 3
# the old "Word Clicker" folder is copied on first start
os.environ["APPDATA"] = os.path.join(tmp, "AppData"); os.makedirs(os.path.join(tmp, "AppData", "WordClicker"))
open(os.path.join(tmp, "AppData", "WordClicker", "data.json"), "w").write(json.dumps(old))
s2 = Store(); assert s2.has_word("fox") and "VerbaPage" in str(s2.path); print("old Word Clicker data migrated ->", s2.path)
print("ALL LIBRARY TESTS PASSED")
