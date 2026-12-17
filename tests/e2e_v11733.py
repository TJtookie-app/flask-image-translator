"""v1.17.33/34: start 画面の背景の世界地図・「おすすめ」・赤いピン・二段階の選び方。使い方: python tests/e2e_v11733.py"""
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
    check("おすすめ（日本）", pg.evaluate("[...document.querySelectorAll('.rec-group:not(.ls-group) .rec-opt')].map(e => e.value)") == ["Japanese", "English"], pg.evaluate("[...document.querySelectorAll('.rec-group:not(.ls-group) .rec-opt')].map(e => e.value)"))
    check("ピンの旗は日本", pg.inner_text("#geo-pin .geo-flag") == "🇯🇵" and pg.inner_text("#geo-pin .geo-label") == "日本語")
    check("地図が描かれている（透明でない点がある）", pg.evaluate("(() => { const c = document.getElementById('geo-bg'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4000) if (d[i] > 0) return true; return false; })()"))
    check("全言語は、これまでどおり100個", pg.evaluate("document.querySelectorAll('.start-opt').length") == 100)
    check("おすすめは、検索の対象外（start-opt でない）", pg.evaluate("document.querySelectorAll('.rec-opt[data-search]').length") == 0)
    # ピンの先が、その言語の場所を正確に指している（地図の縦の動きに上限があって、ずれていた不具合の再発防止）
    def tip_error(name):
        return pg.evaluate("""(name) => { const g = JSON.parse(document.getElementById('geo-data').textContent)[name];
          const p = GeoMap.locate(g[0], g[1]); const r = document.getElementById('geo-pin').getBoundingClientRect();
          return Math.hypot(p.x - r.left, p.y - r.top); }""", name)
    errs_tip = {}
    for nm in ("Japanese", "Afrikaans", "Finnish", "Khmer", "Cantonese"):
        pg.fill("#start-search", nm.lower()); pg.wait_for_timeout(300)
        pg.evaluate("n => { const b = [...document.querySelectorAll('.start-opt')].find(e => e.value === n); b.click(); }", nm)
        pg.wait_for_timeout(1800)
        errs_tip[nm] = round(tip_error(nm), 1)
        pg.evaluate("document.querySelectorAll('.is-picked').forEach(e => e.classList.remove('is-picked'))")
    check("ピンの先が、各言語の場所を指している（誤差1px以内）", all(v < 1.5 for v in errs_tip.values()), errs_tip)
    pg.reload(); pg.wait_for_timeout(900)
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
    # 二段階: 1回目のタップは「選ぶ」だけ（決定しない）。✓ と、決定の帯が出る。地図のピンがその場所へ
    pg.fill("#start-search", ""); pg.evaluate("document.querySelector('#start-grid').scrollTop = 0"); pg.wait_for_timeout(300)
    pg.click(".rec-group:not(.ls-group) .rec-opt[value='English']"); pg.wait_for_timeout(300)
    check("1回目のタップでは、決定しない", pg.url.endswith("/start"))
    check("選んだカードに ✓（おすすめと下の一覧の両方）", pg.evaluate("document.querySelectorAll('.is-picked').length") == 2 and pg.evaluate("[...document.querySelectorAll('.is-picked')].every(e => e.value === 'English')"))
    check("決定の帯が出る", pg.is_visible("#geo-confirm") and pg.inner_text(".geo-c-name") == "English")
    check("ピンがアメリカに", pg.inner_text("#geo-pin .geo-flag") == "🇺🇸")
    # 別の言語を選びなおせる（✓ は1か所だけ）
    pg.click(".rec-group:not(.ls-group) .rec-opt[value='Japanese']"); pg.wait_for_timeout(200)
    check("選びなおすと、✓ が移る", pg.evaluate("[...new Set([...document.querySelectorAll('.is-picked')].map(e => e.value))]") == ["Japanese"] and pg.inner_text(".geo-c-name") == "Japanese")
    # スクロールしても、選んだあとは、ピンが動かない
    pg.evaluate("document.querySelector('#start-grid').scrollTop = 1500"); pg.wait_for_timeout(600)
    check("選んだあとは、スクロールでピンが動かない", pg.inner_text("#geo-pin .geo-flag") == "🇯🇵")
    # 帯のボタンで決定
    pg.click("#geo-ok")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=8000)
    check("帯のボタンで決定して、start 画面を離れた", not pg.url.endswith("/start"), pg.url)
    check("ページのエラーなし（日本）", not errs, errs); ctx.close()
    # 2) 端末の言語が1つだけ: English も並べる。タイムゾーンから国を決める（ブラジル）
    ctx, pg, errs = new(locale="pt-BR", tz="America/Sao_Paulo", langs="['pt-BR']")
    pg.goto(B + "/start"); pg.wait_for_timeout(900)
    recs = pg.evaluate("[...document.querySelectorAll('.rec-group:not(.ls-group) .rec-opt')].map(e => e.value)")
    check("おすすめ（ブラジル）は Portuguese が先頭", recs[:1] == ["Portuguese"] and "English" in recs, recs)
    check("エラーなし（ブラジル）", not errs, errs); ctx.close()
    # 3) 香港: 繁体字・広東語が候補に入る。台湾の言語設定
    ctx, pg, errs = new(locale="zh-HK", tz="Asia/Hong_Kong", langs="['zh-HK','en-US']")
    pg.goto(B + "/start"); pg.wait_for_timeout(900)
    recs = pg.evaluate("[...document.querySelectorAll('.rec-group:not(.ls-group) .rec-opt')].map(e => e.value)")
    check("おすすめ（香港）に 繁体字と広東語", "Chinese (Traditional)" in recs and "Cantonese" in recs, recs)
    ctx.close()
    # 4) 国旗の絵文字が無い言語（ウイグル語）は、ピンの中が赤い点になる
    ctx, pg, errs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(600)
    pg.fill("#start-search", "uyghur"); pg.wait_for_timeout(600)
    check("旗の無い言語は、旗の文字が空（赤い点）", pg.inner_text("#geo-pin .geo-flag") == "", pg.inner_text("#geo-pin .geo-flag"))
    ctx.close()
    # 5) 動きを減らす設定: 待たずに決定
    ctx, pg, errs = new(reduced="reduce")
    pg.goto(B + "/start"); pg.wait_for_timeout(600)
    pg.click(".start-opt[value='Korean']")
    check("動きを減らす設定でも二段階（1回目は選ぶだけ）", pg.url.endswith("/start") and pg.is_visible("#geo-confirm"))
    pg.click(".start-opt[value='Korean']")   # 選んだカードをもう一度タップで決定
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=3000)
    check("選んだカードを、もう一度タップで決定", not pg.url.endswith("/start"))
    ctx.close()
    # 5b) 検索欄の Enter: 1回目で先頭を選び、2回目で決定
    ctx, pg, errs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(600)
    pg.fill("#start-search", "korean"); pg.press("#start-search", "Enter"); pg.wait_for_timeout(300)
    check("Enter 1回目: 選ぶだけ", pg.url.endswith("/start") and pg.evaluate("document.querySelector('.is-picked')?.value") == "Korean")
    pg.press("#start-search", "Enter")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=3000)
    check("Enter 2回目: 決定", not pg.url.endswith("/start"))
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
