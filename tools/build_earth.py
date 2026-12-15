"""Earth（丸い地球の背景）の画像を作る: static/earth/earth.webp（横4096×縦2048、等距円筒図法。国境線つき）。

元の画像: NASA の Blue Marble: Next Generation（NASA Earth Observatory。クレジットを書けば、自由に使える）。
  https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/
使い方（どちらでも）:
  python tools/build_earth.py --download          # NASA の 5400×2700 の画像（7月、地形・海底つき。約3MB）をダウンロードして作る
  python tools/build_earth.py 元の画像.jpg        # すでにある等距円筒図法の画像（横：縦 = 2：1）から作る
必要なもの: Pillow（requirements.txt に入っている）。国境線は static/geo/countries.json から描く（うすい白）。
"""
import io
import json
import os
import sys
import urllib.request

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NASA_URL = "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography-bathymetry/july/world.topo.bathy.200407.3x5400x2700.jpg"
W, H, BORDER_ALPHA = 4096, 2048, 110


def borders(size):
    w, h = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    with open(os.path.join(ROOT, "static", "geo", "countries.json"), encoding="utf-8") as f:
        data = json.load(f)
    for _name, rings in data.values():
        for r in rings:
            x = y = 0
            pts = []
            for i in range(0, len(r), 2):
                x += r[i]
                y += r[i + 1]                                    # 差で並んでいるので、足して元に戻す（1/100 度）
                pts.append(((x / 100 + 180) / 360 * w, (90 - y / 100) / 180 * h))
            dr.line(pts + pts[:1], fill=(255, 255, 255, BORDER_ALPHA), width=2)
    return layer


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    if argv[0] == "--download":
        print("ダウンロード:", NASA_URL)
        req = urllib.request.Request(NASA_URL, headers={"User-Agent": "tookie-build-earth"})
        src = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=120).read()))
    else:
        src = Image.open(argv[0])
    src = src.convert("RGB")
    if abs(src.width / src.height - 2) > 0.02:
        print("横：縦 = 2：1 の画像が必要です（等距円筒図法）:", src.size)
        return 1
    img = src.resize((W, H), Image.LANCZOS).convert("RGBA")
    img = Image.alpha_composite(img, borders((W, H))).convert("RGB")
    out = os.path.join(ROOT, "static", "earth", "earth.webp")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, "WEBP", quality=82, method=6)
    print("できました:", out, round(os.path.getsize(out) / 1024), "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
