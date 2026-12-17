"""v1.17.36: start 画面の地球モード（List ⇄ Globe）の、静的な確認。動きの確認は tests/e2e_v11736.py。"""
import json
import os

from app import app, APP_VERSION
from language_geo import GEO

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = ("geo_map.js", "geo_countries.js", "geo_touch.js", "geo_explore.js", "start_geo.js", "geo_locate.js")


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.48"


def test_country_data():
    path = os.path.join(ROOT, "static", "geo", "countries.json")
    assert os.path.getsize(path) < 400_000
    d = json.loads(_read("static", "geo", "countries.json"))
    used = {c for v in GEO.values() for c in v[2].split()}
    assert used <= set(d), sorted(used - set(d))               # 言語に出てくる国は、すべて形がある
    assert {"JP", "US", "IN", "BR", "XK", "SO", "CY"} <= set(d)
    for code, (name, rings) in d.items():
        assert name and rings and all(len(r) >= 6 and len(r) % 2 == 0 for r in rings), code


def test_js_rules():
    for f in JS:
        js = _read("static", "js", f)
        assert len(js.splitlines()) <= 200, f
        assert "innerHTML" not in js, f
        if f != "geo_locate.js":
            assert "geolocation" not in js, f                  # 位置情報を使うのは geo_locate.js だけ（test_v11737.py）


def test_start_page_has_globe_ui():
    html = app.test_client().get("/start").get_data(as_text=True)
    for k in ('id="geo-modes"', 'role="radiogroup"', 'data-mode="globe"', 'id="geo-dock"', 'id="geo-mark"', 'id="geo-chips"', 'id="geo-zin"', "countries.json",
              "geo_countries.js", "geo_touch.js", "geo_explore.js"):
        assert k in html, k
    # 順番: 地図 → 国 → なでる → … → start_geo → geo_explore
    order = [html.rindex(x) for x in ("js/geo_map.js", "js/geo_countries.js", "js/geo_touch.js", "js/start_geo.js", "js/geo_explore.js")]
    assert order == sorted(order)
    # 下の帯は、カードの外（ぼかしのある要素の中に置くと、固定の位置がずれる）
    card_start = html.index('class="start-card')
    form_end = html.index("</form>")
    assert not (card_start < html.index('id="geo-dock"') < form_end)
    assert html.index('id="geo-modes"') < html.index('id="start-search"')   # 3択は検索欄の上


def test_css_has_explore_rules():
    css = _read("static", "geo.css")
    for k in ("body.geo-explore", ".geo-dock", ".geo-chip", "#geo-mark", "touch-action: none", "prefers-reduced-motion"):
        assert k in css, k
