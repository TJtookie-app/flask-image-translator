"""v1.17.40: フレーズ集の言語を、検索できる選択リスト（検索欄＋▼）に。静的な確認。動きは tests/e2e_v11740.py。"""
import os

from app import app, APP_VERSION
from conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.47"


def test_combo_js_rules():
    js = _read("static", "js", "combo_select.js")
    assert len(js.splitlines()) <= 200 and "innerHTML" not in js
    assert "aria-expanded" in js and "role', 'combobox'" in js and "role', 'listbox'" in js
    assert "dispatchEvent(new Event('change'" in js                       # 元の select の change を送る（元のコードが、そのまま動く）


def test_wiring():
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    assert "combo.css" in html and 'data-cs-placeholder="' in html and 'data-cs-empty="' in html
    assert html.index("js/combo_select.js") < html.index("js/phrasebook.js")
    pb = _read("static", "js", "phrasebook.js")
    assert "ComboSelect.attach(sel)" in pb and "dataset.search" in pb
    sw = c.get("/sw.js").get_data(as_text=True)
    assert "combo_select.js" in sw and "combo.css" in sw


def test_css_uses_theme_variables():
    css = _read("static", "combo.css")
    for v in ("var(--card2)", "var(--text)", "var(--line2)", "var(--accent-soft)"):
        assert v in css, v


def test_offline_page_also_has_it():
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/offline").get_data(as_text=True)
    assert "combo.css" in html and html.index("js/combo_select.js") < html.index("js/phrasebook.js")
