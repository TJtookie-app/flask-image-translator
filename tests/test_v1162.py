"""v1.16.2: 「オフライン」タブに、オフライン用に保存したデータの合計（と言語パックごと）を出す。"""
import os

from conftest import ROOT, start


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 16, 2)
    for k in ("omt_total", "omt_total_parts", "omt_total_none", "omt_row_size"):
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k
    for k, ph in (("omt_total", "{n}"), ("omt_row_size", "{n}"), ("omt_total_parts", "{a}")):
        assert ph in labels_ja.LABELS[k] and ph in labels_en.LABELS[k], k
    for ph in ("{b}", "{c}"):
        assert ph in labels_ja.LABELS["omt_total_parts"] and ph in labels_en.LABELS["omt_total_parts"]


def test_size_js_reads_sizes_without_creating_databases_or_caches():
    js = _read("static", "js", "offline_size.js")
    assert "innerHTML" not in js and len(js.splitlines()) <= 200
    for needle in ("transformers-cache", "tookie-omt", "content-length", "getReader", "keyval-store",
                   "onupgradeneeded", "transaction.abort", "caches.keys()", "@tesseract.js-data"):
        assert needle in js, needle
    assert "blob()" not in js and "arrayBuffer()" not in js     # 100MB超のファイルを丸ごと読み込まない


def test_template_has_total_box_and_row_sizes(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    for needle in ('id="offline-total"', 'id="offline-parts"', 'id="offline-storage"'):
        assert needle in html, needle
    assert html.count('class="omt-size ') == 25               # 言語パックの行ごとに1つ
    assert html.index('id="offline-total"') < html.index('id="omt-card"')
    for page in ("/", "/offline"):
        h = c.get(page).get_data(as_text=True)
        assert h.index("js/offline_info.js") < h.index("js/offline_size.js"), page


def test_model_id_is_exposed_by_offline_mt():
    assert "modelOf:" in _read("static", "js", "offline_mt.js")
    js = _read("static", "js", "offline_info.js")
    assert "OfflineSize.measure()" in js and "UI.omt_total" in js and "omt-size" in js and "innerHTML" not in js
