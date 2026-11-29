"""v1.14.0（写真に訳を重ねる）のブラウザ確認。文字認識（行の位置つき）とモデルは模擬。使い方: python tests/e2e_v1140.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import rates
from werkzeug.serving import make_server
from app import app

rates._http_get = lambda url: {"result": "success", "time_last_update_unix": 1794900000, "base_code": "USD", "rates": {"USD": 1, "JPY": 154.3}}
srv = make_server("127.0.0.1", 5119, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5119"
LIB = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.5.2"
OCR_LIB = "https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/tesseract.min.js"
OCR_DATA = "https://cdn.jsdelivr.net/npm/@tesseract.js-data/"
FAKE_OCR = """
window.__ocr = { blocks: [{ paragraphs: [{ lines: [{ text: '駅 は', bbox: { x0: 40, y0: 40, x1: 400, y1: 120 } }, { text: '12345', bbox: { x0: 40, y0: 160, x1: 300, y1: 220 } }, { text: 'どこ です か', bbox: { x0: 40, y0: 260, x1: 500, y1: 340 } }] }] }], urls: [], size: null, text: '駅 は\\nど こ で す か ？', fail: false };
window.Tesseract = { createWorker: async (lang, oem, opts) => {
  if (window.__ocr.fail) throw new Error('boom');
  const r = await fetch(opts.langPath + '/' + lang + '.traineddata.gz'); await r.arrayBuffer(); window.__ocr.urls.push(r.url);
  opts.logger({ status: 'loading language traineddata', progress: 1 });
  return { setParameters: async (p) => { window.__ocr.params = p; }, recognize: async (c, o, out) => { window.__ocr.size = c.width + 'x' + c.height + ':' + lang; window.__ocr.out = out; return { data: { text: window.__ocr.text, blocks: window.__ocr.blocks } }; }, terminate: async () => {} };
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
    # ---- 0) 重ねる絵（実際の画素で確かめる） ----
    r = pg.evaluate("""() => {
        const c = document.createElement('canvas'); c.width = 600; c.height = 300; const g = c.getContext('2d');
        g.fillStyle = 'rgb(250,240,200)'; g.fillRect(0, 0, 600, 300); g.fillStyle = '#000'; g.fillRect(60, 100, 300, 60);   // 地と、原文のつもりの黒い帯
        const out = PhotoOverlay.render(c, [{ box: { x0: 50, y0: 90, x1: 380, y1: 170 }, out: 'Where is the station?' }]);
        const px = (k, x, y) => Array.from(k.getContext('2d').getImageData(x, y, 1, 1).data);
        const dark = (k) => { const d = k.getContext('2d').getImageData(50, 90, 330, 80).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 100) n++; return n; };
        const gg = c.getContext('2d'); 
        return { same: [out.width, out.height], srcInk: px(c, 200, 130), outCorner: px(out, 52, 92), outFar: px(out, 560, 20), darkOut: dark(out), darkSrc: dark(c),
                 fitLong: PhotoOverlay.fit(gg, 'This is a rather long sentence that cannot fit on one line of a small box', 200, 40).ls.length };
    }""")
    check(f"same size, the source canvas is untouched {r['same']} {r['srcInk']}", r["same"] == [600, 300] and r["srcInk"][0] == 0)
    check(f"the original text is painted over with the ground colour {r['outCorner']}", r["outCorner"][:3] == [250, 240, 200])
    check(f"new (dark) text is drawn on it, much less ink than the black block {r['darkOut']} < {r['darkSrc']}", 50 < r["darkOut"] < r["darkSrc"] / 2)
    check(f"a long translation wraps to more lines {r['fitLong']}", 2 <= r["fitLong"] <= 4)
    r = pg.evaluate("""() => {
        const c = document.createElement('canvas'); c.width = 300; c.height = 120; const g = c.getContext('2d');
        g.fillStyle = 'rgb(240,240,240)'; g.fillRect(0, 0, 300, 120); g.fillStyle = '#000';
        g.fillRect(100, 25, 60, 2); g.fillRect(150, 92, 40, 2);                       // 隣の行の文字の一部が、枠のすぐ外に入っている
        return { ring: PhotoOverlay.ring(c, { x0: 50, y0: 30, x1: 250, y1: 90 }),
                 tidy: ['その 友, アントイ,', 'それ を 実行 し なさ い.ギコヅ と いう 人', '(それ と 同じ).', '価格は 1,000 円 です.'].map((t) => OfflineText.tidy(t, 'Japanese')),
                 zh: OfflineText.tidy('你 好, 世界.', 'Chinese (Simplified)'), en: OfflineText.tidy('Hello, world.', 'English') };
    }""")
    check(f"the ground colour ignores a little ink next to the box (median) {r['ring']}", r["ring"] == [240, 240, 240])
    check(f"Japanese output: no spaces between characters, 、 and 。 {r['tidy']}", r["tidy"] == ["その友、アントイ、", "それを実行しなさい。ギコヅという人", "(それと同じ)。", "価格は 1,000 円です。"])
    check(f"Chinese output is tidied too, English is left alone {r['zh']} {r['en']}", r["zh"] == "你好，世界。" and r["en"] == "Hello, world.")
    # ---- 1) 日本語パック → 写真 → 読み取り → 重ねるボタン ----
    pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(300)
    pg.locator('.ocr-row[data-ocr-pack="ja"] .ocr-get').click()
    pg.wait_for_function("document.querySelector('.ocr-row[data-ocr-pack=\"ja\"] .ocr-del:not(.hidden)')", timeout=10000)
    pg.locator('.omt-row[data-pair="ja-en"] .omt-get').click()
    pg.wait_for_function("document.querySelector('.omt-row[data-pair=\"ja-en\"] .omt-del:not(.hidden)')", timeout=10000)
    pg.select_option("#omt-tab-from", "Japanese"); pg.select_option("#omt-tab-to", "English")
    check("no overlay button before reading", not pg.is_visible("#omt-ov-box"))
    def photo():
        pg.evaluate("""() => new Promise((ok) => { const c = document.createElement('canvas'); c.width = 900; c.height = 600; c.getContext('2d').fillRect(0, 0, 50, 50);
            c.toBlob((b) => { const dt = new DataTransfer(); dt.items.add(new File([b], 'a.png', { type: 'image/png' })); const i = document.getElementById('omt-photo'); i.files = dt.files; i.dispatchEvent(new Event('change')); ok(); }); })""")
        pg.wait_for_selector("#omt-panel:not(.hidden)", timeout=5000)
    photo(); pg.click("#omt-pv-all"); pg.click("#omt-pv-go")
    pg.wait_for_selector("#omt-ov-box:not(.hidden)", timeout=10000)
    check("the recognizer is asked for line positions (blocks)", pg.evaluate("window.__ocr.out") == {"text": True, "blocks": True})
    check("after reading, the overlay button appears; the canvas is not shown yet", pg.is_visible("#omt-ov-btn") and not pg.is_visible("#omt-ov"))
    size = pg.evaluate("window.__ocr.size").split(":")[0]
    pg.evaluate("const o = OfflineText.translate; window.__tr = []; OfflineText.translate = (t, to, f) => { window.__tr.push([String(t), String(to), String(f)]); return o.call(OfflineText, t, to, f); }; true")
    pg.click("#omt-ov-btn")
    pg.wait_for_selector("#omt-ov:not(.hidden)", timeout=15000)
    tr = pg.evaluate("window.__tr")
    check(f"each text line is translated by itself; the number-only line is not {tr}", [t[0] for t in tr] == ["駅は", "どこですか"] and all(t[1] == "English" and t[2] == "Japanese" for t in tr))
    dims = pg.evaluate("[document.getElementById('omt-ov').width, document.getElementById('omt-ov').height]")
    check(f"the overlay has the read picture's size {dims} vs {size}", "x".join(str(d) for d in dims) == size)
    check("save / close are shown, with the note", pg.is_visible("#omt-ov-save") and pg.is_visible("#omt-ov-close") and "目安" in pg.inner_text("#omt-ov-msg"))
    ink = pg.evaluate("""() => { const c = document.getElementById('omt-ov'), d = c.getContext('2d').getImageData(40, 40, 360, 80).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 0 && d[i] < 100) n++; return n; }""")
    check(f"translated text is drawn in the first line's box {ink}", ink > 30)
    with pg.expect_download(timeout=5000) as dl:
        pg.click("#omt-ov-save")
    check(f"save gives a png {dl.value.suggested_filename}", dl.value.suggested_filename == "tookie-translated.png")
    pg.click("#omt-ov-close")
    check("close hides the overlay and the button", not pg.is_visible("#omt-ov-box"))
    # ---- 2) 新しい写真を選ぶと、前の重ねは消える。縦書きは出さない。文字が読めなかったときは出ない ----
    photo(); pg.click("#omt-pv-all"); pg.click("#omt-pv-go"); pg.wait_for_selector("#omt-ov-box:not(.hidden)", timeout=10000)
    pg.click("#omt-ov-btn"); pg.wait_for_selector("#omt-ov:not(.hidden)", timeout=15000)
    photo()
    check("choosing another photo clears the earlier overlay", not pg.is_visible("#omt-ov-box") and not pg.is_visible("#omt-ov"))
    pg.click("#omt-pv-vert"); pg.click("#omt-pv-go"); pg.wait_for_function("window.__ocr.size && window.__ocr.size.endsWith('jpn_vert')", timeout=10000); pg.wait_for_timeout(500)
    check("vertical text: no overlay offered", not pg.is_visible("#omt-ov-box"))
    pg.evaluate("window.__ocr.blocks = undefined"); photo(); pg.click("#omt-pv-all"); pg.click("#omt-pv-go"); pg.wait_for_timeout(800)
    check("no line positions (older engine / nothing found): no overlay offered, the text is still translated", not pg.is_visible("#omt-ov-box") and "<ja-en:" in pg.inner_text("#omt-tab-out"))
    check("not on the main screen", "offline_overlay" not in ctx.request.get(B + "/").text())
    check("no page errors", not errs)
    if errs: print(errs)
    br.close()
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
