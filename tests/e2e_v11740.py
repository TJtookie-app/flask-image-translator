"""v1.17.40: フレーズ集の言語選び（検索欄＋▼）。使い方: python tests/e2e_v11740.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5195, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5195"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(w=390, h=844, theme=None):
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="ja-JP", timezone_id="Asia/Tokyo")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        if theme: ctx.add_init_script("localStorage.setItem('tl_settings_v1', JSON.stringify({theme: '%s'}))" % theme)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/start"); pg.wait_for_timeout(300)
        pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'})"); pg.wait_for_timeout(300)
        pg.goto(B + "/offline"); pg.wait_for_timeout(600)
        pg.click("#hf-phrases"); pg.wait_for_selector(".cs-in"); pg.wait_for_timeout(400)
        return ctx, pg, errs
    opts = lambda pg: pg.evaluate("[...document.querySelectorAll('.cs-opt')].map(e => e.textContent)")
    # 1) 見た目: 検索欄＋▼。元の select は見えない
    ctx, pg, errs = new()
    check("検索欄と▼ボタンがある", pg.is_visible(".cs-in") and pg.is_visible(".cs-btn"))
    check("元の select は見えない形で残り、値の元になっている", pg.evaluate("getComputedStyle(document.getElementById('phrase-lang')).opacity") == "0" and pg.input_value("#phrase-lang") == "English")
    check("入力欄に、いまの言語（母語名）が入っている", pg.input_value(".cs-in") == "English")
    check("閉じているときは一覧が出ない", not pg.is_visible(".cs-list"))
    # 2) ▼で、全部の一覧が出る（いまの選択リストと同じ）
    pg.click(".cs-btn"); pg.wait_for_timeout(200)
    n_all = pg.evaluate("document.getElementById('phrase-lang').options.length")
    check("▼を押すと、全部の言語が一覧に出る", pg.is_visible(".cs-list") and len(opts(pg)) == n_all and n_all >= 10, (len(opts(pg)), n_all))
    check("いまの言語が選ばれ、一覧に見える位置にある", pg.evaluate("(() => { const s = document.querySelector('.cs-opt[aria-selected=true]'); if (!s) return false; const l = document.querySelector('.cs-list').getBoundingClientRect(), r = s.getBoundingClientRect(); return r.top >= l.top - 1 && r.bottom <= l.bottom + 1; })()"))
    pg.click(".cs-btn"); pg.wait_for_timeout(100)
    check("▼をもう一度押すと閉じる", not pg.is_visible(".cs-list"))
    # 3) 探す: 英語名・母語名・コード
    pg.click(".cs-in"); pg.fill(".cs-in", "span"); pg.wait_for_timeout(150)
    check("英語名の一部で絞り込める（span → Español）", opts(pg) == ["Español"], opts(pg))
    pg.fill(".cs-in", "ja-jp"); pg.wait_for_timeout(100)
    check("言語コードでも探せる（ja-JP → 日本語）", opts(pg) == ["日本語"], opts(pg))
    pg.fill(".cs-in", "日本"); pg.wait_for_timeout(100)
    check("母語名でも探せる", opts(pg) == ["日本語"], opts(pg))
    pg.fill(".cs-in", "zzzz"); pg.wait_for_timeout(100)
    check("見つからないとき、案内が出る", pg.is_visible(".cs-empty") and len(opts(pg)) == 0)
    # 4) 選ぶ: 元の select が変わり、フレーズが切り替わる
    pg.fill(".cs-in", "french"); pg.wait_for_timeout(100)
    pg.click(".cs-opt"); pg.wait_for_timeout(600)
    check("選ぶと、一覧が閉じ、入力欄に言語名が入る", not pg.is_visible(".cs-list") and pg.input_value(".cs-in") == "Français")
    check("元の select の値が変わり、フレーズが切り替わった", pg.input_value("#phrase-lang") == "French" and pg.evaluate("document.querySelectorAll('#phrase-list > div.space-y-2 > div').length") > 10)
    check("選んだ言語を覚えている", pg.evaluate("localStorage.getItem('tl_phrase_lang_v1')") == "French")
    # 5) キーボード: ↓ Enter。Escape で元に戻る
    pg.click(".cs-in"); pg.fill(".cs-in", "german"); pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); pg.wait_for_timeout(500)
    check("キーボードで選べる（Enter）", pg.input_value("#phrase-lang") == "German")
    pg.click(".cs-in"); pg.fill(".cs-in", "kor"); pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    check("Escape で閉じ、入力欄は選択中の言語に戻る", not pg.is_visible(".cs-list") and pg.input_value("#phrase-lang") == "German" and pg.input_value(".cs-in") == "Deutsch")
    # 6) 外を押すと閉じる。他の操作（フレーズの検索）が邪魔されない
    pg.click(".cs-btn"); pg.wait_for_timeout(100); pg.click("#phrase-section > p"); pg.wait_for_timeout(100)
    check("外を押すと閉じる", not pg.is_visible(".cs-list"))
    pg.select_option("#phrase-lang", "Korean"); pg.wait_for_timeout(500)
    check("（これまでの select_option でも切り替わる）", pg.input_value("#phrase-lang") == "Korean")
    check("エラーなし", not errs, errs); ctx.close()
    # 7) 小さい画面・ライト配色でも一覧が見える・はみ出さない
    for theme in ("dark", "light"):
        ctx, pg, errs = new(w=320, h=568, theme=theme)
        pg.click(".cs-btn"); pg.wait_for_timeout(250)
        ok = pg.evaluate("(() => { const l = document.querySelector('.cs-list').getBoundingClientRect(); return l.left >= 0 && l.right <= innerWidth + 1 && l.height > 100; })()")
        check("320px・%s: 一覧が画面の幅に収まる" % theme, ok)
        bg = pg.evaluate("getComputedStyle(document.querySelector('.cs-list')).backgroundColor")
        check("%s: 一覧の背景は不透明な色（文字が読める）" % theme, bg.startswith("rgb(") or bg.endswith(", 1)"), bg)
        pg.screenshot(path="/tmp/geo/combo_%s.png" % theme)
        ctx.close()
    br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
