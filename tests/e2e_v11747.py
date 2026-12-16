"""v1.17.47: ライト配色でも背景の地図。使い方: python tests/e2e_v11747.py（スクリーンショット: /tmp/geo/l47_*.png）"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5200, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5200"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
os.makedirs("/tmp/geo", exist_ok=True)
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(settings):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", locale="ja-JP")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/start"); pg.evaluate("localStorage.setItem('tl_settings_v1', JSON.stringify(%s))" % settings)
        pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'})"); pg.wait_for_timeout(300)
        pg.evaluate("fetch('/set-languages',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'source_lang=English&target_lang=Japanese'})"); pg.wait_for_timeout(300)
        return ctx, pg, errs
    for name, st in (("light", "{theme:'light'}"), ("dark", "{theme:'dark'}")):
        ctx, pg, errs = new(st)
        pg.goto(B + "/"); pg.wait_for_timeout(3200)
        check(name + ": canvas が見える", pg.evaluate("getComputedStyle(document.getElementById('bg-map')).display") != "none")
        check(name + ": 地図のコードが読まれた", pg.evaluate("typeof GeoMap") == "object")
        o = pg.evaluate("JSON.stringify(GeoMap.opts)")
        check(name + ": 配色に合う設定 " + o, ("mapTint\":\"rgba" in o) == (name == "light"))
        pg.screenshot(path="/tmp/geo/l47_%s.png" % name)
        if name == "light":   # 配色をあとから変えても追従
            pg.evaluate("document.documentElement.removeAttribute('data-theme'); document.dispatchEvent(new Event('tl:settings')); 0"); pg.wait_for_timeout(300)
            check("light→dark の切り替えに追従", pg.evaluate("GeoMap.opts.mapTint") == "")
        check(name + ": エラーなし", not errs, errs)
        ctx.close()
    ctx, pg, errs = new("{theme:'light',contrast:true}")
    pg.goto(B + "/"); pg.wait_for_timeout(2000)
    check("高コントラストでは、今のまま（出ない）", pg.evaluate("getComputedStyle(document.getElementById('bg-map')).display") == "none")
    ctx.close(); br.close()
print("FAILS:", fails) if fails else print("ALL OK")
