"""v1.17.37: 地球モードの「Near me」。使い方: python tests/e2e_v11737.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from limits import limiter
limiter.reset()
srv = make_server("127.0.0.1", 5188, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5188"
fails = []
def tog(pg):   # 旧スイッチの代わり: Globe ⇄ List を切り替える（v1.17.42 の3択）
    pg.click("#geo-modes [data-mode=" + ("list" if pg.evaluate("GeoModes.get()") == "globe" else "globe") + "]")
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
from playwright.sync_api import sync_playwright
SPY = """window.__geo = 0; const _g = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
navigator.geolocation.getCurrentPosition = (a, b, c) => { window.__geo++; return _g(a, b, c); };
navigator.geolocation.watchPosition = () => { window.__watch = true; };
window.__net = []; const _f = window.fetch; window.fetch = (u, ...r) => { window.__net.push(String(u)); return _f(u, ...r); };"""
with sync_playwright() as p:
    br = p.chromium.launch()
    def new(geo=None, w=390, h=844, reduced="no-preference"):
        kw = dict(geolocation=geo, permissions=["geolocation"]) if geo else {}
        ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="en-US", timezone_id="Asia/Tokyo", reduced_motion=reduced, **kw)
        ctx.route("**/*", lambda r: r.abort() if not r.request.url.startswith(B) else r.continue_())
        ctx.add_init_script(SPY)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        return ctx, pg, errs
    chips = lambda pg: pg.evaluate("[...document.querySelectorAll('.geo-chip')].map(e => e.value)")
    # 1) List のときは見えない。Globe にしても、ページを開いただけでは位置情報を聞かない
    ctx, pg, errs = new(geo={"latitude": 35.68, "longitude": 139.7})
    pg.goto(B + "/start"); pg.wait_for_timeout(1000)
    check("List のときは、Near me が見えない", not pg.is_visible("#geo-near"))
    tog(pg); pg.wait_for_timeout(1200)
    check("Globe で Near me が見える", pg.is_visible("#geo-near") and "Near me" in pg.inner_text("#geo-near"))
    check("プライバシーの一言が、ヒントに出ている", "only on this device" in pg.inner_text("#geo-hint"))
    check("開いただけでは、位置情報を聞かない", pg.evaluate("window.__geo") == 0)
    # 2) 押す: 東京 → Japanese が先頭、日本の旗のピン、1回だけ聞く、送らない
    pg.click("#geo-near"); pg.wait_for_timeout(1500)
    check("押したときに1回だけ聞く", pg.evaluate("window.__geo") == 1)
    check("候補の先頭が Japanese", chips(pg)[:1] == ["Japanese"], chips(pg))
    check("ピンが日本の旗", pg.inner_text("#geo-mark .geo-flag") == "🇯🇵" and pg.evaluate("document.getElementById('geo-mark').style.display") == "block")
    s = pg.evaluate("GeoMap.state()"); pt = pg.evaluate("GeoMap.locate(35.68, 139.7)")
    check("地図がその場所へ動いて、拡大された", abs(s["lon"] - 139.7) < 1 and s["scale"] > 4.5, s)
    check("一言が出る（端末の中だけ）", "stays on this device" in pg.inner_text("#geo-note"), pg.inner_text("#geo-note"))
    check("ボタンは元に戻る", pg.inner_text("#geo-near").strip() == "Near me" and pg.evaluate("!document.getElementById('geo-near').disabled"))
    check("追いかけ続けない・外へ送らない（fetch なし）", not pg.evaluate("window.__watch === true") and pg.evaluate("window.__net.filter(u => !u.startsWith('%s') && !u.startsWith('/')).length" % B) == 0)
    check("位置を localStorage / sessionStorage に保存しない", not pg.evaluate("Object.keys(localStorage).concat(Object.keys(sessionStorage)).some(k => /geo_pos|lat|lon|coord/i.test(k) || /139\\.7/.test(localStorage.getItem(k) || ''))"))
    # 選んで決定できる
    pg.click(".geo-chip[value='Japanese']"); pg.wait_for_timeout(200); pg.click(".geo-chip[value='Japanese']")
    pg.wait_for_url(lambda u: not u.endswith("/start"), timeout=8000)
    check("そのまま決定できた", not pg.url.endswith("/start"))
    check("エラーなし（許可あり）", not errs, errs); ctx.close()
    # 3) パリ → French
    ctx, pg, errs = new(geo={"latitude": 48.85, "longitude": 2.35})
    pg.goto(B + "/start"); pg.wait_for_timeout(800); tog(pg); pg.wait_for_timeout(800)
    pg.click("#geo-near"); pg.wait_for_timeout(1500)
    check("パリ → French が先頭", chips(pg)[:1] == ["French"], chips(pg)); ctx.close()
    # 4) 許可しない: 一言が出て、地図のタップは使える
    ctx, pg, errs = new()
    pg.goto(B + "/start"); pg.wait_for_timeout(800); tog(pg); pg.wait_for_timeout(800)
    pg.evaluate("navigator.geolocation.getCurrentPosition = (ok, ng) => { window.__geo++; setTimeout(() => ng({code: 1}), 30); }; 0")
    pg.click("#geo-near"); pg.wait_for_timeout(500)
    check("許可しないと、案内が出る", "not allowed" in pg.inner_text("#geo-note"), pg.inner_text("#geo-note"))
    check("ボタンが元に戻り、もう一度押せる", pg.evaluate("!document.getElementById('geo-near').disabled"))
    check("候補は出ない（勝手に選ばない）", chips(pg) == [])
    pt = pg.evaluate("GeoMap.locate(35.68, 139.7)"); pg.evaluate("GeoMap.flyTo(35.68, 139.7, true)"); pg.wait_for_timeout(150)
    pt = pg.evaluate("GeoMap.locate(35.68, 139.7)"); pg.mouse.click(pt["x"], pt["y"]); pg.wait_for_timeout(300)
    check("許可しなくても、地図のタップで選べる", chips(pg)[:1] == ["Japanese"], chips(pg))
    check("エラーなし（許可なし）", not errs, errs); ctx.close()
    # 5) 位置情報が使えない端末
    ctx, pg, errs = new()
    pg.add_init_script("Object.defineProperty(navigator, 'geolocation', {get: () => undefined})")
    pg.goto(B + "/start"); pg.wait_for_timeout(800); tog(pg); pg.wait_for_timeout(600)
    pg.click("#geo-near"); pg.wait_for_timeout(300)
    check("位置情報が無い端末でも、案内が出て落ちない", "not available" in pg.inner_text("#geo-note") and not errs, errs); ctx.close()
    # 6) 小さい画面・動きを減らす設定で、ボタンと一言が帯に重ならない
    ctx, pg, errs = new(geo={"latitude": -33.87, "longitude": 151.2}, w=320, h=568, reduced="reduce")
    pg.goto(B + "/start"); pg.wait_for_timeout(800); tog(pg); pg.wait_for_timeout(500)
    pg.click("#geo-near"); pg.wait_for_timeout(500)
    ok = pg.evaluate("""(() => { const n = document.getElementById('geo-near').getBoundingClientRect(), d = document.getElementById('geo-dock').getBoundingClientRect(),
        z = document.getElementById('geo-zin').getBoundingClientRect(), t = document.getElementById('geo-note').getBoundingClientRect();
        return n.bottom <= d.top + 1 && n.right < z.left && t.bottom <= n.top + 1 && t.left >= 0 && t.right <= innerWidth; })()""")
    check("小さい画面でも、ボタン・一言・拡大ボタンが重ならない", ok)
    check("シドニー → English", "English" in chips(pg), chips(pg)); ctx.close()
    br.close()
print("\nALL OK" if not fails else "\nFAILED: %s" % fails)
sys.exit(1 if fails else 0)
