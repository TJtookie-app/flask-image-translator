"""v1.17.4: 残り回数の表示（少なくなったときだけ）。使い方: python tests/e2e_v1174.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
translator._generate = lambda parts, system=None: '{"detected_language":"English","source_text":"x","translation":"訳","pronunciation":""}'
os.environ["DAILY_LIMIT_PER_IP"] = "20"; os.environ["RATE_PER_MIN"] = "1000"; os.environ["SITE_DAILY_LIMIT"] = "5000"; os.environ["QUOTA_SHOW_BELOW"] = "500"
limiter.reset()
srv = make_server("127.0.0.1", 5144, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5144"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 360, "height": 740}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    body = {"text": "hi", "source": "English", "target": "Japanese"}
    def use(n):
        for _ in range(n): ctx.request.post(B + "/api/translate-text", data=body)
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(800)
    check("plenty left: nothing is shown", pg.is_hidden("#quota-note"))
    use(5); pg.reload(wait_until="domcontentloaded"); pg.wait_for_timeout(800)
    check("5 of 20 used (15 left): still hidden", pg.is_hidden("#quota-note"), pg.inner_text("#quota-note"))
    use(5); pg.reload(wait_until="domcontentloaded"); pg.wait_for_function("!document.getElementById('quota-note').classList.contains('hidden')")
    check("10 left (the floor of 10): shown", "あと10回" in pg.inner_text("#quota-note"), pg.inner_text("#quota-note"))
    use(6); pg.reload(wait_until="domcontentloaded"); pg.wait_for_function("!document.getElementById('quota-note').classList.contains('hidden')")
    t = pg.inner_text("#quota-note")
    check("4 left (20% or less): 'this device' note with the number", "この端末" in t and "あと4回" in t, t)
    use(3); pg.reload(wait_until="domcontentloaded"); pg.wait_for_function("document.getElementById('quota-note').textContent.includes('あと1回')")
    check("1 left: highlighted as low", "low" in pg.get_attribute("#quota-note", "class"))
    use(1); pg.reload(wait_until="domcontentloaded"); pg.wait_for_function("document.getElementById('quota-note').textContent.includes('終わりました')")
    check("0 left: says today's allowance is used up (red)", "none" in pg.get_attribute("#quota-note", "class") and "明日" in pg.inner_text("#quota-note"), pg.inner_text("#quota-note"))
    # 実際に翻訳しようとすると、上限のエラー
    pg.fill("#tab-text textarea", "hello"); pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#main-error")
    check("a translation attempt now shows the daily-limit error", pg.is_visible("#main-error"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
