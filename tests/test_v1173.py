"""v1.17.3: はじめの案内（初回に1回）。"""
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_version():
    import app as appmod
    assert appmod.APP_VERSION.startswith("1.17.")


def test_entry_in_settings_and_script_order(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    assert 'id="welcome-open"' in html and "はじめの案内を見る" in html
    assert html.index("js/input_aids.js") < html.index("js/welcome.js")


def test_js_rules():
    t = _read("static", "js", "welcome.js")
    assert len(t.splitlines()) <= 200
    for needle in ("tl_welcome_v1", "standalone", "navigator.webdriver", "UI.install_ios", "setHistFilter('offline')", "aria-modal", "Escape"):
        assert needle in t, needle


def test_not_on_offline_page():
    off = _read("templates", "offline.html")
    assert "welcome.js" not in off


def test_labels():
    import labels_en, labels_ja
    for k in ("wl_title", "wl_install_t", "wl_install_other", "wl_install_note", "wl_offline_t", "wl_offline_p", "wl_offline_btn",
              "wl_net_t", "wl_net_p", "wl_tips_t", "wl_tips_p", "wl_ok", "wl_open"):
        assert labels_ja.LABELS[k] and labels_en.LABELS[k], k
