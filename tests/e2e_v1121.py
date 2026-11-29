"""v1.12.1（アラビア語・ヒンディー語の追加、写真の診断コピー）のブラウザ確認。文字認識とモデルは模擬。翻訳エンジンとモデルは模擬
（出力に、入力と、使ったモデルの名前が入るので、手順と、中国語の文字の指定が正しいかを確かめられる）。使い方: python tests/e2e_v1121.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import rates
from werkzeug.serving import make_server
from app import app

rates._http_get = lambda url: {"result": "success", "time_last_update_unix": 1794900000, "base_code": "USD", "rates": {"USD": 1, "JPY": 154.3}}
srv = make_server("127.0.0.1", 5113, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5113"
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
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=B)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.goto(B + "/offline", wait_until="load"); pg.wait_for_timeout(500)
    def photo():
        pg.evaluate("""() => new Promise((ok) => { const c = document.createElement('canvas'); c.width = 300; c.height = 200; c.getContext('2d').fillRect(0, 0, 50, 50);
            c.toBlob((b) => { const dt = new DataTransfer(); dt.items.add(new File([b], 'a.png', { type: 'image/png' })); const i = document.getElementById('omt-photo'); i.files = dt.files; i.dispatchEvent(new Event('change')); ok(); }); })""")
    def photo_go(*a):
        photo(*a); pg.wait_for_selector('#omt-panel:not(.hidden)', timeout=5000); pg.click('#omt-pv-go')
    # ---- 1) アラビア語のパック: 追加→モデルと写真データが入る→英語から訳すと、書き先の印が付く ----
    check("both bars list Arabic and Hindi", all(pg.locator(f"#omt-tab-from option[value='{n}']").count() == 1 for n in ("Arabic", "Hindi")))
    pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(300)
    pg.select_option("#omt-add-sel", "ar"); pg.click("#omt-add-btn")
    pg.wait_for_function("document.querySelectorAll('.omt-row[data-pair=\"ar-en\"] .omt-del:not(.hidden), .omt-row[data-pair=\"en-ar\"] .omt-del:not(.hidden)').length === 2 && document.querySelector('.ocr-row[data-ocr-pack=\"ar\"] .ocr-del:not(.hidden)')", timeout=20000)
    flags = pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('tl_ocr_v1') || '{}')).sort()")
    check(f"Arabic: both directions and the photo data (ara + eng) are in {flags}", flags == ["ara", "eng"])
    pg.select_option("#omt-tab-from", "English"); pg.select_option("#omt-tab-to", "Arabic")
    out = run(pg, "Thank you", "en-ar")
    check(f"English→Arabic uses en-ar {out!r}", out == "<en-ar:Thank you>" or "en-ar" in out)
    # ---- 2) アラビア文字は、アラビア語として扱う ----
    pg.fill("#omt-tab-in", "مرحبا")
    check(f"Arabic script turns From into Arabic {bar(pg)}", bar(pg)[0] == "Arabic")
    # ---- 3) 写真: 成功すると時間が出る。失敗すると診断のボタンが出て、コピーできる ----
    pg.select_option("#omt-tab-from", "Arabic"); pg.select_option("#omt-tab-to", "English")
    pg.evaluate("window.__ocr.text = 'مرحبا'"); photo_go()
    pg.wait_for_function("document.getElementById('omt-photo-msg').textContent.includes('秒')", timeout=10000)
    check("success: shows the time and no diagnostics button", not pg.is_visible("#omt-photo-copy"))
    pg.evaluate("window.__ocr.fail = true"); photo_go()
    pg.wait_for_function("document.getElementById('omt-photo-msg').textContent.includes('boom')", timeout=10000)
    check("failure: the diagnostics button appears", pg.is_visible("#omt-photo-copy"))
    pg.click("#omt-photo-copy"); pg.wait_for_timeout(300)
    clip = pg.evaluate("navigator.clipboard.readText()")
    check(f"the copied diagnostics have the header, the online state and the log {clip[:60]!r}", clip.startswith("TOOKIE OCR") and "online=" in clip and "FAILED" in clip and "ara: read" in clip)
    check("the button says copied", "コピーしました" in pg.inner_text("#omt-photo-copy"))
    pg.evaluate("window.__ocr.fail = false")
    # ---- 4) データが無い言語（ヒンディー語）: 診断のボタンは出さない（案内だけ） ----
    pg.select_option("#omt-tab-from", "Hindi"); photo(); pg.wait_for_function("document.getElementById('omt-photo-msg').textContent.includes('ヒンディー')" if False else "!document.getElementById('omt-photo-msg').classList.contains('hidden') && !document.getElementById('omt-photo-msg').textContent.includes('秒')", timeout=5000)
    check("no data: guidance only, no diagnostics button", not pg.is_visible("#omt-photo-copy") and "hin" not in pg.inner_text("#omt-photo-msg"))
    # ---- 5) 設定側の失敗: 診断ボタンが出る ----
    pg.evaluate("window.__ocr.fail = true"); pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(200)
    pg.select_option("#omt-add-sel", "hi"); pg.click("#omt-add-btn")        # モデルは入り、写真のデータで失敗する
    pg.wait_for_function("!document.getElementById('ocr-err').classList.contains('hidden')", timeout=10000)
    check("settings failure: the error and the diagnostics button are shown", pg.is_visible("#ocr-copy") and "boom" in pg.inner_text("#ocr-err"))
    check(f"no page errors {errs}", not errs)
    br.close()
print("FAILS:", fails); print("ALL PASS" if not fails else "SOME FAILED"); sys.exit(1 if fails else 0)
