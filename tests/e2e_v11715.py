"""v1.17.15のブラウザ確認: レートは有効数字6桁（160.576）。使い方: python tests/e2e_v11715.py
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
srv = make_server("127.0.0.1", 5151, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5151"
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
    S = lambda x: pg.evaluate("(x) => mSmart(x)", x)
    for x, want in ((160.576123, "160.576"), (4.732178, "4.73218"), (1350, "1,350"), (20, "20"), (0.00622755, "0.00622755"),
                    (1234567.891, "1,234,568"), (99.5, "99.5"), (1.5, "1.5")):
        got = S(x); check(f"mSmart({x}) = {got} (want {want})", got == want)
    pg.select_option("#money-home", "JPY"); pg.wait_for_timeout(300)
    pg.click("#money-more") if pg.is_visible("#money-more") else None; rows = pg.inner_text("#money-list")
    check("list: 1 EUR = 174.539 JPY (3 decimals above 100; was 1 decimal)", "1 EUR = 174.539 JPY" in rows)
    check("list: THB row has 6 significant digits", "1 THB = 4.7308 JPY" in rows)
    pg.select_option("#money-from", "USD"); pg.select_option("#money-to", "JPY"); pg.wait_for_timeout(200)
    check("rate line under the converter shows 160.576", "1 USD = 160.576 JPY" in pg.inner_text("#money-rate-line"))
    res = pg.inner_text("#money-result")
    check(f"converted amount stays a normal money amount ({res})", res.strip().startswith("¥") or "JPY" in res or "," in res)
    pg.screenshot(path="/tmp/v11715_list.png", clip={"x": 0, "y": 0, "width": 390, "height": 900})
    br.close()
check("no page errors", not errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
