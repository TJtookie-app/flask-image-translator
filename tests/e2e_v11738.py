"""v1.17.38: 翻訳画面の背景の地図。使い方: python tests/e2e_v11738.py"""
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
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(w=390, h=844, reduced="no-preference", scheme="dark"):
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="en-US", timezone_id="Asia/Tokyo", reduced_motion=reduced, color_scheme=scheme)
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/start"); pg.wait_for_timeout(300)
        pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=English'})"); pg.wait_for_timeout(200)
        return ctx, pg, errs
    def target(pg, n):
        pg.evaluate("n => fetch('/set-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'lang_type=target&target_lang='+encodeURIComponent(n)})", n); pg.wait_for_timeout(150)
    def px(pg, lat, lon):
        return pg.evaluate("""([a, b]) => { const p = GeoMap.locate(a, b), c = document.getElementById('bg-map'), d = Math.min(window.devicePixelRatio || 1, 2);
          const v = c.getContext('2d').getImageData(Math.round(p.x * d), Math.round(p.y * d), 1, 1).data; return [v[0], v[1], v[2], v[3]]; }""", [lat, lon])
    # 1) 日本語 → 地図が出て、日本の国境線が光る。ピンは無い
    ctx, pg, errs = new()
    target(pg, "Japanese"); pg.goto(B + "/"); pg.wait_for_timeout(2500)
    check("背景の canvas が、画面いっぱいで、後ろにある", pg.evaluate("(() => { const c = document.getElementById('bg-map'), r = c.getBoundingClientRect(), s = getComputedStyle(c); return r.width === innerWidth && r.height === innerHeight && s.position === 'fixed' && s.zIndex === '-1' && s.pointerEvents === 'none'; })()"))
    s = pg.evaluate("GeoMap.state()")
    check("地図が、日本のあたりにある（縮尺 4.4）", abs(s["lat"] - 36) < 3 and abs(s["lon"] - 138) < 4 and abs(s["scale"] - 4.4) < .05, s)
    pg.screenshot(path="/tmp/geo/e1.png")
    r, g, b, a = px(pg, 36.5, 138.2)
    check("日本が黄色く光っている", r > 40 and r > b + 12 and a > 0, (r, g, b, a))
    check("画面に、赤いピンは無い", pg.evaluate("document.querySelectorAll('#geo-mark, #geo-pin, .geo-drop').length") == 0)
    check("地図は薄い（海のあたりは、ほぼ背景のまま。明るさ上限）", max(px(pg, 20, 150)[:3]) < 110, px(pg, 20, 150))
    check("ページのエラーなし", not errs, errs)
    # 2) 文字の読みやすさ: 地図あり・なしで、入力欄の中の色がほとんど変わらない
    box = pg.evaluate("(() => { const r = document.querySelector('textarea').getBoundingClientRect(); return {x: r.x + 6, y: r.y + 6, width: r.width - 12, height: r.height - 12}; })()")
    pg.screenshot(path="/tmp/geo/e_on.png", clip=box)
    pg.evaluate("document.documentElement.setAttribute('data-bgmap', 'off')"); pg.wait_for_timeout(150)
    pg.screenshot(path="/tmp/geo/e_off.png", clip=box)
    from PIL import Image, ImageChops
    on, off = Image.open("/tmp/geo/e_on.png").convert("L"), Image.open("/tmp/geo/e_off.png").convert("L")
    dd = list(ImageChops.difference(on, off).getdata())
    check("入力欄の中は、地図があってもなくても、ほぼ同じ明るさ（平均の差 4 以下、最大の差 30 以下 / 255）", sum(dd) / len(dd) <= 4 and max(dd) <= 30, (sum(dd) / len(dd), max(dd)))
    ctx.close()
    # 3) 翻訳先を変えて開き直すと、前回の場所から、ゆっくり動く
    ctx, pg, errs = new()
    target(pg, "Japanese"); pg.goto(B + "/"); pg.wait_for_timeout(2800)
    target(pg, "French")
    pg.add_init_script("window.__lons = []; setInterval(() => { if (window.GeoMap) window.__lons.push(GeoMap.state().lon); }, 25)")
    pg.goto(B + "/", wait_until="load"); pg.wait_for_timeout(4500)
    lons = pg.evaluate("window.__lons")
    check("開き直すと、前回（日本）の近くから始まる", any(x > 120 for x in lons), lons[:6])
    check("そこから、ゆっくり動いて（途中の経度を通って）着く", any(30 < x < 110 for x in lons), [round(x) for x in lons[::12]])
    end = pg.evaluate("GeoMap.state()")
    check("やがて、フランスのあたりに着く", abs(end["lat"] - 46) < 4 and abs(end["lon"] - 2.5) < 6, end)
    r, g, b, a = px(pg, 47.0, 2.5)
    check("フランスが光っている", r > 40 and r > b + 12, (r, g, b, a))
    ctx.close()
    # 4) 動きを減らす設定: すぐ着く
    ctx, pg, errs = new(reduced="reduce")
    target(pg, "Japanese"); pg.goto(B + "/"); pg.wait_for_timeout(2600); target(pg, "Portuguese")
    pg.goto(B + "/"); pg.wait_for_timeout(2600)
    s = pg.evaluate("GeoMap.state()")
    check("動きを減らす設定では、すぐ着く（ポルトガル/ブラジル側）", s["lon"] < 0 or s["lon"] > 300 or abs(s["lon"] + 8) < 15, s)
    ctx.close()
    # 5) 出さない場合: ライト配色・高コントラスト・設定でオフ（地図を読み込みもしない）
    for label, setup in (("ライト配色", "localStorage.setItem('tl_settings_v1', JSON.stringify({theme: 'light'}))"),
                         ("高コントラスト", "localStorage.setItem('tl_settings_v1', JSON.stringify({contrast: true}))"),
                         ("設定でオフ", "localStorage.setItem('tl_settings_v1', JSON.stringify({bgmap: false}))")):
        ctx, pg, errs = new()
        reqs = []; pg.on("request", lambda r: reqs.append(r.url))
        pg.goto(B + "/"); pg.evaluate(setup); target(pg, "Japanese"); pg.goto(B + "/"); pg.wait_for_timeout(2200)
        check(label + ": canvas は見えない", pg.evaluate("getComputedStyle(document.getElementById('bg-map')).display") == "none")
        check(label + ": 地図の画像・国の形・地図のコードを読み込まない", not any(k in u for u in reqs for k in ("world_map", "countries.json", "geo_map.js", "geo_countries.js")), [u for u in reqs if "world_map" in u or "countries" in u or "geo_map" in u])
        check(label + ": エラーなし", not errs, errs)
        ctx.close()
    # 6) 設定のチェックで、オフ→オン（あとから表示になっても始まる）
    ctx, pg, errs = new()
    pg.goto(B + "/"); pg.evaluate("localStorage.setItem('tl_settings_v1', JSON.stringify({bgmap: false}))"); target(pg, "Japanese")
    pg.goto(B + "/"); pg.wait_for_timeout(1800)
    check("オフのとき、地図のコードは読み込まれず、始まらない", pg.evaluate("typeof GeoMap") == "undefined")
    pg.evaluate("document.querySelector('.set-group[data-fold=\"look\"], .set-group') && document.querySelectorAll('details.set-group').forEach(d => d.open = true)")
    pg.evaluate("document.getElementById('set-bgmap').checked = true; document.getElementById('set-bgmap').dispatchEvent(new Event('change'))"); pg.wait_for_timeout(2500)
    check("設定でオンにすると、すぐ地図が出て、日本が光る", pg.evaluate("getComputedStyle(document.getElementById('bg-map')).display") != "none" and abs(pg.evaluate("GeoMap.state().lon") - 138) < 5)
    check("設定を覚えている", pg.evaluate("JSON.parse(localStorage.getItem('tl_settings_v1')).bgmap") is True)
    ctx.close()
    # 7) 小さい画面でも、サブタイトルは1行（start 画面）
    for w in (320, 360, 390):
        ctx = br.new_context(viewport={"width": w, "height": 700}, service_workers="block", locale="en-US")
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        pg = ctx.new_page(); pg.goto(B + "/start"); pg.wait_for_timeout(1000)
        h = pg.evaluate("(() => { const e = document.querySelector('.start-sub'); const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return {h: r.height, lh: parseFloat(cs.lineHeight) || r.height, right: r.right, vw: innerWidth, slot: document.querySelector('.geo-slot').getBoundingClientRect().left}; })()")
        check("幅%dpx: サブタイトルが1行（高さが1行ぶん）" % w, h["h"] <= h["lh"] * 1.2, h)
        check("幅%dpx: サブタイトルが、画面の外へはみ出さない" % w, h["right"] <= h["vw"] - 4, h)
        ctx.close()
    br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
