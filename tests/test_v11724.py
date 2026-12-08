"""v1.17.24: 読み上げの速さ・声"""
import os
from conftest import ROOT


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_tts_wiring_and_labels():
    sc = _read("templates", "components", "scripts.html")
    assert sc.index("js/media.js") < sc.index("js/tts_settings.js")
    tab = _read("templates", "components", "history_tab.html")
    assert tab.count('data-setting="rate"') == 1 and 'id="set-voice"' in tab and 'id="tts-test"' in tab
    for v in ("slow", "normal", "fast"):
        assert 'data-v="%s"' % v in tab
    st = _read("static", "js", "settings.js")
    assert "rate: ['slow', 'normal', 'fast']" in st and "voices" in st
    md = _read("static", "js", "media.js")
    assert "TTS_RATES" in md and "pickVoice" in md and "u.rate" in md
    assert len(_read("static", "js", "tts_settings.js").splitlines()) <= 200
    ja, en = _read("labels_ja.py"), _read("labels_en.py")
    for k in ("set_tts_rate", "tts_slow", "tts_normal", "tts_fast", "set_tts_voice", "tts_auto", "tts_test", "tts_none"):
        assert "'%s'" % k in ja and "'%s'" % k in en
