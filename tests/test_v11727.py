"""v1.17.27: 結果の写真の×ボタン・縦の短縮と、カメラのライブ表示"""
import base64
import json
import os
import re

from conftest import start, ROOT

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
DATA_URL = "data:image/png;base64," + base64.b64encode(PNG).decode()
BLOCKS = json.dumps({"detected_language": "Japanese", "blocks": [
    {"text": "ラーメン", "translation": "Ramen", "box_2d": [100, 50, 200, 400], "angle": 8, "font": "serif", "bold": True, "align": "left"}]})


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 17, 27)


def test_live_api_returns_blocks_with_style_and_remaining(env):
    app, translator, calls, mp = env
    mp.setattr(translator, "_generate", lambda parts, system=None: (calls.append((parts, system)) or BLOCKS))
    c = app.test_client(); start(c)
    r = c.post("/api/live-translate", data={"camera_data": DATA_URL, "formality": "auto"})
    d = r.get_json()
    assert r.status_code == 200 and len(calls) == 1
    b = d["blocks"][0]
    assert b["translation"] == "Ramen" and b["box"] == [100, 50, 200, 400]
    assert (b["angle"], b["font"], b["bold"], b["align"]) == (8, "serif", True, "left")
    assert isinstance(d["remaining"], int) and 0 < d["remaining"] < 300     # 呼んだ分は、この端末の今日の回数に数える
    r2 = c.post("/api/live-translate", data={"camera_data": DATA_URL})
    assert r2.get_json()["remaining"] == d["remaining"] - 1


def test_live_api_no_text_is_not_an_error(env):
    app, translator, calls, mp = env
    mp.setattr(translator, "_generate", lambda parts, system=None: '{"detected_language":"","blocks":[]}')
    c = app.test_client(); start(c)
    r = c.post("/api/live-translate", data={"camera_data": DATA_URL})
    assert r.status_code == 200 and r.get_json()["blocks"] == []


def test_live_api_rejects_bad_images_without_calling_ai(env):
    app, translator, calls, mp = env
    mp.setattr(translator, "_generate", lambda parts, system=None: (calls.append(1) or BLOCKS))
    c = app.test_client(); start(c)
    for bad in ("", "nope", "data:text/plain;base64,AAAA"):
        r = c.post("/api/live-translate", data={"camera_data": bad})
        assert r.status_code == 400 and r.get_json()["key"] == "err_image"
    big = "data:image/png;base64," + base64.b64encode(b"0" * (700 * 1024)).decode()
    assert c.post("/api/live-translate", data={"camera_data": big}).status_code == 400
    assert calls == []


def test_live_api_reports_limit_errors(env):
    app, translator, calls, mp = env
    from translator import TranslationError

    def boom(parts, system=None):
        raise TranslationError("err_failed")
    mp.setattr(translator, "_generate", boom)
    c = app.test_client(); start(c)
    r = c.post("/api/live-translate", data={"camera_data": DATA_URL})
    assert r.status_code >= 400 and r.get_json()["key"] == "err_failed"
    from limits import limiter
    mp.setattr(limiter, "check", lambda ip: "err_daily")
    r = c.post("/api/live-translate", data={"camera_data": DATA_URL})
    assert r.status_code == 429 and r.get_json()["key"] == "err_daily"


def test_markup_close_button_live_button_and_labels(env):
    app, *_ = env
    c = app.test_client(); start(c)
    html = c.get("/").get_data(as_text=True)
    for p in ("overlay", "ovc"):
        assert f'id="{p}-close"' in html and f"ovAction('{p}', 'close')" in html
    for needle in ('id="cam-live"', 'id="cam-live-layer"', 'id="cam-live-status"', 'id="cam-live-more"', "Live.toggle()", "Live.resume()"):
        assert needle in html, needle
    assert "写真を閉じる" in html and "ライブ翻訳" in html and "続ける" in html
    start(c, "English")
    assert "Live translation" in c.get("/").get_data(as_text=True)


def test_scripts_order_and_precache(env):
    app, *_ = env
    c = app.test_client(); start(c)
    html = c.get("/").get_data(as_text=True)
    assert html.index("js/camera_full.js") < html.index("js/live_track.js") < html.index("js/live.js")
    assert html.index("js/overlay_style.js") < html.index("js/live.js")
    sw = c.get("/sw.js").get_data(as_text=True)
    assert "js/live.js" in sw and "js/live_track.js" in sw


def test_js_files_short_and_wired():
    for n in ("live", "live_track", "overlay", "overlay_style", "photo_online", "camera_full"):
        assert len(read("static", "js", n + ".js").splitlines()) <= 200, n
    live = read("static", "js", "live.js")
    for needle in ("/api/live-translate", "minGap: 3500", "limitMs: 120000", "fillLayer(inner", "ovStylesFromCanvas", "visibilitychange", "wakeLock"):
        assert needle in live, needle
    assert "Live.stop()" in read("static", "js", "camera_full.js")          # カメラを閉じたらライブも止まる
    assert "ovClear('camera')" in read("static", "js", "camera_full.js")     # 新しく撮ったら前の写真・結果を片づける
    assert "ovClear('image')" in read("static", "js", "photo_online.js")
    ov = read("static", "js", "overlay.js")
    assert "function ovClear" in ov and "function ovClose" in ov and "'close'" in ov
    css = read("static", "style.css")
    assert ".ov-view" in css and "max-height: 50dvh" in css and ".ov-close" in css and ".live-layer" in css
    assert "flex-wrap: nowrap" in css      # 操作ボタンは1段
