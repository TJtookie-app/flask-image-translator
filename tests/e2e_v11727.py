"""v1.17.27: 写真の×ボタン・縦の短縮・ライブ表示（実画面）。使い方: python tests/e2e_v11727.py"""
import json, os, re, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from translator import TranslationError
from werkzeug.serving import make_server
from app import app
from limits import limiter
from PIL import Image, ImageDraw, ImageFont

CALLS = []
STATE = {"delay": 0, "blocks": [{"text": "HELLO", "translation": "こんにちは", "box_2d": [300, 200, 500, 700]}], "boom": None}
def fake(parts, system=None):
    CALLS.append(1)
    if STATE["delay"]:
        time.sleep(STATE["delay"])
    return json.dumps({"detected_language": "English", "blocks": STATE["blocks"]})
translator._generate = fake
limiter.reset()
_orig_check = limiter.check
limiter.check = lambda ip: STATE["boom"] or _orig_check(ip)
srv = make_server("127.0.0.1", 5173, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5173"
fails, errs = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or info == "" else "  " + str(info)))
    if not cond: fails.append(name)

tmp = tempfile.mkdtemp()
tall = Image.new("RGB", (600, 1600), "white"); d = ImageDraw.Draw(tall); f = ImageFont.load_default(size=40)
for i in range(8): d.text((40, 100 + i * 180), "LINE %d tall page" % i, fill="black", font=f)
tallpath = os.path.join(tmp, "tall.png"); tall.save(tallpath)
wide = Image.new("RGB", (1000, 500), "white"); ImageDraw.Draw(wide).text((40, 40), "wide page", fill="black", font=f)
widepath = os.path.join(tmp, "wide.png"); wide.save(widepath)

FAKE_CAM = """
(function () {
  const c = document.createElement('canvas'); c.width = 640; c.height = 480; window.__lc = c;
  window.__scene = { name: 'A', dx: 0, dy: 0 };
  function rnd(seed) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
  window.__draw = function () {
    const x = c.getContext('2d'), sc = window.__scene, r = rnd(sc.name === 'A' ? 7 : 99);
    x.setTransform(1, 0, 0, 1, 0, 0); x.fillStyle = sc.name === 'A' ? '#fff' : '#123'; x.fillRect(0, 0, 640, 480);
    x.translate(sc.dx, sc.dy);
    for (let i = 0; i < 40; i++) { x.fillStyle = sc.name === 'A' ? 'rgb(' + (r() * 200 | 0) + ',' + (r() * 200 | 0) + ',' + (r() * 200 | 0) + ')' : 'rgb(' + (80 + r() * 175 | 0) + ',' + (r() * 255 | 0) + ',60)'; x.fillRect(100 + r() * 400, 40 + r() * 400, 20 + r() * 60, 10 + r() * 40); }
    x.fillStyle = sc.name === 'A' ? '#000' : '#fff'; x.font = 'bold 60px sans-serif'; x.fillText('HELLO', 200, 260);
  };
  window.__draw(); setInterval(window.__draw, 150);
  navigator.mediaDevices.getUserMedia = async () => c.captureStream(15);
})();
"""

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", permissions=["camera"])
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(B) else r.abort())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE_CAM)
    pg.goto(B + "/", wait_until="domcontentloaded")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(800)
    STATE["blocks"] = [{"text": "LINE 0", "translation": "1行目", "box_2d": [60, 60, 110, 500]}, {"text": "LINE 3", "translation": "4行目", "box_2d": [330, 60, 380, 500]}]

    def pick_and_translate(path, tab="image"):
        pg.click("#nav-image"); pg.set_input_files("#tab-image input[type=file]", path)
        pg.wait_for_selector('#omt-panel:not(.hidden)', timeout=10000); pg.click('#omt-pv-go')
        pg.wait_for_function("document.querySelector('#tab-image input[type=file]').files.length === 1")
        pg.click("#tab-image button[type=submit]", force=True)
        pg.wait_for_selector("#overlay-box:not(.hidden)"); pg.wait_for_function("document.getElementById('overlay-img').complete && document.getElementById('overlay-img').naturalWidth>0"); pg.wait_for_timeout(500)

    # ================= 縦の短縮・1段のボタン =================
    pick_and_translate(tallpath)
    g = pg.evaluate("""() => { const r = (id) => document.getElementById(id).getBoundingClientRect(); const s = r('overlay-stage'), i = r('overlay-img');
        const tools = [...document.querySelectorAll('#overlay-box .ov-tool')].filter(b => b.offsetParent).map(b => { const q = b.getBoundingClientRect(); return [q.top, q.left, q.right, b.scrollWidth > b.clientWidth + 1]; });
        const bl = [...document.querySelectorAll('#overlay-layer .ov-pick')].map(e => { const q = e.getBoundingClientRect(); return [q.top, q.bottom, q.left, q.right]; });
        return { sh: s.height, sw: s.width, ih: i.height, iw: i.width, sl: s.left, il: i.left, tools, bl, vh: innerHeight, vw: innerWidth }; }""")
    check(f"tall photo is shown at most half the screen high ({g['ih']:.0f} <= {g['vh'] / 2:.0f})", g["ih"] <= g["vh"] * 0.5 + 1)
    check("the frame hugs the photo (overlay stays aligned)", abs(g["sw"] - g["iw"] - 2) <= 3 and abs(g["sh"] - g["ih"] - 2) <= 3, (g["sw"], g["iw"], g["sh"], g["ih"]))
    check("the photo is centred", abs((g["sl"] + g["sw"] / 2) - g["vw"] / 2) <= 6, (g["sl"], g["sw"]))
    check("all tool buttons are in one row and fit", len(g["tools"]) >= 4 and max(t[0] for t in g["tools"]) - min(t[0] for t in g["tools"]) <= 2 and all(t[1] >= 0 and t[2] <= g["vw"] and not t[3] for t in g["tools"]), g["tools"])
    ib = pg.evaluate("(() => { const q = document.getElementById('overlay-img').getBoundingClientRect(); return [q.top, q.bottom, q.left, q.right]; })()")
    check("selection frames sit on the photo", all(b[0] >= ib[0] - 2 and b[1] <= ib[1] + 2 and b[2] >= ib[2] - 2 and b[3] <= ib[3] + 2 for b in g["bl"]) and len(g["bl"]) == 2, (g["bl"], ib))
    pg.click("#overlay-toggle"); pg.wait_for_timeout(300)
    pg.screenshot(path="/tmp/ov_tall.png")
    ov = pg.evaluate("""() => [...document.querySelectorAll('#overlay-layer .ov-block')].map(e => e.scrollHeight <= e.clientHeight + 1)""")
    check("replaced text still fits on the shorter photo", len(ov) == 2 and all(ov), ov)
    # ================= × =================
    cl = pg.evaluate("(() => { const b = document.getElementById('overlay-close').getBoundingClientRect(), s = document.getElementById('overlay-stage').getBoundingClientRect(); return [b.right - s.right, b.top - s.top, b.width, b.height]; })()")
    check(f"× is at the top right of the photo and tappable {cl}", cl[0] <= 0 and cl[0] >= -16 and 0 <= cl[1] <= 16 and cl[2] >= 36 and cl[3] >= 36)
    hist_before = pg.evaluate("Object.keys(localStorage).map(k => [k, (localStorage.getItem(k) || '').length])")
    pg.click("#overlay-close"); pg.wait_for_timeout(300)
    st = pg.evaluate("""() => ({ box: document.getElementById('overlay-box').classList.contains('hidden'), card: !!document.getElementById('resultText-image'),
        file: document.querySelector('#tab-image input[type=file]').files.length, name: document.getElementById('img-file-name').textContent, kept: sessionStorage.getItem('tl_last_img') })""")
    check(f"× closes the photo, the result card and clears the file {st}", st["box"] and not st["card"] and st["file"] == 0 and st["name"] == "" and not st["kept"])
    hist_after = pg.evaluate("Object.keys(localStorage).map(k => [k, (localStorage.getItem(k) || '').length])")
    check("history (stored on the phone) is not erased", dict(hist_after).get("tl_history_v1", 1) >= dict(hist_before).get("tl_history_v1", 0) or len(hist_after) >= len(hist_before))
    # 新しい写真を選んだら、前のものは自動で消える
    pick_and_translate(widepath)
    pg.click("#nav-image"); pg.set_input_files("#tab-image input[type=file]", tallpath)
    pg.wait_for_timeout(300)
    st2 = pg.evaluate("({ box: document.getElementById('overlay-box').classList.contains('hidden'), card: !!document.getElementById('resultText-image') })")
    check(f"choosing a new photo clears the previous photo and result {st2}", st2["box"] and not st2["card"])
    pg.wait_for_selector('#omt-panel:not(.hidden)', timeout=10000); pg.click('#omt-pv-cancel') if pg.query_selector('#omt-pv-cancel') else None
    # ---- カメラタブ: 撮った写真→翻訳→× ----
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(500)
    pg.evaluate("switchTab('camera')"); pg.wait_for_timeout(300)
    dataurl = pg.evaluate("""() => { const c = document.createElement('canvas'); c.width = 400; c.height = 300; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 400, 300); x.fillStyle = '#000'; x.font = '30px sans-serif'; x.fillText('LINE 0', 40, 60); return c.toDataURL('image/jpeg', 0.9); }""")
    pg.evaluate("(u) => { document.getElementById('camera_data').value = u; document.getElementById('camera-submit-btn').disabled = false; storeLastImage(u, 'camera'); }", dataurl)
    pg.click("#camera-submit-btn")
    pg.wait_for_selector("#ovc-box:not(.hidden)"); pg.wait_for_timeout(600)
    check("camera result shows the photo and the × button", pg.is_visible("#ovc-close") and pg.is_visible("#ovc-img"))
    pg.click("#ovc-close"); pg.wait_for_timeout(300)
    cs = pg.evaluate("""() => ({ box: document.getElementById('ovc-box').classList.contains('hidden'), card: !!document.getElementById('resultText-camera'), data: document.getElementById('camera_data').value,
        pv: document.getElementById('camera-preview').classList.contains('hidden'), ph: !document.getElementById('camera-placeholder').classList.contains('hidden'), dis: document.getElementById('camera-submit-btn').disabled,
        lbl: document.querySelector('#camera-open-btn .btn-label').textContent.trim() })""")
    check(f"camera ×: back to the start state {cs}", cs["box"] and not cs["card"] and cs["data"] == "" and cs["pv"] and cs["ph"] and cs["dis"] and cs["lbl"] == "カメラで撮る")

    # ================= ライブ表示 =================
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(500)
    pg.evaluate("switchTab('camera')"); pg.wait_for_timeout(300)
    STATE["blocks"] = [{"text": "HELLO", "translation": "こんにちは", "box_2d": [380, 400, 560, 600], "angle": 0, "font": "sans", "bold": True, "align": "center"}]
    pg.evaluate("Object.assign(Live.cfg, { minGap: 700, tick: 150, limitMs: 60000 })")
    pg.click("#camera-open-btn"); pg.wait_for_selector("#cam-full:not(.hidden)"); pg.wait_for_function("document.getElementById('camera-video').videoWidth > 0", timeout=8000)
    check("the LIVE button is on the camera screen", pg.is_visible("#cam-live"))
    n0 = len(CALLS)
    pg.click("#cam-live"); pg.wait_for_timeout(200)
    check("LIVE on: button pressed, guide hidden, hint shown", pg.get_attribute("#cam-live", "aria-pressed") == "true" and not pg.is_visible("#cam-hint") and pg.is_visible("#cam-live-status"))
    pg.wait_for_function("document.querySelectorAll('#cam-live-layer .ov-block').length === 1", timeout=9000)
    check("a still scene is sent once and the translation is laid over the video", len(CALLS) == n0 + 1)
    lv = pg.evaluate("""() => { const e = document.querySelector('#cam-live-layer .ov-block'), r = e.getBoundingClientRect(); return { t: e.textContent, styled: e.classList.contains('ov-styled'), fit: e.scrollHeight <= e.clientHeight + 1 && e.scrollWidth <= e.clientWidth + 1,
        inside: r.left >= -2 && r.right <= innerWidth + 2 && r.top >= -2 && r.bottom <= innerHeight + 2, ptr: getComputedStyle(e).pointerEvents }; }""")
    check(f"the live text is styled, fits and stays on screen {lv}", lv["t"] == "こんにちは" and lv["styled"] and lv["fit"] and lv["inside"] and lv["ptr"] == "none")
    pg.wait_for_timeout(600)
    pg.screenshot(path="/tmp/ov_live.png")
    stt = pg.inner_text("#cam-live-status")
    check(f"status shows the time and the remaining count: {stt}", "今日の残り" in stt and "ライブ中" in stt)
    pg.wait_for_timeout(2500)
    check("the same still scene is NOT sent again", len(CALLS) == n0 + 1, len(CALLS) - n0)
    # カメラが少し動いた → 訳文が追う
    pg.evaluate("window.__scene.dx = 16"); pg.wait_for_timeout(900)
    tf = pg.evaluate("document.querySelector('#cam-live-layer .live-inner').style.transform")
    m = re.search(r"translate\((-?[\d.]+)px, (-?[\d.]+)px\)", tf or "")
    check(f"a small camera move shifts the text with it ({tf})", bool(m) and 10 <= float(m.group(1)) <= 50 and abs(float(m.group(2))) <= 4 and len(CALLS) == n0 + 1)
    # 場面が変わった → 隠れて、止まったら新しく訳す
    STATE["blocks"] = [{"text": "WORLD", "translation": "新しい訳", "box_2d": [380, 400, 560, 600], "angle": 0, "font": "serif", "bold": False, "align": "center"}]
    STATE["delay"] = 1.6
    pg.evaluate("window.__scene.name = 'B'; window.__scene.dx = 0"); pg.wait_for_timeout(800)
    hid = pg.evaluate("(() => { const i = document.querySelector('#cam-live-layer .live-inner'); return !i || i.style.visibility === 'hidden'; })()")
    check("a different scene hides the old translation", hid)
    check("while the new scene is being translated the old text stays hidden and the status says so", "訳しています" in pg.inner_text("#cam-live-status"))
    pg.wait_for_function("(document.querySelector('#cam-live-layer .ov-block') || {}).textContent === '新しい訳'", timeout=9000); STATE["delay"] = 0
    check("and the new scene is translated (one more call)", len(CALLS) == n0 + 2, len(CALLS) - n0)
    ff = pg.evaluate("getComputedStyle(document.querySelector('#cam-live-layer .ov-block')).fontFamily")
    check(f"the live text follows the AI font guess (serif) {ff}", "Times" in ff)
    # 同じ原文は前の訳のまま
    STATE["blocks"] = [{"text": "HELLO", "translation": "ゆらいだ訳", "box_2d": [380, 400, 560, 600]}]
    pg.evaluate("window.__scene.name = 'A'"); pg.wait_for_timeout(2500)
    pg.wait_for_function("document.querySelector('#cam-live-layer .ov-block') !== null", timeout=9000)
    t = pg.inner_text("#cam-live-layer .ov-block").strip()
    check(f"the same original keeps its earlier wording (no flicker): {t}", t == "こんにちは", t)
    # 戻る矢印で、ライブも止まる
    pg.click(".cam-back"); pg.wait_for_timeout(300)
    check("closing the camera stops live and clears the layer", not pg.evaluate("Live.isOn()") and pg.evaluate("document.getElementById('cam-live-layer').children.length") == 0)
    # ---- 時間切れ→続ける ----
    pg.evaluate("Object.assign(Live.cfg, { limitMs: 1800 })")
    pg.click("#camera-open-btn"); pg.wait_for_function("document.getElementById('camera-video').videoWidth > 0", timeout=8000)
    pg.click("#cam-live"); pg.wait_for_timeout(2600)
    check("time up: live stops, says so, offers 続ける", not pg.evaluate("Live.isOn()") and "止めました" in pg.inner_text("#cam-live-status") and pg.is_visible("#cam-live-more"))
    pg.evaluate("Live.cfg.limitMs = 60000"); pg.click("#cam-live-more"); pg.wait_for_timeout(300)
    check("続ける starts again", pg.evaluate("Live.isOn()") and not pg.is_visible("#cam-live-more"))
    # 画面を離れたら止める
    pg.evaluate("Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange'));"); pg.wait_for_timeout(200)
    check("leaving the page stops live (no AI calls in the background)", not pg.evaluate("Live.isOn()"))
    pg.evaluate("Object.defineProperty(document, 'hidden', { value: false, configurable: true })")
    # 今日の分が尽きた → 止めて知らせる
    STATE["boom"] = "err_daily"
    pg.evaluate("window.__scene.name = 'B'"); pg.wait_for_timeout(300)
    pg.click("#cam-live"); pg.wait_for_timeout(3500)
    check("daily limit: live stops and shows the message", not pg.evaluate("Live.isOn()") and pg.is_visible("#cam-live-status") and len(pg.inner_text("#cam-live-status")) > 3, pg.inner_text("#cam-live-status"))
    STATE["boom"] = None
    check("no page errors", not errs, errs)
    br.close()
print("FAILED: " + ", ".join(fails) if fails else "ALL OK")
sys.exit(1 if fails else 0)
