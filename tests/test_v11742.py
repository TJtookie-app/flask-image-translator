"""v1.17.42: List / Earth / Globe の3択と、Earth（丸い地球）。静的な確認。動きは tests/e2e_v11742.py。"""
import os

from app import app, APP_VERSION
from conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = ("geo_modes.js", "earth_mode.js", "geo_earth.js", "earth_gl.js")


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.42"


def test_js_rules():
    for n in JS + ("geo_explore.js", "lang_globe.js", "geo_countries.js", "start_geo.js"):
        js = _read("static", "js", n)
        assert len(js.splitlines()) <= 200, n
        assert "innerHTML" not in js, n
        assert "geolocation" not in js, n                          # 位置情報は geo_locate.js だけ


def test_no_network_calls_in_earth_code():
    for n in ("geo_earth.js", "earth_gl.js", "geo_modes.js"):
        assert "fetch(" not in _read("static", "js", n), n


def test_earth_image_option_follows_the_file():
    has = os.path.isfile(os.path.join(ROOT, "static", "earth", "earth.webp"))
    c = app.test_client(); start(c, "Japanese")
    for path in ("/start", "/select-language?type=target"):
        html = c.get(path).get_data(as_text=True)
        assert ('data-mode="earth"' in html) == has, path
        assert html.index('data-mode="list"') < html.index('data-mode="globe"')
        if has:
            assert html.index('data-mode="list"') < html.index('data-mode="earth"') < html.index('data-mode="globe"')   # 左から List / Earth / Globe
            assert "earth.webp" in html and "earth_gl.js" in html


def test_earth_assets_are_lazy_and_not_precached():
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/start").get_data(as_text=True)
    for lazy in ("earth_gl.js", "geo_earth.js"):                   # 入口の earth_mode.js だけを <script> で読む。部品は、Earth を選んだときに読み込む
        assert 'src="/static/js/%s' % lazy not in html
    sw = c.get("/sw.js").get_data(as_text=True)
    assert "static/earth/" not in sw                                # 大きい画像は、先読みしない
    assert "earth_mode.js" in sw and "geo_modes.js" in sw


def test_modes_markup_and_setting():
    c = app.test_client(); start(c, "Japanese")
    for path in ("/start", "/select-language?type=target"):
        html = c.get(path).get_data(as_text=True)
        assert 'role="radiogroup"' in html and html.count('role="radio"') >= 2 and 'id="earth-bg"' in html and 'id="earth-hl"' in html
    assert "tl_geo_mode_v1" in c.get("/start").get_data(as_text=True)
    assert "tl_lang_globe_v1" in c.get("/select-language?type=target").get_data(as_text=True)
    assert "tl_settings_v1" in _read("static", "js", "geo_modes.js")   # 設定の「地球モード」


def test_build_tool_and_credit():
    tool = _read("tools", "build_earth.py")
    assert "NASA" in tool and "4096" in tool and "countries.json" in tool
    assert "NASA Earth Observatory" in _read("README.md")


def test_css():
    css = _read("static", "earth.css")
    assert "geo-mode" in css and "earth-mode" in css and "#earth-bg" in css
