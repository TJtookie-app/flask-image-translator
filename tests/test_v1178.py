"""v1.17.8: チップのすき間／英語のままの文言を消すツール"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT)
def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()

def test_chip_spacing_css():
    css = _read("static", "style.css")
    chip = css.split(".hist-chip {", 1)[1].split("}", 1)[0]
    assert "gap: .4rem" in chip and "min-height: 2.75rem" in chip
    row = css.split(".hist-chips {", 1)[1].split("}", 1)[0]
    assert "gap: .45rem" in row and "flex-wrap: nowrap" in row and "overflow-x: auto" in row
    assert ".hist-chips .hist-chip { padding-left: .95rem;" in css

def test_drop_english_labels_tool(tmp_path):
    import drop_english_labels as t
    from languages import UI_LABELS, FIXED_LABELS
    en = UI_LABELS["English"]
    keys = [k for k in en if k not in FIXED_LABELS][:60]
    bad = {k: en[k] for k in keys[:40]}; bad.update({k: "訳" + k for k in keys[40:50]})        # 40個が英語のまま
    ok = {k: "訳" + k for k in keys[:50]}; ok["filter_data"] = en["filter_data"]               # 少数の同じ綴りは対象外
    (tmp_path / "xx-aa.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "yy-bb.json").write_text(json.dumps(ok, ensure_ascii=False), encoding="utf-8")
    rows = t.scan(str(tmp_path))
    assert [(r[0], r[3]) for r in rows] == [("xx-aa", True), ("yy-bb", False)]
    assert t.apply(str(tmp_path), rows) == 40
    after = json.loads((tmp_path / "xx-aa.json").read_text(encoding="utf-8"))
    assert len(after) == 10 and all(v.startswith("訳") for v in after.values())
    assert json.loads((tmp_path / "yy-bb.json").read_text(encoding="utf-8")) == ok           # 対象外の言語は、そのまま

def test_drop_tool_dry_run_changes_nothing(tmp_path, monkeypatch, capsys):
    import drop_english_labels as t
    from languages import UI_LABELS, FIXED_LABELS
    en = UI_LABELS["English"]
    data = {k: en[k] for k in [k for k in en if k not in FIXED_LABELS][:40]}
    f = tmp_path / "zz-cc.json"; f.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setenv("UI_LABELS_DIR", str(tmp_path))
    assert t.main([]) == 0
    assert json.loads(f.read_text(encoding="utf-8")) == data and "--apply" in capsys.readouterr().out
    assert t.main(["--apply"]) == 0
    assert json.loads(f.read_text(encoding="utf-8")) == {}
