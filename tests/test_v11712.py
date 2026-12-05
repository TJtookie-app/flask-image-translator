"""v1.17.12: 「…」メニューは上に開く（足りないときは画面を送る）・ライトは緑と桃色のガラス風"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _read(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def test_menu_scrolls_page_before_falling_back_down():
    js = _read("static", "js", "app.js")
    assert "window.scrollBy({ top: top - 12" in js and "behavior: 'instant'" in js
    assert js.index("window.scrollBy") < js.index("menu.classList.add('rc-down')")

def test_light_is_teal_and_peach_with_green_gradient_button():
    css = _read("static", "theme.css")
    assert "rgba(45, 106, 114, .24)" in css and "rgba(240, 150, 120, .32)" in css
    assert "--btn-grad: linear-gradient(100deg, #1F5A7A, #2D6A72 50%, #2E8368)" in css
    def lum(h):
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    assert (1.05) / (lum("#2E8368") + 0.05) >= 4.5          # ボタンの右端でも、白い文字が読める
