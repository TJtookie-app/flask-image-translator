"""v1.16.1（設定の中のオフライン翻訳を、専用の「オフライン」タブへ）のブラウザ確認。使い方: python tests/e2e_v1161.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright

srv = make_server("127.0.0.1", 5131, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5131"
fails, errs = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

STUB = "Object.defineProperty(navigator, 'storage', {value: {estimate: () => Promise.resolve({usage: 250 * 1024 * 1024, quota: 8 * 1024 * 1024 * 1024})}, configurable: true});"

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.add_init_script(STUB)
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.goto(B + "/", wait_until="load"); pg.wait_for_timeout(400)
    pg.click("#nav-history"); pg.wait_for_timeout(200)
    check("the settings view is first and the card is NOT in it", pg.is_visible("#settings-section") and not pg.is_visible("#omt-card"))
    check("the settings view has an entry button to the Offline tab", pg.locator("#offline-link button").count() == 1 and "オフライン" in pg.inner_text("#offline-link"))
    chips = pg.evaluate("[...document.querySelectorAll('#hist-chips .hist-chip')].map(b => b.id)")
    check("the Offline chip is right after Settings", chips[:2] == ["hf-settings", "hf-offline"], chips)
    check("the chip says オフライン", "オフライン" in pg.inner_text("#hf-offline"))
    pg.click("#hf-offline"); pg.wait_for_timeout(300)
    check("the Offline view shows the card, the add box area and the translation memory", pg.is_visible("#omt-card") and pg.locator("#omt-card #set-tm").count() == 1 and pg.locator("#omt-add").count() == 1)
    check("the settings view and the history list are hidden", not pg.is_visible("#settings-section") and not pg.is_visible("#history-section"))
    check("the clear-history button is hidden here", not pg.is_visible("#history-clear-btn"))
    check("the chip is highlighted", "bg-indigo-600" in (pg.get_attribute("#hf-offline", "class") or ""))
    check("the page title follows (オフライン)", "オフライン" in pg.inner_text("#page-title-text"), pg.inner_text("#page-title-text"))
    pg.wait_for_function("document.getElementById('offline-storage').textContent.includes('250 MB')")
    st = pg.inner_text("#offline-storage")
    check("the storage line shows the usage and the limit", "250 MB" in st and "8.0 GB" in st, st)
    check("language pack rows are still there (25 rows)", pg.locator("#omt-card .omt-row").count() == 25)
    # 設定の入口から
    pg.click("#hf-settings"); pg.wait_for_timeout(200)
    pg.click("#offline-link button"); pg.wait_for_timeout(300)
    check("the entry button in Settings opens the Offline tab", pg.is_visible("#offline-section") and pg.is_visible("#omt-card"))
    pg.click("#hf-all"); pg.wait_for_timeout(200)
    check("moving to History hides the Offline view again", not pg.is_visible("#offline-section") and pg.is_visible("#history-section"))
    # オフライン画面からの案内
    pg2 = ctx.new_page(); pg2.on("pageerror", lambda e: errs.append(str(e)))
    pg2.goto(B + "/offline", wait_until="load"); pg2.wait_for_timeout(500)
    check("/offline page has the Offline section too", pg2.locator("#offline-section").count() == 1 and pg2.locator("#omt-card").count() == 1)
    if pg2.locator("#omt-tab-open").count():
        pg2.evaluate("document.getElementById('omt-tab-open').click()"); pg2.wait_for_timeout(300)
        check("the guidance button on /offline opens the Offline tab with the card", pg2.is_visible("#omt-card") and not pg2.is_visible("#settings-section"))
    # 英語表示
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "English"})
    pg3 = ctx.new_page(); pg3.on("pageerror", lambda e: errs.append(str(e)))
    pg3.goto(B + "/", wait_until="load"); pg3.wait_for_timeout(400)
    pg3.click("#nav-history"); pg3.click("#hf-offline"); pg3.wait_for_timeout(300)
    check("English: chip and storage line are in English", "Offline" in pg3.inner_text("#hf-offline") and "Stored on this device" in pg3.inner_text("#offline-storage"), pg3.inner_text("#offline-storage"))
    # 狭い画面でも、チップが横にスクロールして押せる
    check("the Offline chip fits in the scrolling row (reachable)", pg3.evaluate("(() => { const b = document.getElementById('hf-offline').getBoundingClientRect(); return b.width > 0 && b.height >= 24; })()"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
