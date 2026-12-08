"""v1.17.22: 翻訳スタイル「スラング」を選ぶと、翻訳に効く（実画面）。使い方: python tests/e2e_v11722.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
import translator
from werkzeug.serving import make_server
from app import app
from limits import limiter
PROMPTS = []
def _gen(parts, system=None):
    PROMPTS.append(str(parts))
    return '{"detected_language":"English","source_text":"hello","translation":"やっほー","pronunciation":""}'
translator._generate = _gen
limiter.reset()
srv = make_server("127.0.0.1", 5158, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5158"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="networkidle")
    pg.evaluate("""async () => { await fetch('/set-display-language', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'ui_lang=Japanese'}); }""")
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(900)
    pg.click("#nav-history"); pg.click("#hf-settings"); pg.wait_for_timeout(300)
    btn = pg.query_selector("[data-setting=formality] .set-opt[data-v=slang]")
    check("slang button is visible with the label", btn is not None and btn.inner_text().strip() == "スラング", btn and btn.inner_text())
    btn.click(); pg.wait_for_timeout(200)
    check("slang button is marked selected", pg.evaluate("document.querySelector('[data-setting=formality] .set-opt[data-v=slang]').classList.contains('is-on') || document.querySelector('[data-setting=formality] .set-opt[data-v=slang]').getAttribute('aria-pressed') === 'true' || document.querySelector('[data-setting=formality] .set-opt[data-v=slang]').getAttribute('aria-checked') === 'true'"))
    pg.click("#nav-translate") if pg.query_selector("#nav-translate") else pg.evaluate("switchTab('text')")
    pg.wait_for_timeout(300)
    pg.fill("textarea[name=direct_text]", "hello")
    pg.click("#tab-text button[type=submit]"); pg.wait_for_selector("#tab-text .rc-box:not(#local-result)", state="attached", timeout=10000)
    check("the translation prompt asks for slang", any("social media" in x for x in PROMPTS), len(PROMPTS))
    check("no page errors", not errs, errs)
    br.close()
print("FAILS" if fails else "ALL OK", fails)
sys.exit(1 if fails else 0)
