"""v1.17.44: Earth（丸い地球の背景）をやめて、「List / Globe」の2択に戻す。静的な確認。"""
import os

from app import app, APP_VERSION
from conftest import start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_version():
    assert APP_VERSION == "1.17.47"


def test_earth_files_gone():
    for p in ("static/earth", "static/earth.css", "static/js/earth_gl.js", "static/js/geo_earth.js", "static/js/earth_mode.js", "tools/build_earth.py"):
        assert not os.path.exists(os.path.join(ROOT, p)), p
    assert os.path.isfile(os.path.join(ROOT, "static", "geo_modes.css"))


def test_two_radios_on_start_and_picker():
    c = app.test_client(); start(c, "Japanese")
    for path in ("/start", "/select-language"):
        html = c.get(path).get_data(as_text=True)
        assert 'data-mode="list"' in html and 'data-mode="globe"' in html, path
        assert 'data-mode="earth"' not in html and "earth-bg" not in html and "data-earth" not in html, path
        assert "geo_modes.css" in html and "earth.css" not in html and "earth_mode.js" not in html, path


def test_precache_has_no_earth():
    c = app.test_client(); start(c, "Japanese")
    sw = c.get("/sw.js").get_data(as_text=True)
    assert "earth" not in sw.replace("fa-earth", "")


def test_no_earth_in_scripts():
    for p in ("static/js/geo_modes.js", "static/js/start_geo.js", "static/js/geo_countries.js"):
        t = open(os.path.join(ROOT, p), encoding="utf-8").read()
        assert "GeoEarth" not in t and "hasGL" not in t, p
