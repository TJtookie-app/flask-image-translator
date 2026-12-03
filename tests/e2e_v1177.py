"""v1.17.7: 設定の折りたたみ・テーマごとの色・チップの横スライド。使い方: python tests/e2e_v1177.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
srv = make_server("127.0.0.1", 5147, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5147"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
def opened(pg): return pg.evaluate("Object.fromEntries([...document.querySelectorAll('details.set-group')].map(d=>[d.dataset.fold,d.open]))")
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(500)
    pg.evaluate("switchTab('history')"); pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(300)
    check("first visit: only 'translate' is open", opened(pg) == {"translate": True, "display": False, "data": False}, opened(pg))
    check("closed groups hide their contents", not pg.is_visible("#set-contrast") and not pg.is_visible("#data-section"))
    check("open group shows its contents", pg.is_visible("#set-pron"))
    check("links to Offline and the welcome guide stay visible", pg.is_visible("#offline-link") and pg.is_visible("#welcome-open"))
    h = pg.evaluate("document.querySelector('.set-sum').getBoundingClientRect().height"); check("headings are at least 44px tall", h >= 43.9, h)
    pg.click("details[data-fold=display] > summary"); pg.wait_for_timeout(150)
    check("tapping a heading opens it", pg.is_visible("#set-contrast") and opened(pg)["display"])
    check("settings still work inside (theme button)", pg.is_visible("[data-setting=theme] [data-v=light]"))
    pg.click("details[data-fold=translate] > summary"); pg.wait_for_timeout(150)
    check("tapping again closes it", not pg.is_visible("#set-pron"))
    pg.reload(wait_until="domcontentloaded"); pg.wait_for_timeout(500)
    pg.evaluate("switchTab('history')"); pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(300)
    check("open/closed state is remembered after reload", opened(pg) == {"translate": False, "display": True, "data": False}, opened(pg))
    # バックアップのお願いが出たら、「データ」が開く
    pg.evaluate("document.getElementById('data-remind').classList.remove('hidden')"); pg.wait_for_timeout(200)
    check("backup reminder opens the 'data' group", opened(pg)["data"] and pg.is_visible("#data-remind"))
    # チップは横スライド（1行）
    geo = pg.evaluate("(()=>{const c=document.getElementById('hist-chips');const t=new Set([...c.querySelectorAll('.hist-chip')].map(b=>Math.round(b.getBoundingClientRect().top)));return {rows:t.size,over:c.scrollWidth-c.clientWidth}})()")
    check("chips: one swipeable row at 390px", geo["rows"] == 1 and geo["over"] > 0, geo)
    # テーマごとの色（暗い=紫、明るい=緑）が、案内・通知・押すボタンでそろう
    for theme, btn, accent in (("dark", "rgb(93, 100, 224)", "rgb(124, 131, 240)"), ("light", "rgb(45, 106, 114)", "rgb(45, 106, 114)")):
        pg.evaluate("(t)=>{const s=JSON.parse(localStorage.getItem('tl_settings_v1')||'{}');s.theme=t;localStorage.setItem('tl_settings_v1',JSON.stringify(s));}", theme)
        pg.reload(wait_until="domcontentloaded"); pg.wait_for_timeout(500)
        pg.evaluate("Welcome.open()"); pg.wait_for_selector(".wl-box")
        c = pg.evaluate("""(()=>{const g=(s,p)=>getComputedStyle(document.querySelector(s))[p];
            const main=document.querySelector('#translate-btn, #tab-text button[type=submit]');
            return {ok:g('.wl-ok','backgroundColor'), box:g('.wl-box','backgroundColor'), title:g('.wl-title','color'), main: main?getComputedStyle(main).backgroundColor:null}})()""")
        check("%s: welcome OK button uses the theme button color" % theme, c["ok"] == btn, c)
        check("%s: welcome OK button matches the main translate button" % theme, c["main"] is None or c["ok"] == c["main"], c)
        pg.keyboard.press("Escape")
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
