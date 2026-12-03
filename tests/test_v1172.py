"""v1.17.2: 入力欄の補助（貼り付け・消去・文字数）。"""
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_version():
    import app as appmod
    assert appmod.APP_VERSION.startswith("1.17.")


def test_template_has_the_aids(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    for i in ("ia-count", "ia-paste", "ia-clear", "ia-msg"):
        assert 'id="%s"' % i in html
    assert "貼り付け" in html and "消去" in html
    assert html.index("js/net_status.js") < html.index("js/input_aids.js")


def test_js_rules():
    t = _read("static", "js", "input_aids.js")
    assert len(t.splitlines()) <= 200
    for needle in ("readText", "setRangeText", "UI.ia_undo", "UI.ia_paste_fail", "UI.ia_cut", "maxlength"):
        assert needle in t, needle


def test_history_reuse_refreshes_the_count():
    assert "dispatchEvent(new Event('input'" in _read("static", "js", "history.js")


def test_labels():
    import labels_en, labels_ja
    for k in ("ia_paste", "ia_clear", "ia_undo", "ia_cleared", "ia_paste_fail", "ia_paste_empty", "ia_cut"):
        assert labels_ja.LABELS[k] and labels_en.LABELS[k], k
    assert "{n}" in labels_ja.LABELS["ia_cut"] and "{n}" in labels_en.LABELS["ia_cut"]
