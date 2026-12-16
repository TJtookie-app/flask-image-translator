"""v1.17.46: ロゴの羽根を、少し傾ける（12度）。"""
import os
from app import APP_VERSION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_version():
    assert APP_VERSION == "1.17.46"


def test_feather_tilt():
    css = open(os.path.join(ROOT, "static", "look.css"), encoding="utf-8").read()
    line = [l for l in css.splitlines() if l.startswith(".tk-i")][0]
    assert "rotate(12deg)" in line and "em" in line
