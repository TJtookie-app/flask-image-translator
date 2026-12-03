"""v1.13.1: プルダウンの選択肢の文字が白地に白で見えなかったのを直す。オフライン画面の単位変換が空だったのも直す。"""
import os
import re

from conftest import ROOT, start


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 13, 1)


def test_select_options_have_explicit_readable_colors_in_both_themes():
    css = _read("static", "style.css")
    assert re.search(r"^select option, select optgroup \{[^}]*background-color: #0D1424; color: #f1f5f9;", css, re.M)
    assert "html[data-theme=light] select option, html[data-theme=light] select optgroup { background-color: var(--card); color: var(--text); }" in css
    assert re.search(r"^select \{ color-scheme: dark; \}", css, re.M)
    assert "html[data-theme=light] select { color-scheme: light; }" in css


def test_offline_screen_loads_units_so_the_converter_is_not_empty(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    off = c.get("/offline").get_data(as_text=True)
    assert "js/units.js" in off
    order = re.findall(r"js/([a-z_0-9]+)\.js", _read("templates", "offline.html"))
    assert order.index("units") < order.index("pwa")
