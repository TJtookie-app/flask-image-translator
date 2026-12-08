"""v1.17.20: 「…」メニューは上に開く、ライトの配色（実画面）。使い方: python tests/e2e_v11720.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
CALLS = []
def _gen(parts, system=None):
    CALLS.append(1)
    return '{"detected_language":"English","source_text":"hello","translation":"こんにちは","pronunciation":"konnichiwa"}'
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5156, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5156"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
FAKE = """
window.__spoken = [];
window.__ss = { speak(u) { window.__spoken.push(u); }, cancel() {}, getVoices() { return []; }, speaking: false };
Object.defineProperty(window, 'speechSynthesis', { value: window.__ss, configurable: true });
window.SpeechSynthesisUtterance = function (t) { this.text = t; this.volume = 1; };
window.__recs = [];
window.webkitSpeechRecognition = window.SpeechRecognition = function () { window.__recs.push(this); this.start = () => setTimeout(() => this.onstart && this.onstart(), 10); this.stop = () => this.onend && this.onend(); };
if(!localStorage.getItem('seeded')){localStorage.setItem('seeded','1');
  localStorage.setItem('tl_history_v1', JSON.stringify(Array.from({length: 12}, (_, i) => ({id:'h'+i, ts: Date.now()-i, mode:'text', src:'hello '+i, out:'こんにちは '+i, srcLang:'English', tgt:'Japanese', tcode:'ja-JP'}))));}
"""
def anim(pg, sel):
    return pg.evaluate("(s) => getComputedStyle(document.querySelector(s)).animationName", sel)
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.goto(B + "/", wait_until="networkidle")
    # ---- 読み上げ中 ----
    pg.fill("textarea[name=direct_text]", "hello")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000); pg.wait_for_timeout(900)
    check("no speaker is animated before anything is read", pg.evaluate("document.querySelectorAll('.is-speaking').length") == 0)
    pg.evaluate("unlockTTS()")
    check("the silent unlock utterance does not animate a button", pg.evaluate("document.querySelectorAll('.is-speaking').length") == 0)
    btn = "#tab-text .rc-box:not(#local-result) .rc-btn:has(.fa-volume-high)"
    pg.click(btn); pg.wait_for_timeout(100)
    check("speaker button animates while reading", pg.evaluate("document.querySelectorAll('.is-speaking').length") == 1)
    check(f"icon wave animation is on ({anim(pg, btn + ' .fa-volume-high')})", anim(pg, btn + " .fa-volume-high") == "tl-wave")
    pg.evaluate("window.__spoken[window.__spoken.length-1].onend()")
    check("stops when the reading ends", pg.evaluate("document.querySelectorAll('.is-speaking').length") == 0)
    pg.click(btn); pg.wait_for_timeout(100)
    pg.evaluate("speechSynthesis.cancel()")
    check("stops when cancelled", pg.evaluate("document.querySelectorAll('.is-speaking').length") == 0)
    pg.click(btn); pg.wait_for_timeout(100)
    pg.evaluate("window.__spoken[window.__spoken.length-1].onerror()")
    check("stops on an error", pg.evaluate("document.querySelectorAll('.is-speaking').length") == 0)
    # ---- 録音中 ----
    pg.evaluate("switchTab('voice')"); pg.wait_for_timeout(300)
    check("mic is calm at first", "tl-breathe" not in anim(pg, "#start-record-btn"), anim(pg, "#start-record-btn"))
    pg.click("#start-record-btn"); pg.wait_for_timeout(300)
    a = anim(pg, "#start-record-btn")
    check(f"mic breathes with a ring while recording ({a})", "lk-ring" in a and "tl-breathe" in a, a)
    pg.click("#start-record-btn", force=True); pg.wait_for_timeout(300)   # 動き続けるボタンは、Playwright が「止まるのを待つ」ので強制で押す
    a = anim(pg, "#start-record-btn")
    check(f"mic is calm again after stopping ({a})", "tl-breathe" not in a, a)
    # ---- 一覧の順番に出る動き ----
    pg.click("#nav-history"); pg.evaluate("setHistFilter('all')"); pg.wait_for_timeout(120)
    check("history list gets the stagger mark when opened", pg.evaluate("document.querySelector('#history-list').hasAttribute('data-stg')"))
    names = pg.evaluate("[...document.querySelectorAll('#history-list > *')].slice(0, 10).map(e => [getComputedStyle(e).animationName, getComputedStyle(e).animationDelay])")
    check(f"rows animate with growing delays {names[:4]}", len(names) >= 9 and all(n[0] == "tl-item" for n in names) and names[0][1] == "0s" and names[1][1] == "0.03s" and names[8][1] == "0.24s", names)
    pg.wait_for_timeout(1000)
    check("the mark is removed afterwards", not pg.evaluate("document.querySelector('#history-list').hasAttribute('data-stg')"))
    pg.evaluate("renderHistory()"); pg.wait_for_timeout(50)
    check("a later re-render does not animate", pg.evaluate("[...document.querySelectorAll('#history-list > *')].every(e => getComputedStyle(e).animationName === 'none')"))
    pg.evaluate("setHistFilter('phrases')") if pg.evaluate("typeof setHistFilter") == "function" else None
    pg.wait_for_timeout(100)
    check("switching the filter marks the lists again", pg.evaluate("document.querySelector('#phrase-list').hasAttribute('data-stg')"))
    pg.evaluate("switchTab('money')"); pg.wait_for_timeout(100)
    check("money list is marked when the tab opens", pg.evaluate("document.querySelector('#money-list').hasAttribute('data-stg')"))
    # ---- 折りたたみの開閉 ----
    pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('#unit-card').open = true"); pg.wait_for_timeout(60)
    check(f"fold body slides in when opened ({anim(pg, '#unit-card > .money-fold-body')})", anim(pg, "#unit-card > .money-fold-body") == "tl-fold")
    ctx.close()
    # ---- 動きを減らす設定 ----
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.add_init_script(FAKE)
    pg.goto(B + "/", wait_until="networkidle")
    pg.click("#nav-history"); pg.evaluate("setHistFilter('all')"); pg.wait_for_timeout(100)
    check("reduced motion: no stagger mark", not pg.evaluate("document.querySelector('#history-list').hasAttribute('data-stg')"))
    names = pg.evaluate("[...document.querySelectorAll('#history-list > *')].map(e => getComputedStyle(e).animationName)")
    check("reduced motion: rows have no animation", all(n == "none" for n in names), names)
    ctx.close(); br.close()
check("no page errors", not errs, errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
