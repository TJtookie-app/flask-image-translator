"""世界地図の背景画像を作る（static/world_map.webp）。start 画面の背景エフェクト用。

元データ: Natural Earth の ne_50m_land.geojson と ne_50m_admin_0_boundary_lines_land.geojson（どちらもパブリックドメイン）。
使い方: python tools/build_world_map.py ne_50m_land.geojson ne_50m_admin_0_boundary_lines_land.geojson
横3600×縦1800（等距円筒図法）。左右の端がつながるので、横にくり返してもつなぎ目が出ない。
海は透明、陸はうすい青灰色、まわりにやわらかい光、国境は細い明るい線。画像は暗い背景の上に薄く重ねて使う。
"""
import json
import sys

import cv2
import numpy as np

W, H, SS = 3600, 1800, 2          # SS: 2倍で描いてから縮める（輪郭をなめらかにする）


def project(coords):
    pts = np.array(coords, dtype=np.float64)
    x = (pts[:, 0] + 180.0) / 360.0 * W * SS
    y = (90.0 - pts[:, 1]) / 180.0 * H * SS
    return np.round(np.stack([x, y], axis=1)).astype(np.int32)


def main(path, border_path=None):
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
    glow = cv2.GaussianBlur(land, (0, 0), 13) * 0.55            # 陸のまわりの光
    edge = np.clip(land - cv2.erode(land, np.ones((7, 7), np.uint8)), 0, 1)   # ふちを少し明るく
    # 国境の線（細く、明るく）
    border = np.zeros((H * SS, W * SS), np.uint8)
    if border_path:
        with open(border_path, encoding="utf-8") as f:
            for ft in json.load(f)["features"]:
                g = ft["geometry"]
                lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
                for ln in lines:
                    cv2.polylines(border, [project(ln)], False, 255, SS, cv2.LINE_AA)
    border = cv2.resize(border, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    # 緯度経度の細い線（30度ごと）
    grid = np.zeros((H, W), np.float32)
    for lon in range(-180, 180, 30):
        x = int((lon + 180) / 360 * W)
        grid[:, x:x + 1] = 1
    for lat in range(-60, 90, 30):
        y = int((90 - lat) / 180 * H)
        grid[y:y + 1, :] = 1
    lat = 90.0 - (np.arange(H, dtype=np.float32) + 0.5) / H * 180.0
    pole = np.clip((90.0 - np.abs(lat)) / 12.0, 0, 1)[:, None]   # 北極・南極のまわり（緯度78度より先）は、すこしずつ消す（画像の端が、はっきり切れて見えないように）
    a = np.clip(land * 0.50 + glow * 0.45 + edge * 0.12 + grid * 0.08 + border * 0.30, 0, 1) * pole
    rgb = np.zeros((H, W, 3), np.float32)
    lit = np.clip(edge * 0.7 + border * 1.0, 0, 1)   # ふちと国境は、明るい色
    rgb[..., 0] = 205 + 40 * lit           # B（OpenCV は BGR。青みの強い色にする）
    rgb[..., 1] = 165 + 75 * lit           # G
    rgb[..., 2] = 120 + 100 * lit          # R
    out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), (a * 255).astype(np.uint8)])
    ok, buf = cv2.imencode(".webp", out, [cv2.IMWRITE_WEBP_QUALITY, 70])
    assert ok
    with open("static/world_map.webp", "wb") as f:
        f.write(buf.tobytes())
    print("static/world_map.webp", len(buf), "bytes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
