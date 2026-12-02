"""v1.16.4（短い文の一時保管）のブラウザ確認: 同じ文を画面から2回訳すと、Gemini は1回だけ呼ばれ、「今日の残り回数」も1回分だけ減る。
使い方: python tests/e2e_v1164.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
os.environ["SITE_DAILY_LIMIT"] = "16"
os.environ["TRANSLATE_CACHE_MAX"] = "50"
import translator
from werkzeug.serving import make_server
from app import app
import tcache
from limits import limiter

calls = []
def fake(parts, system=None):
    calls.append(1)
    return '{"detected_language":"English","source_text":"Hello","translation":"こんにちは","pronunciation":"Konnichiwa"}'
translator._generate = fake
limiter.reset(); tcache.cache.clear()
srv = make_server("127.0.0.1", 5134, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5134"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.wait_for_function("typeof refreshQuota==='function'")
    pg.evaluate("refreshQuota()")
    pg.wait_for_function("document.getElementById('quota-note').textContent.includes('16')")
    pg.evaluate("(()=>{const s=loadSettings();s.ofMem=false;saveSettings(s)})()")   # v1.16.5: 端末の翻訳メモリー（既定ON）を止めて、サーバーの一時保管だけを確かめる
    def translate_once():
        pg.fill("textarea[name=direct_text]", "Hello")
        pg.click("#tab-text button[type=submit]")
        pg.wait_for_selector(".rc-actions", timeout=10000)
        pg.wait_for_function("typeof refreshQuota==='function'")
    translate_once()
    pg.evaluate("refreshQuota()"); pg.wait_for_function("document.getElementById('quota-note').textContent.includes('15')")
    check("first translation: Gemini called once, quota 15", len(calls) == 1 and "あと15回" in pg.inner_text("#quota-note"), (len(calls), pg.inner_text("#quota-note")))
    translate_once()
    pg.evaluate("refreshQuota()"); pg.wait_for_timeout(400)
    check("same sentence again: Gemini NOT called again, quota still 15", len(calls) == 1 and "あと15回" in pg.inner_text("#quota-note"), (len(calls), pg.inner_text("#quota-note")))
    check("the result card shows the translation again", "こんにちは" in pg.inner_text("#tab-text .rc-box"))
    pg.fill("textarea[name=direct_text]", "Hello again")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector(".rc-actions", timeout=10000)
    check("a different sentence calls Gemini (2 calls in total)", len(calls) == 2, len(calls))
    br.close()
info = tcache.cache.info()
check("the server counted 1 hit and 2 misses", info["hits"] == 1 and info["misses"] == 2, info)
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
