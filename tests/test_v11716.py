"""v1.17.16: 「もっと見る」は矢印だけ（文字なし）。レート行は折り返さない"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _r(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def test_more_button_is_an_arrow_not_text():
    js = _r("static", "js", "money_view.js")
    assert "more.textContent" not in js and "fa-chevron-right" in js
    assert "more.setAttribute('aria-label', lab)" in js          # 読み上げ用の名前は残す
    assert "money-more" in _r("templates", "components", "money_tab.html")
    css = _r("static", "style.css")
    assert ".money-more[aria-expanded=true] i { transform: rotate(-90deg)" in css

def test_rate_does_not_wrap():
    assert "money-rate" in _r("static", "js", "money_view.js")
    assert ".money-rate { flex: 0 0 auto; white-space: nowrap;" in _r("static", "style.css")
    assert len(_r("static", "js", "money_view.js").splitlines()) <= 200
