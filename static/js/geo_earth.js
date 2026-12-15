// Earth（v1.17.42）: 丸い地球の背景。言語を選ぶと、地球が回って、その国がピンの先（focusFn が返す位置）に来る。国の輪郭は、白く光らせる。
// 球は earth_gl.js（WebGL）、国の輪郭は、その上に重ねた 2D の canvas に描く（形は geo_countries.js）。位置情報は使わない。
// 動いている間だけ描く。止まっているときは何も動かさない（電池を使わない）。window.GeoEarth として使う。
(function () {
    const TILT = 28;                          // 目標より、これだけ南を中心に見る（地平線が、画面の下に曲がって見える）
    let gl = null, hl = null, hctx = null, canvas = null, getFocus = null, on = false, raf = 0, ready = null, failed = false;
    let vw = 0, vh = 0, dpr = 1, focus = { x: 0.5, y: 0.1 }, view = null, anim = null;
    const cur = { lat: 20, lon: 0 }, frameCbs = [], cache = {};
    const rad = Math.PI / 180;
    const wrap = (d) => ((d + 540) % 360 + 360) % 360 - 180;
    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    const radius = () => Math.max(300, 1.18 * Math.min(vw, 0.62 * vh));

    function layout() {                       // いまの (lat, lon) が、focus の位置に来るように、球の中心を決める
        const R = radius() * (anim ? 1 - 0.06 * Math.sin(Math.PI * anim.p) : 1);
        const lon0 = cur.lon * rad, lat0 = clamp(cur.lat - TILT, -80, 80) * rad, p = cur.lat * rad, l = (cur.lon - cur.lon) * rad;
        const ox = R * Math.cos(p) * Math.sin(l), oy = R * (Math.cos(lat0) * Math.sin(p) - Math.sin(lat0) * Math.cos(p) * Math.cos(l));
        view = { R, lon0, lat0, cx: focus.x * vw - ox, cy: focus.y * vh + oy };
    }
    function project(lat, lon) {              // 緯度・経度 → 画面の位置（CSS px）。裏側なら vis が false
        const p = lat * rad, l = (lon - view.lon0 / rad) * rad, s0 = Math.sin(view.lat0), c0 = Math.cos(view.lat0);
        const x = Math.cos(p) * Math.sin(l), y = c0 * Math.sin(p) - s0 * Math.cos(p) * Math.cos(l), z = s0 * Math.sin(p) + c0 * Math.cos(p) * Math.cos(l);
        return { x: view.cx + x * view.R, y: view.cy - y * view.R, vis: z > 0 };
    }
    function pre(code) {                      // 国の輪郭を、描きやすい形にしておく（緯度・経度の三角関数）
        if (cache[code]) return cache[code];
        const rings = window.GeoCountries && window.GeoCountries.rings(code);
        if (!rings) return null;
        return (cache[code] = rings.map((r) => {
            const n = r.length / 2, lon = new Float32Array(n), sl = new Float32Array(n), cl = new Float32Array(n);
            for (let i = 0; i < n; i++) { lon[i] = r[2 * i] * rad; sl[i] = Math.sin(r[2 * i + 1] * rad); cl[i] = Math.cos(r[2 * i + 1] * rad); }
            return { n, lon, sl, cl };
        }));
    }
    function drawHighlight() {
        hctx.setTransform(1, 0, 0, 1, 0, 0); hctx.clearRect(0, 0, hl.width, hl.height);
        const codes = window.GeoCountries ? window.GeoCountries.current() : [];
        if (!codes.length) return;
        const s0 = Math.sin(view.lat0), c0 = Math.cos(view.lat0), k = dpr, R = view.R;
        hctx.lineJoin = 'round';
        [[7, 0.18], [2.2, 0.95]].forEach(([w, a], pass) => {   // 太くうすい線（光）→ 細い白線
            hctx.lineWidth = w * k; hctx.strokeStyle = 'rgba(255,255,255,' + a + ')';
            hctx.shadowColor = pass ? 'rgba(255,255,255,.9)' : 'transparent'; hctx.shadowBlur = pass ? 9 * k : 0;
            hctx.beginPath();
            codes.forEach((code) => {
                (pre(code) || []).forEach((r) => {
                    let pen = false;
                    for (let i = 0; i < r.n; i++) {
                        const dl = r.lon[i] - view.lon0, cd = Math.cos(dl);
                        const z = s0 * r.sl[i] + c0 * r.cl[i] * cd;
                        if (z <= 0) { pen = false; continue; }
                        const x = (view.cx + r.cl[i] * Math.sin(dl) * R) * k, y = (view.cy - (c0 * r.sl[i] - s0 * r.cl[i] * cd) * R) * k;
                        if (pen) hctx.lineTo(x, y); else { hctx.moveTo(x, y); pen = true; }
                    }
                });
            });
            hctx.stroke();
        });
    }
    function draw() {
        if (!on || !gl) return;
        layout();
        gl.draw({ w: canvas.width, h: canvas.height, cx: view.cx * dpr, cy: view.cy * dpr, R: view.R * dpr, lon0: view.lon0, lat0: view.lat0 });
        drawHighlight();
        frameCbs.forEach((fn) => fn());
    }
    function resize() {
        if (!canvas) return;
        vw = window.innerWidth; vh = window.innerHeight; dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = hl.width = Math.round(vw * dpr); canvas.height = hl.height = Math.round(vh * dpr);
        if (getFocus) { const f = getFocus(); if (f) focus = f; }
        draw();
    }
    function refocus() {
        if (!on || !getFocus) return;
        const f = getFocus(); if (f && (f.x !== focus.x || f.y !== focus.y)) { focus = f; if (!raf) draw(); }
    }

    function step(ts) {
        const a = anim; if (!a) { raf = 0; return; }
        a.p = Math.min(1, (ts - a.t0) / a.dur);
        const e = a.p < 0.5 ? 4 * a.p ** 3 : 1 - ((-2 * a.p + 2) ** 3) / 2;   // ゆっくり始まり、ゆっくり着く
        cur.lat = a.from.lat + (a.to.lat - a.from.lat) * e; cur.lon = wrap(a.from.lon + wrap(a.to.lon - a.from.lon) * e);
        draw();
        if (a.p < 1) raf = requestAnimationFrame(step); else { anim = null; raf = 0; cur.lat = a.to.lat; cur.lon = a.to.lon; draw(); }
    }
    function flyTo(lat, lon, instant) {
        const to = { lat: clamp(lat, -75, 80), lon: wrap(lon) };
        if (anim) { anim = null; cancelAnimationFrame(raf); raf = 0; }
        if (instant || !on) { cur.lat = to.lat; cur.lon = to.lon; draw(); return; }
        const d = Math.abs(wrap(to.lon - cur.lon)) + Math.abs(to.lat - cur.lat);
        if (d < 0.05) return;
        anim = { from: { lat: cur.lat, lon: cur.lon }, to, t0: performance.now(), dur: clamp(700 + d * 9, 700, 1700), p: 0 };
        raf = requestAnimationFrame(step);
    }

    // 画像を読み込み、WebGL を用意する（1回だけ）。使えなければ false
    function init(o) {
        if (ready) return ready;
        canvas = o.canvas; hl = o.overlay; hctx = hl.getContext('2d'); getFocus = o.focusFn;
        ready = new Promise((resolve) => {
            const img = new Image();
            img.onload = () => {
                gl = EarthGL.create(canvas, img);
                if (!gl) { failed = true; resolve(false); return; }
                canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); failed = true; if (o.onFail) o.onFail(); });
                window.addEventListener('resize', resize); window.addEventListener('orientationchange', resize);
                window.addEventListener('scroll', refocus, { passive: true }); window.addEventListener('load', refocus);
                if (document.fonts && document.fonts.ready) document.fonts.ready.then(refocus);   // 文字の幅が決まると、ピンの位置が少し動く
                if (window.ResizeObserver && o.watch) new ResizeObserver(refocus).observe(o.watch);
                if (window.GeoCountries) window.GeoCountries.onChange(() => { if (on && !raf) draw(); });
                resolve(true);
            };
            img.onerror = () => { failed = true; resolve(false); };
            img.src = o.src;
        });
        return ready;
    }
    function show() { if (!gl || failed) return false; on = true; canvas.style.display = hl.style.display = 'block'; resize(); return true; }
    function hide() { on = false; if (raf) cancelAnimationFrame(raf); raf = 0; anim = null; if (canvas) canvas.style.display = hl.style.display = 'none'; }

    window.GeoEarth = {
        init, show, hide, flyTo, resize, refocus, isOn: () => on, failed: () => failed,
        locate: (lat, lon) => (view ? project(lat, lon) : { x: 0, y: 0, vis: false }), onFrame: (fn) => frameCbs.push(fn),
        state: () => ({ lat: cur.lat, lon: cur.lon, moving: !!anim }),
    };
})();
