"""v1.17.32: 言語が100に。「β」（方言・クレオールに近い言語）は最後のグループ。使い方: python tests/e2e_v11731.py"""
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
    return json.dumps({"detected_language": "English", "source_text": t, "translation": "T:" + t, "pronunciation": ""})
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5178, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5178"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
FAKE = open(os.path.join(ROOT, "tests", "e2e_v11725.py"), encoding="utf-8").read().split('FAKE = """')[1].split('"""')[0]
# 音声入力に対応していない言語は、開始すると language-not-supported を返す
FAKE = FAKE.replace("window.__starts++; window.__recLangs.push(this.lang);", "window.__starts++; window.__recLangs.push(this.lang); if ((window.__unsupported || []).includes(this.lang)) { setTimeout(() => { this.onerror && this.onerror({ error: 'language-not-supported' }); this.onend && this.onend(); }, 20); return; }")
def voices(codes):   # 端末にある読み上げの声（言語だけ）。voiceschanged も使えるようにする
    return """(() => { window.__voices = %s.map(l => ({lang: l, name: l})); const ls = [];
      const ss = { speak() {}, cancel() {}, speaking: false, getVoices: () => window.__voices, addEventListener: (e, f) => { if (e === 'voiceschanged') ls.push(f); }, removeEventListener() {} };
      window.__fireVoices = () => ls.forEach(f => f());
      Object.defineProperty(window, 'speechSynthesis', { value: ss, configurable: true }); })();""" % json.dumps(codes)
def visible_marks(pg):
    return pg.evaluate("[...document.querySelectorAll('.lang-opt[data-vcode]')].filter(e => !e.querySelector('.nv').classList.contains('hidden')).map(e => e.querySelector('input').value)")
with sync_playwright() as p:
    br = p.chromium.launch()
    def new_page(init=None):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        if init: pg.add_init_script(init)
        pg.goto(B + "/start", wait_until="networkidle")
        pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'});
            for (const [n, t] of [['English', 'source'], ['Japanese', 'target']]) await fetch('/set-language', {method: 'POST', body: new URLSearchParams({target_lang: n, lang_type: t})}); }""")
        return pg
    pg = new_page(voices(["ja-JP", "en-US", "zh-HK", "zh-CN", "ar-SA"]))
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    check("picker: 100 languages, the last group is the beta group", pg.locator("#all-group .lang-opt").count() == 100 and pg.locator(".region-group .region-h").last.inner_text() == "β 方言・クレオールに近い言語")
    check("picker: exactly the 11 beta languages carry the β badge, all in the last group", pg.locator(".beta-badge").count() == 11 and pg.locator("[data-region=beta] .beta-badge").count() == 11)
    names = pg.evaluate("[...document.querySelectorAll('[data-region=beta] input')].map(i => i.value)")
    check("picker: beta group order", names == ["Cantonese", "Wu Chinese", "Hokkien (Southern Min)", "Hakka", "Bhojpuri", "Maithili", "Awadhi", "Saraiki", "Nigerian Pidgin", "Egyptian Arabic", "Moroccan Arabic"], names)
    marks = visible_marks(pg)
    check("voice mark: Cantonese has none when a zh-HK voice exists; Wu/Hakka/Pidgin have; Egyptian Arabic has none (Arabic voice)", "Cantonese" not in marks and {"Wu Chinese", "Hakka", "Nigerian Pidgin", "Bhojpuri"} <= set(marks) and "Egyptian Arabic" not in marks, marks)
    pg.evaluate("window.__voices.splice(2, 1); window.__fireVoices()"); pg.wait_for_timeout(100)
    check("voice mark: Cantonese gets the mark when only Mandarin voices exist", "Cantonese" in visible_marks(pg))
    pg.fill("#lang-search", "canton"); pg.wait_for_timeout(100)
    check("search: 'canton' shows only Cantonese in the β group", pg.locator("#all-group .lang-opt:visible").count() == 1 and pg.locator(".region-group:visible .region-h").all_inner_texts() == ["β 方言・クレオールに近い言語"])
    pg.fill("#lang-search", "吳語"); pg.wait_for_timeout(100)
    check("search: by native name (Wu)", pg.locator("#all-group .lang-opt:visible input").first.get_attribute("value") == "Wu Chinese")
    pg.fill("#lang-search", "")
    pg.locator(".lang-opt:has(input[value='Cantonese'])").click(); pg.click("button[type=submit]"); pg.wait_for_url(B + "/", timeout=8000); pg.wait_for_timeout(300)
    pg.fill("form.tx-form textarea[name=direct_text]", "Where is the station?"); limiter.reset(); CALLS.clear()
    pg.locator("form.tx-form button[type=submit]").first.click(force=True); pg.wait_for_selector("#resultText-text", timeout=8000)
    check("translation to Cantonese goes to the AI with that language (not Chinese)", any("Cantonese" in c for c in CALLS) and "T:Where is the station?" in pg.inner_text("#resultText-text"), CALLS[:1])
    check("the speech code of Cantonese is zh-HK (so the Hong Kong voice is used)", pg.evaluate("TARGET_LANG_CODE || ''" if False else "(LANGS.find(l => l.name === 'Cantonese') || {}).code") == "zh-HK")
    # start 画面
    pg = new_page()
    pg.goto(B + "/start", wait_until="networkidle")
    check("start: β badges and the last group", pg.locator("#start-grid .beta-badge").count() == 11 and pg.locator("#start-grid .region-group h3").last.inner_text() == "β · Dialects & creoles")
    pg.fill("#start-search", "pidgin"); pg.wait_for_timeout(100)
    check("start: search 'pidgin' finds Nigerian Pidgin only", pg.locator(".start-opt:visible").count() == 1)
    # 会話の選択肢
    pg = new_page()
    pg.goto(B + "/", wait_until="networkidle"); pg.evaluate("switchTab('conversation')"); pg.wait_for_timeout(300)
    last = pg.evaluate("[...document.querySelectorAll('#conv-lang-A optgroup')].pop().label")
    cnt = pg.evaluate("document.querySelectorAll('#conv-lang-A option').length")
    check("conversation select: last group is β and the options carry β", last == "β 方言・クレオールに近い言語" and cnt == 100 and pg.evaluate("[...document.querySelectorAll('#conv-lang-A optgroup:last-child option')].every(o => o.textContent.endsWith(' β'))"))
    check("no page errors", not errs, errs[:2])
    br.close()
print("ALL OK" if not fails else "FAILS: " + str(fails))
sys.exit(1 if fails else 0)
