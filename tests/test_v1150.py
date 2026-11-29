"""v1.15.0: オンラインの画像タブ・カメラでも、送る前に範囲・向き・傾きを選ぶ（オフラインの選択画面と同じ部品）。"""
import os
import re

from conftest import ROOT, start


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 15, 0)
    for k in ("ocr_p_title_on", "ocr_p_go_on", "pv_adjusted"):
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k


def test_panel_is_one_shared_partial_used_online_and_offline(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    part = _read("templates", "components", "photo_panel.html")
    assert 'id="omt-panel"' in part and 'id="omt-pv-title"' in part and 'id="omt-pv-go"' in part
    assert "photo_panel.html" in _read("templates", "components", "offline_translate.html") and "photo_panel.html" in _read("templates", "components", "tabs.html")
    assert 'id="omt-panel"' not in _read("templates", "components", "offline_translate.html")
    main, off = c.get("/").get_data(as_text=True), c.get("/offline").get_data(as_text=True)
    assert main.count('id="omt-panel"') == 1 and off.count('id="omt-panel"') == 1
    assert 'onchange="imageChosen(this)"' in main


def test_scripts_load_order_online_and_offline(env):
    app, *_ = env
    scripts = re.findall(r"js/([a-z_0-9]+)\.js", _read("templates", "components", "scripts.html"))
    assert scripts.index("photo_img") < scripts.index("photo_panel") < scripts.index("photo_online")
    off = re.findall(r"js/([a-z_0-9]+)\.js", _read("templates", "offline.html"))
    assert off.index("photo_img") < off.index("photo_panel") < off.index("offline_photo")
    assert "photo_online" not in off and "offline_photo" not in scripts and "offline_overlay" not in scripts


def test_panel_no_longer_depends_on_the_offline_engine_and_files_are_small():
    js = _read("static", "js", "photo_panel.js")
    assert "OfflineOCR" not in js and "OcrImage.fromFile" in js
    for f in ("photo_img", "photo_panel", "photo_online", "camera_full"):
        t = _read("static", "js", f + ".js")
        assert len(t.splitlines()) <= 200 and "innerHTML" not in t, f
    cam = _read("static", "js", "camera_full.js")
    assert "PhotoOnline.adjustDataUrl" in cam and cam.index("PhotoOnline.adjustDataUrl") < cam.index("$('camera_data').value = dataUrl")
