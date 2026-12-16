"""v1.17.44 e2e: List/Globe の2択。保存が earth のままの端末は List になる。ページのエラーなし。"""
import sys, threading, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright
srv = make_server("127.0.0.1", 5199, app, threaded=True); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5199"; fails = []
def chk(n, c):
    print(("ok  " if c else "FAIL"), n)
    if not c: fails.append(n)
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    for path, key in (("/start", "tl_geo_mode_v1"), ("/select-language", "tl_lang_globe_v1")):
        c = br.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
        c.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        c.add_init_script("localStorage.setItem('%s','earth')" % key)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/start"); pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'})"); pg.wait_for_timeout(300)
        pg.goto(B + path); pg.wait_for_timeout(1200)
        chk(path + " radios=2", pg.evaluate("document.querySelectorAll('#geo-modes [role=radio]').length") == 2)
        chk(path + " earth→list", pg.evaluate("GeoModes.get()") == "list")
        chk(path + " no earth canvas", pg.evaluate("!document.getElementById('earth-bg')"))
        pg.click("#geo-modes [data-mode=globe]"); pg.wait_for_timeout(1500)
        chk(path + " globe on", pg.evaluate("GeoModes.get()") == "globe" and pg.evaluate("localStorage.getItem('%s')" % key) == "globe")
        pg.click("#geo-modes [data-mode=list]"); pg.wait_for_timeout(500)
        chk(path + " back to list", pg.evaluate("GeoModes.get()") == "list")
        chk(path + " no page errors " + str(errs), not errs)
        c.close()
    br.close()
print("FAILS:", fails) if fails else print("ALL OK")
