"""v1.17.48: 開き直したとき、入力を残す／消す。使い方: python tests/e2e_v11748.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
srv = make_server("127.0.0.1", 5202, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5202"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
def _wait(pg):
    for _ in range(3):   # 負荷が高いとき、言語の Cookie が付く前に / を開いて /start に戻されることがある（この試験の準備の揺れ）。やり直す
        if pg.url.rstrip("/").endswith("/start"):
            pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'}).then(r => r.status)"); pg.goto(B + "/", wait_until="load")
    try:
        pg.wait_for_function("typeof loadSettings === 'function' && !!window.Draft", timeout=8000)
    except Exception as e:
        print("DEBUG url=", pg.url, "title=", pg.title(), "scripts=", pg.evaluate("Array.from(document.scripts).map(s => s.src.split('/').pop()).filter(Boolean).join(',')")[:300]); raise
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", locale="ja-JP")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/start", wait_until="load"); pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'}).then(r => r.status)"); pg.wait_for_timeout(300)
    TA = "textarea[name=direct_text]"
    pg.goto(B + "/", wait_until="load"); _wait(pg); pg.wait_for_timeout(300)
    check("初期値は『残す』", pg.evaluate("loadSettings().keep") is True)
    pg.fill(TA, "こんにちは、駅はどこですか？"); pg.wait_for_timeout(700)
    check("入力が端末に保存される", "駅はどこ" in (pg.evaluate("localStorage.getItem('tl_draft_v1')") or ""))
    pg.goto(B + "/", wait_until="load"); _wait(pg); pg.wait_for_timeout(300)       # 開き直し
    check("開き直すと、文章が戻る", pg.input_value(TA) == "こんにちは、駅はどこですか？", pg.input_value(TA))
    pg.fill(TA, ""); pg.wait_for_timeout(700)
    check("欄を空にすると、保存も消える", pg.evaluate("localStorage.getItem('tl_draft_v1')") is None)
    pg.fill(TA, "残るはず"); pg.wait_for_timeout(700)
    pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true); 0")
    pg.evaluate("const c = document.getElementById('set-keep'); c.checked = false; c.dispatchEvent(new Event('change')); 0"); pg.wait_for_timeout(300)
    check("オフにすると、保存済みの文章がすぐ消える", pg.evaluate("localStorage.getItem('tl_draft_v1')") is None)
    pg.fill(TA, "保存されない"); pg.wait_for_timeout(700)
    check("オフのあいだは、保存しない", pg.evaluate("localStorage.getItem('tl_draft_v1')") is None)
    pg.goto(B + "/", wait_until="load"); _wait(pg); pg.wait_for_timeout(300)
    check("オフのときは、開き直しても戻らない", pg.input_value(TA) == "")
    check("設定のスイッチがオフで表示される", pg.evaluate("document.getElementById('set-keep').checked") is False)
    pg.evaluate("const c = document.getElementById('set-keep'); c.checked = true; c.dispatchEvent(new Event('change')); 0")
    pg.fill(TA, "また残す"); pg.wait_for_timeout(700)
    pg.goto(B + "/", wait_until="load"); _wait(pg); pg.wait_for_timeout(300)
    check("オンに戻すと、また残る", pg.input_value(TA) == "また残す")
    pg.goto(B + "/privacy"); check("プライバシーのページに、下書きの説明", "この端末の中にだけ保存" in pg.inner_text("main"))
    check("エラーなし", not errs, errs)
    ctx.close(); br.close()
print("FAILS:", fails) if fails else print("ALL OK")
