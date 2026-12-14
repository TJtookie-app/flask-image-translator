"""国の形のデータを作る（static/geo/countries.json）。start 画面の地球モード用（タップした国の判定、国の色）。

元データ: Natural Earth の ne_50m_admin_0_countries.geojson（パブリックドメイン）。
使い方: python tools/build_countries.py ne_50m_admin_0_countries.geojson
国ごとに、ISO の2文字コード → [英語名, [輪郭, ...]]。輪郭は、経度・緯度を100倍の整数にして、最初の点だけそのまま、あとは1つ前との差で並べた1本の配列。
点を間引き（0.05度）、小さな島は捨てる（ただし、どの国も、いちばん大きい輪郭は残す）。
"""
import json
import sys

import cv2
import numpy as np

EPS = 0.05           # 点を間引く大きさ（度）
MIN_AREA = 0.06      # これより小さい島は捨てる（平方度。ただし、その国でいちばん大きい輪郭は残す）
MERGE = {"SOL": "SO", "CYN": "CY"}   # ソマリランド → ソマリア、北キプロス → キプロス（国コードを持たないため）
SKIP = {"KAS", "SCR"}                # 国として扱わない（シアチェン氷河など）


def ring_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2


def encode(pts):
    q = np.round(pts * 100).astype(np.int64)
    d = np.diff(q, axis=0, prepend=np.zeros((1, 2), dtype=np.int64))
    return [int(v) for v in d.reshape(-1)]   # 最初の点は、0からの差＝そのままの値


def main(path):
    with open(path, encoding="utf-8") as f:
        feats = json.load(f)["features"]
    out = {}
    for ft in feats:
        p = ft["properties"]
        code = p.get("ISO_A2_EH")
        if code in (None, "-99"):
            code = MERGE.get(p.get("ADM0_A3"))
        if not code or p.get("ADM0_A3") in SKIP:
            continue
        g = ft["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = []
        for poly in polys:
            pts = np.array(poly[0], dtype=np.float32)
            rings.append((ring_area(pts), pts))
        if not rings:
            continue
        biggest = max(rings, key=lambda r: r[0])[0]
        keep = []
        for area, pts in rings:
            if area < MIN_AREA and area != biggest:
                continue
            s = cv2.approxPolyDP(pts.reshape(-1, 1, 2), EPS, True).reshape(-1, 2)
            if len(s) < 3:
                s = pts[:3]
            keep.append(encode(s))
        name = p.get("NAME") or code
        if code in out:
            out[code][1].extend(keep)
        else:
            out[code] = [name, keep]
    with open("static/geo/countries.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    import os
    print("static/geo/countries.json", os.path.getsize("static/geo/countries.json"), "bytes,", len(out), "countries")


if __name__ == "__main__":
    main(sys.argv[1])
