"""v1.17.26: 重ね表示を元の文字の色・背景・書体・傾きに合わせる（実画面）。使い方: python tests/e2e_v11726.py"""
import json, os, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
from PIL import Image, ImageDraw, ImageFont

calls = []
def fake(parts, system=None):
    calls.append(system or "")
    return json.dumps({"detected_language": "English", "blocks": [
        {"text": "SALE 50%", "translation": "セール 50%", "box_2d": [137, 100, 312, 566], "angle": 0, "font": "serif", "bold": True, "align": "center"},
        {"text": "OPEN", "translation": "営業中", "box_2d": [490, 100, 690, 400], "angle": 10, "font": "mono", "bold": False, "align": "left"},
        {"text": "plain", "translation": "ふつう", "box_2d": [700, 100, 800, 400]}]})
translator._generate = fake
limiter.reset()
srv = make_server("127.0.0.1", 5171, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5171"
fails, errs = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or info == "" else "  " + str(info)))
    if not cond: fails.append(name)

tmp = tempfile.mkdtemp()
img = Image.new("RGB", (1200, 800), (235, 235, 235)); d = ImageDraw.Draw(img)
f1 = ImageFont.load_default(size=90); f2 = ImageFont.load_default(size=70)
d.rectangle([60, 80, 760, 280], fill=(230, 200, 60)); d.text((140, 130), "SALE 50%", fill=(200, 30, 30), font=f1)
d.rectangle([60, 380, 760, 560], fill=(20, 40, 110)); d.text((140, 420), "OPEN", fill=(255, 255, 255), font=f2)
imgpath = os.path.join(tmp, "sign.png"); img.save(imgpath)
near = lambda s, rgb, tol=30: all(abs(a - b) <= tol for a, b in zip([int(x) for x in s.replace("rgb(", "").replace(")", "").split(",")], rgb))

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(B) else r.abort())
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.click("#nav-image"); pg.set_input_files("#tab-image input[type=file]", imgpath)
    pg.wait_for_selector('#omt-panel:not(.hidden)', timeout=10000); pg.click('#omt-pv-go')
    pg.wait_for_function("document.querySelector('#tab-image input[type=file]').files.length === 1"); pg.click("#tab-image button[type=submit]")
    pg.wait_for_selector("#overlay-box:not(.hidden)"); pg.wait_for_function("document.getElementById('overlay-img').complete && document.getElementById('overlay-img').naturalWidth>0")
    pg.wait_for_function("ovState.image && ovState.image.blocks.every(b => b.style)", timeout=8000)
    sty = pg.evaluate("ovState.image.blocks.map(b => b.style)")
    check(f"yellow sign: background measured {sty[0]['bg']}", near(sty[0]["bg"], (230, 200, 60)))
    check(f"yellow sign: text colour measured red {sty[0]['fg']}", near(sty[0]["fg"], (200, 30, 30), 45))
    check(f"navy sign: background measured {sty[1]['bg']}", near(sty[1]["bg"], (20, 40, 110)))
    check(f"navy sign: text colour measured white {sty[1]['fg']}", near(sty[1]["fg"], (255, 255, 255), 40))
    check("grey area: some readable colours were chosen", all(sty[2].values()))
    n0 = len(calls)
    pg.click("#overlay-toggle"); pg.wait_for_timeout(500)
    els = pg.evaluate("""() => [...document.querySelectorAll('#overlay-layer .ov-block')].map(e => { const c = getComputedStyle(e); const lr = document.getElementById('overlay-layer').getBoundingClientRect(); const r = e.getBoundingClientRect();
        return { styled: e.classList.contains('ov-styled'), bg: c.backgroundColor, fg: c.color, ff: c.fontFamily, fw: c.fontWeight, tf: c.transform, fs: parseFloat(c.fontSize), fit: e.scrollHeight <= e.clientHeight + 1 && e.scrollWidth <= e.clientWidth + 1, jc: c.justifyContent, inside: r.left >= lr.left - 40 && r.right <= lr.right + 40 && r.top >= lr.top - 40 && r.bottom <= lr.bottom + 40, h: e.clientHeight }; })""")
    check("three blocks replaced, all styled", len(els) == 3 and all(e["styled"] for e in els), els)
    check("block 1 uses the measured background and text colours", near(els[0]["bg"], (230, 200, 60)) and near(els[0]["fg"], (200, 30, 30), 45), els[0])
    check("block 1 is serif and bold; block 2 is mono and regular", "Times" in els[0]["ff"] and els[0]["fw"] == "700" and "monospace" in els[1]["ff"].lower() and els[1]["fw"] == "400", (els[0]["ff"], els[1]["ff"]))
    check("block 2 is rotated 10 degrees and left aligned; block 1 is not rotated", els[1]["tf"].startswith("matrix(") and els[0]["tf"] == "none" and els[1]["jc"] == "flex-start", (els[0]["tf"], els[1]["tf"], els[1]["jc"]))
    check("all texts fit their boxes and stay on the picture", all(e["fit"] and e["inside"] for e in els), els)
    check("text size follows the original (not tiny)", els[0]["fs"] >= 14, els[0]["fs"])
    check("the third block (no style from the AI) is plain sans, not rotated", "Times" not in els[2]["ff"] and els[2]["tf"] == "none", els[2])
    # ---- 画像として保存（同じ見た目で書き出す）----
    px = pg.evaluate("""async () => {
        const st = ovState.image; const blob = await renderOverlayBlob(st.blocks, st.imgUrl);
        const im = await loadImageEl(URL.createObjectURL(blob)); const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
        const x = c.getContext('2d'); x.drawImage(im, 0, 0);
        const W = c.width, H = c.height, at = (fx, fy) => [...x.getImageData(Math.round(fx * W), Math.round(fy * H), 1, 1).data].slice(0, 3);
        window.__saved = c.toDataURL('image/png');
        return { yellow: at(0.558, 0.306), navy: at(0.11, 0.55), grey: at(0.5, 0.95), w: W }; }""")
    open("/tmp/saved.png", "wb").write(__import__("base64").b64decode(pg.evaluate("window.__saved").split(",")[1]))
    check(f"saved picture: sign 1 corner is yellow, sign 2 corner is navy {px}", near("rgb(%d,%d,%d)" % tuple(px["yellow"]), (230, 200, 60), 40) and near("rgb(%d,%d,%d)" % tuple(px["navy"]), (20, 40, 110), 40))
    # ---- 拡大表示 ----
    pg.click("#overlay-toggle") if pg.evaluate("document.querySelectorAll('#overlay-layer .ov-block').length") == 0 else None
    pg.click("#overlay-zoom"); pg.wait_for_selector(".ov-zoom"); pg.wait_for_timeout(400)
    z = pg.evaluate("[...document.querySelectorAll('.ov-zoom .ov-block')].map(e => [e.classList.contains('ov-styled'), e.scrollHeight <= e.clientHeight + 1])")
    check(f"zoomed view keeps the styled blocks {z}", len(z) == 3 and all(a and b for a, b in z))
    pg.click(".ov-zoom .ov-block >> nth=0"); pg.wait_for_timeout(200)
    t0 = pg.inner_text(".ov-zoom .ov-block >> nth=0").strip()
    check(f"zoom: tapping a block shows the original text {t0}", t0 == "SALE 50%" and pg.evaluate("document.querySelector('.ov-zoom .ov-block').classList.contains('ov-src')"))
    pg.click(".ov-zoom .ov-zoom-btn >> nth=2"); pg.wait_for_timeout(400)
    z2 = pg.evaluate("[...document.querySelectorAll('.ov-zoom .ov-block')].map(e => e.scrollHeight <= e.clientHeight + 1 && e.scrollWidth <= e.clientWidth + 1)")
    check("zoom in (x1.5): texts still fit", all(z2), z2)
    pg.screenshot(path="/tmp/ov_zoom.png")
    check("selecting / styling never calls the API again", len(calls) == n0 == 1)
    # ---- スタイルなしの古い形（オフライン読み取りなど）は、今までの見た目 ----
    old = pg.evaluate("""() => { const l = document.createElement('div'); l.className = 'ov-layer'; l.style.cssText = 'position:relative;width:300px;height:200px'; document.body.appendChild(l);
        fillLayer(l, [{ text: 'a', translation: 'b', box: [100, 100, 300, 600] }]); const e = l.firstChild; fitBlock(e); const c = getComputedStyle(e);
        const r = { styled: e.classList.contains('ov-styled'), bg: c.backgroundColor, fg: c.color }; l.remove(); return r; }""")
    check(f"blocks without a measured style keep the dark band look {old}", not old["styled"] and old["bg"].startswith("rgba(13, 20, 36") and old["fg"] == "rgb(255, 255, 255)")
    check("no page errors", not errs, errs)
    br.close()
print("FAILED: " + ", ".join(fails) if fails else "ALL OK")
sys.exit(1 if fails else 0)
