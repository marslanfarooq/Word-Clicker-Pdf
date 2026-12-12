import os, sys, json, tempfile
os.environ["QT_QPA_PLATFORM"]="offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf as fitz
tmp=tempfile.mkdtemp(); pdf=os.path.join(tmp,"book.pdf")
d=fitz.open()
txt="The quick brown fox is a wonderful animal. It jumps over the lazy dog every morning. Reading is fun and learning new words is useful."
for i in range(3):
    p=d.new_page(); p.insert_textbox(fitz.Rect(72,72,520,400), "Chapter %d\n\n"%(i+1)+txt+"\n\n"+txt, fontsize=13)
d[2].set_rotation(90)
d.save(pdf)
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt, QPoint, QPointF
from wordclicker import lookup
lookup.define=lambda w: {"word":w,"base":w.lower(),"phonetic":"/ˈwʌn.də.fəl/","meanings":[{"pos":"adjective","defs":[{"d":"Inspiring delight.","ex":"a wonderful day"}]}],"syns":["great","marvellous"]}
from wordclicker.store import Store
from wordclicker.window import MainWindow
from wordclicker.theme import QSS

def spin(ms):
    """Run the Qt event loop for a while (QTest.qWait can starve background threads)."""
    from PySide6.QtCore import QEventLoop, QTimer
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()

app=QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(QSS); st=Store(os.path.join(tmp,"data.json"))
w=MainWindow(st); w.resize(1280,820); w.show(); QTest.qWait(200); w.grab().save("/tmp/welcome.png"); w.open_pdf(pdf)
app.processEvents(); QTest.qWait(300)
v=w.view(); print("pages",len(v.sizes),"zoom",round(v.zoom,2),"fit",v.fit_mode)
def center(pno,idx):
    ws=v.words(pno)[idx]; r=v._r(pno,*ws[:4]); return r.center().toPoint()
ws=v.words(0); idx=[i for i,x in enumerate(ws) if x[4]=="wonderful"][0]
print("word box ok", ws[idx][:4])
QTest.mouseDClick(v.viewport(), Qt.LeftButton, pos=center(0,idx)); spin(800)
print("panel ctx:", w.panel.ctx["word"], "| sentence:", w.panel.ctx["sentence"])
print("panel html has syn:", "marvellous" in w.panel.view.toPlainText(), "| title:", w.panel.title.text())
w.panel._toggle_save(); print("saved words:", [x["word"] for x in st.words()], "| list rows", w.words_list.count())
# drag select "quick brown fox"
i1=[i for i,x in enumerate(ws) if x[4]=="quick"][0]; i2=[i for i,x in enumerate(ws) if x[4]=="fox"][0]
QTest.mousePress(v.viewport(), Qt.LeftButton, pos=center(0,i1)); QTest.mouseMove(v.viewport(), center(0,i2)); QTest.mouseMove(v.viewport(), center(0,i2)+QPoint(3,0)); QTest.mouseRelease(v.viewport(), Qt.LeftButton, pos=center(0,i2)+QPoint(3,0))
print("selected:", v.selected_text(), "| selbar visible:", v.selbar.isVisible())
v.highlight_selection("#ffe14a"); print("highlights:", len(v.hls), "annotations list:", w.notes_list.count())
v._new_note  # exists
v.notes.append({"id":"n1","p":0,"x":400,"y":100,"text":"remember this","color":"#5ed486","quote":"","time":0}); st.save(); v.annotationsChanged.emit()
print("notes rows:", w.notes_list.count())
print("search 'lazy':", v.find("lazy"), "hits; pages:", sorted({h[0] for h in v.hits}))
# rotated page: word box should sit on rendered text
v.goto_page(2); app.processEvents(); QTest.qWait(200)
ws2=v.words(2); print("rot page size", v.sizes[2], "first word box", [round(x) for x in ws2[0][:4]], ws2[0][4])
# multi-word explain ctx
v.anchor=(0,i1); v.cur=(0,i2); v._sel_active=True; print("sel ctx:", v._sel_context()["sentence"])
w.close(); 
st2=Store(os.path.join(tmp,"data.json")); print("persisted: words",len(st2.words()),"hl",sum(len(x) for x in st2.d["highlights"].values()),"notes",sum(len(x) for x in st2.d["notes"].values()),"last",st2.d["last"])
# screenshot
w2=MainWindow(Store(os.path.join(tmp,"data.json"))); w2.resize(1280,820); w2.show(); w2.open_pdf(pdf); QTest.qWait(400)
v2=w2.view(); ws=v2.words(0); idx=[i for i,x in enumerate(ws) if x[4]=="wonderful"][0]
r=v2._r(0,*ws[idx][:4]).center().toPoint(); QTest.mouseDClick(v2.viewport(), Qt.LeftButton, pos=r); QTest.qWait(600)
v2.goto_page(0); QTest.qWait(200); w2.grab().save("/tmp/shot.png"); print("shot saved")
