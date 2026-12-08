"""v1.17.23: 文章チェック（実画面）。使い方: python tests/e2e_v11723.py"""
import os, sys, threading, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
CALLS = []
MODE = {"m": "fix"}
def _gen(parts, system=None):
    p = str(parts)
    CALLS.append(p + (' proofreader' if system and 'proofreader' in system else ''))
    if system and "proofreader" in system:
        if MODE["m"] == "err":
            return "not json"
        if MODE["m"] == "same":
            return json.dumps({"corrected": "Hello world", "notes": []})
        return json.dumps({"corrected": "Hello world, I went home.", "notes": ["wrold → world", "goed → went"]})
    return '{"detected_language":"English","source_text":"x","translation":"こんにちは","pronunciation":""}'
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5159, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5159"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="networkidle")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(900)
    TA = "textarea[name=direct_text]"
    check("check button is hidden while the box is empty", not pg.is_visible("#ck-open"))
    pg.fill(TA, "Hello wrold, I goed home.")
    check("check button appears with text", pg.is_visible("#ck-open") and pg.inner_text("#ck-open").strip() == "文章チェック")
    box = pg.evaluate("(() => { const r = document.querySelector('#ck-open').getBoundingClientRect(); return [r.height, r.right]; })()")
    check(f"button is tappable and inside the screen {box}", box[0] >= 43.9 and box[1] <= 390)
    pg.click("#ck-open"); pg.wait_for_selector("#ck-box .ck-out", timeout=8000)
    check("proposal shows the fixed text", "Hello world, I went home." in pg.inner_text("#ck-box .ck-out"), pg.inner_text("#ck-box .ck-out"))
    marks = pg.evaluate("[...document.querySelectorAll('#ck-box mark')].map(m => m.textContent)")
    check(f"changed words are marked {marks}", any("world" in m for m in marks) and any("went" in m for m in marks) and not any("Hello" == m.strip() for m in marks), marks)
    check("notes are listed", pg.evaluate("document.querySelectorAll('#ck-box .ck-notes li').length") == 2)
    check("the checker did not translate (box still has original)", pg.input_value(TA) == "Hello wrold, I goed home.")
    check("no horizontal scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
    heights = pg.evaluate("[...document.querySelectorAll('#ck-box .ck-btn')].map(b => b.getBoundingClientRect().height)")
    check(f"box buttons are tappable {heights}", len(heights) == 3 and all(h >= 43.9 for h in heights))
    # 入れるだけ
    pg.click("#ck-box .ck-btn:has-text('直した文を入れる')"); pg.wait_for_timeout(200)
    check("apply puts the fixed text in the box", pg.input_value(TA) == "Hello world, I went home.")
    check("box closes after applying", not pg.is_visible("#ck-box"))
    n = len(CALLS)
    # 直して翻訳
    pg.fill(TA, "Hello wrold, I goed home.")
    pg.click("#ck-open"); pg.wait_for_selector("#ck-box .ck-main", timeout=8000)
    pg.click("#ck-box .ck-main")
    pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000)
    tr = [c for c in CALLS[n:] if "proofreader" not in c]
    check("fix-and-translate translates the FIXED text", any("Hello world, I went home." in c for c in tr) and not any("wrold" in c for c in tr), len(tr))
    # 変更なし
    MODE["m"] = "same"
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(600)
    pg.fill(TA, "Hello world"); pg.click("#ck-open"); pg.wait_for_selector("#ck-box .ck-none", timeout=8000)
    check("nothing to fix message", pg.inner_text("#ck-box .ck-none").strip() == "直すところはありません")
    # 入力を変えると案を消す
    pg.fill(TA, "Hello world!"); pg.wait_for_timeout(150)
    check("editing the text clears the old proposal", not pg.is_visible("#ck-box"))
    # エラー
    MODE["m"] = "err"
    pg.click("#ck-open"); pg.wait_for_selector("#ck-box .ck-err", timeout=8000)
    check("error is shown and text is untouched", pg.input_value(TA) == "Hello world!" and len(pg.inner_text("#ck-box .ck-err").strip()) > 0, pg.inner_text("#ck-box"))
    check("button is usable again after an error", pg.is_enabled("#ck-open"))
    check("no page errors", not errs, errs)
    br.close()
print("FAILS" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
