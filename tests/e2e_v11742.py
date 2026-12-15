"""v1.17.42: List / Earth / Globe の3択、Earth（丸い地球）。使い方: python tests/e2e_v11742.py（static/earth/earth.webp が必要。tools/build_earth.py で作る）"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5198, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5198"
fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
os.makedirs("/tmp/geo", exist_ok=True)
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    def new(w=390, h=844, settings=None, block=None):
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="en-US", timezone_id="Asia/Tokyo")
        reqs = []
        def route(r):
            u = r.request.url
            if not u.startswith(B) or (block and block in u): return r.abort()
            reqs.append(u); r.continue_()
        ctx.route("**/*", route)
        if settings: ctx.add_init_script("localStorage.setItem('tl_settings_v1', JSON.stringify(%s))" % settings)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        return ctx, pg, errs, reqs
    mode = lambda pg: pg.evaluate("GeoModes.get()")
    st = lambda pg: pg.evaluate("GeoEarth.state()")
    # ---- 1) start 画面: 3択。List のあいだは、地球の部品を読み込まない
    ctx, pg, errs, reqs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(1200)
    modes = pg.evaluate("[...document.querySelectorAll('#geo-modes [role=radio]')].map(b => b.dataset.mode + ':' + b.getAttribute('aria-checked'))")
    check("3択が左から List / Earth / Globe（既定は List）", modes == ["list:true", "earth:false", "globe:false"], modes)
    check("3択が検索欄の上に見える", pg.is_visible("#geo-modes") and pg.evaluate("document.getElementById('geo-modes').getBoundingClientRect().top < document.getElementById('start-search').getBoundingClientRect().top"))
    check("List のあいだは、地球の部品・画像を読み込まない", not any(("earth_gl.js" in u or "geo_earth.js" in u or "earth.webp" in u) for u in reqs), [u for u in reqs if "earth" in u])
    # ---- 2) Earth を選ぶ
    pg.click("#geo-modes [data-mode=earth]"); pg.wait_for_timeout(2500)
    check("Earth: 表示される（body.earth-mode・地球の canvas）", pg.evaluate("document.body.classList.contains('earth-mode')") and pg.is_visible("#earth-bg"))
    check("Earth: 平らな地図は隠れる", not pg.is_visible("#geo-bg"))
    check("Earth: 地球の部品を、このとき初めて読み込んだ", any("earth_gl.js" in u for u in reqs) and any("earth.webp" in u for u in reqs))
    check("Earth: 3択の Earth が選ばれ、覚えている", mode(pg) == "earth" and pg.evaluate("localStorage.getItem('tl_geo_mode_v1')") == "earth")
    pg.wait_for_timeout(500)
    pg.screenshot(path="/tmp/geo/e42_start_earth.png")
    # 球が描かれている（画面の中ほどの色の平均が、暗い背景ではない）
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(pg.screenshot(clip={"x": 150, "y": 700, "width": 90, "height": 100}))).convert("L")
    lum = sum(im.getdata()) / (im.width * im.height)
    check("Earth: 球に地球の画像が貼られている（暗い背景ではない）", lum > 30, lum)
    # ---- 3) 言語を選ぶと、地球が回って、その国に着く
    s0 = st(pg)
    pg.evaluate("document.querySelector('#start-grid .start-opt[value=Japanese]').click()"); pg.wait_for_timeout(250)
    check("日本語を選ぶと、回り出す（動いている）", st(pg)["moving"])
    pg.wait_for_timeout(2300)
    s1 = st(pg)
    check("日本の場所に着く（緯度36・経度138あたり）", abs(s1["lat"] - 36) < 6 and abs(s1["lon"] - 138) < 6 and not s1["moving"], s1)
    hl = pg.evaluate("""(() => { const c = document.getElementById('earth-hl'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 200) n++; return n; })()""")
    check("国の輪郭（白い線）が描かれている", hl > 200, hl)
    pin = pg.evaluate("(() => { const r = document.getElementById('geo-pin').getBoundingClientRect(); return [r.left, r.top]; })()")
    loc = pg.evaluate("(() => { const g = GeoStart.GEO.Japanese, p = GeoEarth.locate(g[0], g[1]); return [p.x, p.y, p.vis]; })()")
    check("日本が、ピンの先に来ている", abs(loc[0] - pin[0]) < 3 and abs(loc[1] - pin[1]) < 3 and loc[2], (pin, loc))
    pg.screenshot(path="/tmp/geo/e42_start_japan.png")
    pg.evaluate("document.querySelector('#start-grid .start-opt[value=Portuguese]') && document.querySelector('#start-grid .start-opt[value=Portuguese]').click()"); pg.wait_for_timeout(2600)
    s2 = st(pg)
    check("ブラジル（ポルトガル語）に回る", s2["lat"] < 10 and -75 < s2["lon"] < -35, s2)
    pg.screenshot(path="/tmp/geo/e42_start_brazil.png")
    # ---- 4) 再読み込みしても Earth。Globe に切り替えると、Earth は止まる
    pg.reload(); pg.wait_for_timeout(2500)
    check("再読み込みしても Earth（覚えている）", mode(pg) == "earth" and pg.evaluate("GeoEarth.isOn()"))
    pg.click("#geo-modes [data-mode=globe]"); pg.wait_for_timeout(1200)
    check("Globe: 平らな地図の Globe になり、Earth は止まる", pg.evaluate("document.body.classList.contains('geo-explore')") and not pg.evaluate("GeoEarth.isOn()") and not pg.evaluate("document.body.classList.contains('earth-mode')"))
    pg.click("#geo-modes [data-mode=list]"); pg.wait_for_timeout(800)
    check("List: 一覧に戻る（Globe・Earth とも止まる）", mode(pg) == "list" and pg.is_visible("#start-grid") and not pg.evaluate("document.body.classList.contains('geo-explore')"))
    # キーボード（→ で隣へ）
    pg.focus("#geo-modes [data-mode=list]"); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(1500)
    check("キーボード: → で Earth に切り替わる", mode(pg) == "earth")
    check("エラーなし（start）", not errs, errs)
    ctx.close()
    # ---- 5) 設定の「地球モード」オフ
    ctx, pg, errs, reqs = new(settings="{globe: false}")
    pg.goto(B + "/start"); pg.wait_for_timeout(1000)
    check("設定オフ: 3択は出ず、一覧のまま", not pg.is_visible("#geo-modes") and pg.is_visible("#start-grid") and mode(pg) == "list")
    ctx.close()
    # ---- 6) 画像が読めないとき: List に戻る
    ctx, pg, errs, reqs = new(block="earth.webp")
    pg.goto(B + "/start"); pg.wait_for_timeout(1000)
    pg.click("#geo-modes [data-mode=earth]"); pg.wait_for_timeout(2500)
    check("画像が読めないと、List に戻る", mode(pg) == "list" and not pg.evaluate("document.body.classList.contains('earth-mode')") and pg.is_visible("#start-grid"))
    ctx.close()
    # ---- 7) 言語選び（/select-language）
    ctx, pg, errs, reqs = new()
    pg.goto(B + "/start"); pg.evaluate("fetch('/set-display-language',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'ui_lang=Japanese'})"); pg.wait_for_timeout(500)
    pg.goto(B + "/select-language?type=target"); pg.wait_for_timeout(800)
    modes = pg.evaluate("[...document.querySelectorAll('#geo-modes [role=radio]')].map(b => b.dataset.mode + ':' + b.getAttribute('aria-checked'))")
    check("言語選び: 3択（List / Earth / Globe）", modes == ["list:true", "earth:false", "globe:false"], modes)
    check("言語選び: List のあいだは、地球を読み込まない", not any("earth_gl" in u or "earth.webp" in u for u in reqs))
    pg.click("#geo-modes [data-mode=earth]"); pg.wait_for_timeout(2500)
    check("言語選び Earth: 地球が出て、一覧（ラジオ）はそのまま使える", pg.evaluate("document.body.classList.contains('earth-mode')") and pg.is_visible("#lang-scroll") and pg.evaluate("GeoEarth.isOn()"))
    pg.evaluate("document.querySelector('input[name=target_lang][value=Korean]').click()"); pg.wait_for_timeout(2400)
    s = st(pg)
    check("韓国語を選ぶと、地球が韓国へ回る", abs(s["lat"] - 36) < 6 and abs(s["lon"] - 127) < 8, s)
    check("国の輪郭が光り、ピンが立つ", pg.evaluate("GeoCountries.current().indexOf('KR') >= 0") and pg.evaluate("getComputedStyle(document.getElementById('geo-mark')).display") == "block")
    pg.screenshot(path="/tmp/geo/e42_picker_earth.png")
    check("確定ボタンで、いつもどおり送れる（選んだ言語が韓国語）", pg.evaluate("document.querySelector('input[name=target_lang]:checked').value") == "Korean")
    pg.click("#geo-modes [data-mode=globe]"); pg.wait_for_timeout(1800)
    check("言語選び Globe: 従来どおり（地図・帯）", pg.evaluate("document.body.classList.contains('geo-explore')") and not pg.evaluate("GeoEarth.isOn()"))
    check("エラーなし（言語選び）", not errs, errs)
    ctx.close()
    # ---- 8) 320px・ライト配色・戻る動作
    ctx, pg, errs, reqs = new(w=320, h=640, settings="{theme: 'light'}")
    pg.goto(B + "/start"); pg.wait_for_timeout(1000)
    pg.click("#geo-modes [data-mode=earth]"); pg.wait_for_timeout(2500)
    check("320px: 横にはみ出さない", not pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
    pg.screenshot(path="/tmp/geo/e42_320_light.png")
    ctx.close(); br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
