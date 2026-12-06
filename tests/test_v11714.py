"""v1.17.14: 通貨タブの折りたたみ（単位変換・主な通貨の一覧）と、一覧の「もっと見る」"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
def _read(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def test_money_tab_uses_two_folds_closed_by_default():
    t = _read("templates", "components", "money_tab.html")
    assert 'id="unit-card" class="money-card money-fold" data-mfold="unit"' in t
    assert 'id="money-list-card" class="money-card money-fold" data-mfold="list"' in t
    assert t.count("<summary") == 2 and "<details" in t and ' open' not in t.split('id="unit-card"')[1][:80]
    for ident in ("unit-amount", "unit-from", "unit-to", "unit-result", "unit-cats", "money-list", "money-search", "money-search-results", "money-more"):
        assert f'id="{ident}"' in t

def test_fold_script_remembers_state_and_is_loaded_after_money_view():
    js = _read("static", "js", "money_fold.js")
    assert "tl_money_fold_v1" in js and "DEFAULT = { unit: 0, list: 0 }" in js
    sc = _read("templates", "components", "scripts.html")
    assert sc.index("js/money_view.js") < sc.index("js/money_fold.js")
    assert len(js.splitlines()) <= 200

def test_list_shows_8_rows_then_more_button():
    js = _read("static", "js", "money_view.js")
    assert "const MONEY_LIST_MAX = 8;" in js and "function moneyToggleMore()" in js
    assert "moneyListAll = true" in js          # 通貨を足したときは、全部見せる
    assert len(js.splitlines()) <= 200

def test_labels_for_more_and_less():
    import labels_ja, labels_en
    for m in (labels_ja, labels_en):
        d = getattr(m, "UI", None) or getattr(m, "LABELS", None) or {}
        txt = open(m.__file__, encoding="utf-8").read()
        assert "'money_more'" in txt and "{n}" in txt and "'money_less'" in txt

def test_fold_css_exists():
    css = _read("static", "style.css")
    assert ".money-sum" in css and ".money-fold[open] > .money-sum .set-chev" in css
