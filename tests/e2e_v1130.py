"""v1.13.0（写真の読み取りの選択画面・補正・縦書き、ポルトガル語・ベトナム語）のブラウザ確認。文字認識とモデルは模擬。翻訳エンジンとモデルは模擬
（出力に、入力と、使ったモデルの名前が入るので、手順と、中国語の文字の指定が正しいかを確かめられる）。使い方: python tests/e2e_v1130.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import rates
from werkzeug.serving import make_server
from app import app

rates._http_get = lambda url: {"result": "success", "time_last_update_unix": 1794900000, "base_code": "USD", "rates": {"USD": 1, "JPY": 154.3}}
srv = make_server("127.0.0.1", 5114, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5114"
LIB = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.5.2"
OCR_LIB = "https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/tesseract.min.js"
OCR_DATA = "https://cdn.jsdelivr.net/npm/@tesseract.js-data/"
FAKE_OCR = """
window.__ocr = { urls: [], size: null, text: '駅 は\\nど こ で す か ？', fail: false };
window.Tesseract = { createWorker: async (lang, oem, opts) => {
  if (window.__ocr.fail) throw new Error('boom');
  const r = await fetch(opts.langPath + '/' + lang + '.traineddata.gz'); await r.arrayBuffer(); window.__ocr.urls.push(r.url);
  opts.logger({ status: 'loading language traineddata', progress: 1 });
  return { setParameters: async (p) => { window.__ocr.params = p; }, recognize: async (c) => { window.__ocr.size = c.width + 'x' + c.height + ':' + lang; return { data: { text: window.__ocr.text } }; }, terminate: async () => {} };
} };
"""
CORS = {"Access-Control-Allow-Origin": "*"}
FAKE = """
export const env = { allowLocalModels: true, useBrowserCache: false, allowRemoteModels: true, backends: { onnx: { wasm: {} } } };
export async function pipeline(task, model, opts) {
  const c = await caches.open('transformers-cache');
  for (const f of ['onnx/encoder_model_quantized.onnx', 'onnx/decoder_model_merged_quantized.onnx', 'tokenizer.json']) {
    opts.progress_callback({ status: 'progress', file: f, loaded: 100, total: 100 });
    await c.put('https://huggingface.co/' + model + '/resolve/main/' + f, new Response('x'));
  }
  const tag = model.split('/')[1].replace('opus-mt-', '');
  const p = async (text) => [{ translation_text: '<' + tag + ':' + text + '>' }];
  p.dispose = async () => { self.__disposed = (self.__disposed || 0) + 1; };
  return p;
}
"""
fails, errs = [], []
def check(name, cond):
    print(("OK   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

from playwright.sync_api import sync_playwright
def new_ctx(br, width=390, theme=None, target="English"):
    ctx = br.new_context(viewport={"width": width, "height": 900}, service_workers="block")
    def h(r):
        u = r.request.url
        if u.startswith(LIB): r.fulfill(status=200, body=FAKE, headers=CORS, content_type="application/javascript")
        elif u == OCR_LIB: r.fulfill(status=200, body=FAKE_OCR, headers=CORS, content_type="application/javascript")
        elif u.startswith(OCR_DATA): r.fulfill(status=200, body="x", headers=CORS, content_type="application/gzip")
        elif u.startswith(B) or u.startswith("data:") or u.startswith("blob:"): r.continue_()
        else: r.abort()
    ctx.route("**/*", h)
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    p0 = ctx.new_page(); p0.goto(B + "/", wait_until="networkidle")
    p0.evaluate("(t) => fetch('/set-language', {method: 'POST', body: new URLSearchParams({target_lang: t, lang_type: 'target'})}).then(r => r.status)", target); p0.close()
    if theme: ctx.add_init_script("localStorage.setItem('tl_settings_v1', %r)" % ('{"theme":"%s"}' % theme))
    return ctx
def get_model(pg, pair):
    pg.evaluate("if (document.getElementById('nav-history')) switchTab('history'); setHistFilter('settings')"); pg.wait_for_timeout(200)
    if pg.locator(f'.omt-row[data-pair="{pair}"] .omt-del:not(.hidden)').count(): return
    if not pg.locator(f'.omt-row[data-pair="{pair}"]').is_visible():       # v1.11.1: 言語パック。追加した言語の、すべての方向が入る
        pk = pair.replace("en", "").replace("-", ""); pg.select_option("#omt-add-sel", pk); pg.click("#omt-add-btn")
    else: pg.locator(f'.omt-row[data-pair="{pair}"] .omt-get').click()
    pg.wait_for_function(f"document.querySelector('.omt-row[data-pair=\"{pair}\"] .omt-del:not(.hidden)')", timeout=10000)
def bar(pg): return (pg.input_value("#omt-tab-from"), pg.input_value("#omt-tab-to"))
def dis(pg, sel, v): return pg.eval_on_selector(f"{sel} option[value='{v}']", "o => o.disabled")
def run(pg, text, expect):
    pg.fill("#omt-tab-in", text); pg.click("#omt-tab-run")
    pg.wait_for_function("(e) => { const t = document.getElementById('omt-tab-out').textContent; return t.includes(e) && !t.includes('翻訳しています'); }", arg=expect, timeout=10000)
    return pg.inner_text("#omt-tab-out")

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = new_ctx(br)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.goto(B + "/offline", wait_until="load"); pg.wait_for_timeout(500)
    dims = lambda: tuple(int(x) for x in pg.evaluate("window.__ocr.size").split(":")[0].split("x"))
    lang = lambda: pg.evaluate("window.__ocr.size").split(":")[1]
    def photo(w=3600, h=1800):
        pg.evaluate("""([w, h]) => new Promise((ok) => { const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').fillRect(0, 0, 50, 50);
            c.toBlob((b) => { const dt = new DataTransfer(); dt.items.add(new File([b], 'a.png', { type: 'image/png' })); const i = document.getElementById('omt-photo'); i.files = dt.files; i.dispatchEvent(new Event('change')); ok(); }); })""", [w, h])
        pg.wait_for_selector("#omt-panel:not(.hidden)", timeout=5000)
    # ---- 0) 画像の下ごしらえ（実際の画素で確かめる） ----
    r = pg.evaluate("""() => {
        const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
        const px = (c, x, y) => c.getContext('2d').getImageData(x, y, 1, 1).data[0];
        const c = mk(400, 200), g = c.getContext('2d');
        const gr = g.createLinearGradient(0, 0, 400, 0); gr.addColorStop(0, 'rgb(110,110,110)'); gr.addColorStop(1, 'rgb(230,230,230)');
        g.fillStyle = gr; g.fillRect(0, 0, 400, 200); g.fillStyle = '#000';
        [60, 180, 320].forEach((x) => g.fillRect(x, 80, 6, 40));       // 暗い文字（縦の線）
        const fixed = OcrImage.prepare(c, { fix: true }), raw = OcrImage.prepare(c, { fix: false });
        const bgs = [20, 130, 260, 380].map((x) => px(fixed, x, 20)), bgRaw = [20, 380].map((x) => px(raw, x, 20));
        const ink = [60, 180, 320].map((x) => px(fixed, x + 3, 100));
        // 白い文字（暗い地）: 反転して補正
        const d = mk(400, 200), h = d.getContext('2d'); h.fillStyle = 'rgb(30,30,30)'; h.fillRect(0, 0, 400, 200); h.fillStyle = '#fff'; [100, 250].forEach((x) => h.fillRect(x, 80, 6, 40));
        const inv = OcrImage.prepare(d, { fix: true, invert: true });
        return { bgs, bgRaw, ink, invBg: px(inv, 20, 20), invInk: [100, 250].map((x) => px(inv, x + 3, 100)),
          rot: [OcrImage.rotate(mk(200, 100), 1, 0), OcrImage.rotate(mk(200, 100), 0, 10), OcrImage.rotate(mk(200, 100), 3, 0)].map((k) => [k.width, k.height]),
          crop: (() => { const k = OcrImage.crop(mk(200, 100), { x: 150, y: 50, w: 100, h: 100 }); return [k.width, k.height]; })() };
    }""")
    check(f"shadow flattening: the background becomes uniformly white {r['bgs']}", min(r["bgs"]) >= 235 and max(r["bgs"]) - min(r["bgs"]) <= 20)
    check(f"without it, the gradient stays {r['bgRaw']}", abs(r["bgRaw"][1] - r["bgRaw"][0]) > 60)
    check(f"dark ink stays dark {r['ink']}", max(r["ink"]) < 80)
    check(f"invert: light text on a dark ground becomes dark on light {r['invBg']} {r['invInk']}", r["invBg"] >= 235 and max(r["invInk"]) < 80)
    check(f"rotate by 90 swaps the size, a tilt grows it, 3 turns = 270 {r['rot']}", r["rot"][0] == [100, 200] and r["rot"][1][0] > 200 and r["rot"][1][1] > 100 and r["rot"][2] == [100, 200])
    check(f"crop clamps to the picture {r['crop']}", r["crop"] == [50, 50])
    # ---- 1) Japanese pack + OCR data, then the panel ----
    pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(300)
    pg.locator('.ocr-row[data-ocr-pack="ja"] .ocr-get').click()
    pg.wait_for_function("document.querySelector('.ocr-row[data-ocr-pack=\"ja\"] .ocr-del:not(.hidden)')", timeout=10000)
    pg.locator('.omt-row[data-pair="ja-en"] .omt-get').click()
    pg.wait_for_function("document.querySelector('.omt-row[data-pair=\"ja-en\"] .omt-del:not(.hidden)')", timeout=10000)
    pg.select_option("#omt-tab-from", "Japanese"); pg.select_option("#omt-tab-to", "English")
    photo()
    check("choosing a photo opens the panel (nothing is read yet)", pg.evaluate("window.__ocr.size") is None and pg.is_visible("#omt-pv"))
    check("the vertical-text option is offered for Japanese", pg.is_visible("#omt-pv-vertrow"))
    # ---- 2) 範囲を指でドラッグ → その範囲だけ読む ----
    b = pg.locator("#omt-pv").bounding_box()
    pg.mouse.move(b["x"] + b["width"] * 0.1, b["y"] + b["height"] * 0.1); pg.mouse.down()
    pg.mouse.move(b["x"] + b["width"] * 0.4, b["y"] + b["height"] * 0.4, steps=4); pg.mouse.move(b["x"] + b["width"] * 0.6, b["y"] + b["height"] * 0.7, steps=4); pg.mouse.up()
    pg.click("#omt-pv-go"); pg.wait_for_function("window.__ocr.size", timeout=10000)
    w_, h_ = dims()
    check(f"only the dragged area is read (about 50% x 60% of 1800x900) {w_}x{h_} {lang()}", abs(w_ - 900) <= 12 and abs(h_ - 540) <= 12 and lang() == "jpn")
    check("the panel closes", not pg.is_visible("#omt-panel"))
    # ---- 3) 回す・傾き・補正の設定が伝わる ----
    pg.evaluate("window.__ocr.size = null"); photo()
    pg.click("#omt-pv-r"); pg.click("#omt-pv-go"); pg.wait_for_function("window.__ocr.size", timeout=10000)
    check(f"rotated right: the read picture is tall {dims()}", dims() == (900, 1800))
    pg.evaluate("window.__ocr.size = null"); photo()
    pg.evaluate("const t = document.getElementById('omt-pv-tilt'); t.value = 10; t.dispatchEvent(new Event('input'))")
    check("the tilt shows its value", pg.inner_text("#omt-pv-deg") == "10°")
    pg.select_option("#omt-pv-psm", "11"); pg.click("#omt-pv-inv"); pg.click("#omt-pv-go"); pg.wait_for_function("window.__ocr.size", timeout=10000)
    check(f"tilted picture is larger than the original and the layout is passed on {dims()} {pg.evaluate('window.__ocr.params')}", dims()[0] > 1800 and dims()[1] > 900 and pg.evaluate("window.__ocr.params") == {"tessedit_pageseg_mode": "11"})
    # ---- 4) やめる ----
    pg.evaluate("window.__ocr.size = null"); photo(); pg.click("#omt-pv-cancel")
    check("cancel reads nothing and closes the panel", pg.evaluate("window.__ocr.size") is None and not pg.is_visible("#omt-panel"))
    # ---- 5) 縦書き: 別のデータを、使うときに入れる ----
    photo(600, 400); pg.check("#omt-pv-vert"); pg.click("#omt-pv-go"); pg.wait_for_function("window.__ocr.size", timeout=10000)
    urls = pg.evaluate("window.__ocr.urls")
    check(f"vertical: jpn_vert is downloaded on demand and used with layout 5 {lang()} {pg.evaluate('window.__ocr.params')}", lang() == "jpn_vert" and any("/jpn_vert/4.0.0_best_int/jpn_vert.traineddata.gz" in u for u in urls) and pg.evaluate("window.__ocr.params") == {"tessedit_pageseg_mode": "5"})
    check("and is remembered", pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('tl_ocr_v1'))).includes('jpn_vert')"))
    pg.select_option("#omt-tab-from", "English")
    pg.evaluate("window.__ocr.fail = false")
    # ---- 6) 縦書きの取得に失敗 → 案内（読み取りには進まない） ----
    pg.evaluate("JSON.parse(localStorage.getItem('tl_ocr_v1')); const f = JSON.parse(localStorage.getItem('tl_ocr_v1')); delete f.jpn_vert; f.eng = 1; localStorage.setItem('tl_ocr_v1', JSON.stringify(f)); window.__ocr.fail = true; window.__ocr.size = null")
    pg.select_option("#omt-tab-from", "Japanese"); photo(300, 200); pg.check("#omt-pv-vert"); pg.click("#omt-pv-go")
    pg.wait_for_function("document.getElementById('omt-photo-msg').textContent.includes('縦書き')", timeout=10000)
    check("failed vertical download: a message with diagnostics, nothing read", pg.evaluate("window.__ocr.size") is None and pg.is_visible("#omt-photo-copy"))
    pg.evaluate("window.__ocr.fail = false")
    # ---- 7) ポルトガル語・ベトナム語: パックを追加 → 書き先の印と、モデルの置き場 ----
    pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(200)
    for pk in ("pt", "vi"):
        pg.select_option("#omt-add-sel", pk); pg.click("#omt-add-btn")
        pg.wait_for_function(f"document.querySelectorAll('.omt-row[data-pair=\"{pk}-en\"] .omt-del:not(.hidden), .omt-row[data-pair=\"en-{pk}\"] .omt-del:not(.hidden)').length === 2 && document.querySelector('.ocr-row[data-ocr-pack=\"{pk}\"] .ocr-del:not(.hidden)')", timeout=20000)
    cached = pg.evaluate("caches.open('transformers-cache').then(c => c.keys()).then(ks => ks.map(k => k.url))")
    check("Portuguese uses the ROMANCE models, Vietnamese→English the onnx-community one", any("Xenova/opus-mt-ROMANCE-en/" in u for u in cached) and any("Xenova/opus-mt-en-ROMANCE/" in u for u in cached) and any("onnx-community/opus-mt-vi-en/" in u for u in cached) and any("Xenova/opus-mt-en-vi/" in u for u in cached))
    pg.select_option("#omt-tab-from", "English"); pg.select_option("#omt-tab-to", "Portuguese")
    out = run(pg, "Thank you", "en-ROMANCE")
    check(f"English→Portuguese carries the >>pt<< token {out!r}", out == "<en-ROMANCE:>>pt<< Thank you>")
    pg.select_option("#omt-tab-from", "Vietnamese"); pg.select_option("#omt-tab-to", "English")
    out = run(pg, "Xin chào", "vi-en")
    check(f"Vietnamese→English {out!r}", out == "<vi-en:Xin chào>")
    pg.select_option("#omt-tab-from", "Portuguese"); pg.select_option("#omt-tab-to", "Japanese")
    check("Latin text typed with Portuguese chosen keeps Portuguese", (pg.fill("#omt-tab-in", "Obrigado") or True) and bar(pg)[0] == "Portuguese")
    check(f"no page errors {errs}", not errs)
    br.close()
print("FAILS:", fails); print("ALL PASS" if not fails else "SOME FAILED"); sys.exit(1 if fails else 0)
