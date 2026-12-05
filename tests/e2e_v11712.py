"""v1.17.12: 「…」メニューは上に開く、ライトの配色（実画面）。使い方: python tests/e2e_v11712.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
translator._generate = lambda parts, system=None: '{"detected_language":"English","source_text":"hello","translation":"こんにちは","pronunciation":"konnichiwa"}'
limiter.reset()
srv = make_server("127.0.0.1", 5149, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5149"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    for scheme in ("dark", "light"):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        if scheme == "light": pg.add_init_script("if(!localStorage.getItem('tl_settings_v1'))localStorage.setItem('tl_settings_v1', '{\"theme\":\"light\"}')")
        pg.goto(B + "/", wait_until="domcontentloaded")
        pg.fill("textarea[name=direct_text]", "hello")
        pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result) .rc-more", timeout=10000)
        pg.wait_for_timeout(400)
        pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        pg.wait_for_timeout(200)
        pg.click("#tab-text .rc-box:not(#local-result) .rc-more"); pg.wait_for_timeout(300)
        r = pg.evaluate("""(()=>{const b=document.querySelector('#tab-text .rc-box:not(#local-result) .rc-more').getBoundingClientRect();
            const m=document.querySelector('#tab-text .rc-box:not(#local-result) .rc-menu');const r=m.getBoundingClientRect();
            return {down:m.classList.contains('rc-down'),mt:r.top,mb:r.bottom,bt:b.top,bb:b.bottom,vh:innerHeight}})()""")
        check(f"{scheme}: menu opens upward (above the button), not down {r}", (not r["down"]) and r["mb"] <= r["bt"] + 1, r)
        check(f"{scheme}: whole menu is on screen", r["mt"] >= 0 and r["mb"] <= r["vh"], r)
        pg.screenshot(path=f"/tmp/v11712_{scheme}.png")
        if scheme == "light":
            grad = pg.evaluate("getComputedStyle(document.querySelector('#tab-text button[type=submit]')).backgroundImage")
            check("light: green gradient button", "linear-gradient" in grad and "31, 90, 122" in grad and "46, 131, 104" in grad, grad)
            pan = pg.evaluate("getComputedStyle(document.querySelector('.max-w-xl.bg-slate-900')).backgroundColor")
            check(f"light: panel is more see-through ({pan})", "0.62" in pan, pan)
        ctx.close()
    ctx = br.new_context(viewport={"width": 390, "height": 420}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.fill("textarea[name=direct_text]", "hello")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result) .rc-more", timeout=10000)
    pg.click("#tab-text .rc-box:not(#local-result) .rc-more"); pg.wait_for_timeout(300)
    check("tiny screen: menu still opens (falls back to down, no errors)", pg.evaluate("!document.querySelector('#tab-text .rc-box:not(#local-result) .rc-menu').classList.contains('hidden')"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
