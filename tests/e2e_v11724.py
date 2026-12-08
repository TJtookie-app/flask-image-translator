"""v1.17.24: 読み上げの速さ・声（実画面）。使い方: python tests/e2e_v11724.py"""
import os, sys, threading, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
translator._generate = lambda parts, system=None: '{"detected_language":"English","source_text":"hello","translation":"こんにちは","pronunciation":""}'
limiter.reset()
srv = make_server("127.0.0.1", 5160, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5160"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
FAKE = """
window.__spoken = []; window.__voiceList = [
  {name:'Kyoko', lang:'ja-JP', voiceURI:'com.apple.kyoko'}, {name:'Otoya (Premium)', lang:'ja-JP', voiceURI:'com.apple.otoya.premium'},
  {name:'Samantha', lang:'en-US', voiceURI:'com.apple.samantha'}];
window.__ss = { speak(u) { window.__spoken.push({text:u.text, rate:u.rate, voice:u.voice && u.voice.voiceURI, lang:u.lang}); }, cancel() {}, getVoices() { return window.__voiceList; }, speaking:false, addEventListener(t, f) { window.__vc = f; } };
Object.defineProperty(window, 'speechSynthesis', { value: window.__ss, configurable: true });
window.SpeechSynthesisUtterance = function (t) { this.text = t; this.volume = 1; this.rate = 1; };
"""
def last(pg): return pg.evaluate("window.__spoken[window.__spoken.length-1]")
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.goto(B + "/", wait_until="networkidle")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(900)
    pg.click("#nav-history"); pg.click("#hf-settings"); pg.wait_for_timeout(300)
    check("rate buttons: slow / normal / fast", pg.evaluate("[...document.querySelectorAll('[data-setting=rate] .set-opt')].map(b => b.dataset.v + ':' + b.textContent.trim())") == ["slow:ゆっくり", "normal:ふつう", "fast:速い"])
    check("normal is selected by default", pg.get_attribute("[data-setting=rate] [data-v=normal]", "aria-pressed") == "true")
    sizes = pg.evaluate("[...document.querySelectorAll('[data-setting=rate] .set-opt, #tts-test, #set-voice')].map(e => e.getBoundingClientRect().height)")
    check(f"controls are tappable {sizes}", all(h >= 43.9 for h in sizes))
    opts = pg.evaluate("[...document.querySelectorAll('#set-voice option')].map(o => o.value)")
    check(f"voice list is for the target language only {opts}", opts == ["", "com.apple.otoya.premium", "com.apple.kyoko"], opts)
    check("premium voice is marked", "★" in pg.inner_text("#set-voice option:nth-child(2)"))
    check("label names the language", "日本語" in pg.inner_text("#tts-voice-label"), pg.inner_text("#tts-voice-label"))
    # 速さ
    pg.click("[data-setting=rate] [data-v=slow]"); pg.wait_for_timeout(100)
    l = last(pg)
    check(f"slow plays a sample at 0.75 {l}", l and l["rate"] == 0.75 and l["text"] == "日本語", l)
    check("slow is saved and marked", pg.evaluate("JSON.parse(localStorage.getItem('tl_settings_v1')).rate") == "slow" and pg.get_attribute("[data-setting=rate] [data-v=slow]", "aria-pressed") == "true")
    pg.click("[data-setting=rate] [data-v=fast]"); pg.wait_for_timeout(100)
    check("fast plays at 1.3", last(pg)["rate"] == 1.3, last(pg))
    # 声
    pg.select_option("#set-voice", "com.apple.otoya.premium"); pg.wait_for_timeout(100)
    l = last(pg)
    check(f"choosing a voice plays it {l}", l["voice"] == "com.apple.otoya.premium", l)
    check("voice is saved per language", pg.evaluate("JSON.parse(localStorage.getItem('tl_settings_v1')).voices") == {"ja": "com.apple.otoya.premium"})
    # 翻訳結果の読み上げにも効く
    pg.click("#nav-translate") if pg.query_selector("#nav-translate") else pg.evaluate("switchTab('text')")
    pg.wait_for_timeout(300)
    pg.fill("textarea[name=direct_text]", "hello")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000); pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('#tab-text .rc-btn:has(.fa-volume-high)').scrollIntoView({block:'center'})")
    pg.click("#tab-text .rc-box:not(#local-result) .rc-btn:has(.fa-volume-high)"); pg.wait_for_timeout(150)
    l = last(pg)
    check(f"reading a result uses the saved voice and speed {l}", l["voice"] == "com.apple.otoya.premium" and l["rate"] == 1.3 and l["text"] == "こんにちは", l)
    # 再読み込み後も残る
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(600)
    pg.click("#nav-history"); pg.click("#hf-settings"); pg.wait_for_timeout(300)
    check("settings persist", pg.get_attribute("[data-setting=rate] [data-v=fast]", "aria-pressed") == "true" and pg.input_value("#set-voice") == "com.apple.otoya.premium")
    pg.select_option("#set-voice", ""); pg.wait_for_timeout(100)
    check("automatic removes the saved voice", pg.evaluate("JSON.parse(localStorage.getItem('tl_settings_v1')).voices") == {})
    # 壊れた保存値
    pg.evaluate("localStorage.setItem('tl_settings_v1', JSON.stringify({rate:'warp', voices:{ja:5, en:'x'.repeat(300), fr:'ok'}}))")
    st = pg.evaluate("loadSettings()")
    check(f"bad saved values are ignored {st['rate']} {st['voices']}", st["rate"] == "normal" and st["voices"] == {"fr": "ok"}, st)
    # 声が1つも無い言語・あとから届く声
    pg.evaluate("window.__voiceList.length = 0; window.__vc && window.__vc()"); pg.wait_for_timeout(100)
    check("no voices: note shown, select hidden", pg.is_visible("#tts-note") and not pg.is_visible("#set-voice") and not pg.is_visible("#tts-test"))
    pg.evaluate("window.__voiceList.push({name:'Kyoko', lang:'ja-JP', voiceURI:'com.apple.kyoko'}); window.__vc && window.__vc()"); pg.wait_for_timeout(100)
    check("voices that arrive later appear", pg.is_visible("#set-voice") and not pg.is_visible("#tts-note"))
    check("no horizontal scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
    check("no page errors", not errs, errs)
    br.close()
print("FAILS" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
