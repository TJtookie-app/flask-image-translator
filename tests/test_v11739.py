"""v1.17.39: 言語選び（From/To）の画面の Globe と、設定の「地球モード」。静的な確認。動きは tests/e2e_v11739.py。"""
import os

from app import app, APP_VERSION
from conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.48"


def test_js_rules():
    for f in ("lang_globe.js", "geo_cands.js"):
        js = _read("static", "js", f)
        assert len(js.splitlines()) <= 200 and "innerHTML" not in js and "geolocation" not in js, f
    assert len(_read("static", "js", "geo_explore.js").splitlines()) <= 200


def test_picker_has_globe_ui():
    c = app.test_client(); start(c, "Japanese")
    for t in ("target", "source"):
        html = c.get("/select-language?type=" + t).get_data(as_text=True)
        for k in ('id="geo-modes"', 'role="radiogroup"', 'data-mode="globe"', 'id="lang-form"', 'id="lang-confirm"', 'form="lang-form"', 'id="geo-dock"', 'id="geo-mark"',
                  'id="geo-chips"', "lang_globe.js", "langglobe.css", "countries.json", "geo_cands.js", "geo_touch.js"):
            assert k in html, (t, k)
        assert '"Japanese":[' in html.replace(" ", "")                # 言語ごとの座標と国コード
        # 地図のコードは、最初のページには入れない（Globe を開いたときに読み込む）。入口の lang_globe.js だけ
        assert html.count('<script src="') == 4                       # lang_voice.js・geo_modes.js・lang_share.js・lang_globe.js（地図のコードは、まだ入れない）
    # 確定ボタンは、フォームの外に出しても送れるよう form 属性つき
    assert html.index('id="lang-form"') < html.index('id="lang-confirm"')


def test_setting_globe():
    js = _read("static", "js", "settings.js")
    assert "globe: true" in js and "set-globe" in js and "saved.globe" in js
    c = app.test_client(); start(c, "Japanese")
    ja = c.get("/").get_data(as_text=True)
    assert 'id="set-globe"' in ja and "地球モード" in ja
    start(c, "English")
    assert "Globe mode" in c.get("/").get_data(as_text=True)


def test_start_page_uses_shared_candidates():
    html = app.test_client().get("/start").get_data(as_text=True)
    assert html.rindex("js/geo_cands.js") < html.rindex("js/geo_explore.js")
    assert "function candidates" not in _read("static", "js", "geo_explore.js")


def test_precached_and_no_new_server_calls():
    sw = app.test_client().get("/sw.js").get_data(as_text=True)
    for f in ("lang_globe.js", "geo_cands.js", "langglobe.css"):
        assert f in sw, f
    js = _read("static", "js", "lang_globe.js")
    for bad in ("fetch(", "XMLHttpRequest", "sendBeacon"):
        assert bad not in js, bad
