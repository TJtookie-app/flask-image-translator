"""v1.17.4: 残り回数の表示（少なくなったとき）と、はじめの案内の変更（言語選択のあとに出す・次回から表示しない）。"""
import os

from conftest import ROOT, start


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def test_version():
    import app as appmod
    assert appmod.APP_VERSION.startswith("1.17.")


def test_quota_hidden_when_plenty(env):
    app, *_ = env
    q = app.test_client().get("/api/quota").get_json()
    assert q["show"] is False and q["scope"] == "site" and q["you_remaining"] == 300


def test_quota_shows_when_this_device_is_running_low(env):
    app, translator, calls, mp = env
    mp.setenv("RATE_PER_MIN", "1000")
    mp.setenv("DAILY_LIMIT_PER_IP", "20")
    c = app.test_client(); start(c)
    body = {"text": "hi", "source": "English", "target": "Japanese"}
    for _ in range(15):
        assert c.post("/api/translate-text", json=body).status_code == 200
    q = c.get("/api/quota").get_json()
    assert q["you_limit"] == 20 and q["you_remaining"] == 5
    assert q["show"] is True and q["scope"] == "you"


def test_quota_shows_when_the_site_is_running_low(env):
    app, translator, calls, mp = env
    mp.setenv("SITE_DAILY_LIMIT", "600")          # 小さい上限ではない（QUOTA_SHOW_BELOW=500 より上）
    c = app.test_client(); start(c)
    q = c.get("/api/quota").get_json()
    assert q["show"] is False
    mp.setenv("SITE_DAILY_LIMIT", "30")
    q = c.get("/api/quota").get_json()
    assert q["show"] is True and q["scope"] == "site"


def test_quota_js_uses_scope():
    t = _read("static", "js", "status.js")
    assert "q.scope === 'you'" in t and "UI.quota_you_n" in t and "UI.quota_you_none" in t


def test_start_page_sets_the_flag_and_welcome_reads_it(env):
    app, *_ = env
    html = app.test_client().get("/start").get_data(as_text=True)
    assert "tl_after_start" in html
    w = _read("static", "js", "welcome.js")
    for needle in ("tl_after_start", "tl_welcome_off_v1", "wl-off", "UI.wl_off", "afterStart || !seen()", "!off()"):
        assert needle in w, needle


def test_labels():
    import labels_en, labels_ja
    for k in ("wl_off", "quota_you_n", "quota_you_none"):
        assert labels_ja.LABELS[k] and labels_en.LABELS[k], k
    assert "{n}" in labels_ja.LABELS["quota_you_n"] and "{n}" in labels_en.LABELS["quota_you_n"]
