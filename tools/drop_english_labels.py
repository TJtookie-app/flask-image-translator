"""ui_labels/*.json の中の「英語のままの文言」を消すツール（API は使わない）。

  python tools/drop_english_labels.py            調べるだけ（どの言語に、英語のままの文言が何個あるか）
  python tools/drop_english_labels.py --apply    該当の言語から、英語のままの文言を消す（そのあと generate_ui_labels.py で作り直す）
  python tools/drop_english_labels.py --apply --only de-de,fr-fr   言語を指定（ファイル名の言語コード）
  python tools/drop_english_labels.py --threshold 30   「英語のまま」が何個以上ある言語を対象にするか（既定 30。少ない言語は、
                                                      もともと同じ綴りの語（OK など）なので、そのままにする）

使い方の流れ: 1) このツールを --apply 付きで実行  2) python tools/generate_ui_labels.py（消した分だけ、Gemini で作り直す）
  3) git add -A → commit → push
経緯: 昔の生成で英語のまま保存された文言は、「ある」と見なされ、足りない分だけを作るツールでは作り直されなかった（v1.17.8 で発見）。
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from languages import FIXED_LABELS, UI_LABELS  # noqa: E402


def scan(label_dir, only=None, threshold=30):
    """[(ファイル名, 全部の数, 英語のままのキー, 対象か)] を返す"""
    en = UI_LABELS["English"]
    out = []
    for path in sorted(glob.glob(os.path.join(label_dir, "*.json"))):
        code = os.path.splitext(os.path.basename(path))[0]
        if only and code not in only:
            continue
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        same = [k for k, v in data.items() if k in en and k not in FIXED_LABELS and v == en[k]]
        out.append((code, len(data), same, len(same) >= threshold))
    return out


def apply(label_dir, rows):
    """対象の言語から、英語のままのキーを消して保存する（形式は ui_i18n と同じ）。消した数を返す"""
    dropped = 0
    for code, _total, same, target in rows:
        if not target or not same:
            continue
        path = os.path.join(label_dir, code + ".json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for k in same:
            data.pop(k, None)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        dropped += len(same)
    return dropped


def main(argv):
    label_dir = os.environ.get("UI_LABELS_DIR") or os.path.join(ROOT, "ui_labels")
    only = None
    if "--only" in argv:
        i = argv.index("--only")
        only = [w.strip() for w in (argv[i + 1] if i + 1 < len(argv) else "").split(",") if w.strip()]
    threshold = 30
    if "--threshold" in argv:
        i = argv.index("--threshold")
        try:
            threshold = max(1, int(argv[i + 1]))
        except (IndexError, ValueError):
            pass
    rows = scan(label_dir, only, threshold)
    targets = [r for r in rows if r[3]]
    for code, total, same, target in rows:
        if same:
            print(f"{'対象' if target else '  - '}  {code}  英語のまま {len(same)}個 / {total}個")
    if not targets:
        print("英語のままの文言が多い言語は、ありませんでした。")
        return 0
    if "--apply" not in argv:
        print(f"\n{len(targets)} 言語が対象です。消して作り直すには、--apply を付けて実行してください。")
        return 0
    n = apply(label_dir, rows)
    print(f"\n{len(targets)} 言語から、英語のままの文言を {n} 個消しました。")
    print("次に python tools/generate_ui_labels.py を実行すると、消した分だけ作り直します（軽いモデルの指定が要ります）。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
