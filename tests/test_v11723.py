"""v1.17.23: 文章チェック（/api/check-text）"""
import json
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def _reply(mp, translator, calls, obj):
    mp.setattr(translator, "_generate", lambda parts, system=None: (calls.append((parts, system)) or (obj if isinstance(obj, str) else json.dumps(obj))))


def test_check_returns_corrected_notes_and_does_not_translate(env):
    app, translator, calls, mp = env
    _reply(mp, translator, calls, {"corrected": "I went to school yesterday.", "notes": ["goed → went", "yesterday を追加しない"]})
    c = app.test_client(); start(c, "Japanese")
    r = c.post("/api/check-text", json={"text": "I goed to school yesterday"})
    d = r.get_json()
    assert r.status_code == 200 and d["corrected"] == "I went to school yesterday." and d["changed"] is True and len(d["notes"]) == 2
    prompt, system = calls[-1][0][0], calls[-1][1]
    assert "do not translate" in prompt.lower() and "Japanese" in prompt          # 直した点は画面の言語で
    assert "I goed to school yesterday" in prompt and "proofreader" in system
    assert len(calls) == 1


def test_check_unchanged_has_no_notes(env):
    app, translator, calls, mp = env
    _reply(mp, translator, calls, {"corrected": "Hello there.", "notes": ["なにか"]})
    c = app.test_client(); start(c)
    d = c.post("/api/check-text", json={"text": "Hello there."}).get_json()
    assert d["changed"] is False and d["notes"] == []


def test_check_limits_and_bad_replies(env):
    app, translator, calls, mp = env
    c = app.test_client(); start(c)
    assert c.post("/api/check-text", json={"text": "a"}).status_code == 400
    assert c.post("/api/check-text", json={"text": "x" * 5001}).status_code == 400
    assert c.post("/api/check-text", data="not json").status_code == 400
    assert not calls                                                   # 弾くときは AI を呼ばない
    for bad in ('{"corrected": ""}', "[]", '{"corrected": "' + "z" * 400 + '"}', "not json at all"):
        _reply(mp, translator, calls, bad)
        r = c.post("/api/check-text", json={"text": "hello wrold"})
        assert r.status_code != 200, bad                                # 空・書き直されすぎ・壊れた返事は、置き換えに使わない


def test_check_notes_are_tolerant_and_capped(env):
    app, translator, calls, mp = env
    c = app.test_client(); start(c)
    _reply(mp, translator, calls, {"corrected": "Hello world", "notes": ["1", "2", "3", "4", "5", "6", ""]})
    assert len(c.post("/api/check-text", json={"text": "Hello wrold"}).get_json()["notes"]) == 5
    _reply(mp, translator, calls, {"corrected": "Hello world", "notes": "oops"})
    d = c.post("/api/check-text", json={"text": "Hello wrold"}).get_json()
    assert d["notes"] == [] and d["corrected"] == "Hello world"


def test_check_wiring():
    sc = _read("templates", "components", "scripts.html")
    assert sc.index("input_aids.js") < sc.index("text_check.js") < sc.index("welcome.js")
    assert 'id="ck-open"' in _read("templates", "components", "tabs.html")
    js = _read("static", "js", "text_check.js")
    assert "/api/check-text" in js and len(js.splitlines()) <= 200
    ja, en = _read("labels_ja.py"), _read("labels_en.py")
    for k in ("ck_btn", "ck_title", "ck_loading", "ck_none", "ck_notes", "ck_run", "ck_apply", "ck_close"):
        assert "'%s'" % k in ja and "'%s'" % k in en
