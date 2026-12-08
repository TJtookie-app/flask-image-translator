"""v1.17.25: 会話の自動判定（/api/translate-text の pair）・連続会話のスイッチ"""
import json
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def _reply(mp, translator, calls, det, tr="こんにちは"):
    mp.setattr(translator, "_generate", lambda parts, system=None: (calls.append(parts) or json.dumps(
        {"detected_language": det, "source_text": "x", "translation": tr, "pronunciation": ""})))


def test_pair_detects_side_and_asks_for_both_languages(env):
    app, translator, calls, mp = env
    _reply(mp, translator, calls, "English", "駅はどこですか？")
    c = app.test_client(); start(c)
    r = c.post("/api/translate-text", json={"text": "Where is the station?", "pair": ["Japanese", "English"], "prefer": "Japanese"})
    d = r.get_json()
    assert r.status_code == 200 and d["side"] == "B" and d["detected"] == "English" and d["translation"] == "駅はどこですか？"
    p = calls[-1][0]
    assert "either Japanese or English" in p and "assume it is Japanese" in p
    _reply(mp, translator, calls, "Japanese", "Hello")
    assert c.post("/api/translate-text", json={"text": "こんにちは", "pair": ["Japanese", "English"], "prefer": "English"}).get_json()["side"] == "A"


def test_pair_unknown_language_falls_back_to_preferred_side(env):
    app, translator, calls, mp = env
    _reply(mp, translator, calls, "Klingon")
    c = app.test_client(); start(c)
    d = c.post("/api/translate-text", json={"text": "qapla", "pair": ["Japanese", "English"], "prefer": "English"}).get_json()
    assert d["side"] == "B"
    d = c.post("/api/translate-text", json={"text": "qapla", "pair": ["Japanese", "English"]}).get_json()
    assert d["side"] == "A"                                              # prefer が無い・不正なら、A


def test_pair_rejects_bad_input_without_calling_the_ai(env):
    app, translator, calls, mp = env
    c = app.test_client(); start(c)
    for bad in (["Japanese"], ["Japanese", "Japanese"], ["Japanese", "Nope"], "Japanese", [1, 2], []):
        r = c.post("/api/translate-text", json={"text": "hi", "pair": bad})
        assert r.status_code == 400, bad
    assert not calls
    assert c.post("/api/translate-text", json={"text": "", "pair": ["Japanese", "English"]}).status_code == 400


def test_normal_translate_is_unchanged_without_pair(env):
    app, translator, calls, mp = env
    _reply(mp, translator, calls, "English", "やあ")
    c = app.test_client(); start(c)
    r = c.post("/api/translate-text", json={"text": "hi", "source": "English", "target": "Japanese"})
    assert r.status_code == 200 and "either" not in calls[-1][0] and "side" not in r.get_json()


def test_chat_wiring():
    sc = _read("templates", "components", "scripts.html")
    assert sc.index("js/chat_voice.js") < sc.index("js/chat_edit.js") < sc.index("js/chat_auto.js") < sc.index("js/app.js")
    tab = _read("templates", "components", "tabs.html")
    assert 'id="conv-detect"' in tab and 'id="conv-cont"' in tab and tab.count('role="switch"') == 2 and 'id="conv-auto-switch"' in tab   # 手動の交代も残す
    for f in ("chat.js", "chat_voice.js", "chat_auto.js"):
        assert len(_read("static", "js", f).splitlines()) <= 200, f
    assert "function speakAndWait" in _read("static", "js", "media.js")
    ja, en = _read("labels_ja.py"), _read("labels_en.py")
    for k in ("conv_on", "conv_off", "conv_detect", "conv_cont", "conv_detect_note", "conv_cont_note", "conv_detecting", "conv_flip",
              "conv_cont_live", "conv_cont_ended", "conv_cont_silent", "conv_cont_blocked", "conv_cont_limit", "conv_cont_error"):
        assert "'%s'" % k in ja and "'%s'" % k in en, k
