"""v1.17.26: 重ね表示を、元の文字の色・背景・書体・傾き・大きさに合わせる"""
import json
import os

import pytest

from conftest import ROOT
import json_reply
import prompts


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 17, 26)


def _blk(**kw):
    b = {"text": "SALE", "translation": "セール", "box_2d": [100, 100, 300, 600]}
    b.update(kw)
    return b


def test_clean_blocks_keeps_a_safe_style():
    out = json_reply.clean_blocks([_blk(angle=12, font="Serif", bold=True, align="LEFT")])[0]
    assert out["box"] == [100, 100, 300, 600] and out["translation"] == "セール"
    assert (out["angle"], out["font"], out["bold"], out["align"]) == (12, "serif", True, "left")


def test_clean_blocks_falls_back_when_style_is_odd_or_missing():
    plain = json_reply.clean_blocks([_blk()])[0]          # 古い形（スタイルなし）でも壊れない
    assert (plain["angle"], plain["font"], plain["bold"], plain["align"]) == (0, "sans", False, "center")
    for angle in (1, -2, 45, -90, 90, "x", None, 2.4):    # ほぼ水平・縦書き・極端な傾き・不正値は回さない
        assert json_reply.clean_blocks([_blk(angle=angle)])[0]["angle"] == 0, angle
    assert json_reply.clean_blocks([_blk(angle="-10")])[0]["angle"] == -10
    odd = json_reply.clean_blocks([_blk(font="Comic Sans", bold="maybe", align="justify")])[0]
    assert (odd["font"], odd["bold"], odd["align"]) == ("sans", False, "center")
    assert json_reply.clean_blocks([_blk(bold="true")])[0]["bold"] is True


def test_prompt_asks_for_the_look_of_the_text():
    s = prompts.OVERLAY_SYSTEM
    for word in ("angle", "font", "bold", "align", "tight bounding box", '"serif"', '"hand"'):
        assert word in s, word
    assert "box_2d" in s and "detected_language" in s     # 今までの約束は残っている


def test_translate_image_blocks_passes_style_through(monkeypatch):
    import translator
    reply = json.dumps({"detected_language": "English", "blocks": [_blk(angle=8, font="mono", bold=True, align="right")]})
    monkeypatch.setattr(translator, "_generate", lambda parts, system=None: reply)
    r = translator.translate_image_blocks(b"x", "image/png", "Japanese")
    b = r["blocks"][0]
    assert (b["angle"], b["font"], b["bold"], b["align"]) == (8, "mono", True, "right")
    assert r["translation"] == "セール"


def test_overlay_style_js_parts():
    js = _read("static", "js", "overlay_style.js")
    for needle in ("function ovSampleBlock", "function ovAddStyles", "function ovGeom", "function ovStyleBlock",
                   "function ovPlace", "function ovStartSize", "OV_FONTS", "serif", "mono", "hand"):
        assert needle in js, needle
    assert len(js.splitlines()) <= 200
    assert "fetch(" not in js                              # 色は端末の中で測る（サーバーへ送らない）
    assert "ovStyleBlock(el, b)" in _read("static", "js", "overlay.js")
    assert "ovAddStyles(st)" in _read("static", "js", "overlay.js")
    assert "ovStyleBlock(d, b)" in _read("static", "js", "overlay_pick.js")
    save = _read("static", "js", "overlay_save.js")
    assert "ovGeom(b, W, H)" in save and "b.style" in save
    css = _read("static", "style.css")
    assert ".ov-block.ov-styled" in css and "var(--ovbg)" in css and "var(--ovfg)" in css


def test_all_overlay_js_files_stay_short():
    for n in ("overlay", "overlay_style", "overlay_pick", "overlay_zoom", "overlay_save", "overlay_boot"):
        assert len(_read("static", "js", n + ".js").splitlines()) <= 200, n


def test_old_look_is_still_the_default_without_style():
    # style が測れなかったブロックは、今までの暗い帯のまま
    css = _read("static", "style.css")
    assert "background: rgba(13, 20, 36, .84)" in css
    js = _read("static", "js", "overlay_style.js")
    assert "if (!b || !b.style) return;" in js
