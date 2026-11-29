"""v1.13.0: 写真の読み取りの選択画面（範囲・回転・傾き・補正・縦書き・並び方）、ポルトガル語・ベトナム語を追加。"""
import os
import re
import shutil
import subprocess

import pytest
from conftest import ROOT, start

NEW = ["pt", "vi"]
KEYS = ["ocr_p_title", "ocr_p_left", "ocr_p_right", "ocr_p_all", "ocr_p_tilt", "ocr_p_fix", "ocr_p_invert", "ocr_p_vert", "ocr_p_psm_auto",
        "ocr_p_psm_sparse", "ocr_p_psm_block", "ocr_p_cancel", "ocr_p_go", "ocr_p_vert_dl", "ocr_p_vert_fail"]


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 13, 0)
    keys = KEYS + [f"omt_{a}" for c in NEW for a in (f"pack_{c}", f"{c}_en", f"en_{c}", f"run_{c}_en", f"run_en_{c}")]
    for k in keys:
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k


def test_model_sources_are_the_ones_we_checked():
    for f in ("offline_mt_worker.js", "offline_mt.js"):
        js = _read("static", "js", f)
        for pair, model in (("pt-en", "Xenova/opus-mt-ROMANCE-en"), ("en-pt", "Xenova/opus-mt-en-ROMANCE"), ("vi-en", "onnx-community/opus-mt-vi-en"), ("en-vi", "Xenova/opus-mt-en-vi")):
            assert f"MODELS['{pair}'] = '{model}'" in js, (f, pair)


def test_offline_screen_has_the_panel_and_the_scripts_load_in_order(env):
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    off = c.get("/offline").get_data(as_text=True)
    for i in ("omt-panel", "omt-pv", "omt-pv-l", "omt-pv-r", "omt-pv-all", "omt-pv-tilt", "omt-pv-fix", "omt-pv-inv", "omt-pv-vert", "omt-pv-psm", "omt-pv-cancel", "omt-pv-go"):
        assert f'id="{i}"' in off, i
    assert 'style="touch-action:none"' in off and 'value="11"' in off and 'value="6"' in off
    order = re.findall(r"js/([a-z_0-9]+)\.js", _read("templates", "offline.html"))
    assert order.index("offline_mt_tab") < order.index("photo_img") < order.index("photo_panel") < order.index("offline_photo") < order.index("pwa")
    main = c.get("/").get_data(as_text=True)
    assert "offline_photo.js" not in main and "offline_overlay" not in main          # v1.15.0: 範囲を選ぶ画面（photo_panel.js）は、オンラインの画像・カメラにも使う
    for pk in NEW:
        assert f'data-pack="{pk}"' in main and f'data-ocr-pack="{pk}"' in main
    for name in ("Portuguese", "Vietnamese"):
        assert f'<option value="{name}">' in off, name


def test_files_are_small_and_do_not_use_innerhtml():
    for f in ("offline_ocr", "photo_img", "photo_panel", "offline_photo", "offline_ocr_ui"):
        js = _read("static", "js", f + ".js")
        assert len(js.splitlines()) <= 200 and "innerHTML" not in js, f


def _node(path, var, expr, pre="", args=""):
    src = os.path.join(ROOT, "static", "js", path)
    code = pre + "const O=new Function(%s require('fs').readFileSync(%r,'utf8').split('// ---- 通常の画面')[0]+';return %s;')(%s);console.log(JSON.stringify(%s))" % (
        "'tmFind','UI','OfflineMT'," if var == "OfflineText" else "", src, var, "(()=>null),{},undefined" if var == "OfflineText" else "", expr)
    return subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.skipif(shutil.which("node") is None, reason="node がない")
def test_portuguese_target_has_its_token_and_vietnamese_routes_via_english():
    out = _node("offline_text.js", "OfflineText", "[O.route('English','Portuguese'), O.route('Portuguese','Japanese').map(s=>s.pair), O.route('Japanese','Portuguese').map(s=>s.pair+':'+s.prefix), O.route('Vietnamese','Japanese').map(s=>s.pair), O.detect('Obrigado','', 'Portuguese'), O.detect('Xin chào','', 'Vietnamese'), O.detect('Hello','', 'Portuguese')]")
    assert out == '[[{"pair":"en-pt","prefix":">>pt<<"}],["pt-en","en-ja"],["ja-en:","en-pt:>>pt<<"],["vi-en","en-ja"],"Portuguese","Vietnamese","Portuguese"]'


@pytest.mark.skipif(shutil.which("node") is None, reason="node がない")
def test_ocr_knows_the_new_languages_and_the_vertical_data():
    out = _node("offline_ocr.js", "OfflineOCR", "[O.codeFor('Portuguese'), O.codeFor('Vietnamese'), O.PACK.pt, O.PACK.vi, O.VERT, Object.keys(O.PACK).length]",
                "global.navigator={userAgent:'UA',onLine:false};global.window={};global.localStorage={getItem(){return null}};")
    assert out == '["por","vie",["por","eng"],["vie","eng"],"jpn_vert",13]'
