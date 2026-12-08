"""v1.17.21: 国旗・スラング・クイック翻訳（実画面）。使い方: python tests/e2e_v11721.py"""
import os, sys, threading, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
def _gen(parts, system=None):
    p = str(parts)
    if "formal" in p and "slang" in p:
        return json.dumps({"formal": "Good day.", "neutral": "Hello.", "casual": "Hey!", "slang": "Yo!"})
    return '{"detected_language":"Japanese","source_text":"こんにちは","translation":"Hello there","pronunciation":""}'
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5157, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5157"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
FAKE = """
window.__clip = 'こんにちは';
window.__written = [];
Object.defineProperty(navigator, 'clipboard', { value: { readText: async () => window.__clip, writeText: async (t) => { window.__written.push(t); } }, configurable: true });
"""
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    # ---- スタート画面の国旗 ----
    pg.goto(B + "/start", wait_until="networkidle")
    n = pg.evaluate("document.querySelectorAll('#start-grid .start-opt .fl').length")
    total = pg.evaluate("document.querySelectorAll('#start-grid .start-opt').length")
    check(f"flags on the start grid ({n}/{total})", n >= 30 and n == total - pg.evaluate("document.querySelectorAll('#start-grid .start-opt:not(:has(.fl))').length"))
    check("Catalan has no flag", pg.evaluate("[...document.querySelectorAll('#start-grid .start-opt')].filter(b => b.textContent.includes('Catalan') && b.querySelector('.fl')).length") == 0)
    pg.goto(B + "/", wait_until="networkidle")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'});
      await fetch('/set-languages', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'source=Japanese&target=English'}); }""")
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    check("flags in the language picker", pg.evaluate("document.querySelectorAll('.fl').length") >= 30)
    # ---- クイック翻訳 ----
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(900)
    check("quick translate button is no longer in the Text tab", pg.query_selector("#qt-open") is None)
    pg.evaluate("QuickTranslate.open()"); pg.wait_for_timeout(200)
    check("sheet opens", pg.is_visible(".qt-box"))
    pg.click(".qt-paste"); pg.wait_for_selector(".qt-out", state="visible", timeout=8000)
    check("pasted text is translated", pg.inner_text(".qt-out").strip() == "Hello there", pg.inner_text(".qt-out"))
    pg.click(".qt-copy"); pg.wait_for_timeout(150)
    check("copy writes the translation", pg.evaluate("window.__written") == ["Hello there"], pg.evaluate("window.__written"))
    pg.click(".qt-sc summary"); pg.wait_for_timeout(150)
    check("shortcuts guide lists steps", pg.evaluate("document.querySelectorAll('.qt-steps li').length") >= 5)
    check("guide shows the API url", "/api/translate-text" in pg.inner_text(".qt-steps"))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    check("Esc closes the sheet", not pg.is_visible(".qt-box"))
    pg.goto(B + "/?quick=1", wait_until="networkidle"); pg.wait_for_timeout(300)
    check("/?quick=1 opens the sheet", pg.is_visible(".qt-box"))
    check("the ?quick param is removed from the address", "quick" not in pg.url, pg.url)
    # ---- スラング ----
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    pg.fill("textarea[name=direct_text]", "こんにちは")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000); pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('#tab-text .rc-more').scrollIntoView({block: 'center'})"); pg.wait_for_timeout(150)   # 下のタブバーの裏に隠れないよう、中央に出してから押す
    pg.click("#tab-text .rc-more"); pg.wait_for_timeout(200)
    pg.click("text=口調を変える"); pg.wait_for_selector("#tones-text .tone-chip", timeout=8000)
    labels = pg.evaluate("[...document.querySelectorAll('#tones-text .tone-chip')].map(b => b.innerText.split('\\n')[0])")
    check(f"four tone chips incl. slang {labels}", len(labels) == 4 and "スラング" in labels, labels)
    check("no page errors", not errs, errs)
    br.close()
print("FAILS" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
