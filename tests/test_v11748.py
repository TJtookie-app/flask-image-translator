"""v1.17.48: 開き直したときの入力を残す／消す、国ごとの言語の割合。静的な確認。"""
import json
import os
import sys

from app import app, APP_VERSION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.48"


def test_js_rules():
    for f in ("draft.js", "lang_share.js", "start_geo.js", "geo_explore.js", "lang_globe.js", "settings.js"):
        js = _read("static", "js", f)
        assert len(js.splitlines()) <= 200, f
        assert "innerHTML" not in js, f
    for f in ("draft.js", "lang_share.js"):
        assert "geolocation" not in _read("static", "js", f), f      # 位置情報の API は geo_locate.js だけ
    assert "fetch(" not in _read("static", "js", "draft.js")          # 下書きは、サーバーに送らない
    assert "keep: true" in _read("static", "js", "settings.js")       # 既定は「残す」


def test_labels_and_privacy():
    from labels_ja import LABELS as ja
    from labels_en import LABELS as en
    for k in ("set_keep", "ls_title", "ls_note", "privacy_body_13"):
        assert k in ja and k in en, k
    assert "{country}" in ja["ls_title"] and "{country}" in en["ls_title"]
    assert "range(1, 14)" in _read("templates", "privacy.html")


def test_pages_wire_up():
    c = app.test_client()
    html = c.get("/start").get_data(as_text=True)
    assert "lang_share.js" in html and "langshare.css" in html and "lang_share.json" in html
    c.post("/set-display-language", data={"ui_lang": "Japanese"})
    html = c.get("/select-language").get_data(as_text=True)
    assert "lang_share.js" in html and 'data-ls-title="' in html and "lang_share.json" in html
    main = c.get("/").get_data(as_text=True)
    assert 'id="set-keep"' in main and "js/draft.js" in main


def test_share_data():
    d = json.loads(_read("static", "geo", "lang_share.json"))
    assert len(d) >= 200
    assert d["JP"][0][:2] == ["Japanese", 95]
    assert d["CH"][0][0] == "German" and any(r[0] == "French" for r in d["CH"])
    assert any(r[0] == "English" for r in d["IN"])
    from languages import SUPPORTED_LANGUAGES
    for code, rows in d.items():
        assert 1 <= len(rows) <= 8, code
        assert rows == sorted(rows, key=lambda r: (-r[1], -r[2])), code        # 割合の多い順
        for name, pct, off in rows:
            assert 0 < pct <= 100 and off in (0, 1), (code, name)
            assert name in SUPPORTED_LANGUAGES or name.islower() or "_" in name or len(name) <= 3, (code, name)   # アプリの言語名か、CLDR のコード
    assert os.path.getsize(os.path.join(ROOT, "static", "geo", "lang_share.json")) < 40000


def test_build_tool(tmp_path):
    import build_lang_share as b
    x = tmp_path / "s.xml"
    x.write_text("""<supplementalData><territoryInfo>
      <territory type="ZZ" population="1"><languagePopulation type="ja" populationPercent="90" officialStatus="official"/>
        <languagePopulation type="zh_Hant" populationPercent="30"/><languagePopulation type="sr_Latn" populationPercent="20"/>
        <languagePopulation type="sr" populationPercent="25"/><languagePopulation type="xx" populationPercent="0.2"/>
        <languagePopulation type="xy" populationPercent="0.2" officialStatus="official_regional"/></territory>
    </territoryInfo></supplementalData>""", encoding="utf-8")
    out = b.build(str(x))
    assert out["ZZ"] == [["Japanese", 90, 1], ["Chinese (Traditional)", 30, 0], ["Serbian", 25, 0]]    # 文字違いは1つにまとめる。1%未満・地域の公用語は出さない
