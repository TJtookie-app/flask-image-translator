"""v1.16.5: オフライン優先（端末で訳す設定）。"""
import os
import re

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_version():
    import app as appmod
    assert appmod.APP_VERSION.startswith(("1.16.", "1.17."))


def test_settings_defaults_in_js():
    s = _read("static", "js", "settings.js")
    assert "ofFb: false, ofMem: false, ofShort: false, ofPriv: false" in s   # v1.17.1 で、すべて既定 OFF に
    for k in ("ofFb", "ofMem", "ofShort", "ofPriv"):
        assert k in s


def test_offline_first_js_rules():
    t = _read("static", "js", "offline_first.js")
    assert len(t.splitlines()) <= 200
    assert "SHORT_MAX = 100" in t
    for k in ("err_busy", "err_daily", "err_rate", "err_timeout", "err_connection", "err_failed"):
        assert k in t
    assert "forceOnline" in t and "requestSubmit" in t


def test_script_loaded_after_offline_text():
    for name in ("scripts.html",):
        h = _read("templates", "components", name)
        assert h.index("js/offline_text.js") < h.index("js/offline_first.js") < h.index("js/pwa.js")


def test_template_pieces():
    tabs = _read("templates", "components", "tabs.html")
    assert 'id="local-redo"' in tabs
    hist = _read("templates", "components", "history_tab.html")
    for i in ("set-of-fb", "set-of-mem", "set-of-short", "set-of-priv"):
        assert 'id="%s"' % i in hist


def test_labels_in_both_languages():
    import labels_en, labels_ja
    for k in ("of_group", "of_intro", "of_fb", "of_fb_help", "of_mem", "of_mem_help", "of_short", "of_short_help",
              "of_priv", "of_priv_help", "of_basic", "of_memory_hit", "of_fb_note", "of_priv_via", "of_priv_stop", "of_redo"):
        assert labels_ja.LABELS[k] and labels_en.LABELS[k] if hasattr(labels_ja, "LABELS") else True


def test_error_page_carries_the_error_key(env):
    app, translator, calls, mp = env

    def boom(parts, system=None):
        raise translator.TranslationError("err_failed")
    mp.setattr(translator, "_generate", boom)
    c = app.test_client(); start(c, "Japanese")
    html = c.post("/", data={"mode": "text", "direct_text": "Hello"}).get_data(as_text=True)
    assert 'id="main-error"' in html
    assert 'data-error-key="err_failed"' in html and 'data-error-mode="text"' in html
    assert "Hello</textarea>" in html or ">Hello<" in html      # 文は残る（端末で訳し直せる）


def test_normal_page_has_no_error_box(env):
    app, translator, calls, mp = env
    c = app.test_client(); start(c, "Japanese")
    assert 'id="main-error"' not in c.get("/").get_data(as_text=True)


def test_guess_helper_in_offline_text():
    t = _read("static", "js", "offline_text.js")
    assert re.search(r"function guess\(text\)", t) and "guess," in t
