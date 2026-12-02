"""v1.17.1: つながり具合の表示・自動でオフライン画面へ・オンライン復帰・オフライン優先をすべて既定 OFF に。"""
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_version():
    import app as appmod
    assert appmod.APP_VERSION.startswith("1.17.")


def test_pill_in_header_and_offline_page(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    assert 'id="net-pill"' in html and 'data-state="online"' in html and 'id="net-toast"' in html
    off = c.get("/offline").get_data(as_text=True)
    assert 'id="net-pill"' in off and 'data-state="offline"' in off
    for page in (html, off):
        assert page.index("js/net_status.js") < page.index("js/pwa.js")


def test_net_status_js_rules():
    t = _read("static", "js", "net_status.js")
    assert len(t.splitlines()) <= 200
    for needle in ("MOVE_MS = 3000", "/healthz", "location.assign('/offline')", "caches.match('/offline'", "tl_draft_v1", "WAKE_MAX", "window.NetStatus"):
        assert needle in t, needle
    assert "navigator.onLine === false" in t


def test_pwa_banner_defers_to_net_status():
    assert "!window.NetStatus" in _read("static", "js", "pwa.js")


def test_all_offline_first_options_default_off_and_old_values_ignored():
    s = _read("static", "js", "settings.js")
    assert "ofFb: false, ofMem: false, ofShort: false, ofPriv: false, ofVer: 2" in s
    assert "saved.ofVer === 2" in s


def test_manual_fallback_button():
    t = _read("static", "js", "offline_first.js")
    assert "fb-btn" in t and "UI.of_fb_btn" in t and "loadSettings().ofFb" in t


def test_labels():
    import labels_en, labels_ja
    for k in ("net_online", "net_offline", "net_waking", "net_desc_online", "net_desc_offline", "net_desc_waking",
              "net_moving", "net_cancel", "net_no_page", "net_back_toast", "net_back_go", "of_fb_btn"):
        assert labels_ja.LABELS[k] and labels_en.LABELS[k], k
    assert "{n}" in labels_ja.LABELS["net_moving"] and "{n}" in labels_en.LABELS["net_moving"]


def test_error_page_still_shows_error_for_manual_button(env):
    app, translator, calls, mp = env

    def boom(parts, system=None):
        raise translator.TranslationError("err_failed")
    mp.setattr(translator, "_generate", boom)
    c = app.test_client(); start(c, "Japanese")
    html = c.post("/", data={"mode": "text", "direct_text": "Hello"}).get_data(as_text=True)
    assert 'data-error-key="err_failed"' in html
