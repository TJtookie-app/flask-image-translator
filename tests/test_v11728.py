"""v1.17.28: 結果の写真は、高さが画面の半分に収まる範囲で、横幅いっぱいまで広げる"""
import os

from conftest import ROOT


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 17, 28)


def test_stage_is_sized_by_js_and_css_fills_it():
    js = read("static", "js", "overlay.js")
    assert "function ovSizeStage" in js and "innerHeight * 0.5" in js and "naturalWidth" in js
    assert "ovSizeStage(mode)" in js and "_ovWatch" in js           # 読み込み・大きさの変化・回転のたびに合わせ直す。見張りは1回だけ
    assert len(js.splitlines()) <= 200
    css = read("static", "style.css")
    assert ".ov-view > img { width: 100%" in css and "max-height: 50dvh" in css and "object-fit: contain" in css
