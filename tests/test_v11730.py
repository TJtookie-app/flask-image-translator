"""v1.17.30: イヤホンモード（相手の話を聞き取る → AI で訳す → イヤホンから声で流す。返事は大きく表示）"""
import os

import labels_en
import labels_ja
from conftest import ROOT, start


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


KEYS = ("ear_open", "ear_title", "ear_from", "ear_to", "ear_swap", "ear_idle", "ear_start", "ear_stop", "ear_ended", "ear_listening",
        "ear_translating", "ear_speaking", "ear_speak", "ear_log", "ear_note", "ear_reply_ph", "ear_reply_btn", "ear_blocked",
        "ear_silent", "ear_limit", "ear_bg")


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 17, 30)


def test_labels_ja_en():
    ja, en = labels_ja.LABELS, labels_en.LABELS
    for k in KEYS:
        assert k in ja and k in en and ja[k] and en[k], k


def test_script_is_small_and_ordered():
    js = read("static", "js/earphone.js")
    assert len(js.splitlines()) <= 200
    for needle in ("convTranslate(", "speakAndWait(", "showBig(", "EAR_MAX_TURNS", "EAR_MAX_SILENT", "visibilitychange",
                   "wakeLock", "addHistory(", "tl_ear_v1", "not-allowed", "r.continuous = false"):
        assert needle in js, needle
    sc = read("templates", "components/scripts.html")
    assert sc.index("js/chat_auto.js") < sc.index("js/earphone.js") < sc.index("js/app.js")


def test_page_has_entry_and_panel(env):
    app, translator, calls, mp = env
    c = app.test_client(); start(c)
    html = c.get("/").get_data(as_text=True)
    for needle in ('id="ear-open"', 'id="ear-panel"', 'id="ear-from"', 'id="ear-to"', 'id="ear-start"', 'id="ear-speak"', 'id="ear-reply"', "js/earphone.js"):
        assert needle in html, needle
    # 下のタブ(40)より上、大きく表示(60)より下
    css = read("static", "style.css")
    assert ".ear-panel { position: fixed; inset: 0; z-index: 50;" in css
