"""v1.17.28: 結果の写真を、横幅いっぱい（高さは画面の半分まで）に出す。使い方: python tests/e2e_v11728.py"""
import json, os, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
from PIL import Image, ImageDraw, ImageFont

translator._generate = lambda parts, system=None: json.dumps({"detected_language": "English", "blocks": [
    {"text": "A", "translation": "あ", "box_2d": [100, 100, 300, 600]}, {"text": "B", "translation": "い", "box_2d": [500, 100, 700, 600]}]})
limiter.reset()
srv = make_server("127.0.0.1", 5174, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5174"
fails, errs = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or info == "" else "  " + str(info)))
    if not cond: fails.append(name)

tmp = tempfile.mkdtemp(); f = ImageFont.load_default(size=30)
def make(name, w, h):
    im = Image.new("RGB", (w, h), "white"); ImageDraw.Draw(im).text((10, 10), name, fill="black", font=f)
    path = os.path.join(tmp, name + ".png"); im.save(path); return path
paths = {"wide": make("wide", 1000, 500), "small": make("small", 220, 110), "tall": make("tall", 500, 1500), "portrait": make("portrait", 600, 900)}

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(B) else r.abort())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(600)

    def run(key):
        pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(300)
        pg.click("#nav-image"); pg.set_input_files("#tab-image input[type=file]", paths[key])
        pg.wait_for_selector('#omt-panel:not(.hidden)', timeout=10000); pg.click('#omt-pv-go')
        pg.wait_for_function("document.querySelector('#tab-image input[type=file]').files.length === 1")
        pg.click("#tab-image button[type=submit]", force=True)
        pg.wait_for_selector("#overlay-box:not(.hidden)"); pg.wait_for_function("document.getElementById('overlay-img').complete && document.getElementById('overlay-img').naturalWidth>0"); pg.wait_for_timeout(600)
        return pg.evaluate("""() => { const i = document.getElementById('overlay-img').getBoundingClientRect(), s = document.getElementById('overlay-stage').getBoundingClientRect(), b = document.getElementById('overlay-box').getBoundingClientRect();
            const bl = [...document.querySelectorAll('#overlay-layer .ov-pick')].map(e => { const q = e.getBoundingClientRect(); return [q.left, q.top, q.right, q.bottom]; });
            return { iw: i.width, ih: i.height, il: i.left, it: i.top, sw: s.width, bw: b.width, vh: innerHeight, vw: innerWidth, bl, sl: s.left }; }""")
    for key in ("wide", "small", "portrait", "tall"):
        g = run(key)
        half = g["vh"] * 0.5
        check(f"{key}: at most half the screen high ({g['ih']:.0f} <= {half:.0f})", g["ih"] <= half + 1)
        if key in ("wide", "small"):
            check(f"{key}: fills the width ({g['iw']:.0f} of {g['bw']:.0f})", g["iw"] >= g["bw"] - 4)
        if key in ("portrait", "tall"):
            check(f"{key}: stopped by the height, kept centred and not stretched ({g['iw']:.0f}x{g['ih']:.0f})", g["ih"] >= half - 4 and g["iw"] < g["bw"] and abs((g["sl"] + g["sw"] / 2) - g["vw"] / 2) <= 6)
        nat = {"wide": 2.0, "small": 2.0, "portrait": 600 / 900, "tall": 500 / 1500}[key]
        check(f"{key}: the picture keeps its shape", abs(g["iw"] / g["ih"] - nat) < 0.04, g["iw"] / g["ih"])
        ok = len(g["bl"]) == 2 and all(b[0] >= g["il"] - 2 and b[2] <= g["il"] + g["iw"] + 2 and b[1] >= g["it"] - 2 and b[3] <= g["it"] + g["ih"] + 2 for b in g["bl"])
        check(f"{key}: the selection frames stay on the picture", ok, g["bl"])
    # 向きを変えたら（横幅が変わったら）合わせ直す
    g1 = pg.evaluate("document.getElementById('overlay-img').getBoundingClientRect().width")
    pg.set_viewport_size({"width": 340, "height": 700}); pg.wait_for_timeout(500)
    g2 = pg.evaluate("(() => { const i = document.getElementById('overlay-img').getBoundingClientRect(), b = document.getElementById('overlay-box').getBoundingClientRect(); return [i.width, b.width, i.height, innerHeight]; })()")
    check(f"resizing the window re-fits the picture {g2}", g2[0] < g1 and g2[2] <= g2[3] * 0.5 + 1)
    check("no page errors", not errs, errs)
    br.close()
print("FAILED: " + ", ".join(fails) if fails else "ALL OK")
sys.exit(1 if fails else 0)
