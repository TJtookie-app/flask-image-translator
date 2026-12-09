"""v1.17.29: 作業中（カメラ・ライブ・翻訳の送信中）は、オフライン画面へ自動で移らない。サーバー待ち（黄色）だけではオフラインにしない"""
import os

import labels_en
import labels_ja
from conftest import ROOT


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 17, 29)


def test_net_status_is_busy_aware():
    js = read("static", "js/net_status.js")
    for needle in ("function busy()", "cam-full", "typeof Live !== 'undefined'", "Live.isOn", "submitUntil", "inflight", "function finishMove", "await probe()",
                   "function goOffline", "manualToast", "UI.net_go_offline", "net_desc_waking", "WAKE_MAX = 60"):
        assert needle in js, needle
    assert "healthz" in js and len(js.splitlines()) <= 200
    # 今までの約束は残っている
    for needle in ("MOVE_MS = 3000", "location.assign('/offline')", "caches.match('/offline'", "tl_draft_v1", "window.NetStatus"):
        assert needle in js, needle


def test_labels_for_the_manual_move():
    for L in (labels_ja.LABELS, labels_en.LABELS):
        assert L["net_manual"] and L["net_go_offline"]
    assert "自動では移動しません" in labels_ja.LABELS["net_manual"]
    assert set(labels_ja.LABELS) == set(labels_en.LABELS)
