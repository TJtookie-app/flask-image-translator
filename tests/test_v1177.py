"""v1.17.7: 設定の折りたたみ／アクセント色をテーマの変数に／チップは横スライド（v1.17.5 と同じに戻した）"""
import os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()

def test_settings_groups_are_foldable_details():
    html = _read("templates", "components", "history_tab.html")
    for key in ("translate", "display", "data"):
        assert 'data-fold="%s"' % key in html
    assert html.count("<details class=\"set-group\"") == 3 and html.count('class="set-sum"') == 3
    assert 'data-fold="translate" open' in html and 'data-fold="display" open' not in html   # 初めは「翻訳」だけ開く
    # 中身の部品は、そのまま残っている
    for needle in ('id="set-pron"', 'data-setting="formality"', 'data-setting="fs"', 'data-setting="theme"', 'id="set-contrast"', 'id="data-section"', 'id="app-version"'):
        assert needle in html, needle

def test_fold_script_is_loaded_after_welcome():
    sc = _read("templates", "components", "scripts.html")
    assert sc.index("js/welcome.js") < sc.index("js/settings_fold.js")
    js = _read("static", "js", "settings_fold.js")
    assert "tl_set_fold_v1" in js and "data-remind" in js and "install-box" in js

def test_chips_scroll_sideways_again():
    css = _read("static", "style.css")
    rule = css.split(".hist-chips {", 1)[1].split("}", 1)[0]
    assert "flex-wrap: nowrap" in rule and "overflow-x: auto" in rule
    assert "min-height: 2.75rem" in css.split(".hist-chip {", 1)[1].split("}", 1)[0]     # 押す高さは 44px のまま

def test_new_components_use_theme_colors_not_fixed_ones():
    css = _read("static", "style.css")
    for sel in (".wl-box", ".wl-ok", ".wl-link", ".wl-ic", ".net-toast", ".net-toast-btn", ".ia-undo", ".as-tag"):
        rule = css.split(sel + " {", 1)[1].split("}", 1)[0]
        for fixed in ("#4f46e5", "#0f766e", "#a5b4fc", "#c7d2fe", "#1e1b4b", "#0f172a"):
            assert fixed not in rule, (sel, fixed)
    assert "#0f766e" not in css and "#3730a3" not in css
    assert "var(--btn)" in css.split(".wl-ok {", 1)[1].split("}", 1)[0]
