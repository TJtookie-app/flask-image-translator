"""v1.17.11: 左の線を消す・ダークの青紫グラデーション背景・ガラス風・ボタンのグラデーション"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

def _read(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def test_result_card_left_bar_is_gone():
    look = _read("static", "look.css")
    assert ".rc-box::before" not in look and "width: 3px" not in look.split("操作の手ごたえ")[0]
    assert 'class="rc-box ' in _read("templates", "components", "result.html")

def test_dark_background_is_a_deeper_purple_gradient_and_fixed():
    css = _read("static", "theme.css")
    assert "body::before" in css and "position: fixed" in css
    assert "#0E0828" in css and "rgba(112, 62, 205, .26)" in css and "rgba(85, 40, 165, .18)" in css
    assert ":not([data-contrast=high]) body::before" in css          # 高コントラストでは出さない
    assert "--bg: #070B16" in css                                    # 文字の読みやすさの土台は、そのまま

def test_button_gradient_dark_only():
    css = _read("static", "theme.css")
    assert "--btn-grad: linear-gradient(90deg, #5A55E0, #7B3FE0)" in css
    assert re.search(r"--btn: #2D6A72;[^\n]*--btn-grad: linear-gradient\(100deg, #1F5A7A, #2D6A72 50%, #2E8368\)", css)     # v1.17.12: ライトは緑のグラデーション
    assert "--btn: #5D64E0" in css                                      # ボタンの土台色は、そのまま

def test_glass_tokens_and_cards():
    css = _read("static", "theme.css"); look = _read("static", "look.css")
    assert "--glass: rgba(22, 18, 60, .6)" in css and "--glass-line: rgba(255, 255, 255, .16)" in css
    assert "rgba(8, 10, 34, .46)" in look and "rgba(255, 255, 255, .34) !important" in look
    assert "backdrop-filter" not in look      # カードの入れ子のぼかしは使わない（メニューの背景が取れなくなるため）

def test_text_stays_readable_on_the_card_and_buttons():
    def lum(h):
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    ratio = lambda a, b: (max(lum(a), lum(b)) + 0.05) / (min(lum(a), lum(b)) + 0.05)
    assert ratio("#FFFFFF", "#5A55E0") >= 4.5 and ratio("#FFFFFF", "#7B3FE0") >= 4.5     # ボタンの白い文字
    assert ratio("#D7DCEA", "#0E0828") >= 10                                             # 背景の最も明るい紫の上の本文

def test_main_panel_is_translucent_so_the_glow_shows():
    look = _read("static", "look.css")
    assert "body .max-w-xl.bg-slate-900 { background-color: rgba(13, 20, 36, .58)" in look
    assert "rgba(251, 249, 244, .62) !important" in look
    assert ":not([data-contrast=high]) body .max-w-xl" in look      # 高コントラストでは不透明のまま
