"""v1.17.29: 作業中は自動でオフライン画面へ移らない（押したときだけ移る）。使い方: python tests/e2e_v11729.py"""
import os, sys, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter

translator._generate = lambda parts, system=None: '{"detected_language":"English","source_text":"x","translation":"訳","pronunciation":""}'
limiter.reset()
@app.route("/slow-test")
def slow_test():
    time.sleep(9); return "ok"      # 返ってくるまで時間がかかる通信（翻訳を送っている途中の代わり）
srv = make_server("127.0.0.1", 5175, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5175"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

def route(r):
    r.continue_() if r.request.url.startswith(B) else r.abort()

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", route)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    def home():
        pg.goto(B + "/start", wait_until="domcontentloaded")
        pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
        pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_function("typeof NetStatus!=='undefined'")
        pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
        pg.evaluate("caches.open('t').then(c=>c.put('/offline', new Response('x')))")
    def probe(kind): pg.evaluate(f"NetStatus.setProbe(async()=>'{kind}')")
    def pill(): return pg.get_attribute("#net-pill", "data-state")
    def go_offline_state():
        probe("error"); pg.evaluate("NetStatus._reset()"); pg.evaluate("NetStatus.check()"); pg.evaluate("NetStatus.check()")
        pg.wait_for_function("document.getElementById('net-pill').dataset.state==='offline'")
    def manual_ok(label):
        pg.wait_for_function("document.getElementById('net-toast').textContent.includes('自動では移動しません')", timeout=4000)
        pg.wait_for_timeout(4500)     # 3秒より長く待っても動かない
        check(f"{label}: the offline sign shows, but it does NOT move by itself", pg.url.rstrip("/") == B and "オフライン画面へ" in pg.inner_text("#net-toast") and pill() == "offline")

    # ---- カメラが開いている ----
    home()
    pg.evaluate("document.getElementById('cam-full').classList.remove('hidden')")
    go_offline_state(); manual_ok("camera open")
    pg.click(".net-toast-btn"); pg.wait_for_url(B + "/offline", timeout=6000)
    check("pressing the button moves to the offline screen", pg.url == B + "/offline")

    # ---- ライブ表示が動いている ----
    home(); pg.evaluate("Live.isOn = () => true")
    go_offline_state(); manual_ok("live running")

    # ---- 翻訳を送っている途中（通信が続いている）----
    home(); pg.evaluate("() => { window.__slow = fetch('/slow-test').catch(() => 0); }"); pg.wait_for_timeout(300)
    check("a pending request counts as work in progress", pg.evaluate("NetStatus.busy()"))
    go_offline_state(); manual_ok("a request in progress")
    # 通信が終わって、つながりが戻れば、表示はもどる
    probe("ok"); pg.evaluate("NetStatus.check()"); pg.wait_for_function("document.getElementById('net-pill').dataset.state==='online'")
    check("back online: the sign goes away", pg.url.rstrip("/") == B and not pg.is_visible("#net-toast"))

    # ---- 翻訳ボタンを押した（送信中）----
    home()
    pg.evaluate("document.querySelector('#tab-text form').addEventListener('submit', e => e.preventDefault(), true); document.querySelector('#tab-text form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))")
    go_offline_state(); manual_ok("a form was submitted")

    # ---- 作業中でなければ、今までどおり3秒後に自動で移る（直前にもう一度確かめる）----
    home(); go_offline_state()
    pg.wait_for_function("document.getElementById('net-toast').textContent.includes('秒後')")
    check("not busy: the countdown still starts", "オフライン画面へ移動します" in pg.inner_text("#net-toast"))
    probe("ok")      # 移る直前までにつながりが戻った
    pg.wait_for_timeout(4500)
    check("the connection came back before the move: it does not move", pg.url.rstrip("/") == B and pill() == "online")
    home(); go_offline_state(); pg.wait_for_url(B + "/offline", timeout=8000)
    check("not busy and still offline: it moves after 3 seconds", pg.url == B + "/offline")

    # ---- サーバー起動待ち（黄色）は、いつまでもオフラインにならない ----
    home(); probe("timeout"); pg.evaluate("NetStatus._reset()")
    for _ in range(12): pg.evaluate("NetStatus.check()")
    pg.wait_for_timeout(500)
    check("12 timeouts in a row: still yellow 'server starting', no offline move", pill() == "waking" and pg.url.rstrip("/") == B)
    check("the waking message is shown", "サーバーを起こしています" in pg.inner_text("#net-toast"))
    check("no page errors", not errs, errs)
    br.close()
print("FAILED: " + ", ".join(fails) if fails else "ALL OK")
sys.exit(1 if fails else 0)
