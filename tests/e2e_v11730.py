"""v1.17.30: イヤホンモード（実画面）。使い方: python tests/e2e_v11730.py"""
import os, sys, threading, json, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
CALLS = []
def _gen(parts, system=None):
    p = parts[0] if parts and isinstance(parts[0], str) else str(parts); CALLS.append(p)
    text = re.search(r"<text>\n(.*?)\n</text>", p, re.S)
    t = text.group(1) if text else ""
    if "BOOM" in t: raise RuntimeError("boom")
    return json.dumps({"detected_language": "English", "source_text": t, "translation": "T:" + t, "pronunciation": "pron"})
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5176, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5176"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
FAKE = open(os.path.join(ROOT, "tests", "e2e_v11725.py"), encoding="utf-8").read().split('FAKE = """')[1].split('"""')[0]
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.goto(B + "/", wait_until="networkidle")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(900)
    pg.evaluate("localStorage.setItem('tl_conv_langs_v1', JSON.stringify({A:'Japanese', B:'English'})); localStorage.removeItem('tl_ear_v1')")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(600)
    pg.evaluate("switchTab('conversation')"); pg.wait_for_timeout(400)
    # ---- 入口と画面 ----
    check("the entry button is in the conversation tab", pg.is_visible("#ear-open") and "イヤホンモード" in pg.inner_text("#ear-open"))
    check("the panel is hidden at first", not pg.is_visible("#ear-panel"))
    pg.click("#ear-open"); pg.wait_for_timeout(300)
    check("the panel opens full screen", pg.is_visible("#ear-panel") and pg.evaluate("(() => { const r = document.getElementById('ear-panel').getBoundingClientRect(); return r.width >= 389 && r.height >= 843; })()"))
    check("from = partner (B, English), to = me (A, Japanese)", pg.input_value("#ear-from") == "English" and pg.input_value("#ear-to") == "Japanese")
    m = pg.evaluate("""(() => { const out = {over: document.getElementById('ear-panel').scrollWidth > 391};
        out.small = [...document.querySelectorAll('#ear-panel button, #ear-panel select, #ear-panel input[type=text]')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 43.9).map(e => e.id || e.className); return out; })()""")
    check(f"no sideways overflow, all controls are tappable {m}", not m["over"] and not m["small"])
    # ---- 聞く → 訳す → 声で流す → また聞く ----
    pg.evaluate("window.__queue = ['Where is the station?', 'Thank you very much']; window.__starts = 0; window.__spoken = []; window.__recLangs = []")
    pg.click("#ear-start"); pg.wait_for_function("document.querySelectorAll('#ear-log .ear-row').length === 2", timeout=15000)
    check("it listened in the partner's language", pg.evaluate("window.__recLangs[0]") == "en-US", pg.evaluate("window.__recLangs"))
    check("the translation (target = Japanese) is shown big", pg.inner_text("#ear-out") == "T:Thank you very much" and any("Japanese" in c for c in CALLS), pg.inner_text("#ear-out"))
    check("the pronunciation is shown", pg.is_visible("#ear-pron") and pg.inner_text("#ear-pron") == "pron")
    pg.wait_for_timeout(1300)
    spoken = [x for x in pg.evaluate("window.__spoken") if x.strip()]    # 空白1文字は iOS で読み上げを使えるようにする準備（unlockTTS）
    check("both sentences were read aloud (to the earphones)", spoken == ["T:Where is the station?", "T:Thank you very much"], spoken)
    check("the log shows newest first", pg.inner_text("#ear-log .ear-row .ear-row-s") == "Thank you very much")
    check("it keeps listening afterwards", pg.get_attribute("#ear-start", "aria-pressed") == "true" and "聞いています" in pg.inner_text("#ear-state") and pg.evaluate("window.__starts") >= 3, (pg.inner_text("#ear-state"), pg.evaluate("window.__starts")))
    check("the language selects are locked while it runs", pg.is_disabled("#ear-from") and pg.is_disabled("#ear-swap"))
    st = pg.evaluate("window.__starts")
    pg.click("#ear-start"); pg.wait_for_timeout(900)
    check("stop button stops it for good", pg.get_attribute("#ear-start", "aria-pressed") == "false" and "止めました" in pg.inner_text("#ear-state"), pg.inner_text("#ear-state"))
    pg.wait_for_timeout(1200)
    check("no new listening after stop", pg.evaluate("window.__starts") <= st + 1, (st, pg.evaluate("window.__starts")))
    h = pg.evaluate("JSON.parse(localStorage.getItem('tl_history_v1') || '[]').map(x => [x.mode, x.src, x.out, x.srcLang, x.tgt])")
    check("history got the two sentences (source English, target Japanese)", ["conversation", "Where is the station?", "T:Where is the station?", "English", "Japanese"] in h and ["conversation", "Thank you very much", "T:Thank you very much", "English", "Japanese"] in h, h)
    # ---- 声で流さない ----
    limiter.reset()
    pg.evaluate("window.__queue = ['Silent please']; window.__spoken = []")
    pg.uncheck("#ear-speak"); pg.click("#ear-start"); pg.wait_for_function("document.querySelectorAll('#ear-log .ear-row').length === 3", timeout=10000)
    pg.click("#ear-start"); pg.wait_for_timeout(500)
    check("speak off: shown but not read aloud", [x for x in pg.evaluate("window.__spoken") if x.strip()] == [], pg.evaluate("window.__spoken"))
    pg.check("#ear-speak")
    # ---- 入れ替え・保存 ----
    pg.click("#ear-swap"); pg.wait_for_timeout(200)
    check("swap exchanges the two languages", pg.input_value("#ear-from") == "Japanese" and pg.input_value("#ear-to") == "English")
    check("the choice is saved", pg.evaluate("JSON.parse(localStorage.getItem('tl_ear_v1')).from") == "Japanese")
    pg.evaluate("window.__queue = ['こんにちは']; window.__recLangs = []")
    pg.click("#ear-start"); pg.wait_for_function("window.__recLangs.length >= 1", timeout=5000); pg.click("#ear-start"); pg.wait_for_timeout(400)
    check("after the swap it listens in Japanese", pg.evaluate("window.__recLangs[0]") == "ja-JP", pg.evaluate("window.__recLangs"))
    pg.click("#ear-swap")
    # ---- 同じ言語 ----
    pg.select_option("#ear-to", "English"); pg.wait_for_timeout(150)
    check("same language: warning and start is disabled", pg.is_visible("#ear-warn") and pg.is_disabled("#ear-start"))
    pg.select_option("#ear-to", "Japanese"); pg.wait_for_timeout(150)
    check("different again: ok", not pg.is_visible("#ear-warn") and not pg.is_disabled("#ear-start"))
    # ---- 返事（大きく表示）----
    limiter.reset(); CALLS.clear()
    pg.fill("#ear-reply", "ありがとう"); pg.press("#ear-reply", "Enter"); pg.wait_for_selector(".big-overlay", timeout=8000)
    check("my reply is translated to the partner's language and shown big", "T:ありがとう" in pg.inner_text(".big-overlay") and any("English" in c for c in CALLS), pg.inner_text(".big-overlay"))
    check("the big display is above the panel", pg.evaluate("(() => { const r = document.querySelector('.big-box').getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!e.closest('.big-overlay'); })()"))
    check("the reply box was cleared", pg.input_value("#ear-reply") == "")
    pg.click(".big-close"); pg.wait_for_timeout(200)
    # ---- 声が聞こえない → 止まる ----
    pg.evaluate("window.__queue = []; window.__starts = 0")
    pg.click("#ear-start"); pg.wait_for_function("document.getElementById('ear-start').getAttribute('aria-pressed') === 'false'", timeout=25000)
    check("no voice for a while: it stops by itself", "声が聞こえない" in pg.inner_text("#ear-state") and pg.evaluate("window.__starts") >= 6, (pg.inner_text("#ear-state"), pg.evaluate("window.__starts")))
    # ---- マイクが使えない ----
    pg.evaluate("window.__blockStart = true")
    pg.click("#ear-start"); pg.wait_for_timeout(500)
    check("mic blocked: stops with a clear message", pg.get_attribute("#ear-start", "aria-pressed") == "false" and "マイク" in pg.inner_text("#ear-state"), pg.inner_text("#ear-state"))
    pg.evaluate("window.__blockStart = false")
    # ---- 訳せなかった → 止まって理由を出す ----
    limiter.reset()
    pg.evaluate("window.__queue = ['BOOM now']")
    pg.click("#ear-start"); pg.wait_for_function("document.getElementById('ear-start').getAttribute('aria-pressed') === 'false'", timeout=10000)
    check("a failed translation stops it and shows the reason", len(pg.inner_text("#ear-state").strip()) > 3 and "BOOM" not in pg.inner_text("#ear-out").replace("…", ""), pg.inner_text("#ear-state"))
    # ---- 画面を離れたら止まる ----
    limiter.reset()
    pg.evaluate("window.__queue = []")
    pg.click("#ear-start"); pg.wait_for_timeout(300)
    pg.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
    pg.wait_for_timeout(200)
    check("leaving the screen stops it", pg.get_attribute("#ear-start", "aria-pressed") == "false" and "画面を離れた" in pg.inner_text("#ear-state"), pg.inner_text("#ear-state"))
    pg.evaluate("Object.defineProperty(document, 'hidden', {value: false, configurable: true})")
    # ---- 閉じる ----
    pg.click("#ear-panel .ear-x"); pg.wait_for_timeout(200)
    check("the back arrow closes the panel", not pg.is_visible("#ear-panel") and pg.is_visible("#ear-open"))
    # ---- 既存の連続会話・自動判定は、そのまま ----
    check("conversation switches are still there", pg.is_visible("#conv-detect") and pg.is_visible("#conv-cont") and pg.is_visible("#conv-mic"))
    check("no page errors", not errs, errs[:2])
    br.close()
print("ALL OK" if not fails else "FAILS: " + str(fails))
sys.exit(1 if fails else 0)
