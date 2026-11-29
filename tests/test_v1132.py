"""v1.13.2: 圏外での音声入力の案内（/offline の折りたたみ案内、圏外で「音声」タブのマイクを押したときの文言）。"""
import os

from conftest import ROOT, start

KEYS = ["omt_voice_title", "omt_voice_1", "omt_voice_2", "omt_voice_3", "voice_offline"]


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 13, 2)
    for k in KEYS:
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k


def test_offline_page_has_the_voice_guide_and_main_page_does_not(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    off = c.get("/offline").get_data(as_text=True)
    assert 'id="omt-voice"' in off and "声で入力するには" in off
    assert 'id="omt-voice"' not in c.get("/").get_data(as_text=True)


def test_mic_checks_offline_before_starting_and_handles_network_error():
    js = _read("static", "js", "media.js")
    assert "navigator.onLine === false" in js and "UI.voice_offline" in js
    assert "event.error === 'network'" in js
    assert js.index("navigator.onLine === false") < js.index("recognition = new SR()")
    assert len(js.splitlines()) <= 200
