"""v1.12.1: オフライン翻訳にアラビア語・ヒンディー語を追加。写真の読み取りに、診断のコピーと所要時間を追加。"""
import os
import shutil
import subprocess

import pytest
from conftest import ROOT, start

NEW = ["ar", "hi"]


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_version_and_labels():
    import app as appmod
    import labels_en
    import labels_ja
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 12, 1)
    keys = ["ocr_done", "ocr_copied"] + [f"omt_{a}" for c in NEW for a in (f"pack_{c}", f"{c}_en", f"en_{c}", f"run_{c}_en", f"run_en_{c}")]
    for k in keys:
        assert labels_ja.LABELS[k].strip() and labels_en.LABELS[k].strip(), k
    assert "{s}" in labels_ja.LABELS["ocr_done"] and "{s}" in labels_en.LABELS["ocr_done"]


def test_models_and_pages(env):
    app, *_ = env
    for f in ("offline_mt_worker.js", "offline_mt.js"):
        assert "['es', 'fr', 'de', 'it', 'ru', 'id', 'ar', 'hi']" in _read("static", "js", f), f
    c = app.test_client(); start(c, "Japanese")
    html = c.get("/").get_data(as_text=True)
    for lang in NEW:
        assert f'data-pack="{lang}"' in html and f'data-ocr-pack="{lang}"' in html and f'data-pair="{lang}-en"' in html and f'data-pair="en-{lang}"' in html, lang
    off = c.get("/offline").get_data(as_text=True)
    for name in ("Arabic", "Hindi"):
        assert f'<option value="{name}">' in off, name
    assert 'id="omt-photo-copy"' in off and 'id="ocr-copy"' in html


def _node(path, var, expr, pre=""):
    src = os.path.join(ROOT, "static", "js", path)
    code = pre + "const O=new Function(require('fs').readFileSync(%r,'utf8').split('// ---- 通常の画面')[0]+';return %s;')(%s);console.log(JSON.stringify(%s))" % (
        src, var, "(()=>null),{},undefined" if var == "OfflineText" else "", expr)
    code = code.replace("new Function(", "new Function(" + ("'tmFind','UI','OfflineMT'," if var == "OfflineText" else ""))
    return subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.skipif(shutil.which("node") is None, reason="node がない")
def test_arabic_target_gets_its_language_token_and_scripts_are_detected():
    out = _node("offline_text.js", "OfflineText", "[O.route('English','Arabic'), O.route('Arabic','Japanese').map(s=>s.pair), O.route('Hindi','Arabic').map(s=>s.pair+':'+s.prefix), O.route('Japanese','Hindi').map(s=>s.pair), O.detect('مرحبا'), O.detect('नमस्ते'), O.detect('Hello','','Hindi')]")
    assert out == '[[{"pair":"en-ar","prefix":">>ara<<"}],["ar-en","en-ja"],["hi-en:","en-ar:>>ara<<"],["ja-en","en-hi"],"Arabic","Hindi","English"]'


@pytest.mark.skipif(shutil.which("node") is None, reason="node がない")
def test_ocr_knows_arabic_and_hindi_and_keeps_a_diagnostic_log():
    out = _node("offline_ocr.js", "OfflineOCR", "[O.codeFor('Arabic'), O.codeFor('Hindi'), O.PACK.ar, O.PACK.hi, typeof O.diag, O.diag().split('\\n')[0]]",
                "global.navigator={userAgent:'UA',onLine:false};global.window={};global.localStorage={getItem(){return null}};")
    assert out == '["ara","hin",["ara","eng"],["hin","eng"],"function","TOOKIE OCR"]'
    js = _read("static", "js", "offline_ocr.js")
    assert "FAILED" in js and "navigator.clipboard.writeText" in js and len(js.splitlines()) <= 200
