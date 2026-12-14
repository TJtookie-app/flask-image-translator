"""v1.17.31: 言語が60に（世界の使用者数の上位60）。言語選択の地域グループ・「読み上げなし」マーク・検索。使い方: python tests/e2e_v11731.py"""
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
srv = make_server("127.0.0.1", 5177, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5177"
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
    def new_page(init=None, fake=False):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        if fake: pg.add_init_script(FAKE)
        if init: pg.add_init_script(init)
        pg.goto(B + "/start", wait_until="networkidle")
        pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'});
            for (const [n, t] of [['English', 'source'], ['Japanese', 'target']]) await fetch('/set-language', {method: 'POST', body: new URLSearchParams({target_lang: n, lang_type: t})}); }""")
        return pg
    # ---- はじめの言語選び（英語の見出し）----
    pg = new_page()
    pg.goto(B + "/start", wait_until="networkidle")
    check("start: 100 languages, in 7 regions with English headings", pg.locator(".start-opt").count() == 100 and pg.locator("#start-grid .region-group:not(.rec-group) h3").all_inner_texts() == ["East Asia", "Southeast Asia", "South Asia", "Middle East & Central Asia", "Europe & the Americas", "Africa", "β · Dialects & creoles"], pg.locator("#start-grid .region-group:not(.rec-group) h3").all_inner_texts())
    pg.fill("#start-search", "pash"); pg.wait_for_timeout(100)
    check("start: searching hides the other languages and empty regions", pg.locator(".start-opt:visible").count() == 1 and pg.locator("#start-grid .region-group:visible").count() == 1)
    pg.fill("#start-search", "zzzz"); pg.wait_for_timeout(100)
    check("start: no result hides all headings and shows the message", pg.locator("#start-grid .region-group:visible").count() == 0 and pg.is_visible("#start-empty"))
    # ---- 言語選択（日本語の見出し）と、読み上げなしマーク ----
    pg = new_page(voices(["ja-JP", "en-US", "zh-CN", "hi-IN", "es-ES", "he-IL", "nb-NO"]))
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    heads = pg.locator(".region-group .region-h").all_inner_texts()
    check("picker: seven regions with Japanese headings", heads == ["東アジア", "東南アジア", "南アジア", "中東・中央アジア", "ヨーロッパ・アメリカ", "アフリカ", "β 方言・クレオールに近い言語"], heads)
    counts = pg.evaluate("[...document.querySelectorAll('.region-group')].map(g => g.querySelectorAll('.lang-opt').length)")
    check(f"picker: 5/11/15/13/31/14/11 languages in the regions {counts}", counts == [5, 11, 15, 13, 31, 14, 11])
    check("picker: all 100 languages once (recent group is empty at first)", pg.locator("#all-group .lang-opt").count() == 100 and pg.locator("#all-group input[type=radio]").count() == 100)
    marks = visible_marks(pg)
    check("mark: Telugu, Marathi, Hausa have no voice here", {"Telugu", "Marathi", "Hausa", "Burmese", "Pashto"} <= set(marks), marks)
    check("mark: languages with a voice have none (ja/en/hi/es/he/nb)", not ({"Japanese", "English", "Hindi", "Spanish", "Hebrew", "Norwegian", "Chinese (Simplified)"} & set(marks)), marks)
    check("mark: Traditional Chinese has none when only zh-CN exists", "Chinese (Traditional)" in marks)
    check("mark: the explanation line is shown", pg.is_visible("#nv-note") and "読み上げの声がありません" in pg.inner_text("#nv-note"))
    pos = pg.evaluate("(() => { const e = document.querySelector(\".lang-opt[data-vcode='te-IN']\"), b = e.querySelector('.nv').getBoundingClientRect(), r = e.getBoundingClientRect(); return [b.right <= r.right + 1, b.bottom <= r.bottom + 1, b.left > r.left + r.width / 2, b.top > r.top + r.height / 2]; })()")
    check("mark: sits at the bottom-right of the card", all(pos), pos)
    check("mark: the icon is accessible (label)", pg.get_attribute(".lang-opt[data-vcode='te-IN'] .nv", "aria-label") == "読み上げなし")
    # ---- 検索 ----
    pg.fill("#lang-search", "telu"); pg.wait_for_timeout(100)
    check("search: 'telu' shows only Telugu and only its region", pg.locator("#all-group .lang-opt:visible").count() == 1 and pg.locator(".region-group:visible .region-h").all_inner_texts() == ["南アジア"])
    pg.fill("#lang-search", "ಕನ್ನಡ"); pg.wait_for_timeout(100)
    check("search: by native name (Kannada)", pg.locator("#all-group .lang-opt:visible input").first.get_attribute("value") == "Kannada")
    pg.fill("#lang-search", "zzzz"); pg.wait_for_timeout(100)
    check("search: no result hides every heading", pg.locator(".region-group:visible").count() == 0 and pg.is_visible("#no-results"))
    pg.fill("#lang-search", ""); pg.wait_for_timeout(100)
    check("search: cleared shows everything again", pg.locator(".region-group:visible").count() == 7)
    # ---- 選ぶ→翻訳先になる ----
    pg.locator(".lang-opt:has(input[value='Marathi'])").click()
    pg.click("button[type=submit]"); pg.wait_for_url(B + "/", timeout=8000); pg.wait_for_timeout(300)
    check("picked Marathi: it is the target language now", "मराठी" in pg.inner_text("body"), pg.evaluate("TARGET_LANG"))
    pg.fill("form.tx-form textarea[name=direct_text]", "Hello there"); limiter.reset(); CALLS.clear()
    pg.locator("form.tx-form button[type=submit]").first.click(force=True); pg.wait_for_selector("#resultText-text", timeout=8000)
    check("translation to Marathi goes to the AI with that language", any("Marathi" in c for c in CALLS) and "T:Hello there" in pg.inner_text("#resultText-text"), CALLS[:1])
    # ---- 声の一覧が無い・遅れて届く・読み上げが使えない ----
    pg = new_page(voices([]))
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    check("no voices at all: no marks (it must not mark every language)", visible_marks(pg) == [] and not pg.is_visible("#nv-note"))
    pg.evaluate("window.__voices.push({lang: 'ja-JP'}, {lang: 'en-US'}); window.__fireVoices()"); pg.wait_for_timeout(100)
    m2 = visible_marks(pg)
    check("voices arrive later (voiceschanged): marks appear", "Telugu" in m2 and "Japanese" not in m2, m2)
    # 合図(voiceschanged)が来なくても、声の一覧が遅れて届けば印が付く（iPhone の挙動）
    pg = new_page(voices([]))
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    check("count line shows 0 voices at first", "0" in pg.inner_text("#nv-count"), pg.inner_text("#nv-count"))
    pg.evaluate("window.__voices.push({lang: 'ja-JP'}, {lang: 'en-US'})"); pg.wait_for_timeout(900)
    m3 = visible_marks(pg)
    check("late voices without any event: polling finds them and marks", "Telugu" in m3 and "Japanese" not in m3 and "2" in pg.inner_text("#nv-count"), (m3[:3], pg.inner_text("#nv-count")))
    # 一覧が空のままでも、読み上げに失敗した言語は覚えていて印を付ける
    pg = new_page(voices([]))
    pg.evaluate("localStorage.setItem('tl_novoice_v1', JSON.stringify(['ha', 'yo']))")
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    check("empty list: only the remembered failed languages get the mark", sorted(visible_marks(pg)) == ["Hausa", "Yoruba"], visible_marks(pg))
    # 読み上げが language-unavailable で失敗したら、その言語を覚える
    pg = new_page("""(() => { class U { constructor(t) { this.text = t; this._l = {}; } addEventListener(e, f) { this._l[e] = f; } }
        window.SpeechSynthesisUtterance = U;
        Object.defineProperty(window, 'speechSynthesis', { value: { getVoices: () => [], cancel() {}, addEventListener() {}, speak(u) { setTimeout(() => u._l.error && u._l.error({ error: 'language-unavailable' }), 10); } }, configurable: true }); })();""")
    pg.goto(B + "/", wait_until="networkidle"); pg.evaluate("speak('hello', 'ha-NG')"); pg.wait_for_timeout(200)
    check("speak error language-unavailable is remembered", pg.evaluate("localStorage.getItem('tl_novoice_v1')") == '["ha"]', pg.evaluate("localStorage.getItem('tl_novoice_v1')"))
    pg = new_page("delete window.speechSynthesis; Object.defineProperty(window, 'speechSynthesis', {value: undefined, configurable: true});")
    pg.goto(B + "/select-language?type=target", wait_until="networkidle")
    check("no speech synthesis: no marks, no errors", visible_marks(pg) == [] and not [e for e in errs if "speechSynthesis" in e], errs[:2])
    # ---- アプリ本体の選択肢（地域のグループ）----
    pg = new_page(fake=True)
    pg.evaluate("localStorage.setItem('tl_conv_langs_v1', JSON.stringify({A:'Japanese', B:'English'})); localStorage.removeItem('tl_ear_v1')")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(500)
    pg.evaluate("switchTab('conversation')"); pg.wait_for_timeout(300)
    og = pg.evaluate("[...document.querySelectorAll('#conv-lang-A optgroup')].map(g => [g.label, g.children.length])")
    check(f"conversation select: seven groups, 100 options {og}", [x[0] for x in og] == ["東アジア", "東南アジア", "南アジア", "中東・中央アジア", "ヨーロッパ・アメリカ", "アフリカ", "β 方言・クレオールに近い言語"] and sum(x[1] for x in og) == 100)
    check("conversation select: the chosen languages are kept", pg.input_value("#conv-lang-A") == "Japanese" and pg.input_value("#conv-lang-B") == "English")
    # ---- 音声入力に対応していない言語（イヤホンモード）----
    pg.evaluate("window.__unsupported = ['te-IN']")
    pg.click("#ear-open"); pg.wait_for_timeout(200)
    og = pg.evaluate("[...document.querySelectorAll('#ear-from optgroup')].length")
    pg.select_option("#ear-from", "Telugu"); pg.select_option("#ear-to", "Japanese"); pg.wait_for_timeout(100)
    pg.click("#ear-start"); pg.wait_for_function("document.getElementById('ear-start').getAttribute('aria-pressed') === 'false'", timeout=6000)
    check("earphone: a language the device cannot listen to stops with a clear message", og == 7 and "音声入力に対応していません" in pg.inner_text("#ear-state"), pg.inner_text("#ear-state"))
    pg.select_option("#ear-from", "English"); pg.evaluate("window.__queue = ['Good morning']; window.__starts = 0; window.__spoken = []"); limiter.reset()
    pg.click("#ear-start"); pg.wait_for_function("document.querySelectorAll('#ear-log .ear-row').length === 1", timeout=8000); pg.click("#ear-start")
    check("earphone: other languages still work", pg.inner_text("#ear-out") == "T:Good morning")
    check("no page errors", not errs, errs[:2])
    br.close()
print("ALL OK" if not fails else "FAILS: " + str(fails))
sys.exit(1 if fails else 0)
