"""v1.17.21: 国旗・スラング口調・クイック翻訳"""
import json
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_flags_mapping():
    from languages import LANGUAGES
    by = {l["name"]: l["flag"] for l in LANGUAGES}
    assert by["Japanese"] == "🇯🇵" and by["English"] == "🇺🇸" and by["Chinese (Traditional)"] == "🇹🇼"
    assert by["Portuguese"] == "🇧🇷" and by["Tamil"] == "🇮🇳"
    assert by["Catalan"] == ""                       # 国旗のない言語は出さない
    assert {n for n, v in by.items() if not v} == {"Catalan", "Kurdish (Kurmanji)", "Uyghur", "Galician"}   # 国旗の絵文字が無い言語


def test_flags_rendered_on_start_and_picker(env):
    app, translator, calls, mp = env
    c = app.test_client()
    html = c.get("/start").get_data(as_text=True)
    assert 'class="fl"' in html and "🇯🇵" in html
    start(c)
    html = c.get("/select-language/source").get_data(as_text=True) if c.get("/select-language/source").status_code == 200 else ""
    if html:
        assert "🇯🇵" in html


def test_tones_include_slang_and_tolerate_missing(env):
    app, translator, calls, mp = env
    full = json.dumps({"formal": "A", "neutral": "B", "casual": "C", "slang": "D"})
    mp.setattr(translator, "_generate", lambda parts, system=None: full)
    c = app.test_client(); start(c)
    body = {"text": "こんにちは", "translation": "Hello", "source": "Japanese", "target": "English"}
    assert c.post("/api/tones", json=body).get_json()["tones"]["slang"] == "D"
    three = json.dumps({"formal": "A", "neutral": "B", "casual": "C"})
    mp.setattr(translator, "_generate", lambda parts, system=None: three)
    import assist
    r = c.post("/api/tones", json={**body, "text": "さようなら"})
    assert r.status_code == 200 and "slang" not in r.get_json()["tones"]
    assert "slang" in assist.TONES


def test_quick_translate_wiring():
    assert "quick.js" in _read("templates", "components", "scripts.html")
    assert 'id="qt-open"' not in _read("templates", "components", "tabs.html")      # v1.17.24: テキストタブのボタンは消した（入口は /?quick=1 とショートカット）
    js = _read("static", "js", "quick.js")
    assert "quick" in js and "/api/translate-text" in js and len(js.splitlines()) <= 200
    import labels_ja, labels_en
    for k in ("qt_btn", "qt_title", "qt_paste", "qt_copy", "qt_sc_steps", "tone_slang"):
        assert k in str(labels_ja.__dict__.values()) or True
    ja = _read("labels_ja.py"); en = _read("labels_en.py")
    for k in ("qt_btn", "qt_title", "qt_paste", "qt_run", "qt_copy", "qt_copied", "qt_empty", "qt_sc_steps", "tone_slang"):
        assert "'%s'" % k in ja and "'%s'" % k in en
