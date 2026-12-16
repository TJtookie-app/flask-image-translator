"""v1.17.43: TOOKIE のロゴ文字の「I」が、インコの羽根に。静的な確認。"""
import os

from app import app, APP_VERSION
from conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    assert APP_VERSION == "1.17.45"


def test_logo_word_component():
    t = _read("templates", "components", "logo_word.html")
    assert 'aria-label="TOOKIE"' in t and 'role="img"' in t and 'aria-hidden="true"' in t   # 読み上げは「TOOKIE」
    assert "TOOK<svg" in t and ">E</span>" in t and "linearGradient" in t


def test_used_on_start_header_and_offline():
    c = app.test_client(); start(c, "Japanese")
    for path in ("/start", "/", "/offline"):
        html = c.get(path).get_data(as_text=True)
        assert 'class="tk-word"' in html and 'class="tk-i"' in html, path


def test_css():
    css = _read("static", "look.css")
    assert ".tk-i" in css and ".tk-word" in css and "white-space: nowrap" in css
