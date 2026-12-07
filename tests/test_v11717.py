"""v1.17.17: ダークの一番後ろの背景を、青を減らした暗い紫寄りに（案C）"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def test_dark_background_is_darker_purple():
    css = open(os.path.join(ROOT, "static", "theme.css"), encoding="utf-8").read()
    assert "linear-gradient(160deg, #0E0828, #05060C 60%)" in css
    assert "#120E3A" not in css                                   # 前の青みの強い色は残さない
    assert "html[data-theme=light]:not([data-contrast=high]) body::before" in css   # ライトは変更なし
