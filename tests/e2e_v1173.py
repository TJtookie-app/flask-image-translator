"""v1.17.3: はじめの案内。使い方: python tests/e2e_v1173.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5143, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5143"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
NOT_BOT = "Object.defineProperty(navigator,'webdriver',{get:()=>false});"
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def page(ua=None, standalone=False, bot=False):
        ctx = br.new_context(viewport={"width": 360, "height": 740}, service_workers="block", user_agent=ua)
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        if not bot: ctx.add_init_script(NOT_BOT)
        if standalone: ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true});")
        return ctx, pg

    # 1) 初めて: 自動で出る（iPhone）
    ctx, pg = page(IPHONE)
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.wait_for_selector(".wl-overlay", timeout=5000)
    txt = pg.inner_text(".wl-box")
    check("first visit: the guide opens by itself", "はじめに" in txt)
    check("iPhone: the Safari share-button instruction is shown", "共有ボタン" in txt and "ブラウザと別" in txt, txt[:200])
    check("offline preparation, connection indicator and tips are there", all(k in txt for k in ("オフラインの準備", "つながりの表示", "使い方のコツ")))
    g = pg.evaluate("(()=>{const b=document.querySelector('.wl-box').getBoundingClientRect();return {l:b.left,r:b.right,t:b.top,b:b.bottom,vw:innerWidth,vh:innerHeight,sw:document.documentElement.scrollWidth,ok:document.querySelector('.wl-ok').getBoundingClientRect().height}})()")
    check("360x740: fits the screen, big OK button", g["l"] >= 0 and g["r"] <= g["vw"] and g["b"] <= g["vh"] + 1 and g["sw"] <= g["vw"] and g["ok"] >= 44, g)
    check("the OK button has the focus", pg.evaluate("document.activeElement.className") == "wl-ok")
    pg.click(".wl-ok"); pg.wait_for_timeout(200)
    check("closed, and remembered", pg.locator(".wl-overlay").count() == 0 and pg.evaluate("localStorage.getItem('tl_welcome_v1')") == "1")
    pg.reload(wait_until="domcontentloaded"); pg.wait_for_timeout(1500)
    check("second visit: not shown again", pg.locator(".wl-overlay").count() == 0)
    # 設定から、いつでも
    pg.evaluate("switchTab('history'); setHistFilter('settings')"); pg.wait_for_timeout(300)
    pg.click("#welcome-open"); pg.wait_for_selector(".wl-overlay")
    check("settings button reopens the guide", True)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    check("Escape closes it", pg.locator(".wl-overlay").count() == 0)
    # 言語を選んだあとの画面に出る（見たことがあっても）／「次回から表示しない」で出なくなる
    pg.goto(B + "/start", wait_until="domcontentloaded")
    pg.click("button.start-opt:has-text('日本語')"); pg.click("#geo-ok"); pg.wait_for_selector(".wl-overlay", timeout=6000)
    check("after choosing a language on the start screen the guide shows again", "はじめに" in pg.inner_text(".wl-box"))
    check("'don't show again' checkbox exists and starts unchecked", pg.locator("#wl-off").count() == 1 and not pg.is_checked("#wl-off"))
    pg.check("#wl-off"); pg.click(".wl-ok"); pg.wait_for_timeout(200)
    check("checking it stores the preference", pg.evaluate("localStorage.getItem('tl_welcome_off_v1')") == "1")
    pg.goto(B + "/start", wait_until="domcontentloaded")
    pg.click("button.start-opt:has-text('日本語')"); pg.click("#geo-ok"); pg.wait_for_url(B + "/", timeout=6000); pg.wait_for_timeout(1600)
    check("with it checked: not shown after choosing a language", pg.locator(".wl-overlay").count() == 0)
    pg.evaluate("switchTab('history'); setHistFilter('settings')"); pg.wait_for_timeout(300)
    pg.click("#welcome-open"); pg.wait_for_selector(".wl-overlay")
    check("the settings button still opens it, with the box checked", pg.is_checked("#wl-off"))
    pg.uncheck("#wl-off"); pg.click(".wl-ok"); pg.wait_for_timeout(200)
    check("unchecking turns automatic display back on", pg.evaluate("localStorage.getItem('tl_welcome_off_v1')") is None)
    pg.evaluate("switchTab('history'); setHistFilter('settings')"); pg.wait_for_timeout(300)
    # オフラインタブへ
    pg.click("#welcome-open"); pg.wait_for_selector(".wl-overlay"); pg.click(".wl-link"); pg.wait_for_timeout(500)
    check("'Open the Offline tab' closes the guide and shows the Offline tab", pg.locator(".wl-overlay").count() == 0 and pg.is_visible("#offline-section"))
    ctx.close()

    # 2) ホーム画面のアプリ（standalone）: 「ホーム画面に追加」は出さない
    ctx, pg = page(IPHONE, standalone=True)
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_selector(".wl-overlay", timeout=5000)
    txt = pg.inner_text(".wl-box")
    check("Home Screen app: the install step is left out", "ホーム画面に追加" not in txt and "オフラインの準備" in txt, txt[:120])
    ctx.close()

    # 3) iPhone 以外
    ctx, pg = page()
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_selector(".wl-overlay", timeout=5000)
    check("other browsers: the generic install sentence", "メニューから" in pg.inner_text(".wl-box") and "共有ボタン" not in pg.inner_text(".wl-box"))
    ctx.close()

    # 4) 自動テスト用ブラウザでは、自動では出ない
    ctx, pg = page(bot=True)
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(1800)
    check("test browser (navigator.webdriver): no automatic guide", pg.locator(".wl-overlay").count() == 0)
    ctx.close()
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
