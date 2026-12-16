// 背景の世界地図（v1.17.33、拡大縮小・なでて動かす・国の色は v1.17.36）: start 画面の後ろに、世界地図を敷き、言語を選ぶとその場所へなめらかに動かす。
// 地図は static/world_map.webp（等距円筒図法・左右がつながる）。canvas に、画面の大きさぶんだけ切り出して描く（重くならない）。
// 動いている間だけ描き直す。止まっているときは何も動かさない（電池を使わない）。window.GeoMap として使う。
(function () {
    const IMG_W = 3600;                      // world_map.webp の横の大きさ（縦はその半分）
    const SCALE_MIN = 2.4, SCALE_MAX = 9;    // 画面上の大きさ（CSS px / 度）の範囲。小さいほど、広い範囲が見える
    const EASE = 5.5;                        // 大きいほど、早く着く
    let canvas = null, ctx = null, img = null, ready = false;
    let vw = 0, vh = 0, dpr = 1, focus = { x: 0.5, y: 0.3 };
    let getFocus = null, raf = 0, last = 0, refocusPending = false;
    const cur = { lat: 20, lon: 0, scale: 6.5 }, goal = { lat: 20, lon: 0, scale: 6.5 };
    const layers = [], frameCbs = [];
    const opts = { mapAlpha: 1, hlFill: 0.30, hlStroke: 0.9, glow: 0, mapTint: '', hl: '251, 191, 36' };   // 地図の濃さ、国の色の強さ、国境線の光（翻訳画面は、地図を薄く、国境線だけ光らせる）

    const wrap = (d) => ((d + 540) % 360 + 360) % 360 - 180;   // 角度の差を -180〜180 にする（太平洋をまたぐときは、近いほうを回る）
    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

    function resize() {
        if (!canvas) return;
        vw = window.innerWidth; vh = window.innerHeight;
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.round(vw * dpr); canvas.height = Math.round(vh * dpr);
        if (getFocus) { const f = getFocus(); if (f) focus = f; }
        draw();
    }

    function draw() {
        if (!ctx || !ready) return;
        const s = cur.scale, k = IMG_W / 360;
        const visW = vw / s, visH = vh / s;                    // 画面に見える広さ（度）
        const left = cur.lon - focus.x * visW;
        const top = cur.lat + focus.y * visH;                  // 画面の上の端の緯度。極をこえても、そのまま動かす（ピンの先が、いつも正しい場所を指すように）
        const sy0 = (90 - top) * k, sh = visH * k;
        const syA = Math.max(0, sy0), syB = Math.min(IMG_W / 2, sy0 + sh);   // 画像の上下の外は、何も描かない（暗いまま）
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        if (syB > syA) {
            const dy = (syA - sy0) / k * s * dpr, dh = (syB - syA) / k * s * dpr;
            const u = (((left + 180) % 360) + 360) % 360;      // 画像の左端からの度
            ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high'; ctx.globalAlpha = opts.mapAlpha;
            let rem = visW, x = 0, uu = u;                     // 右の端をこえたら、左の端から続きを描く（広い画面では、何回かくり返す）
            while (rem > 0.001) {
                const w = Math.min(rem, 360 - uu);
                ctx.drawImage(img, uu * k, syA, w * k, syB - syA, x * s * dpr, dy, w * s * dpr, dh);
                x += w; rem -= w; uu = 0;
            }
            if (opts.mapTint) {                                // 地図の絵だけを染める（ライト配色: 明るい青を、濃い青へ。v1.17.47）
                ctx.globalCompositeOperation = 'source-atop'; ctx.globalAlpha = 1; ctx.fillStyle = opts.mapTint;
                ctx.fillRect(0, 0, canvas.width, canvas.height); ctx.globalCompositeOperation = 'source-over';
            }
        }
        ctx.globalAlpha = 1;
        const v = { left, top, s, dpr, visW, visH, o: opts };
        layers.forEach((fn) => { ctx.save(); fn(ctx, v); ctx.restore(); });   // 国の色など（geo_countries.js）
        frameCbs.forEach((fn) => fn());                        // 移動する赤いピンの位置合わせなど
    }

    function step(ts) {
        const dt = Math.min(0.05, (ts - last) / 1000 || 0.016); last = ts;
        const f = 1 - Math.exp(-dt * EASE);
        const dlat = goal.lat - cur.lat, dlon = wrap(goal.lon - cur.lon), dsc = goal.scale - cur.scale;
        cur.lat += dlat * f; cur.lon = wrap(cur.lon + dlon * f); cur.scale += dsc * f;
        draw();
        if (Math.abs(dlat) > 0.03 || Math.abs(dlon) > 0.03 || Math.abs(dsc) > 0.01) raf = requestAnimationFrame(step);
        else { cur.lat = goal.lat; cur.lon = goal.lon; cur.scale = goal.scale; draw(); raf = 0; }
    }
    const run = () => { if (!raf) { last = performance.now(); raf = requestAnimationFrame(step); } };

    // 指定の場所へ動かす。instant なら、動かさずに、すぐその場所に置く。scale を渡すと、大きさも変える
    function flyTo(lat, lon, instant, scale) {
        goal.lat = clamp(lat, -75, 80); goal.lon = wrap(lon);
        if (scale) goal.scale = clamp(scale, SCALE_MIN, SCALE_MAX);
        if (instant) { cur.lat = goal.lat; cur.lon = goal.lon; cur.scale = goal.scale; draw(); return; }
        run();
    }
    function setScale(s, instant) {
        goal.scale = clamp(s, SCALE_MIN, SCALE_MAX);
        if (instant) { cur.scale = goal.scale; draw(); } else run();
    }
    // 指でなでたぶんだけ、地図を動かす（アニメなし）
    function panBy(dx, dy) {
        cur.lon = wrap(cur.lon - dx / cur.scale); cur.lat = clamp(cur.lat + dy / cur.scale, -82, 82);
        goal.lat = cur.lat; goal.lon = cur.lon; draw();
    }
    // 画面の位置 (x, y) の下にある場所を動かさずに、大きさを変える（ピンチ・ホイール）
    function zoomAt(x, y, s) {
        const p = unproject(x, y);
        cur.scale = goal.scale = clamp(s, SCALE_MIN, SCALE_MAX);
        const q = unproject(x, y);
        cur.lon = wrap(cur.lon + p.lon - q.lon); cur.lat = clamp(cur.lat + p.lat - q.lat, -82, 82);
        goal.lat = cur.lat; goal.lon = cur.lon; draw();
    }

    // 画面の位置（CSS px）⇄ 緯度・経度
    const unproject = (x, y) => ({ lon: wrap(cur.lon + (x - focus.x * vw) / cur.scale), lat: cur.lat - (y - focus.y * vh) / cur.scale });
    const locate = (lat, lon) => ({ x: focus.x * vw + wrap(lon - cur.lon) * cur.scale, y: focus.y * vh + (cur.lat - lat) * cur.scale });

    // ピンの位置（ページのスクロールなど）が変わったとき、地図の中心を合わせ直す（まとめて1回だけ描く）
    function refocus() {
        if (refocusPending || !getFocus) return;
        refocusPending = true;
        requestAnimationFrame(() => { refocusPending = false; const f = getFocus(); if (f) { focus = f; draw(); } });
    }
    function setFocusFn(fn) { getFocus = fn; const f = fn && fn(); if (f) focus = f; draw(); }

    // el: canvas、focusFn: 地図の中心にしたい画面上の位置（0〜1 の割合）を返す関数
    function init(el, focusFn) {
        canvas = el; ctx = canvas.getContext('2d'); getFocus = focusFn;
        img = new Image();
        img.onload = () => { ready = true; resize(); };
        img.src = canvas.dataset.src;
        window.addEventListener('resize', resize);
        window.addEventListener('orientationchange', resize);
        resize();
    }

    window.GeoMap = {
        opts, init, flyTo, setScale, panBy, zoomAt, resize, refocus, setFocusFn, unproject, locate, redraw: draw,
        addLayer: (fn) => layers.push(fn), onFrame: (fn) => frameCbs.push(fn),
        state: () => ({ lat: cur.lat, lon: cur.lon, scale: cur.scale }),
    };
})();
