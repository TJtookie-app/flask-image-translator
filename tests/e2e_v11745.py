"""v1.17.45: 通貨を英語名でも検索（日本語表示で「euro」「dollar」）。使い方: python tests/e2e_v11745.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5197, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5197"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(w=390, h=844, theme=None, path="/offline"):
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="ja-JP", timezone_id="Asia/Tokyo")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        if theme: ctx.add_init_script("localStorage.setItem('tl_settings_v1', JSON.stringify({theme: '%s'}))" % theme)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/start"); pg.wait_for_timeout(300)
        pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'})"); pg.wait_for_timeout(300)
        pg.goto(B + path); pg.wait_for_timeout(900)
        return ctx, pg, errs
    ctx, pg, errs = new()
    pg.evaluate("document.getElementById('tab-money').classList.remove('hidden'); 0"); pg.wait_for_timeout(500)
    for q, code in (("euro", "EUR"), ("dollar", "USD"), ("yen", "JPY"), ("pound", "GBP"), ("won", "KRW")):
        pg.locator("#tab-money .cs-in").nth(1).click(); pg.wait_for_timeout(150)
        pg.fill("#tab-money .cs-wrap.is-open .cs-in", q); pg.wait_for_timeout(150)
        txt = pg.locator("#tab-money .cs-wrap.is-open .cs-opt").all_inner_texts()
        check("英語名 %s で %s が出る" % (q, code), any(t.startswith(code) for t in txt), txt[:4])
        pg.keyboard.press("Escape"); pg.locator("body").click(position={"x": 5, "y": 5}); pg.wait_for_timeout(100)
    pg.locator("#tab-money .cs-in").nth(1).click(); pg.wait_for_timeout(150)
    pg.fill("#tab-money .cs-wrap.is-open .cs-in", "ユーロ"); pg.wait_for_timeout(150)
    txt = pg.locator("#tab-money .cs-wrap.is-open .cs-opt").all_inner_texts()
    check("日本語名（ユーロ）も、まだ出る", any(t.startswith("EUR") for t in txt), txt[:4])
    check("エラーなし", not errs, errs)
    ctx.close(); br.close()
print("FAILS:", fails) if fails else print("ALL OK")
