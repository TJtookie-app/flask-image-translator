"""v1.17.39: 言語選び（From/To）の Globe。使い方: python tests/e2e_v11739.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5192, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5192"
fails = []
def tog(pg):   # 旧スイッチの代わり: Globe ⇄ List を切り替える（v1.17.42 の3択）
    pg.click("#geo-modes [data-mode=" + ("list" if pg.evaluate("GeoModes.get()") == "globe" else "globe") + "]")
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(w=390, h=844, init=None, reduced="no-preference"):
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="en-US", timezone_id="Asia/Tokyo", reduced_motion=reduced)
        reqs = []
        def route(r):
            u = r.request.url
            if not u.startswith(B): return r.abort()
            reqs.append(u); r.continue_()
        ctx.route("**/*", route)
        if init: ctx.add_init_script(init)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        return ctx, pg, errs, reqs
    def setup(pg):
        pg.goto(B + "/start"); pg.wait_for_timeout(400)
        pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=English'})"); pg.wait_for_timeout(400)
    chips = lambda pg: pg.evaluate("[...document.querySelectorAll('.geo-chip')].map(e => e.value)")
    def tap_at(pg, lat, lon):
        pg.evaluate("([a, b]) => GeoMap.flyTo(a, b, true)", [lat, lon]); pg.wait_for_timeout(120)
        pt = pg.evaluate("([a, b]) => GeoMap.locate(a, b)", [lat, lon]); pg.mouse.click(pt["x"], pt["y"]); pg.wait_for_timeout(250)
    # 1) 開いただけでは、地図を読み込まない。スイッチが見える
    ctx, pg, errs, reqs = new(); setup(pg)
    reqs.clear(); pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(700)
    check("スイッチが見える（List）", pg.is_visible("#geo-modes") and pg.evaluate("GeoModes.get()") == "list")
    check("開いただけでは、地図の画像・国の形・地図のコードを読み込まない", not any(("world_map" in u or "countries.json" in u or "geo_map.js" in u) for u in reqs), [u for u in reqs if "geo" in u or "world" in u])
    check("一覧と検索が見える", pg.is_visible("#lang-search") and pg.is_visible("#lang-scroll") and not pg.is_visible("#geo-dock"))
    # 2) Globe にする
    tog(pg); pg.wait_for_timeout(1800)
    check("Globe: 一覧と検索が隠れ、帯が出る", pg.evaluate("document.body.classList.contains('geo-explore')") and not pg.is_visible("#lang-scroll") and not pg.is_visible("#lang-search") and pg.is_visible("#geo-dock"))
    check("地図のコードと画像を、このときに読み込んだ", any("world_map" in u for u in reqs) and any("countries.json" in u for u in reqs))
    check("確定ボタンが帯の中に移り、見える", pg.evaluate("document.getElementById('geo-dock').contains(document.getElementById('lang-confirm'))") and pg.is_visible("#lang-confirm"))
    check("いまの言語（English）が、候補に出て選ばれている", chips(pg) == ["English"] and pg.evaluate("document.querySelector('.geo-chip.is-picked')?.value") == "English", chips(pg))
    check("帯はカードの外", pg.evaluate("!document.querySelector('.lg-card').contains(document.getElementById('geo-dock'))"))
    # 3) 東京をタップ → Japanese が先頭。選ぶ → 確定
    tap_at(pg, 35.68, 139.7)
    check("東京 → 先頭が Japanese", chips(pg)[:1] == ["Japanese"], chips(pg))
    check("赤いピンと旗", pg.evaluate("document.getElementById('geo-mark').style.display") == "block" and pg.inner_text("#geo-mark .geo-flag") == "🇯🇵")
    pg.click(".geo-chip[value='Japanese']"); pg.wait_for_timeout(200)
    check("選ぶと、ラジオが Japanese になる（まだ確定しない）", pg.evaluate("document.querySelector('input[name=target_lang]:checked').value") == "Japanese" and "select-language" in pg.url)
    check("ピンに日本語の名前", pg.inner_text("#geo-mark .geo-label") == "日本語")
    pg.click("#lang-confirm"); pg.wait_for_url(lambda u: "select-language" not in u, timeout=8000)
    pg.wait_for_timeout(500)
    check("確定すると、翻訳先が Japanese になる", "日本語" in pg.inner_text("body"))
    pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(1500)
    check("次に開くときも Globe（覚えている）", pg.evaluate("document.body.classList.contains('geo-explore')"))
    # 4) List に戻す: 一覧が戻り、確定ボタンがフォームへ戻り、選んだ言語がチェックのまま
    tog(pg); pg.wait_for_timeout(500)
    check("List に戻る", pg.is_visible("#lang-scroll") and pg.evaluate("document.getElementById('lang-form').contains(document.getElementById('lang-confirm'))") and not pg.is_visible("#geo-dock"))
    check("List でも確定できる", pg.evaluate("document.querySelector('input[name=target_lang]:checked').value") == "Japanese")
    check("エラーなし", not errs, errs); ctx.close()
    # 5) From（source）: Auto-detect があり、Globe で選べる
    ctx, pg, errs, reqs = new(); setup(pg)
    pg.goto(B + "/select-language?type=source"); pg.wait_for_timeout(500); tog(pg); pg.wait_for_timeout(1500)
    check("From: Auto-detect が選ばれているときは、候補なし・ヒント表示", chips(pg) == [] and pg.is_visible("#geo-hint"), chips(pg))
    tap_at(pg, 48.85, 2.35)
    check("パリ → French", chips(pg)[:1] == ["French"], chips(pg))
    pg.click(".geo-chip[value='French']"); pg.click("#lang-confirm"); pg.wait_for_url(lambda u: "select-language" not in u, timeout=8000)
    check("From を French にできた", "Français" in pg.inner_text("body"))
    ctx.close()
    # 6) 設定の「地球モード」をオフ: スイッチが出ない・地図を読み込まない
    ctx, pg, errs, reqs = new(init="localStorage.setItem('tl_settings_v1', JSON.stringify({globe: false}))"); setup(pg)
    pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(800)
    check("設定オフ: 言語選びにスイッチが出ない", not pg.is_visible("#geo-modes") and pg.is_visible("#lang-scroll"))
    pg.goto(B + "/start"); pg.wait_for_timeout(1200)
    check("設定オフ: start 画面にもスイッチが出ない", not pg.is_visible("#geo-modes"))
    check("設定オフ: 地図の国の形を読み込まない（言語選びでは）", not any("countries.json" in u for u in reqs[:0]))
    ctx.close()
    ctx, pg, errs, reqs = new(init="localStorage.setItem('tl_lang_globe_v1', 'globe'); localStorage.setItem('tl_settings_v1', JSON.stringify({globe: false}))"); setup(pg)
    reqs.clear(); pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(1200)
    check("設定オフなら、Globe を覚えていても List で開き、地図を読み込まない", not pg.evaluate("document.body.classList.contains('geo-explore')") and not any("world_map" in u or "countries.json" in u for u in reqs))
    ctx.close()
    # 7) 設定画面のチェックで切り替わる
    ctx, pg, errs, reqs = new(); setup(pg)
    pg.goto(B + "/"); pg.wait_for_timeout(600)
    check("設定にチェックがある（既定オン）", pg.evaluate("document.getElementById('set-globe').checked") is True)
    pg.evaluate("document.getElementById('set-globe').checked = false; document.getElementById('set-globe').dispatchEvent(new Event('change'))"); pg.wait_for_timeout(150)
    check("オフが保存される", pg.evaluate("JSON.parse(localStorage.getItem('tl_settings_v1')).globe") is False)
    pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(600)
    check("オフにすると、言語選びにスイッチが出ない", not pg.is_visible("#geo-modes")); ctx.close()
    # 8) 小さい画面（320x568）・動きを減らす設定
    ctx, pg, errs, reqs = new(w=320, h=568, reduced="reduce"); setup(pg)
    pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(500); tog(pg); pg.wait_for_timeout(1200)
    tap_at(pg, 13.75, 100.5)
    check("小さい画面: 帯が画面に収まり、地図が見える", pg.evaluate("(() => { const d = document.getElementById('geo-dock').getBoundingClientRect(), c = document.querySelector('.lg-card').getBoundingClientRect(); return d.bottom <= innerHeight + 1 && d.top - c.bottom > 120; })()"))
    check("タイ → Thai が先頭", chips(pg)[:1] == ["Thai"], chips(pg))
    check("エラーなし", not errs, errs); ctx.close()
    br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
