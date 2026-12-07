"""v1.17.18: 「…」メニューは上に開く、ライトの配色（実画面）。使い方: python tests/e2e_v11718.py"""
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
srv = make_server("127.0.0.1", 5154, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5154"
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
        pg.click("#tab-text button[type=submit]")
        pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", timeout=10000, state="attached")
        names = pg.evaluate("""(()=>{const b=document.querySelector('#tab-text .rc-box:not(#local-result)');
            return [getComputedStyle(b).animationName, getComputedStyle(b.querySelector('.rc-out')).animationName, getComputedStyle(b.querySelector('.rc-actions')).animationName]})()""")
        check(f"{scheme}: card / text / buttons have their animations {names}", names[0] == "tl-rise" and names[1] == "tl-reveal" and names[2] == "tl-fade", names)
        pg.wait_for_timeout(1300)
        end = pg.evaluate("""(()=>{const b=document.querySelector('#tab-text .rc-box:not(#local-result)');const o=b.querySelector('.rc-out');
            return {op:getComputedStyle(b).opacity, tr:getComputedStyle(b).transform, oo:getComputedStyle(o).opacity, txt:o.innerText, an:getComputedStyle(b).animationName}})()""")
        check(f"{scheme}: finished state is plain (opacity 1, no transform, text shown) {end}", end["op"] == "1" and end["tr"] == "none" and end["oo"] == "1" and "こんにちは" in end["txt"], end)
        pg.click("#tab-text .rc-box:not(#local-result) .rc-more"); pg.wait_for_timeout(250)
        check(f"{scheme}: menu still opens after the animation", pg.is_visible("#tab-text .rc-box:not(#local-result) .rc-menu"))
        pg.keyboard.press("Escape"); pg.mouse.click(5, 5); pg.wait_for_timeout(150)
        # 波紋
        n = pg.evaluate("""(()=>{const b=document.querySelector('#tab-text .rc-box:not(#local-result) .rc-btn');
            b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,clientX:b.getBoundingClientRect().left+10,clientY:b.getBoundingClientRect().top+10}));
            return b.querySelectorAll('.tl-rip').length})()""")
        check(f"{scheme}: ripple appears on a result button ({n})", n == 1, n)
        pg.wait_for_timeout(900)
        n2 = pg.evaluate("document.querySelectorAll('.tl-rip').length")
        check(f"{scheme}: ripple is removed afterwards ({n2})", n2 == 0, n2)
        # ホバー（なめらか）
        sb = "#tab-text button[type=submit]"
        f0 = pg.evaluate("(s)=>getComputedStyle(document.querySelector(s)).filter", sb)
        pg.hover(sb); pg.wait_for_timeout(350)
        f1 = pg.evaluate("(s)=>getComputedStyle(document.querySelector(s)).filter", sb)
        want = "brightness(1.14)" if scheme == "dark" else "brightness(0.88)"
        check(f"{scheme}: hover filter changes smoothly ({f0} -> {f1})", f0 == "none" and want in f1, (f0, f1))
        tr = pg.evaluate("(s)=>getComputedStyle(document.querySelector(s)).transitionProperty", sb)
        check(f"{scheme}: submit has a filter transition ({tr})", "filter" in tr, tr)
        pg.screenshot(path=f"/tmp/v11718_{scheme}.png")
        ctx.close()
    # 動きを減らす設定のとき
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.fill("textarea[name=direct_text]", "hello")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", timeout=10000, state="attached")
    an = pg.evaluate("getComputedStyle(document.querySelector('#tab-text .rc-box:not(#local-result)')).animationName")
    check(f"reduced motion: card animation is off ({an})", an == "none", an)
    n = pg.evaluate("""(()=>{const b=document.querySelector('#tab-text .rc-box:not(#local-result) .rc-btn');
        b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,clientX:5,clientY:5})); return document.querySelectorAll('.tl-rip').length})()""")
    check(f"reduced motion: no ripple ({n})", n == 0, n)
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
