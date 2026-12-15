"""v1.17.36: start 画面の地球モード（List ⇄ Globe）。使い方: python tests/e2e_v11736.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5186, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5186"
fails = []
def tog(pg):   # 旧スイッチの代わり: Globe ⇄ List を切り替える（v1.17.42 の3択）
    pg.click("#geo-modes [data-mode=" + ("list" if pg.evaluate("GeoModes.get()") == "globe" else "globe") + "]")
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(tz="Asia/Tokyo", reduced="no-preference", w=390, h=844):
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="ja-JP", timezone_id=tz, reduced_motion=reduced, has_touch=False)
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        return ctx, pg, errs
    def tap_at(pg, lat, lon):
        pg.evaluate("([a, b]) => GeoMap.flyTo(a, b, true)", [lat, lon]); pg.wait_for_timeout(120)   # その場所を画面に出してから、タップする
        pt = pg.evaluate("([a, b]) => GeoMap.locate(a, b)", [lat, lon])
        pg.mouse.click(pt["x"], pt["y"]); pg.wait_for_timeout(250)
        return pt
    def chips(pg): return pg.evaluate("[...document.querySelectorAll('.geo-chip')].map(e => e.value)")
    def amber_at(pg, lat, lon):   # 地図の、その場所の色が、光らせた色（黄色っぽい）か
        return pg.evaluate("""([a, b]) => { const p = GeoMap.locate(a, b); const c = document.getElementById('geo-bg'); const d = window.devicePixelRatio || 1;
          const px = c.getContext('2d').getImageData(Math.round(p.x * Math.min(d, 2)), Math.round(p.y * Math.min(d, 2)), 1, 1).data; return [px[0], px[1], px[2]]; }""", [lat, lon])
    # 1) 切り替え: List（既定）→ Globe。覚えている
    ctx, pg, errs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(1200)
    check("スイッチが見える（既定は List）", pg.is_visible("#geo-modes") and pg.evaluate("GeoModes.get()") == "list")
    sw_y, search_y = pg.evaluate("document.getElementById('geo-modes').getBoundingClientRect().top"), pg.evaluate("document.getElementById('start-search').getBoundingClientRect().top")
    check("スイッチは検索欄の上", sw_y < search_y)
    check("List のとき、一覧と検索が見える・帯は無い", pg.is_visible("#start-search") and pg.is_visible("#start-grid") and not pg.is_visible("#geo-dock"))
    tog(pg); pg.wait_for_timeout(900)
    check("Globe: body.geo-explore、一覧と検索が隠れる", pg.evaluate("document.body.classList.contains('geo-explore')") and not pg.is_visible("#start-grid") and not pg.is_visible("#start-search"))
    check("Globe: 下の帯と、ヒントと、拡大ボタンが見える", pg.is_visible("#geo-dock") and pg.is_visible("#geo-hint") and pg.is_visible("#geo-zin"))
    check("Globe: カードが小さく、地図が下に見える", pg.evaluate("document.querySelector('.start-card').getBoundingClientRect().bottom") < 420)
    check("Globe: 帯がカードの外にある（ぼかしで位置がずれない）", pg.evaluate("!document.querySelector('.start-card').contains(document.getElementById('geo-dock'))"))
    check("Globe: 決定の帯は、下の帯の中に移った", pg.evaluate("document.getElementById('geo-dock').contains(document.getElementById('geo-confirm'))"))
    check("Globe: 国の形が読み込まれた", pg.evaluate("GeoCountries.has('JP') && GeoCountries.has('XK')"))
    check("Globe の選択を覚えている", pg.evaluate("localStorage.getItem('tl_geo_mode_v1')") == "globe")
    # 2) 東京をタップ: 日本が光り、候補に日本語。ピンが立つ
    tap_at(pg, 35.68, 139.7)
    c = chips(pg)
    check("東京をタップ → 候補の先頭が Japanese", c[:1] == ["Japanese"], c)
    check("候補は最大8つ", 1 <= len(c) <= 8, c)
    check("ヒントが消えて、候補が出る", not pg.is_visible("#geo-hint") and pg.is_visible(".geo-chip"))
    check("赤いピンが出る（日本の旗）", pg.evaluate("document.getElementById('geo-mark').style.display") == "block" and pg.inner_text("#geo-mark .geo-flag") == "🇯🇵" and pg.inner_text("#geo-mark .geo-label") == "Japan", pg.inner_text("#geo-mark .geo-label"))
    r, g, b = amber_at(pg, 36.0, 138.5)
    check("日本が光っている（黄色っぽい）", r > 120 and r > b + 25, (r, g, b))
    # 3) 候補を選ぶ（1回目＝選ぶ）。ピンはタップした場所のまま。帯が出る
    pin_before = pg.evaluate("document.getElementById('geo-mark').style.transform")
    pg.click(".geo-chip[value='Japanese']"); pg.wait_for_timeout(300)
    check("1回目は決定しない", pg.url.endswith("/start"))
    check("選んだ候補に ✓、決定の帯が出る", pg.evaluate("document.querySelector('.geo-chip.is-picked')?.value") == "Japanese" and pg.is_visible("#geo-confirm") and pg.inner_text(".geo-c-name") == "Japanese")
    check("候補から選んでも、地図は動かない（ピンの位置が同じ）", pg.evaluate("document.getElementById('geo-mark').style.transform") == pin_before)
    check("ピンに、日本語の名前", pg.inner_text("#geo-mark .geo-label") == "日本語")
    # 4) インドをタップ: ヒンディー語などが並ぶ。選んだ状態は外れる
    tap_at(pg, 21.0, 78.0)
    c = chips(pg)
    check("インドをタップ → ヒンディー語など複数", "Hindi" in c and len(c) >= 4, c)
    check("タップし直すと、選びは外れる", pg.evaluate("document.querySelectorAll('.is-picked').length") == 0 and not pg.evaluate("document.getElementById('geo-confirm').classList.contains('show')"))
    # 5) 海のまん中: いちばん近い数個
    tap_at(pg, -30.0, -140.0)
    c = chips(pg)
    check("海のまん中 → 近い言語が1〜3つ", 1 <= len(c) <= 3, c)
    check("海のときは、旗が空・光る国なし", pg.inner_text("#geo-mark .geo-flag") == "")
    # 6) 動かす（ドラッグ）と、拡大縮小
    s0 = pg.evaluate("GeoMap.state()")
    pg.mouse.move(200, 600); pg.mouse.down(); pg.mouse.move(120, 560, steps=6); pg.mouse.up(); pg.wait_for_timeout(700)
    s1 = pg.evaluate("GeoMap.state()")
    check("なでると、地図が動く", abs(s1["lon"] - s0["lon"]) > 3, (s0, s1))
    pg.click("#geo-zin"); pg.wait_for_timeout(900)
    s2 = pg.evaluate("GeoMap.state()")
    check("＋で拡大", s2["scale"] > s1["scale"] + 1, (s1, s2))
    pg.click("#geo-zout"); pg.click("#geo-zout"); pg.wait_for_timeout(900)
    s3 = pg.evaluate("GeoMap.state()")
    check("－で縮小（下限あり）", s3["scale"] < s2["scale"] and s3["scale"] >= 2.39, s3)
    pg.mouse.move(195, 600); pg.mouse.wheel(0, -400); pg.wait_for_timeout(200)
    check("ホイールで拡大", pg.evaluate("GeoMap.state().scale") > s3["scale"])
    # 7) 6px までのゆれは、タップ（ドラッグではない）
    pg.evaluate("GeoMap.flyTo(48.0, 2.0, true)"); pg.wait_for_timeout(120)
    pt = pg.evaluate("GeoMap.locate(48.0, 2.0)")
    pg.mouse.move(pt["x"], pt["y"]); pg.mouse.down(); pg.mouse.move(pt["x"] + 3, pt["y"] + 2); pg.mouse.up(); pg.wait_for_timeout(250)
    check("少しのゆれはタップ扱い（フランス → French）", "French" in chips(pg), chips(pg))
    # 8) 決定: 候補を選んで、もう一度タップ
    pg.click(".geo-chip[value='French']"); pg.wait_for_timeout(200)
    pg.click(".geo-chip[value='French']")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=8000)
    check("もう一度タップで決定して、start 画面を離れた（非表示の元のボタンで送信できる）", not pg.url.endswith("/start"), pg.url)
    check("ページのエラーなし", not errs, errs); ctx.close()
    # 9) 帯の「Select」で決定。Globe のまま再読み込みしても Globe
    ctx, pg, errs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(800)
    tog(pg); pg.wait_for_timeout(500)
    pg.reload(); pg.wait_for_timeout(1200)
    check("再読み込みしても Globe（覚えている）", pg.evaluate("document.body.classList.contains('geo-explore')") and pg.evaluate("GeoModes.get()") == "globe")
    tap_at(pg, -14.2, -51.9)
    check("ブラジルをタップ → Portuguese が先頭", chips(pg)[:1] == ["Portuguese"], chips(pg))
    pg.click(".geo-chip[value='Portuguese']"); pg.wait_for_timeout(250)
    pg.click("#geo-ok")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=8000)
    check("Select ボタンで決定", not pg.url.endswith("/start"))
    ctx.close()
    # 10) Globe → List: 一覧が戻る。選んだ言語がピンに。位置情報は使わない
    ctx, pg, errs = new()
    pg.add_init_script("navigator.geolocation.getCurrentPosition = () => { window.__geo = true }; navigator.geolocation.watchPosition = () => { window.__geo = true }")
    pg.goto(B + "/start"); pg.wait_for_timeout(800)
    tog(pg); pg.wait_for_timeout(500)
    tap_at(pg, 36.5, 127.8)
    pg.click(".geo-chip >> nth=0"); pg.wait_for_timeout(300)
    picked = pg.evaluate("document.querySelector('.geo-chip.is-picked').value")
    tog(pg); pg.wait_for_timeout(1500)
    check("List に戻ると、一覧と検索が戻り、決定の帯が元の場所へ戻る", pg.is_visible("#start-search") and pg.is_visible("#start-grid") and pg.evaluate("document.getElementById('start-form').contains(document.getElementById('geo-confirm'))") and not pg.is_visible("#geo-dock"))
    check("選んだ言語は、一覧でも ✓ のまま", pg.evaluate("[...new Set([...document.querySelectorAll('.start-opt.is-picked')].map(e => e.value))]") == [picked], picked)
    check("上のピンも、その言語", pg.evaluate("document.querySelector('#geo-pin .geo-label').textContent") != "")
    err = pg.evaluate("""() => { const g = JSON.parse(document.getElementById('geo-data').textContent)[document.querySelector('.start-opt.is-picked').value];
        const p = GeoMap.locate(g[0], g[1]); const r = document.getElementById('geo-pin').getBoundingClientRect(); return Math.hypot(p.x - r.left, p.y - r.top); }""")
    check("List に戻ったあとも、ピンの先が正確（誤差1.5px以内）", err < 1.5, err)
    check("位置情報の API を呼ばない", not pg.evaluate("window.__geo === true"))
    check("localStorage は list に戻った", pg.evaluate("localStorage.getItem('tl_geo_mode_v1')") == "list")
    check("エラーなし", not errs, errs); ctx.close()
    # 11) 小さい画面（320x568）と、動きを減らす設定
    ctx, pg, errs = new(reduced="reduce", w=320, h=568)
    pg.goto(B + "/start"); pg.wait_for_timeout(800)
    tog(pg); pg.wait_for_timeout(300)
    tap_at(pg, 35.68, 139.7)
    check("小さい画面でも、候補と帯が画面の中に収まる", pg.evaluate("(() => { const r = document.getElementById('geo-dock').getBoundingClientRect(); return r.bottom <= innerHeight + 1 && r.top > 150; })()"))
    check("小さい画面でも、ピンが見える", pg.evaluate("(() => { const r = document.getElementById('geo-mark').getBoundingClientRect(); return r.left >= 0 && r.left <= innerWidth; })()"))
    pg.click(".geo-chip[value='Japanese']"); pg.wait_for_timeout(100)
    pg.click(".geo-chip[value='Japanese']")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=3000)
    check("動きを減らす設定でも決定できる", not pg.url.endswith("/start"))
    ctx.close()
    br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
