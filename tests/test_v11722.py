"""v1.17.22: 翻訳スタイルに「スラング」"""
import os
from conftest import ROOT


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_slang_style_reaches_every_prompt(env):
    app, translator, calls, _ = env
    translator.translate_text("hi", "English", "Japanese", formality="slang")
    p = calls[-1][0][0]
    assert "social media" in p and "no insults" in p.lower()
    assert translator.clean_formality("slang") == "slang" and translator.clean_formality("nope") == "auto"
    translator.translate_text("hi", "English", "Japanese", formality="auto")
    assert "social media" not in calls[-1][0][0]


def test_slang_style_api_and_settings(env):
    app, translator, calls, _ = env
    from conftest import start
    c = app.test_client(); start(c)
    r = c.post("/api/translate-text", json={"text": "hi", "source": "English", "target": "Japanese", "formality": "slang"})
    assert r.status_code == 200 and "social media" in calls[-1][0][0]
    assert "'slang'" in _read("static", "js", "settings.js")
    assert 'data-v="slang"' in _read("templates", "components", "history_tab.html")
    assert "'formality_slang': 'スラング'" in _read("labels_ja.py") and "'formality_slang': 'Slang'" in _read("labels_en.py")
