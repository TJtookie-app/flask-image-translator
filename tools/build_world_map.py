"""世界地図の背景画像を作る（static/world_map.webp）。start 画面の背景エフェクト用。

元データ: Natural Earth の ne_50m_land.geojson（パブリックドメイン）。
使い方: python tools/build_world_map.py ne_50m_land.geojson
横2400×縦1200（等距円筒図法）。左右の端がつながるので、横にくり返してもつなぎ目が出ない。
海は透明、陸はうすい青灰色、まわりにやわらかい光。画像は暗い背景の上に薄く重ねて使う。
"""
import json
import sys

import cv2
import numpy as np

W, H, SS = 2400, 1200, 2          # SS: 2倍で描いてから縮める（輪郭をなめらかにする）


def project(coords):
    pts = np.array(coords, dtype=np.float64)
    x = (pts[:, 0] + 180.0) / 360.0 * W * SS
    y = (90.0 - pts[:, 1]) / 180.0 * H * SS
    return np.round(np.stack([x, y], axis=1)).astype(np.int32)


def main(path):
    with open(path, encoding="utf-8") as f:
        feats = json.load(f)["features"]
    mask = np.zeros((H * SS, W * SS), np.uint8)
    for ft in feats:
        g = ft["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            cv2.fillPoly(mask, [project(poly[0])], 255)
            for hole in poly[1:]:
                cv2.fillPoly(mask, [project(hole)], 0)
    land = cv2.resize(mask, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    glow = cv2.GaussianBlur(land, (0, 0), 9) * 0.55            # 陸のまわりの光
    edge = np.clip(land - cv2.erode(land, np.ones((5, 5), np.uint8)), 0, 1)   # ふちを少し明るく
    # 緯度経度の細い線（30度ごと）
    grid = np.zeros((H, W), np.float32)
    for lon in range(-180, 180, 30):
        x = int((lon + 180) / 360 * W)
        grid[:, x:x + 1] = 1
    for lat in range(-60, 90, 30):
        y = int((90 - lat) / 180 * H)
        grid[y:y + 1, :] = 1
    a = np.clip(land * 0.50 + glow * 0.45 + edge * 0.18 + grid * 0.08, 0, 1)
    rgb = np.zeros((H, W, 3), np.float32)
    rgb[..., 0] = 205 + 30 * edge          # B（OpenCV は BGR。青みの強い色にする）
    rgb[..., 1] = 165 + 40 * edge          # G
    rgb[..., 2] = 120 + 40 * edge          # R
    out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), (a * 255).astype(np.uint8)])
    ok, buf = cv2.imencode(".webp", out, [cv2.IMWRITE_WEBP_QUALITY, 72])
    assert ok
    with open("static/world_map.webp", "wb") as f:
        f.write(buf.tobytes())
    print("static/world_map.webp", len(buf), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
