"""v1.17.1 のブラウザ確認: つながり具合の表示、3秒後の自動移動、キャンセル、オンライン復帰、サーバー起動中、端末で訳すボタン。
使い方: python tests/e2e_v1171.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter

state = {"fail": False}
def fake(parts, system=None):
    if state["fail"]: raise translator.TranslationError("err_failed")
    return '{"detected_language":"English","source_text":"x","translation":"サーバーの訳","pronunciation":""}'
translator._generate = fake
limiter.reset()
srv = make_server("127.0.0.1", 5141, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5141"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

STUB = ";OfflineMT.supported=()=>true;OfflineMT.isDownloaded=async()=>true;OfflineMT.translate=async(p,t,x)=>'['+p+'] '+t;"
def route(r):
    url = r.request.url
    if not url.startswith(B): return r.abort()
    if "/js/offline_mt.js" in url:
        resp = r.fetch(); return r.fulfill(response=resp, body=resp.text() + STUB)
    r.continue_()

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 360, "height": 800}, service_workers="block")
    ctx.route("**/*", route)
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    def home():
        pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof NetStatus!=='undefined'")
    def probe(kind): pg.evaluate(f"NetStatus.setProbe(async()=>'{kind}')")
    def pill(): return pg.get_attribute("#net-pill", "data-state")
    home()
    pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
    check("header pill starts green (online) with the Wi-Fi icon", pill() == "online" and pg.locator("#net-pill i.fa-wifi").count() == 1)
    geo = pg.evaluate("(()=>{const r=document.getElementById('net-pill').getBoundingClientRect();const g=document.querySelector('a[href=\"/start\"]').getBoundingClientRect();return {l:r.left,r:r.right,gl:g.left,gr:g.right,vw:innerWidth,sw:document.documentElement.scrollWidth,h:r.height}})()")
    check("360px: pill sits left of the globe button, nothing overflows", geo["r"] <= geo["gl"] and geo["gr"] <= geo["vw"] and geo["sw"] <= geo["vw"] and geo["h"] >= 39.9, geo)
    pg.click("#net-pill"); check("tapping the pill explains the state", "つながっています" in pg.inner_text("#net-toast"))

    # 黄色（サーバー起動中）
    probe("timeout"); pg.evaluate("NetStatus.check()"); pg.wait_for_timeout(300)
    check("one failure does not change the state yet", pill() == "online")
    pg.evaluate("NetStatus.check()"); pg.wait_for_function("document.getElementById('net-pill').dataset.state==='waking'")
    check("timeouts while the device is online → yellow 'server starting'", pg.locator("#net-pill i.fa-hourglass-half").count() == 1)
    probe("ok"); pg.evaluate("NetStatus.check()"); pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
    check("recovers to green without moving anywhere", pg.url.rstrip("/") == B)

    # オフライン: オフライン画面が保存されていないときは、移動せず知らせる
    probe("error"); pg.evaluate("NetStatus.check()"); pg.evaluate("NetStatus.check()")
    pg.wait_for_function("document.getElementById('net-pill').dataset.state==='offline'")
    check("fast network errors → red (offline) with the plane icon", pg.locator("#net-pill i.fa-plane").count() == 1)
    pg.wait_for_timeout(400)
    check("offline screen not saved: says so and does not move", "保存されていません" in pg.inner_text("#net-toast") and pg.url.rstrip("/") == B)

    # キャンセル
    probe("ok"); pg.evaluate("NetStatus.check()"); pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
    pg.evaluate("caches.open('t').then(c=>c.put('/offline', new Response('x')))")
    probe("error"); pg.evaluate("NetStatus._reset()"); pg.evaluate("NetStatus.check()"); pg.evaluate("NetStatus.check()")
    pg.wait_for_function("document.getElementById('net-toast').textContent.includes('秒後')")
    check("countdown message with a cancel button", "オフライン画面へ移動します" in pg.inner_text("#net-toast") and pg.locator(".net-toast-btn").count() == 1)
    pg.click(".net-toast-btn"); pg.wait_for_timeout(4000)
    check("cancel: stays on the main screen", pg.url.rstrip("/") == B and not pg.is_visible("#net-toast"))

    # 3秒後の自動移動 + 入力した文の引き継ぎ + 復帰
    probe("ok"); pg.evaluate("NetStatus.check()"); pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
    pg.fill("#tab-text textarea", "Where is the station?")
    probe("error"); pg.evaluate("NetStatus._reset()"); pg.evaluate("NetStatus.check()"); pg.evaluate("NetStatus.check()")
    pg.wait_for_url(B + "/offline", timeout=8000)
    check("after about 3 seconds: moved to the offline screen", pg.url.endswith("/offline"))
    pg.wait_for_function("typeof NetStatus!=='undefined'")
    check("the typed sentence was carried over", pg.input_value("#omt-tab-in") == "Where is the station?", pg.input_value("#omt-tab-in"))
    # （オフライン画面の丸の初期色が赤なのは test_v1171 で確認。ここでは本物のサーバーに届くので、すぐ緑になる）
    probe("ok"); pg.evaluate("NetStatus.check()")
    pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
    check("back online: message and a button to the online screen", "オンラインに戻りました" in pg.inner_text("#net-toast") and pg.locator(".net-toast-btn").count() == 1)
    check("status line says back online", "オンラインに戻りました" in pg.inner_text("#offline-status"))
    pg.click(".net-toast-btn"); pg.wait_for_url(B + "/", timeout=8000)
    check("the button returns to the online screen", pg.url.rstrip("/") == B)

    # A: サーバーが失敗 → 赤いエラー＋「端末で訳す（簡易）」ボタン（自動では差し替えない）
    state["fail"] = True
    pg.wait_for_function("typeof loadSettings==='function'")
    check("old (v1.16.5) saved switches are ignored after the update", pg.evaluate("(()=>{localStorage.setItem(SKEY, JSON.stringify({ofFb:true,ofMem:true}));return loadSettings().ofFb===false && loadSettings().ofMem===false})()"))
    pg.fill("#tab-text textarea", "Good morning"); pg.click("#tab-text button[type=submit]")
    pg.wait_for_selector("#main-error"); pg.wait_for_timeout(700)
    check("server failed: the red error stays (no automatic swap)", pg.is_visible("#main-error") and not pg.is_visible("#local-result"))
    check("a 'translate on this device' button is offered", pg.locator("#fb-btn").count() == 1 and "端末で訳す" in pg.inner_text("#fb-btn"))
    pg.click("#fb-btn"); pg.wait_for_selector("#local-result:not(.hidden)", timeout=5000)
    check("pressing it translates on the device and labels it basic", "[en-ja] Good morning" in pg.inner_text("#local-out") and "簡易" in pg.inner_text("#local-via"), pg.inner_text("#local-via"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
