"""v1.16.1: 設定の中のオフライン翻訳を、専用の「オフライン」タブ（hf-offline）に移した。"""
import os
import re

from conftest import ROOT, start


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 16, 1)
    for k in ("filter_offline", "omt_link", "omt_storage", "omt_storage_of"):
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k
    assert "{n}" in labels_ja.LABELS["omt_storage"] and "{n}" in labels_en.LABELS["omt_storage"]
    assert "{q}" in labels_ja.LABELS["omt_storage_of"] and "{q}" in labels_en.LABELS["omt_storage_of"]


def test_messages_point_to_the_offline_tab_not_settings():
    import labels_en
    import labels_ja
    for k in ("ot_need", "ot_err", "lo_msg_nomodel", "lo_msg_failed", "ocr_need"):
        assert "「オフライン」タブ" in labels_ja.LABELS[k], k
    for k in ("ot_need", "ot_err", "lo_msg_nomodel", "lo_msg_failed"):
        assert '"Offline" tab' in labels_en.LABELS[k], k
        assert "prototype" not in labels_en.LABELS[k], k


def test_chip_comes_right_after_settings_and_card_is_in_its_own_section(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    row = html[html.index('id="hist-chips"'):]
    row = row[:row.index('id="hist-arrow-r"')]
    chips = re.findall(r'<button type="button" id="hf-(\w+)"', row)
    assert chips[:2] == ["settings", "offline"]
    sec = html[html.index('id="offline-section"'):]
    sec = sec[:sec.index('id="trash-section"')]
    for needle in ('id="omt-card"', 'id="omt-add"', 'id="set-tm"', 'id="omt-diag"', 'id="offline-storage"'):
        assert needle in sec, needle
    settings = html[html.index('id="settings-section"'):]
    assert 'id="omt-card"' not in settings and "setHistFilter('offline')" in settings
    off = c.get("/offline").get_data(as_text=True)
    assert 'id="offline-section"' in off and "js/offline_info.js?v=" in off


def test_history_js_wires_the_offline_section():
    js = _read("static", "js", "history.js")
    for needle in ("'offline'", "offline-section", "isOff", "showOfflineInfo"):
        assert needle in js, needle
    assert "offline: ['fa-download', 'filter_offline']" in _read("static", "js", "page_title.js")
    assert "setHistFilter('offline')" in _read("static", "js", "offline_mt_tab.js")


def test_offline_info_js_is_safe_and_short():
    js = _read("static", "js", "offline_info.js")
    assert "innerHTML" not in js and len(js.splitlines()) <= 200
    for needle in ("navigator.storage.estimate", "textContent", "omt-changed", "UI.omt_storage"):
        assert needle in js, needle
