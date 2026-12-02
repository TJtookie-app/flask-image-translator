"""v1.17.0: 結果のボタンに文字を付け、「大きく表示」を外に出す。逆翻訳で確認。"""
import os

from conftest import ROOT, start


def post_text(c, text="こんにちは"):
    return c.post("/", data={"mode": "text", "direct_text": text})


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_version():
    import app as appmod
    assert appmod.APP_VERSION.startswith("1.17.")


def test_result_buttons_have_captions(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = post_text(c).get_data(as_text=True)
    outer = html.split('<div class="rc-menu hidden"')[0]
    for cap in ("読み上げ", "大きく表示", "コピー"):
        assert '<span class="rc-cap">%s</span>' % cap in outer
    assert "showBigResult('text')" in outer
    menu = html.split('<div class="rc-menu hidden"')[1]
    assert "backTranslate('text'" in menu and "showBigResult" not in menu
    assert 'id="back-text"' in html


def test_local_card_has_big_button():
    t = _read("templates", "components", "tabs.html")
    assert 'data-local="big"' in t
    assert "dataset.local === 'big'" in _read("static", "js", "offline_text.js")


def test_backtranslate_js_and_labels():
    t = _read("static", "js", "backtranslate.js")
    assert "async function backTranslate" in t and "/api/translate-text" in t and len(t.splitlines()) <= 200
    s = _read("templates", "components", "scripts.html")
    assert s.index("js/assist.js") < s.index("js/backtranslate.js")
    import labels_en, labels_ja
    for k in ("back_btn", "back_title", "back_loading"):
        assert labels_ja.LABELS[k] and labels_en.LABELS[k]


def test_big_screen_keeps_the_screen_awake():
    d = _read("static", "js", "display.js")
    assert "wakeLock" in d and "release()" in d
