"""v1.17.18: 結果カードの登場アニメ・ボタンの手応え（なめらかな色・波紋）"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _r(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def test_result_card_animation_is_declared_and_leaves_no_stacking_context():
    css = _r("static", "theme.css")
    for needle in ("@keyframes tl-rise", "@keyframes tl-reveal", ".rc-box:not(.hidden) { animation: tl-rise", ".rc-box:not(.hidden) .rc-out { animation: tl-reveal"):
        assert needle in css, needle
    block = css[css.index("v1.17.18 動きを足す"):css.index("@media (prefers-reduced-motion: reduce) {\n    *, *::before")]
    assert " both" not in block                      # forwards を残すと重ね順が残り、「…」メニューが隠れうる

def test_button_hover_is_smooth_and_ripple_exists():
    css = _r("static", "theme.css"); js = _r("static", "js", "feel.js")
    assert "transition: filter .22s ease" in css and "filter: brightness(.88)" in css
    assert ".tl-rip" in css and "tl-rip" in js and "prefers-reduced-motion" in js
    assert "tl-rip" in js and "pointerdown" in js

def test_reduced_motion_still_disables_all():
    css = _r("static", "theme.css")
    assert "*, *::before, *::after { animation: none !important; transition: none !important;" in css
