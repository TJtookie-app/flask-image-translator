"""v1.17.11: 結果カードの左の線なし・ガラス風・グラデーション背景とボタン（実画面）。使い方: python tests/e2e_v11711.py"""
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
srv = make_server("127.0.0.1", 5148, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5148"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
def px(png, x, y):
    from PIL import Image
    import io
    return Image.open(io.BytesIO(png)).convert("RGB").getpixel((x, y))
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
        pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", timeout=10000)
        pg.wait_for_timeout(400)
        before = pg.evaluate("(()=>{const e=document.querySelector('#tab-text .rc-box:not(#local-result)');const s=getComputedStyle(e,'::before');return {content:s.content,w:s.width}})()")
        check(f"{scheme}: result card has no ::before bar", before["content"] in ("none", "normal"), before)
        bg = pg.evaluate("getComputedStyle(document.querySelector('#tab-text .rc-box:not(#local-result)')).backgroundColor")
        check(f"{scheme}: result card is translucent glass ({bg})", bg.startswith("rgba(") and ("0.46" in bg or "0.34" in bg), bg)
        pan = pg.evaluate("getComputedStyle(document.querySelector('.max-w-xl.bg-slate-900')).backgroundColor")
        check(f"{scheme}: main panel is translucent ({pan})", pan.startswith("rgba(") and (("0.58" in pan) if scheme == "dark" else ("0.62" in pan)), pan)
        pb = pg.evaluate("(()=>{const s=getComputedStyle(document.body,'::before');return {pos:s.position,img:s.backgroundImage}})()")
        check(f"{scheme}: gradient background layer is fixed and drawn", pb["pos"] == "fixed" and "radial-gradient" in pb["img"], pb)
        shot = pg.screenshot()
        tl, br_, mid = px(shot, 6, 6), px(shot, 383, 837), px(shot, 195, 8)
        if scheme == "dark":
            check(f"dark: top-left corner is purple-ish, not the flat navy {tl}", tl[2] > tl[1] + 25 and tl[0] > 15, tl)
            check(f"dark: bottom-right still has a faint purple tint {br_}", br_[2] > br_[1] + 10 and br_[2] < 60, br_)   # v1.17.17: 暗くした
        else:
            check(f"light: page stays light (teal glow allowed in v1.17.12) {tl}", min(tl) > 190 and tl[0] > 190, tl)
        grad = pg.evaluate("getComputedStyle(document.querySelector('#tab-text button[type=submit]')).backgroundImage")
        check(f"{scheme}: translate button gradient (v1.17.12: light is a green gradient)", ("linear-gradient" in grad and "90, 85, 224" in grad and "123, 63, 224" in grad) if scheme == "dark" else ("linear-gradient" in grad and "45, 106, 114" in grad), grad)
        pg.screenshot(path=f"/tmp/v11711_{scheme}.png")
        ctx.close()
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
