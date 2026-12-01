"""v1.16.0: プライバシーページの更新（オフライン・翻訳メモリー・許可・問い合わせ先）"""
from conftest import start


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 16, 0)
    for k in ("privacy_body_8", "privacy_body_9", "privacy_body_10", "privacy_contact"):
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k


def test_privacy_page_shows_all_paragraphs_and_contact(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/privacy").get_data(as_text=True)
    assert "オフライン翻訳" in html and "翻訳メモリー" in html
    assert "mailto:tatej.biz.contact@gmail.com" in html
    assert "Gemini" in html and "無料枠" in html      # 既存の説明は残す
    start(c, "English")
    en = c.get("/privacy").get_data(as_text=True)
    assert en.count("<p ") >= 10 and "Hugging Face" in en


def test_contact_email_can_be_changed_by_env(env, monkeypatch):
    app, *_ = env
    monkeypatch.setenv("CONTACT_EMAIL", "help@example.com")
    c = app.test_client(); start(c, "English")
    html = c.get("/privacy").get_data(as_text=True)
    assert "mailto:help@example.com" in html and "tatej.biz.contact" not in html
