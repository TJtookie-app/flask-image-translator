"""v1.17.37: 地球モードの「Near me」（現在地から）。静的な確認。動きの確認は tests/e2e_v11737.py。"""
import os
import re

from app import app, APP_VERSION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.44"


def test_location_used_only_in_geo_locate_on_button_press():
    js_dir = os.path.join(ROOT, "static", "js")
    users = [f for f in os.listdir(js_dir) if f.startswith(("geo_", "start_geo")) and "geolocation" in _read("static", "js", f)]
    assert users == ["geo_locate.js"], users
    js = _read("static", "js", "geo_locate.js")
    assert len(js.splitlines()) <= 200 and "innerHTML" not in js
    assert "watchPosition" not in js                                  # 追いかけ続けない（1回だけ）
    for bad in ("fetch(", "XMLHttpRequest", "sendBeacon", "localStorage", "sessionStorage", "indexedDB", "WebSocket"):
        assert bad not in js, bad                                     # 送らない・保存しない
    # 位置情報を聞くのは、ボタンのクリックの中だけ（ページを開いたときには聞かない）
    assert js.index("addEventListener('click'") < js.index("getCurrentPosition")
    assert js.count("getCurrentPosition") == 1


def test_start_page_has_near_me():
    html = app.test_client().get("/start").get_data(as_text=True)
    for k in ('id="geo-near"', 'id="geo-note"', "geo_locate.js", "only on this device"):
        assert k in html, k
    assert html.rindex("js/geo_explore.js") < html.rindex("js/geo_locate.js")
    # 帯の中（カードの外）にある
    card_start, form_end = html.index('class="start-card'), html.index("</form>")
    assert not (card_start < html.index('id="geo-near"') < form_end)


def test_privacy_mentions_near_me():
    c = app.test_client()
    c.post("/set-display-language", data={"ui_lang": "Japanese"})
    ja = c.get("/privacy").get_data(as_text=True)
    assert "Near me" in ja and "送らず" in ja
    c.post("/set-display-language", data={"ui_lang": "English"})
    en = c.get("/privacy").get_data(as_text=True)
    assert "Near me" in en and "not sent" in en


def test_permissions_policy_allows_geolocation():
    h = app.test_client().get("/start").headers["Permissions-Policy"]
    assert "geolocation=(self)" in h
