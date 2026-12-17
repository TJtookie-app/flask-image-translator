"""v1.17.38: 小さい画面のサブタイトル、翻訳画面の背景の地図（薄い地図・ピンなし・国境線を光らせる）。動きの確認は tests/e2e_v11738.py。"""
import os

from app import app, APP_VERSION
from tests.conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def _main(lang="Japanese", target="Japanese"):
    c = app.test_client(); start(c, "English")
    c.post("/set-language", data={"lang_type": "target", "target_lang": target})
    return c.get("/").get_data(as_text=True)


def _bg(html):
    import json
    body = html.split('id="bg-map-data"')[1].split(">", 1)[1].split("</script>")[0]
    return json.loads(body)


def test_version():
    assert APP_VERSION == "1.17.48"


def test_start_subtitle_stays_on_one_line():
    assert "white-space: nowrap" in _read("static", "geo.css").split(".start-sub")[1].split("}")[0]
    assert 'class="start-sub' in app.test_client().get("/start").get_data(as_text=True)


def test_main_page_has_background_map_without_pin():
    html = _main()
    assert 'id="bg-map"' in html and 'id="bg-map-data"' in html and "bgmap.css" in html
    assert 'data-map-js="' in html and 'data-countries-js="' in html and html.count('src="/static/js/bg_map.js') == 1
    assert 'src="/static/js/geo_map.js' not in html            # 地図のコードは、bg_map.js があとから読み込む（開いてすぐの操作を邪魔しない）
    assert "geo-mark" not in html and "geo-pin" not in html and "geo-drop" not in html      # 翻訳画面には、赤いピンを出さない
    g = _bg(html)
    assert g[2].split()[0] == "JP" and 34 < g[0] < 37 and 138 < g[1] < 141                   # 翻訳先（日本語）の座標・国コード


def test_background_data_follows_target_language():
    assert _bg(_main(target="Japanese"))[2].split()[0] == "JP"
    assert _bg(_main(target="French"))[2].split()[0] == "FR"


def test_background_map_rules():
    js = _read("static", "js", "bg_map.js")
    assert len(js.splitlines()) <= 200 and "innerHTML" not in js and "geolocation" not in js
    for bad in ("fetch(", "localStorage"):
        assert bad not in js, bad                          # 送らない・長く保存しない（sessionStorage に前回の場所だけ）
    assert "mapAlpha: 0.28" in js                          # 薄め 28%（ユーザー決定）
    css = _read("static", "bgmap.css")
    for k in ("data-contrast=high", "data-bgmap=off", "pointer-events: none", "z-index: -1"):
        assert k in css, k
    assert "data-theme=light" not in css                    # ライト配色でも出す（v1.17.47）


def test_setting_toggle_and_labels():
    js = _read("static", "js", "settings.js")
    assert "bgmap" in js and "data-bgmap" in js and len(js.splitlines()) <= 200
    html = _main()
    assert 'id="set-bgmap"' in html
    from labels_ja import LABELS as ja
    from labels_en import LABELS as en
    assert ja.get("set_bgmap") and en.get("set_bgmap")


def test_geo_map_options_exist():
    js = _read("static", "js", "geo_map.js")
    assert "mapAlpha" in js and len(js.splitlines()) <= 200
    assert "glow" in _read("static", "js", "geo_countries.js")
