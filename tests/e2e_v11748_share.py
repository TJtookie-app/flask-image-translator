"""v1.17.48: 国の言語と割合（start 画面・言語選び・Globe の候補）。使い方: python tests/e2e_v11748_share.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
srv = make_server("127.0.0.1", 5204, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5204"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    def new(tz, loc="en-US", ui=None):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", locale=loc, timezone_id=tz)
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        if ui:
            pg.goto(B + "/start"); pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=%s'}).then(r => r.status)" % ui); pg.wait_for_timeout(300)
        return ctx, pg, errs
    # 1) start 画面（東京）
    ctx, pg, errs = new("Asia/Tokyo")
    pg.goto(B + "/start"); pg.wait_for_timeout(2500)
    first = pg.evaluate("document.getElementById('start-grid').firstElementChild.className")
    check("国の言語が、いちばん上", "ls-group" in first, first)
    check("Recommended は、その下", pg.evaluate("document.getElementById('start-grid').children[1].classList.contains('rec-group')"))
    t = pg.inner_text(".ls-group")
    check("日本: 日本語 95%", "Japanese" in t and "95%" in t, t[:120])
    check("割合の説明が出る", "100%" in t)
    pg.click(".ls-group .ls-row"); pg.wait_for_timeout(400)
    check("1回目のタップは『選ぶ』だけ（決定の帯が出る）", pg.evaluate("document.getElementById('geo-confirm').classList.contains('show') && GeoStart.picked() === 'Japanese'"))
    pg.fill("#start-search", "ger"); pg.wait_for_timeout(300)
    check("検索中は、割合の部分を隠す", pg.evaluate("document.querySelector('.ls-group').classList.contains('hidden')"))
    pg.fill("#start-search", ""); pg.wait_for_timeout(300)
    check("検索を消すと、国の言語もおすすめも戻る", pg.evaluate("document.querySelectorAll('#start-grid .rec-group.hidden').length") == 0)
    check("エラーなし（start）", not errs, errs)
    # 3) Globe: 日本をタップ → 候補に割合
    pg.fill("#start-search", ""); pg.click("#geo-modes [data-mode=globe]"); pg.wait_for_timeout(1500)
    pg.evaluate("GeoExplore.goTo(36.2, 138.2); 0"); pg.wait_for_timeout(1200)
    chip = pg.evaluate("(document.querySelector('#geo-chips .geo-chip .ls-chip-pct') || {}).textContent || ''")
    check("Globe の候補に、割合（日本語 95%）", chip == "95%", chip)
    ctx.close()
    # 2) スイス（ドイツ語・フランス語・イタリア語）
    ctx, pg, errs = new("Europe/Zurich", "de-CH")
    pg.goto(B + "/start"); pg.wait_for_timeout(2500)
    rows = pg.evaluate("Array.from(document.querySelectorAll('.ls-group .ls-row')).map(e => [e.tagName, e.innerText.replace(/\\n/g,' ')])")
    check("スイス: 1番目はドイツ語 76%", "German" in rows[0][1] and "76%" in rows[0][1], rows[:2])
    check("アプリにない言語は、押せない（button ではない）", any(r[0] != "BUTTON" for r in rows) and rows[0][0] == "BUTTON", [r[0] for r in rows])
    ctx.close()
    # 4) 言語選びの画面（日本語表示）
    ctx, pg, errs = new("Asia/Tokyo", "ja-JP", "Japanese")
    pg.goto(B + "/select-language?lang_type=target"); pg.wait_for_timeout(2000)
    t = pg.inner_text(".ls-group") if pg.query_selector(".ls-group") else ""
    check("言語選び: 日本で使われる言語（日本語表記）", "日本で使われる言語" in t and "95%" in t, t[:100])
    check("言語選び: 国の言語が、最近より上", pg.evaluate("(() => { const s = document.getElementById('lang-scroll'); const l = s.querySelector('.ls-group'); const r = s.querySelector('#recent-group') || s.querySelector('#all-group'); return !!(l.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING); })()"))
    pg.click(".ls-group label.ls-row"); pg.wait_for_timeout(200)
    check("言語選び: 押すとラジオが選ばれる", pg.evaluate("document.querySelector('input[name=target_lang]:checked').value") == "Japanese")
    check("言語選び: 割合の説明は日本語（出典つき）", "Unicode CLDR" in t)
    check("エラーなし（言語選び）", not errs, errs)
    ctx.close(); br.close()
print("FAILS:", fails) if fails else print("ALL OK")
