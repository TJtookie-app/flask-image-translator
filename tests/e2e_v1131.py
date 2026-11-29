"""v1.13.1: プルダウンの選択肢の色（ダーク・ライト）と、オフライン画面の単位変換の表示。使い方: python tests/e2e_v1131.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright

srv = make_server("127.0.0.1", 5115, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5115"
fails = []

def lum(rgb):
    v = [int(x) for x in rgb[rgb.index("(") + 1:rgb.index(")")].split(",")[:3]]
    f = lambda c: (c / 255 / 12.92) if c / 255 <= 0.03928 else (((c / 255) + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(v[0]) + 0.7152 * f(v[1]) + 0.0722 * f(v[2])

def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ("dark", "light"):
        ctx = b.new_context(viewport={"width": 390, "height": 800})
        ctx.add_init_script("localStorage.setItem('tl_settings_v1', JSON.stringify({theme:'%s'}))" % theme)
        pg = ctx.new_page(); pg.goto(B + "/offline"); pg.wait_for_timeout(500)
        for sel in ("#omt-add-sel", "#omt-tab-from", "#omt-tab-to", "#omt-pv-psm", "#phrase-lang", "#gl-to"):
            col, bg = pg.evaluate("s => { const o = document.querySelector(s + ' option'); if (!o) return ['', '']; const c = getComputedStyle(o); return [c.color, c.backgroundColor]; }", sel)
            if not col:
                continue
            r = ratio(col, bg)
            if r < 7:
                fails.append(f"{theme} {sel} contrast {r:.1f} ({col} on {bg})")
        n = pg.evaluate("document.querySelectorAll('#unit-from option').length")
        if n < 3:
            fails.append(f"{theme} unit-from empty ({n})")
        ctx.close()
    b.close()
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
