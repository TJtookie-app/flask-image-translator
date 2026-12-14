// 地図をなでて動かす・つまんで拡大縮小・タップ（v1.17.36）。地球モード（body.geo-explore）のときだけ働く。
// 指を離したあとも、少し流れて止まる（慣性）。window.GeoTouch.onTap(fn) で、タップされた画面の位置 (x, y) を受け取る。
(function () {
    const canvas = document.getElementById('geo-bg');
    const G = window.GeoMap;
    if (!canvas || !G) return;
    const ptrs = new Map();
    let tapFn = null, down = null, vx = 0, vy = 0, lastT = 0, pinch = null, glide = 0, wasMulti = false;
    const active = () => document.body.classList.contains('geo-explore');
    const stopGlide = () => { if (glide) { cancelAnimationFrame(glide); glide = 0; } };
    const dist = () => { const a = Array.from(ptrs.values()); return Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y); };
    const mid = () => { const a = Array.from(ptrs.values()); return { x: (a[0].x + a[1].x) / 2, y: (a[0].y + a[1].y) / 2 }; };

    canvas.addEventListener('pointerdown', (e) => {
        if (!active()) return;
        stopGlide();
        try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
        ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (ptrs.size === 1) { down = { x: e.clientX, y: e.clientY, t: performance.now(), far: false }; vx = vy = 0; wasMulti = false; lastT = performance.now(); }
        if (ptrs.size === 2) { pinch = { d: dist(), s: G.state().scale }; wasMulti = true; }
    });
    canvas.addEventListener('pointermove', (e) => {
        const p = ptrs.get(e.pointerId); if (!p || !active()) return;
        const dx = e.clientX - p.x, dy = e.clientY - p.y;
        p.x = e.clientX; p.y = e.clientY;
        if (ptrs.size === 2 && pinch) { const m = mid(); G.zoomAt(m.x, m.y, pinch.s * dist() / pinch.d); return; }
        if (ptrs.size !== 1 || !down) return;
        if (!down.far && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6) down.far = true;
        if (!down.far) return;                                   // 6px までは、タップのゆれとして動かさない
        G.panBy(dx, dy);
        const now = performance.now(), dt = Math.max(1, now - lastT); lastT = now;
        vx = 0.8 * vx + 0.2 * (dx / dt); vy = 0.8 * vy + 0.2 * (dy / dt);   // 指の速さ（px/ms）をなだらかに測る
    });
    function glideStep(ts, prev) {
        const dt = Math.min(40, ts - prev) || 16;
        G.panBy(vx * dt, vy * dt);
        const f = Math.exp(-dt / 320); vx *= f; vy *= f;           // だんだん遅くなって止まる
        if (Math.hypot(vx, vy) > 0.02) glide = requestAnimationFrame((t) => glideStep(t, ts)); else glide = 0;
    }
    function end(e) {
        const had = ptrs.delete(e.pointerId);
        if (!had || !active()) return;
        if (ptrs.size === 1) { pinch = null; down = null; return; }   // 2本が1本に戻ったときは、タップにも慣性にもしない
        if (ptrs.size > 0) return;
        pinch = null;
        const d = down; down = null;
        if (!d || wasMulti) return;
        if (!d.far && performance.now() - d.t < 600 && e.type === 'pointerup') { if (tapFn) tapFn(e.clientX, e.clientY); return; }
        if (d.far && performance.now() - lastT < 80 && Math.hypot(vx, vy) > 0.05 && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            glide = requestAnimationFrame((t) => glideStep(t, t));
        }
    }
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('wheel', (e) => {                    // パソコン用（マウスのホイール）
        if (!active()) return;
        e.preventDefault(); stopGlide();
        G.zoomAt(e.clientX, e.clientY, G.state().scale * Math.exp(-e.deltaY * 0.0015));
    }, { passive: false });

    window.GeoTouch = { onTap: (fn) => { tapFn = fn; }, stop: stopGlide };
})();
