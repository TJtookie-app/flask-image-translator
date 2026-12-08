"""v1.17.19: 結果があるときの⇄は、通信なしで入力と結果を入れ替える。入力中の候補（suggest.js）"""
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def _langs(c, source, target):
    with c.session_transaction() as s:
        s["source_lang"], s["target_lang"] = source, target


def _swap(c, **kw):
    data = {"src": "こんにちは", "out": "Hello", "src_lang": "Japanese", "tgt": "English"}
    data.update(kw)
    return c.post("/swap-result", data=data)


def test_swap_result_swaps_without_calling_ai(env):
    app, _t, calls, _m = env
    c = app.test_client(); start(c, "Japanese"); _langs(c, "Japanese", "English")
    r = _swap(c)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and calls == []                      # AI を呼ばない
    with c.session_transaction() as s:
        assert (s["source_lang"], s["target_lang"]) == ("English", "Japanese")
    assert ">Hello</textarea>" in html.replace("\n", "") or "Hello</textarea>" in html   # 入力欄は訳文に
    assert 'id="resultText-text"' in html and "こんにちは</div>" in html            # 結果は元の文に
    assert '"swapped": true' in html or '"swapped":true' in html
    assert "const SWAPPED = true" in html


def test_swap_result_from_auto_uses_the_detected_language(env):
    app, _t, calls, _m = env
    c = app.test_client(); start(c, "Japanese"); _langs(c, "Auto", "English")
    _swap(c)
    with c.session_transaction() as s:
        assert (s["source_lang"], s["target_lang"]) == ("English", "Japanese")
    assert calls == []


def test_swap_result_falls_back_to_plain_swap_when_it_does_not_match(env):
    app, _t, calls, _m = env
    c = app.test_client(); start(c, "Japanese"); _langs(c, "Japanese", "English")
    for bad in ({"tgt": "French"}, {"src": ""}, {"out": ""}, {"src_lang": "English"}, {"src_lang": "Nope"}, {"src": "x" * 6000}):
        _langs(c, "Japanese", "English")
        r = _swap(c, **bad)
        assert r.status_code == 302                                   # 従来どおり、言語だけ入れ替えて戻る
        with c.session_transaction() as s:
            assert (s["source_lang"], s["target_lang"]) == ("English", "Japanese")
    _langs(c, "Korean", "English")                                   # 翻訳元が、結果の言語と違う
    assert _swap(c).status_code == 302
    assert calls == []


def test_swap_result_escapes_text(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese"); _langs(c, "Japanese", "English")
    html = _swap(c, src="<script>alert(1)</script>", out="<b>x</b>").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html.split("</head>")[-1].split("const UI")[0]
    assert "&lt;b&gt;x&lt;/b&gt;" in html


def test_swap_form_and_scripts_are_wired():
    assert 'data-instant="' in _read("templates", "components", "header.html")
    sc = _read("templates", "components", "scripts.html")
    assert sc.index("input_aids.js") < sc.index("suggest.js") < sc.index("swap_result.js")
    assert "sg-box" in _read("templates", "components", "tabs.html")
    for f in ("suggest.js", "swap_result.js"):
        assert len(_read("static", "js", f).splitlines()) <= 200


def test_suggest_does_not_call_the_server_ai():
    js = _read("static", "js", "suggest.js")
    assert "/api/" not in js and "translate" not in js.lower().replace("translations", "")
    assert "/static/phrasebook/" in js
