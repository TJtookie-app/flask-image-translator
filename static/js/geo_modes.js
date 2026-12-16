// 「List / Globe」の2択のラジオボタン（v1.17.42。v1.17.44 で Earth をやめて2択に）。start 画面と言語選び（/select-language）で共通。選んだものは、この端末に覚える。
//  ・List: ふだんの一覧   ・Globe: 平らな地図をタップして選ぶ（geo_explore.js / lang_globe.js）
// 設定の「地球モード」がオフなら、全体を隠して List のまま。
// window.GeoModes: get() いまのモード / set(mode) / on(fn(mode, prev)) 切り替わったときに呼ぶ / fail(mode) 使えなかったとき、List に戻す
(function () {
    const box = document.getElementById('geo-modes');
    if (!box) return;
    const KEY = box.dataset.key || 'tl_geo_mode_v1';
    const btns = Array.from(box.querySelectorAll('[role=radio]'));
    const fns = [];
    let off = false; try { off = JSON.parse(localStorage.getItem('tl_settings_v1') || '{}').globe === false; } catch (e) {}   // 設定の「地球モード」
    const allowed = btns.map((b) => b.dataset.mode);
    let mode = 'list';
    if (!off) { try { const s = localStorage.getItem(KEY); if (allowed.indexOf(s) >= 0) mode = s; } catch (e) {} }
    else box.style.display = 'none';

    function paint() {
        btns.forEach((b) => { const on = b.dataset.mode === mode; b.setAttribute('aria-checked', on ? 'true' : 'false'); b.tabIndex = on ? 0 : -1; });
    }
    function set(m, silent) {
        if (off || allowed.indexOf(m) < 0 || m === mode) return;
        const prev = mode; mode = m; paint();
        try { localStorage.setItem(KEY, m); } catch (e) {}
        if (!silent) fns.forEach((fn) => fn(m, prev));
    }
    btns.forEach((b, i) => {
        b.addEventListener('click', () => set(b.dataset.mode));
        b.addEventListener('keydown', (e) => {                   // ← → で隣へ（ラジオボタンの操作）
            const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
            if (!d) return;
            e.preventDefault(); const n = btns[(i + d + btns.length) % btns.length]; n.focus(); set(n.dataset.mode);
        });
    });
    paint();
    window.GeoModes = { get: () => mode, set, on: (fn) => fns.push(fn), fail: (m) => { if (mode === m) set('list'); }, available: (m) => allowed.indexOf(m) >= 0 };
})();
