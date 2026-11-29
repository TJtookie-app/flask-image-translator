"""v1.13.2: 圏外の音声入力の案内。/offline の折りたたみ案内と、「音声」タブのマイク（圏外・network エラー）。使い方: python tests/e2e_v1132.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright

srv = make_server("127.0.0.1", 5116, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5116"
fails = []

def check(name, ok, info=""):
    print(("OK   " if ok else "FAIL ") + name + (" " + str(info) if info and not ok else ""))
    if not ok:
        fails.append(name)

FAKE_SR = """
window.__started = 0; window.__mode = 'ok';
window.SpeechRecognition = class { start() { window.__started++; if (window.__mode === 'network') setTimeout(() => this.onerror && this.onerror({ error: 'network' }), 10); } stop() {} };
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 800})
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/offline"); pg.wait_for_timeout(400)
    check("offline page has the guide, closed at first", pg.evaluate("(() => { const d = document.getElementById('omt-voice'); return !!d && !d.open && d.querySelectorAll('li').length === 3; })()"))
    pg.click("#omt-voice summary")
    check("guide opens and the steps are visible", pg.is_visible("#omt-voice li"))

    ctx2 = b.new_context(viewport={"width": 390, "height": 800})
    ctx2.add_init_script(FAKE_SR)
    ctx2.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx2.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/"); pg.wait_for_timeout(400)
    ok_text = pg.evaluate("UI.voice_offline")
    ctx2.set_offline(True); pg.wait_for_timeout(200)
    pg.evaluate("toggleVoiceRecording()")
    check("offline: guidance shown and recognition not started", pg.inner_text("#voice-status") == ok_text and pg.evaluate("window.__started") == 0, pg.inner_text("#voice-status"))
    ctx2.set_offline(False); pg.wait_for_timeout(200)
    pg.evaluate("document.getElementById('voice-status').textContent = ''; window.__mode = 'network'; toggleVoiceRecording()"); pg.wait_for_timeout(200)
    check("online: recognition starts; a network error shows the same guidance", pg.evaluate("window.__started") == 1 and pg.inner_text("#voice-status") == ok_text, pg.inner_text("#voice-status"))
    check("no page errors", not errs, errs)
    b.close()
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
