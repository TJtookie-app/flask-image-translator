// 画像の重ね翻訳（style）: 訳文を、元の文字の色・背景・書体・傾き・大きさに合わせる。overlay.js の後に読み込む
// 色は AI の推測ではなく、写真のピクセルから実測する（背景＝枠のすぐ外側の中央値、文字色＝枠の中で背景から一番遠い色）。
// 傾き・書体・太さ・揃えは AI が返した値を使う。実測できなかったとき（画像なしなど）は、今までの暗い帯の見た目のまま。
const OV_FONTS = {
    sans: 'system-ui, "Hiragino Sans", "Noto Sans CJK JP", sans-serif',
    serif: '"Times New Roman", "Hiragino Mincho ProN", "Noto Serif CJK JP", Georgia, serif',
    mono: 'ui-monospace, Menlo, "Courier New", monospace',
    hand: '"Bradley Hand", "Marker Felt", "Hiragino Maru Gothic ProN", cursive',
};
const OV_SAMPLE_SIDE = 800;

const ovClamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ovMedian = (arr) => { arr.sort((x, y) => x - y); return arr[arr.length >> 1]; };
const ovLum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
};
const ovContrast = (a, b) => { const x = ovLum(a), y = ovLum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
const ovRgb = (c) => `rgb(${c[0]},${c[1]},${c[2]})`;

// 枠（0-1000 の位置）の中と外側の画素から、背景と文字の色を求める
function ovSampleBlock(px, W, H, box) {
    const X0 = ovClamp(Math.floor(box[1] / 1000 * W), 0, W - 1), X1 = ovClamp(Math.ceil(box[3] / 1000 * W), X0 + 1, W);
    const Y0 = ovClamp(Math.floor(box[0] / 1000 * H), 0, H - 1), Y1 = ovClamp(Math.ceil(box[2] / 1000 * H), Y0 + 1, H);
    const t = ovClamp(Math.round(Math.min(X1 - X0, Y1 - Y0) * 0.2), 2, 8);
    const at = (x, y) => { const i = (y * W + x) * 4; return [px[i], px[i + 1], px[i + 2]]; };
    const ring = [], inner = [];
    const stepIn = Math.max(1, Math.floor(Math.sqrt(((X1 - X0) * (Y1 - Y0)) / 4000)));
    for (let y = Math.max(0, Y0 - t); y < Math.min(H, Y1 + t); y++) {
        const inY = y >= Y0 && y < Y1;
        for (let x = Math.max(0, X0 - t); x < Math.min(W, X1 + t); x++) {
            if (inY && x >= X0 && x < X1) { x = X1 - 1; continue; }   // 枠の中は飛ばす
            ring.push(at(x, y));
        }
    }
    for (let y = Y0; y < Y1; y += stepIn) for (let x = X0; x < X1; x += stepIn) inner.push(at(x, y));
    const src = ring.length >= 24 ? ring : inner;          // 画像の端などで外側が足りないときは、枠の中から
    if (!src.length) return null;
    const bg = [0, 1, 2].map(k => ovMedian(src.map(c => c[k])));
    const dist = (c) => Math.abs(c[0] - bg[0]) + Math.abs(c[1] - bg[1]) + Math.abs(c[2] - bg[2]);
    const far = inner.map(c => [dist(c), c]).filter(d => d[0] > 90).sort((a, b) => b[0] - a[0]);
    let fg;
    if (far.length >= Math.max(6, inner.length * 0.03)) {
        const top = far.slice(0, Math.max(3, Math.round(far.length * 0.4)));
        fg = [0, 1, 2].map(k => Math.round(top.reduce((s, d) => s + d[1][k], 0) / top.length));
    }
    if (!fg || ovContrast(fg, bg) < 2.5) fg = ovLum(bg) > 0.4 ? [17, 24, 39] : [255, 255, 255];   // 読めない色なら黒か白
    return { bg: ovRgb(bg), fg: ovRgb(fg) };
}

// canvas（縮小した写真・カメラの1コマ）から全ブロックの色を測る。b.style = { bg, fg }。測れたブロックの数を返す
function ovStylesFromCanvas(blocks, c) {
    const W = c.width, H = c.height;
    const px = c.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, W, H).data;
    let n = 0;
    blocks.forEach(b => { const s = ovSampleBlock(px, W, H, b.box); if (s) { b.style = s; n++; } });
    return n;
}

// 写真を縮小して全ブロックの色を測る。失敗しても何も起きない（今までの見た目）
async function ovAddStyles(st) {
    if (!st || !st.imgUrl || !st.blocks || !st.blocks.length) return false;
    try {
        const img = await loadImageEl(st.imgUrl);
        const k = Math.min(1, OV_SAMPLE_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(img.naturalWidth * k));
        c.height = Math.max(1, Math.round(img.naturalHeight * k));
        c.getContext('2d', { willReadFrequently: true }).drawImage(img, 0, 0, c.width, c.height);
        return ovStylesFromCanvas(st.blocks, c) > 0;
    } catch (e) { return false; }
}

// 傾きを元に戻した、本来の枠の大きさ（箱は傾いた文字をぴったり囲む四角なので、回す前の幅と高さを逆算する）。pad = 元の文字を隠すための余白
function ovGeom(b, W, H) {
    const [y0, x0, y1, x1] = b.box;
    const pw = (x1 - x0) / 1000 * W, ph = (y1 - y0) / 1000 * H;
    const g = { cx: (x0 + x1) / 2000 * W, cy: (y0 + y1) / 2000 * H, w: pw, h: ph, a: 0 };
    const a = Number(b.angle) || 0;
    if (Math.abs(a) >= 3 && Math.abs(a) <= 30) {
        const t = Math.abs(a) * Math.PI / 180, c = Math.cos(t), s = Math.sin(t), d = Math.cos(2 * t);
        const w = (pw * c - ph * s) / d, h = (ph * c - pw * s) / d;
        if (w >= 4 && h >= 4) { g.w = w; g.h = h; g.a = a; }
    }
    g.pad = Math.max(1, Math.min(g.w, g.h) * 0.06);
    g.w += g.pad * 2; g.h += g.pad * 2;
    return g;
}

// ブロックの要素に見た目をつける（style が測れていなければ何もしない＝今までの暗い帯）
function ovStyleBlock(el, b) {
    el._b = b;
    if (!b || !b.style) return;
    el.classList.add('ov-styled');
    el.style.setProperty('--ovbg', b.style.bg);
    el.style.setProperty('--ovfg', b.style.fg);
    el.style.fontFamily = OV_FONTS[b.font] || OV_FONTS.sans;
    el.style.fontWeight = b.bold ? '700' : '400';
    el.style.padding = '0';
    el.style.justifyContent = b.align === 'left' ? 'flex-start' : b.align === 'right' ? 'flex-end' : 'center';
    el.style.textAlign = b.align || 'center';
}

// レイヤーの大きさ（px）に合わせて、位置・大きさ・傾きを決める
function ovPlace(el, b, LW, LH) {
    const g = ovGeom(b, LW, LH);
    el.style.left = (g.cx - g.w / 2) + 'px';
    el.style.top = (g.cy - g.h / 2) + 'px';
    el.style.width = g.w + 'px';
    el.style.height = g.h + 'px';
    el.style.transform = g.a ? `rotate(${g.a}deg)` : '';
}

// 元の文字の行数から、元と同じくらいの文字の大きさを出す（長い訳文は、あとで枠に収まるまで小さくする）
function ovStartSize(el, h) {
    const n = Math.max(1, String((el._b && el._b.text) || '').split('\n').filter(Boolean).length);
    return Math.min(h / n * 0.9, 160);
}
