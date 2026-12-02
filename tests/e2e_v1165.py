"""v1.16.5（オフライン優先）のブラウザ確認。モデルは差し替え（'[ペア] 原文' を返す）。サーバー側の Gemini も差し替え。
使い方: python tests/e2e_v1165.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter

calls, state = [], {"mode": "ok"}
def fake(parts, system=None):
    calls.append(1)
    if state["mode"] == "busy":
        raise translator.TranslationError("err_failed")
    return '{"detected_language":"English","source_text":"x","translation":"サーバーの訳","pronunciation":""}'
translator._generate = fake
limiter.reset()
srv = make_server("127.0.0.1", 5135, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5135"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

STUB = ";OfflineMT.supported=()=>true;OfflineMT.isDownloaded=async()=>true;OfflineMT.translate=async(p,t,x)=>'['+p+'] '+t;"
def stub_route(route):
    url = route.request.url
    if not url.startswith(B): return route.abort()
    if "/js/offline_mt.js" in url:
        r = route.fetch(); return route.fulfill(response=r, body=r.text() + STUB)
    route.continue_()

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", stub_route)
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    ctx.request.post(B + "/set-language", form={"type": "target", "lang": "Japanese"}) if False else None
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.wait_for_function("typeof OfflineText!=='undefined' && typeof loadSettings==='function'")
    tgt = pg.evaluate("TARGET_LANG")
    def send(text, extra=None):
        pg.fill("textarea[name=direct_text]", text)
        pg.click("#tab-text button[type=submit]")
        pg.wait_for_timeout(900)
    def local_visible(): return pg.evaluate("!document.getElementById('local-result').classList.contains('hidden')")
    def set_opt(**kw): pg.evaluate("(kw)=>{const s=loadSettings();Object.assign(s,kw);saveSettings(s);}", kw)

    # 1) 既定: 初めての文はサーバー、同じ文は2回目から覚えている訳（サーバーを呼ばない）
    check("defaults (v1.17.1): all four OFF", pg.evaluate("(()=>{const s=loadSettings();return [s.ofFb,s.ofMem,s.ofShort,s.ofPriv].join()})()") == "false,false,false,false")
    set_opt(ofFb=True, ofMem=True)    # 以下は、スイッチを入れた状態での動き
    send("Hello")
    check("first sentence goes to the server", len(calls) == 1 and "サーバーの訳" in pg.inner_text("#tab-text .rc-box"), len(calls))
    pg.wait_for_function("tmCount()>=1")
    send("Hello")
    check("same sentence: memory answer, server not called again", len(calls) == 1 and local_visible() and "サーバーの訳" in pg.inner_text("#local-out"), len(calls))
    check("memory answer says it is a previous translation", "前に訳した" in pg.inner_text("#local-via"), pg.inner_text("#local-via"))
    check("redo button is shown for the memory answer", pg.is_visible("#local-redo"))
    pg.click("#local-redo"); pg.wait_for_timeout(900)
    check("redo sends it to the server (AI)", len(calls) == 2, len(calls))
    # 敬語を指定したら、メモリーは使わない
    pg.evaluate("document.querySelector('#tab-text input[name=formality]').value='formal'")
    send("Hello")
    check("with formality set, the server is used (no memory shortcut)", len(calls) == 3, len(calls))

    # 2) サーバーのエラー → 端末で訳す
    state["mode"] = "busy"
    n = len(calls)
    send("Good morning")
    check("server error page: the sentence is translated on device", local_visible() and "[en-ja] Good morning" in pg.inner_text("#local-out"), pg.inner_text("#local-out") if local_visible() else "hidden")
    check("the red error is hidden", not pg.is_visible("#main-error"))
    check("via line shows the basic label and the fallback note", "端末で翻訳（簡易）" in pg.inner_text("#local-via") and "端末で訳しました" in pg.inner_text("#local-via"), pg.inner_text("#local-via"))
    check("fallback: the server was tried once", len(calls) == n + 1, (len(calls), n))
    set_opt(ofFb=False)
    pg.reload(wait_until="domcontentloaded") if False else None
    send("Good night")
    check("fallback OFF: the server error stays visible", pg.is_visible("#main-error") and not local_visible())
    set_opt(ofFb=True)
    state["mode"] = "ok"

    # 3) 短い文を先に端末で
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof OfflineText!=='undefined'")
    set_opt(ofShort=True)
    n = len(calls)
    send("Good evening")
    check("short-first: translated on device, server not called", len(calls) == n and "[en-ja] Good evening" in pg.inner_text("#local-out"), len(calls) - n)
    pg.click("#local-redo"); pg.wait_for_timeout(900)
    check("short-first: redo with AI calls the server", len(calls) == n + 1, len(calls) - n)
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof OfflineText!=='undefined'")
    n = len(calls)
    send("This is a long sentence. " * 6)
    check("over 100 characters: goes to the server", len(calls) == n + 1, len(calls) - n)
    set_opt(ofShort=False)

    # 4) 送信しないモード
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof OfflineText!=='undefined'")
    set_opt(ofPriv=True)
    n = len(calls)
    send("Private words")
    check("no-send mode: server not called, on-device result", len(calls) == n and "[en-ja] Private words" in pg.inner_text("#local-out"))
    check("no-send mode: redo button hidden, note shown", not pg.is_visible("#local-redo") and "送信しない" in pg.inner_text("#local-via"), pg.inner_text("#local-via"))
    long_txt = "Another long one. " * 12
    send(long_txt)
    check("no-send mode: long text is also kept on device", len(calls) == n and local_visible())
    # モデルがないとき: 送らずに案内
    pg.evaluate("OfflineMT.isDownloaded=async()=>false")
    send("Needs a model")
    check("no-send mode without a model: message, nothing sent", len(calls) == n and "送信しない" in pg.inner_text("#local-msg"), pg.inner_text("#local-msg"))

    # 5) 設定のスイッチ
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof OfflineText!=='undefined'")
    pg.evaluate("switchTab('history'); setHistFilter('offline')"); pg.wait_for_timeout(500)
    check("offline tab shows the four switches", all(pg.is_visible("#" + i) for i in ("set-of-fb", "set-of-mem", "set-of-short", "set-of-priv")))
    check("switch reflects saved no-send mode", pg.is_checked("#set-of-priv"))
    pg.uncheck("#set-of-priv"); pg.check("#set-of-short")
    check("switches save to settings", pg.evaluate("(()=>{const s=loadSettings();return [s.ofPriv,s.ofShort].join()})()") == "false,true")
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
