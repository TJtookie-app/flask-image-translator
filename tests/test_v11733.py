"""v1.17.33: start 画面の背景の世界地図・「おすすめ」。位置情報は使わない。"""
import json
import os
import re

import language_geo
from app import APP_VERSION, app
from languages import LANGUAGES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.47"


def test_all_languages_have_a_place():
    codes = {l["code"] for l in LANGUAGES}
    assert set(language_geo.GEO) == codes and len(codes) == 100
    for code, (lat, lon, countries) in language_geo.GEO.items():
        assert -90 <= lat <= 90 and -180 <= lon <= 180, code
        assert all(re.fullmatch(r"[A-Z]{2}", c) for c in countries.split()), code


def test_start_geo_keyed_by_button_value():
    g = language_geo.start_geo()
    assert len(g) == 100 and g["Japanese"][3] == "ja-JP" and g["Cantonese"][:2] == [22.32, 114.17]


def test_regional_languages_not_recommended_by_country():
    for code in ("ug-CN", "gl-ES", "wuu-CN", "nan-TW", "hak-TW", "bho-IN", "mai-IN", "awa-IN", "skr-PK", "pcm-NG"):
        assert language_geo.GEO[code][2] == "", code


def test_start_page_has_map_and_data():
    r = app.test_client().get("/start")
    t = r.get_data(as_text=True)
    assert r.status_code == 200
    for s in ("id=\"geo-bg\"", "world_map.webp", "id=\"geo-pin\"", "id=\"geo-data\"", "geo_map.js", "start_geo.js", "geo.css", "tz_country.json", "start-card", "id=\"geo-confirm\"", "id=\"geo-ok\"", "geo-drop", "geo-label", "geo-slot"):
        assert s in t, s
    m = re.search(r'<script id="geo-data"[^>]*>(.*?)</script>', t, re.S)
    assert len(json.loads(m.group(1))) == 100
    assert t.rindex("start_geo.js") > t.index("id=\"start-search\"")    # 検索の処理のあとに読む


def test_assets_exist_and_small():
    assert os.path.getsize(os.path.join(ROOT, "static", "world_map.webp")) < 700_000
    tz = json.loads(_read("static", "geo", "tz_country.json"))
    assert tz["Asia/Tokyo"] == "JP" and tz["Asia/Calcutta"] == "IN" and tz["America/New_York"] == "US" and len(tz) > 400
    assert "prefers-reduced-motion" in _read("static", "geo.css")


def test_js_rules():
    for f in ("geo_map.js", "start_geo.js"):
        js = _read("static", "js", f)
        assert len(js.splitlines()) <= 200 and "innerHTML" not in js, f
    # 位置情報の API は使わない（許可の画面を出さない）
    assert "geolocation" not in _read("static", "js", "start_geo.js") and "geolocation" not in _read("static", "js", "geo_map.js")


def test_precached_by_service_worker():
    body = app.test_client().get("/sw.js").get_data(as_text=True)
    for f in ("world_map.webp", "geo/tz_country.json", "geo/countries.json", "js/geo_map.js", "js/geo_countries.js", "js/geo_touch.js", "js/geo_explore.js", "js/start_geo.js", "geo.css"):
        assert f in body, f


def test_python_modules_within_200_lines():
    assert len(_read("language_geo.py").splitlines()) <= 200


def test_two_step_and_pin_in_assets():
    js, css = _read("static", "js", "start_geo.js"), _read("static", "geo.css")
    for k in ("is-picked", "confirmPick", "geo-ok", "requestSubmit"):
        assert k in js, k
    for k in (".geo-drop", ".is-picked::after", ".geo-confirm", "blur(1px)", "prefers-reduced-motion"):
        assert k in css, k


def test_pin_points_to_capital_like_places():
    g = language_geo.GEO
    assert abs(g["ja-JP"][0] - 35.68) < .1 and abs(g["ja-JP"][1] - 139.69) < .1      # 東京
    assert abs(g["en-US"][0] - 38.90) < .1 and abs(g["en-US"][1] + 77.04) < .1       # ワシントン D.C.
    assert abs(g["km-KH"][0] - 11.56) < .1 and abs(g["zh-HK"][1] - 114.17) < .1       # プノンペン・香港
    assert not any(v[0] == 0 and v[1] == 0 for v in g.values())


def test_map_is_not_clamped_vertically():
    js = _read("static", "js", "geo_map.js")
    assert "clamp(cur.lat + focus.y" not in js and "refocus" in js and "locate" in js
