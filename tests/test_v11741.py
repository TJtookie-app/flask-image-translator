"""v1.17.41: 検索できる選択リストを、会話・イヤホン・用語集・通貨にも。白いスクロールバーを配色に合わせる。静的な確認。動きは tests/e2e_v11741.py。"""
import os

from app import app, APP_VERSION
from conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.46"


def test_combo_js_still_within_rules():
    js = _read("static", "js", "combo_select.js")
    assert len(js.splitlines()) <= 200 and "innerHTML" not in js
    assert "cs-head" in js and "cs-sep" in js and "MutationObserver" in js and "csStop" in js


def test_selects_wired():
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    for sid in ("conv-lang-A", "conv-lang-B", "ear-from", "ear-to", "gl-to", "money-home", "money-from", "money-to"):
        i = html.index('id="%s"' % sid)
        assert "data-cs-placeholder=" in html[i:i + 400], sid
    assert "data-cs-stop" in html[html.index('id="conv-lang-A"'):][:400]
    assert "ComboSelect.attach(sel)" in _read("static", "js", "history.js") and "ComboSelect.attach(sel)" in _read("static", "js", "money_where.js")
    assert "o.dataset.search" in _read("static", "js", "history.js")


def test_scrollbar_css():
    css = _read("static", "scrollbar.css")
    assert "scrollbar-color" in css and "var(--text4)" in css and "overflow-y-auto" in css
    c = app.test_client(); start(c, "Japanese")
    for path in ("/", "/offline"):
        assert "scrollbar.css" in c.get(path).get_data(as_text=True), path
    assert "scrollbar.css" in c.get("/sw.js").get_data(as_text=True)
