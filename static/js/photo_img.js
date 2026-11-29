// 写真の範囲選び・下ごしらえ（v1.13.0 オフライン、v1.15.0 でオンラインの画像・カメラにも）: 回す・傾きを直す・範囲を切る・暗さや影をならす。すべて端末の中。canvas を受けて canvas を返す
const OcrImage = (function () {
    const mk = (w, h) => {
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
        return c;
    };

    // 写真（File）を、長いほうが maxSide 以下の canvas にする（img で読むので、写真の向きの情報も反映される）。読めない形式（HEIC など）は失敗する
    function fromFile(file, maxSide) {
        return new Promise((ok, ng) => {
            const url = URL.createObjectURL(file), img = new Image();
            img.onload = () => {
                const k = Math.min(1, (maxSide || 1800) / Math.max(img.naturalWidth, img.naturalHeight)), c = mk(img.naturalWidth * k, img.naturalHeight * k), g = c.getContext('2d');
                g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
                URL.revokeObjectURL(url); ok(c);
            };
            img.onerror = () => { URL.revokeObjectURL(url); ng(new Error('image load failed')); };
            img.src = url;
        });
    }

    // 90度ずつ + 傾き（度）で回す。はみ出す分は広げて、余白は白にする
    function rotate(src, turns, deg) {
        const rad = (((turns || 0) * 90 + (deg || 0)) * Math.PI) / 180, cs = Math.abs(Math.cos(rad)), sn = Math.abs(Math.sin(rad));
        const out = mk(src.width * cs + src.height * sn, src.height * cs + src.width * sn), g = out.getContext('2d');
        g.fillStyle = '#fff'; g.fillRect(0, 0, out.width, out.height);
        g.translate(out.width / 2, out.height / 2); g.rotate(rad); g.drawImage(src, -src.width / 2, -src.height / 2);
        return out;
    }

    // 範囲 r = { x, y, w, h }（src の画素）で切り出す
    function crop(src, r) {
        const x = Math.max(0, Math.round(r.x)), y = Math.max(0, Math.round(r.y));
        const w = Math.max(1, Math.min(src.width - x, Math.round(r.w))), h = Math.max(1, Math.min(src.height - y, Math.round(r.h)));
        const out = mk(w, h); out.getContext('2d').drawImage(src, x, y, w, h, 0, 0, w, h);
        return out;
    }

    // 暗さ・影をならす: 16画素の四角ごとに「いちばん明るい所」（紙や看板の地）を調べ、なめらかに広げて、それで割る。地が白にそろう。
    // 文字が白い（暗い地）ときは、先に反転する。最後に、明暗を引き伸ばす（下位1%を黒、上位1%を白）
    function prepare(src, opt) {
        const w = src.width, h = src.height, img = src.getContext('2d').getImageData(0, 0, w, h), d = img.data, n = w * h;
        let gray = new Uint8ClampedArray(n);
        for (let i = 0, j = 0; i < n; i++, j += 4) {
            const v = (d[j] * 77 + d[j + 1] * 150 + d[j + 2] * 29) >> 8;
            gray[i] = opt && opt.invert ? 255 - v : v;
        }
        if (opt && opt.fix) {
            const B = 16, bw = Math.ceil(w / B), bh = Math.ceil(h / B), small = mk(bw, bh), sg = small.getContext('2d'), si = sg.createImageData(bw, bh);
            for (let by = 0; by < bh; by++) {
                for (let bx = 0; bx < bw; bx++) {
                    let m = 0;
                    const y1 = Math.min(h, (by + 1) * B), x1 = Math.min(w, (bx + 1) * B);
                    for (let y = by * B; y < y1; y++) for (let x = bx * B; x < x1; x++) { const v = gray[y * w + x]; if (v > m) m = v; }
                    const k = (by * bw + bx) * 4; si.data[k] = si.data[k + 1] = si.data[k + 2] = m; si.data[k + 3] = 255;
                }
            }
            sg.putImageData(si, 0, 0);
            const big = mk(w, h), bg = big.getContext('2d');
            bg.imageSmoothingEnabled = true; bg.imageSmoothingQuality = 'high'; bg.drawImage(small, 0, 0, w, h);
            const bd = bg.getImageData(0, 0, w, h).data, flat = new Uint8ClampedArray(n);
            for (let i = 0, j = 0; i < n; i++, j += 4) flat[i] = Math.min(255, (gray[i] * 255) / Math.max(bd[j], 32));
            gray = flat;
        }
        const hist = new Uint32Array(256);
        for (let i = 0; i < n; i++) hist[gray[i]]++;
        let lo = 0, hi = 255, acc = 0;
        while (lo < 254 && (acc += hist[lo]) < n * 0.01) lo++;
        acc = 0; while (hi > lo + 1 && (acc += hist[hi]) < n * 0.01) hi--;
        const k = hi - lo >= 40 ? 255 / (hi - lo) : 1, base = hi - lo >= 40 ? lo : 0;
        for (let i = 0, j = 0; i < n; i++, j += 4) { const v = Math.max(0, Math.min(255, (gray[i] - base) * k)); d[j] = d[j + 1] = d[j + 2] = v; d[j + 3] = 255; }
        const out = mk(w, h); out.getContext('2d').putImageData(img, 0, 0);
        return out;
    }

    return { fromFile, rotate, crop, prepare };
})();
