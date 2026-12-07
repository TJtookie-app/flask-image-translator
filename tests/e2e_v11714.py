"""v1.17.14のブラウザ確認: 通貨タブの折りたたみ（単位変換・一覧）と、一覧の「もっと見る」。使い方: python tests/e2e_v11714.py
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
                   "USD": 1, "JPY": 154.3, "EUR": 0.92, "GBP": 0.79, "THB": 35.5, "CHF": 0.88, "CNY": 7.2, "KRW": 1350.0}}
rate_calls = []
def fake_get(url):
    rate_calls.append(url)
    return RATES
rates._http_get = fake_get
srv = make_server("127.0.0.1", 5150, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5150"
errs, fails, geo_calls = [], [], []
def check(name, cond):
    print(("OK   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)


from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 900}, locale="ja-JP", timezone_id="Asia/Tokyo", service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.click("#nav-money")
    pg.wait_for_function("document.getElementById('money-status').textContent.includes('更新')", timeout=8000)
    h0 = pg.evaluate("document.getElementById('tab-money').scrollHeight")
    check("unit converter is folded at first", not pg.evaluate("document.getElementById('unit-card').open") and not pg.is_visible("#unit-amount"))
    check("popular list is folded at first", not pg.evaluate("document.getElementById('money-list-card').open") and not pg.is_visible("#money-list"))
    check("both headings are visible", pg.is_visible("#unit-h") and pg.is_visible("#money-list-h"))
    pg.click("#unit-card > summary"); pg.wait_for_timeout(150)
    check("tap opens the unit converter", pg.is_visible("#unit-amount") and pg.evaluate("document.getElementById('unit-card').open"))
    pg.fill("#unit-amount", "10"); check("unit converter still works (10 km -> 6.21371 mi)", "6.21371" in pg.inner_text("#unit-result"))
    pg.click("#money-list-card > summary"); pg.wait_for_timeout(150)
    total = pg.locator("#money-list .money-row").count()
    shown = pg.locator("#money-list .money-row:visible").count()
    check(f"list shows only 8 of {total} rows at first", total > 8 and shown == 8)
    check("'show more' button is visible with the remaining count", pg.is_visible("#money-more") and str(total - 8) in (pg.get_attribute("#money-more", "aria-label") or ""))   # v1.17.16: 矢印だけ。残り件数は読み上げ名に入る
    pg.click("#money-more"); pg.wait_for_timeout(150)
    check("show more -> all rows visible", pg.locator("#money-list .money-row:visible").count() == total and pg.get_attribute("#money-more", "aria-expanded") == "true")
    pg.click("#money-more"); pg.wait_for_timeout(150)
    check("show less -> back to 8", pg.locator("#money-list .money-row:visible").count() == 8)
    pg.fill("#money-search", "XAB"); pg.wait_for_timeout(200)
    pg.locator("#money-search-results .money-row button.money-pin").first.click(); pg.wait_for_timeout(200)
    check("pinning from search shows every row (added one is visible)", pg.locator("#money-list .money-row:visible").count() == total + 1 and "XAB" in pg.inner_text("#money-list"))
    state = pg.evaluate("JSON.parse(localStorage.getItem('tl_money_fold_v1')||'{}')")
    check(f"open state is remembered {state}", state.get("unit") == 1 and state.get("list") == 1)
    pg.reload(wait_until="domcontentloaded"); pg.click("#nav-money")
    pg.wait_for_function("document.getElementById('money-status').textContent.includes('更新')", timeout=8000)
    check("after reload both stay open", pg.is_visible("#unit-amount") and pg.is_visible("#money-list"))
    h_open = pg.evaluate("document.getElementById('tab-money').scrollHeight")
    pg.click("#unit-card > summary"); pg.click("#money-list-card > summary"); pg.wait_for_timeout(150)
    h1 = pg.evaluate("document.getElementById('tab-money').scrollHeight")
    check(f"closed tab is much shorter ({h1}px vs {h_open}px open)", h1 < h_open - 500)
    pg.screenshot(path="/tmp/v11714_closed.png")
    br.close()
check("no page errors", not errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
