"""v1.17.25: 会話の自動判定・連続会話（実画面）。使い方: python tests/e2e_v11725.py"""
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
    en = bool(re.search(r"[A-Za-z]", t))
    if "either" in p:
        return json.dumps({"detected_language": "English" if en else "Japanese", "source_text": t, "translation": ("JA:" if en else "EN:") + t, "pronunciation": ""})
    return json.dumps({"detected_language": "English" if en else "Japanese", "source_text": t, "translation": "T:" + t, "pronunciation": ""})
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5161, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5161"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
FAKE = """
window.__queue = []; window.__recLangs = []; window.__starts = 0; window.__blockStart = false; window.__spoken = []; window.__delay = 60;
window.webkitSpeechRecognition = window.SpeechRecognition = function () {
  this.start = () => {
    if (window.__blockStart) { throw new Error('not allowed'); }
    window.__starts++; window.__recLangs.push(this.lang);
    setTimeout(() => {
      this.onstart && this.onstart();
      setTimeout(() => {
        const t = window.__queue.shift();
        if (t === undefined) { this.onerror && this.onerror({ error: 'no-speech' }); }
        else { this.onresult && this.onresult({ results: [[{ transcript: t }]] }); }
        this.onend && this.onend();
      }, window.__delay);
    }, 10);
  };
  this.stop = () => { setTimeout(() => this.onend && this.onend(), 5); };
};
window.__ss = { speak(u) { window.__spoken.push(u.text); setTimeout(() => u.dispatchEvent(new Event('end')), 40); }, cancel() {}, getVoices() { return []; }, speaking: false };
Object.defineProperty(window, 'speechSynthesis', { value: window.__ss, configurable: true });
window.SpeechSynthesisUtterance = function (t) { this.text = t; this.volume = 1; this._l = {}; this.addEventListener = (e, f) => { (this._l[e] = this._l[e] || []).push(f); }; this.dispatchEvent = (ev) => { (this._l[ev.type] || []).forEach(f => f(ev)); if (this['on' + ev.type]) this['on' + ev.type](ev); }; };
"""
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.goto(B + "/", wait_until="networkidle")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(900)
    pg.evaluate("localStorage.setItem('tl_conv_langs_v1', JSON.stringify({A:'Japanese', B:'English'}))")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(600)
    pg.evaluate("switchTab('conversation')"); pg.wait_for_timeout(500)
    # ---- スイッチ ----
    check("two switches, OFF at first", pg.get_attribute("#conv-detect", "aria-checked") == "false" and pg.get_attribute("#conv-cont", "aria-checked") == "false")
    h = pg.evaluate("[...document.querySelectorAll('.conv-sw')].map(b => { const r = b.getBoundingClientRect(); return [r.height, r.left, r.right, b.scrollWidth > b.clientWidth + 1]; })")
    check(f"switches are tappable and fit {h}", all(x[0] >= 43.9 and x[1] >= 0 and x[2] <= 390 and not x[3] for x in h))
    check("labels", pg.inner_text("#conv-detect").replace("\n", " ").startswith("自動判定") and "OFF" in pg.inner_text("#conv-detect"), pg.inner_text("#conv-detect"))
    check("the manual 'swap after sending' option is still there", pg.is_visible("#conv-auto-switch"))
    # ---- 自動判定 OFF = 今までどおり（手動で話者を選ぶ）----
    pg.fill("#conv-input", "Hello"); pg.press("#conv-input", "Enter"); pg.wait_for_selector("#conv-log > div", timeout=8000); pg.wait_for_timeout(300)
    check("OFF: manual path (source A = Japanese, no pair call)", not any("either" in c for c in CALLS) and "話者A" in pg.inner_text("#conv-log"), pg.inner_text("#conv-log")[:80])
    pg.evaluate("clearConversation()"); pg.wait_for_timeout(200)
    # ---- 自動判定 ON（打った文）----
    pg.click("#conv-detect"); pg.wait_for_timeout(150)
    check("detect ON shows the state and the note", pg.get_attribute("#conv-detect", "aria-checked") == "true" and "ON" in pg.inner_text("#conv-detect") and pg.is_visible("#conv-mode-note"))
    check("the choice is saved", pg.evaluate("JSON.parse(localStorage.getItem('tl_chat_prefs_v1')).detect") is True)
    pg.fill("#conv-input", "Where is the station?"); pg.press("#conv-input", "Enter")
    pg.wait_for_selector("#conv-log > div", timeout=8000); pg.wait_for_timeout(400)
    txt = pg.inner_text("#conv-log")
    check(f"English text is put on speaker B and translated into Japanese", "話者B · English" in txt and "JA:Where is the station?" in txt, txt[:120])
    check("a swap button is on the auto-detected bubble", pg.evaluate("document.querySelectorAll('#conv-log .conv-flip').length") == 1)
    check("next speaker is A (prediction)", "話者A" in pg.inner_text("#conv-status"), pg.inner_text("#conv-status"))
    # ---- 入れ替え ----
    n = len(CALLS)
    pg.click("#conv-log .conv-flip"); pg.wait_for_timeout(700)
    txt = pg.inner_text("#conv-log")
    check("swap moves the bubble to speaker A and translates again", "話者A · 日本語" in txt and "T:Where is the station?" in txt and len(CALLS) == n + 1, txt[:150])
    check("only one bubble remains", pg.evaluate("document.querySelectorAll('#conv-log > div').length") == 1)
    check("saved chat follows the swap", pg.evaluate("JSON.parse(localStorage.getItem('tl_chat_v1')).map(m => m.side + ':' + m.srcLang)") == ["A:Japanese"])
    pg.evaluate("clearConversation()"); pg.wait_for_timeout(200)
    # ---- 声（1回）: 自動判定 ON ----
    pg.evaluate("window.__queue = ['Thank you'], window.__recLangs.length = 0")
    pg.click("#conv-mic"); pg.wait_for_selector("#conv-log > div", timeout=8000); pg.wait_for_timeout(400)
    check("one-shot voice also decides the side", "話者B · English" in pg.inner_text("#conv-log"), pg.inner_text("#conv-log")[:100])
    check("recognition starts with the predicted speaker's language (A = ja-JP)", pg.evaluate("window.__recLangs[0]") == "ja-JP", pg.evaluate("window.__recLangs"))
    check("no second listen without continuous mode", pg.evaluate("window.__starts") == 1)
    pg.evaluate("clearConversation()"); pg.wait_for_timeout(200)
    # ---- 連続会話 ----
    pg.click("#conv-cont"); pg.wait_for_timeout(150)
    check("continuous ON turns auto read-aloud on", pg.evaluate("document.getElementById('conv-auto-speak').checked") is True and pg.get_attribute("#conv-cont", "aria-checked") == "true")
    pg.evaluate("window.__queue = ['こんにちは', 'Nice to meet you', 'お名前は？']; window.__starts = 0; window.__recLangs.length = 0; window.__spoken.length = 0")
    pg.click("#conv-mic")
    pg.wait_for_function("document.querySelectorAll('#conv-log > div').length >= 3", timeout=15000)
    pg.wait_for_function("document.getElementById('conv-status').textContent.includes('止めました')", timeout=15000)
    st = pg.inner_text("#conv-status")
    check(f"three turns were handled automatically, then it stopped for silence ({st})", "声が聞こえない" in st, st)
    check("each translation was read aloud", len(pg.evaluate("window.__spoken")) >= 3, pg.evaluate("window.__spoken"))
    check("listening restarted automatically (>= 4 starts)", pg.evaluate("window.__starts") >= 4, pg.evaluate("window.__starts"))
    langs = pg.evaluate("window.__recLangs")
    check(f"language follows the predicted speaker {langs[:4]}", langs[0] == "ja-JP" and langs[1] == "en-US" and langs[2] == "ja-JP", langs)
    sides = pg.evaluate("[...document.querySelectorAll('#conv-log > div')].map(d => d.innerText.split('\\n')[0].trim())")
    check(f"speakers were decided from the language {sides}", "話者A" in sides[0] and "話者B" in sides[1] and "話者A" in sides[2], sides)
    check("mic icon is back to a microphone", "fa-microphone" in pg.get_attribute("#conv-mic i", "class"))
    # ---- 連続会話: 手で止める ----
    pg.evaluate("clearConversation()"); pg.wait_for_timeout(200)
    pg.evaluate("window.__queue = Array.from({length: 40}, (_, i) => i % 2 ? 'Yes' : 'はい'); window.__starts = 0; window.__delay = 700")
    pg.click("#conv-mic"); pg.wait_for_function("document.querySelectorAll('#conv-log > div').length >= 1", timeout=8000)
    pg.evaluate("document.getElementById('conv-mic').scrollIntoView({block: 'center'})"); pg.wait_for_timeout(150)   # 下のタブに重ならない位置で押す（v1.17.30: 入口のボタンが増えて下がった）
    pg.click("#conv-mic", force=True); pg.wait_for_timeout(1500); pg.evaluate("window.__delay = 60")   # 動き続けるマイクは、強制で押す
    n1 = pg.evaluate("document.querySelectorAll('#conv-log > div').length")
    pg.wait_for_timeout(1500)
    check(f"tapping the mic ends the session (no more turns: {n1})", n1 < 20 and pg.evaluate("document.querySelectorAll('#conv-log > div').length") == n1 and "終わりました" in pg.inner_text("#conv-status"), pg.inner_text("#conv-status"))
    # ---- 自動で始められない（iPhone が止めたとき）----
    pg.evaluate("clearConversation()"); pg.wait_for_timeout(200)
    pg.evaluate("window.__queue = ['はい']; window.__starts = 0; window.__blockStart = false")
    pg.click("#conv-mic"); pg.wait_for_function("document.querySelectorAll('#conv-log > div').length >= 1", timeout=8000)
    pg.evaluate("window.__blockStart = true"); pg.wait_for_timeout(1500)
    st = pg.inner_text("#conv-status")
    check(f"if the restart is refused, it stops and says to tap the mic ({st})", "マイクを押してください" in st, st)
    pg.evaluate("window.__blockStart = false")
    # ---- 画面を離れると止まる ----
    pg.evaluate("window.__queue = ['はい', 'Yes', 'ok', 'ok']; window.__starts = 0")
    pg.click("#conv-mic"); pg.wait_for_function("window.__starts >= 1", timeout=5000)
    pg.evaluate("switchTab('text')"); pg.wait_for_timeout(1200)
    s0 = pg.evaluate("window.__starts"); pg.wait_for_timeout(1200)
    check("leaving the conversation tab stops the session", pg.evaluate("window.__starts") == s0)
    # ---- 設定が残る ----
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(600); pg.evaluate("switchTab('conversation')"); pg.wait_for_timeout(300)
    check("both switches stay ON after reload", pg.get_attribute("#conv-detect", "aria-checked") == "true" and pg.get_attribute("#conv-cont", "aria-checked") == "true")
    pg.click("#conv-auto-speak"); pg.wait_for_timeout(100)
    prefs = pg.evaluate("JSON.parse(localStorage.getItem('tl_chat_prefs_v1'))")
    check(f"other chat options do not erase the new switches {prefs}", prefs.get("detect") is True and prefs.get("cont") is True, prefs)
    pg.click("#conv-detect"); pg.click("#conv-cont"); pg.wait_for_timeout(100)
    check("both can be turned OFF again", pg.get_attribute("#conv-detect", "aria-checked") == "false" and pg.get_attribute("#conv-cont", "aria-checked") == "false")
    check("no horizontal scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
    check("no page errors", not errs, errs)
    br.close()
print("FAILS" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
