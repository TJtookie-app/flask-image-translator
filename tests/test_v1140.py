"""v1.14.0: 写真に訳を重ねる（オフライン画面）。行の位置の取り出し、スクリプトの読み込み順、文言。"""
import os
import re

from conftest import ROOT, start

KEYS = ["pov_btn", "pov_progress", "pov_note", "pov_err", "pov_save", "pov_close"]


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 14, 0)
    for k in KEYS:
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k
    # 既にある「画像に重ねる」機能（ov_*）の文言を上書きしていない
    assert "画像を保存" in labels_ja.LABELS["ov_save"]


def test_offline_screen_has_the_overlay_box_and_scripts_in_order(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    off = c.get("/offline").get_data(as_text=True)
    for i in ("omt-ov-box", "omt-ov-btn", "omt-ov-msg", "omt-ov", "omt-ov-act", "omt-ov-save", "omt-ov-close"):
        assert f'id="{i}"' in off, i
    order = re.findall(r"js/([a-z_0-9]+)\.js", _read("templates", "offline.html"))
    assert order.index("offline_photo") < order.index("offline_overlay") < order.index("pwa")
    main = c.get("/").get_data(as_text=True)
    assert "offline_overlay" not in main and 'id="omt-ov-box"' not in main


def test_recognizer_asks_for_blocks_and_keeps_line_boxes():
    js = _read("static", "js", "offline_ocr.js")
    assert "{ text: true, blocks: true }" in js and "api.lastLines = linesOf" in js
    assert "bl.paragraphs" in js and "data.lines" in js
    assert len(js.splitlines()) <= 200


def test_overlay_file_is_small_and_does_not_use_innerhtml():
    js = _read("static", "js", "offline_overlay.js")
    assert len(js.splitlines()) <= 200 and "innerHTML" not in js
