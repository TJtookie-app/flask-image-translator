"""v1.17.13: ダークの結果カードの中を少し濃く、ライトは青緑→緑のボタンと、もっと透けるカード"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _read(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def test_dark_card_inside_is_darker_but_still_glass():
    look = _read("static", "look.css")
    assert "html:not([data-theme=light]) body .rc-box { background-color: rgba(8, 10, 34, .46)" in look
    assert "border-color: rgba(255, 255, 255, .17)" in look            # 縁の明るさ（ガラスの縁）は、そのまま

def test_light_card_is_more_transparent_with_glass_buttons():
    look = _read("static", "look.css")
    assert "rgba(255, 255, 255, .34) !important" in look and "rgba(255, 255, 255, .95) !important" in look
    assert "body .rc-box .rc-btn { background: rgba(255, 255, 255, .5)" in look
    assert "body .rc-box .rc-tag { background: rgba(255, 255, 255, .55)" in look

def test_light_button_gradient_keeps_white_text_readable():
    css = _read("static", "theme.css")
    assert "--btn-grad: linear-gradient(100deg, #1F5A7A, #2D6A72 50%, #2E8368)" in css
    hover = "--btn-grad-hover: linear-gradient(100deg, #184B66, #245A61 50%, #256F59)"
    assert hover in css
    def lum(h):
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    for c in ("#1F5A7A", "#2D6A72", "#2E8368", "#184B66", "#245A61", "#256F59"):
        assert 1.05 / (lum(c) + 0.05) >= 4.5, c
