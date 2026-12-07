"""v1.17.16のブラウザ確認: レートは有効数字6桁（160.576）。使い方: python tests/e2e_v11716.py
為替APIと現在地APIはダミー（外には出ません）。"""
import json, os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import rates
from werkzeug.serving import make_server
from app import app

RATES = {"result": "success", "time_last_update_unix": 1794900000, "base_code": "USD",
         "rates": {**{f"X{chr(65 + i // 26)}{chr(65 + i % 26)}": 1.5 + i for i in range(60)},
                   "USD": 1, "JPY": 160.576123, "EUR": 0.92, "GBP": 0.79, "THB": 33.9427, "CHF": 0.88, "CNY": 7.2, "KRW": 1350.0}}
rate_calls = []
def fake_get(url):
    rate_calls.append(url)
    return RATES
rates._http_get = fake_get
srv = make_server("127.0.0.1", 5152, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5152"
errs, fails, geo_calls = [], [], []
def check(name, cond):
    print(("OK   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)


from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 900}, locale="en-US", timezone_id="Asia/Tokyo", service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "English"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.click("#nav-money")
    pg.wait_for_function("document.getElementById('money-status').textContent.includes('updated')", timeout=8000)
    pg.evaluate("document.querySelectorAll('details.money-fold').forEach(d=>d.open=true)")
    pg.select_option("#money-home", "JPY"); pg.wait_for_timeout(300)
    mb = "#money-more"
    check("arrow button visible, no text", pg.is_visible(mb) and pg.inner_text(mb).strip() == "")
    check("aria-label exists", bool(pg.get_attribute(mb, "aria-label")))
    n0 = pg.evaluate("[...document.querySelectorAll('#money-list > .money-row')].filter(r=>!r.classList.contains('hidden')).length")
    check(f"8 rows at first ({n0})", n0 == 8)
    pg.click(mb)
    n1 = pg.evaluate("[...document.querySelectorAll('#money-list > .money-row')].filter(r=>!r.classList.contains('hidden')).length")
    check(f"all rows after tap ({n1})", n1 > 8 and pg.get_attribute(mb, "aria-expanded") == "true")
    pg.wait_for_timeout(400)
    t = pg.evaluate("getComputedStyle(document.querySelector('#money-more i')).transform")
    check(f"arrow points up when open ({t})", t == "matrix(0, -1, 1, 0, 0, 0)")
    pg.click(mb)
    n2 = pg.evaluate("[...document.querySelectorAll('#money-list > .money-row')].filter(r=>!r.classList.contains('hidden')).length")
    check(f"back to 8 rows ({n2})", n2 == 8)
    pg.click(mb)
    bad = pg.evaluate("""[...document.querySelectorAll('#money-list .money-rate')].filter(e => e.getBoundingClientRect().height > 24).map(e => e.textContent)""")
    check(f"no rate wraps to 2 lines ({bad})", not bad)
    over = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
    check("no horizontal overflow", not over)
    pg.screenshot(path="/tmp/v11716_list.png", clip={"x": 0, "y": 0, "width": 390, "height": 900})
    br.close()
check("no page errors", not errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
