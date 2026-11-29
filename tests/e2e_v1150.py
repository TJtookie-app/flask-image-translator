"""v1.15.0（オンラインの画像タブ・カメラでも、送る前に範囲・向き・傾きを選ぶ）のブラウザ確認。使い方: python tests/e2e_v1150.py"""
import base64, os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright

srv = make_server("127.0.0.1", 5120, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5120"
fails, errs = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

MKIMG = """([w, h]) => new Promise((ok) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d');
    g.fillStyle = '#ddd'; g.fillRect(0, 0, w, h); g.fillStyle = '#000'; g.fillRect(0, 0, 50, 50); c.toBlob((b) => b.arrayBuffer().then((a) => ok(Array.from(new Uint8Array(a)))), 'image/png'); })"""
def png(pg, w=900, h=600):
    return bytes(pg.evaluate(MKIMG, [w, h]))
DIMS = """(f) => createImageBitmap(f).then((b) => [b.width, b.height])"""
def drag(pg, x0, y0, x1, y1):
    b = pg.locator("#omt-pv").bounding_box()
    pg.mouse.move(b["x"] + b["width"] * x0, b["y"] + b["height"] * y0); pg.mouse.down()
    pg.mouse.move(b["x"] + b["width"] * (x0 + x1) / 2, b["y"] + b["height"] * (y0 + y1) / 2, steps=4); pg.mouse.move(b["x"] + b["width"] * x1, b["y"] + b["height"] * y1, steps=4); pg.mouse.up()

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 900}, service_workers="block")
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.goto(B + "/", wait_until="load"); pg.wait_for_timeout(500)
    pg.evaluate("switchTab('image')")
    data = png(pg)
    inp = pg.locator("#tab-image input[type=file]")
    # ---- 1) 画像タブ: 写真を選ぶと範囲の画面が出る ----
    inp.set_input_files({"name": "menu.png", "mimeType": "image/png", "buffer": data})
    pg.wait_for_selector("#omt-panel:not(.hidden)", timeout=5000)
    check("the panel opens inside the image tab", pg.evaluate("document.getElementById('omt-panel').closest('#tab-image') !== null"))
    check("online wording: translate this area", pg.inner_text("#omt-pv-go") == "この範囲を翻訳する" and "翻訳する範囲" in pg.inner_text("#omt-pv-title"))
    check("no vertical-text / layout options online; correction starts OFF", not pg.is_visible("#omt-pv-vertrow") and not pg.is_visible("#omt-pv-psm") and not pg.is_checked("#omt-pv-fix"))
    check("while the panel is open nothing can be sent (no file)", pg.evaluate("document.querySelector('#tab-image input[type=file]').files.length") == 0)
    drag(pg, 0.1, 0.1, 0.6, 0.7); pg.click("#omt-pv-go")
    pg.wait_for_function("document.querySelector('#tab-image input[type=file]').files.length === 1", timeout=5000)
    r = pg.evaluate("(async () => { const f = document.querySelector('#tab-image input[type=file]').files[0]; const d = await createImageBitmap(f); return [f.name, f.type, d.width, d.height]; })()")
    check(f"only the chosen area is sent as image.jpg (about 50% x 60% of 900x600) {r}", r[0] == "image.jpg" and r[1] == "image/jpeg" and abs(r[2] - 450) <= 10 and abs(r[3] - 360) <= 10)
    check("the panel closes and the file name says it was adjusted", not pg.is_visible("#omt-panel") and "調整済み" in pg.inner_text("#img-file-name") and "menu.png" in pg.inner_text("#img-file-name"))
    # ---- 2) 回す ----
    inp.set_input_files({"name": "b.png", "mimeType": "image/png", "buffer": data})
    pg.wait_for_selector("#omt-panel:not(.hidden)"); pg.click("#omt-pv-r"); pg.click("#omt-pv-go")
    pg.wait_for_function("document.querySelector('#tab-image input[type=file]').files.length === 1")
    r = pg.evaluate("(async () => { const d = await createImageBitmap(document.querySelector('#tab-image input[type=file]').files[0]); return [d.width, d.height]; })()")
    check(f"rotated right: 600x900 {r}", abs(r[0] - 600) <= 4 and abs(r[1] - 900) <= 4)
    # ---- 3) やめる: 選んだ写真は外れる ----
    inp.set_input_files({"name": "c.png", "mimeType": "image/png", "buffer": data})
    pg.wait_for_selector("#omt-panel:not(.hidden)"); pg.click("#omt-pv-cancel")
    check("cancel: no file, no name (choose again)", pg.evaluate("document.querySelector('#tab-image input[type=file]').files.length") == 0 and pg.inner_text("#img-file-name") == "" and not pg.is_visible("#omt-panel"))
    # ---- 4) PDF は、そのまま ----
    inp.set_input_files({"name": "a.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n%%EOF"})
    pg.wait_for_timeout(400)
    check("PDF: no panel, the file is kept", not pg.is_visible("#omt-panel") and pg.evaluate("document.querySelector('#tab-image input[type=file]').files[0].name") == "a.pdf" and pg.inner_text("#img-file-name") == "a.pdf")
    # ---- 5) 読めない形式は、そのまま ----
    inp.set_input_files({"name": "x.heic", "mimeType": "image/heic", "buffer": b"not an image"})
    pg.wait_for_timeout(600)
    check("undecodable image: no panel, the original file stays", not pg.is_visible("#omt-panel") and pg.evaluate("document.querySelector('#tab-image input[type=file]').files[0].name") == "x.heic")
    # ---- 6) カメラ: 撮った（選んだ）写真 → 範囲の画面 → カメラのプレビュー ----
    pg.evaluate("switchTab('camera')")
    url = "data:image/png;base64," + base64.b64encode(png(pg, 800, 600)).decode()
    pg.evaluate("(u) => { window.__cam = camTake(u); return 1; }", url)
    pg.wait_for_selector("#omt-panel:not(.hidden)", timeout=5000)
    check("the panel opens inside the camera tab", pg.evaluate("document.getElementById('omt-panel').closest('#tab-camera') !== null"))
    check("nothing is set before choosing", pg.input_value("#camera_data") == "" and pg.is_disabled("#camera-submit-btn"))
    drag(pg, 0.02, 0.02, 0.5, 0.5); pg.click("#omt-pv-go")
    pg.wait_for_function("document.getElementById('camera_data').value.length > 0", timeout=5000)
    r = pg.evaluate("(async () => { const im = new Image(); im.src = document.getElementById('camera_data').value; await im.decode(); return [im.naturalWidth, im.naturalHeight, document.getElementById('camera_data').value.slice(0, 22)]; })()")
    check(f"camera: the chosen quarter is kept as a jpeg {r}", r[2] == "data:image/jpeg;base64" and abs(r[0] - 400) <= 8 and abs(r[1] - 300) <= 8)
    check("camera: preview is shown and translate is enabled", pg.is_visible("#camera-preview") and not pg.is_disabled("#camera-submit-btn"))
    before = pg.input_value("#camera_data")
    pg.evaluate("(u) => { window.__cam = camTake(u); return 1; }", url)
    pg.wait_for_selector("#omt-panel:not(.hidden)"); pg.click("#omt-pv-cancel"); pg.wait_for_timeout(300)
    check("camera cancel: the earlier photo is kept", pg.input_value("#camera_data") == before and not pg.is_visible("#omt-panel"))
    check("no page errors", not errs, errs)
    # ---- 7) オフライン画面は、これまでどおり（縦書き・並びの項目がある） ----
    pg.goto(B + "/offline", wait_until="load"); pg.wait_for_timeout(400)
    check("offline screen still has its own panel text", "この範囲を読み取る" in pg.inner_text("#omt-pv-go") or pg.evaluate("document.getElementById('omt-pv-go').textContent.includes('読み取る')"))
    br.close()
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
