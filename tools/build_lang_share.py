"""国ごとの言語の割合（static/geo/lang_share.json）を作る。

元データ: Unicode CLDR の supplementalData.xml「territoryInfo」（languagePopulation の populationPercent＝その国の人口のうち、その言語を話せる人の割合）。
  https://github.com/unicode-org/cldr  （ライセンス: Unicode License v3。出典は README に書く）
割合は「話せる人の割合」なので、2か国語を話す人がいる分、国ごとの合計は 100% を超えることがある。
使い方:
  python tools/build_lang_share.py --download     # GitHub から元データを取ってきて作る
  python tools/build_lang_share.py path/to/supplementalData.xml
出力: {"JP": [["Japanese", 95, 1], ["ryu", 0.77, 0], ...]}  各行は [アプリの言語名 または CLDR の言語コード, 割合(%), 公用語なら1]
  アプリにある言語は、アプリの言語名（画面のボタンの value と同じ）。ない言語は CLDR のコード（画面では Intl.DisplayNames で名前にする）。
"""
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from languages import LANGUAGES  # noqa: E402

URL = "https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/supplementalData.xml"
OUT = os.path.join(ROOT, "static", "geo", "lang_share.json")
MIN_PCT, MAX_ROWS = 1.0, 8          # 1% 未満は出さない（公用語は出す）。1つの国で最大8つ

# CLDR の言語コード → アプリの言語名
CODE2NAME = {}
for _l in LANGUAGES:
    CODE2NAME[_l["code"].split("-")[0]] = _l["name"]
CODE2NAME.update({
    "zh": "Chinese (Simplified)", "zh_Hant": "Chinese (Traditional)", "yue": "Cantonese", "wuu": "Wu Chinese", "nan": "Hokkien (Southern Min)",
    "hak": "Hakka", "arz": "Egyptian Arabic", "ary": "Moroccan Arabic", "ar": "Arabic", "nb": "Norwegian", "no": "Norwegian", "tl": "Filipino",
    "fil": "Filipino", "ku": "Kurdish (Kurmanji)", "kmr": "Kurdish (Kurmanji)", "pt": "Portuguese", "ms": "Malay",
})
KEEP_SCRIPT = {"zh_Hant"}           # 文字の種類つきでも、別の言語として扱うもの


def _key(t):
    """language_population の type を、まとめる単位（言語）にする。zh_Hant 以外は、文字の種類（_Latn など）を落とす"""
    if t in KEEP_SCRIPT:
        return t
    return re.sub(r"_[A-Z][a-z]{3}$", "", t)


def build(xml_path):
    root = ET.parse(xml_path).getroot()
    out = {}
    for terr in root.iter("territory"):
        code = terr.get("type")
        if not code or not re.fullmatch(r"[A-Z]{2}", code):
            continue
        best = {}
        for lp in terr.findall("languagePopulation"):
            try:
                pct = float(lp.get("populationPercent"))
            except (TypeError, ValueError):
                continue
            k = _key(lp.get("type"))
            off = 1 if lp.get("officialStatus") == "official" else 0       # 国の公用語だけ（地域の公用語・少数派の公用語は、印を付けない）
            name = CODE2NAME.get(k, k)
            cur = best.get(name)
            if cur is None or pct > cur[0]:
                best[name] = [pct, off or (cur[1] if cur else 0)]
            elif off:
                cur[1] = 1
        rows = [[n, round(v[0], 1) if v[0] < 10 else int(round(v[0])), v[1]] for n, v in best.items() if v[0] >= MIN_PCT or (v[1] and v[0] >= 0.1)]
        rows.sort(key=lambda r: (-r[1], -r[2]))
        if rows:
            out[code] = rows[:MAX_ROWS]
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    path = argv[1]
    if path == "--download":
        path = "/tmp/supplementalData.xml" if os.name != "nt" else os.path.join(os.environ.get("TEMP", "."), "supplementalData.xml")
        with urllib.request.urlopen(URL, timeout=60) as r, open(path, "wb") as f:
            f.write(r.read())
    data = build(path)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print("wrote", OUT, os.path.getsize(OUT), "bytes,", len(data), "territories")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
