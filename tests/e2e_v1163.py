"""v1.16.3（LIMIT_PROFILE）のブラウザ確認: paid_small にすると、画面に「今日の残り翻訳回数」が出て、翻訳のたびに減る。
使い方: python tests/e2e_v1163.py"""
import os, sys, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
for k in ("SITE_DAILY_LIMIT", "SITE_RATE_PER_MIN", "RATE_PER_MIN", "DAILY_LIMIT_PER_IP", "QUOTA_SHOW_BELOW"):
    os.environ.pop(k, None)           # conftest が入れた個別の値を外し、LIMIT_PROFILE だけで決める
os.environ["LIMIT_PROFILE"] = "paid_small"
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter

limiter.reset()
translator._generate = lambda parts, system=None: '{"detected_language":"English","source_text":"Hello","translation":"こんにちは","pronunciation":"Konnichiwa"}'
srv = make_server("127.0.0.1", 5133, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5133"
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
    pg.wait_for_function("document.getElementById('quota-note').textContent.includes('500')")
    check("paid_small: the note shows 500 left and is visible", "あと500回" in pg.inner_text("#quota-note") and "hidden" not in (pg.get_attribute("#quota-note", "class") or ""), pg.inner_text("#quota-note"))
    r = ctx.request.get(B + "/api/quota").json()
    check("/api/quota says limit 500, remaining 500, show true", r["limit"] == 500 and r["remaining"] == 500 and r["show"] is True, r)
    # 1分のサイト全体の上限は 60 回: 5回連続で翻訳しても、混雑（err_busy）にならない
    ok = 0
    for i in range(5):
        res = ctx.request.post(B + "/api/translate-text", data={"text": "Hello %d" % i, "source": "English", "target": "Japanese"})
        ok += 1 if res.status == 200 else 0
    check("5 translations in a row all succeed (the free profile would stop at 4 per minute)", ok == 5, ok)
    r = ctx.request.get(B + "/api/quota").json()
    check("remaining went down to 495", r["remaining"] == 495, r)
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
