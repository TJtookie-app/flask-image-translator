"""v1.16.2（オフライン用の保存量の合計）のブラウザ確認。使い方: python tests/e2e_v1162.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright

srv = make_server("127.0.0.1", 5132, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5132"
fails, errs = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

MB = 1024 * 1024
PUT = """async ([cache, url, size, noHeader]) => {
  const c = await caches.open(cache);
  const body = noHeader ? new Uint8Array(size) : 'x';
  await c.put(url, new Response(body, noHeader ? {} : {headers: {'content-length': String(size)}}));
}"""
HF = "https://huggingface.co/Xenova/opus-mt-"

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.goto(B + "/", wait_until="load"); pg.wait_for_timeout(400)
    pg.evaluate("switchTab('history'); setHistFilter('offline')"); pg.wait_for_timeout(500)
    check("nothing saved: the 'not yet' text is shown and the parts line is empty", "まだありません" in pg.inner_text("#offline-total") and pg.inner_text("#offline-parts").strip() == "", pg.inner_text("#offline-total"))
    check("measuring did NOT create the Tesseract database or the caches", pg.evaluate("""(async () => {
        const dbs = (await indexedDB.databases()).map(d => d.name);
        const cs = await caches.keys();
        return !dbs.includes('keyval-store') && !cs.includes('transformers-cache') && !cs.includes('tookie-omt'); })()"""), pg.evaluate("indexedDB.databases().then(d => d.map(x => x.name))"))
    check("no row shows a size", pg.evaluate("[...document.querySelectorAll('.omt-size')].every(e => e.classList.contains('hidden'))"))
    # ---- 保存を作る: 日本語→英語 100MB（2ファイル）、英語→日本語 90MB、エンジン 20MB、文字認識 8MB（キャッシュ）＋ 4MB（IndexedDB）----
    pg.evaluate(PUT, ["transformers-cache", HF + "ja-en/resolve/main/onnx/encoder_model_quantized.onnx", 60 * MB, False])
    pg.evaluate(PUT, ["transformers-cache", HF + "ja-en/resolve/main/onnx/decoder_model_merged_quantized.onnx", 40 * MB, False])
    pg.evaluate(PUT, ["transformers-cache", HF + "en-jap/resolve/main/onnx/encoder_model_quantized.onnx", 90 * MB, False])
    pg.evaluate(PUT, ["tookie-omt", "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.5.2/dist/transformers.min.js", 20 * MB, False])
    pg.evaluate(PUT, ["tookie-omt", "https://cdn.jsdelivr.net/npm/@tesseract.js-data/jpn/4.0.0_best_int/jpn.traineddata.gz", 8 * MB, False])
    pg.evaluate("""new Promise((res, rej) => { const r = indexedDB.open('keyval-store'); r.onupgradeneeded = () => r.result.createObjectStore('keyval');
        r.onsuccess = () => { const tx = r.result.transaction('keyval', 'readwrite'); tx.objectStore('keyval').put(new Uint8Array(4 * 1024 * 1024), 'jpn'); tx.oncomplete = () => { r.result.close(); res(true); }; }; r.onerror = rej; })""")
    pg.evaluate("document.dispatchEvent(new Event('omt-changed'))"); pg.wait_for_timeout(600)
    tot = pg.inner_text("#offline-total"); parts = pg.inner_text("#offline-parts")
    check("total = 100+90+20+8+4 = 222 MB", "222 MB" in tot, tot)
    check("parts: language packs 190 MB / text recognition 12 MB / engine 20 MB", "190 MB" in parts and "12 MB" in parts and "20 MB" in parts, parts)
    sz = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#omt-card .omt-row')].map(r => [r.dataset.pair, r.querySelector('.omt-size').textContent]))")
    check("ja-en row shows 100 MB, en-ja row 90 MB", "100 MB" in sz["ja-en"] and "90 MB" in sz["en-ja"], sz["ja-en"] + " | " + sz["en-ja"])
    check("a pack that is not saved shows no size", sz["zh-en"] == "" and pg.evaluate("document.querySelector('[data-pair=\"zh-en\"] .omt-size').classList.contains('hidden')"))
    # ---- 中身を読んで数える（content-length が無いファイル）----
    pg.evaluate(PUT, ["transformers-cache", HF + "zh-en/resolve/main/onnx/encoder_model_quantized.onnx", 3 * MB, True])
    pg.evaluate("document.dispatchEvent(new Event('omt-changed'))"); pg.wait_for_timeout(600)
    sz = pg.evaluate("document.querySelector('[data-pair=\"zh-en\"] .omt-size').textContent")
    check("a file without content-length is counted by reading it (3 MB)", "3 MB" in sz, sz)
    # ---- 消すと減る ----
    pg.evaluate("caches.open('transformers-cache').then(c => c.delete('%sja-en/resolve/main/onnx/encoder_model_quantized.onnx'))" % HF)
    pg.evaluate("document.dispatchEvent(new Event('omt-changed'))"); pg.wait_for_timeout(600)
    tot2 = pg.inner_text("#offline-total")
    check("after removing a 60 MB file the total drops (225 -> 165 MB)", "165 MB" in tot2, tot2)
    # ---- 他のタブでは測らない / 戻ると測る ----
    pg.evaluate("setHistFilter('all')"); pg.wait_for_timeout(100)
    pg.evaluate(PUT, ["tookie-omt", "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/ort.wasm", 10 * MB, False])
    pg.evaluate("document.dispatchEvent(new Event('omt-changed'))"); pg.wait_for_timeout(300)
    check("while another tab is open, the number is not re-measured", "165 MB" in pg.inner_text("#offline-total"))
    pg.evaluate("setHistFilter('offline')"); pg.wait_for_timeout(600)
    check("coming back to the tab measures again (+10 MB engine = 175 MB)", "175 MB" in pg.inner_text("#offline-total"), pg.inner_text("#offline-total"))
    check("the whole-app line is still there", "端末に保存している量" in pg.inner_text("#offline-storage"), pg.inner_text("#offline-storage"))
    # ---- 英語 ----
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "English"})
    pg3 = ctx.new_page(); pg3.on("pageerror", lambda e: errs.append(str(e)))
    pg3.goto(B + "/", wait_until="load"); pg3.wait_for_timeout(400)
    pg3.evaluate("switchTab('history'); setHistFilter('offline')"); pg3.wait_for_timeout(700)
    t3 = pg3.inner_text("#offline-total")
    check("English: total and parts are in English", "Saved for offline use" in t3 and "Language packs" in pg3.inner_text("#offline-parts"), t3)
    check("English: a row shows 'Saved: about'", "Saved: about" in pg3.evaluate("document.querySelector('[data-pair=\"en-ja\"] .omt-size').textContent"))
    # ---- /offline 画面 ----
    pg4 = ctx.new_page(); pg4.on("pageerror", lambda e: errs.append(str(e)))
    pg4.goto(B + "/offline", wait_until="load"); pg4.wait_for_timeout(500)
    pg4.evaluate("setHistFilter('offline')"); pg4.wait_for_timeout(700)
    check("/offline also shows the total", "about" in pg4.inner_text("#offline-total"), pg4.inner_text("#offline-total"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
