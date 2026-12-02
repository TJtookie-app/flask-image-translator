"""v1.17.0: 結果のボタン（文字付き）・大きく表示・逆翻訳で確認。使い方: python tests/e2e_v1170.py"""
import os, sys, threading, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter

calls = []
def fake(parts, system=None):
    calls.append(1)
    if len(calls) == 1:
        return '{"detected_language":"English","source_text":"Where is the station?","translation":"駅はどこですか？","pronunciation":"Eki wa doko desu ka?"}'
    return '{"detected_language":"Japanese","source_text":"駅はどこですか？","translation":"Where is the station?","pronunciation":""}'
translator._generate = fake
limiter.reset()
srv = make_server("127.0.0.1", 5140, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5140"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 360, "height": 800}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.fill("textarea[name=direct_text]", "Where is the station?")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-actions", timeout=10000)
    act = "#tab-text .rc-box:not(#local-result) > .rc-actions"
    caps = pg.eval_on_selector_all(act + " .rc-cap", "els => els.map(e => e.textContent)")[:3]   # 後ろ3つは、端末で訳したカード（隠れている）
    check("three captioned buttons: 読み上げ / 大きく表示 / コピー", caps == ["読み上げ", "大きく表示", "コピー"], caps)
    geo = pg.evaluate("""(sel) => { const a = document.querySelector(sel); const r = a.getBoundingClientRect();
        const bs = [...a.querySelectorAll('.rc-btn')].map(b => b.getBoundingClientRect());
        return { right: r.right, vw: innerWidth, sw: document.documentElement.scrollWidth, bs: bs.map(b => [Math.round(b.left), Math.round(b.right), Math.round(b.width), Math.round(b.height)]),
                 clipped: [...a.querySelectorAll('.rc-cap')].some(c => c.scrollWidth > c.clientWidth + 1) } }""", act)
    check("no horizontal scroll at 360px, nothing past the card", geo["sw"] <= geo["vw"] and all(b[1] <= geo["right"] + 1 for b in geo["bs"]), geo)
    check("captions are not cut off (they wrap if needed)", not geo["clipped"], geo)
    check("every button is at least 44px high", all(b[3] >= 44 for b in geo["bs"]), geo["bs"])
    pg.click("#tab-text button[onclick*=showBigResult]")
    pg.wait_for_selector(".big-overlay")
    check("big screen shows the translation", "駅はどこですか" in pg.inner_text(".big-text"))
    pg.click(".big-close"); pg.wait_for_timeout(200)
    check("big screen closes", pg.locator(".big-overlay").count() == 0)
    pg.click("#tab-text .rc-more")
    check("menu no longer holds 大きく表示 but holds 逆翻訳", pg.locator("#tab-text .rc-menu [onclick*=showBigResult]").count() == 0 and pg.locator("#tab-text .rc-menu [onclick*=backTranslate]").count() == 1)
    pg.click("#tab-text .rc-menu [onclick*=backTranslate]")
    pg.wait_for_function("document.getElementById('back-text').textContent.includes('Where is the station')", timeout=8000)
    check("back-translation is shown with a heading", "逆翻訳" in pg.inner_text("#back-text") and len(calls) == 2, pg.inner_text("#back-text"))
    # 端末で訳したカード
    pg.evaluate("document.getElementById('local-out').textContent='テスト'; document.getElementById('local-result').classList.remove('hidden')")
    pg.click("#local-result [data-local=big]")
    pg.wait_for_selector(".big-overlay")
    check("on-device card: big screen works", "テスト" in pg.inner_text(".big-text"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
