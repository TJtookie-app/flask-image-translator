// 背景の世界地図（v1.17.33）: start 画面の後ろに、世界地図を薄く敷き、言語を選ぶとその場所へなめらかに動かす。
// 地図は static/world_map.webp（等距円筒図法・左右がつながる）。canvas に、画面の大きさぶんだけ切り出して描く（重くならない）。
// 動いている間だけ描き直す。止まっているときは何も動かさない（電池を使わない）。window.GeoMap として使う。
(function () {
    const IMG_W = 2400;                      // world_map.webp の横の大きさ（縦はその半分）
    const PX_PER_DEG = 5.5;                  // 画面上の大きさ（CSS px / 度）。小さくすると、広い範囲が見える
    const EASE = 5.5;                        // 大きいほど、早く着く
    let canvas = null, ctx = null, img = null, ready = false;
    let vw = 0, vh = 0, dpr = 1, focus = { x: 0.5, y: 0.3 };
    let getFocus = null, raf = 0, last = 0;
    const cur = { lat: 20, lon: 0 }, goal = { lat: 20, lon: 0 };

    const wrap = (d) => ((d + 540) % 360 + 360) % 360 - 180;   // 角度の差を -180〜180 にする（太平洋をまたぐときは、近いほうを回る）
    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    const scale = () => Math.max(PX_PER_DEG, vh / 170);        // 縦が足りなくならない大きさ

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
        const s = scale(), k = IMG_W / 360;
        const visW = vw / s, visH = vh / s;                    // 画面に見える広さ（度）
        const left = cur.lon - focus.x * visW;
        const top = clamp(cur.lat + focus.y * visH, -90 + visH, 90);
        const sy = (90 - top) * k, sh = visH * k;
        const u = (((left + 180) % 360) + 360) % 360;          // 画像の左端からの度
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
        const part = (u0, wDeg, dx) => ctx.drawImage(img, u0 * k, sy, wDeg * k, sh, dx * s * dpr, 0, wDeg * s * dpr, canvas.height);
        const w1 = Math.min(visW, 360 - u);
        part(u, w1, 0);
        if (w1 < visW) part(0, visW - w1, w1);                 // 右の端をこえたら、左の端から続きを描く
    }

    function step(ts) {
        const dt = Math.min(0.05, (ts - last) / 1000 || 0.016); last = ts;
        const f = 1 - Math.exp(-dt * EASE);
        const dlat = goal.lat - cur.lat, dlon = wrap(goal.lon - cur.lon);
        cur.lat += dlat * f; cur.lon = wrap(cur.lon + dlon * f);
        draw();
        if (Math.abs(dlat) > 0.03 || Math.abs(dlon) > 0.03) raf = requestAnimationFrame(step);
        else { cur.lat = goal.lat; cur.lon = goal.lon; draw(); raf = 0; }
    }

    // 指定の場所へ動かす。instant なら、動かさずに、すぐその場所に置く
    function flyTo(lat, lon, instant) {
        goal.lat = clamp(lat, -75, 80); goal.lon = wrap(lon);
        if (instant) { cur.lat = goal.lat; cur.lon = goal.lon; draw(); return; }
        if (!raf) { last = performance.now(); raf = requestAnimationFrame(step); }
    }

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

    window.GeoMap = { init, flyTo, resize };
})();
