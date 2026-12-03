"""v1.17.5: はじめの案内が、よくある画面の大きさで、スクロールなしに収まる。使い方: python tests/e2e_v1175.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
srv = make_server("127.0.0.1", 5145, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5145"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    for lang in ("Japanese", "English"):
        for w, h in ((390, 844), (375, 667), (360, 640), (1280, 720), (1280, 600)):
            ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block")
            ctx.request.post(B + "/set-display-language", form={"ui_lang": lang})
            pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(300)
            pg.evaluate("Welcome.open()"); pg.wait_for_selector(".wl-box")
            r = pg.evaluate("(()=>{const b=document.querySelector('.wl-box');return [b.scrollHeight,b.clientHeight,b.getBoundingClientRect().bottom,innerHeight]})()")
            check("%s %dx%d: no scrolling needed" % (lang, w, h), r[0] <= r[1] + 1 and r[2] <= r[3], r)
            check("%s %dx%d: OK button visible" % (lang, w, h), pg.evaluate("(()=>{const r=document.querySelector('.wl-ok').getBoundingClientRect();return r.bottom<=innerHeight&&r.top>=0})()"))
            ctx.close()
    # 文字は12px未満にしない
    ctx = br.new_context(viewport={"width": 360, "height": 640}, service_workers="block")
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(300)
    pg.evaluate("Welcome.open()"); pg.wait_for_selector(".wl-box")
    fs = pg.evaluate("Math.min(...[...document.querySelectorAll('.wl-p,.wl-h,.wl-link,.wl-check,.wl-ok')].map(e=>parseFloat(getComputedStyle(e).fontSize)))")
    check("smallest text is at least 12px", fs >= 12, fs)
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
