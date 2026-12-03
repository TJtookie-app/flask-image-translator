"""v1.17.8: 設定のチップの、アイコンと文字・チップどうしのすき間。使い方: python tests/e2e_v1178.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
srv = make_server("127.0.0.1", 5148, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5148"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    for lang in ("Japanese", "English"):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        ctx.request.post(B + "/set-display-language", form={"ui_lang": lang})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(500)
        pg.evaluate("switchTab('history')"); pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(300)
        g = pg.evaluate("""(()=>{const bs=[...document.querySelectorAll('#hist-chips .hist-chip')].filter(b=>b.offsetParent);
          const icon=bs[0].querySelector('i').getBoundingClientRect(); const range=document.createRange(); const tn=[...bs[0].childNodes].find(n=>n.nodeType===3&&n.textContent.trim());
          range.selectNodeContents(tn); const tx=range.getBoundingClientRect();
          const a=bs[0].getBoundingClientRect(), b=bs[1].getBoundingClientRect();
          const padL=icon.left-a.left, padR=a.right-tx.right;
          return {iconGap:tx.left-icon.right, chipGap:b.left-a.right, padL:padL, padR:padR}})()""")
        check("%s: gap between icon and label is at least 5px" % lang, g["iconGap"] >= 5, g)
        check("%s: gap between chips is at least 6px" % lang, g["chipGap"] >= 6, g)
        check("%s: side padding is at least 13px" % lang, g["padL"] >= 13 and g["padR"] >= 13, g)
        ctx.close()
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
