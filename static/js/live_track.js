// ライブ表示（1/2）: カメラ映像の動きの検出。小さな白黒の絵（幅80px）で比べるので軽い。live.js が使う
// ・止まったか: 前の1コマとの違い（diff）が小さい
// ・同じ場面か／カメラがどれだけ動いたか: 訳したときの1コマ（ref）を、少しずらして重ねたとき、一番違いが小さくなるずれ（shift）
const LiveTrack = (function () {
    const TW = 80;
    let cv = null, cx = null;

    // 映像の1コマを、小さな白黒の配列にする（{ w, h, g }）。映像がまだ準備できていなければ null
    function thumb(video) {
        const vw = video.videoWidth, vh = video.videoHeight;
        if (!vw || !vh) return null;
        const w = TW, h = Math.max(8, Math.round(TW * vh / vw));
        if (!cv) cv = document.createElement('canvas');
        if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; cx = cv.getContext('2d', { willReadFrequently: true }); }
        cx.drawImage(video, 0, 0, w, h);
        return fromRgba(cx.getImageData(0, 0, w, h).data, w, h);
    }

    function fromRgba(d, w, h) {
        const g = new Uint8Array(w * h);
        for (let i = 0, j = 0; i < g.length; i++, j += 4) g[i] = (d[j] * 77 + d[j + 1] * 150 + d[j + 2] * 29) >> 8;
        return { w, h, g };
    }

    // 2枚の違い（画素ごとの差の平均、0〜255）。大きさが違えば 255
    function diff(a, b) {
        if (!a || !b || a.w !== b.w || a.h !== b.h) return 255;
        let s = 0;
        for (let i = 0; i < a.g.length; i++) s += Math.abs(a.g[i] - b.g[i]);
        return s / a.g.length;
    }

    // a の絵が b の中で (dx, dy) 画素ずれて見えるとして、一番合うずれを探す（±R 画素）。{ dx, dy, err }。err は合わせたあとの違いの平均
    function shift(a, b, R) {
        if (!a || !b || a.w !== b.w || a.h !== b.h) return { dx: 0, dy: 0, err: 255 };
        const w = a.w, h = a.h;
        let best = { dx: 0, dy: 0, err: 1e9 };
        const cand = [[0, 0]];
        for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) if (dx || dy) cand.push([dx, dy]);   // ずれ 0 を先に（同点なら動いていないとみなす）
        for (const [dx, dy] of cand) {
            let sum = 0, n = 0;
            for (let y = R; y < h - R; y += 2) {
                const ra = y * w, rb = (y + dy) * w + dx;
                for (let x = R; x < w - R; x += 2) { sum += Math.abs(a.g[ra + x] - b.g[rb + x]); n++; }
            }
            const err = n ? sum / n : 255;
            if (err < best.err - 0.05) best = { dx, dy, err };
        }
        return best;
    }

    return { thumb, fromRgba, diff, shift, TW };
})();
