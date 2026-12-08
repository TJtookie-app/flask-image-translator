"""v1.17.19: 「…」メニューは上に開く、ライトの配色（実画面）。使い方: python tests/e2e_v11719.py"""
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
srv = make_server("127.0.0.1", 5155, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5155"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
def new_ctx(br, lang_from="English", lang_to="Japanese"):
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    return ctx
def goto_with_langs(pg, lang_from="English", lang_to="Japanese"):   # 言語はブラウザの中から送る（Secure の cookie は API の送信では付かないため）
    pg.goto(B + "/", wait_until="networkidle")   # ページの裏の通信が終わってから送る（cookie の書き込みが重ならないように）
    pg.evaluate("async ([a, b]) => { for (const [n, t] of [[a, 'source'], [b, 'target']]) await fetch('/set-language', {method: 'POST', body: new URLSearchParams({target_lang: n, lang_type: t})}); }", [lang_from, lang_to])
    pg.goto(B + "/", wait_until="domcontentloaded")
def rows(pg):
    return pg.evaluate("[...document.querySelectorAll('#sg-box .sg-row')].map(r => [r.querySelector('.sg-text').textContent, (r.querySelector('.sg-sub')||{}).textContent||'', r.querySelector('.sg-ic').className])")
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = new_ctx(br)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    goto_with_langs(pg)
    # ---- 入れ替え ----
    pg.fill("textarea[name=direct_text]", "hello")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000)
    pg.wait_for_timeout(900)
    n0 = len(CALLS)
    check(f"first translation called the AI once ({n0})", n0 == 1, n0)
    srcname = pg.inner_text("#source-lang-container a").strip(); tgtname = pg.inner_text("#target-lang-container a").strip()
    pg.click("#swap-lang-container button")
    pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000); pg.wait_for_timeout(900)
    check(f"swap made no AI call ({len(CALLS)})", len(CALLS) == n0, len(CALLS))
    ta = pg.input_value("#tab-text textarea[name=direct_text]"); res = pg.inner_text("#resultText-text").strip()
    check(f"input is now the translation, result is the original ({ta!r} / {res!r})", ta == "こんにちは" and res == "hello", (ta, res))
    s2, t2 = pg.inner_text("#source-lang-container a").strip(), pg.inner_text("#target-lang-container a").strip()
    check(f"languages swapped ({srcname}/{tgtname} -> {s2}/{t2})", (s2, t2) == (tgtname, srcname), (s2, t2))
    cls = pg.evaluate("[document.querySelector('#tab-text textarea').className.includes('swap-in-up'), document.querySelector('#tab-text .rc-box:not(#local-result)').className.includes('swap-in-down')]")
    check(f"swap animation classes are set {cls}", cls == [True, True], cls)
    # もう一度押すと、元に戻る
    pg.click("#swap-lang-container button"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000); pg.wait_for_timeout(500)
    ta = pg.input_value("#tab-text textarea[name=direct_text]")
    check(f"swapping again goes back ({ta!r}) with no AI call", ta == "hello" and len(CALLS) == n0, (ta, len(CALLS)))
    pg.screenshot(path="/tmp/v11719_swap.png")
    # 入力を書き換えたあとは、従来どおり言語だけ入れ替わる（文は変えない＝画面を作り直す）
    pg.fill("#tab-text textarea[name=direct_text]", "hello world")
    pg.click("#swap-lang-container button"); pg.wait_for_load_state("domcontentloaded"); pg.wait_for_timeout(400)
    check("edited input -> plain language swap (no result card)", pg.query_selector("#tab-text .rc-box:not(#local-result)") is None)
    ctx.close()

    # ---- 入力中の候補 ----
    base_calls = len(CALLS)
    ctx = new_ctx(br)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("""if(!localStorage.getItem('seeded')){localStorage.setItem('seeded','1');
        localStorage.setItem('tl_history_v1', JSON.stringify([{id:'a',ts:Date.now(),mode:'text',src:'Where is the station?',out:'駅はどこですか？',srcLang:'English',tgt:'Japanese',tcode:'ja-JP'}]));}""")
    goto_with_langs(pg)
    ta = "#tab-text textarea[name=direct_text]"
    pg.click(ta); pg.keyboard.type("Wher", delay=20); pg.wait_for_timeout(500)
    r = rows(pg)
    check(f"history candidate (prefix) with its translation {r}", any(x[0] == "Where is the station?" and x[1] == "駅はどこですか？" and "clock-rotate-left" in x[2] for x in r), r)
    pg.fill(ta, ""); pg.keyboard.type("helo", delay=20); pg.wait_for_timeout(500)
    r = rows(pg)
    check(f"typo 'helo' suggests Hello from the phrasebook, marked as a guess {r}", any(x[0] == "Hello" and x[1] == "こんにちは" and "circle-question" in x[2] for x in r), r)
    check(f"no false hit across word borders ('helo' in 'the lost') {r}", not any("lost" in x[0] for x in r), r)
    pg.fill(ta, ""); pg.keyboard.type("Thank yo", delay=20); pg.wait_for_timeout(500)
    r = rows(pg)
    check(f"phrasebook prefix match {r}", any(x[0].startswith("Thank you") and "fa-book" in x[2] for x in r), r)
    pg.fill(ta, ""); pg.keyboard.type("Whre is the statoin", delay=20); pg.wait_for_timeout(500)
    r = rows(pg)
    check(f"two typos still find the history sentence {r}", any(x[0] == "Where is the station?" for x in r), r)
    check("at most 3 candidates", len(r) <= 3, r)
    pg.fill(ta, ""); pg.keyboard.type("zzqxv", delay=20); pg.wait_for_timeout(400)
    check("nothing similar -> box hidden", not pg.is_visible("#sg-box"))
    pg.fill(ta, ""); pg.keyboard.type("h", delay=20); pg.wait_for_timeout(300)
    check("one letter -> box hidden", not pg.is_visible("#sg-box"))
    pg.fill(ta, ""); pg.keyboard.type("Wher", delay=20); pg.wait_for_timeout(500)
    pg.screenshot(path="/tmp/v11719_suggest.png")
    pg.click("#sg-box .sg-row"); pg.wait_for_timeout(200)
    check(f"tapping a candidate fills the box ({pg.input_value(ta)!r}) and closes the list", pg.input_value(ta) == "Where is the station?" and not pg.is_visible("#sg-box"))
    check("the box keeps focus after tapping a candidate", pg.evaluate("document.activeElement.name") == "direct_text")
    check("counter updated", "21" in pg.inner_text("#ia-count"), pg.inner_text("#ia-count"))
    check("no AI call while suggesting", len(CALLS) == base_calls, (len(CALLS), base_calls))
    # 自動判定のとき・長い文では出さない
    pg.fill(ta, "x" * 80); pg.wait_for_timeout(300)
    check("long text -> no candidates", not pg.is_visible("#sg-box"))
    # 日本語で打つとき（翻訳元=日本語）
    ctx2 = new_ctx(br); pg2 = ctx2.new_page(); pg2.on("pageerror", lambda e: errs.append(str(e)))
    goto_with_langs(pg2, "Japanese", "English")
    pg2.click(ta); pg2.keyboard.type("ありが", delay=20); pg2.wait_for_timeout(500)
    r = rows(pg2)
    check(f"Japanese typing finds the Japanese phrase with its English translation {r}", any(x[0].startswith("ありがとう") and x[1].startswith("Thank you") for x in r), r)
    pg2.screenshot(path="/tmp/v11719_suggest_ja.png")
    ctx2.close()
    ctx.close()
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
