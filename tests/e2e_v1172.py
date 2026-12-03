"""v1.17.2: 入力欄の補助（貼り付け・消去・文字数）。使い方: python tests/e2e_v1172.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5142, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5142"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 360, "height": 800}, service_workers="block")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=B)
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof UI!=='undefined'")
    TA = "#tab-text textarea[name=direct_text]"
    count = lambda: pg.inner_text("#ia-count")
    check("starts at 0 / 5000, clear button hidden, paste button shown", count() == "0 / 5,000" and not pg.is_visible("#ia-clear") and pg.is_visible("#ia-paste"), count())
    pg.fill(TA, "こんにちは")
    check("count follows typing; clear button appears", count() == "5 / 5,000" and pg.is_visible("#ia-clear"), count())
    geo = pg.evaluate("(()=>{const r=document.getElementById('ia-text').getBoundingClientRect();return {l:r.left,r:r.right,vw:innerWidth,sw:document.documentElement.scrollWidth,hs:[...document.querySelectorAll('#ia-text .ia-btn:not(.hidden)')].map(b=>Math.round(b.getBoundingClientRect().height))}})()")
    check("360px: no overflow, buttons at least 40px high", geo["sw"] <= geo["vw"] and geo["r"] <= geo["vw"] and all(h >= 40 for h in geo["hs"]), geo)
    pg.evaluate("navigator.clipboard.writeText('World')")
    pg.click("#ia-paste"); pg.wait_for_timeout(300)
    check("paste appends at the caret", pg.input_value(TA) == "こんにちはWorld" and count() == "10 / 5,000", (pg.input_value(TA), count()))
    pg.evaluate("document.querySelector('%s').select()" % TA); pg.click("#ia-paste"); pg.wait_for_timeout(300)
    check("paste replaces a selection", pg.input_value(TA) == "World", pg.input_value(TA))
    # 上限
    pg.fill(TA, "a" * 4600)
    check("warning colour from 90%", "warn" in pg.get_attribute("#ia-count", "class"))
    pg.fill(TA, "a" * 4998); pg.evaluate("navigator.clipboard.writeText('abcdef')"); pg.click("#ia-paste"); pg.wait_for_timeout(300)
    check("paste is cut at the limit and says so", len(pg.input_value(TA)) == 5000 and "5,000文字まで" in pg.inner_text("#ia-msg") and "full" in pg.get_attribute("#ia-count", "class"), (len(pg.input_value(TA)), pg.inner_text("#ia-msg")))
    # 消去と元に戻す
    pg.fill(TA, "消すつもりの文")
    pg.click("#ia-clear")
    check("clear empties the box, hides itself, offers undo", pg.input_value(TA) == "" and count() == "0 / 5,000" and not pg.is_visible("#ia-clear") and "消しました" in pg.inner_text("#ia-msg") and pg.locator(".ia-undo").count() == 1)
    pg.click(".ia-undo")
    check("undo restores the text and the count", pg.input_value(TA) == "消すつもりの文" and count() == "7 / 5,000" and not pg.is_visible("#ia-msg"))
    # 貼り付けできない場合
    pg.evaluate("() => { navigator.clipboard.readText = () => Promise.reject(new Error('denied')); }"); pg.click("#ia-paste"); pg.wait_for_timeout(300); pg.wait_for_timeout(300)
    check("when the browser refuses, a how-to message is shown", "長押し" in pg.inner_text("#ia-msg"), pg.inner_text("#ia-msg"))
    # 送信はこれまでどおり
    check("textarea still has maxlength and name", pg.get_attribute(TA, "maxlength") == "5000" and pg.get_attribute(TA, "name") == "direct_text")
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
