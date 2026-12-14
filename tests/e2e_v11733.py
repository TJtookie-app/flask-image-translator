"""v1.17.33: start 画面の背景の世界地図と「おすすめ」。使い方: python tests/e2e_v11733.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5178, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5178"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(locale="ja-JP", tz="Asia/Tokyo", langs=None, reduced="no-preference"):
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", locale=locale, timezone_id=tz, reduced_motion=reduced)
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        if langs: ctx.add_init_script("Object.defineProperty(navigator, 'languages', {get: () => %s})" % langs)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        return ctx, pg, errs
    # 1) 日本: おすすめは 日本語・English。旗は日本。地図が描かれている
    ctx, pg, errs = new(langs="['ja-JP','ja','en-US','en']")
    pg.goto(B + "/start"); pg.wait_for_timeout(900)
    check("body.has-geo", pg.evaluate("document.body.classList.contains('has-geo')"))
    check("おすすめ（日本）", pg.evaluate("[...document.querySelectorAll('.rec-opt')].map(e => e.value)") == ["Japanese", "English"], pg.evaluate("[...document.querySelectorAll('.rec-opt')].map(e => e.value)"))
    check("旗は日本", pg.inner_text("#geo-pin .geo-flag") == "🇯🇵")
    check("地図が描かれている（透明でない点がある）", pg.evaluate("(() => { const c = document.getElementById('geo-bg'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4000) if (d[i] > 0) return true; return false; })()"))
    check("全言語は、これまでどおり100個", pg.evaluate("document.querySelectorAll('.start-opt').length") == 100)
    check("おすすめは、検索の対象外（start-opt でない）", pg.evaluate("document.querySelectorAll('.rec-opt[data-search]').length") == 0)
    # 検索: おすすめを隠し、絞り込みの先頭へ地図が動く
    pg.fill("#start-search", "cant"); pg.wait_for_timeout(600)
    check("検索中は、おすすめを隠す", pg.evaluate("document.querySelector('.rec-group').classList.contains('hidden')"))
    check("検索で旗が広東語（香港）に", pg.inner_text("#geo-pin .geo-flag") != "🇯🇵")
    pg.fill("#start-search", ""); pg.wait_for_timeout(400)
    check("検索を消すと、おすすめが戻る", not pg.evaluate("document.querySelector('.rec-group').classList.contains('hidden')"))
    # スクロール: 地図の旗が、その位置の言語に変わる
    before = pg.inner_text("#geo-pin .geo-flag")
    pg.evaluate("document.querySelector('#start-grid').scrollTop = 1500"); pg.wait_for_timeout(700)
    check("スクロールで旗が変わる", pg.inner_text("#geo-pin .geo-flag") != before)
    # タップ: 少しあと（約0.65秒）に決定され、画面が切り替わる
    pg.fill("#start-search", ""); pg.evaluate("document.querySelector('#start-grid').scrollTop = 0")
    pg.click(".rec-opt[value='English']")
    pg.wait_for_timeout(150)
    check("タップ直後は、まだ決定していない（地図が動く時間）", pg.url.endswith("/start") and pg.evaluate("document.body.classList.contains('geo-picking')"))
    check("旗がアメリカに", pg.inner_text("#geo-pin .geo-flag") == "🇺🇸")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=8000)
    check("決定されて、start 画面を離れた", not pg.url.endswith("/start"), pg.url)
    check("ページのエラーなし（日本）", not errs, errs); ctx.close()
    # 2) 端末の言語が1つだけ: English も並べる。タイムゾーンから国を決める（ブラジル）
    ctx, pg, errs = new(locale="pt-BR", tz="America/Sao_Paulo", langs="['pt-BR']")
    pg.goto(B + "/start"); pg.wait_for_timeout(900)
    recs = pg.evaluate("[...document.querySelectorAll('.rec-opt')].map(e => e.value)")
    check("おすすめ（ブラジル）は Portuguese が先頭", recs[:1] == ["Portuguese"] and "English" in recs, recs)
    check("エラーなし（ブラジル）", not errs, errs); ctx.close()
    # 3) 香港: 繁体字・広東語が候補に入る。台湾の言語設定
    ctx, pg, errs = new(locale="zh-HK", tz="Asia/Hong_Kong", langs="['zh-HK','en-US']")
    pg.goto(B + "/start"); pg.wait_for_timeout(900)
    recs = pg.evaluate("[...document.querySelectorAll('.rec-opt')].map(e => e.value)")
    check("おすすめ（香港）に 繁体字と広東語", "Chinese (Traditional)" in recs and "Cantonese" in recs, recs)
    ctx.close()
    # 4) 国旗の絵文字が無い言語（ウイグル語）は、📍 になる
    ctx, pg, errs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(600)
    pg.fill("#start-search", "uyghur"); pg.wait_for_timeout(600)
    check("旗の無い言語は 📍", pg.inner_text("#geo-pin .geo-flag") == "📍", pg.inner_text("#geo-pin .geo-flag"))
    ctx.close()
    # 5) 動きを減らす設定: 待たずに決定
    ctx, pg, errs = new(reduced="reduce")
    pg.goto(B + "/start"); pg.wait_for_timeout(600)
    pg.click(".start-opt[value='Korean']")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=3000)
    check("動きを減らす設定では、待たずに決まる", True)
    ctx.close()
    # 6) 位置情報は聞かない（許可の画面が出ない）
    ctx, pg, errs = new()
    pg.add_init_script("navigator.geolocation.getCurrentPosition = () => { window.__geo = true }; navigator.geolocation.watchPosition = () => { window.__geo = true }")
    pg.goto(B + "/start"); pg.wait_for_timeout(600)
    check("位置情報の API を呼ばない", not pg.evaluate("window.__geo === true"))
    ctx.close()
    br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
